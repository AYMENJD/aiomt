---
description: Translate recordings, videos and live speech with aioasr and aiomt, as subtitles that fit the voice or as live captions.
---

# Speech and subtitles

[aioasr](https://aioasr.pages.dev) is the sibling of aiomt. It writes down what people say, on your own machine too. Together they translate a video or a person who is speaking. Install both:

```bash
{{ install_speech }}
```

## A video in one command

```bash
aiomt speech en ar talk.mp4 -o talk.srt
```

This writes Arabic subtitles for an English talk. A name that ends with `.vtt` gives you subtitles for a web page, and any other name plain text. Without `-o`, the translation is printed while the recording is read.

The first time, aioasr downloads its own model too, 38 MB for English.

## Subtitles in Python

Give `subtitles()` what aioasr heard:

```python
import aioasr as asr
import aiomt as mt

async with asr.open(language="en") as speech, mt.open("en", "ar") as translator:
    talk = await speech.recognize("talk.mp4")
    subtitles = await translator.subtitles(talk)

Path("talk.srt").write_text(subtitles.to_srt(), encoding="utf-8")
```

```text
9
00:00:20,600 --> 00:00:24,080
في الصباح، كان البحر هادئًا مرة
أخرى، لكن نصف القوارب اختفت.

10
00:00:24,480 --> 00:00:28,920
ماذا فعل الناس؟ بنوا قوارب جديدة
معًا، واستغرق الأمر منهم الشتاء كله.
```

This is better than to translate a finished `.srt` file line by line:

- Whole sentences are translated, also when the speaker makes a pause in the middle.
- Sentences are translated together with the ones before them. The Arabic above says "they built new *boats*", and the speaker only said "they built new ones".
- Every cue starts and ends with the voice, and breaks at a comma if there is one.

`to_srt()` and `to_vtt()` take the `width` of a line, the number of `lines`, and the `seconds` that a cue may stay:

```python
subtitles.to_vtt(width=32, lines=1)  # For a phone
```

One recording can have subtitles in many languages. aioasr has to listen only once:

```python
for target in ("ar", "fr", "ja"):
    subtitles = await translator.subtitles(talk, target=target)
    Path(f"talk.{target}.srt").write_text(subtitles.to_srt(), encoding="utf-8")
```

## Sentence by sentence

`subtitles.text` is the whole translation, and `subtitles.captions` has the sentences:

```python
for caption in subtitles.captions:
    print(caption.start, caption.heard, "→", caption.text)
```

```text
11.76 He knew all the fishermen by name. → كان يعرف جميع الصيادين باسمهم.
```

This is enough for a transcript in two languages, or for a player that jumps to a sentence.

## Live captions

`captions()` translates while someone speaks. It takes the events of `speech.stream()`:

```python
events = speech.stream(microphone(), format=asr.PCMFormat(16_000))

async for caption in translator.captions(events):
    if caption.final:
        print(caption.text)
    else:
        label.set_text(caption.text)
```

A caption that is not `final` is a draft of what is being said right now, and the next one replaces it. Here are some of them, with the seconds since the speaker began:

```text
1.77  المكتبة الهادئة.
2.56  المكتبة الهادئة تفتح مبكرًا.
3.82  المكتبة الهادئة تفتح مبكرًا، ونسير إلى المنزل.
4.88  المكتبة الهادئة تفتح مبكرًا، وقد سرنا إلى المنزل سيرًا على الأقدام قبل أن يبدأ المطر.
```

The captions do not fall behind the speaker. If drafts arrive faster than they can be translated, only the newest one counts. Final captions are never left out. With `drafts=False` you only get those.

[captions.py](https://github.com/AYMENJD/aiomt/blob/main/examples/captions.py) is the whole program, with a microphone.

A long recording works the same way. `speech.segments("talk.mp4")` gives you the first sentences long before the last one is heard:

```python
async for caption in translator.captions(speech.segments("talk.mp4")):
    print(caption.text)
```

## Answer voice messages

A Telegram bot that answers an English voice message with its Arabic text is in [voicebot.py](https://github.com/AYMENJD/aiomt/blob/main/examples/voicebot.py). The important line:

```python
talk = await translator.subtitles(await speech.recognize(file.path))
```

## Languages

aioasr understands [73 languages](https://aioasr.pages.dev/guides/languages/), and aiomt translates each of them into all {{ languages }}. `subtitles()` takes the spoken language from the recording, so `mt.open(target="ar")` is enough there.

[Tone and gender](tone.md) work here too, for example `options=mt.TranslateOptions(speaker="female")` if a woman speaks.

## Another recognizer

aiomt does not import aioasr. `subtitles()` takes any object that has a `language` and `segments`, where a segment has `words`, and a word has `text`, `start` and `end`. `captions()` takes any async iterable of objects that have a `text`, and treats them as final if their `kind` is missing or `"final"`.
