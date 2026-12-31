<div align="center">

[![aiomt, machine translation in async Python](https://raw.githubusercontent.com/AYMENJD/aiomt/main/docs/pages/assets/brand/readme.svg)](https://aiomt.pages.dev)
[![Buy me a cup of Gram](https://raw.githubusercontent.com/AYMENJD/aiomt/main/docs/pages/assets/brand/readme-button.svg)](https://cupofgram.pages.dev/donate?a=UQCeySURtYxvqF2jNXlsFrXuTEqPjJhGx8uoev6tUbD_HELL&n=AYMEN&t=3&c=You+deserve+a+Cup+of+Gram+for+aiomt%21)

[![Version](https://img.shields.io/pypi/v/aiomt?style=flat&labelColor=0b2a20&color=14b37a&logo=pypi&logoColor=white)](https://pypi.org/project/aiomt)
[![Python versions](https://img.shields.io/pypi/pyversions/aiomt?style=flat&labelColor=0b2a20&color=14b37a&logo=python&logoColor=white&label=Python)](https://pypi.org/project/aiomt)
[![Downloads](https://img.shields.io/pepy/dt/aiomt?style=flat&labelColor=0b2a20&color=14b37a&logo=pypi&logoColor=white)](https://pypi.org/project/aiomt)
[![Documentation](https://img.shields.io/badge/Documentation-14b37a?style=flat)](https://aiomt.pages.dev)

</div>

aiomt is a fast, lightweight async **translation** library for **Python**, powered by [**TinyTranslate**](https://github.com/dkaraush/tinytranslate). It runs on your own machine, without a GPU or an API key.

## Features

- **Fast**: A chat message takes 28 milliseconds on a laptop, and a novel a minute and a half
- **82 languages**: From any to any, without a detour through English
- **Dialects**: Egyptian, Gulf and Levantine Arabic, British English, Traditional Chinese and 11 more variants
- **Formatting**: HTML and Telegram messages keep their bold words, links, code and emoji, and the result is always valid
- **Live**: Show a long translation while it is made
- **Speech**: With [aioasr](https://github.com/AYMENJD/aioasr), videos get translated subtitles and speakers get live captions
- **Tone and gender**: Say who speaks to whom, and how politely
- **Private**: Your texts never leave your machine, and it works offline after the first download
- **Lightweight**: No dependencies, about 190 MB of memory, and small downloads for each language
- **Asynchronous**: One model serves many users, and your event loop stays free
- **Command line**: `aiomt en ar "Good morning"`, no Python needed
- **Well-typed**: Complete type information for your editor
- **Cross-platform**: Linux, Alpine, macOS and Windows, on Intel, AMD and ARM

## Requirements

- Python 3.10+

## Installation

You can install aiomt using pip:

```bash
pip install --upgrade aiomt
```

## Quick start

```python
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
```

```text
صباح الخير! كيف نمت؟
احفظ
إلغاء
احذف الحساب
I'll see you at the office tomorrow.
```

The first run downloads the two languages, 61 MB. After that it works offline.

## A Telegram bot between two people

This bot translates English into Arabic and Arabic into English, and keeps bold words, links and spoilers. It uses [Pytdbot](https://github.com/pytdbot/client): `pip install --pre "pytdbot[tdjson]"`.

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

## Videos and voices

[aioasr](https://github.com/AYMENJD/aioasr) is the sibling of aiomt that writes down speech. Install both with `pip install "aiomt[speech]"`, and a video gets translated subtitles:

```bash
aiomt speech en ar talk.mp4 -o talk.srt
```

In Python you can also translate while someone speaks:

```python
import aioasr as asr
import aiomt as mt

async with asr.open(language="en") as speech, mt.open("en", "ar") as translator:
    talk = await speech.recognize("talk.mp4")
    subtitles = await translator.subtitles(talk)
    print(subtitles.to_srt())

    # Live, from a microphone or a call
    async for caption in translator.captions(speech.stream(chunks)):
        print(caption.text)
```

[Speech and subtitles](https://aiomt.pages.dev/guides/speech/) says more about both.

## More examples

| Example | What it does |
| --- | --- |
| [Quick start](https://github.com/AYMENJD/aiomt/blob/main/examples/quickstart.py) | Translate a text, a list and the other direction |
| [Telegram bot](https://github.com/AYMENJD/aiomt/blob/main/examples/telegram_bot.py) | Translate messages with their formatting |
| [Stream](https://github.com/AYMENJD/aiomt/blob/main/examples/stream.py) | Print a translation while it is made |
| [Live captions](https://github.com/AYMENJD/aiomt/blob/main/examples/captions.py) | Translate what you say while you say it |
| [Voice bot](https://github.com/AYMENJD/aiomt/blob/main/examples/voicebot.py) | Answer English voice messages in Arabic |
| [Subtitles](https://github.com/AYMENJD/aiomt/blob/main/examples/subtitles.py) | Translate the subtitles of a film |
| [Web server](https://github.com/AYMENJD/aiomt/blob/main/examples/web.py) | Send a translation to a browser word by word |

The [documentation](https://aiomt.pages.dev) has guides for all of them, and for models, dialects and small servers.

## Command line

```bash
aiomt en ar "Good morning"                    # One text
aiomt en ar                                   # A conversation, line by line
aiomt en pt-PT -i book.txt -o livro.txt       # A file
aiomt speech en ar talk.mp4 -o talk.srt       # Subtitles for a video
aiomt download en ar fr                       # Get languages now, to work offline later
aiomt bench                                   # Measure your machine
```

## Speed

| Setup | Words in a second | Chat message |
| --- | --- | --- |
| Default settings, 12 threads | 969 | 28 ms |
| Four cores, 4 threads | 712 | 25 ms |
| One core, AVX2 and VNNI | 246 | 57 ms |
| One core, without VNNI | 171 | 86 ms |
| One core, without AVX2 | 81 | 179 ms |

Measured on a laptop with an Intel Core i5-12450H, from English to Arabic. A chat message has 12 words. On this laptop, our tuned engine is 7.6 to 8.6 times as fast as the original TinyTranslate, with the same quality. [Performance](https://aiomt.pages.dev/guides/performance/) says how all of this was measured.

## Thanks to

- [@dkaraush](https://github.com/dkaraush) for [TinyTranslate](https://github.com/dkaraush/tinytranslate), the engine and the models

## License

[Apache License 2.0](https://github.com/AYMENJD/aiomt/blob/main/LICENSE)
