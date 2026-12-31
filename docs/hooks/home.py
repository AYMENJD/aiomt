"""Fill the home page, and the values that change with a release in every page."""

import html
import json
import re
import sys
from datetime import date
from pathlib import Path
from runpy import run_path

import tomllib
from properdocs.exceptions import PluginError
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer

DOCS = Path(__file__).parent.parent
SNIPPETS = DOCS / "snippets"
PACKAGE = DOCS.parent / "aiomt"
sys.path.insert(0, str(DOCS / "studio"))

import banner  # noqa: E402
import make  # noqa: E402
import page as logo  # noqa: E402

VERSION = tomllib.loads((PACKAGE / "rust/Cargo.toml").read_text(encoding="utf-8"))["package"][
    "version"
]
PYTHON = tomllib.loads((DOCS.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"][
    "requires-python"
].removeprefix(">=")
PACKS = json.loads((PACKAGE / "_catalog.json").read_text(encoding="utf-8"))["packs"]
INSTALL = "pip install --pre aiomt" if re.search("[a-z]", VERSION) else "pip install aiomt"

_tables = run_path(str(PACKAGE / "_languages.py"))
NAMES, NATIVE, VARIANTS = (_tables[n] for n in ("LANGUAGES", "NATIVE_NAMES", "VARIANTS"))

SCENES = (
    ("chat", "Chat", "Everyone writes in their own language"),
    ("stream", "Streaming", "Ten times slower than it was"),
    ("telegram", "Telegram", "Formatting moves with its words"),
    ("dialects", "Dialects", "One question, four ways to ask it"),
)
TEXTS = (("Message", 10), ("Web page", 800), ("Report", 10_000), ("Novel", 90_000))
BOARD = (
    (
        ("A chat message", "getting-started/quickstart/"),
        ("A Telegram message", "guides/html/"),
    ),
    (("A whole book", "guides/streaming/"), ("A file, in the terminal", "guides/command-line/")),
    (
        ("The subtitles of a film", "guides/recipes/#subtitles"),
        ("A thousand product names", "guides/many-texts/"),
    ),
    (
        ("The talk in a video", "guides/speech/"),
        ("What someone says right now", "guides/speech/#live-captions"),
    ),
    (("Something for friends in Cairo", "guides/languages/#dialects-and-other-variants"),),
    (("Something that never goes online", "guides/models/#work-offline"),),
    (("I have a small server", "guides/small-servers/"),),
)
RTL = {"ar", "he", "fa", "ur", "ps"}


def speed():
    return json.loads((SNIPPETS / "speed.json").read_text(encoding="utf-8"))


def install():
    return (
        '<div class="install highlight no-copy"><pre><code>'
        f'<span class="prompt" aria-hidden="true">$ </span>{INSTALL}</code></pre>'
        f'<button type="button" class="install-copy" data-copy="{INSTALL}">Copy</button></div>'
    )


def mark():
    """The two people of the logo greet each other."""
    ink = "#0b2a20"
    colours = {"say1": "#ffffff", "say2": "#ffd166"}
    # The bubbles are drawn in units of the banner, and moved over the people
    words, moves, still = banner.talk(24, 180, -178, 38, colours, ink)
    total = banner.TOTAL
    moves += (
        banner.frames("h1", *banner.hops(0.15))
        + banner.frames("h2", *banner.hops(1.0))
        + f".hero .one .bob{{animation:h1 {total}s infinite}}"
        + f".hero .two .bob{{animation:h2 {total}s infinite}}"
    )
    return (
        f"<style>{still}@media (prefers-reduced-motion:no-preference){{{moves}}}</style>"
        '<svg class="mark" viewBox="-118 -184 440 322" aria-hidden="true">'
        f"{logo.people(make.IDEA)}{words}</svg>"
    )


def code_lines(source):
    marked = highlight(source, PythonLexer(), HtmlFormatter(nowrap=True)).rstrip("\n")
    return "".join(
        f'<span class="ln" data-n="{number}">{line or " "}\n</span>'
        for number, line in enumerate(marked.split("\n"), 1)
    )


def way(code):
    return f' lang="{code}" dir="{"rtl" if code.split("-")[0] in RTL else "ltr"}"'


def step(at, body, css, lines="", who=""):
    """A part of a scene that comes `at` milliseconds after the start."""
    return (
        f'<div class="step {css}" data-at="{at}" data-lines="{lines}" data-who="{who}">{body}</div>'
    )


def chat_view(demo):
    out = []
    for index, (source, text, translated, took) in enumerate(demo["chat"]):
        target = "ar" if source == "en" else "en"
        side = "one" if source == "en" else "two"
        start = 300 + index * 1900
        read = step(
            start + 750,
            f"<p{way(target)}>{html.escape(translated)}</p><small>{took} ms</small>",
            "read",
            "11",
        )
        out.append(
            step(start, f"<p{way(source)}>{html.escape(text)}</p>{read}", f"say {side}", "10", side)
        )
    return "".join(out)


def stream_view(demo):
    data = demo["stream"]
    final = "".join(event[1] for event in data["events"])
    paragraphs = data["text"].split("\n\n")
    return (
        f'<div class="story"{way("en")}>'
        + "".join(f"<p>{html.escape(part)}</p>" for part in paragraphs)
        + f'</div><div class="story made"{way("ar")}>{html.escape(final)}</div>'
    )


def telegram_html(source):
    """The message as Telegram shows it. Every tag gets a number, the same in both languages."""
    counts = {}

    def number(match):
        name = match[1]
        counts[name] = counts.get(name, 0) + 1
        key = f' data-k="{name}{counts[name]}"'
        if name == "tg-spoiler":
            return f'<span class="spoiler"{key}>'
        if name == "a":
            return f'<span class="link"{key}>'
        return f"<{name}{key}>"

    shown = re.sub(r"<([a-z-]+)(?: [^>]*)?>", number, source)
    shown = shown.replace("</tg-spoiler>", "</span>").replace("</a>", "</span>")
    shown = re.sub(r"\n*(<blockquote.*?</blockquote>)\n*", r"\1", shown)
    return shown.replace("\n", "<br>")


def telegram_view(demo):
    source, translated, took = demo["telegram"]
    return step(
        300, f"<div{way('en')}>{telegram_html(source)}</div>", "note one", "14", "one"
    ) + step(
        1600,
        f"<div{way('ar')}>{telegram_html(translated)}</div><small>{took} ms</small>",
        "note two",
        "15",
        "two",
    )


def dialects_view(demo):
    question, forms = demo["dialects"]
    out = [step(300, f"<p{way('en')}>{html.escape(question)}</p>", "say one", "9", "one")]
    for index, (code, name, text, _) in enumerate(forms):
        out.append(
            step(
                1300 + index * 900,
                f"<small><code>{code}</code> {name}</small><p{way(code)}>{html.escape(text)}</p>",
                "form",
                "12",
                "two",
            )
        )
    return "".join(out)


VIEWS = {
    "chat": chat_view,
    "stream": stream_view,
    "telegram": telegram_view,
    "dialects": dialects_view,
}


def stage():
    demo = json.loads((SNIPPETS / "demo.json").read_text(encoding="utf-8"))
    tabs, panels, views = [], [], []
    for index, (name, title, state) in enumerate(SCENES):
        source = (SNIPPETS / f"{name}.py").read_text(encoding="utf-8")
        hidden = " hidden" if index else ""
        tabs.append(
            f'<button type="button" role="tab" id="stage-tab-{name}" data-name="{name}" data-state="{state}"'
            f' aria-controls="stage-{name}" aria-selected="{str(not index).lower()}"'
            f"{' tabindex=-1' if index else ''}>{title}</button>"
        )
        panels.append(
            f'<div role="tabpanel" id="stage-{name}" class="code highlight no-copy" aria-labelledby="stage-tab-{name}"'
            f' tabindex="0"{hidden}><pre><code>{code_lines(source)}</code></pre></div>'
        )
        views.append(f'<div class="view" data-scene="{name}"{hidden}>{VIEWS[name](demo)}</div>')
    events = json.dumps(demo["stream"]["events"], ensure_ascii=False, separators=(",", ":"))
    events = events.replace("</", "<\\/")
    return (
        '<section class="stage" data-tabs aria-label="Programs written with aiomt">'
        f'<div class="stage-tabs" role="tablist" aria-label="Examples">{"".join(tabs)}</div>'
        f'<div class="stage-code">{"".join(panels)}</div>'
        f'<div class="deck"><p class="deck-state">{SCENES[0][2]}</p>'
        f'<div class="deck-view" tabindex="0">{"".join(views)}</div>'
        '<div class="deck-foot"><svg class="mark" viewBox="-8 -50 124 186" aria-hidden="true">'
        f"{logo.person(0, 1, 'one', make.IDEA)}</svg>"
        '<button type="button" class="play"><svg viewBox="0 0 20 20" aria-hidden="true">'
        '<path d="M15.8 7.2A6.5 6.5 0 1 0 16.5 11M16.3 3.4v4h-4"/></svg><span>Play again</span></button>'
        '<svg class="mark" viewBox="-8 -50 124 186" aria-hidden="true">'
        f"{logo.person(0, -1, 'two', make.IDEA)}</svg></div></div>"
        '<p class="stage-note">Recorded with the real library, on a laptop.</p>'
        f'<script type="application/json" class="demo-data">{events}</script></section>'
    )


def spoken(seconds):
    """120 -> 2 min 0 s. The script has the same rule."""
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 10:
        return f"{seconds:.1f} s"
    if seconds < 90:
        return f"{seconds:.0f} s"
    return f"{int(seconds // 60)} min {int(seconds % 60)} s"


def race():
    """How long texts take, on the setups that were measured."""
    data = speed()
    chosen = TEXTS[3]
    texts = TEXTS[1:]
    options = "".join(
        f'<label><input type="radio" name="length" value="{words}"'
        f"{' checked' if words == chosen[1] else ''}><span>{name}</span></label>"
        for name, words in texts
    )
    slowest = min(row["speed"] for row in data["setups"])
    rows = "".join(
        f'<li data-speed="{row["speed"]}"><span class="race-name">{html.escape(row["name"])}'
        f"<small>{html.escape(row['note'])}</small></span>"
        f'<span class="race-bar"><i style="--part:{slowest / row["speed"]:.4f}"></i>'
        f"<b>{spoken(chosen[1] / row['speed'])}</b></span></li>"
        for row in data["setups"]
    )
    return (
        f'<div class="race"><fieldset><legend>Text</legend>{options}</fieldset>'
        f'<p class="race-title">Time to translate <b>{chosen[1]:,} words</b></p><ol>{rows}</ol>'
        f'<p class="race-note">Calculated from speeds measured on {html.escape(data["machine"])}, '
        'English to Arabic. <a href="guides/performance/">How it was measured</a></p></div>'
    )


def megabytes(*names):
    return sum(PACKS[name][1] for name in names) / 1e6


def language_size(code):
    return megabytes(code, f"{code}_in", f"{code}_out")


def languages():
    data = [
        [code, name, NATIVE[code], round(language_size(code), 1)] for code, name in NAMES.items()
    ]
    items = "".join(
        f'<li{" class=on" if code in ("en", "ar") else ""}><button type="button" data-code="{code}">'
        f'<b>{code}</b><bdi lang="{code}">{native}</bdi></button></li>'
        for code, _, native, _ in data
    )

    def field(name, value):
        return (
            f'<span class="s">"</span><input type="text" name="{name}" value="{value}" spellcheck="false" '
            f'autocomplete="off" autocapitalize="off" aria-label="Type the {name} language or its code" size="4">'
            '<span class="s">"</span>'
        )

    return (
        '<div class="editor"><p class="editor-line">mt.open('
        f"{field('source', 'en')}, {field('target', 'ar')})</p>"
        f'<ul class="complete" aria-label="Languages">{items}</ul>'
        '<p class="complete-doc" role="status"></p>'
        f'<script type="application/json">{json.dumps([round(megabytes("core"), 1), data], ensure_ascii=False, separators=(",", ":"))}</script></div>'
    )


def board():
    rows = "".join(
        '<div class="row">'
        + "".join(f'<a href="{url}">{html.escape(text)}</a>' for text, url in row)
        + "</div>"
        for row in BOARD
    )
    return (
        '<svg class="mark small" viewBox="0 -50 221 186" aria-hidden="true">'
        f"{logo.people(make.IDEA)}</svg>"
        f'<div class="board-text"><h2>What do you want to translate?</h2><nav aria-label="Guides">{rows}</nav></div>'
    )


def language_table():
    rows = [f"| {name} | <bdi>{NATIVE[code]}</bdi> | `{code}` |" for code, name in NAMES.items()]
    return "\n".join(["| Language | Its own name | Code |", "| --- | --- | --- |", *rows])


def variant_table():
    rows = [f"| {name} | `{code}` |" for code, name in VARIANTS.items()]
    return "\n".join(["| Variant | Code |", "| --- | --- |", *rows])


def speed_table():
    rows = [
        f"| {r['name']}, {r['note']} | {r['speed']:,.0f} | {r['message']} ms |"
        for r in speed()["setups"]
    ]
    return "\n".join(["| Setup | Words in a second | Chat message |", "| --- | --- | --- |", *rows])


def engine_table():
    """This engine against the original TinyTranslate."""
    rows = [
        f"| {r['name']} | {r['ours']:.1f} s | {r['original']:.1f} s | {r['original'] / r['ours']:.1f}x |"
        for r in speed()["engine"]
    ]
    return "\n".join(
        [
            "| 100 news sentences | aiomt | TinyTranslate | Faster |",
            "| --- | --- | --- | --- |",
            *rows,
        ]
    )


PARTS = {
    "install": install,
    "mark": mark,
    "stage": stage,
    "race": race,
    "languages": languages,
    "board": board,
}


def values():
    data = speed()
    by_name = {row["id"]: row["speed"] for row in data["setups"]}
    return {
        "install": INSTALL,
        "install_speech": INSTALL.replace("aiomt", '"aiomt[speech]"'),
        "version": VERSION,
        "python": PYTHON,
        "languages": str(len(NAMES)),
        "variants": str(len(VARIANTS)),
        "core_mb": f"{megabytes('core'):.0f}",
        "language_mb": f"{language_size('en'):.0f}",
        "pair_mb": f"{megabytes('core') + language_size('en') + language_size('ar'):.0f}",
        "all_gb": f"{sum(size for _, size in PACKS.values()) / 1e9:.1f}",
        "language_table": language_table(),
        "variant_table": variant_table(),
        "speed_table": speed_table(),
        "engine_table": engine_table(),
        "faster": f"{min(r['original'] / r['ours'] for r in data['engine']):.0f}",
        "machine": data["machine"],
        **{f"speed_{name}": f"{value:,.0f}" for name, value in by_name.items()},
        **{name: str(value) for name, value in data["values"].items()},
    }


def on_config(config):
    config.extra["people"] = logo.people(make.IDEA)
    config.copyright = f"© {date.today().year} {config.site_author}, Apache-2.0"
    return config


def on_page_content(content, page, config, files):
    """The parts are added after Markdown ran, it would change their HTML."""

    def fill(match):
        name = match.group(1)
        if name not in PARTS:
            raise PluginError(f"{page.file.src_uri} asks for an unknown part: {name}")
        return PARTS[name]()

    return re.sub(r"<!-- home:([\w-]+) -->", fill, content)


def on_page_markdown(markdown, page, config, files):
    known = values()

    def fill(match):
        name = match.group(1)
        if name not in known:
            raise PluginError(f"{page.file.src_uri} asks for an unknown value: {name}")
        return known[name]

    return re.sub(r"\{\{ (\w+) \}\}", fill, markdown)
