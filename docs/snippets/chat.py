import asyncio
from itertools import cycle

import aiomt as mt


async def main():
    async with mt.open() as translator:
        for source, target in cycle([("en", "ar"), ("ar", "en")]):
            text = await asyncio.to_thread(input, f"{source}: ")
            print(await translator.translate(text, source, target))


asyncio.run(main())
