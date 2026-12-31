//! The threads that translate. A text is a job of one or more parts that do not depend on each other. Each worker takes
//! one part of the job at the front of the queue and puts the job back at the end, so a short message never waits for a
//! whole book. The processor is shared by what runs at the moment: one part alone gets a team of threads, and many parts
//! get one thread each, which is the fastest way in both cases. This can change with every token.
//!
//! A few workers more than that take only the first part of a job. So a message starts at once, also while a book keeps
//! all others busy, and up to half of those rest until it is done.

use std::{
    collections::VecDeque,
    ops::Range,
    panic::{AssertUnwindSafe, catch_unwind},
    sync::{
        Arc, Condvar, Mutex, MutexGuard, PoisonError,
        atomic::{AtomicBool, AtomicUsize, Ordering},
    },
    thread::{self, JoinHandle},
};

use tinytranslate::{Chunk, Progress, TranslateOptions, Translator, par};
use tokio::sync::Notify;

/// More threads did not speed up a single translation.
const TEAM: usize = 4;

/// Workers for new jobs only.
const SPARE: usize = 4;

fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

/// One text of a job: the parts it consists of, and the white space around it.
struct Text {
    parts: Range<usize>,
    before: String,
    after: String,
}

enum Part {
    Waiting,
    /// The words that no longer change, and all words so far.
    Running(String, String),
    Done(String),
}

struct State {
    parts: Vec<Part>,
    left: usize,
    failed: Option<&'static str>,
}

pub struct Job {
    translator: Translator,
    options: TranslateOptions,
    texts: Vec<Text>,
    chunks: Vec<Chunk>,
    next: AtomicUsize,
    live: bool,
    stopped: AtomicBool,
    state: Mutex<State>,
    changed: Notify,
}

impl Job {
    /// Divides the texts into parts. This takes a moment for long texts, so it belongs on a thread of its own.
    pub fn new(
        translator: Translator,
        texts: Vec<String>,
        options: TranslateOptions,
        live: bool,
    ) -> Self {
        let mut chunks = Vec::new();
        let texts = texts
            .into_iter()
            .map(|text| {
                let body = text.trim();
                let start = text.len() - text.trim_start().len();
                let first = chunks.len();
                chunks.extend(translator.chunks(body, options.is_html));
                Text {
                    parts: first..chunks.len(),
                    before: text[..start].to_owned(),
                    after: text[start + body.len()..].to_owned(),
                }
            })
            .collect();
        let state = State {
            parts: chunks.iter().map(|_| Part::Waiting).collect(),
            left: chunks.len(),
            failed: None,
        };
        Self {
            translator,
            options,
            texts,
            chunks,
            next: AtomicUsize::new(0),
            live,
            stopped: AtomicBool::new(false),
            state: Mutex::new(state),
            changed: Notify::new(),
        }
    }

    /// Nobody waits for the result any more.
    pub fn stop(&self) {
        self.stopped.store(true, Ordering::Relaxed);
    }

    fn fail(&self, reason: &'static str) {
        self.stop();
        lock(&self.state).failed.get_or_insert(reason);
        self.changed.notify_waiters();
    }

    /// Translates one part. `share` is asked after every token how many threads it may use, and says nothing when it has
    /// to stop.
    fn run(&self, index: usize, share: impl Fn() -> Option<usize>) {
        let mut balance = par::Balance::new();
        let step = |progress: &Progress| {
            let Some(threads) = share() else {
                self.fail(CLOSED);
                return false;
            };
            balance.next(threads);
            if self.live && progress.tokens() > 0 {
                let now = Part::Running(progress.settled(), progress.draft());
                lock(&self.state).parts[index] = now;
                self.changed.notify_waiters();
            }
            !self.stopped.load(Ordering::Relaxed)
        };
        if let Some(text) = self
            .translator
            .translate_chunk(&self.chunks[index], self.options, step)
        {
            let mut state = lock(&self.state);
            state.parts[index] = Part::Done(text);
            state.left -= 1;
            if state.left == 0 || self.live {
                drop(state);
                self.changed.notify_waiters();
            }
        }
    }

    /// Waits until `ready` finds its answer in the state.
    async fn wait<T>(&self, mut ready: impl FnMut(&State) -> Option<T>) -> Result<T, &'static str> {
        loop {
            let changed = self.changed.notified();
            tokio::pin!(changed);
            changed.as_mut().enable(); // Before the look, so nothing between the two is missed
            {
                let state = lock(&self.state);
                if let Some(reason) = state.failed {
                    return Err(reason);
                }
                if let Some(answer) = ready(&state) {
                    return Ok(answer);
                }
            }
            changed.await;
        }
    }

    /// All translations, in the order of the texts.
    pub async fn results(&self) -> Result<Vec<String>, &'static str> {
        self.wait(|state| {
            (state.left == 0).then(|| {
                let whole = |text: &Text| {
                    let mut result = text.before.clone();
                    for part in &state.parts[text.parts.clone()] {
                        if let Part::Done(part) = part {
                            result.push_str(part);
                        }
                    }
                    result.push_str(&text.after);
                    result
                };
                self.texts.iter().map(whole).collect()
            })
        })
        .await
    }

    /// What is new since the last call, as (words that no longer change, words that may still change), or nothing after
    /// the end. Slow readers get everything new at once. A live job has one text.
    pub async fn update(&self, seen: &mut Seen) -> Result<Option<(String, String)>, &'static str> {
        let text = &self.texts[0];
        if seen.ended {
            return Ok(None);
        }
        self.wait(|state| {
            let mut added = String::new();
            let mut draft = "";
            if !seen.began {
                added.push_str(&text.before);
            }
            while let Some(part) = state.parts.get(seen.part) {
                match part {
                    Part::Done(part) => {
                        added.push_str(part.get(seen.bytes..).unwrap_or_default());
                        seen.part += 1;
                        seen.bytes = 0;
                        seen.draft.clear();
                    }
                    Part::Running(settled, all) => {
                        added.push_str(settled.get(seen.bytes..).unwrap_or_default());
                        seen.bytes = seen.bytes.max(settled.len());
                        draft = all.get(settled.len()..).unwrap_or_default();
                        break;
                    }
                    Part::Waiting => break,
                }
            }
            seen.ended = seen.part == state.parts.len();
            if seen.ended {
                added.push_str(&text.after);
            }
            if added.is_empty() && draft == seen.draft && !seen.ended {
                return None;
            }
            seen.began = true;
            draft.clone_into(&mut seen.draft);
            Some((!added.is_empty() || !draft.is_empty()).then(|| (added, draft.to_owned())))
        })
        .await
    }
}

/// How much of a live job its reader knows.
#[derive(Default)]
pub struct Seen {
    part: usize,
    bytes: usize,
    draft: String,
    began: bool,
    ended: bool,
}

#[derive(Default)]
struct Queue {
    jobs: VecDeque<Arc<Job>>,
    running: usize,
    /// How many of those are the first part of their job.
    first: usize,
    /// How many of the others rest.
    resting: usize,
}

struct Shared {
    queue: Mutex<Queue>,
    filled: Condvar,
    stopped: AtomicBool,
    /// Threads that all translations may use together.
    threads: usize,
    /// The same numbers as in the queue, to look at without the lock.
    running: AtomicUsize,
    first: AtomicUsize,
    resting: AtomicUsize,
    /// Those that rest wait for this.
    calm: Condvar,
    /// Teams that no worker uses. Their threads start on first use, so a team exists only when there was work for it.
    teams: Mutex<Vec<Arc<par::Exec>>>,
}

impl Shared {
    /// The next part to translate. It counts as running from here on.
    fn take(&self) -> Option<(Arc<Job>, usize)> {
        let mut queue = lock(&self.queue);
        loop {
            if self.stopped.load(Ordering::Acquire) {
                return None;
            }
            let place = if queue.running < self.threads {
                0
            } else {
                let new = |job: &Arc<Job>| job.next.load(Ordering::Relaxed) == 0;
                queue.jobs.iter().position(new).unwrap_or(usize::MAX)
            };
            if let Some(job) = queue.jobs.remove(place) {
                let index = job.next.fetch_add(1, Ordering::Relaxed);
                if job.stopped.load(Ordering::Relaxed) || index >= job.chunks.len() {
                    continue;
                }
                if index + 1 < job.chunks.len() {
                    queue.jobs.push_back(job.clone());
                    self.filled.notify_one();
                }
                queue.running += 1;
                queue.first += usize::from(index == 0);
                self.publish(&queue);
                return Some((job, index));
            }
            queue = self
                .filled
                .wait(queue)
                .unwrap_or_else(PoisonError::into_inner);
        }
    }

    fn publish(&self, queue: &Queue) {
        self.running.store(queue.running, Ordering::Relaxed);
        self.first.store(queue.first, Ordering::Relaxed);
        self.resting.store(queue.resting, Ordering::Relaxed);
    }

    /// How many threads a running part may use now. Rests before the answer when new jobs need the processor more.
    fn share(&self, first: bool) -> Option<usize> {
        let load = |number: &AtomicUsize| number.load(Ordering::Relaxed);
        if !first && load(&self.first) > 0 && load(&self.running) > self.threads {
            self.rest();
        }
        let running = load(&self.running).saturating_sub(load(&self.resting));
        (!self.stopped.load(Ordering::Relaxed)).then(|| {
            let others = running.saturating_sub(load(&self.first));
            if first {
                (self.threads.saturating_sub(others) / load(&self.first).max(1)).max(1)
            } else {
                (self.threads / running.max(1)).max(1)
            }
        })
    }

    fn rest(&self) {
        let mut queue = lock(&self.queue);
        if queue.resting >= (queue.first * TEAM).min(self.threads / 2) {
            return;
        }
        queue.resting += 1;
        self.publish(&queue);
        while queue.first > 0 && !self.stopped.load(Ordering::Acquire) {
            queue = self
                .calm
                .wait(queue)
                .unwrap_or_else(PoisonError::into_inner);
        }
        queue.resting -= 1;
        self.publish(&queue);
    }

    fn work(&self) {
        while let Some((job, index)) = self.take() {
            let team = (self.threads > 1).then(|| {
                lock(&self.teams).pop().unwrap_or_else(|| {
                    Arc::new(par::Exec::Pool(par::Pool::new(self.threads.min(TEAM))))
                })
            });
            let share = || self.share(index == 0);
            let run = AssertUnwindSafe(|| par::enter(team.as_ref(), || job.run(index, share)));
            // A panic loses only this job: the weights are read-only.
            if catch_unwind(run).is_err() {
                job.fail("worker:the translation failed");
            } else {
                // Threads of a team that failed may be gone, so only good ones are kept.
                lock(&self.teams).extend(team);
            }
            let mut queue = lock(&self.queue);
            queue.running -= 1;
            queue.first -= usize::from(index == 0);
            self.publish(&queue);
            if queue.first == 0 {
                self.calm.notify_all();
            }
        }
    }
}

pub struct Pool {
    shared: Arc<Shared>,
    workers: Mutex<Vec<JoinHandle<()>>>,
}

impl Pool {
    pub fn new(threads: usize) -> Result<Self, String> {
        let pool = Self {
            shared: Arc::new(Shared {
                queue: Mutex::default(),
                filled: Condvar::new(),
                stopped: AtomicBool::new(false),
                threads,
                running: AtomicUsize::new(0),
                first: AtomicUsize::new(0),
                resting: AtomicUsize::new(0),
                calm: Condvar::new(),
                teams: Mutex::new(Vec::new()),
            }),
            workers: Mutex::default(),
        };
        for index in 0..threads + (threads / 2).min(SPARE) {
            let shared = pool.shared.clone();
            let worker = thread::Builder::new()
                .name(format!("aiomt-{index}"))
                .spawn(move || shared.work());
            match worker {
                Ok(worker) => lock(&pool.workers).push(worker),
                Err(err) => {
                    pool.join();
                    return Err(format!("worker:cannot start a thread: {err}"));
                }
            }
        }
        Ok(pool)
    }

    pub fn threads(&self) -> usize {
        self.shared.threads
    }

    pub fn push(&self, job: Arc<Job>) {
        let mut queue = lock(&self.shared.queue);
        if self.shared.stopped.load(Ordering::Acquire) {
            drop(queue);
            job.fail(CLOSED);
        } else if !job.chunks.is_empty() {
            queue.jobs.push_back(job);
            self.shared.filled.notify_one();
        }
    }

    /// Ends all jobs, those that run after their next token.
    pub fn stop(&self) {
        let waiting = {
            let mut queue = lock(&self.shared.queue);
            self.shared.stopped.store(true, Ordering::Release);
            std::mem::take(&mut queue.jobs)
        };
        self.shared.filled.notify_all();
        self.shared.calm.notify_all();
        for job in waiting {
            job.fail(CLOSED);
        }
    }

    pub fn join(&self) {
        self.stop();
        for worker in lock(&self.workers).drain(..) {
            let _ = worker.join();
        }
        lock(&self.shared.teams).clear();
    }
}

pub const CLOSED: &str = "closed:translator closed";
