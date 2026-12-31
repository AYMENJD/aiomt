"""Typed, asynchronous, on-device translation for Python."""

from __future__ import annotations

from . import _native
from ._engine import Stream, Translator
from ._errors import ClosedError, LanguageError, ModelError, ModelNotCachedError, MTError
from ._languages import LANGUAGES, NATIVE_NAMES, VARIANTS
from ._models import ModelCache
from ._speech import Caption, Recording, Subtitles
from ._types import Formality, Gender, PathInput, TranslateOptions, Update

__all__ = [
    "ENGINE_VERSION",
    "KERNELS",
    "LANGUAGES",
    "NATIVE_NAMES",
    "VARIANTS",
    "Caption",
    "ClosedError",
    "Formality",
    "Gender",
    "LanguageError",
    "MTError",
    "ModelCache",
    "ModelError",
    "ModelNotCachedError",
    "PathInput",
    "Recording",
    "Stream",
    "Subtitles",
    "TranslateOptions",
    "Translator",
    "Update",
    "open",
    "translate",
]

ENGINE_VERSION = _native.ENGINE_VERSION
"""Version of the TinyTranslate engine inside this package."""

KERNELS = _native.KERNELS
"""The code the engine picked for this processor, such as `avx2` or `neon`."""


def open(
    source: str | None = None,
    target: str | None = None,
    *,
    download: bool = True,
    cache: ModelCache | None = None,
    threads: int | None = None,
    max_loaded: int | None = None,
) -> Translator:
    """Keep a model for many translations. Every language is loaded once.

    `async with` loads it now and closes it at the end of the block. `await` loads it now and
    leaves closing to you, with `Translator.aclose`. Without either, it loads on first use.

    Args:
        source: Language of the texts: a code such as `en`, or a name such as `English`. Each
            call can name another one. Without it, every call has to.
        target: Language to translate into. It can be a variant, such as `pt-PT`, see
            `VARIANTS`. Each call can name another one.
        download: Allow downloads. With `False` a missing model raises `ModelNotCachedError`.
        cache: Where models are kept.
        threads: Threads that all translations share. The default is all CPUs that the program
            may use. A single text uses up to 4 of them.
        max_loaded: How many languages stay in memory, at about 12 MB each. A language that is
            both read and written counts twice. When it is full, the one that was not used for
            the longest time makes room. The default has no limit.
    """
    return Translator(source, target, download, cache, threads, max_loaded)


async def translate(
    text: str,
    source: str,
    target: str,
    *,
    html: bool = False,
    options: TranslateOptions | None = None,
    download: bool = True,
    cache: ModelCache | None = None,
) -> str:
    """Translate one text.

    The model is loaded for this call and closed after it, which costs time on every call. In a
    bot, a server or a loop, use `open` once and call `Translator.translate`.

    Args:
        text: What to translate.
        source: Language of the text, such as `en` or `English`.
        target: Language to translate into, such as `ar` or `pt-PT`.
        html: The text is HTML, such as that of Telegram. Tags move with their words, code stays as
            it is, and the result is always well formed.
        options: Tone, gender and speed.
        download: Allow downloads. With `False` a missing model raises `ModelNotCachedError`.
        cache: Where models are kept.
    """
    async with open(source, target, download=download, cache=cache) as translator:
        return await translator.translate(text, html=html, options=options)
