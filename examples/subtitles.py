"""Translate the subtitles of a film: python subtitles.py en ar film.srt"""

import asyncio
import sys
from pathlib import Path

import aiomt as mt


async def main(source: str, target: str, path: str):
    film = Path(path)
    # A cue is its number, its time and its lines. An empty line ends it.
    blocks = film.read_text(encoding="utf-8-sig").strip().split("\n\n")
    cues = [cue for block in blocks if len(cue := block.strip().split("\n", 2)) == 3]

    async with mt.open(source, target) as translator:
        # The lines of a cue are one sentence, and <i> stays where it belongs
        texts = [" ".join(text.split()) for _, _, text in cues]
        translated = await translator.translate_many(texts, html=True)

    result = film.with_suffix(f".{target}.srt")
    result.write_text(
        "\n".join(
            f"{number}\n{time}\n{text}\n"
            for (number, time, _), text in zip(cues, translated, strict=True)
        ),
        encoding="utf-8",
    )
    print(f"Wrote {result}")


asyncio.run(main(*sys.argv[1:4]))
