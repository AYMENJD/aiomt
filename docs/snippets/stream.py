import asyncio
from pathlib import Path

import aiomt as mt


async def main():
    story = Path("story.txt").read_text(encoding="utf-8")
    async with mt.open("en", "ar") as translator:
        async for update in translator.stream(story):
            print(update.added, end="", flush=True)


asyncio.run(main())
