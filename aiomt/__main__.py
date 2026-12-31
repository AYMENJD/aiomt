"""The command `aiomt`, which is also `python -m aiomt`."""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from collections.abc import Callable, Sequence
from importlib.metadata import version
from pathlib import Path

import aiomt as mt
from aiomt._models import _language

_COMMANDS = """\
commands:
  aiomt languages         list the languages and their codes
  aiomt speech            translate a recording or a video, also into subtitles
  aiomt download en ar    download languages now, to work offline later
  aiomt bench             measure the speed of this machine

examples:
  aiomt en ar "Good morning"
  aiomt en ar < letter.txt
  aiomt en pt-PT -i book.txt -o livro.txt
  aiomt en ar             type lines and read their translation
  aiomt speech en ar talk.mp4 -o talk.srt
"""


def _explain(error: Exception) -> str:
    """Say what to do in terms of the command and not of the library."""
    if isinstance(error, mt.ModelNotCachedError):
        return f"{str(error).partition(' and downloads')[0]}, get it with `aiomt download`"
    if isinstance(error, UnicodeDecodeError):
        return "the text is not UTF-8"
    if isinstance(error, OSError) and error.strerror:
        return f"{error.filename}: {error.strerror}" if error.filename else error.strerror
    return str(error).replace("aiomt.LANGUAGES", "`aiomt languages`")


class _Status(logging.Handler):
    """Messages on stderr, and a line for the running downloads if a person can see it."""

    _line = ""

    def __init__(self) -> None:
        super().__init__()
        self._running: dict[str, tuple[int, int]] = {}

    def _draw(self, line: str) -> None:
        if line != self._line:
            # Spaces instead of an escape code, which old consoles of Windows would print
            print(f"\r{line:<{len(self._line)}}", end="" if line else "\r", file=sys.stderr)
            sys.stderr.flush()
            self._line = line

    def progress(self, name: str, done: int, total: int) -> None:
        self._running[name] = done, total
        done, total = (sum(column) for column in zip(*self._running.values(), strict=True))
        if done >= total:
            self._running.clear()
        if sys.stderr.isatty():
            line = f"{done * 100 // total}% of {total / 1e6:.1f} MB" if done < total else ""
            self._draw(line)

    def clear(self) -> None:
        self._draw("")

    def say(self, message: str) -> None:
        self._draw("")
        print(message, file=sys.stderr)

    def emit(self, record: logging.LogRecord) -> None:
        self.say(record.getMessage())


_status = _Status()


def _options(args: argparse.Namespace) -> mt.TranslateOptions:
    return mt.TranslateOptions(
        beam=args.beam,
        formality=args.tone,
        speaker=args.speaker,
        listener=args.listener,
        plural_you=args.plural,
    )


async def _show(translator: mt.Translator, text: str, args: argparse.Namespace) -> None:
    """Print a translation as fast as its words are certain."""
    end = "\n"
    async with translator.stream(text, html=args.html, options=_options(args)) as updates:
        async for update in updates:
            if update.added:
                print(update.added, end="", flush=True)
                end = "" if update.added.endswith("\n") else "\n"
    print(end=end, flush=True)


def _open(args: argparse.Namespace) -> mt.Translator:
    return mt.open(
        args.source,
        args.target,
        download=not args.offline,
        cache=mt.ModelCache(args.cache, on_progress=_status.progress),
        threads=args.threads,
    )


async def _translate(args: argparse.Namespace) -> int:
    async with _open(args) as translator:
        if not args.text and args.input is None and sys.stdin.isatty():
            while line := await asyncio.to_thread(sys.stdin.readline):
                if line.strip():
                    await _show(translator, line.strip(), args)
            return 0
        text = " ".join(args.text)
        if not args.text:
            raw = Path(args.input).read_bytes() if args.input else sys.stdin.buffer.read()
            text = raw.decode("utf-8-sig")
        if args.output is None:
            await _show(translator, text, args)
        else:
            result = await translator.translate(text, html=args.html, options=_options(args))
            Path(args.output).write_bytes(result.encode())
    return 0


def _number(low: int, high: int) -> Callable[[str], int]:
    def number(value: str) -> int:
        result = int(value)
        if not low <= result <= high:
            raise ValueError
        return result

    number.__name__ = f"number from {low} to {high}"  # argparse puts it into its message
    return number


def _cache_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--cache", metavar="FOLDER", help="keep the models in this folder")


def _translation_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--tone", choices=("formal", "informal"), help="how to address the reader")
    parser.add_argument("--speaker", choices=("female", "male"), help="who says I")
    parser.add_argument("--listener", choices=("female", "male"), help="who is spoken to")
    parser.add_argument("--plural", action="store_true", help='"you" are several people')
    parser.add_argument("--beam", type=_number(1, 8), default=4, help="1 is fastest (default: 4)")
    parser.add_argument("--threads", type=_number(1, 256), help="default: all CPUs")
    _cache_option(parser)
    parser.add_argument("--offline", action="store_true", help="never download a model")


def _text(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aiomt",
        description="Translate text on this machine.",
        epilog=_COMMANDS,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", metavar="FROM", help="language of the text, such as en")
    parser.add_argument("target", metavar="TO", help="language to translate into, such as ar")
    parser.add_argument("text", nargs="*", metavar="TEXT", help="default: read standard input")
    parser.add_argument("-i", "--input", metavar="FILE", help="translate this text file")
    parser.add_argument("-o", "--output", metavar="FILE", help="write into this file")
    parser.add_argument("--html", action="store_true", help="the text is HTML, such as Telegram's")
    _translation_options(parser)
    parser.add_argument("--version", action="version", version=f"aiomt {version('aiomt')}")
    # Older Pythons need this to accept a text after an option
    args = parser.parse_intermixed_args(argv)
    if args.text and args.input:
        parser.error("pass a text or --input, not both")
    if args.output and not args.text and not args.input and sys.stdin.isatty():
        parser.error("--output needs a text or --input")
    if args.input and args.output and Path(args.input).resolve() == Path(args.output).resolve():
        parser.error("--output would overwrite the text")
    return asyncio.run(_translate(args))


async def _hear(args: argparse.Namespace) -> None:
    import aioasr as asr

    listening = asr.open(
        language=_language(args.source)[0],
        download=not args.offline,
        cache=asr.ModelCache(args.cache, on_progress=_status.progress),
    )
    async with listening as speech, _open(args) as translator:
        options = _options(args)
        if args.output is None:
            async with translator.captions(speech.segments(args.file), options=options) as captions:
                async for caption in captions:
                    print(caption.text, flush=True)
            return
        talk = await speech.recognize(args.file)
        subtitles = await translator.subtitles(talk, args.source, options=options)
    forms = {".srt": subtitles.to_srt, ".vtt": subtitles.to_vtt}
    form = forms.get(Path(args.output).suffix.lower())
    Path(args.output).write_bytes((form() if form else subtitles.text + "\n").encode())


def _speech(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aiomt speech",
        description="Translate a recording or a video. aioasr writes down what is said.",
    )
    parser.add_argument("source", metavar="FROM", help="language that is spoken, such as en")
    parser.add_argument("target", metavar="TO", help="language to translate into, such as ar")
    parser.add_argument("file", metavar="FILE", help="recording or video, such as talk.mp4")
    parser.add_argument(
        "-o", "--output", metavar="FILE", help="write subtitles into .srt or .vtt, or text"
    )
    _translation_options(parser)
    args = parser.parse_args(argv)
    if args.output and Path(args.output).resolve() == Path(args.file).resolve():
        parser.error("--output would overwrite the recording")
    if args.output and not Path(args.output).absolute().parent.is_dir():
        parser.error("the folder of --output does not exist")  # Before the long work
    try:
        import aioasr
    except ImportError:
        _status.say('aiomt: speech needs aioasr, get it with `pip install "aiomt[speech]"`')
        return 1
    log = logging.getLogger("aioasr")
    log.addHandler(_status)
    log.setLevel(logging.INFO)
    try:
        asyncio.run(_hear(args))
    except aioasr.ModelNotCachedError as error:
        name = str(error).partition(" is missing")[0]
        code = _language(args.source)[0]
        _status.say(
            f"aiomt: the speech model {name} is missing, get it with `aioasr download {code}`"
        )
        return 1
    except aioasr.ASRError as error:
        _status.say(f"aiomt: {str(error).replace('aioasr.LANGUAGES', '`aioasr languages`')}")
        return 1
    finally:
        log.removeHandler(_status)
    return 0


def _languages(argv: Sequence[str]) -> int:
    argparse.ArgumentParser(
        prog="aiomt languages", description="List the languages and their codes."
    ).parse_args(argv)
    for code, name in mt.LANGUAGES.items():
        native = mt.NATIVE_NAMES[code]
        print(f"{code:<8} {name}" + (f" ({native})" if native != name else ""))
        for variant, form in mt.VARIANTS.items():
            if variant.startswith(f"{code}-"):
                print(f"  {variant:<8} {form}")
    return 0


def _download(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="aiomt download", description="Download languages now, to work offline later."
    )
    parser.add_argument("languages", nargs="+", metavar="LANGUAGE", help="such as en")
    _cache_option(parser)
    args = parser.parse_args(argv)
    cache = mt.ModelCache(args.cache, on_progress=_status.progress)
    asyncio.run(cache.download(*args.languages))
    print(f"Ready in {cache.root}")
    return 0


def _bench(argv: Sequence[str]) -> int:
    from .bench import main as bench

    bench(argv, prog="aiomt bench", on_progress=_status.progress)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command and return its exit code."""
    argv = sys.argv[1:] if argv is None else argv
    if os.name == "nt" and not sys.stdout.isatty() and hasattr(sys.stdout, "reconfigure"):
        # Windows would write a file or a pipe in a code page that lacks most languages
        sys.stdout.reconfigure(encoding="utf-8")
    log = logging.getLogger("aiomt")
    log.addHandler(_status)
    log.setLevel(logging.INFO)  # Shows the downloads
    commands = {"speech": _speech, "languages": _languages, "download": _download, "bench": _bench}
    try:
        if argv and argv[0] in commands:
            code = commands[argv[0]](argv[1:])
        else:
            code = _text(argv or ["--help"])
        sys.stdout.flush()
        return code
    except BrokenPipeError:  # The reader has enough, as in `aiomt ... | head`
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except (mt.MTError, OSError, ValueError) as error:
        _status.say(f"aiomt: {_explain(error)}")
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        _status.clear()  # Leaves a clean line, also after Ctrl+C
        log.removeHandler(_status)


if __name__ == "__main__":
    sys.exit(main())
