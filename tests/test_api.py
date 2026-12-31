from __future__ import annotations

import asyncio
import gzip
import hashlib
import io
import os
import shutil
from pathlib import Path
from threading import get_ident
from typing import TYPE_CHECKING, get_type_hints
from urllib.error import HTTPError, URLError

import pytest

import aiomt
from aiomt import _models
from aiomt._languages import ALIASES, COUNTRIES

if TYPE_CHECKING:
    from collections.abc import Callable
    from threading import Event
    from urllib.request import Request


@pytest.mark.parametrize(
    ("given", "code"),
    [
        ("en", "en"),
        (" EN ", "en"),
        ("English", "en"),
        ("en-US", "en"),
        ("pt_br", "pt"),
        ("pt-PT", "pt-PT"),
        ("es-419", "es"),
        ("nb-NO", "no"),
        ("iw", "he"),
        ("farsi", "fa"),
        ("العربية", "ar"),
        ("Deutsch", "de"),
        ("TÜRKÇE", "tr"),
        ("中文", "zh"),
        ("zh-TW", "zh-Hant"),
        ("zh-Hans-CN", "zh"),
        ("Swiss German spelling", "de-CH"),
    ],
)
def test_languages_have_many_names(given: str, code: str) -> None:
    assert aiomt.open(given).source == code


@pytest.mark.parametrize(
    ("given", "hint"),
    [
        ("jp", "did you mean 'ja'"),
        ("Portugese", "did you mean 'pt'"),
        ("deutch", "did you mean 'de'"),
        ("no-such-language", "aiomt.LANGUAGES"),
        ("", "aiomt.LANGUAGES"),
    ],
)
def test_unknown_languages_get_a_hint(given: str, hint: str) -> None:
    with pytest.raises(aiomt.LanguageError, match=hint):
        aiomt.open(target=given)
    with pytest.raises(TypeError, match="not int"):
        aiomt.open(5)  # type: ignore[arg-type]


def test_catalog_is_complete() -> None:
    assert len(aiomt.LANGUAGES) == len(aiomt.NATIVE_NAMES) == 82
    for code in aiomt.LANGUAGES:
        for target in (False, True):
            assert all(name in _models._PACKS for name in _models._names(code, target))
    assert all(variant.partition("-")[0] in aiomt.LANGUAGES for variant in aiomt.VARIANTS)
    assert {*ALIASES.values()} <= {*aiomt.LANGUAGES, *aiomt.VARIANTS}
    assert {*COUNTRIES.values()} <= {*aiomt.LANGUAGES}
    assert not {*COUNTRIES} & {*_models._KNOWN}


def test_public_annotations_resolve_at_runtime() -> None:
    assert get_type_hints(aiomt.open)["cache"] == aiomt.ModelCache | None
    assert get_type_hints(aiomt.Translator.translate)["return"] is str
    assert get_type_hints(aiomt.TranslateOptions)["speaker"] == aiomt.Gender | None


def test_invalid_options() -> None:
    for options, match in (
        ({"beam": 0}, "beam"),
        ({"beam": 9}, "beam"),
        ({"length_penalty": float("nan")}, "length_penalty"),
        ({"max_tokens": -1}, "max_tokens"),
        ({"formality": "rude"}, "formality"),
        ({"speaker": "cat"}, "speaker"),
    ):
        with pytest.raises(ValueError, match=match):
            aiomt.TranslateOptions(**options)  # type: ignore[arg-type]
    for limits in ({"threads": 0}, {"threads": 1.5}, {"max_loaded": 1}):
        with pytest.raises(ValueError, match=next(iter(limits))):
            aiomt.open("en", "ar", **limits)  # type: ignore[arg-type]


def test_hints_are_different_bits() -> None:
    every = [
        aiomt.TranslateOptions(formality="formal"),
        aiomt.TranslateOptions(formality="informal"),
        aiomt.TranslateOptions(speaker="female"),
        aiomt.TranslateOptions(speaker="male"),
        aiomt.TranslateOptions(listener="female"),
        aiomt.TranslateOptions(listener="male"),
        aiomt.TranslateOptions(plural_you=True),
    ]
    assert sorted(options._hints() for options in every) == [1 << bit for bit in range(7)]
    assert aiomt.TranslateOptions()._hints() == 0


def test_updates_share_their_text() -> None:
    pieces = ["one "]
    first = aiomt.Update(pieces, "tw")
    pieces.append("two")
    second = aiomt.Update(pieces, "")
    assert (first.added, first.text, first.draft) == ("one ", "one ", "one tw")
    assert (second.added, second.text, second.draft) == ("two", "one two", "one two")
    assert repr(second) == "Update(added='two', tail='')"


def test_engine_reports_its_kernels() -> None:
    assert aiomt.KERNELS
    assert aiomt.ENGINE_VERSION


def test_offline_and_wrong_calls(tmp_path: Path) -> None:
    async def scenario() -> None:
        cache = aiomt.ModelCache(tmp_path / "models")
        with pytest.raises(aiomt.ModelNotCachedError, match="downloads are turned off"):
            await aiomt.open("en", "ar", cache=cache, download=False)
        with pytest.raises(aiomt.ModelNotCachedError):
            await aiomt.translate("Hello", "en", "ar", cache=cache, download=False)
        translator = aiomt.open(cache=cache, download=False)
        with pytest.raises(aiomt.LanguageError, match="name the source language"):
            await translator.translate("Hello", target="ar")
        with pytest.raises(aiomt.LanguageError, match="name the target language"):
            translator.stream("Hello", "en")
        with pytest.raises(aiomt.LanguageError, match="the same language"):
            await translator.translate("Hello", "en", "en-GB")
        with pytest.raises(TypeError, match="must be a string"):
            await translator.translate(b"Hello", "en", "ar")  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="list of strings"):
            await translator.translate_many("Hello", "en", "ar")
        with pytest.raises(aiomt.MTError, match="not loaded"):
            _ = translator.threads
        await translator.aclose()
        await translator.aclose()
        with pytest.raises(aiomt.ClosedError):
            await translator.translate("Hello", "en", "ar")
        assert not cache.root.exists()

    asyncio.run(asyncio.wait_for(scenario(), 15))


def test_cache_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AIOMT_CACHE", str(tmp_path / "here"))
    assert aiomt.ModelCache().root == tmp_path / "here"
    assert aiomt.ModelCache("there").root == Path("there")
    size = aiomt.ModelCache().size("en", "Arabic")
    assert size == sum(
        _models._PACKS[name][1]
        for name in ("core", "en", "en_in", "en_out", "ar", "ar_in", "ar_out")
    )


class Server:
    """Answers downloads from memory, and breaks off as often as a test wants."""

    def __init__(self, packs: dict[str, bytes]) -> None:
        self.files = {name: gzip.compress(content, mtime=0) for name, content in packs.items()}
        self.requests: list[tuple[str, str | None]] = []
        self.cuts: list[int | Exception] = []
        self.ranges = True

    def catalog(self) -> dict[str, tuple[str, int]]:
        return {
            name: (hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), len(data))
            for name, data in self.files.items()
        }

    def open(self, request: Request, timeout: float, context: object) -> io.BytesIO:
        name = request.full_url.rpartition("/")[2].removesuffix(".ttpack.gz")
        wanted = request.get_header("Range")
        self.requests.append((name, wanted))
        data = self.files[name]
        cut = self.cuts.pop(0) if self.cuts else len(data)
        if isinstance(cut, Exception):
            raise cut
        start = int(wanted[6:-1]) if wanted and self.ranges else 0
        answer = io.BytesIO(data[start : start + cut])
        answer.status = 206 if start else 200  # type: ignore[attr-defined]
        answer.geturl = lambda: request.full_url  # type: ignore[attr-defined]
        return answer


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Server:
    names = ("core", *_models._names("en", False), *_models._names("en", True))
    server = Server({name: f"{name} ".encode() * 5000 for name in names})
    monkeypatch.setattr(_models, "_PACKS", server.catalog())
    monkeypatch.setattr(_models, "_PAUSE", 0.0)
    monkeypatch.setattr("urllib.request.urlopen", server.open)
    return server


def content(cache: aiomt.ModelCache, name: str) -> bytes:
    return _models._place(cache.root, name).read_bytes()


def test_download_checks_and_keeps(server: Server, tmp_path: Path) -> None:
    async def scenario() -> None:
        seen: list[tuple[str, int, int]] = []
        threads = set()

        def progress(name: str, done: int, total: int) -> None:
            threads.add(get_ident())
            seen.append((name, done, total))

        cache = aiomt.ModelCache(tmp_path / "models", on_progress=progress)
        assert cache.size("en") == sum(size for _, size in _models._PACKS.values())
        await asyncio.gather(cache.download("en"), cache.download("English", "en-GB"))
        await asyncio.sleep(0)
        assert threads == {get_ident()}
        assert {name for name, done, total in seen if done == total} == set(server.files)
        assert content(cache, "en_in") == b"en_in " * 5000
        assert len(server.requests) == len(server.files)
        assert cache.size("en") == 0
        assert not list(cache.root.glob("*.part"))

        # A copy has other times, and a damaged file is fetched again
        copy = aiomt.ModelCache(tmp_path / "copy")
        shutil.copytree(cache.root, copy.root, copy_function=shutil.copyfile)
        assert copy.size("en") == 0
        place = _models._place(copy.root, "core")
        place.write_bytes(bytes(len(place.read_bytes())))
        os.utime(place, (0, 0))  # The clock of Windows is too slow to give it another time
        assert copy.size("en") == _models._PACKS["core"][1]
        await copy.download("en")
        assert content(copy, "core") == b"core " * 5000

    asyncio.run(asyncio.wait_for(scenario(), 30))


@pytest.mark.parametrize("ranges", [True, False])
def test_download_continues(server: Server, tmp_path: Path, ranges: bool) -> None:
    server.ranges = ranges
    server.cuts = [20, URLError("no route"), 60] if ranges else [20, URLError("no route")]
    cache = aiomt.ModelCache(tmp_path)
    asyncio.run(cache.download("en"))
    assert content(cache, "core") == b"core " * 5000
    assert server.requests[1] == ("core", "bytes=20-")


def test_download_says_when_it_is_complete(
    server: Server, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cache = aiomt.ModelCache(tmp_path)
    for _ in range(2):  # Only the first one has something to say
        asyncio.run(cache.download("en"))
    # Python shows warnings without any setup
    said = [record.message for record in caplog.records if record.levelname == "WARNING"]
    assert [message.split()[0] for message in said] == ["Downloading", "Downloaded"] * 2


def test_download_continues_in_the_next_run(server: Server, tmp_path: Path) -> None:
    cache = aiomt.ModelCache(tmp_path)
    server.cuts = [20, *(URLError("no route") for _ in range(20))]
    with pytest.raises(aiomt.ModelError, match="cannot download core, stopped at"):
        asyncio.run(cache.download("en"))
    server.cuts = []
    server.requests = []
    asyncio.run(cache.download("en"))
    assert server.requests[0] == ("core", "bytes=20-")
    assert content(cache, "core") == b"core " * 5000


def test_download_errors(server: Server, tmp_path: Path) -> None:
    cache = aiomt.ModelCache(tmp_path)
    server.cuts = [HTTPError("", 404, "Not Found", None, None)]  # type: ignore[arg-type]
    with pytest.raises(aiomt.ModelError, match="404"):
        asyncio.run(cache.download("en"))
    good = server.files["core"]
    server.files["core"] = bytes(len(good))
    with pytest.raises(aiomt.ModelError, match="damaged"):
        asyncio.run(cache.download("en"))
    server.files["core"] = good
    asyncio.run(cache.download("en"))
    assert content(cache, "core") == b"core " * 5000


def test_download_stops_when_cancelled(
    server: Server, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        loop = asyncio.get_running_loop()
        started = asyncio.Event()
        ended = asyncio.Event()

        def endless(name: str, part: Path, stop: Event, report: Callable[[int], None]) -> None:
            loop.call_soon_threadsafe(started.set)
            stop.wait(10)
            assert stop.is_set()
            loop.call_soon_threadsafe(ended.set)
            _models._check(stop)

        monkeypatch.setattr(_models, "_fetch", endless)
        task = asyncio.create_task(aiomt.ModelCache(tmp_path).download("en"))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await ended.wait()

    asyncio.run(asyncio.wait_for(scenario(), 15))


def test_files_that_are_no_model(server: Server, tmp_path: Path) -> None:
    async def scenario() -> None:
        with pytest.raises(aiomt.ModelError):
            await aiomt.open("en", cache=aiomt.ModelCache(tmp_path))

    asyncio.run(asyncio.wait_for(scenario(), 15))
