"""The shapes of the logo ideas. One unit is the same everywhere: letters are 136 high, strokes 34."""

import json
from pathlib import Path

WORDS = json.loads(Path(__file__).with_name("words.json").read_text(encoding="utf-8"))

BOWL = "M136 68v68h-34v-9.1A68 68 0 1 1 136 68Z"  # An a, 136 wide
PERSON = "M0 136V50a50 50 0 0 1 100 0v86H67V98a17 17 0 0 0-34 0v38z"  # Half of the m, 100 wide
EYES = "M23 37a7.5 7.5 0 0 1 15 0v15a7.5 7.5 0 0 1-15 0zM60 37a7.5 7.5 0 0 1 15 0v15a7.5 7.5 0 0 1-15 0z"

PLANE = (  # The paper plane of aioasr, 543 by 450 around (460, 526)
    "M226.328 494.722C372.089 431.217 469.285 389.35 517.917 369.122C656.773 311.367 685.625 "
    "301.335 704.431 301.004C708.568 300.931 717.816 301.956 723.806 306.817C728.865 310.921 "
    "730.257 316.466 730.923 320.357C731.589 324.249 732.418 333.114 731.759 340.041C724.234 "
    "419.102 691.675 610.965 675.111 699.515C668.102 736.984 654.301 749.548 640.941 "
    "750.777C611.905 753.449 589.856 731.588 561.733 713.153C517.727 684.306 492.866 666.349 "
    "450.15 638.2C400.784 605.669 432.786 587.789 460.919 558.569C468.282 550.921 596.215 434.556 "
    "598.691 424C599.001 422.68 599.288 417.759 596.365 415.16C593.441 412.562 589.126 413.45 "
    "586.012 414.157C581.599 415.159 511.298 461.625 375.11 553.556C355.155 567.259 337.081 "
    "573.935 320.887 573.585C303.034 573.199 268.693 563.491 243.164 555.192C211.851 545.014 "
    "186.964 539.633 189.132 522.346C190.26 513.343 202.659 504.135 226.328 494.722Z"
)


def word(name, x, y, size, fill="currentColor", extra=""):
    """A word as an outline, centred on x, with its baseline at y. Size is the font size."""
    entry = WORDS[name]
    scale = size / 100
    left = x - entry["width"] * scale / 2
    return f'<path{extra} fill="{fill}" transform="translate({left:.1f} {y:.1f}) scale({scale:g})" d="{entry["d"]}"/>'


def letter_a(ink):
    return (
        f'<g class="l la"><g fill="none" stroke="{ink}" stroke-width="34">'
        '<circle cx="68" cy="68" r="51"/><path d="M119 0v136"/></g></g>'
    )


def letter_i(ink, dot):
    return (
        f'<g class="l li"><path fill="none" stroke="{ink}" stroke-width="34" d="M187 0v136"/>'
        f'<circle class="dot" cx="187" cy="-37" r="21" fill="{dot}"/></g>'
    )


def plane(x, y, width, fill, turn=0, gap=None):
    """The paper plane of Telegram, centred on x and y. `gap` is the colour of a gap around it."""
    scale = width / 543
    edge = (
        f' stroke="{gap}" stroke-width="{8 / scale:.0f}" stroke-linejoin="round" paint-order="stroke"'
        if gap
        else ""
    )
    return (
        f'<g class="plane"><path fill="{fill}"{edge} transform="translate({x} {y}) rotate({turn}) '
        f'scale({scale:.4f}) translate(-460 -526)" d="{PLANE}"/></g>'
    )


def letter_o(ink):
    return f'<g class="l lo"><circle cx="292" cy="68" r="51" fill="none" stroke="{ink}" stroke-width="34"/></g>'


def letter_m(ink, x=384):
    return (
        f'<g class="l lm"><path fill="none" stroke="{ink}" stroke-width="34" transform="translate({x} 0)" '
        'd="M17 0v136M17 64a42 47 0 0 1 84 0v72M101 64a42 47 0 0 1 84 0v72"/></g>'
    )


def letter_t(ink, x=612):
    return (
        f'<g class="l lt"><path fill="none" stroke="{ink}" stroke-width="34" transform="translate({x} 0)" '
        'd="M37 -36V82a37 37 0 0 0 37 37h14M0 17h88"/></g>'
    )


def person(x, body, eyes, side, name, shape=PERSON, look=None, extra=""):
    """One half of the m. `side` says where they look: 1 right, -1 left. `extra` moves with them."""
    look = look or f"translate({1 + 6 * side} 0)"
    return (
        f'<g class="person {name}" transform="translate({x} 0)"><g class="bob">'
        f'<path fill="{body}" d="{shape}"/><g class="look" transform="{look}">'
        f'<path class="eyes" fill="{eyes}" d="{EYES}"/></g>{extra}</g></g>'
    )


def duo(p, x=384):
    """The m is two people who talk to each other."""
    return person(x, p["one"], p["eyes1"], 1, "one") + person(
        x + 104, p["two"], p["eyes2"], -1, "two"
    )


SOLID = "M0 136V50a50 50 0 0 1 100 0v86z"  # Without the doorway
GAPS = (  # Half of a plane that points up is missing on the inner side
    "M0 136V50a50 50 0 0 1 100 0V52Q98 53 96 57L54 131Q52 136 47 136zM100 118V136H66Q64 134 67 132z",
    "M100 136V50a50 50 0 0 0-100 0V52Q2 53 4 57L46 131Q48 136 53 136zM0 118V136H34Q36 134 33 132z",
)
FOLDS = (  # The two wings of a plane that points up
    "M88 -46Q100 -60 100 -42V92Q100 98 94 100L4 135Q-10 139 -4 126z",
    "M12 -46Q0 -60 0 -42V92Q0 98 6 100L96 135Q110 139 104 126z",
)


def sheet(fill, d, width=10):
    """A piece of paper with soft corners."""
    return f'<path fill="{fill}" stroke="{fill}" stroke-width="{width}" stroke-linejoin="round" d="{d}"/>'


def pair(kind, p, x=384, two=None):
    """The two people and a paper plane that never flies away from them."""
    ink, ground = p.get("fly", p["dark"]), p["ground"]
    one, two = {}, two or {}
    last = ""
    if kind == "gap":
        one = dict(shape=GAPS[0], look="translate(-1 -8)")
        two = dict(shape=GAPS[1], look="translate(3 -8)")
    elif kind == "fold":
        one = dict(shape=FOLDS[0], look="translate(22 32) scale(.9)")
        two = dict(shape=FOLDS[1], look="translate(-10 32) scale(.9)")
    elif kind == "chest":
        two = dict(shape=SOLID, look="translate(-5 -4)", extra=plane(49, 103, 60, p["eyes2"]))
    elif kind == "wings":
        one = dict(extra=sheet(p["one"], "M95 -72L59 -5L95 -21z"))
        two = dict(extra=sheet(p["two"], "M5 -72L41 -5L5 -21z"))
    elif kind == "kite":
        line = (
            f'<path fill="none" stroke="{ink}" stroke-width="6" stroke-linecap="round" '
            'd="M50 2C52 -24 84 -18 104 -34"/>'
        )
        one = dict(look="translate(7 -6)", extra=line + plane(136, -50, 72, ink, 4))
        two = dict(look="translate(-1 -8)")
    elif kind == "held":
        one, two = dict(look="translate(7 -8)"), dict(look="translate(-5 -8)")
        scale = 62 / 543
        last = (
            f'<g class="plane" transform="translate({x} 0)"><path fill="{ink}" stroke="{ground}" '
            f'stroke-width="{12 / scale:.0f}" stroke-linejoin="round" paint-order="stroke" '
            f'transform="translate(102 103) scale({scale:.4f}) translate(-460 -526)" d="{PLANE}"/></g>'
        )
    elif kind == "watch":  # The plane is the dot of the i
        one, two = dict(look="translate(-7 -9)"), dict(look="translate(-9 -9)")
    return (
        person(x, p["one"], p["eyes1"], 1, "one", **one)
        + person(x + 104, p["two"], p["eyes2"], -1, "two", **two)
        + last
    )


def parrot(p):
    """The a is a parrot: it repeats what you say, in another language."""
    return (
        '<g class="parrot">'
        f'<g class="crest" fill="{p["two"]}"><path d="M60 8C40-6 34-26 42-46c12 8 22 20 26 36z"/>'
        '<path d="M74 4C66-18 72-38 88-50c6 16 6 34 0 50z"/></g>'
        f'<path fill="{p["one"]}" d="{BOWL}"/>'
        f'<circle cx="62" cy="54" r="21" fill="#fff"/><circle class="eye" cx="57" cy="54" r="10" fill="{p["dark"]}"/>'
        f'<path class="beak" fill="{p["two"]}" d="M34 48C6 42-20 56-22 88c0 9 7 13 13 8 8-7 18-8 30-6 14 2 24-8 24-22 0-10-3-18-11-20z"/></g>'
    )


FACES = (("_ain", 291, 80), ("_wen", 292, 102), ("_ya", 291, 100), ("_a", 291, 93))


def coin(p):
    """The o is a coin with a letter of every script. Only the first is shown without motion."""
    faces = "".join(
        f'<g class="face f{index}">{word(name, x, y, 92, p["eyes1"])}</g>'
        for index, (name, x, y) in enumerate(FACES)
        if not index or p.get("faces")
    )
    return f'<g class="coin"><circle cx="292" cy="68" r="68" fill="{p["one"]}"/>{faces}</g>'


def bubbles(p):
    """The o is two speech bubbles, one over the other."""
    return (
        f'<g class="b1"><path fill="{p["one"]}" d="M224 52a52 52 0 0 1 104 0 52 52 0 0 1-52 52c-9 0-17-2-24-6l-26 8 7-25a52 52 0 0 1-9-29z"/></g>'
        f'<g class="b2"><path fill="{p["two"]}" stroke="{p["ground"]}" stroke-width="9" d="M362 88a46 46 0 1 0-18 36l24 10-9-24c2-7 3-14 3-22z"/></g>'
    )


def swap(p):
    """The a and its Arabic cousin share one tile, cut from corner to corner."""
    return (
        '<g class="tile">'
        f'<path fill="{p["one"]}" d="M34 -6H138L-6 138V34A40 40 0 0 1 34 -6Z"/>'
        f'<path fill="{p["two"]}" d="M142 -2V102a40 40 0 0 1-40 40H-2z"/>'
        + f'<g class="s1g">{word("_a", 45, 68, 92, p["eyes1"])}</g>'
        + f'<g class="s2g">{word("_ain", 98, 98, 74, p["eyes2"])}</g>'
        + "</g>"
    )
