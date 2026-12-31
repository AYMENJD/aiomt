---
description: Run aiomt on a cheap server or a single-board computer, with one core and little memory, and in Docker.
---

# Small servers

aiomt is light enough for the cheapest servers. One core and 512 MB of memory are enough for a busy chat bot.

## One core

The defaults already fit: there are as many threads as cores. On one core of a laptop, a chat message takes {{ message_one }} ms, and a long text runs at {{ speed_one }} words in a second.

A cheap server is slower than this laptop, so [measure yours](performance.md#measure-your-machine) before you plan with a number. If it is too slow, [`beam=1`](performance.md#speed-or-quality) needs a third less time.

## Little memory

With one thread and two languages, the whole Python process peaks at {{ memory_one }} MB. Every further language adds about 24 MB.

A bot for all languages would slowly load all of them. `max_loaded` sets a limit:

```python
translator = mt.open(max_loaded=8)
```

Reading a language and writing it count as one each, at about 12 MB. When all places are taken, the language that was not used for the longest time makes room. It is back within milliseconds when someone needs it.

Also:

- Open one translator and share it. Every `open()` loads a model.
- Do not start one process for each request. Web servers with several processes load the model in each of them.

## Raspberry Pi and other ARM boards

There is a wheel for 64-bit ARM, with its own fast code for processors with dot product instructions, such as the one of the Raspberry Pi 5. The Raspberry Pi 4 does not have them and uses the general ARM code. Install a 64-bit system, because there is no wheel for 32-bit.

## Docker

```dockerfile
FROM python:3.13-slim
RUN {{ install }}

# Put the languages into the image, so a new container starts at once
RUN aiomt download en ar

COPY app.py .
CMD ["python", "app.py"]
```

If the container has a CPU limit such as `--cpus 1`, the default for `threads` respects it.

## Leave room for others

On a server that also does other work, limit the engine to a part of the cores:

```python
translator = mt.open(threads=2)
```

Or give the whole program a lower priority, so it only uses what is left:

```bash
nice -n 10 python app.py
```
