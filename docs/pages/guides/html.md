---
description: Translate HTML and Telegram messages with aiomt. Bold words, links, spoilers and emoji move with their words, and the result is always valid.
---

# Formatted text

Pass `html=True`, and the formatting moves with its words:

```python
text = 'Please <b>read</b> <a href="https://example.com/rules">the rules</a>. Run <code>pip install aiomt</code> first.'

async with mt.open("en", "ar") as translator:
    print(await translator.translate(text, html=True))
```

The words change their order, and each tag follows its own. Links keep their address, and code stays as it is.

## Telegram messages

Every tag of Telegram's [HTML style](https://core.telegram.org/bots/api#html-style) works, and so does everything in [rich messages](https://core.telegram.org/bots/api#rich-html-style):

| In the message | What happens |
| --- | --- |
| Bold, italic, underlined, struck, marked, spoilers, links, dates | Move with their words |
| Custom emoji, mentions and hashtags | Stay as they are, in the right place |
| Quotes, headings, lists, tables, details, captions, buttons | Each piece is translated on its own, the structure stays |
| Code, formulas, pictures, videos, maps | Stay as they are |

With [Pytdbot](https://pytdbot.pages.dev), `message_to_html()` gives you such a text, and `parse_mode="html"` sends it:

```python
from pytdbot.utils import message_to_html

text = await translator.translate(message_to_html(message), "en", "ar", html=True)
await message.reply_text(text, parse_mode="html")
```

`message_to_html()` is part of Pytdbot 1.0, which you install with `pip install --pre pytdbot`. Other libraries have the same under other names, such as `message.html_text` in aiogram.

## Web pages

Any other HTML works too: paragraphs, tables, attributes in any form, comments and entities. Scripts and styles are not touched.

Texts inside attributes, such as `title` and `alt`, are not translated. The direction is also up to you: put `dir="rtl"` on the page when you translate into Arabic, Hebrew, Persian, Urdu or Pashto.

## The result is always valid

The model decides where a tag belongs, and sometimes it forgets one. aiomt then repairs the tags. What you get is always well formed, so Telegram never answers with "can't parse entities".

In rare cases, about 1 to 3 of 100 sentences that are full of tags, one pair of tags is missing in the translation. The words are always there.

Characters such as `<` and `&` come back as `&lt;` and `&amp;`, also when you forgot to write them like that.

## Plain text with HTML turned on

With `html=True`, a text such as `if a < b` is safe. Something that looks like a tag, such as `<name>`, is taken for one. Escape the text of your users first if it is not HTML:

```python
import html

await translator.translate(f"<b>{html.escape(name)}</b> sent you a photo", html=True)
```

Markdown is not understood. Turn it into HTML first, and back after the translation.
