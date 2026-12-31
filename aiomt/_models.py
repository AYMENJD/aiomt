"""Pinned model catalog and on-disk model files."""

from __future__ import annotations

import asyncio
import errno
import gzip
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable
from contextlib import closing, contextmanager, suppress
from difflib import get_close_matches
from importlib.resources import files
from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING, TypeAlias

from ._errors import LanguageError, ModelError, ModelNotCachedError
from ._languages import ALIASES, COUNTRIES, LANGUAGES, NATIVE_NAMES, VARIANTS
from ._types import PathInput

if TYPE_CHECKING:
    import ssl
    from collections.abc import Generator, Iterable
    from typing import TypeVar

    T = TypeVar("T")

Progress: TypeAlias = Callable[[str, int, int], None]

_log = logging.getLogger("aiomt")
_BLOCK = 256 * 1024
_CHUNK = 64 * 1024  # Small, to show progress on a slow connection
_RETRIES = 5
_PAUSE = 1.0
_LIMIT = 128 * 1024 * 1024

_catalog = json.loads(files("aiomt").joinpath("_catalog.json").read_text(encoding="utf-8"))
_REVISION: str = _catalog["revision"]
_PACKS: dict[str, tuple[str, int]] = _catalog["packs"]
_BASE = f"https://raw.githubusercontent.com/dkaraush/tinytranslate/{_REVISION}/models"
_KNOWN = {code.lower(): code for code in (*LANGUAGES, *VARIANTS)} | ALIASES
_NAMES = (*LANGUAGES.items(), *NATIVE_NAMES.items(), *VARIANTS.items())
_KNOWN |= {name.lower(): code for code, name in _NAMES}


class _Broken(Exception):
    """The connection failed, and it is worth another try."""


def _language(language: str) -> tuple[str, str]:
    """The code of a language and its variant, which is the same code if there is none.

    Codes, English and native names, and codes with any region or script are understood.
    """
    if not isinstance(language, str):
        raise TypeError(f"a language is a string such as 'en', not {type(language).__name__}")
    wanted = language.strip().replace("_", "-").lower()
    # `en-US` is `en`, but `no-such-language` is not `no`
    region = re.fullmatch(r"([a-z]{2,3})(?:-[a-z]{4})?(?:-(?:[a-z]{2}|[0-9]{3}))?", wanted)
    for form in (wanted, region[1]) if region else (wanted,):
        if found := _KNOWN.get(form):
            return found.partition("-")[0], found
    close = get_close_matches(wanted, _KNOWN, n=1)
    code = COUNTRIES.get(wanted) or (_KNOWN[close[0]] if close else None)
    name = {**LANGUAGES, **VARIANTS}[code] if code else ""
    hint = f"did you mean {code!r} ({name})?" if code else "see aiomt.LANGUAGES"
    raise LanguageError(f"unknown language {language!r}, {hint}")


def _names(code: str, target: bool) -> tuple[str, str]:
    """The files to read a language, or to write it."""
    return code, f"{code}_out" if target else f"{code}_in"


def _default_root() -> Path:
    if folder := os.environ.get("AIOMT_CACHE"):
        return Path(folder).expanduser()
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "aiomt" / "Cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "aiomt"
    return Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "aiomt"


async def _background(work: Callable[[Event], T]) -> T:
    """Give blocking I/O a cooperative stop flag and wait for its cleanup."""
    stop = Event()
    task = asyncio.create_task(asyncio.to_thread(work, stop))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        stop.set()
        await asyncio.gather(task, return_exceptions=True)
        raise


def _check(stop: Event) -> None:
    if stop.is_set():
        raise ModelError("the download was cancelled")


@contextmanager
def _lock(path: Path, stop: Event) -> Generator[None, None, None]:
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            while True:
                _check(stop)
                handle.seek(0)
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError as error:
                    if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    stop.wait(0.05)
                else:
                    break
        else:
            import fcntl

            while True:
                _check(stop)
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    stop.wait(0.05)
                else:
                    break
        yield


def _mark(path: Path, digest: str, marker: Path) -> None:
    """Note what a checked file looks like, so the next start does not have to read it."""
    stat = path.stat()
    with tempfile.TemporaryDirectory(dir=marker.parent, prefix=".mark-") as work:
        stage = Path(work) / marker.name
        stage.write_text(json.dumps([stat.st_size, stat.st_mtime_ns, digest]), encoding="utf-8")
        stage.replace(marker)


def _cached(path: Path, marker: Path) -> bool:
    try:
        stat = path.stat()
        size, changed, digest = json.loads(marker.read_text(encoding="utf-8"))
        if stat.st_size != size:
            return False
        if stat.st_mtime_ns == changed:
            return True
        # Copies, archives and container images change the time, so look at the content
        sha = hashlib.sha256()
        with path.open("rb") as file:
            while block := file.read(_BLOCK):
                sha.update(block)
        if sha.hexdigest() != digest:
            return False
        with suppress(OSError):  # The folder may be read-only
            _mark(path, digest, marker)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _unpack(source: Path, dest: Path, stop: Event, limit: int) -> str:
    """Unpack a gzip file and return the SHA-256 of its content."""
    total = 0
    digest = hashlib.sha256()
    try:
        with gzip.open(source, "rb") as compressed, dest.open("wb") as output:
            while block := compressed.read(_BLOCK):
                _check(stop)
                total += len(block)
                if total > limit:
                    raise ModelError(f"{source.name}: decompressed data exceeds expected limit")
                digest.update(block)
                output.write(block)
    except (OSError, EOFError) as err:
        raise ModelError(f"cannot unpack {source.name}: {err}") from err
    return digest.hexdigest()


def _blocks(url: str, start: int, context: ssl.SSLContext) -> Generator[bytes, None, None]:
    """Read a file from the network, from a byte on. It ends early if the connection breaks."""
    from http.client import HTTPException
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    request = Request(url, headers={"Range": f"bytes={start}-"} if start else {})
    try:
        with urlopen(request, timeout=20, context=context) as response:
            if not response.geturl().lower().startswith("https://"):
                raise ModelError("model download redirected to a non-HTTPS URL")
            skip = 0 if response.status == 206 else start  # The server sent it from the beginning
            while block := response.read(_CHUNK):
                if skip < len(block):
                    yield block[skip:]
                skip = max(0, skip - len(block))
    except HTTPError as error:
        if error.code < 500 and error.code not in (408, 429):
            raise ModelError(f"the server answered {error.code} {error.reason}") from error
        raise _Broken(str(error)) from error
    except (OSError, HTTPException) as error:
        raise _Broken(str(error) or type(error).__name__) from error


def _fetch(name: str, part: Path, stop: Event, report: Callable[[int], None]) -> None:
    """Download into `part`, after what an earlier try left there."""
    # Import on download only. Translating is possible on Python builds without ssl.
    import ssl

    context = ssl.create_default_context()
    expected, total = _PACKS[name]
    # The catalog has the names that Git gives to files, which are made like this
    digest = hashlib.sha1(b"blob %d\0" % total, usedforsecurity=False)
    done = 0
    if part.exists():
        with part.open("rb") as file:
            while block := file.read(_BLOCK):
                digest.update(block)
                done += len(block)
    kept = done
    arrived = False
    failures = 0
    with part.open("ab") as file:
        report(done)
        while done < total:
            reason = "the connection was closed"
            try:
                with closing(_blocks(f"{_BASE}/{name}.ttpack.gz", done, context)) as blocks:
                    for block in blocks:
                        _check(stop)
                        file.write(block)
                        digest.update(block)
                        done += len(block)
                        arrived, failures = True, 0
                        if done > total:
                            break
                        report(done)
            except _Broken as error:
                reason = str(error)
            if done < total:
                failures += 1
                if not arrived or failures > _RETRIES:
                    raise ModelError(
                        f"cannot download {name}, "
                        f"stopped at {done / 1e6:.1f} of {total / 1e6:.1f} MB: {reason}"
                    )
                _log.info("Connection lost, trying again: %s", reason)
                stop.wait(_PAUSE * 2 ** (failures - 1))
                _check(stop)
    if done == total and digest.hexdigest() == expected:
        return
    part.unlink()
    if kept:  # The old part may be the damaged one
        return _fetch(name, part, stop, report)
    raise ModelError(f"the downloaded file {name} is damaged")


def _place(root: Path, name: str) -> Path:
    """Where a file is kept. New versions of it get a new name, so an update cannot mix them."""
    return root / f"{name}-{_PACKS[name][0][:12]}.ttpack"


def _ready(path: Path) -> bool:
    return _cached(path, path.with_suffix(".json"))


def _prepare(root: Path, name: str, stop: Event, report: Progress) -> None:
    path = _place(root, name)
    with _lock(path.with_suffix(".lock"), stop):
        if _ready(path):
            return
        total = _PACKS[name][1]
        part = path.with_suffix(".part")
        if part.exists() and part.stat().st_size > total:
            part.unlink()
        _fetch(name, part, stop, lambda done: report(name, done, total))
        with tempfile.TemporaryDirectory(dir=root, prefix=".unpack-") as work:
            stage = Path(work) / path.name
            digest = _unpack(part, stage, stop, _LIMIT)
            _check(stop)
            stage.replace(path)
            _mark(path, digest, path.with_suffix(".json"))
        part.unlink()


def _get(
    root: Path, what: str, names: Iterable[str], download: bool, stop: Event, report: Progress
) -> list[Path]:
    paths = {name: _place(root, name) for name in names}
    missing = [name for name, path in paths.items() if not _ready(path)]
    if missing and not download:
        raise ModelNotCachedError(f"{what} is missing from {root} and downloads are turned off")
    if missing:
        size = sum(_PACKS[name][1] for name in missing)
        # Warnings, because Python shows nothing below that unless a program asks for it, and a
        # first run that waits in silence looks broken
        _log.warning("Downloading %s (%.1f MB) to %s, only this once", what, size / 1e6, root)
        began = time.monotonic()
        try:
            root.mkdir(parents=True, exist_ok=True)
            for name in missing:
                _prepare(root, name, stop, report)
        except (OSError, ImportError, ValueError) as error:
            raise ModelError(f"cannot prepare {what}: {error}") from error
        _log.warning("Downloaded %s in %.1f s", what, time.monotonic() - began)
    return list(paths.values())


class ModelCache:
    """The folder that downloaded models are kept in.

    Every download is checked before it is used, and processes that need the same model wait
    for one download. A download that breaks off continues where it stopped, also in the next
    run.

    Args:
        root: Folder for the models. The default is the environment variable `AIOMT_CACHE`,
            or else the cache folder of the user.
        on_progress: Called in your event loop while a file is downloaded, with its name,
            the bytes that are there and the bytes in total.
    """

    def __init__(
        self, root: PathInput | None = None, *, on_progress: Progress | None = None
    ) -> None:
        self.root = Path(root).expanduser() if root is not None else _default_root()
        self._on_progress = on_progress

    def size(self, *languages: str) -> int:
        """Bytes that `download` still has to fetch for these languages."""
        names = {"core"}
        for language in languages:
            code, _ = _language(language)
            names.update(_names(code, False), _names(code, True))
        return sum(_PACKS[name][1] for name in names if not _ready(_place(self.root, name)))

    async def download(self, *languages: str) -> None:
        """Download all that is needed to translate between these languages, in any direction.

        Args:
            languages: Codes or names, such as `en` or `English`.
        """
        codes = dict.fromkeys(_language(language)[0] for language in languages)
        await self._core(True)
        for code in codes:
            await self._files(LANGUAGES[code], (*_names(code, False), *_names(code, True)), True)

    async def _core(self, download: bool) -> Path:
        return (await self._files("the shared model", ("core",), download))[0]

    async def _side(self, code: str, target: bool, download: bool) -> list[Path]:
        what = f"{LANGUAGES[code]} as {'target' if target else 'source'}"
        return await self._files(what, _names(code, target), download)

    async def _files(self, what: str, names: tuple[str, ...], download: bool) -> list[Path]:
        call = self._on_progress
        loop = asyncio.get_running_loop()

        def report(name: str, done: int, total: int) -> None:
            if call is not None:
                loop.call_soon_threadsafe(call, name, done, total)

        return await _background(lambda stop: _get(self.root, what, names, download, stop, report))
