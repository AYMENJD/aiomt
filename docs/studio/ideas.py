"""The ideas as whole logos."""

import shapes as s
from hats import DOWN, HATS, hat

PALETTES = {
    "Palm and mango": dict(
        one="#14b37a",
        two="#ffb02e",
        dark="#0b2a20",
        ground="#ffffff",
        eyes1="#ffffff",
        eyes2="#0b2a20",
        banner=dict(
            ground="#14b37a",
            one="#ffffff",
            two="#ffd166",
            say1="#ffffff",
            say2="#ffd166",
            eyes1="#0b2a20",
            eyes2="#0b2a20",
        ),
    ),
    "Cobalt and coral": dict(
        one="#3157f6",
        two="#ff7a59",
        dark="#111a3d",
        ground="#ffffff",
        eyes1="#ffffff",
        eyes2="#111a3d",
        banner=dict(
            ground="#4168ff",
            one="#ffffff",
            two="#ffa48c",
            say1="#ffffff",
            say2="#ffa48c",
            eyes1="#111a3d",
            eyes2="#111a3d",
        ),
    ),
    "Grape and lime": dict(
        one="#6a3ff0",
        two="#b9f03e",
        dark="#1e1238",
        ground="#ffffff",
        eyes1="#ffffff",
        eyes2="#1e1238",
        banner=dict(
            ground="#8a63ff",
            one="#ffffff",
            two="#c8f560",
            say1="#ffffff",
            say2="#c8f560",
            eyes1="#1e1238",
            eyes2="#1e1238",
        ),
    ),
    "Rose, like aioasr": dict(
        one="#ff5c7a",
        two="#ffc94d",
        dark="#21101a",
        ground="#ffffff",
        eyes1="#21101a",
        eyes2="#21101a",
        banner=dict(
            ground="#ff5c7a",
            one="#ffffff",
            two="#ffc94d",
            say1="#ffffff",
            say2="#ffc94d",
            eyes1="#21101a",
            eyes2="#21101a",
        ),
    ),
}


IDEAS = ("duo", "parrot", "coin", "bubbles", "swap")
# Two people with a paper plane that belongs to them, and how far each one goes up
TOPS = dict(gap=0, fold=-54, chest=0, wings=-78, kite=-82, held=0, watch=0)
PLANES = ("gap", "fold", "cap-plain", "chest", "wings", "kite", "held", "watch")
TOPS |= {name: -46 if name[0] == "c" else -50 for name in HATS}
DUOS = ("duo", "dot", *TOPS)


def logo_parts(idea, p):
    ink = "currentColor"
    a, i, o, m, t = (
        s.letter_a(ink),
        s.letter_i(ink, p["two"]),
        s.letter_o(ink),
        s.letter_m(ink),
        s.letter_t(ink),
    )
    if idea in DUOS:
        m = f'<g class="l lm">{people(idea, p)}</g>'
        t = s.letter_t(ink, 614)
        if idea in ("dot", "watch"):  # The plane is the dot of the i
            stem = f'<path fill="none" stroke="{ink}" stroke-width="34" d="M187 0v136"/>'
            i = f'<g class="l li">{stem}{s.plane(190, -40, 72, p["two"])}</g>'
    elif idea == "parrot":
        a = f'<g class="l la">{s.parrot(p)}</g>'
    elif idea == "coin":
        o = f'<g class="l lo">{s.coin(p)}</g>'
    elif idea == "bubbles":
        o = f'<g class="l lo">{s.bubbles(p)}</g>'
    elif idea == "swap":
        a = f'<g class="l la">{s.swap(p)}</g>'
    return f"{a}{i}{o}{m}{t}"


def logo(idea, p):
    return (
        f'<svg class="logo {idea}" viewBox="-26 -94 740 244" role="img" aria-label="aiomt">'
        f"{logo_parts(idea, p)}</svg>"
    )


# Where the picture of each idea is inside its logo: x, y, width, height
BOXES = {
    "duo": (384, 0, 204, 136),
    "parrot": (-22, -50, 158, 186),
    "coin": (224, 0, 136, 136),
    "bubbles": (224, 0, 144, 125),
    "swap": (-6, -6, 148, 148),
}

BOXES["dot"] = (384, -74, 204, 210)
BOXES |= {name: (384, top, 204, 136 - top) for name, top in TOPS.items()}
WIDTHS = {"cap": 210, "fedora": 221}
BOXES |= {name: (384, TOPS[name], WIDTHS[name.split("-")[0]], 136 - TOPS[name]) for name in HATS}


def people(idea, p):
    if idea not in HATS:
        return s.pair(idea, p) if idea in TOPS else s.duo(p)
    look = f"translate(-5 {DOWN[idea.split('-')[0]]})"
    return s.pair(idea, p, two=dict(look=look, extra=hat(idea, p)))


def picture_of(idea, p):
    if idea == "dot":
        return s.duo(p) + s.plane(488, -40, 84, p["two"])
    if idea in TOPS:
        return people(idea, p)
    draw = {"duo": s.duo, "parrot": s.parrot, "coin": s.coin, "bubbles": s.bubbles, "swap": s.swap}
    return draw[idea](p)


def mark(idea, p):
    x, y, w, h = BOXES[idea]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" role="img" aria-label="aiomt">{picture_of(idea, p)}</svg>\n'


def icon(idea, p, radius=0.227, room=0.7, bold=False):
    """The picture on a square of colour. `room` is the part of the square that it fills."""
    if bold and idea in DUOS and idea not in ("gap", "fold"):  # 16 pixels are too few for the plane
        idea = "duo"
    x, y, w, h = BOXES[idea]
    side = max(w, h) / room
    left, top = x + (w - side) / 2, y + (h - side) / 2
    body = picture_of(idea, {**p, **p["banner"]})
    if bold:  # Bigger eyes for 16 pixels
        body = body.replace(
            s.EYES,
            "M19 34a10 10 0 0 1 20 0v18a10 10 0 0 1-20 0zM58 34a10 10 0 0 1 20 0v18a10 10 0 0 1-20 0z",
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.1f} {top:.1f} {side:.1f} {side:.1f}" role="img" aria-label="aiomt">'
        f'<rect x="{left:.1f}" y="{top:.1f}" width="{side:.1f}" height="{side:.1f}" rx="{side * radius:.1f}" fill="{p["banner"]["ground"]}"/>'
        f"{body}</svg>\n"
    )
