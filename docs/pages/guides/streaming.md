---
description: Show a translation while it is made, in a terminal, a chat or on a web page, and stop it when nobody reads any more.
---

# Streaming

A long text takes a moment. `stream()` gives you the words as soon as they are there:

```python
async with mt.open("en", "ar") as translator:
    async for update in translator.stream(story):
        print(update.added, end="", flush=True)
```

## What an update has

| Attribute | What it is |
| --- | --- |
| `added` | New words. They are final and never change again. |
| `tail` | Words after them that may still change. |
| `text` | All final words so far. |
| `draft` | The whole translation as it looks now, `text` and `tail`. |

Print `added` where you can only append, such as a terminal or a file. Show `draft` where you can replace the text, such as a chat message. It is a little ahead.

```python
async for update in translator.stream(story):
    label.set_text(update.draft)
```

If you are slower than the engine, nothing is lost: the next update has everything that is new.

## Stop early

Use `async with` if you may leave the loop before the end. The work stops at once:

```python
async with translator.stream(book) as updates:
    async for update in updates:
        if len(update.text) > 2000:
            break
```

The same happens when the task is cancelled, for example because a visitor closed the page.

## Edit a chat message

Chats limit how often you can edit a message. Wait a second between two edits, and send the last state at the end:

```python
from time import monotonic


async def reply(message, text):
    answer = await message.reply("…")
    last = monotonic()

    async for update in translator.stream(text, "en", "ar", html=True):
        if monotonic() - last > 1:
            await answer.edit(update.draft, parse_mode="html")
            last = monotonic()

    await answer.edit(update.text, parse_mode="html")
```

With `html=True` every draft is valid HTML, even in the middle of a bold word.

A chat message of a few sentences is translated in less than {{ busy }} ms. Streaming is only worth it for long texts.

## On a web page

[Web server](web.md) sends the words to a browser while they are made.
