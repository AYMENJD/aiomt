---
description: All 82 languages and 16 dialects and variants of aiomt, with their codes, and how to build a menu of them.
---

# Languages and dialects

aiomt translates between {{ languages }} languages, from any to any. You can name them in several ways:

```python
mt.open("en", "ar")
mt.open("English", "Arabic")
mt.open("English", "العربية")
```

Codes with a region, such as `en-US` from a browser or from Telegram, work too. If you mistype one, the error says what you probably meant.

## Dialects and other variants

A target can be a variant of its language:

```python
question = "What do you want to eat now?"

for variant in ("ar", "ar-EG", "ar-GLF", "ar-LEV"):
    print(await translator.translate(question, "en", variant))
```

```text
ماذا تريد أن تأكل الآن؟
عايز تاكل إيه دلوقتي؟
وش تبي تاكل الحين؟
شو بدك تاكل هلأ؟
```

They need no download of their own.

{{ variant_table }}

The code of an Arab country picks its dialect: `ar-SA` is Gulf Arabic, and `ar-LB` is Levantine Arabic. Write only `ar` for Standard Arabic.

As a source, a variant is the same as its language.

## A menu

`LANGUAGES` has the English names, and `NATIVE_NAMES` has what speakers call their language:

```python
for code, name in mt.LANGUAGES.items():
    print(code, name, mt.NATIVE_NAMES[code])
```

Show people the names that they can read, so use `NATIVE_NAMES` when they choose their own language. `VARIANTS` has the names of the variants.

## Which language is this text?

aiomt has to be told the source language, it does not detect it. Often you know it already, for example from the settings of a user, or `language_code` in Telegram.

Between two languages with different letters, a look at the letters is enough:

```python
import re

source, target = ("ar", "en") if re.search("[\u0620-\u064a]", text) else ("en", "ar")
```

For anything else, use a library for language detection, such as [lingua](https://pypi.org/project/lingua-language-detector/).

## All languages

{{ language_table }}

The quality is not the same for all of them. Large languages, such as Spanish, are better than small ones, such as Turkmen. [TinyTranslate's benchmark](https://dkaraush.github.io/tinytranslate/benchmark.html) compares them.
