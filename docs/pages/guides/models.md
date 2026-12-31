---
description: Where the languages of aiomt come from, where they are kept, how large they are, and how to work offline.
---

# Models

You never have to think about models. The first text in a new language downloads it, and it stays on your disk.

## Sizes

| Download | Size |
| --- | --- |
| The core that all languages share, once | {{ core_mb }} MB |
| Each language, to read and to write | {{ language_mb }} MB |
| English and Arabic, in both directions | {{ pair_mb }} MB |
| All {{ languages }} languages | {{ all_gb }} GB |

If you only translate in one direction, only the half that is needed is downloaded.

## Download early

```bash
aiomt download en ar fr
```

Or in Python, for example when your bot starts:

```python
cache = mt.ModelCache()
print(cache.size("en", "ar") / 1e6, "MB to download")
await cache.download("en", "ar")
```

An unfinished download continues where it stopped. Several programs can use the same folder at the same time.

## Show the progress

```python
def show(name, done, total):
    print(f"{name}: {done / total:.0%}")


cache = mt.ModelCache(on_progress=show)
translator = mt.open("en", "ar", cache=cache)
```

The logger `aiomt` also writes when a download starts and when it is complete. You see that without any setup:

```text
Downloading the shared model (25.4 MB) to /home/me/.cache/aiomt, only this once
Downloaded the shared model in 4.1 s
```

Each language has its own two lines, and they all download at the same time.

## Know when it is ready

You do not have to count these lines. Inside `async with`, everything is downloaded and loaded:

```python
async with mt.open("en", "ar") as translator:
    print("Ready")
```

## Where they are kept

| System | Folder |
| --- | --- |
| Linux | `~/.cache/aiomt` |
| macOS | `~/Library/Caches/aiomt` |
| Windows | `%LOCALAPPDATA%\aiomt\Cache` |

The variable `AIOMT_CACHE` changes it for a whole program, and `ModelCache` for one translator:

```python
translator = mt.open("en", "ar", cache=mt.ModelCache("/srv/models"))
```

You can delete the folder at any time.

## Work offline

Run `aiomt download` on a machine with a network, and copy the folder. The other machine can mount it read-only. Then turn downloads off:

```python
translator = mt.open("en", "ar", download=False)
```

A missing language raises [`ModelNotCachedError`](../reference/errors.md#modelnotcachederror) instead of using the network.

## Load early

A language is read from the disk when a text needs it, which takes some milliseconds. To do that before the first user comes:

```python
translator = await mt.open("en", "ar")
await translator.load("fr", "es")  # More languages, in every direction
```

## Safe files

Each version of aiomt knows the exact files that it was tested with. After a download their checksum is compared, and a damaged file is fetched again. They contain only numbers, so they cannot run code.

The models are made by [TinyTranslate](https://github.com/dkaraush/tinytranslate) and come from its repository on GitHub, under the Apache License 2.0.
