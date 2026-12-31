"""Add words as outlines to words.json, because a picture in a README cannot load a font.

python docs/studio/letters.py NAME LANGUAGE WEIGHT TEXT        Needs fonttools, brotli and uharfbuzz
"""

import io
import json
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).parent


def outline(text, language, weight, size=100):
    file = "readex-pro-arabic.woff2" if language == "ar" else "readex-pro.woff2"
    font = TTFont(HERE.parent / "theme" / "fonts" / file)
    limits = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes} | {"wght": weight}
    font = instantiateVariableFont(font, limits)
    font.flavor = None
    data = io.BytesIO()
    font.save(data)
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    buffer.language = language
    hb.shape(hb.Font(hb.Face(data.getvalue())), buffer)
    scale, glyphs, names = size / font["head"].unitsPerEm, font.getGlyphSet(), font.getGlyphOrder()
    pen, x = SVGPathPen(glyphs, ntos=lambda value: f"{value:.1f}".rstrip("0").rstrip(".")), 0
    for info, place in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
        if not info.codepoint:
            raise ValueError(f"The font has not all letters of {text!r}")
        move = (scale, 0, 0, -scale, (x + place.x_offset) * scale, -place.y_offset * scale)
        glyphs[names[info.codepoint]].draw(TransformPen(pen, move))
        x += place.x_advance
    return {"text": text, "width": round(x * scale, 1), "d": pen.getCommands()}


if __name__ == "__main__":
    name, language, weight, text = sys.argv[1:]
    file = HERE / "words.json"
    words = json.loads(file.read_text(encoding="utf-8"))
    words[name] = outline(text, language, int(weight))
    file.write_text(json.dumps(words, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
