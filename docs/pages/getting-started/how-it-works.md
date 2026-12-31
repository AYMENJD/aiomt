---
description: What aiomt does between two languages, where the work runs, and what stays in memory.
---

# How it works

## From one language to another

1. **Parts.** A text is split into paragraphs, and long paragraphs into sentences. Short ones stay together, so a sentence knows what came before it.
2. **Meaning.** The source language turns each part into numbers that mean the same in every language.
3. **Words.** The target language writes the translation, one piece of a word after the other. It follows four versions at the same time and keeps the best.
4. **Text.** The parts are put together again, with the line breaks and spaces of the original.

There is no detour through English. Korean goes straight to Arabic.

## One model in pieces

```text
English  ──►            ──►  Arabic
Arabic   ──►   shared   ──►  English
Korean   ──►    core    ──►  Egyptian Arabic
```

All languages share one core of {{ core_mb }} MB. Each language is a small file for reading and one for writing. That is why {{ languages }} languages do not need thousands of models, and why a new language is a download of only {{ language_mb }} MB.

## Where the work runs

The engine is written in Rust and runs on its own threads, outside Python's lock. A web server or a bot keeps responding while a book is translated. [Performance](../guides/performance.md) has the measured delay.

Texts are translated in parts, and each part goes to the next free thread. Parts take turns between texts, so a short message does not wait until the book is done.

The result is always the same, with one thread or twelve, on its own or next to other texts.

## What stays in memory

- The core, once per `open()`.
- The languages that were used. You can [set a limit](../guides/small-servers.md#little-memory).
- Nothing after the block ends or after `aclose()`.

## Built on TinyTranslate

The engine is [TinyTranslate](https://github.com/dkaraush/tinytranslate) by [dkaraush](https://github.com/dkaraush), and the models are from the same project. aiomt adds the async Python API, the sharing of threads between texts, model downloads, streaming, new code for HTML, and much faster code for x86-64 processors.

aiomt, TinyTranslate and its models are under the [Apache License 2.0](https://github.com/AYMENJD/aiomt/blob/main/LICENSE). You can use them in closed and commercial programs too, if you include the license.

## Privacy

Your texts never leave your machine. The only network traffic is the download of a language, from GitHub, the first time you need it. Pass `download=False` to rule out even that.
