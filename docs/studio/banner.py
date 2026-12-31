"""Animated banners for a README. Each is one SVG file that moves without scripts and stands still for people who turned motion off."""

import shapes as s
from ideas import DUOS, TOPS, logo_parts

PAIRS = (("en", "ar"), ("zh", "es"), ("fr", "hi"), ("ru", "tr"))
STEP = 3.2  # Seconds for one pair
TOTAL = STEP * len(PAIRS)


def frames(name, *points):
    """Keyframes from (second, css) pairs."""
    return (
        f"@keyframes {name}{{"
        + "".join(f"{100 * at / TOTAL:.2f}%{{{css}}}" for at, css in points)
        + "}"
    )


def bubble(name, x, y, size, fill, ink, side, css):
    """A speech bubble whose tail points down at x. Side -1 grows to the left, 1 to the right."""
    width = s.WORDS[name]["width"] * size / 100 + size * 1.15
    height = size * 1.75
    left = x - width + size * 0.95 if side < 0 else x - size * 0.95
    tail = f"M{x - 13:.1f} {y + height - 6:.1f}h26l{-4 * side - 13:.1f} 26z"
    return (
        f'<g class="{css}" style="transform-origin:{x}px {y + height + 20:.0f}px">'
        f'<rect x="{left:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" rx="{size * 0.7:.1f}" fill="{fill}"/>'
        f'<path fill="{fill}" d="{tail}"/>'
        + s.word(name, left + width / 2, y + height / 2 + size * 0.34, size, ink)
        + "</g>"
    )


def talk(left, right, y, size, p, ink):
    """The words of the two people, and the CSS that shows one pair after the other."""
    css, shapes = [], []
    gone = "opacity:0;transform:scale(.2)"
    here = "opacity:1;transform:none"
    for index, (first, second) in enumerate(PAIRS):
        start = index * STEP
        for side, name, x, delay, fill in (
            (-1, first, left, 0.15, p["say1"]),
            (1, second, right, 1.0, p["say2"]),
        ):
            key = f"{'q' if side < 0 else 'r'}{index}"
            on, off = start + delay, start + STEP - 0.12
            points = [
                (0, gone),
                (on, gone),
                (on + 0.16, "opacity:1;transform:scale(1.07)"),
                (on + 0.28, here),
                (off - 0.14, here),
                (off, gone),
                (TOTAL, gone),
            ]
            css.append(frames(key, *points) + f".{key}{{animation:{key} {TOTAL}s infinite}}")
            shapes.append(bubble(name, x, y, size, fill, ink, side, f"say {key}"))
    # Without motion only the first pair is there
    still = ",".join(f".{side}{index}" for side in "qr" for index in range(1, len(PAIRS)))
    return "".join(shapes), "".join(css), f"{still}{{opacity:0}}"


def hops(delay):
    """The speaker hops twice while the word appears."""
    points = [(0, "transform:none")]
    for index in range(len(PAIRS)):
        at = index * STEP + delay
        points += [
            (at, "transform:none"),
            (at + 0.13, "transform:translateY(-11px)"),
            (at + 0.26, "transform:none"),
            (at + 0.37, "transform:translateY(-6px)"),
            (at + 0.5, "transform:none"),
        ]
    return [*points, (TOTAL, "transform:none")]


BLINK = "@keyframes blink{0%,46%,50%,93%,97%,100%{transform:none}48%,95%{transform:scaleY(.12)}}"


def banner(idea, p, width=1200, height=320, radius=36):
    """The name, with its people talking above it."""
    scale = 0.92
    high = TOPS.get(idea, 0) < 0  # The words need a place above the plane
    height += 60 if high else 0
    speakers = (434, 538) if idea in DUOS else {"parrot": (6, 272)}.get(idea)
    if speakers:
        left, top = (width - 702 * scale) / 2, height - 136 * scale - 42
    else:
        scale = 1.15
        left, top = (width - 702 * scale) / 2, height / 2 - 48 * scale
    p = {**p, **p["banner"], "faces": True}
    words = css = still = ""
    if speakers:
        first, second = (left + x * scale for x in speakers)
        if high:
            first, second = first - 34, second + 34
        size = 46
        words, css, still = talk(
            first, second, top - size * 1.75 - (102 if high else 42), size, p, p["dark"]
        )
    moves = ""
    if idea in DUOS:
        moves = (
            frames("h1", *hops(0.15))
            + frames("h2", *hops(1.0))
            + BLINK
            + f".one .bob{{animation:h1 {TOTAL}s infinite}}.two .bob{{animation:h2 {TOTAL}s infinite}}"
            ".eyes{transform-box:fill-box;transform-origin:center;animation:blink 5.1s infinite}.two .eyes{animation-delay:-1.7s}"
        )
    elif idea == "parrot":
        moves = (
            frames("h1", *hops(0.15)) + BLINK + f".parrot{{animation:h1 {TOTAL}s infinite}}"
            ".eye{transform-box:fill-box;transform-origin:center;animation:blink 5.1s infinite}"
        )
    elif idea == "coin":
        turns = [(0, "transform:none")]
        for index in range(len(PAIRS)):
            at = index * STEP + STEP - 0.6
            turns += [
                (at, "transform:none"),
                (at + 0.29, "transform:scaleX(0)"),
                (at + 0.58, "transform:none"),
            ]
            seen, end = index * STEP - 0.31, index * STEP + STEP - 0.31
            points = [
                (max(seen, 0), "opacity:1"),
                (end - 0.005, "opacity:1"),
                (end, "opacity:0"),
                (TOTAL, "opacity:0"),
            ]
            if index:
                points = [(0, "opacity:0"), (seen - 0.005, "opacity:0"), *points]
            else:
                points = [
                    *points[:3],
                    (TOTAL - 0.315, "opacity:0"),
                    (TOTAL - 0.31, "opacity:1"),
                    (TOTAL, "opacity:1"),
                ]
            moves += (
                frames(f"f{index}", *points) + f".f{index}{{animation:f{index} {TOTAL}s infinite}}"
            )
        moves += (
            frames("turn", *turns)
            + f".coin{{transform-origin:292px 68px;animation:turn {TOTAL}s infinite}}"
        )
        still = ".f1,.f2,.f3{opacity:0}"
    elif idea == "bubbles":
        moves = (
            frames("h1", *hops(0.15))
            + frames("h2", *hops(1.0))
            + f".b1{{animation:h1 {TOTAL}s infinite}}.b2{{animation:h2 {TOTAL}s infinite}}"
        )
    elif idea == "swap":
        first, second, ways = (
            [],
            [],
            (
                "transform:none",
                "transform:translate(53px,30px)",
                "transform:translate(-53px,-30px)",
            ),
        )
        for index in range(len(PAIRS)):
            before, after = (0, 1) if index % 2 == 0 else (1, 0)
            for points, way in ((first, ways[1]), (second, ways[2])):
                states = (ways[0], way)
                points += [
                    (index * STEP + 0.6, states[before]),
                    (index * STEP + 1.0, states[after]),
                ]
        moves = "".join(
            frames(name, (0, ways[0]), *points, (TOTAL, ways[0]))
            + f".{name}g{{animation:{name} {TOTAL}s infinite}}"
            for name, points in (("s1", first), ("s2", second))
        )
    ink = p["dark"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="aiomt">'
        f"<title>aiomt</title><style>{still}@media (prefers-reduced-motion:no-preference){{{css}{moves}}}</style>"
        f'<rect width="{width}" height="{height}" rx="{radius}" fill="{p["ground"]}"/>'
        f'<g color="{ink}" transform="translate({left:.1f} {top:.1f}) scale({scale})">{logo_parts(idea, p)}</g>{words}</svg>'
    )
