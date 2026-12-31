---
description: Measured speed, memory and delay of aiomt on different processors, how the numbers were made, and how to measure your machine.
---

# Performance

{{ speed_table }}

A page of a book has about 300 words. These numbers are from {{ machine }}, from English to Arabic, with the default options. The rows with fewer cores use a part of the same machine, and the last two run the engine's code for older processors. A real old processor is slower.

A chat message is a sentence of 12 words. The numbers move by about 10% between runs, so each is the middle value of several.

## Compared with TinyTranslate

aiomt runs on a tuned copy of [TinyTranslate](https://github.com/dkaraush/tinytranslate). Both engines translated the same 100 sentences from newspapers, one after the other, in a Rust program:

{{ engine_table }}

On x86-64, the original engine works with larger numbers than its models need. Ours works with 8-bit numbers, as the original does on ARM, and has its own code for four generations of processors. The quality is the same: on 400 sentences from newspapers, the score chrF is 53.9 with aiomt and 54.0 with the original.

ARM processors, such as Apple silicon and the Raspberry Pi, are not compared yet. Most of our changes are for Intel and AMD, so expect a much smaller difference there.

## Measure your machine

The benchmark is part of the package:

```bash
aiomt bench
```

```text
{{ report }}
```

It uses English and Arabic. `aiomt bench de fr --text letter.txt` measures other languages, with a text of yours. `--markdown` prints a table and `--json` prints data for a program.

Close other programs before you measure. Laptops run slower on battery and when they are hot, so repeat the test and compare the middle values.

## Speed or quality

`beam` says how many versions of a sentence are followed at the same time. The default is 4.

| Beam | Chat message | chrF, 400 sentences |
| --- | --- | --- |
| 1 | {{ message_fast }} ms | 53.4 |
| 4 | {{ message }} ms | 53.9 |
| 8 | About twice as long | 53.9 |

```python
fast = mt.TranslateOptions(beam=1)
await translator.translate(text, options=fast)
```

With 1, more than half of the sentences come out a little different, and sometimes a little worse. Use it when speed matters more than the last bit of quality.

## Threads

All translations share the threads of their translator. The default is one for each CPU that the program may use, and a container with a CPU limit is respected.

```python
translator = mt.open("en", "ar", threads=4)
```

A single text uses up to 4 of them, because more do not make one sentence faster. Many texts use all. The translation is the same with every number of threads.

## Processors

The engine contains code for several generations of processors and picks the best when it loads. `aiomt.KERNELS` says which:

| Value | Processors |
| --- | --- |
| `avx512-vnni`, `avx-vnni` | Intel and AMD, about 2020 and later |
| `avx2` | Intel since 2013, AMD since 2015 |
| `sse4.1` | Intel since 2008, AMD since 2011, and virtual machines that hide AVX2 |
| `portable` | Any other processor. It is much slower. |
| `neon-i8mm`, `neon-dotprod` | Apple silicon, AWS Graviton 2 and later, Raspberry Pi 5 |
| `neon` | All other 64-bit ARM, such as Raspberry Pi 4 |

A virtual machine sometimes hides what the processor can do. If you see `sse4.1` on a modern server, set the processor type of the virtual machine to `host`.

## Memory

A Python process that translates between two languages with 12 threads peaks at {{ memory }} MB, and at {{ memory_one }} MB with one thread. Every further language adds about 24 MB, 12 MB for each direction.

## Your event loop

While a long text was translated, the longest delay of the event loop was {{ delay }} ms. Reading files and translating never happen on the thread of the loop.
