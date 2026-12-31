---
description: Translate texts and files in the terminal with the aiomt command, without writing Python.
---

# Command line

```bash
aiomt en ar "Good morning"
```

First comes the language of the text, then the one you want. Names work as well as codes: `aiomt English العربية "Good morning"`.

## Files

```bash
aiomt en pt-PT -i book.txt -o livro.txt
```

Files are read and written as UTF-8. The command also works in a pipe:

```bash
cat letter.txt | aiomt en ar > letter.ar.txt
```

A long text appears while it is translated.

## A conversation

Without a text, the command waits for lines and translates each one:

```bash
aiomt en ar
```

Press <kbd>Ctrl</kbd> <kbd>D</kbd> to leave, or <kbd>Ctrl</kbd> <kbd>Z</kbd> and <kbd>Enter</kbd> on Windows.

## A video

```bash
aiomt speech en ar talk.mp4 -o talk.srt
```

aioasr listens, and aiomt translates. Install both with `{{ install_speech }}`. The file after `-o` can be `.srt`, `.vtt` or text, and without it the translation is printed. All options below that are not about texts work here too: tone, people, `--beam`, `--threads`, `--cache` and `--offline`. [Speech and subtitles](speech.md) has more.

## Options

| Option | What it does |
| --- | --- |
| `-i`, `--input FILE` | Translate this file |
| `-o`, `--output FILE` | Write into this file |
| `--html` | The text is HTML, see [Formatted text](html.md) |
| `--tone formal` or `informal` | How to address the reader |
| `--speaker female` or `male` | Who says "I" |
| `--listener female` or `male` | Who is spoken to |
| `--plural` | "You" are several people |
| `--beam N` | From 1, the fastest, to 8. The default is 4 |
| `--threads N` | The default is all CPUs |
| `--cache FOLDER` | Keep the languages in this folder |
| `--offline` | Never download anything |
| `--version` | Print the version |

## Other commands

```bash
aiomt languages         # List the languages and their codes
aiomt download en ar    # Download languages now, to work offline later
aiomt bench             # Measure the speed of this machine
```

[Performance](performance.md#measure-your-machine) explains the benchmark.

If the command is not found, `python -m aiomt` does the same.
