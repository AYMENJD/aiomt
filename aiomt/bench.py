"""Measure aiomt on this machine: `aiomt bench`."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import statistics
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

from . import _native
from . import open as open_model
from ._engine import Translator
from ._models import ModelCache
from ._types import TranslateOptions

_MESSAGE = "Hi! Are you coming to dinner tonight, or should we start without you?"
_TEXT = """\
The old library stood at the end of the street, between a bakery and a small park. Nobody knew \
exactly when it had been built, but the oldest people in town remembered it from their childhood.

Every morning at eight, Mrs. Weber opened the heavy wooden door and turned on the lights. She had \
worked there for thirty years, and she still liked the quiet hour before the first visitors came.

One day a letter arrived from the city council. The building was too expensive to repair, it said, \
and the books would be moved to a new center near the train station by the end of the year.

"We have two months," she told the students who came every afternoon. "If enough people sign, the \
council has to vote again." By the evening, the first hundred names were on the list.

The local newspaper wrote about it, then a radio station called. People who had moved away long \
ago sent money and told stories about the books that had changed their lives. In the end, the vote \
was not even close: the library stayed where it was, and the roof was repaired in the spring.
"""


@dataclass(frozen=True, slots=True)
class Report:
    """What one run measured. Speeds are words of the original per second.

    Args:
        system: Operating system and architecture.
        cpu: Processor name, when the system gives one.
        cores: CPUs this process may use.
        kernels: Instruction set the engine picked.
        python: Python version.
        languages: Source and target.
        load_ms: Time to load the model and both languages from disk.
        message_ms: Time to translate a chat message of 13 words.
        message_fast_ms: The same with `beam=1`.
        one_thread: Speed of a long text on a single thread.
        threads: Threads the default settings use.
        default: Speed of a long text with the default settings.
        busy_message_ms: Time to translate the message while a long text keeps all threads busy.
        loop_delay_ms: Longest delay of the asyncio event loop while translating.
        memory_mb: Peak memory of the process.
    """

    system: str
    cpu: str
    cores: int
    kernels: str
    python: str
    languages: tuple[str, str]
    load_ms: float
    message_ms: float
    message_fast_ms: float
    one_thread: float
    threads: int
    default: float
    busy_message_ms: float
    loop_delay_ms: float
    memory_mb: float | None

    def rows(self) -> list[tuple[str, str]]:
        """Label and value pairs for display."""
        memory = f"{self.memory_mb:.0f} MB" if self.memory_mb is not None else "unknown"
        return [
            ("System", self.system),
            ("Processor", f"{self.cpu} ({self.cores} CPUs, {self.kernels})"),
            ("Python", self.python),
            ("Languages", " to ".join(self.languages)),
            ("Model load", f"{self.load_ms:.0f} ms"),
            ("Chat message", f"{self.message_ms:.0f} ms"),
            ("Chat message, beam=1", f"{self.message_fast_ms:.0f} ms"),
            ("Chat message during a long text", f"{self.busy_message_ms:.0f} ms"),
            ("Long text, 1 thread", f"{self.one_thread:.0f} words/s"),
            (f"Long text, {self.threads} threads (default)", f"{self.default:.0f} words/s"),
            ("Longest event loop delay", f"{self.loop_delay_ms:.1f} ms"),
            ("Peak memory", memory),
        ]

    def markdown(self) -> str:
        """The report as a Markdown table."""
        lines = [f"| {label} | {value} |" for label, value in self.rows()]
        return "\n".join(["| | |", "| --- | --- |", *lines])


def _cores() -> int:
    if sys.platform != "win32" and hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def _cpu_name() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _peak_memory() -> float | None:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = (
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                ("peak", ctypes.c_size_t),
                ("rest", ctypes.c_size_t * 7),
            )

        counters = Counters(cb=ctypes.sizeof(Counters))
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        query = kernel.K32GetProcessMemoryInfo
        query.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        if not query(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return counters.peak / 1e6
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 1e6 if sys.platform == "darwin" else peak * 1024 / 1e6


async def _loop_delay(stop: asyncio.Event) -> float:
    worst = 0.0
    while not stop.is_set():
        due = perf_counter() + 0.005
        await asyncio.sleep(0.005)
        worst = max(worst, perf_counter() - due)
    return worst


async def _message(translator: Translator, text: str, beam: int, runs: int) -> float:
    options = TranslateOptions(beam=beam)
    times = []
    for _ in range(runs * 5):
        start = perf_counter()
        await translator.translate(text, options=options)
        times.append(perf_counter() - start)
    return statistics.median(times) * 1000


async def _speed(translator: Translator, text: str, runs: int) -> float:
    times = []
    for _ in range(runs):
        start = perf_counter()
        await translator.translate(text)
        times.append(perf_counter() - start)
    return len(text.split()) / statistics.median(times)


async def run(
    source: str = "en",
    target: str = "ar",
    *,
    text: str | None = None,
    cache: ModelCache | None = None,
    runs: int = 3,
) -> Report:
    """Benchmark a pair of languages.

    Args:
        source: Language of the text.
        target: Language to translate into.
        text: A text of some paragraphs. It is needed if the source is not English.
        cache: Where models are kept.
        runs: Translations of the long text to take the median of.
    """
    message = _MESSAGE if text is None else text.strip().splitlines()[0]
    text = _TEXT if text is None else text
    long = "\n".join([text] * max(1, -(-3000 // max(1, len(text.split())))))
    start = perf_counter()
    async with open_model(source, target, cache=cache, threads=1) as translator:
        load = perf_counter() - start
        await translator.translate(message)
        one = await _speed(translator, text, runs)

    async with open_model(source, target, cache=cache) as translator:
        await translator.translate(text)
        normal = await _message(translator, message, 4, runs)
        fast = await _message(translator, message, 1, runs)
        stop = asyncio.Event()
        timer = asyncio.create_task(_loop_delay(stop))
        default = await _speed(translator, long, runs)
        stop.set()
        delay = await timer
        book = asyncio.create_task(translator.translate("\n".join([long] * 20)))
        await asyncio.sleep(0.5)
        busy = await _message(translator, message, 4, 1)
        book.cancel()
        await asyncio.gather(book, return_exceptions=True)
        threads = translator.threads
    return Report(
        system=f"{platform.system()} {platform.machine()}",
        cpu=_cpu_name(),
        cores=_cores(),
        kernels=_native.KERNELS,
        python=platform.python_version(),
        languages=(source, target),
        load_ms=load * 1000,
        message_ms=normal,
        message_fast_ms=fast,
        one_thread=one,
        threads=threads,
        default=default,
        busy_message_ms=busy,
        loop_delay_ms=delay * 1000,
        memory_mb=_peak_memory(),
    )


def main(
    argv: Sequence[str] | None = None,
    prog: str = "python -m aiomt.bench",
    on_progress: Callable[[str, int, int], None] | None = None,
) -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(prog=prog, description="Measure aiomt on this machine.")
    parser.add_argument("source", nargs="?", default="en", metavar="FROM", help="default: en")
    parser.add_argument("target", nargs="?", default="ar", metavar="TO", help="default: ar")
    parser.add_argument("--text", type=Path, metavar="FILE", help="needed if FROM is not en")
    parser.add_argument("--runs", type=int, default=3)
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--json", action="store_true")
    form.add_argument("--markdown", action="store_true")
    # Older Pythons need this to accept the languages after an option
    args = parser.parse_intermixed_args(argv)
    if args.runs < 1:
        parser.error("--runs must be positive")
    text = args.text.read_text(encoding="utf-8") if args.text else None
    if text is None and args.source != "en":
        parser.error("pass a text in that language with --text")
    if text is not None and not text.strip():
        parser.error("the text is empty")

    async def measure() -> Report:
        cache = ModelCache(on_progress=on_progress)
        async with open_model(args.source, args.target, cache=cache):
            pass  # Fetch before timing the load
        return await run(args.source, args.target, text=text, cache=cache, runs=args.runs)

    report = asyncio.run(measure())
    if args.json:
        print(json.dumps(asdict(report), indent=2))
    elif args.markdown:
        print(report.markdown())
    else:
        width = max(len(label) for label, _ in report.rows())
        for label, value in report.rows():
            print(f"{label:<{width}}  {value}")


if __name__ == "__main__":
    main()
