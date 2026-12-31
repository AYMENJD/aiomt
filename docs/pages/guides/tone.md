---
description: Tell aiomt who speaks to whom, and how politely, so that verbs, pronouns and adjectives have the right form.
---

# Tone and gender

"I am tired. Are you ready?" says nothing about who is speaking. In many languages the translation has to. Without a hint, the model guesses. Tell it what you know:

```python
options = mt.TranslateOptions(speaker="female")
await translator.translate("I am tired. Are you ready?", "en", "ar", options=options)
```

| Options | Translation |
| --- | --- |
| `speaker="male"` | أنا متعب. هل أنت مستعد؟ |
| `speaker="female"` | أنا متعبة. هل أنتِ مستعدة؟ |
| `listener="female"` | أنا متعب. هل أنتِ مستعدة؟ |

## The hints

| Option | Values | What it says |
| --- | --- | --- |
| `formality` | `"formal"`, `"informal"` | How to address the reader |
| `speaker` | `"female"`, `"male"` | Who says "I" |
| `listener` | `"female"`, `"male"` | Who is "you" |
| `plural_you` | `True` | "You" are several people |

They can be combined, and they work with `translate()`, `translate_many()` and `stream()`.

```python
friendly = mt.TranslateOptions(formality="informal", listener="male")
await translator.translate("Can you help me? Please sit down.", "en", "ar", options=friendly)
```

In Arabic, `formality="formal"` gives <bdi>هل يمكنك مساعدتي؟ يرجى الجلوس.</bdi> and `"informal"` gives <bdi>تقدر تساعدني؟ اجلس.</bdi>

!!! note "These are wishes"
    The model follows a hint often, but not always, and one hint can also change how the other person is addressed. Look at a few texts of your own before you rely on it. Languages without such forms ignore the hints.

## In a chat

If you know the gender of both people, pass it with every message, and turn it around for the answers:

```python
def options(sender, reader):
    return mt.TranslateOptions(speaker=sender.gender, listener=reader.gender)
```

`None` means that you do not know, and is the default. Do not guess it from a name.
