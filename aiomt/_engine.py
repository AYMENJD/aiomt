"""The translator: which languages are loaded, and the calls that use them."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterable, Generator, Iterable
from contextlib import asynccontextmanager
from dataclasses import replace
from types import TracebackType
from typing import TYPE_CHECKING, Any, Generic, TypeVar

from . import _native
from ._errors import ClosedError, LanguageError, ModelError, MTError
from ._models import ModelCache, _language
from ._speech import Caption, Recording, Subtitles, _live, _sentences, _translated
from ._types import TranslateOptions, Update

if TYPE_CHECKING:
    from collections.abc import Awaitable, Coroutine
    from typing import TypeAlias

    # The code of a language, and whether it is written (True) or read (False). None is the
    # part of the model that all languages share.
    Key: TypeAlias = tuple[str, bool] | None

T = TypeVar("T")
_DEFAULT = TranslateOptions()


def _message(exc: RuntimeError) -> MTError:
    kind, _, message = str(exc).partition(":")
    errors = {"model": ModelError, "language": LanguageError, "closed": ClosedError}
    return errors.get(kind, MTError)(message or str(exc))


async def _call(awaitable: Awaitable[T]) -> T:
    try:
        return await awaitable
    except RuntimeError as error:
        raise _message(error) from error


async def _cleanup(awaitable: Awaitable[None]) -> None:
    task = asyncio.ensure_future(awaitable)
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        await task
        raise


class Stream(Generic[T]):
    """Results that arrive one by one in an `async for` loop.

    Use it as `async with` if you may leave the loop early, so the work stops at once.
    """

    def __init__(self, iterator: AsyncGenerator[T, None]) -> None:
        self._iterator = iterator

    def __aiter__(self) -> Stream[T]:
        return self

    async def __anext__(self) -> T:
        return await anext(self._iterator)

    async def __aenter__(self) -> Stream[T]:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Stop the translation."""
        await self._iterator.aclose()


class _Load:
    """A part of the model that is loaded or loading, and how many calls need it now."""

    __slots__ = ("task", "users")

    def __init__(self, work: Coroutine[Any, Any, None]) -> None:
        self.task = asyncio.create_task(work)
        self.users = 0

    @property
    def done(self) -> bool:
        return self.task.done() and not self.broken

    @property
    def broken(self) -> bool:
        task = self.task
        return task.done() and (task.cancelled() or task.exception() is not None)


class Translator:
    """A model that is loaded once and translates many texts. `open` makes it.

    It loads on first use, and every language when a text needs it. `await` it to load
    earlier, or use `async with` to load it now and close it at the end of the block. Many
    tasks can use it at the same time.
    """

    def __init__(
        self,
        source: str | None,
        target: str | None,
        download: bool,
        cache: ModelCache | None,
        threads: int | None,
        max_loaded: int | None,
    ) -> None:
        for key, value, low, high in (
            ("threads", threads, 1, 256),
            ("max_loaded", max_loaded, 2, 1000),
        ):
            if value is not None and (not isinstance(value, int) or not low <= value <= high):
                raise ValueError(f"{key} must be an integer from {low} to {high}")
        self._source = _language(source)[1] if source is not None else None
        self._target = _language(target)[1] if target is not None else None
        self._download = download
        self._cache = cache or ModelCache()
        self._threads = threads
        self._max_loaded = max_loaded
        self._engine: _native.Engine | None = None
        self._loads: dict[Key, _Load] = {}  # The one that was used last is at the end
        self._loop: asyncio.AbstractEventLoop | None = None
        self._closed = False
        self._close_task: asyncio.Future[None] | None = None

    def __await__(self) -> Generator[Any, None, Translator]:
        return self._opened().__await__()

    async def _opened(self) -> Translator:
        keys: list[Key] = [None]
        if self._source is not None:
            keys.append((_language(self._source)[0], False))
        if self._target is not None:
            keys.append((_language(self._target)[0], True))
        async with self._use(*keys):
            return self

    async def __aenter__(self) -> Translator:
        try:
            return await self._opened()
        except BaseException:
            await self.aclose()
            raise

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()

    @property
    def source(self) -> str | None:
        """Language of the texts, when a call names no other."""
        return self._source

    @property
    def target(self) -> str | None:
        """Language to translate into, when a call names no other."""
        return self._target

    @property
    def threads(self) -> int:
        """Threads that all translations share."""
        if self._engine is None:
            raise MTError("the model is not loaded yet, await the translator first")
        return self._engine.threads

    def _bind(self) -> None:
        loop = asyncio.get_running_loop()
        if self._loop is loop:
            return
        if self._loop is not None and not self._loop.is_closed():
            raise RuntimeError("use the translator on the event loop that opened it")
        self._loop = loop
        # Calls of the old loop are gone, but what they loaded is still good
        self._loads = {key: load for key, load in self._loads.items() if load.done}
        for load in self._loads.values():
            load.users = 0

    def _languages(self, source: str | None, target: str | None) -> tuple[str, str, str]:
        """The codes of both languages, and the variant to write."""
        source = source if source is not None else self._source
        target = target if target is not None else self._target
        if source is None or target is None:
            missing = "source" if source is None else "target"
            raise LanguageError(f"name the {missing} language, in this call or in aiomt.open")
        code, variant = _language(target)
        read = _language(source)[0]
        if read == code:
            raise LanguageError(f"the source and the target are the same language, {code!r}")
        return read, code, variant

    @asynccontextmanager
    async def _use(self, *keys: Key) -> AsyncGenerator[_native.Engine, None]:
        """Load what is missing, once for all calls that need it, and keep it for this call."""
        if self._closed:
            raise ClosedError("translator closed")
        self._bind()
        loads = []
        for key in keys:
            load = self._loads.pop(key, None)
            if load is None or load.broken:
                load = _Load(self._load(key))
            self._loads[key] = load
            load.users += 1
            loads.append(load)
        try:
            for load in loads:
                if not load.done:
                    try:
                        await asyncio.shield(load.task)
                    except asyncio.CancelledError:
                        if self._closed and load.task.cancelled():
                            raise ClosedError("translator closed") from None
                        raise
            if self._closed or self._engine is None:
                raise ClosedError("translator closed")
            yield self._engine
        finally:
            for load in loads:
                load.users -= 1
            self._tidy()

    def _tidy(self) -> None:
        """Stop loading what no call needs any more, and forget languages over the limit."""
        for key, load in list(self._loads.items()):
            if load.broken or (not load.users and not load.task.done()):
                load.task.cancel()
                del self._loads[key]
        extra = len(self._loads) - 1 - (self._max_loaded or len(self._loads))
        for key, load in list(self._loads.items()):
            if extra > 0 and key is not None and not load.users and self._engine is not None:
                del self._loads[key]
                self._engine.unload(*key)
                extra -= 1

    async def _load(self, key: Key) -> None:
        if key is None:
            path = await self._cache._core(self._download)
            await self._load_core(_native.load(path, self._threads))
            return
        code, target = key
        words, layers = await self._cache._side(code, target, self._download)
        async with self._use(None) as engine:
            load = engine.load_target if target else engine.load_source
            task = asyncio.ensure_future(_call(load(code, words, layers)))
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                await asyncio.gather(task, return_exceptions=True)
                if key not in self._loads:
                    engine.unload(code, target)
                raise

    async def _load_core(self, loading: Awaitable[_native.Engine]) -> None:
        task = asyncio.ensure_future(_call(loading))
        try:
            self._engine = await asyncio.shield(task)
        except asyncio.CancelledError:
            result = await asyncio.gather(task, return_exceptions=True)
            if isinstance(result[0], _native.Engine):
                await _cleanup(result[0].close())
            raise

    async def load(self, *languages: str) -> None:
        """Load languages now, to translate between them in any direction without a pause.

        Args:
            languages: Codes or names, such as `en` or `English`.
        """
        codes = [_language(language)[0] for language in languages]
        async with self._use(None, *((code, side) for code in codes for side in (False, True))):
            pass

    async def translate(
        self,
        text: str,
        source: str | None = None,
        target: str | None = None,
        *,
        html: bool = False,
        options: TranslateOptions | None = None,
    ) -> str:
        """Translate a text of any length. Line breaks and the space around it are kept.

        Args:
            text: What to translate.
            source: Language of the text, if it is another one than in `open`.
            target: Language to translate into, if it is another one than in `open`.
            html: The text is HTML, such as that of Telegram. Tags move with their words, code
                stays as it is, and the result is always well formed.
            options: Tone, gender and speed.
        """
        if not isinstance(text, str):
            raise TypeError(f"text must be a string, not {type(text).__name__}")
        return (await self._run([text], source, target, html, options))[0]

    async def translate_many(
        self,
        texts: Iterable[str],
        source: str | None = None,
        target: str | None = None,
        *,
        html: bool = False,
        options: TranslateOptions | None = None,
    ) -> list[str]:
        """Translate many texts at the same time and return them in the same order.

        Args:
            texts: What to translate. Each text is translated on its own.
            source: Language of the texts, if it is another one than in `open`.
            target: Language to translate into, if it is another one than in `open`.
            html: The texts are HTML, see `translate`.
            options: Tone, gender and speed.
        """
        if isinstance(texts, str):
            raise TypeError("texts must be a list of strings, use translate for one string")
        return await self._run(list(texts), source, target, html, options)

    async def _run(
        self,
        texts: list[str],
        source: str | None,
        target: str | None,
        html: bool,
        options: TranslateOptions | None,
    ) -> list[str]:
        read, write, variant = self._languages(source, target)
        settings = _settings(html, options, variant)
        async with self._use(None, (read, False), (write, True)) as engine:
            return await _call(engine.translate(read, write, texts, settings))

    def stream(
        self,
        text: str,
        source: str | None = None,
        target: str | None = None,
        *,
        html: bool = False,
        options: TranslateOptions | None = None,
    ) -> Stream[Update]:
        """Translate a text and show it while it is made.

        A slow reader misses no words: the next update has everything that is new.

        Args:
            text: What to translate.
            source: Language of the text, if it is another one than in `open`.
            target: Language to translate into, if it is another one than in `open`.
            html: The text is HTML, see `translate`. Every update is well formed as well.
            options: Tone, gender and speed.
        """
        if not isinstance(text, str):
            raise TypeError(f"text must be a string, not {type(text).__name__}")
        read, write, variant = self._languages(source, target)
        settings = _settings(html, options, variant)

        async def updates() -> AsyncGenerator[Update, None]:
            async with self._use(None, (read, False), (write, True)) as engine:
                raw = engine.stream(read, write, text, settings)
                pieces: list[str] = []
                try:
                    while (news := await _call(raw.next())) is not None:
                        added, tail = news
                        pieces.append(added)
                        yield Update(pieces, tail)
                finally:
                    raw.stop()

        return Stream(updates())

    async def subtitles(
        self,
        recording: Recording,
        source: str | None = None,
        target: str | None = None,
        *,
        options: TranslateOptions | None = None,
    ) -> Subtitles:
        """Translate what aioasr heard in a recording, and keep the time of every sentence.

        The words are put together into sentences first, also over a short pause of the speaker, and
        a sentence is translated with the ones before it, so the translation knows the context.

        Args:
            recording: What `recognize` of aioasr returned.
            source: Language that was spoken. The default is the one that the recording names, and
                then the one in `open`.
            target: Language to translate into, if it is another one than in `open`.
            options: Tone, gender and speed.
        """
        source = source if source is not None else recording.language
        sentences = _sentences(recording.segments)
        if not sentences:  # Then the language may be unknown as well
            target = target if target is not None else self._target
            if target is None:
                raise LanguageError("name the target language, in this call or in aiomt.open")
            return Subtitles(_language(target)[1], ())
        variant = self._languages(source, target)[2]

        async def translate(texts: list[str]) -> list[str]:
            return await self._run(texts, source, target, False, options)

        return Subtitles(variant, await _translated(sentences, translate))

    def captions(
        self,
        speech: AsyncIterable[Any],
        source: str | None = None,
        target: str | None = None,
        *,
        drafts: bool = True,
        options: TranslateOptions | None = None,
    ) -> Stream[Caption]:
        """Translate speech while aioasr hears it.

        A slow reader does not fall behind the speaker: drafts that are out of date are left out,
        but never a final caption.

        Args:
            speech: What `stream` or `segments` of aioasr returned, or events that you send
                yourself. It is closed at the end.
            source: Language that is spoken, if it is another one than in `open`.
            target: Language to translate into, if it is another one than in `open`.
            drafts: Also translate what is being said right now, before the sentence ends.
            options: Tone, gender and speed. Drafts always use the fastest way, with a beam of 1.
        """
        self._languages(source, target)  # A wrong language is an error now and not in the loop
        quick = replace(options or _DEFAULT, beam=1)

        async def final(text: str) -> str:
            return await self.translate(text, source, target, options=options)

        async def draft(text: str) -> str:
            return await self.translate(text, source, target, options=quick)

        return Stream(_live(speech, final, draft if drafts else None))

    async def aclose(self) -> None:
        """Release the model. Calls that still run end with `ClosedError`."""
        if self._close_task is None:
            self._bind()
            self._closed = True
            self._close_task = asyncio.ensure_future(self._close())
        await _cleanup(self._close_task)

    async def _close(self) -> None:
        tasks = [load.task for load in self._loads.values() if not load.task.done()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if self._engine is not None:
            await _call(self._engine.close())


def _settings(html: bool, options: TranslateOptions | None, variant: str) -> _native.Options:
    options = options or _DEFAULT
    return (
        bool(html),
        options.beam,
        options.length_penalty,
        options.max_tokens,
        options._hints(),
        variant,
    )
