"""Colour themes for the hat, designs for the card of a shared link, and a page to choose from both.

Every card is drawn once. The page swaps the hat in it, so each theme can be seen on each card.
"""

import base64
from pathlib import Path

import shapes as s
from hats import BRIM, CROWN, CROWN_EDGE, FELT, FELT_EDGE, VISOR, diamonds, outline

FONTS = Path(__file__).parents[1] / "theme" / "fonts"
GREEN, MANGO, SUN, INK, MINT = "#14b37a", "#ffb02e", "#ffd166", "#0b2a20", "#e6f6ee"

THEMES = {  # The felt, the brim, the ribbon, the plane, and a pattern on the ribbon
    "telegram": ("Telegram", "#229ed9", "#229ed9", "#0d5688", "#ffffff", ""),
    "airmail": ("Air mail", "#1f3f8f", "#1f3f8f", "#ffffff", "#ffffff", "airmail"),
    "rose": ("Rose, like aioasr", "#ff5c7a", "#ff5c7a", "#2a0f18", "#ffffff", ""),
    "grape": ("Grape", "#6b3fd4", "#6b3fd4", "#ffd166", "#ffffff", ""),
    "sadu": ("Sadu weaving", "#a3202e", "#a3202e", "#17110f", "#ffffff", "sadu"),
    "camel": ("Camel", "#a8622f", "#a8622f", "#3b1d0d", "#ffe9c4", ""),
    "panama": ("Panama straw", "#ffedc2", "#ffedc2", "#0b2a20", "#0b7d55", ""),
    "palm": ("Deep palm", "#08694a", "#08694a", "#ffd166", "#ffffff", ""),
    "night": ("Night sky", "#1d2a6b", "#1d2a6b", "#37b5f2", "#ffffff", ""),
    "chili": ("Chili", "#e5421f", "#e5421f", "#ffd166", "#ffffff", ""),
    "two": ("Two blues", "#229ed9", "#1f3f8f", "#ffd166", "#ffffff", ""),
    "sunset": ("Sunset", "#ff5c7a", "#6b3fd4", "#ffd166", "#ffffff", ""),
}
GAP = "var(--gap)"
BAND = "M0 -8Q50 -1 100 -8V16H0z"  # The ribbon of the fedora, and of the cap
STRAP = "M-10 2H110V26H-10z"


def pattern(name, y):
    if name == "airmail":
        return "".join(
            f'<path fill="{("#e23b3b", "#2f7de1")[i % 2]}" d="M{x} {y + 34}l12 -40h10l-12 40z"/>'
            for i, x in enumerate(range(-6, 110, 19))
        )
    if name == "sadu":
        rows = "".join(
            f'<path fill="#fff" d="M{x} {y + 12}l7 -8 7 8 -7 8z"/>'
            f'<path fill="#e8b23a" d="M{x + 4} {y + 12}l3 -3.5 3 3.5 -3 3.5z"/>'
            for x in range(-6, 110, 17)
        )
        return f'<g transform="translate(0 2)">{rows}</g>'
    return ""


def fedora(key):
    _, felt, brim, ribbon, plane, weave = THEMES[key]
    woven = (
        diamonds("#ffffff", "#e8b23a")
        if weave == "sadu"
        else f'<g clip-path="url(#on-fedora)">{pattern(weave, -8)}</g>'
    )
    return (
        outline(GAP, FELT, 16)
        + outline(GAP, BRIM, 10)
        + s.sheet(felt, FELT, 7)
        + f'<g clip-path="url(#in-fedora)"><path fill="{ribbon}" d="{BAND}"/>{woven}</g>'
        + outline(GAP, BRIM, 7)
        + s.sheet(brim, BRIM, 2)
        + s.plane(50, -24, 36, plane)
    )


def cap(key):
    _, crown, visor, ribbon, plane, weave = THEMES[key]
    return (
        outline(GAP, CROWN, 16)
        + outline(GAP, VISOR, 13)
        + f'<rect x="42" y="-42" width="16" height="10" rx="4" fill="{visor}"/>'
        + s.sheet(crown, CROWN, 7)
        + f'<g clip-path="url(#in-cap)"><path fill="{ribbon}" d="{STRAP}"/><g clip-path="url(#on-cap)">{pattern(weave, 2)}</g></g>'
        + outline(GAP, VISOR, 12)
        + s.sheet(visor, VISOR, 5)
        + s.plane(54, -17, 32, plane)
    )


def symbols():
    """All hats once, to be used by their names."""
    hats = "".join(
        f'<g id="{key}-{kind}" transform="rotate({turn} 50 50)">{draw(key)}</g>'
        for key in THEMES
        for kind, draw, turn in (("fedora", fedora, 7), ("cap", cap, 8))
    ).replace(f'fill="{GAP}" stroke="{GAP}"', 'class="gap"')
    return (
        '<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
        f'<clipPath id="in-fedora"><path d="{FELT_EDGE}"/></clipPath>'
        f'<clipPath id="in-cap"><path d="{CROWN_EDGE}"/></clipPath>'
        f'<clipPath id="on-fedora"><path d="{BAND}"/></clipPath><clipPath id="on-cap"><path d="{STRAP}"/></clipPath>{hats}</defs></svg>'
    )


def one(x, y, size, color=GREEN, eyes="#fff"):
    return (
        f'<g transform="translate({x} {y}) scale({size})"><path fill="{color}" d="{s.PERSON}"/>'
        f'<path fill="{eyes}" transform="translate(7 0)" d="{s.EYES}"/></g>'
    )


def two(x, y, size, gap, color=MANGO, key=None):
    """The one who replies. Without a key the page puts the hat on that was chosen."""
    chosen = "" if key else ' class="worn"'
    return (
        f'<g transform="translate({x} {y}) scale({size})" style="--gap:{gap}">'
        f'<path fill="{color}" d="{s.PERSON}"/><g transform="translate(-5 0)">'
        f'<path class="down" fill="{INK}" d="{s.EYES}"/></g>'
        f'<use{chosen} data-hat="{key or ""}" href="#{key or "telegram"}-fedora"/></g>'
    )


def pair(x, y, size, gap, first=GREEN, second=MANGO, eyes="#fff", key=None):
    return one(x, y, size, first, eyes) + two(x + 104 * size, y, size, gap, second, key)


def name(x, y, size, ink, gap, first=GREEN, second=MANGO, eyes="#fff", key=None):
    """The whole logo, with the top of the letters at y."""
    return (
        f'<g transform="translate({x} {y}) scale({size})">{s.letter_a(ink)}{s.letter_i(ink, second)}'
        f"{s.letter_o(ink)}{pair(384, 0, 1, gap, first, second, eyes, key)}"
        f'<path transform="translate(614 0)" fill="none" stroke="{ink}" stroke-width="34" '
        'd="M37 -36V82a37 37 0 0 0 37 37h14M0 17h88"/></g>'
    )


def text(x, y, size, words, fill, weight=600, anchor="start", extra=""):
    spacing = -0.035 * size if size > 60 else -0.015 * size
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" letter-spacing="{spacing:.1f}"{extra}>{words}</text>'
    )


def arabic(x, y, size, words, fill, weight=600, anchor="middle"):
    """Arabic letters are connected, so there is never space between them."""
    if anchor != "middle":  # In a text from right to left, the start is on the right
        anchor = "start" if anchor == "right" else "end"
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" direction="rtl" lang="ar">{words}</text>'
    )


def code(x, y, size, parts, base):
    spans = "".join(f'<tspan fill="{color or base}">{words}</tspan>' for words, color in parts)
    return (
        f'<text class="code" x="{x}" y="{y}" font-size="{size}" xml:space="preserve">{spans}</text>'
    )


def box(x, y, width, height, radius, fill):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"/>'


def hero():
    return GREEN, (
        name(72, 88, 0.56, INK, GREEN, "#fff", SUN, INK)
        + text(70, 384, 82, "Translate anything,", INK)
        + text(70, 472, 82, "in async Python.", INK)
        + text(74, 556, 30, "82 languages. No GPU, no API key.", INK, 500)
        + two(872, 262, 4.3, GREEN, SUN)
    )


def halves():
    return MINT, (
        box(600, 0, 600, 630, 0, INK)
        + text(300, 196, 150, "Hello", INK, 700, "middle")
        + arabic(900, 190, 150, "مرحبا", "#fff", 700)
        + one(346, 384, 2.5)
        + two(604, 384, 2.5, INK)
        + text(56, 580, 40, "aiomt", INK, 700)
        + text(1144, 580, 30, "82 languages", "#fff", 500, "end")
    )


def chat():
    def message(x, y, width, fill, small, large, ink, rtl):
        top = (
            text(x + 34, y + 50, 27, small, ink, 400)
            if rtl
            else arabic(x + width - 34, y + 50, 27, small, ink, 400, "right")
        )
        low = (
            arabic(x + width - 34, y + 106, 38, large, ink, 600, "right")
            if rtl
            else text(x + 34, y + 106, 38, large, ink)
        )
        return box(x, y, width, 142, 36, fill) + top + low

    return "#d9efe4", (
        name(64, 72, 0.42, INK, "#d9efe4")
        + text(1136, 124, 30, "Translation in async Python", INK, 500, "end")
        + message(
            250,
            200,
            650,
            "#fff",
            "Hi! Is the room still free?",
            "مرحباً! هل الغرفة لا تزال شاغرة؟",
            INK,
            True,
        )
        + message(
            282,
            372,
            650,
            INK,
            "أهلا! نعم، ما زالت متاحة.",
            "Hello! Yes, it's still available.",
            "#fff",
            False,
        )
        + one(48, 440, 1.6)
        + two(982, 440, 1.6, "#d9efe4")
    )


def program():
    lines = (
        (("import", "#5fd6a8"), (" aiomt ", None), ("as", "#5fd6a8"), (" mt", None)),
        (),
        (
            ("async with", "#5fd6a8"),
            (" mt.open(", None),
            ('"en"', SUN),
            (", ", None),
            ('"ar"', SUN),
            (") ", None),
            ("as", "#5fd6a8"),
            (" t:", None),
        ),
        (
            ("    await", "#5fd6a8"),
            (" t.translate(", None),
            ('"Good morning!"', SUN),
            (")", None),
        ),
    )
    return INK, (
        name(72, 88, 0.5, "#fff", INK)
        + "".join(code(72, 236 + 56 * i, 38, line, "#fff") for i, line in enumerate(lines) if line)
        + box(72, 470, 372, 98, 34, GREEN)
        + arabic(258, 534, 46, "صباح الخير!", INK)
        + pair(838, 426, 1.5, INK)
    )


def wall():
    rows = (("en", "ar", "zh", "es", "ru"), ("hi", "it", "tr", "he", "ko"))
    drawn = ""
    for row, words in enumerate(rows):
        x = (-34, -20)[row]
        for n, word in enumerate(words):
            wide = s.WORDS[word]["width"] * 0.88
            color = ("#ffffff", INK, SUN)[(n + row) % 3]
            drawn += s.word(word, x + wide / 2, (108, 600)[row], 88, color)
            x += wide + 46
    return GREEN, (
        drawn
        + name(184, 250, 1.2, INK, GREEN, "#fff", SUN, INK)
        + text(600, 476, 36, "Translation in 82 languages, in async Python", INK, 500, "middle")
    )


def paper():
    return "#ffffff", (
        name(201, 214, 1.16, INK, "#ffffff")
        + text(600, 500, 44, "Translation in 82 languages, in async Python", INK, 500, "middle")
    )


def portrait():
    return MANGO, (
        two(586, 296, 5.4, MANGO, "#fff")
        + text(70, 170, 110, "aiomt", INK, 700)
        + text(74, 470, 52, "Translation", INK)
        + text(74, 530, 52, "in async Python", INK)
    )


def talk():
    return GREEN, (
        text(600, 132, 82, "One await, 82 languages.", INK, 600, "middle")
        + box(84, 232, 300, 128, 56, "#fff")
        + '<path fill="#fff" d="M314 350h54l28 44z"/>'
        + text(234, 319, 64, "Hello", INK, 600, "middle")
        + box(836, 232, 300, 128, 56, SUN)
        + f'<path fill="{SUN}" d="M906 350h-54l-28 44z"/>'
        + arabic(986, 317, 64, "مرحبا", INK)
        + pair(396, 372, 2, GREEN, "#fff", SUN, INK)
        + text(70, 582, 44, "aiomt", INK, 700)
        + text(1130, 582, 30, "async Python", INK, 500, "end")
    )


def number():
    return "#fff6e0", (
        text(40, 520, 560, "82", GREEN, 700)
        + name(730, 92, 0.58, INK, "#fff6e0")
        + text(732, 262, 46, "languages,", INK)
        + text(732, 318, 46, "one Python library", INK)
        + pair(740, 430, 1.48, "#fff6e0")
    )


CARDS = (
    (hero, "Big headline", "The same family as the card of aioasr: logo, headline, and the one who replies looks in from the corner."),
    (halves, "Two halves", "One word in two languages. Each of the two stands in their own half."),
    (chat, "A chat", "What the library does, with a real translation in both directions."),
    (program, "The program", "For people who write code: four lines, and what comes out."),
    (wall, "Greetings", "Hello in ten languages, above and below the logo."),
    (paper, "White paper", "Only the logo and one line."),
    (portrait, "Portrait", "The hat is the star. Few words, seen from far away."),
    (talk, "Hello, مرحبا", "Both in the middle, with their words next to them."),
    (number, "82", "The number that people remember."),
)  # fmt: skip


def svg(card):
    ground, body = card()
    return f'<svg class="card" viewBox="0 0 1200 630" role="img"><path fill="{ground}" d="M0 0h1200v630H0z"/>{body}</svg>'


def alone(card, key="sadu-fedora"):
    """One card as a page of 1200 by 630, for a picture."""
    drawn = svg(card).replace("#telegram-fedora", f"#{key}")
    return f"<style>{faces()}{CSS}.card{{width:1200px;border-radius:0;box-shadow:none}}</style>{symbols()}{drawn}"


def font(file):
    data = base64.b64encode(FONTS.joinpath(file).read_bytes()).decode()
    return f"url(data:font/woff2;base64,{data})"


def faces():
    return (
        f"@font-face{{font-family:Readex;font-weight:300 700;src:{font('readex-pro.woff2')}}}"
        "@font-face{font-family:Readex;font-weight:300 700;unicode-range:U+600-6FF,U+750-77F,U+FB50-FDFF,U+FE70-FEFF;"
        f"src:{font('readex-pro-arabic.woff2')}}}"
        f"@font-face{{font-family:Code;font-weight:300 800;src:{font('google-sans-code.woff2')}}}"
    )


CSS = """
:root{--down:10px;--ink:#0b2a20;--muted:#55695f;--line:#dbe5df}
*{box-sizing:border-box}body{margin:0;background:#f4f6f4;color:var(--ink);font:17px/1.6 Readex,sans-serif}
.gap{fill:var(--gap);stroke:var(--gap)}.down{transform:translateY(var(--down))}svg{display:block;overflow:hidden}
svg text{font-family:Readex,sans-serif}svg .code{font-family:Code,monospace;font-weight:500}
main{max-width:78rem;margin:auto;padding:2.5rem 1.25rem 6rem}h1{margin:0;font-size:2.2rem;line-height:1.2;letter-spacing:-.03em}h2{scroll-margin-top:5rem;margin:4rem 0 .2rem;font-size:1.6rem;letter-spacing:-.02em}
p{max-width:46rem;margin:.4rem 0 1.2rem;color:var(--muted)}
.bar{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;gap:.5rem 1.2rem;align-items:center;padding:.7rem max(1.25rem,(100% - 75.5rem)/2);background:#fff;border-bottom:1px solid var(--line)}
.dots{display:flex;flex-wrap:wrap;gap:.35rem}.dots button{width:2.1rem;height:2.1rem;padding:0;border:3px solid #fff;border-radius:50%;box-shadow:0 0 0 1px var(--line);cursor:pointer}.dots button[aria-pressed=true]{box-shadow:0 0 0 3px var(--ink)}
.kinds{display:flex}.kinds button{font:inherit;font-size:.95rem;padding:.35rem 1rem;border:1px solid var(--ink);background:#fff;color:inherit;cursor:pointer}.kinds button:first-child{border-radius:2rem 0 0 2rem}.kinds button:last-child{border-radius:0 2rem 2rem 0;border-left:0}.kinds button[aria-pressed=true]{background:var(--ink);color:#fff}
.now{margin-left:auto;font-weight:600}button:focus-visible{outline:3px solid #229ed9;outline-offset:2px}
.hats{display:grid;grid-template-columns:repeat(auto-fill,minmax(17.5rem,1fr));gap:1rem}
.hat{padding:0;border:0;border-radius:1rem;overflow:hidden;background:#fff;font:inherit;color:inherit;text-align:left;cursor:pointer;box-shadow:0 0 0 1px var(--line)}.hat[aria-pressed=true]{box-shadow:0 0 0 4px var(--ink)}.hat span{display:block;padding:.55rem 1rem .65rem;font-weight:600}.hat svg{width:100%;height:auto}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,34rem),1fr));gap:2.2rem 1.5rem;margin-top:1.4rem}figure{margin:0}.card{width:100%;height:auto;border-radius:.9rem;box-shadow:0 0 0 1px var(--line)}figcaption{margin-top:.7rem;line-height:1.45;color:var(--muted)}figcaption b{display:block;color:var(--ink);font-size:1.1rem}
@media(max-width:40rem){.now{margin:0;width:100%}}
"""

JS = """
let theme=document.body.dataset.start,kind="fedora";
const all=q=>document.querySelectorAll(q);
function show(){
for(const u of all("[data-hat]"))u.setAttribute("href",`#${u.dataset.hat||theme}-${kind}`);
document.documentElement.style.setProperty("--down",kind==="cap"?"8px":"10px");
for(const b of all("[data-theme]"))b.setAttribute("aria-pressed",b.dataset.theme===theme);
for(const b of all("[data-kind]"))b.setAttribute("aria-pressed",b.dataset.kind===kind);
document.querySelector(".now").textContent=document.querySelector(`.dots [data-theme="${theme}"]`).title;
history.replaceState(null,"",`#${theme}-${kind}`)}
document.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;theme=b.dataset.theme||theme;kind=b.dataset.kind||kind;show()});
const [t,k]=location.hash.slice(1).split("-");if(k&&document.getElementById(`${t}-${k}`)){theme=t;kind=k}show();
"""


def swatch(key):
    """A hat on the grounds where the logo is used."""
    grounds = (
        ("#ffffff", GREEN, MANGO, "#fff"),
        (GREEN, "#fff", SUN, INK),
        (INK, GREEN, MANGO, "#fff"),
    )
    return (
        '<svg viewBox="0 0 660 230" aria-hidden="true">'
        + "".join(
            f'<path fill="{ground}" d="M{220 * i} 0h220v230h-220z"/>'
            + pair(220 * i + 27, 86, 0.8, ground, first, second, eyes, key)
            for i, (ground, first, second, eyes) in enumerate(grounds)
        )
        + "</svg>"
    )


def page(designs=CARDS, start="telegram", title="Choose a hat and a card", prefix="", hats=True):
    """The page to choose from. Without the large hats, only the bar changes the hat."""
    large = "".join(
        f'<button class="hat" type="button" data-theme="{key}">{swatch(key)}<span>{n}. {THEMES[key][0]}</span></button>'
        for n, key in enumerate(THEMES, 1)
    )
    large = f'<div class="hats">{large}</div><h2>Cards for shared links</h2>' if hats else ""
    dots = "".join(
        f'<button type="button" data-theme="{key}" title="{theme[0]}" aria-label="{theme[0]}" '
        f'style="background:linear-gradient({theme[1]} 50%,{theme[3]} 50% 68%,{theme[2]} 68%)"></button>'
        for key, theme in THEMES.items()
    )
    cards = "".join(
        f"<figure>{svg(card)}<figcaption><b>{prefix}{n + 1 if prefix else chr(65 + n)}. {label}</b>{about}</figcaption></figure>"
        for n, (card, label, about) in enumerate(designs)
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f"<title>{title}</title><style>{faces()}{CSS}</style><body data-start={start}>{symbols()}"
        f'<div class="bar"><div class="dots">{dots}</div><div class="kinds"><button type="button" data-kind="fedora">Fedora</button>'
        '<button type="button" data-kind="cap">Cap</button></div><span class="now" aria-live="polite"></span></div>'
        f"<main><h1>{title}</h1><p>Click a hat, and every card wears it. "
        "The bar stays on top, so you can change the hat while you look at a card.</p>"
        f'{large}<div class="cards">{cards}</div></main><script>{JS}</script></html>'
    )
