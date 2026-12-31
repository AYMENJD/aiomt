---
description: Every public name of aiomt on one page, with links to its options.
---

# API reference

Everything is imported from `aiomt`. The guides use a short name for it:

```python
import aiomt as mt
```

## Functions

| Name | What it does |
| --- | --- |
| [`open()`](translation.md#open) | Load a model for many translations |
| [`translate()`](translation.md#translate) | Shortcut for a single text |

## Classes

| Page | Names |
| --- | --- |
| [Translator](translator.md) | `Translator`, `Stream`, `Update` |
| [Speech](speech.md) | `Subtitles`, `Caption`, `Recording` |
| [Options](options.md) | `TranslateOptions`, and the types of arguments |
| [Languages](languages.md) | `LANGUAGES`, `NATIVE_NAMES`, `VARIANTS` |
| [Models](models.md) | `ModelCache` |
| [Errors](errors.md) | `MTError` and its kinds |

The package has type information for editors and type checkers.

## Constants

::: ENGINE_VERSION

::: KERNELS
