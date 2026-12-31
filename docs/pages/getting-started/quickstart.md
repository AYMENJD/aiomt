---
description: Translate your first texts with aiomt, one, many and in both directions, in a few lines of Python.
---

# Quickstart

[Install aiomt](installation.md) first. Then translate something:

```python
import asyncio

import aiomt as mt


async def main():
    async with mt.open("en", "ar") as translator:
        print(await translator.translate("Good morning! How did you sleep?"))


asyncio.run(main())
```

```text
صباح الخير! كيف نمت؟
```

`mt.open()` loads the model, and the block closes it at the end. The first run also downloads the two languages. After that it works offline.

Languages are codes such as `en`, or names such as `English` or `العربية`. [Languages](../guides/languages.md) lists all {{ languages }}.

## Many texts

`translate_many()` uses all your processors and keeps the order:

```python
async with mt.open("en", "ar") as translator:
    labels = await translator.translate_many(["Save", "Cancel", "Delete account"])

print(labels)
```

```text
['احفظ', 'إلغاء', 'احذف الحساب']
```

## Other languages

One translator is enough for all languages. Name them in the call:

```python
async with mt.open() as translator:
    print(await translator.translate("أراك غدا في المكتب.", "ar", "en"))
    print(await translator.translate("See you tomorrow!", "en", "ar-EG"))
```

A language is loaded when a text needs it for the first time.

## Text with formatting

With `html=True`, bold words, links and code end up on the right words of the translation:

```python
await translator.translate('Read <a href="/rules">the rules</a> <b>first</b>.', html=True)
```

This is made for messages of Telegram, and it works for any HTML. [Formatted text](../guides/html.md) has the details.

## Watch it being made

A long text can be shown while it is translated:

```python
async for update in translator.stream(story):
    print(update.added, end="", flush=True)
```

[Streaming](../guides/streaming.md) shows how to use this in a chat or on a web page.

## In a program that keeps running

A bot or a server opens the translator once and shares it between all users:

```python
translator = mt.open()  # Loads with the first text


async def on_message(message):
    await message.reply(await translator.translate(message.text, "en", "ar"))
```

!!! warning "Do not open it for every text"
    `mt.translate()` and a new `mt.open()` load the model again each time. That is fine in a script with one text, but slow in a loop.

## Next

- [How it works](how-it-works.md) explains what happens between the two languages.
- [Recipes](../guides/recipes.md) has a Telegram bot, subtitles and a web server.
- [Command line](../guides/command-line.md) translates without writing Python.
