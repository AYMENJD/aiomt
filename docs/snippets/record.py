"""Record demo.json, the runs of the real library that the home page plays.

python docs/snippets/record.py
"""

import asyncio
import json
from pathlib import Path
from time import perf_counter

import aiomt as mt

CHAT = (
    ("en", "Hi! Is the room still free?"),
    ("ar", "أهلا! نعم، ما زالت متاحة."),
    ("en", "Great! Is the kitchen shared?"),
    ("ar", "لا، لكل غرفة مطبخها الخاص."),
    ("en", "Perfect, see you tomorrow!"),
)
STORY = (
    "The last bus had already left, and the rain would not stop. Mona opened her umbrella and began to walk.\n\n"
    "At the corner she saw a small café with one light on. An old man was reading a newspaper behind the window. "
    'He looked up, smiled, and opened the door. "Come in," he said. "The tea is still hot."'
)
MESSAGE = (
    "<b>Maintenance on Friday</b>\n\nThe server stops at <u>22:00</u>. Please save your work and read "
    '<a href="https://example.com/plan">the full plan</a>.\n\n'
    "<blockquote>Run <code>backup --all</code> before you leave.</blockquote>\n\n"
    "The surprise for Monday: <tg-spoiler>free coffee</tg-spoiler>."
)
QUESTION = "What do you want to eat now?"
DIALECTS = ("ar", "ar-EG", "ar-GLF", "ar-LEV")


async def timed(translator, *args, **options):
    """The translation, and the milliseconds of the best of a few runs."""
    best = float("inf")
    for _ in range(5):
        start = perf_counter()
        result = await translator.translate(*args, **options)
        best = min(best, perf_counter() - start)
    return result, round(best * 1000)


async def main():
    async with mt.open() as translator:
        chat = []
        for source, text in CHAT:
            target = "ar" if source == "en" else "en"
            chat.append([source, text, *await timed(translator, text, source, target)])

        for _ in range(2):  # The second run is recorded, as the first one also loads
            events, start = [], perf_counter()
            async for update in translator.stream(STORY, "en", "ar"):
                events.append([round((perf_counter() - start) * 1000), update.added, update.tail])

        demo = {
            "chat": chat,
            "stream": {"text": STORY, "events": events},
            "telegram": [MESSAGE, *await timed(translator, MESSAGE, "en", "ar", html=True)],
            "dialects": [
                QUESTION,
                [
                    [
                        name,
                        mt.VARIANTS.get(name, "Standard Arabic"),
                        *await timed(translator, QUESTION, "en", name),
                    ]
                    for name in DIALECTS
                ],
            ],
        }
    path = Path(__file__).with_name("demo.json")
    path.write_text(json.dumps(demo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


asyncio.run(main())
