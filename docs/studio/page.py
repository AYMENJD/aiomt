"""The logo as a part of the pages, where the colours come from the styles of the site."""

import re

import shapes as s
from hats import DOWN, hat

COLOURS = {
    "one": "var(--one)",
    "two": "var(--two)",
    "dark": "var(--dark)",
    "ground": "var(--gap)",
}


def styled(svg):
    """A variable works in a style, but not in every browser as an attribute."""
    svg = re.sub(
        r'fill="(var\([^"]+\))" stroke="(var\([^"]+\))"', r'style="fill:\1;stroke:\2"', svg
    )
    return re.sub(r'fill="(var\([^"]+\))"', r'style="fill:\1"', svg)


def person(x, side, name, idea):
    """The second one replies, and wears the hat."""
    wears = name == "two"
    down = DOWN[idea.split("-")[0]] if wears else 0
    return (
        f'<g class="person {name}" transform="translate({x} 0)"><g class="bob">'
        f'<path class="body" d="{s.PERSON}"/><g transform="translate({1 + 6 * side} {down})">'
        f'<path class="eyes" d="{s.EYES}"/></g>'
        f"{styled(hat(idea, COLOURS)) if wears else ''}</g></g>"
    )


def people(idea, x=0):
    return person(x, 1, "one", idea) + person(x + 104, -1, "two", idea)


def wordmark(idea, view):
    return (
        f'<svg class="wordmark" viewBox="{view}" aria-hidden="true">\n'
        '  <g class="letters" stroke-width="34"><g><circle cx="68" cy="68" r="51"/><path d="M119 0v136"/></g>'
        '<path d="M187 0v136"/><circle cx="292" cy="68" r="51"/></g>\n'
        '  <circle class="dot" cx="187" cy="-37" r="21"/>\n'
        f"  {people(idea, 384)}\n"
        '  <g class="letters last" stroke-width="34"><path transform="translate(614 0)" '
        'd="M37 -36V82a37 37 0 0 0 37 37h14M0 17h88"/></g>\n</svg>\n'
    )
