---
description: Short answers to common tasks with aiomt, such as a Telegram bot, subtitles, the texts of an app, and use without async.
---

# Recipes

Whole programs to download are in the [examples](https://github.com/AYMENJD/aiomt/tree/main/examples) folder.

## A Telegram bot between two people

With [Pytdbot](https://pytdbot.pages.dev), English becomes Arabic and Arabic becomes English. Bold words, links and spoilers survive. Install it with `pip install --pre "pytdbot[tdjson]"`.

```python
import asyncio
import re

import aiomt as mt
from pytdbot import Client, types
from pytdbot.utils import message_to_html

client = Client(
    token="TOKEN",  # Your bot token from @BotFather
    api_id=0,  # From https://my.telegram.org/apps
    api_hash="API_HASH",
    files_directory="BotDB",  # Path where to store TDLib files
    database_encryption_key="1234translatebot$",
)

# Loaded once, with the first message, and shared by all chats
translator = mt.open()


@client.on_message()
async def translate(c: Client, message: types.Message):
    text = message_to_html(message)  # Bold words, links and spoilers survive
    if not text:
        return

    arabic = re.search("[\u0620-\u064a]", text)
    source, target = ("ar", "en") if arabic else ("en", "ar")
    await message.reply_text(
        await translator.translate(text, source, target, html=True), parse_mode="html"
    )


asyncio.run(client.run())
```

## Subtitles

For a video without subtitles, see [Speech and subtitles](speech.md). This is for a film that has them.

A cue of an `.srt` file has a number, a time and lines. Join the lines first, because they are one sentence:

```python
from pathlib import Path

film = Path("film.srt").read_text(encoding="utf-8-sig")
cues = [cue.split("\n", 2) for cue in film.strip().split("\n\n")]

texts = [" ".join(text.split()) for _, _, text in cues]
translated = await translator.translate_many(texts, "en", "ar", html=True)

lines = [f"{n}\n{time}\n{text}\n" for (n, time, _), text in zip(cues, translated)]
Path("film.ar.srt").write_text("\n".join(lines), encoding="utf-8")
```

`html=True` keeps the `<i>` that subtitles often have.

## The texts of an app

Many apps keep their texts in a JSON file. `{name}` is a place that must stay as it is. A tag without text protects it:

```python
import json
import re
from pathlib import Path


def hide(text):
    return re.sub(r"\{(\w+)\}", r'<tg-emoji emoji-id="\1">{\1}</tg-emoji>', text)


def show(text):
    return re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", text)


texts = json.loads(Path("en.json").read_text(encoding="utf-8"))
translated = await translator.translate_many(map(hide, texts.values()), "en", "ar", html=True)

result = dict(zip(texts, map(show, translated)))
Path("ar.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
```

The model sees something like an emoji, and puts it in the right place. Let someone who speaks the language read the result before you ship it.

## Into several languages at once

```python
async def everywhere(text, targets):
    results = await asyncio.gather(*(translator.translate(text, "en", t) for t in targets))
    return dict(zip(targets, results))


await everywhere("The shop is closed today.", ["ar", "fr", "ja"])
```

## Use it without async

In a script or a notebook cell that is not async, `asyncio.run` is enough:

```python
translator = mt.open("en", "ar")

for text in ("Good morning", "Good night"):
    print(asyncio.run(translator.translate(text)))
```

The model is loaded once, for the first text.

Jupyter already runs an event loop. There you write `await translator.translate(...)` directly in a cell.

## Load at the start, close at the end

Some frameworks have a start and a stop function. `await` loads the model at the start, so the first user does not wait for it:

```python
class Service:
    async def start(self):
        self.translator = await mt.open("en", "ar")

    async def stop(self):
        await self.translator.aclose()
```
