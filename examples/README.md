# Examples

Install aiomt first:

```bash
pip install --upgrade aiomt
```

| Example | What it does | Run it |
| --- | --- | --- |
| [quickstart.py](quickstart.py) | Translates a text, a list of texts and the other direction | `python quickstart.py` |
| [telegram_bot.py](telegram_bot.py) | A Telegram bot between English and Arabic that keeps bold words, links and spoilers | Fill in your keys, then `python telegram_bot.py` |
| [stream.py](stream.py) | Prints a translation while it is made | `python stream.py en ar letter.txt` |
| [captions.py](captions.py) | Translates what you say while you say it | `python captions.py en ar` |
| [voicebot.py](voicebot.py) | A Telegram bot that answers English voice messages in Arabic | Fill in your keys, then `python voicebot.py` |
| [subtitles.py](subtitles.py) | Translates the subtitles of a film | `python subtitles.py en ar film.srt` |
| [web.py](web.py) | A web server that sends a translation word by word | `uvicorn web:app` |

The two bots need `pip install --pre "pytdbot[tdjson]"`. `captions.py` and `voicebot.py` listen with [aioasr](https://github.com/AYMENJD/aioasr): `pip install "aiomt[speech]"`, and `captions.py` also needs `pip install sounddevice`, and on Linux PortAudio (`apt install libportaudio2`). The web server needs `pip install fastapi uvicorn`.

A language is downloaded the first time you use it. After that everything runs without the internet.
