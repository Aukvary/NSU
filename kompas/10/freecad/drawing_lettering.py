"""GOST Type AU lettering and font-independent SVG export."""

from functools import lru_cache
from math import radians, tan
from pathlib import Path
from xml.etree import ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

FONT = "GOST Type AU"
FONT_FILE = Path("/usr/share/fonts/truetype/gost/GOST_AU.ttf")
SVG = "{http://www.w3.org/2000/svg}"
TEXT = SVG + "text"
TSPAN = SVG + "tspan"
SHEAR = f"{-tan(radians(15)):.12f}"
SHEAR_MATRIX = f"matrix(1 0 {SHEAR} 1 0 0)"
DIMENSION_TEXT_SCALE = 1.15
DIMENSION_MARKER = "#010203"
HEIGHTS_MM = (1.8, 2.5, 3.5, 5, 7, 10, 14, 20, 28, 40)


@lru_cache(maxsize=1)
def font():
    return TTFont(FONT_FILE)


@lru_cache(maxsize=1)
def height_per_em():
    face = font()
    glyphs = face.getGlyphSet()
    pen = BoundsPen(glyphs)
    glyphs[face.getBestCmap()[ord("I")]].draw(pen)
    return (pen.bounds[3] - pen.bounds[1]) / face["head"].unitsPerEm


def prepare_lettering(root, units_per_mm, dimension_text_scale=DIMENSION_TEXT_SCALE):
    """Match physical cap heights and incline upright glyphs about their baselines."""
    for node in root.iter():
        if "font-family" in node.attrib:
            node.set("font-family", FONT)
        if "font-style" in node.attrib:
            node.set("font-style", "normal")
        if "font-weight" in node.attrib:
            node.set("font-weight", "normal")
        if node.tag not in (TEXT, TSPAN):
            continue
        node.set("font-family", FONT)
        node.set("font-style", "normal")
        node.set("font-weight", "normal")
        node.set("font-synthesis", "none")
        if node.tag != TEXT:
            continue
        transform = node.get("transform", "")
        if SHEAR_MATRIX in transform:
            continue
        baseline = float(node.get("y", "0"))
        cap_mm = float(node.attrib["font-size"]) * height_per_em() / units_per_mm
        factor = dimension_text_scale if node.get("fill", "").lower() == DIMENSION_MARKER else 1
        height = min(HEIGHTS_MM, key=lambda value: abs(value - cap_mm / factor)) * factor
        node.set("font-size", f"{height * units_per_mm / height_per_em():.10g}")
        shear = f"translate(0 {baseline:g}) {SHEAR_MATRIX} translate(0 {-baseline:g})"
        node.set("transform", f"{transform} {shear}".strip())


@lru_cache(maxsize=None)
def glyph(character):
    face = font()
    name = face.getBestCmap().get(ord(character))
    if name is None:
        raise ValueError(f"{FONT_FILE.name}: отсутствует глиф {character!r} (U+{ord(character):04X})")
    glyphs = face.getGlyphSet()
    pen = SVGPathPen(glyphs)
    glyphs[name].draw(pen)
    return pen.getCommands(), face["hmtx"][name][0]


def outline_lettering(root):
    """Replace supported single-line TechDraw/SVG-template text with AU glyph paths."""
    for parent in list(root.iter()):
        for index, text in reversed(tuple(enumerate(parent))):
            if text.tag != TEXT:
                continue
            if any(child.tag != TSPAN or child.get("x") or child.get("y") for child in text):
                raise ValueError("Ожидалась однострочная надпись TechDraw.")
            value = "".join(text.itertext()).strip()
            parent.remove(text)
            if not value:
                continue
            symbols = [glyph(char) for char in value]
            scale = float(text.attrib["font-size"]) / font()["head"].unitsPerEm
            advance = sum(width for _, width in symbols)
            anchor = {"start": 0, "middle": 0.5, "end": 1}[text.get("text-anchor", "start")]
            x = float(text.get("x", "0")) - scale * advance * anchor
            y = float(text.get("y", "0"))
            attrs = {key: text.attrib[key] for key in ("fill", "fill-opacity", "opacity", "transform", "data-fit-box", "data-fit-turn", "data-width-scale")
                     if key in text.attrib}
            attrs.update({"stroke": "none", "aria-label": value})
            group = ET.Element(SVG + "g", attrs)
            ET.SubElement(group, SVG + "title").text = value
            run = ET.SubElement(group, SVG + "g", {
                "transform": f"translate({x:.9g} {y:.9g}) scale({scale:.10g} {-scale:.10g})",
            })
            cursor = 0
            for path, width in symbols:
                if path:
                    ET.SubElement(run, SVG + "path", d=path, transform=f"translate({cursor} 0)")
                cursor += width
            parent.insert(index, group)

    for node in root.iter():
        for key in ("font-family", "font-size", "font-style", "font-weight", "font-synthesis"):
            node.attrib.pop(key, None)
