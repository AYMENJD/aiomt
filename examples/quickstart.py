import asyncio

import aiomt as mt


async def main():
    # Load the model once and use it for all your texts
    async with mt.open("en", "ar") as translator:
        print(await translator.translate("Good morning! How did you sleep?"))

        # Many texts at once, in the same order
        for text in await translator.translate_many(["Save", "Cancel", "Delete account"]):
            print(text)

        # The other direction needs no second model
        print(await translator.translate("أراك غدا في المكتب.", "ar", "en"))


asyncio.run(main())
