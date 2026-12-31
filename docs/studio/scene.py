"""The banner of the README and the button below it. They are two pictures that play one story.

A README shows them one under the other, and both start at the same time. So they share one length
and one clock, and what falls out of the banner arrives in the button.
"""

import shapes as s
from banner import BLINK, STEP, TOTAL, frames, hops, talk
from halves import GOLD, weaving
from ideas import logo_parts, people

HEIGHT, LOW = 360, 150  # Of the banner and of the button
FLOOR = HEIGHT - 40  # Where the woven band begins
TOP = f"M30 0H1170A30 30 0 0 1 1200 30V{HEIGHT - 8}A8 8 0 0 1 1192 {HEIGHT}H8A8 8 0 0 1 0 {HEIGHT - 8}V30A30 30 0 0 1 30 0Z"
BOTTOM = f"M8 0H1192A8 8 0 0 1 1200 8V{LOW - 30}A30 30 0 0 1 1170 {LOW}H30A30 30 0 0 1 0 {LOW - 30}V8A8 8 0 0 1 8 0Z"
POUR = (2.5, 4.7)  # Seconds
FALL = 1112  # Where the coffee falls, in both pictures
NAME = "Buy me a cup of Gram"
CUP = "M6 24Q6 17 13 17L67 17Q74 17 74 24L74 47.28Q74 50 72.62 52.35L56.61 79.56Q54 84 48.85 84L31.15 84Q26 84 23.39 79.56L7.38 52.35Q6 50 6 47.28Z"
EAR = "M70 28h9a12 12 0 0 1 0 24H64"
STAR = "M38.11 30.96Q40 25 41.89 30.96L44.88 40.4Q45.29 41.71 46.6 42.12L56.04 45.11Q62 47 56.04 48.89L46.6 51.88Q45.29 52.29 44.88 53.6L41.89 63.04Q40 69 38.11 63.04L35.12 53.6Q34.71 52.29 33.4 51.88L23.96 48.89Q18 47 23.96 45.11L33.4 42.12Q34.71 41.71 35.12 40.4Z"


def picture(height, shape, title, css, still, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" '
        f'role="img" aria-label="{title}"><title>{title}</title>'
        f"<style>{still}@media (prefers-reduced-motion:no-preference){{{css}}}</style>"
        f'<defs><clipPath id="card"><path d="{shape}"/></clipPath></defs><g clip-path="url(#card)">{body}</g></svg>'
    )


def play(name, *points):
    return frames(name, *points) + f".{name}{{animation:{name} {TOTAL}s infinite}}"


def life():
    """The two hop when they speak, and blink."""
    return (
        frames("h1", *hops(0.15))
        + frames("h2", *hops(1.0))
        + BLINK
        + f".one .bob{{animation:h1 {TOTAL}s infinite}}.two .bob{{animation:h2 {TOTAL}s infinite}}"
        ".eyes{transform-box:fill-box;transform-origin:center;animation:blink 5.1s infinite}.two .eyes{animation-delay:-1.7s}"
    )


def two_people(x, y, scale, p):
    return (
        f'<g transform="translate({x} {y}) scale({scale}) translate(-384 0)">'
        f"{people('fedora-sadu', p)}</g>"
    )


def pot():
    """A dallah, the pot for Arabic coffee, 110 wide and 130 high."""
    return (
        '<path fill="none" stroke="#17110f" stroke-width="9" stroke-linecap="round" d="M35 42C4 36 0 72 20 94"/>'
        f'<path fill="{GOLD}" d="M64 44C82 42 93 33 102 19C105 15 111 17 109 23C104 45 90 62 66 66z"/>'
        f'<path fill="{GOLD}" d="M24 130l5 -9C10 104 13 82 34 68C40 63 42 56 41 47H63C62 56 64 63 70 68C91 82 94 104 75 121l5 9z"/>'
        f'<path fill="{GOLD}" d="M40 48L32 32H72L64 48z"/>'
        f'<path fill="{GOLD}" d="M33 29C36 17 45 12 52 10C59 12 68 17 71 29z"/><circle cx="52" cy="6" r="5.5" fill="{GOLD}"/>'
        '<path fill="#a3202e" d="M17.500 88C15 95 15.500 102 18 108H86C88.500 102 89 95 86.500 88z"/>'
        + "".join(
            f'<path fill="#fff" d="M{x - 7} 98l7 -6.500 7 6.500 -7 6.500z"/>' for x in (31, 52, 73)
        )
        + '<path fill="none" stroke="#a3202e" stroke-width="3" d="M41 47.500h23"/>'
    )


def stream(name, d, start, end, fall):
    """Coffee that falls along a line. First its beginning arrives, and later its end."""
    gone, here, over = "stroke-dashoffset:1.05", "stroke-dashoffset:0", "stroke-dashoffset:-1.05"
    css = play(
        name,
        (0, gone),
        (start, gone),
        (start + fall, here),
        (end, here),
        (end + fall, over),
        (TOTAL, over),
    )
    line = (
        f'<path class="{name}" fill="none" stroke="{GOLD}" stroke-width="9" stroke-linecap="round" '
        f'pathLength="1" stroke-dasharray="1.05 1.05" stroke-dashoffset="1.05" d="{d}"/>'
    )
    return css, line


def steam(name, y, rise, start, count=3):
    """Steam goes from the button up into the banner."""
    css = drawn = ""
    for i in range(count):
        for turn in range(2):
            key, at = f"{name}{i}{turn}", start + 0.45 * i + 2.4 * turn
            css += play(
                key,
                (0, "opacity:0;transform:none"),
                (at, "opacity:0;transform:none"),
                (at + 0.5, f"opacity:.75;transform:translateY({-0.25 * rise:.0f}px)"),
                (at + 1.5, f"opacity:.5;transform:translateY({-0.75 * rise:.0f}px)"),
                (at + 2, f"opacity:0;transform:translateY({-rise}px)"),
                (TOTAL, f"opacity:0;transform:translateY({-rise}px)"),
            )
            drawn += (
                f'<path class="{key}" opacity="0" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" '
                f'd="M{FALL - 22 + 22 * i} {y}q-9 -10 0 -20t0 -20"/>'
            )
    return css, drawn


def band():
    return f'<g transform="translate(0 {FLOOR})">{weaving(1200, 40)}</g>'


def quiet(p):
    """The logo in the middle, on the woven band."""
    b = {**p, **p["banner"]}
    scale, top = 0.92, FLOOR - 136 * 0.92
    left = (1200 - 702 * scale) / 2
    words, css, still = talk(left + 434 * scale - 34, left + 538 * scale + 34, 22, 46, b, p["dark"])
    body = (
        f'<path fill="{b["ground"]}" d="M0 0h1200v{HEIGHT}H0z"/>{band()}'
        f'<g color="{p["dark"]}" transform="translate({left:.1f} {top:.1f}) scale({scale})">{logo_parts("fedora-sadu", b)}</g>{words}'
    )
    return picture(
        HEIGHT, TOP, "aiomt, machine translation in async Python", css + life(), still, body
    )


def coffee(p):
    """The logo on the left. On the right the two talk, and the one with the hat pours coffee."""
    b = {**p, **p["banner"]}
    size = 1.3
    x, y = 690, FLOOR - 136 * size
    words, css, still = talk(x + 66, x + 300, 12, 38, b, p["dark"])
    start, end = POUR
    rest, up = "transform:none", "transform:translateY(-52px)"
    tilt = "transform:translateY(-52px) rotate(40deg)"
    css += play(
        "pot",
        (0, rest),
        (start - 1, rest),
        (start - 0.6, up),
        (start - 0.12, tilt),
        (end, tilt),
        (end + 0.4, up),
        (end + 0.8, rest),
        (TOTAL, rest),
    )
    fall, line = stream("fall", f"M1102 202Q{FALL} 204 {FALL} 226V{HEIGHT + 6}", start, end, 0.22)
    rising, wisps = steam("w", HEIGHT + 8, 110, end + 1.1)
    logo = 0.75
    body = (
        f'<path fill="{b["ground"]}" d="M0 0h1200v{HEIGHT}H0z"/>{band()}'
        f'<g color="{p["dark"]}" transform="translate(64 122) scale({logo})">{logo_parts("fedora-sadu", b)}</g>'
        + s.word("tagline", 64 + 344 * logo, 274, 35, p["dark"])
        + two_people(x, y, size, b)
        + line
        + f'<g transform="translate(971 190)"><g class="pot" style="transform-origin:52px 80px">{pot()}</g></g>'
        + wisps
        + words
    )
    return picture(
        HEIGHT,
        TOP,
        "aiomt, machine translation in async Python",
        css + life() + fall + rising,
        still,
        body,
    )


def ground(p, stroke="#1d5442"):
    """The button. Its edge can also be seen on a dark page."""
    return f'<path fill="{p["dark"]}" stroke="{stroke}" stroke-width="4" d="{BOTTOM}"/>'


def cup(x, y, scale, star, css="", filled=""):
    """The cup of Gram. With `filled`, its star fills with coffee."""
    gold = (
        f'<path class="{filled}" style="transform-origin:40px 47px" fill="{GOLD}" d="{STAR}"/>'
        if filled
        else ""
    )
    return (
        f'<g transform="translate({x} {y}) scale({scale})"><g class="{css}" style="transform-origin:40px 84px">'
        f'<path fill="none" stroke="#fff" stroke-width="8" d="{EAR}"/><path fill="#fff" d="{CUP}"/>'
        f'<path fill="{star}" d="{STAR}"/>{gold}</g></g>'
    )


def button_coffee(p):
    """The coffee from the banner falls into the cup, and the steam goes back up."""
    start, end = POUR
    begin = start + 0.2
    fall, line = stream("fall", f"M{FALL} -6V80", begin, end + 0.2, 0.12)
    rising, wisps = steam("w", 62, 110, end + 0.5)
    none, sip = "transform:none", "transform:translate(-4px,-16px) rotate(-16deg)"
    css = play(
        "cup",
        (0, none),
        (begin + 0.12, none),
        (begin + 0.24, "transform:scale(1.05,.93)"),
        (begin + 0.42, none),
        (end + 0.5, none),
        (end + 0.65, "transform:translateY(-9px)"),
        (end + 0.8, none),
        (11.2, none),
        (11.6, sip),
        (12.2, sip),
        (12.55, none),
        (TOTAL, none),
    )
    empty, full = "transform:scale(0)", "transform:none"
    css += play(
        "full",
        (0, empty),
        (begin + 0.12, empty),
        (end + 0.3, full),
        (11.6, full),
        (12.2, empty),
        (TOTAL, empty),
    )
    for i, (dx, dy) in enumerate(((-30, -16), (-15, -27), (17, -25), (31, -14))):
        at = begin + 0.12 + 0.13 * i
        points = [(0, "opacity:0;transform:none")]
        for again in range(3):
            t = at + 0.62 * again
            points += [
                (t, "opacity:0;transform:none"),
                (t + 0.05, "opacity:1;transform:none"),
                (t + 0.25, f"opacity:1;transform:translate({dx * 0.7:.0f}px,{dy}px)"),
                (t + 0.5, f"opacity:0;transform:translate({dx}px,4px)"),
                (t + 0.51, "opacity:0;transform:none"),
            ]
        css += play(f"d{i}", *points, (TOTAL, "opacity:0;transform:none"))
        line += f'<circle class="d{i}" opacity="0" cx="{FALL}" cy="62" r="4.500" fill="{GOLD}"/>'
    body = (
        ground(p)
        + s.word("gram-en", 600, 91, 44, "#fff")
        + f'<rect x="1054" y="135" width="116" height="7" rx="3.500" fill="{GOLD}"/>'
        + line
        + wisps
        + cup(FALL - 44, 43, 1.1, "#cfe3da", "cup", "full")
    )
    return picture(LOW, BOTTOM, NAME, css + fall + rising, "", body)


def button_loom(p):
    """With every word in the banner, another piece of the cloth is woven."""
    points, x = [(0, "transform:none")], 0
    for index in range(4):
        for delay in (0.15, 1.0):
            at = index * STEP + delay
            points.append((at, f"transform:translateX({x}px)"))
            x += 150
            points.append((at + 0.55, f"transform:translateX({x}px)"))
    points += [(TOTAL - 0.6, f"transform:translateX({x}px)"), (TOTAL, "transform:none")]
    colors = ("#a3202e", "#fff", "#a3202e", GOLD)
    threads = "".join(
        f'<path stroke="{colors[i % 4]}" stroke-width="2" opacity=".55" d="M{7.5 + 15 * i} 0V{LOW}"/>'
        for i in range(80)
    )
    body = (
        weaving(1200, LOW)
        + f'<g class="warp"><path fill="{p["dark"]}" d="M0 0h1200v{LOW}H0z"/>{threads}'
        f'<rect x="-7" y="0" width="14" height="{LOW}" fill="{GOLD}"/></g>'
        + f'<rect x="262" y="27" width="676" height="96" rx="48" fill="{p["dark"]}" stroke="{GOLD}" stroke-width="4"/>'
        + s.word("gram-en", 646, 90, 44, "#fff")
        + cup(300, 32, 0.86, p["one"], "cup")
    )
    hop = play("cup", *((at, css.replace("-11px", "-8px")) for at, css in hops(1.0)))
    return picture(
        LOW, BOTTOM, NAME, play("warp", *points) + hop, ".warp{transform:translateX(1210px)}", body
    )


def button_label(p):
    """The label answers in another language, at the moment when the one with the hat does."""
    css, labels = "", ""
    low, here, high = (
        f"opacity:{o};transform:translateY({y}px)" for o, y in ((0, 26), (1, 0), (0, -26))
    )
    english = [(0, here)]
    for index, name in enumerate(("ar", "es", "fr", "tr")):
        on, off = index * STEP + 1.0, (index + 1) * STEP - 0.25
        english += [(on, here), (on + 0.2, high), (on + 0.21, low), (off, low), (off + 0.2, here)]
        css += play(
            f"l{index}",
            (0, low),
            (on, low),
            (on + 0.25, here),
            (off, here),
            (off + 0.2, high),
            (TOTAL, high),
        )
        labels += (
            f'<g class="l{index}" opacity="0">{s.word(f"gram-{name}", 600, 91, 42, "#ffd166")}</g>'
        )
    css += play("english", *english, (TOTAL, here))
    body = (
        ground(p)
        + f'<g class="english">{s.word("gram-en", 600, 91, 44, "#fff")}</g>'
        + labels
        + two_people(56, 58, 0.98, {**p, "ground": p["dark"]})
        + cup(1058, 43, 1.1, p["one"], "cup")
    )
    # The cup hops with the answer
    return picture(LOW, BOTTOM, NAME, css + life() + play("cup", *hops(1.0)), "", body)


def button_small(p):
    """The two and the cup next to the label. They hop together with those in the banner."""
    body = (
        ground(p)
        + two_people(270, 56, 0.6, {**p, "ground": p["dark"]})
        + f'<g fill="{p["dark"]}" stroke="{p["dark"]}" stroke-width="20" stroke-linejoin="round" transform="translate(398 80) scale(.6)"><path d="{CUP}"/><path fill="none" d="{EAR}"/></g>'
        + cup(398, 80, 0.6, p["one"], "cup")
        + s.word("gram-en", 718, 91, 44, "#fff")
    )
    return picture(LOW, BOTTOM, NAME, life() + play("cup", *hops(1.0)), "", body)


PAIRS = (  # The name, what happens, the banner and the button
    ("Coffee", "The one in the Sadu hat pours coffee out of the banner, into the cup on the button. The steam goes back up.", coffee, button_coffee),
    ("Loom", "Each word in the banner weaves another piece of the button.", quiet, button_loom),
    ("Translated", "When the answer comes in the banner, the button says it in another language too.", quiet, button_label),
    ("Small", "Calm: the two on the button hop and blink together with those in the banner.", quiet, button_small),
)  # fmt: skip
