---
description: Translate lists, files and queues of texts with aiomt, use all processors, and share one translator between many users.
---

# Many texts

## A list

```python
names = ["Garden chair", "Table lamp", "Wool blanket"]
translated = await translator.translate_many(names)
```

All processors work on the list, and the result has the same order. Each text is translated on its own, so a product name does not change the one after it.

Texts of different languages go into one call each. The calls can run at the same time:

```python
arabic, english = await asyncio.gather(
    translator.translate_many(names, "en", "ar"),
    translator.translate_many(comments, "ar", "en"),
)
```

## A book

```python
from pathlib import Path

book = Path("book.txt").read_text(encoding="utf-8")
translated = await translator.translate(book)
Path("livro.txt").write_text(translated, encoding="utf-8")
```

There is no limit for the length of a text. Line breaks and empty lines stay where they are. One text uses up to 4 threads, so a book leaves room for others.

If you have several books, or one that you can split into chapters, `translate_many()` uses all threads.

## Many users

One translator serves all of them. Call it from as many tasks as you like:

```python
translator = mt.open()


async def on_message(message):
    text = await translator.translate(message.text, "en", "ar")
    await message.reply(text)
```

There is no queue to set up. Texts take turns part by part: a chat message that comes in while a book is translated is ready after {{ busy }} ms instead of {{ message }}.

## A limit

Nothing limits how many texts wait. In a public service, do that yourself, so nobody can fill the memory:

```python
places = asyncio.Semaphore(50)


async def fair(text):
    if len(text) > 10_000:
        raise ValueError("This text is too long")
    async with places:
        return await translator.translate(text, "en", "ar")
```

## The same text again

aiomt does not remember what it translated. If many texts repeat, such as the buttons of a shop, keep the results in a dictionary or in Redis. The same text always has the same translation, as long as you use the same version of aiomt.

## Stop

Cancel the task, or use a timeout. The engine stops within a word or two:

```python
async with asyncio.timeout(5):  # Python 3.11
    await translator.translate(text)
```
