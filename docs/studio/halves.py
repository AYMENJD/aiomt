"""More cards with two halves: one language on each side, and Sadu weaving between them."""

import shapes as s
from cards import GREEN, INK, MANGO, MINT, SUN, arabic, box, code, name, one, text, two

RED, BLACK, CREAM, GOLD = "#a3202e", "#17110f", "#fbf1e0", "#e8b23a"
LINE = "82 languages, in async Python"


def weaving(length, height):
    """A woven band from left to right, 100 high before it is scaled."""
    scale = height / 100
    count = int(length / scale / 60) + 2
    start = (length / scale - 60 * count) / 2  # The pattern is the same at both ends
    parts = [box(0, 0, length / scale, 100, 0, BLACK)]
    for y, tall, fill in (
        (0, 9, RED),
        (9, 3, "#fff"),
        (30, 40, RED),
        (88, 3, "#fff"),
        (91, 9, RED),
    ):
        parts.append(box(0, y, length / scale, tall, 0, fill))
    for n in range(count):
        x = start + 60 * n
        teeth = "".join(
            f"M{x + 20 * i:.1f} 28l10 -13 10 13zM{x + 20 * i:.1f} 72l10 13 10 -13z"
            for i in range(3)
        )
        parts.append(f'<path fill="#fff" d="{teeth}"/>')
        for wide, tall, fill in ((25, 17, "#fff"), (18, 12, BLACK), (9, 6, GOLD)):
            parts.append(
                f'<path fill="{fill}" d="M{x + 30 - wide:.1f} 50l{wide} -{tall} {wide} {tall} -{wide} {tall}z"/>'
            )
        parts.append(
            f'<path fill="{BLACK}" d="M{x - 7:.1f} 30h14l-7 9zM{x - 7:.1f} 70h14l-7 -9z"/>'
        )
    return (
        f'<svg width="{length:.1f}" height="{height}" viewBox="0 0 {length / scale:.2f} 100">'
        f"{''.join(parts)}</svg>"
    )


def right(color, x=600):
    return box(x, 0, 1200 - x, 630, 0, color)


def upright(x, width):
    """The band from top to bottom, with its middle at x."""
    return f'<g transform="translate({x + width / 2} 0) rotate(90)">{weaving(630, width)}</g>'


def seam():
    return MINT, (
        right(INK)
        + text(279, 196, 145, "Hello", INK, 700, "middle")
        + arabic(921, 190, 145, "مرحبا", "#fff", 700)
        + one(280, 384, 2.4)
        + two(688, 384, 2.4, INK)
        + upright(600, 84)
        + name(44, 547, 0.27, INK, MINT)
        + text(1152, 584, 28, "82 languages", "#fff", 500, "end")
    )


def carpet():
    return CREAM, (
        right(INK)
        + name(56, 76, 0.4, INK, CREAM)
        + text(1144, 128, 30, LINE, "#fff", 500, "end")
        + text(198, 416, 112, "Hello", INK, 700, "middle")
        + arabic(1018, 410, 112, "مرحبا", "#fff", 700)
        + one(384, 269, 1.8)
        + two(640, 269, 1.8, INK)
        + f'<g transform="translate(0 514)">{weaving(1200, 116)}</g>'
    )


def slant():
    return MINT, (
        f'<path fill="{INK}" d="M720 0H1200V630H480z"/>'
        + f'<g transform="translate(720 0) rotate(110.854) translate(-40 -36)">{weaving(760, 72)}</g>'
        + text(312, 200, 150, "Hello", INK, 700, "middle")
        + arabic(944, 194, 150, "مرحبا", "#fff", 700)
        + one(150, 384, 2.4)
        + two(640, 384, 2.4, INK)
        + name(938, 510, 0.3, "#fff", INK)
        + text(1144, 600, 26, "82 languages", "#fff", 500, "end")
    )


def rows():
    return MINT, (
        text(70, 214, 190, "Hello", INK, 700)
        + one(850, 70, 2.3)
        + box(0, 280, 1200, 350, 0, INK)
        + f'<g transform="translate(0 246)">{weaving(1200, 76)}</g>'
        + arabic(70, 500, 170, "مرحبا", "#fff", 700, "left")
        + two(850, 462, 2.3, INK)
        + text(74, 594, 28, f"aiomt: {LINE}", "#fff", 500)
    )


def faces():
    return MINT, (
        right(INK)
        + text(352, 124, 96, "Hello", INK, 700, "middle")
        + arabic(888, 118, 96, "مرحبا", "#fff", 700)
        + one(172, 352, 3.6)
        + two(706, 352, 3.6, INK)
        + text(48, 584, 38, "aiomt", INK, 700)
    )


def bright():
    return GREEN, (
        right(MANGO)
        + text(300, 196, 150, "Hello", INK, 700, "middle")
        + arabic(900, 190, 150, "مرحبا", INK, 700)
        + one(312, 384, 2.4, "#fff", INK)
        + two(648, 384, 2.4, MANGO, "#fff")
        + name(48, 540, 0.3, INK, GREEN, "#fff", SUN, INK)
        + text(1152, 584, 28, "82 languages", INK, 500, "end")
    )


def red():
    return RED, (
        right(BLACK)
        + text(300, 196, 150, "Hello", "#fff", 700, "middle")
        + arabic(900, 190, 150, "مرحبا", GOLD, 700)
        + one(312, 384, 2.4, CREAM, BLACK)
        + two(648, 384, 2.4, BLACK, SUN)
        + text(48, 584, 38, "aiomt", "#fff", 700)
        + text(1152, 584, 28, "82 languages", "#fff", 500, "end")
    )


def many():
    words = "".join(
        s.word(word, 1034, 118 + 106 * n, 72, SUN if word == "ar" else "#ffffff")
        for n, word in enumerate(("ar", "es", "zh", "ru", "hi"))
    )
    return MINT, (
        right(INK)
        + words
        + text(300, 196, 150, "Hello", INK, 700, "middle")
        + one(352, 420, 2)
        + two(640, 420, 2, INK)
        + name(48, 540, 0.3, INK, MINT)
    )


def question():
    return CREAM, (
        right(INK)
        + text(64, 146, 88, "Where are", INK, 700)
        + text(64, 240, 88, "you from?", INK, 700)
        + arabic(1136, 146, 92, "من أين", "#fff", 700, "right")
        + arabic(1136, 246, 92, "أنت؟", "#fff", 700, "right")
        + one(298, 412, 2.2)
        + two(672, 412, 2.2, INK)
        + upright(600, 56)
        + name(56, 540, 0.28, INK, CREAM)
        + text(1144, 584, 28, "82 languages", "#fff", 500, "end")
    )


def program():
    return INK, (
        right(CREAM)
        + code(56, 118, 38, (("await", "#5fd6a8"), (" t.translate(", None)), "#fff")
        + code(56, 178, 38, (('    "Hello"', SUN),), "#fff")
        + code(56, 238, 38, ((")", None),), "#fff")
        + arabic(900, 184, 145, "مرحبا", INK, 700)
        + one(312, 384, 2.4)
        + two(648, 384, 2.4, CREAM)
        + name(48, 540, 0.3, "#fff", INK)
        + text(1152, 584, 28, "82 languages", INK, 500, "end")
    )


HALVES = (
    (seam, "Woven seam", "The weaving holds the two languages together."),
    (carpet, "Carpet", "Both stand on one carpet, with the logo and the line on top."),
    (slant, "Slanted", "The same seam, but with more movement."),
    (rows, "Above and below", "The halves lie on top of each other, with very big words."),
    (faces, "Close up", "Large faces, so the hat and its pattern can be seen in a small preview."),
    (bright, "Green and mango", "Each half has the colour of its person. The brightest one."),
    (red, "Sadu red", "The colours of the weaving on the whole card."),
    (many, "One word, many languages", "One Hello comes in, and five languages come out."),
    (question, "A question", "A whole sentence, translated by aiomt."),
    (program, "Code and result", "The call on the left, the answer on the right."),
)
