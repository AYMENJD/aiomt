---
description: The errors of aiomt, what causes them, and how to answer them.
---

# Errors

All errors of the library are a kind of `MTError`:

```python
try:
    text = await translator.translate(message.text, source, target)
except mt.LanguageError as error:
    await message.reply(str(error))
except mt.MTError:
    log.exception("The translation failed")
```

| Error | When | What to do |
| --- | --- | --- |
| [`LanguageError`](../reference/errors.md#languageerror) | The language is unknown, none was named, or both are the same | Show the message, it says what is wrong |
| [`ModelNotCachedError`](../reference/errors.md#modelnotcachederror) | The language is not on the disk, and `download=False` | Run `aiomt download` |
| [`ModelError`](../reference/errors.md#modelerror) | The download failed, the disk is full, or a file is damaged | Check the network and the disk, then try again |
| [`ClosedError`](../reference/errors.md#closederror) | The translator was closed, or its block has ended | Keep it open as long as you use it |

A download tries again by itself when the connection breaks, and the next one continues where it stopped.

## Unknown languages

The message helps with typos and with codes of countries:

```text
unknown language 'englsh', did you mean 'en' (English)?
unknown language 'jp', did you mean 'ja' (Japanese)?
```

## Source and target are the same

This is an error too, so that a mistake does not stay hidden. Check it first if it can happen, for example when users choose both:

```python
if source == target:
    return text
```

## One event loop

A translator belongs to the event loop that used it first. If you call it from another loop that runs at the same time, you get a `RuntimeError`. One `asyncio.run()` after the other is fine.

## Wrong arguments

A wrong type or value raises Python's own `TypeError` or `ValueError`, for example `beam=20` or a text that is `None`. These are mistakes in the program, so they are not an `MTError`.
