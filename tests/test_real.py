"""Tests with real translations between English and Arabic."""

from __future__ import annotations

import asyncio
import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pytest

import aiomt
from aiomt import bench

ARABIC = re.compile(r"[\u0600-\u06ff]")
RICH = (Path(__file__).parent / "fixtures" / "rich.html").read_text(encoding="utf-8")
SENTENCES = [
    "The train to the airport leaves in ten minutes, so please hurry up.",
    "My sister sent me a long letter about her new house by the sea.",
    "If you forget the password, open the settings and ask for a new one.",
    "We will meet the doctor tomorrow morning and talk about the results.",
]


def tags(text: str) -> list[str]:
    """All tags, after a look at whether they are well formed."""
    found = re.findall(r"</?[a-zA-Z][^>]*>", text)
    stack = []
    for tag in found:
        name = re.split(r"[\s>/]", tag.lstrip("</"))[0]
        if tag.startswith("</"):
            assert stack, text
            assert stack.pop() == name, text
        elif not tag.endswith("/>") and name not in ("br", "input"):
            stack.append(name)
    assert not stack, text
    return found


def dressed(sentence: str) -> Iterator[str]:
    """The sentence with one and two pairs of tags at many places."""
    words = sentence.split()
    pairs = [
        ("<b>", "</b>"),
        ('<a href="https://t.me/x?a=1&amp;b=2">', "</a>"),
        ("<code>", "</code>"),
    ]
    for i in range(0, len(words) - 2, 2):
        open_tag, close = pairs[i // 2 % 3]
        yield " ".join([*words[:i], open_tag + words[i], words[i + 1] + close, *words[i + 2 :]])
        outer = [*words[:i], "<tg-spoiler>" + words[i], open_tag + words[i + 1] + close]
        yield " ".join([*outer, words[i + 2] + "</tg-spoiler>", *words[i + 3 :]])


def test_translations(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache, threads=3) as tr:
            assert (tr.source, tr.target, tr.threads) == ("en", "ar", 3)
            hello = await tr.translate("Good morning!")
            assert "صباح" in hello
            assert await tr.translate("  Good morning!\n\n") == f"  {hello}\n\n"
            assert await tr.translate("") == ""
            assert await tr.translate(" \n") == " \n"
            many = await tr.translate_many(["Good morning!", "", *SENTENCES])
            assert many[:2] == [hello, ""]
            assert many[2:] == await asyncio.gather(*map(tr.translate, SENTENCES))
            back = await tr.translate("صباح الخير يا صديقي", "ar", "en-GB")
            assert "morning" in back.lower()
            fast = await tr.translate(SENTENCES[0], options=aiomt.TranslateOptions(beam=1))
            assert ARABIC.search(fast)
        with pytest.raises(aiomt.ClosedError):
            await tr.translate("Hello")

    asyncio.run(asyncio.wait_for(scenario(), 120))


def test_threads_do_not_change_the_words(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        book = "\n\n".join(SENTENCES * 10)
        results = set()
        for threads in (1, 2, 5):
            async with aiomt.open("en", "ar", cache=cache, threads=threads) as tr:
                results.update(await asyncio.gather(tr.translate(book), tr.translate(book)))
        assert len(results) == 1
        assert results.pop().count("\n\n") == book.count("\n\n")

    asyncio.run(asyncio.wait_for(scenario(), 120))


def test_hints_change_the_words(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache) as tr:
            she, he = [
                await tr.translate("I am happy.", options=aiomt.TranslateOptions(speaker=gender))
                for gender in ("female", "male")
            ]
            assert she != he

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_stream(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache) as tr:
            text = "\n".join(SENTENCES)
            whole = await tr.translate(text)
            updates = [update async for update in tr.stream(text)]
            assert len(updates) > 10
            assert "".join(update.added for update in updates) == whole
            assert updates[-1].text == updates[-1].draft == whole
            for update in updates:
                assert whole.startswith(update.text)
                assert update.draft == update.text + update.tail
            assert [update async for update in tr.stream("")] == []
            async with tr.stream(text) as part:
                await anext(part)
            assert await tr.translate(text) == whole

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_html_is_always_well_formed(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache) as tr:
            texts = [text for sentence in SENTENCES for text in dressed(sentence)]
            results = await tr.translate_many(texts, html=True)
            kept = sum(
                Counter(tags(a)) == Counter(tags(b)) for a, b in zip(texts, results, strict=True)
            )
            assert kept >= len(texts) * 0.9
            for text in texts[:6]:
                async for update in tr.stream(text, html=True):
                    tags(update.draft)
            signs = await tr.translate("Is 3 &lt; 5 &amp; 7 &gt; 2 <b>true</b>?", html=True)
            assert "&lt;" in signs
            assert "&amp;" in signs
            code = "<pre>a  &lt; b</pre>"
            assert code in await tr.translate(f"Look at this:\n{code}\nIt works.", html=True)

    asyncio.run(asyncio.wait_for(scenario(), 120))


def test_rich_messages_of_telegram(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache) as tr:
            result = await tr.translate(RICH, html=True)
        assert tags(result) == tags(RICH)
        assert ARABIC.search(result)
        assert "<tg-math>x^2 + y^2</tg-math>" in result
        assert "<td>42</td>" in result

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_many_tasks_and_languages(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        tr = aiomt.open(cache=cache, threads=4, max_loaded=2)
        try:
            for _ in range(2):  # Every direction pushes the other one out
                arabic = await asyncio.gather(*(tr.translate(s, "en", "ar") for s in SENTENCES))
                english = await asyncio.gather(*(tr.translate(s, "ar", "en") for s in arabic))
                assert all(ARABIC.search(s) for s in arabic)
                assert not any(ARABIC.search(s) for s in english)
        finally:
            await tr.aclose()

    asyncio.run(asyncio.wait_for(scenario(), 120))


def test_a_message_overtakes_a_book(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        async with aiomt.open("en", "ar", cache=cache, threads=2) as tr:
            book = asyncio.create_task(tr.translate("\n".join(SENTENCES * 100)))
            await asyncio.sleep(0.2)
            assert await tr.translate("Good morning!")
            assert not book.done()
            book.cancel()
            with pytest.raises(asyncio.CancelledError):
                await book
            assert await tr.translate("Good morning!")

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_closing_ends_what_runs(cache: aiomt.ModelCache) -> None:
    async def scenario() -> None:
        tr = await aiomt.open("en", "ar", cache=cache)
        calls = [asyncio.create_task(tr.translate("\n".join(SENTENCES * 50))) for _ in range(3)]
        await asyncio.sleep(0.1)
        await tr.aclose()
        ends = await asyncio.gather(*calls, return_exceptions=True)
        assert all(isinstance(end, aiomt.ClosedError) for end in ends)

    asyncio.run(asyncio.wait_for(scenario(), 60))


def test_another_event_loop(cache: aiomt.ModelCache) -> None:
    tr = aiomt.open("en", "ar", cache=cache)
    first = asyncio.run(tr.translate("Good morning!"))
    assert asyncio.run(tr.translate("Good morning!")) == first
    asyncio.run(tr.aclose())


def test_bench(cache: aiomt.ModelCache, capsys: pytest.CaptureFixture[str]) -> None:
    report = asyncio.run(bench.run(text="\n".join(SENTENCES), cache=cache, runs=1))
    assert report.default > 0
    assert report.markdown().startswith("| | |")
    assert json.dumps(report.rows())
