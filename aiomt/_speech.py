"""Speech that aioasr heard, as translated subtitles and live captions.

aioasr is not imported here. Its results come in as they are, and so can those of any other
recognizer that has the same attributes.
"""

from __future__ import annotations

import asyncio
import re
from bisect import bisect_left, bisect_right
from collections import deque
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NamedTuple, Protocol
from unicodedata import category, east_asian_width

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterable, Awaitable, Callable, Iterator

_SENTENCE_END = (".", "?", "!", "…", "。", "？", "！", "؟", "۔", "।", "։", "။", "።", "។")  # noqa: RUF001
_PAUSE_AFTER = (*_SENTENCE_END, ",", ";", ":", "،", "؛", "、", "，", "；", "：", "၊", "፣")  # noqa: RUF001
_CLOSING = "\"')]»”’」』）"  # noqa: RUF001
_TITLES = {"mr", "mrs", "ms", "dr", "prof", "st", "vs", "sr", "jr", "sra", "dra", "mme", "hr", "fr"}
_WITHOUT_SPACES = {"zh", "yue", "ja"}
_PAUSE = 1.0  # Seconds without speech after which a new cue starts
_SILENCE = 2.0  # Seconds after which a sentence does not go on
_LONG = 200  # Characters after which a pause ends a sentence that has no full stop
_CONTEXT = 300  # Characters that are translated together
_READING = 17  # Columns that people read in a second


class Recording(Protocol):
    """What was heard in a recording: a `Result` of aioasr, or anything with the same attributes."""

    @property
    def language(self) -> str | None:
        """Code of the language that was spoken."""
        ...

    @property
    def segments(self) -> tuple[Any, ...]:
        """Pieces of speech. Each has `words`, and a word has `text`, `start`, `end` and `join`."""
        ...


@dataclass(frozen=True, slots=True)
class Caption:
    """Something that was said, and its translation.

    Args:
        text: The translation.
        heard: What was said, in the language of the speaker.
        start: Second at which it starts.
        end: Second at which it ends.
        final: Whether it stays. A caption that is not final is replaced by the next one.
    """

    text: str
    heard: str
    start: float
    end: float
    final: bool = True
    # Where a share of the text is in time, as a share and a second for both ends of each word
    _shares: tuple[float, ...] = field(default=(0.0, 1.0), repr=False, compare=False)
    _times: tuple[float, ...] = field(default=(), repr=False, compare=False)

    def _at(self, share: float, end: bool) -> float:
        """The second of a place in the text. Between two words it is before or after the pause."""
        shares, times = self._shares, self._times or (self.start, self.end)
        index = (bisect_left if end else bisect_right)(shares, share)
        if index == 0 or index == len(shares):
            return times[max(index - 1, 0)]
        low, high = shares[index - 1], shares[index]
        part = (share - low) / (high - low) if high > low else 0.0
        return times[index - 1] + part * (times[index] - times[index - 1])


class _Unit(NamedTuple):
    """A piece of text that stays on one line."""

    text: str
    spaced: bool  # Whether a space is before it
    start: float
    end: float
    last: bool = False  # Of its sentence


def _columns(text: str) -> int:
    """How wide a text is. A Chinese character takes the place of two letters."""
    return sum(
        0 if category(c) in ("Mn", "Me", "Cf") else 2 if east_asian_width(c) in "WF" else 1
        for c in text
    )


def _characters(text: str) -> list[str]:
    """Divide a text without spaces where a line may break: not inside of a word in Latin letters,
    not before a mark or a full stop, and not after an opening bracket."""
    parts: list[str] = []
    for c in text:
        kind = category(c)
        before = parts[-1][-1] if parts else ""
        if before and (
            kind[0] == "M"
            or kind in ("Pe", "Pf", "Po", "Pd", "Cf")
            or category(before) in ("Ps", "Pi")
            or before in "\u200d\u17d2\u1039เแโใไເແໂໃໄ"  # Written before the letter they belong to
            or (c.isascii() and before.isascii())
        ):
            parts[-1] += c
        else:
            parts.append(c)
    return parts


def _units(caption: Caption, width: int) -> list[_Unit]:
    pieces: list[tuple[str, bool]] = []
    for word in caption.text.split():
        parts = [word] if _columns(word) <= width else _characters(word)
        pieces += [(part, index == 0) for index, part in enumerate(parts)]
    total = sum(len(text) for text, _ in pieces) or 1
    # Where the speaker is silent: the place in the text, and the seconds
    shares, times = caption._shares, caption._times
    silences = [
        (shares[i], times[i], times[i + 1])
        for i in range(1, len(times) - 1, 2)
        if times[i + 1] - times[i] > _PAUSE
    ]
    units, done = [], 0
    for text, spaced in pieces:
        middle = (done + len(text) / 2) / total
        start = caption._at(done / total, end=False)
        done += len(text)
        end = max(start, caption._at(done / total, end=True))
        for share, before, after in silences:  # A word is on one side of it
            if start < after and end > before:
                start, end = (start, before) if middle < share else (after, end)
        units.append(_Unit(text, spaced, start, end, done == total))
    return units


def _rows(units: list[_Unit], width: int) -> list[str]:
    """Fill lines up to a width."""
    rows: list[str] = []
    for unit in units:
        longer = rows[-1] + " " * unit.spaced + unit.text if rows else unit.text
        if rows and _columns(longer) <= width:
            rows[-1] = longer
        elif rows:
            rows.append(unit.text)
        else:
            rows = [longer]
    return rows


def _balanced(units: list[_Unit], width: int) -> list[str]:
    """As few lines as possible, all of a similar length."""
    rows = _rows(units, width)
    if len(rows) > 1:
        for narrow in range(sum(map(_columns, rows)) // len(rows), width):
            tighter = _rows(units, narrow)
            if len(tighter) == len(rows):
                return tighter
    return rows


def _cut(cue: list[_Unit], rest: list[_Unit], width: int, lines: int) -> int:
    """Where to divide a sentence that is too long for one cue."""
    places = range(len(cue), len(cue) // 2, -1)
    for i in places:  # The last comma is better than the middle of a phrase
        if cue[i - 1].text.rstrip(_CLOSING).endswith(_PAUSE_AFTER):
            return i
    if len(_rows(rest, width)) > lines:
        return len(cue)
    # No single word is left over for the next cue
    sizes = [_columns(unit.text) + unit.spaced for unit in [*cue, *rest]]
    return min(places, key=lambda i: abs(sum(sizes[:i]) - sum(sizes[i:])))


def _cues(
    captions: tuple[Caption, ...], width: int, lines: int, seconds: float
) -> Iterator[list[_Unit]]:
    """Divide sentences into cues that fit on the screen, where a sentence or a phrase ends."""
    cue: list[_Unit] = []
    for caption in captions:
        units = _units(caption, width)
        for index, unit in enumerate(units):
            if cue:
                pause = unit.start - cue[-1].end > _PAUSE
                if pause or (cue[-1].last and _columns(" ".join(_rows(cue, width))) >= width // 2):
                    yield cue
                    cue = []
            while cue and (
                unit.end - cue[0].start > seconds or len(_rows([*cue, unit], width)) > lines
            ):
                at = _cut(cue, units[index:], width, lines)
                yield cue[:at]
                cue = cue[at:]
            cue.append(unit)
    if cue:
        yield cue


def _clock(seconds: float, sep: str) -> str:
    whole, millis = divmod(max(0, round(seconds * 1000)), 1000)
    minutes, rest = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{rest:02d}{sep}{millis:03d}"


@dataclass(frozen=True, slots=True)
class Subtitles:
    """The translation of a recording. `Translator.subtitles` makes it.

    Args:
        language: Language of the translation.
        captions: The sentences in order, each with its time and what was said.
    """

    language: str
    captions: tuple[Caption, ...]

    @property
    def text(self) -> str:
        """The whole translation."""
        space = "" if self.language.partition("-")[0] in _WITHOUT_SPACES else " "
        return space.join(caption.text for caption in self.captions)

    def to_srt(self, *, width: int = 42, lines: int = 2, seconds: float = 7.0) -> str:
        """Return SubRip subtitles.

        Args:
            width: Longest line, in letters. A Chinese, Japanese or Korean character counts as two.
            lines: Lines a cue may have.
            seconds: Longest time a cue may stay on the screen.
        """
        return "\n".join(
            f"{index}\n{_clock(start, ',')} --> {_clock(end, ',')}\n{text}\n"
            for index, (start, end, text) in enumerate(self._timed(width, lines, seconds), 1)
        )

    def to_vtt(self, *, width: int = 42, lines: int = 2, seconds: float = 7.0) -> str:
        """Return WebVTT subtitles, for the `<track>` element of a web page.

        Args:
            width: Longest line, in letters. A Chinese, Japanese or Korean character counts as two.
            lines: Lines a cue may have.
            seconds: Longest time a cue may stay on the screen.
        """
        from html import escape

        return "WEBVTT\n\n" + "\n".join(
            f"{_clock(start, '.')} --> {_clock(end, '.')}\n{escape(text, quote=False)}\n"
            for start, end, text in self._timed(width, lines, seconds)
        )

    def _timed(self, width: int, lines: int, seconds: float) -> Iterator[tuple[float, float, str]]:
        if width < 1 or lines < 1 or seconds <= 0:
            raise ValueError("width, lines and seconds must be positive")
        cues = list(_cues(self.captions, width, lines, seconds))
        for index, cue in enumerate(cues):
            rows = _balanced(cue, width)
            start, end = cue[0].start, cue[-1].end
            # It stays until people have read it, if nobody speaks in the meantime
            wish = start + min(max(1.0, sum(map(_columns, rows)) / _READING), seconds)
            if index + 1 < len(cues):
                wish = min(wish, cues[index + 1][0].start)
            yield start, max(end, wish, start + 0.001), "\n".join(rows)


def _ends(word: str) -> bool:
    """Whether a sentence ends with this word. It does not after `Dr.` or the `J.` of a name."""
    word = word.rstrip(_CLOSING)
    if not word.endswith(_SENTENCE_END):
        return False
    name = word[:-1].lstrip("\"'([«“‘").lower()  # noqa: RUF001
    return not (word.endswith(".") and (name in _TITLES or (len(name) == 1 and name.isalpha())))


def _sentences(segments: tuple[Any, ...]) -> list[list[Any]]:
    """The words of each sentence. It may go on after a short pause, where a segment ends."""
    sentences: list[list[Any]] = [[]]
    size = 0
    for segment in segments:
        fresh = True
        for word in segment.words:
            if not word.text.strip():
                continue
            now = sentences[-1]
            if now and (
                word.start - now[-1].end > _SILENCE
                or _ends(now[-1].text.strip())
                or (fresh and size > _LONG)
            ):
                now, size = [], 0
                sentences.append(now)
            now.append(word)
            size += len(word.text)
            fresh = False
    return [sentence for sentence in sentences if sentence]


def _groups(sentences: list[list[Any]]) -> list[list[list[Any]]]:
    """Sentences to translate together. The model has to know the boats of the first sentence to
    translate "they built new ones" in the second."""
    groups: list[list[list[Any]]] = []
    size = 0
    for sentence in sentences:
        length = sum(len(word.text) + 1 for word in sentence)
        before = groups[-1][-1][-1] if groups else None
        if (
            before is None
            or not _ends(before.text.strip())
            or sentence[0].start - before.end > _SILENCE
            or size + length > _CONTEXT
        ):
            groups.append([])
            size = 0
        groups[-1].append(sentence)
        size += length
    return groups


def _divide(text: str) -> list[str]:
    """The sentences of a translation."""
    parts, start = [], 0
    for match in re.finditer(r"\S+?[。？！]+[»”’」』）]*|\S+", text):  # noqa: RUF001
        if _ends(match[0]):
            parts.append(text[start : match.end()].strip())
            start = match.end()
    return [*parts, rest] if (rest := text[start:].strip()) else parts


async def _translated(
    sentences: list[list[Any]], translate: Callable[[list[str]], Awaitable[list[str]]]
) -> tuple[Caption, ...]:
    groups = _groups(sentences)
    texts = await translate([_heard([w for part in group for w in part]) for group in groups])
    divided = [_divide(text) for text in texts]
    # Where two sentences became one or the other way around, each has to go on its own
    odd = [i for i, group in enumerate(groups) if len(divided[i]) != len(group)]
    alone = iter(await translate([_heard(part) for i in odd for part in groups[i]]) if odd else ())
    for i in odd:
        divided[i] = [next(alone) for _ in groups[i]]
    return tuple(
        _caption(sentence, text)
        for group, parts in zip(groups, divided, strict=True)
        for sentence, text in zip(group, parts, strict=True)
    )


def _heard(words: list[Any]) -> str:
    return "".join(
        word.text if index == 0 or getattr(word, "join", False) else " " + word.text
        for index, word in enumerate(words)
    ).strip()


def _caption(words: list[Any], text: str) -> Caption:
    sizes = [len(word.text.strip()) for word in words]
    total, done = sum(sizes), 0
    shares, times = [], []
    for word, size in zip(words, sizes, strict=True):
        shares += [done / total, (done + size) / total]
        times += [word.start, word.end]
        done += size
    return Caption(
        " ".join(text.split()),
        _heard(words),
        words[0].start,
        words[-1].end,
        True,
        tuple(shares),
        tuple(times),
    )


async def _live(
    speech: AsyncIterable[Any],
    translate: Callable[[str], Awaitable[str]],
    draft: Callable[[str], Awaitable[str]] | None,
) -> AsyncGenerator[Caption, None]:
    """Translate events while the next ones arrive. Every final one counts, and of the others only
    the newest, so the captions never fall behind the speaker."""
    finals: deque[Any] = deque()
    partial: Any = None
    done = False
    news = asyncio.Event()

    async def listen() -> None:
        nonlocal partial, done
        try:
            async for event in speech:
                kind = getattr(event, "kind", "final")  # A segment has no kind, and is final
                if kind == "final":
                    finals.append(event)
                    partial = None
                elif kind == "partial" and draft is not None:
                    partial = event
                else:
                    continue
                news.set()
        finally:
            done = True
            news.set()

    listener = asyncio.create_task(listen())
    shown = ""
    try:
        while not done:
            await news.wait()
            news.clear()
            while finals or partial is not None:
                final = bool(finals)
                event: Any = finals.popleft() if final else partial
                if not final:
                    partial = None
                heard = event.text.strip()
                if not heard or (not final and heard == shown):
                    continue
                text = await (translate if final or draft is None else draft)(heard)
                if not final and finals:
                    continue  # What it says is already certain, so the next caption is better
                shown = "" if final else heard
                words = getattr(event, "words", None) or [
                    *getattr(event, "open", ()),
                    *getattr(event, "tail", ()),
                ]
                start, end = (words[0].start, words[-1].end) if words else (0.0, 0.0)
                yield Caption(" ".join(text.split()), heard, start, end, final)
        await listener
    finally:
        listener.cancel()
        await asyncio.gather(listener, return_exceptions=True)
        if close := getattr(speech, "aclose", None):
            await close()
