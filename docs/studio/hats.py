"""The caps and fedoras of the second person, who replies.

The head is a circle of 50 around (50, 50). A hat is drawn upright on it and turned around that
point, so it fits at every angle. The gap to the head is the one between the two people.
"""

from shapes import plane, sheet

CROWN = "M3 17V12C3 -18 22 -32 50 -32S97 -18 97 12V17z"
CROWN_EDGE = "M-.5 20.5V12C-.5 -20 20 -35.5 50 -35.5S100.5 -20 100.5 12V20.5z"
VISOR = "M20 9C4 6 -12 7 -19 13Q-22 17 -16 17.5C-4 15.5 8 16 24 17z"

FELT = "M16 9C15 -14 19 -38 33 -41C42 -43 47 -37 52 -37C57 -37 62 -44 71 -42C84 -39 86 -14 84 9z"
FELT_EDGE = (
    "M12.5 12.5C11.5 -14 15 -41 33 -44.5C43 -46.5 47 -40.5 52 -40.5C57 -40.5 62 -47.5 71 -45.5"
    "C88 -42 89.5 -14 87.5 12.5z"
)
BRIM = (
    "M-9 8C-4 6 6 11 16 13C38 17 62 17 84 13C94 11 104 6 109 8C113 11 104 20 90 23"
    "C64 28 36 28 10 23C-4 20 -13 11 -9 8z"
)

NAMES = {
    "cap": ("plain", "team", "two", "stripes", "tail", "patch", "giant", "ribbon"),
    "fedora": ("sadu", "badge", "feather", "green", "stripes", "press", "two", "team", "giant"),
}
HATS = tuple(f"{hat}-{name}" for hat, names in NAMES.items() for name in names)
DOWN = {"cap": 8, "fedora": 10}  # How far the eyes go down to make room
SADU = {"felt": "#a3202e", "band": "#17110f", "thread": "#ffffff", "gold": "#e8b23a"}
RIBBON = "M12.7 -7.2Q50 -1 88.2 -7.4L87.5 12.5H12.5z"


def outline(ground, d, width):
    return (
        f'<path fill="{ground}" stroke="{ground}" stroke-width="{width}" '
        f'stroke-linejoin="round" d="{d}"/>'
    )


def cut(kind, edge, body):
    """Only the part of the body that is on the hat."""
    if not body:
        return ""
    return (
        f'<clipPath id="{kind}"><path d="{edge}"/></clipPath><g clip-path="url(#{kind})">{body}</g>'
    )


def stroke(color, d, width):
    return f'<path fill="none" stroke="{color}" stroke-width="{width}" d="{d}"/>'


def tail(p):
    """The colours of both people, like on the tail of an airliner."""
    return (
        f'<path fill="{p["two"]}" d="M40 30C60 16 70 -10 72 -50H120V30z"/>'
        f'<path fill="{p["one"]}" d="M56 30C78 16 88 -8 90 -50H120V30z"/>'
    )


def diamonds(thread, gold):
    """The weaving on the ribbon. Everything is inside of it, so it needs no clip path."""
    parts = []
    for x, y in ((20, 1.2), (35, 2.6), (50, 3.1), (65, 2.6), (80, 1.2)):
        for color, w, h in ((thread, 6.6, 5.6), (gold, 3, 2.5)):
            parts.append(f'<path fill="{color}" d="M{x - w:g} {y:g}l{w} -{h} {w} {h} -{w} {h}z"/>')
    return "".join(parts)


def cap(name, p, ink, light):
    crown = visor = button = ink
    one, two, ground = p["one"], p["two"], p["ground"]
    inside, over = "", plane(52, -8, 50, two)
    if name == "team":
        crown = visor = button = one
        over = plane(52, -8, 50, light)
    elif name == "two":
        crown = one
        over = plane(54, -9, 48, light)
    elif name == "stripes":
        inside = stroke(one, "M-10 14C30 14 60 4 110 -34", 11)
        inside += stroke(two, "M-10 28C34 28 70 16 116 -18", 9)
        over = plane(34, -14, 30, two)
    elif name == "tail":
        inside, over = tail(p), plane(33, -8, 38, p["shine"])
    elif name == "patch":
        over = f'<circle cx="50" cy="-7" r="21" fill="{one}"/>' + plane(48.5, -6.5, 27, light)
    elif name == "giant":
        inside, over = plane(58, -4, 96, two, -4), ""
    elif name == "ribbon":
        inside = f'<rect x="-10" y="4" width="120" height="20" fill="{one}"/>'
        over = plane(54, -14, 32, two)
    seam = outline(ground, VISOR, 12) if visor != crown else ""
    return (
        outline(ground, CROWN, 16)
        + outline(ground, VISOR, 13)
        + f'<rect x="42" y="-42" width="16" height="10" rx="4" fill="{button}"/>'
        + sheet(crown, CROWN, 7)
        + cut(f"cap-{name}", CROWN_EDGE, inside)
        + seam
        + sheet(visor, VISOR, 5)
        + over
    )


def fedora(name, p, ink, light):
    def band(color, y=-8, height=24):
        end = y + height
        return f'<path fill="{color}" d="M0 {y}Q50 {y + 7} 100 {y}V{end}Q50 {end + 7} 0 {end}z"/>'

    def tucked(color):
        """The plane behind the band, with a gap to the felt."""
        return f'<g class="tucked">{plane(86, -20, 42, color, -10, ground)}</g>'

    one, two, ground = p["one"], p["two"], p["ground"]
    felt = brim = ink
    inside, behind, over = band(one), "", plane(50, -21, 40, two)
    if name == "sadu":  # Its colours are its own, on every ground
        c = {**SADU, **p.get("hat", {})}
        felt = brim = c["felt"]
        inside = ""
        behind = f'<path fill="{c["band"]}" d="{RIBBON}"/>' + diamonds(c["thread"], c["gold"])
        over = plane(50, -24, 36, c.get("plane", c["thread"]))
    elif name == "badge":  # The exact shape, an id for a clip path can be only once in a page
        inside, behind = "", f'<path fill="{one}" d="{RIBBON}"/>'
    elif name == "feather":
        inside, behind, over = band(two), tucked(two), ""
    elif name == "green":
        behind, over = tucked(one), ""
    elif name == "stripes":
        inside, behind, over = band(two, -14, 10) + band(one, -5), tucked(two), ""
    elif name == "press":
        paper, print_ = ("#ffffff", p["dark"]) if ink != "#ffffff" else (one, "#ffffff")
        card = (
            f'<g transform="translate(66 -14) rotate(12)"><rect x="-15" y="-20" width="30" '
            f'height="34" rx="4" fill="{paper}"/>{plane(-0.5, -5, 21, print_)}</g>'
        )
        inside, over = card + band(two, -4), ""
    elif name == "two":
        brim = one
    elif name == "team":
        felt = brim = one
        inside, over = band(ink), plane(50, -22, 40, light)
    elif name == "giant":
        inside, over = plane(54, -18, 88, two, -6), ""
    return (
        outline(ground, FELT, 16)
        + outline(ground, BRIM, 10)
        + sheet(felt, FELT, 7)
        + cut(f"fedora-{name}", FELT_EDGE, inside)
        + behind
        + outline(ground, BRIM, 7)
        + sheet(brim, BRIM, 2)
        + over
    )


def hat(kind, p):
    sort, name = kind.split("-")
    ink = p.get("fly", p["dark"])
    light = p["dark"] if p["one"] == "#ffffff" else "#ffffff"
    p = {**p, "shine": p["dark"] if ink == "#ffffff" else "#ffffff"}
    draw, turn = (cap, 8) if sort == "cap" else (fedora, 7)
    return f'<g class="hat" transform="rotate({turn} 50 50)">{draw(name, p, ink, light)}</g>'
