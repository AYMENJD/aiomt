mod memory;
mod pool;

use std::{
    collections::HashMap,
    path::PathBuf,
    sync::{Arc, Mutex, Once, PoisonError},
    thread,
};

use pyo3::{exceptions::PyRuntimeError, prelude::*};
use pyo3_async_runtimes::tokio::future_into_py;
use tinytranslate::{
    LangDecoder, LangEncoder, SharedCore, TranslateOptions, Translator, ctrl_mask_for_locale,
};
use tokio::sync::Semaphore;

use crate::pool::{CLOSED, Job, Pool, Seen};

/// Files that are read and unpacked at the same time.
static LOADS: Semaphore = Semaphore::const_new(2);

/// The kind before the colon tells Python which exception to raise.
fn error(reason: impl Into<String>) -> PyErr {
    PyRuntimeError::new_err(reason.into())
}

/// Runs blocking work on a thread of its own. A panic, for example over a damaged file, becomes an error.
async fn blocking<T: Send + 'static>(
    work: impl FnOnce() -> Result<T, String> + Send + 'static,
) -> PyResult<T> {
    tokio::task::spawn_blocking(work)
        .await
        .map_err(|err| error(format!("worker:{err}")))?
        .map_err(error)
}

struct Inner {
    core: Arc<SharedCore>,
    sources: Mutex<HashMap<String, Arc<LangEncoder>>>,
    targets: Mutex<HashMap<String, Arc<LangDecoder>>>,
    pool: Pool,
}

fn get<T>(loaded: &Mutex<HashMap<String, Arc<T>>>, language: &str) -> PyResult<Arc<T>> {
    let loaded = loaded.lock().unwrap_or_else(PoisonError::into_inner);
    let found = loaded.get(language).cloned();
    found.ok_or_else(|| error(format!("language:{language} is not loaded")))
}

fn set<T>(loaded: &Mutex<HashMap<String, Arc<T>>>, language: String, value: Option<T>) {
    let mut loaded = loaded.lock().unwrap_or_else(PoisonError::into_inner);
    let old = match value {
        Some(value) => loaded.insert(language, Arc::new(value)),
        None => loaded.remove(&language),
    };
    drop(loaded);
    drop(old);
}

fn clear<T>(loaded: &Mutex<HashMap<String, Arc<T>>>) {
    loaded
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .clear();
}

fn check(found: &str, language: &str) -> Result<(), String> {
    if found == language {
        Ok(())
    } else {
        Err(format!("model:the file is for {found} and not {language}"))
    }
}

/// One shared core, and the languages that were loaded so far. Every source works with every target.
#[pyclass(frozen, module = "aiomt._native")]
struct Engine(Arc<Inner>);

impl Drop for Engine {
    fn drop(&mut self) {
        self.0.pool.stop();
    }
}

impl Engine {
    fn translator(&self, source: &str, target: &str) -> PyResult<Translator> {
        let encoder = get(&self.0.sources, source)?;
        let decoder = get(&self.0.targets, target)?;
        Translator::from_parts(self.0.core.clone(), encoder, decoder)
            .map_err(|err| error(format!("model:{err}")))
    }
}

/// What Python passes for one call: (html, beam, length penalty, most tokens per part, hints, variant of the target).
type Options = (bool, usize, f32, usize, u16, String);

fn options(
    (is_html, beam, length_penalty, max_tokens, hints, variant): Options,
) -> TranslateOptions {
    TranslateOptions {
        is_html,
        beam,
        length_penalty,
        max_tokens_per_chunk: max_tokens,
        ctrl_mask: hints | ctrl_mask_for_locale(&variant),
    }
}

/// Stops the job when Python cancels the call, which drops the future.
struct Guard(Arc<Job>);

impl Drop for Guard {
    fn drop(&mut self) {
        self.0.stop();
    }
}

#[pymethods]
impl Engine {
    #[getter]
    fn threads(&self) -> usize {
        self.0.pool.threads()
    }

    fn load_source<'py>(
        &self,
        py: Python<'py>,
        language: String,
        words: PathBuf,
        encoder: PathBuf,
    ) -> PyResult<Bound<'py, PyAny>> {
        let inner = self.0.clone();
        future_into_py(py, async move {
            let _permit = LOADS.acquire().await;
            blocking(move || {
                let loaded = LangEncoder::from_file(words, encoder);
                let loaded = loaded.map_err(|err| format!("model:{err}"))?;
                check(&loaded.cfg.lang, &language)?;
                set(&inner.sources, language, Some(loaded));
                memory::trim(); // what building the model freed
                Ok(())
            })
            .await
        })
    }

    fn load_target<'py>(
        &self,
        py: Python<'py>,
        language: String,
        words: PathBuf,
        decoder: PathBuf,
    ) -> PyResult<Bound<'py, PyAny>> {
        let inner = self.0.clone();
        future_into_py(py, async move {
            let _permit = LOADS.acquire().await;
            blocking(move || {
                let loaded = LangDecoder::from_file(words, decoder);
                let loaded = loaded.map_err(|err| format!("model:{err}"))?;
                check(&loaded.cfg.lang, &language)?;
                set(&inner.targets, language, Some(loaded));
                memory::trim();
                Ok(())
            })
            .await
        })
    }

    /// Forgets a language. Translations that use it finish first.
    fn unload(&self, language: String, target: bool) {
        if target {
            set(&self.0.targets, language, None);
        } else {
            set(&self.0.sources, language, None);
        }
        memory::trim();
    }

    fn translate<'py>(
        &self,
        py: Python<'py>,
        source: &str,
        target: &str,
        texts: Vec<String>,
        settings: Options,
    ) -> PyResult<Bound<'py, PyAny>> {
        let translator = self.translator(source, target)?;
        let inner = self.0.clone();
        future_into_py(py, async move {
            let new = move || Ok(Job::new(translator, texts, options(settings), false));
            let job = Guard(Arc::new(blocking(new).await?));
            inner.pool.push(job.0.clone());
            job.0.results().await.map_err(error)
        })
    }

    fn stream(
        &self,
        source: &str,
        target: &str,
        text: String,
        settings: Options,
    ) -> PyResult<Stream> {
        Ok(Stream {
            inner: self.0.clone(),
            start: Mutex::new(Some((
                self.translator(source, target)?,
                text,
                options(settings),
            ))),
            reader: Arc::default(),
        })
    }

    fn close<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let inner = self.0.clone();
        inner.pool.stop();
        future_into_py(py, async move {
            blocking(move || {
                inner.pool.join();
                clear(&inner.sources);
                clear(&inner.targets);
                drop(inner);
                memory::trim();
                Ok(())
            })
            .await
        })
    }
}

type Reader = Arc<tokio::sync::Mutex<Option<(Guard, Seen)>>>;

/// A translation that is read while it is made.
#[pyclass(frozen, module = "aiomt._native")]
struct Stream {
    inner: Arc<Inner>,
    start: Mutex<Option<(Translator, String, TranslateOptions)>>,
    reader: Reader,
}

#[pymethods]
impl Stream {
    /// Ends the translation, whoever still holds this object.
    fn stop(&self) {
        // While `next` runs its future has the lock, and Python cancels that first
        if let Ok(mut reader) = self.reader.try_lock() {
            reader.take();
        }
    }

    /// (new words that no longer change, words that may still change), or `None` after the end.
    fn next<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let start = self
            .start
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take();
        let inner = self.inner.clone();
        let reader = self.reader.clone();
        future_into_py(py, async move {
            let mut reader = reader.lock().await;
            if let Some((translator, text, options)) = start {
                let new = move || Ok(Job::new(translator, vec![text], options, true));
                let job = Arc::new(blocking(new).await?);
                inner.pool.push(job.clone());
                *reader = Some((Guard(job), Seen::default()));
            }
            let (job, seen) = reader.as_mut().ok_or_else(|| error(CLOSED))?;
            job.0.update(seen).await.map_err(error)
        })
    }
}

/// `available_parallelism` counts the CPUs this process may use, affinity and container quotas included.
fn cores() -> usize {
    thread::available_parallelism().map_or(1, usize::from)
}

#[pyfunction]
fn load(py: Python<'_>, core: PathBuf, threads: Option<usize>) -> PyResult<Bound<'_, PyAny>> {
    let threads = threads.unwrap_or_else(cores).clamp(1, 256);
    future_into_py(py, async move {
        let _permit = LOADS.acquire().await;
        blocking(move || {
            let core = SharedCore::from_file(&core);
            let core = core.map_err(|err| format!("model:{err}"))?;
            memory::trim();
            Ok(Engine(Arc::new(Inner {
                core: Arc::new(core),
                sources: Mutex::default(),
                targets: Mutex::default(),
                pool: Pool::new(threads)?,
            })))
        })
        .await
    })
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    static INIT: Once = Once::new();
    INIT.call_once(|| {
        let mut builder = tokio::runtime::Builder::new_multi_thread();
        builder.worker_threads(1).thread_name("aiomt-async");
        pyo3_async_runtimes::tokio::init(builder);
    });
    module.add("ENGINE_VERSION", tinytranslate::version())?;
    module.add("KERNELS", tinytranslate::kernels::kernel_name())?;
    module.add_class::<Engine>()?;
    module.add_class::<Stream>()?;
    module.add_function(wrap_pyfunction!(load, module)?)?;
    Ok(())
}
