"""Subtitles and live captions, from words like those of aioasr."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from itertools import pairwise
from types import SimpleNamespace as Bag
from typing import Any

import pytest

import aiomt
from aiomt import _speech
from aiomt._speech import Caption, Subtitles


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float
    join: bool = False


@dataclass(frozen=True)
class Talk:
    language: str | None
    segments: tuple[Any, ...]


def said(text: str, start: float = 0.0, pace: float = 0.5) -> tuple[Word, ...]:
    """Each word takes the same time, and a fifth of it is silence."""
    return tuple(
        Word(word, start + i * pace, start + (i + 0.8) * pace)
        for i, word in enumerate(text.split())
    )


def segment(text: str, start: float = 0.0) -> Bag:
    return Bag(words=said(text, start), text=text)


def sentences(*segments: Bag) -> list[str]:
    return [_speech._heard(words) for words in _speech._sentences(segments)]


def subtitles(*texts: str, language: str = "en", start: float = 0.0) -> Subtitles:
    captions = []
    for text in texts:
        words = said(text, start)
        captions.append(_speech._caption(list(words), text))
        start = words[-1].end + 0.1
    return Subtitles(language, tuple(captions))


def cues(srt: str) -> list[tuple[float, float, list[str]]]:
    found = []
    for number, block in enumerate(srt.strip().split("\n\n"), 1):
        index, time, *lines = block.split("\n")
        assert int(index) == number
        parts = [int(part) for part in re.findall(r"\d+", time)]
        first, last = (h * 3600 + m * 60 + s + ms / 1000 for h, m, s, ms in (parts[:4], parts[4:]))
        found.append((first, last, lines))
    return found


def test_sentences_go_on_after_a_short_pause() -> None:
    assert sentences(segment("We walked home"), segment("before the rain.", 2)) == [
        "We walked home before the rain."
    ]
    assert sentences(segment("We walked home"), segment("Before the rain.", 9)) == [
        "We walked home",
        "Before the rain.",
    ]
    assert sentences(segment("Hi. Ask Dr. Smith or J. Doe! He said “Yes.” Good.")) == [
        "Hi.",
        "Ask Dr. Smith or J. Doe!",
        "He said “Yes.”",
        "Good.",
    ]
    assert sentences(segment("  ")) == sentences() == []


def test_sentences_are_translated_together() -> None:
    heard = _speech._sentences(
        (segment("Half of the boats were gone. They built new ones. Good."),)
    )
    asked: list[list[str]] = []

    def scenario(answer: str) -> list[str]:
        async def translate(texts: list[str]) -> list[str]:
            asked.append(texts)
            return [answer] if len(texts) == 1 else [text.upper() for text in texts]

        captions = asyncio.run(_speech._translated(heard, translate))
        assert [c.start for c in captions] == [words[0].start for words in heard]
        return [caption.text for caption in captions]

    assert scenario("Uno. Dos? ¡Tres!") == ["Uno.", "Dos?", "¡Tres!"]
    assert scenario("一。二？三") == ["一。", "二？", "三"]
    assert len(asked) == 2
    assert asked[0] == ["Half of the boats were gone. They built new ones. Good."]
    # Two sentences became one, so nobody knows which is which
    assert scenario("Uno y dos. Tres.") == [
        "HALF OF THE BOATS WERE GONE.",
        "THEY BUILT NEW ONES.",
        "GOOD.",
    ]
    long = _speech._sentences((segment("This is a sentence. " * 50),))
    assert len(_speech._groups(long)) == 4


def test_speech_without_full_stops_is_divided_at_pauses() -> None:
    parts = [segment("word " * 20, i * 10.0) for i in range(6)]
    found = sentences(*parts)
    assert len(found) == 2
    assert sum(len(text.split()) for text in found) == 120


def test_words_without_spaces() -> None:
    texts = ("你", "好。", "再", "见。")
    words = tuple(Word(text, i, i + 1, True) for i, text in enumerate(texts))
    assert sentences(Bag(words=words)) == ["你好。", "再见。"]


def test_cues_fit_the_screen() -> None:
    talk = subtitles(
        "Under certain conditions, you may hear the roar of the water rushing from the rock at a "
        "distance of half a mile, or even more, if the wind is right.",
        "Yes.",
        "No.",
        "That is all we know about it.",
    )
    for width, lines, seconds in ((42, 2, 7.0), (20, 1, 3.0), (30, 3, 5.0), (4, 1, 1.0)):
        found = cues(talk.to_srt(width=width, lines=lines, seconds=seconds))
        assert " ".join(row for *_, rows in found for row in rows) == talk.text
        assert all(len(rows) <= lines for *_, rows in found)
        assert all(len(row) <= width or " " not in row for *_, rows in found for row in rows)
        assert all(start < end <= start + seconds + 0.01 for start, end, _ in found)
        assert all(one[1] <= two[0] for one, two in pairwise(found))
    rows = cues(talk.to_srt())[0][2]
    assert len(rows) == 2
    assert abs(len(rows[0]) - len(rows[1])) < 12


def test_the_time_follows_the_pauses_of_the_speaker() -> None:
    words = [*said("One two"), *said("three four", 5.0)]
    caption = _speech._caption(words, "uno dos tres cuatro")
    found = cues(Subtitles("es", (caption,)).to_srt())
    assert [rows for *_, rows in found] == [["uno dos"], ["tres cuatro"]]
    assert found[0][0] == 0
    assert found[1][0] == pytest.approx(5.0, abs=0.3)


def test_wide_characters_and_marks() -> None:
    # ruff: noqa: RUF001
    text = "图书馆（安静）很早就开门了，我们在下雨之前走回家，然后用Python写了一个程序。" * 2
    talk = Subtitles("zh", (Caption(text, "", 0, 20), Caption("好。", "", 20, 21)))
    assert talk.text == text + "好。"
    found = cues(talk.to_srt())
    rows = [row for *_, rows in found for row in rows]
    assert "".join(rows) == talk.text
    assert all(_speech._columns(row) <= 42 for row in rows)
    assert not any(row[0] in "，。）" or row[-1] == "（" for row in rows)
    assert not any(re.search(r"^[a-z]|Pytho?$", row) for row in rows)
    # A mark stays with its letter, also in a script without spaces
    assert _speech._characters("กำลังเดินที่บ้าน")[-3:] == ["บ้", "า", "น"]


def test_formats() -> None:
    talk = Subtitles("en", (Caption("a < b & c", "", 3599.9996, 3601.5),))
    assert talk.to_srt() == "1\n01:00:00,000 --> 01:00:01,500\na < b & c\n"
    assert talk.to_vtt() == "WEBVTT\n\n01:00:00.000 --> 01:00:01.500\na &lt; b &amp; c\n"
    assert Subtitles("en", ()).to_srt() == Subtitles("en", ()).text == ""
    with pytest.raises(ValueError, match="positive"):
        talk.to_srt(width=0)


def test_a_silent_recording_needs_no_language() -> None:
    async def scenario() -> None:
        silent = Talk(None, ())
        assert await aiomt.open(target="pt-PT").subtitles(silent) == Subtitles("pt-PT", ())
        with pytest.raises(aiomt.LanguageError, match="target"):
            await aiomt.open().subtitles(silent)
        with pytest.raises(aiomt.LanguageError, match="same language"):
            await aiomt.open(target="en").subtitles(Talk("en", (segment("Hello."),)))

    asyncio.run(scenario())


def partial(text: str) -> Bag:
    return Bag(kind="partial", text=text, open=said(text), tail=())


def final(text: str) -> Bag:
    return Bag(kind="final", text=text, words=said(text))


def test_live_captions_keep_up() -> None:
    """Only the newest draft is translated, and no final caption is lost."""
    asked: list[str] = []

    said_all: asyncio.Event

    async def slow(text: str) -> str:
        asked.append(text)
        await said_all.wait()
        return text.upper()

    async def quick(text: str) -> str:
        asked.append(text)
        return text.upper()

    async def events(drafts: int) -> AsyncIterator[Bag]:
        for index in range(1, drafts + 1):
            yield partial("word " * index)
            while not asked:  # The first draft is being translated while the others arrive
                await asyncio.sleep(0)
        said_all.set()
        while len(asked) < min(drafts, 2):
            await asyncio.sleep(0)
        yield partial("")
        yield final("one")
        yield Bag(kind="turn_score", score=1.0)
        yield final("two")
        yield segment("three")
        yield Bag(kind="replace", text="one two three")

    async def scenario() -> None:
        nonlocal said_all
        said_all = asyncio.Event()
        found = [caption async for caption in _speech._live(events(20), slow, slow)]
        assert [c.text for c in found if c.final] == ["ONE", "TWO", "THREE"]
        assert asked == ["word", ("word " * 20).strip(), "one", "two", "three"]
        assert (found[0].heard, found[0].start, found[0].final) == ("word", 0.0, False)
        asked.clear()
        found = [caption async for caption in _speech._live(events(0), quick, None)]
        assert asked == ["one", "two", "three"]
        assert all(caption.final for caption in found)

    asyncio.run(asyncio.wait_for(scenario(), 30))


def test_live_captions_end_with_the_speech() -> None:
    closed: list[bool] = []

    async def same(text: str) -> str:
        return text

    async def broken() -> AsyncIterator[Bag]:
        yield final("one")
        raise OSError("the microphone is gone")

    async def endless() -> AsyncIterator[Bag]:
        try:
            while True:
                yield final("one")
                await asyncio.sleep(0)
        finally:
            closed.append(True)

    async def scenario() -> None:
        found = []
        with pytest.raises(OSError, match="microphone"):
            async for caption in _speech._live(broken(), same, same):
                found.append(caption.text)
        assert found == ["one"]
        async with aiomt.Stream(_speech._live(endless(), same, same)) as captions:
            async for _ in captions:
                break
        assert closed == [True]
        assert len(asyncio.all_tasks()) == 1

    asyncio.run(scenario())


def test_wrong_languages_are_an_error_before_the_loop() -> None:
    async def nothing() -> AsyncIterator[Bag]:
        yield final("one")

    with pytest.raises(aiomt.LanguageError, match="name the source"):
        aiomt.open(target="ar").captions(nothing())


def test_real_subtitles_and_captions(cache: aiomt.ModelCache) -> None:
    async def events() -> AsyncIterator[Bag]:
        yield partial("Good morning")
        await asyncio.sleep(0.5)
        yield final("Good morning! How are you?")

    async def scenario() -> None:
        async with aiomt.open(target="ar", cache=cache, download=False) as tr:
            heard = (segment("Good morning! We walked home"), segment("before the rain began.", 3))
            talk = await tr.subtitles(Talk("en", heard))
            assert talk.language == "ar"
            assert [c.heard for c in talk.captions] == [
                "Good morning!",
                "We walked home before the rain began.",
            ]
            assert "صباح" in talk.captions[0].text
            assert "المطر" in talk.text
            assert talk.captions[1].end == pytest.approx(heard[1].words[-1].end)
            assert "المطر" in talk.to_srt()
            found = [caption async for caption in tr.captions(events(), "en")]
            assert [caption.final for caption in found] == [False, True]
            assert all("صباح" in caption.text for caption in found)

    asyncio.run(scenario())


def test_with_aioasr() -> None:
    """The attributes that this package reads are still there in aioasr."""
    asr = pytest.importorskip("aioasr")
    words = (asr.Word("Good", 0.0, 0.4), asr.Word("morning!", 0.5, 1.0))
    talk = asr.Result("en", 1.0, (asr.Segment(words),))
    assert _speech._heard(_speech._sentences(talk.segments)[0]) == talk.text
    same: Any = lambda text: asyncio.sleep(0, text)  # noqa: E731

    async def events() -> AsyncIterator[Any]:
        yield asr.Partial(words[:1], words[1:])
        await asyncio.sleep(0.05)
        yield asr.Final(words)
        yield asr.TurnScore(1.0, 0.5)
        yield asr.Segment(words)

    async def scenario() -> None:
        found = [caption async for caption in _speech._live(events(), same, same)]
        assert [(c.final, c.text, c.end) for c in found] == [
            (False, "Good morning!", 1.0),
            (True, "Good morning!", 1.0),
            (True, "Good morning!", 1.0),
        ]

    asyncio.run(scenario())
