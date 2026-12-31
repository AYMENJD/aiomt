"""Show a translation while it is made: python stream.py en ar letter.txt"""

import asyncio
import sys
from pathlib import Path

import aiomt as mt


async def main(source: str, target: str, path: str):
    text = Path(path).read_text(encoding="utf-8")
    async with mt.open(source, target) as translator:
        async with translator.stream(text) as updates:
            async for update in updates:
                print(update.added, end="", flush=True)
    print()


asyncio.run(main(*sys.argv[1:4]))
