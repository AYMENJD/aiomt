"""Write the brand files of the docs and the README from one of the ideas.

python docs/studio/make.py                 The files of the chosen idea and palette, below
python docs/studio/make.py --gallery DIR   All ideas in all palettes on one page, to choose from
... --browser PATH                         A headless Chromium, which also makes the PNG files
"""

import argparse
import html
import shutil
import subprocess
import tempfile
from pathlib import Path

import cards
import page as site
from gallery import gallery
from halves import HALVES, seam
from hats import HATS
from ideas import PALETTES, PLANES, icon, logo_parts, mark
from scene import PAIRS

IDEA = "fedora-sadu"
PALETTE = "Palm and mango"
STORY = "Coffee"  # What the banner and the button play together, one of the PAIRS in scene.py
ASSETS = Path(__file__).parents[1] / "pages" / "assets"
THEME = Path(__file__).parents[1] / "theme"
VIEW = "-6 -64 714 206"


def picture(browser, svg, target, width, height, background="00000000"):
    """Let a browser turn an SVG or a page into a PNG."""
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder, "page.html")
        page.write_text(
            f"<!doctype html><meta charset=utf-8><style>body{{margin:0}}svg{{display:block}}</style>{svg}",
            encoding="utf-8",
        )
        subprocess.run(
            [
                browser,
                "--no-sandbox",
                "--hide-scrollbars",
                "--disable-gpu",
                f"--window-size={width},{height}",
                f"--default-background-color={background}",
                f"--screenshot={target}",
                page.as_uri(),
            ],
            check=True,
            capture_output=True,
        )


def named(body, view, color=None):
    style = f' color="{color}"' if color else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" role="img" aria-label="aiomt"{style}>{body}</svg>\n'


def one_colour(color):
    """The whole logo in one colour. What is a gap or a detail is a hole, so it fits any ground."""
    p = dict.fromkeys(("one", "two", "dark"), "#fff")
    p |= dict.fromkeys(("eyes1", "eyes2", "ground"), "#000")
    p["hat"] = {"felt": "#fff", "band": "#000", "thread": "#fff", "gold": "#000", "plane": "#000"}
    x, y, width, height = VIEW.split()
    return named(
        f'<mask id="logo" maskUnits="userSpaceOnUse" x="{x}" y="{y}" width="{width}" height="{height}">'
        f'<g color="#fff">{logo_parts(IDEA, p)}</g></mask>'
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}" mask="url(#logo)"/>',
        VIEW,
    )


def brand(browser):
    p = PALETTES[PALETTE]
    b = {**p, **p["banner"]}
    above, below = next(pair[2:] for pair in PAIRS if pair[0] == STORY)
    folder = ASSETS / "brand"
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "aiomt-logo.svg": named(logo_parts(IDEA, p), VIEW, p["dark"]),
        "aiomt-logo-dark.svg": named(logo_parts(IDEA, dict(p, ground=p["dark"])), VIEW, "#fff"),
        "aiomt-logo-on-green.svg": named(logo_parts(IDEA, b), VIEW, p["dark"]),
        "aiomt-logo-black.svg": one_colour("#000"),
        "aiomt-logo-white.svg": one_colour("#fff"),
        "aiomt-mark.svg": mark(IDEA, p),
        "aiomt-icon.svg": icon(IDEA, p),
        "aiomt-avatar.svg": icon(IDEA, p, radius=0, room=0.64),
        "readme.svg": above(p),
        "readme-button.svg": below(p),
    }
    for name, text in files.items():
        folder.joinpath(name).write_text(text, encoding="utf-8")
    ASSETS.joinpath("favicon.svg").write_text(
        icon(IDEA, p, radius=0.24, room=0.84, bold=True), encoding="utf-8"
    )
    THEME.joinpath("logo.html").write_text(
        "{# Written by docs/studio/make.py #}\n" + site.wordmark(IDEA, VIEW), encoding="utf-8"
    )
    files["touch"] = icon(IDEA, p, radius=0, room=0.74)
    if browser:
        for name, target, size in (
            ("aiomt-icon.svg", folder / "aiomt-icon.png", 512),
            ("aiomt-avatar.svg", folder / "aiomt-avatar.png", 512),
            ("touch", ASSETS / "apple-touch-icon.png", 180),
        ):
            picture(
                browser,
                files[name].replace("<svg ", f'<svg width="{size}" height="{size}" ', 1),
                target,
                size,
                size,
            )
        picture(browser, cards.alone(seam), folder / "social-card.png", 1200, 630)


def write_final(folder):
    """The page with everything. It shows the brand files, so make them first."""
    from final import final

    shutil.copytree(ASSETS, folder / "assets", dirs_exist_ok=True)
    for index, (_, _, above, below) in enumerate(PAIRS):
        for name, draw in (("banner", above), ("button", below)):
            folder.joinpath(f"{name}-{index}.svg").write_text(
                draw(PALETTES[PALETTE]), encoding="utf-8"
            )
    folder.joinpath("index.html").write_text(final(), encoding="utf-8")
    print(folder / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=html.unescape(__doc__), formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--gallery", type=Path)
    parser.add_argument("--browser")
    options = parser.parse_args()
    if options.gallery:
        options.gallery.mkdir(parents=True, exist_ok=True)
        for name, page in (
            ("index.html", gallery("duo", PALETTE)),
            ("plane/index.html", gallery("gap", PALETTE, PLANES, "Where is the plane?")),
            ("caps/index.html", gallery("fedora-sadu", PALETTE, HATS, "Cap or fedora?")),
            ("cards/index.html", cards.page()),
            (
                "halves/index.html",
                cards.page(HALVES, "sadu", "Two halves, with Sadu weaving", "B", False),
            ),
        ):
            target = options.gallery / name
            target.parent.mkdir(exist_ok=True)
            target.write_text(page, encoding="utf-8")
            print(target)
        write_final(options.gallery / "final")
    else:
        brand(options.browser)
