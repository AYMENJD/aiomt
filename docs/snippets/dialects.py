import asyncio

import aiomt as mt

DIALECTS = ("ar", "ar-EG", "ar-GLF", "ar-LEV")


async def main():
    text = "What do you want to eat now?"
    async with mt.open("en") as translator:
        for dialect in DIALECTS:
            print(await translator.translate(text, target=dialect))


asyncio.run(main())
