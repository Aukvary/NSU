"""Fit AU lettering to physical drawing cells using inclined glyph bounds."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

from drawing_lettering import HEIGHTS_MM, SHEAR, SHEAR_MATRIX, font, height_per_em


@dataclass
class TextCell:
    box: tuple
    lines: tuple
    alignment: str = "middle"
    turn: int = 0

    @property
    def size(self):
        left, top, right, bottom = self.box
        width, height = right - left, bottom - top
        return (height, width) if self.turn % 180 else (width, height)


@lru_cache(maxsize=None)
def ink_bounds(value, width_scale=1.0):
    """Bounds at cap height 1 mm in local SVG coordinates, including the shear."""
    face = font()
    glyphs = face.getGlyphSet()
    cmap = face.getBestCmap()
    pen = BoundsPen(glyphs)
    advance = 0
    for char in value:
        face_glyph = glyphs[cmap[ord(char)]]
        face_glyph.draw(TransformPen(pen, (width_scale, 0, -float(SHEAR), -1, advance * width_scale, 0)))
        advance += face_glyph.width
    if not pen.bounds:
        return (0, -1, 0, 0)
    cap_units = height_per_em() * face["head"].unitsPerEm
    return tuple(value / cap_units for value in pen.bounds)


def place_cell_text(cells, *, limits=None, margin_x=0.45, margin_y=0.35,
                    leading=0.32, max_fill=0.85, min_width_scale=1.0):
    """Place one category of rectangular cells with a shared standard height per line.

    Each line is a pair (SVG text element, displayed string). Cells may be
    horizontal or quarter-turned. Vertical margins are either a shared
    inset or a (top, bottom) pair in local coordinates. Return ink bounds in mm.
    """
    if not cells:
        return []
    lines = len(cells[0].lines)
    if not lines or any(len(cell.lines) != lines or cell.turn % 90 for cell in cells):
        raise ValueError("Категория ячеек требует одинакового числа строк и поворотов, кратных 90°.")
    limits = limits or (HEIGHTS_MM[-1],) * lines
    if len(limits) != lines:
        raise ValueError("Для каждой строки нужен предел высоты.")
    candidates = [tuple(h for h in reversed(HEIGHTS_MM) if h <= limit) for limit in limits]
    top_margin, bottom_margin = margin_y if isinstance(margin_y, tuple) else (margin_y, margin_y)
    if not 0 < min_width_scale <= 1:
        raise ValueError("Коэффициент сжатия должен быть больше нуля и не больше единицы.")

    def measure(width_scale):
        return [tuple(ink_bounds(value, width_scale) for _, value in cell.lines) for cell in cells]

    def fits(bounds_by_cell, heights):
        return all(
            all((right - left) * size <= cell.size[0] - 2 * margin_x + 1e-8
                for (left, _, right, _), size in zip(bounds, heights))
            and sum((bottom - top) * size for (_, top, _, bottom), size in zip(bounds, heights))
            + (lines - 1) * leading <= min(cell.size[1] - top_margin - bottom_margin,
                                           cell.size[1] * max_fill) + 1e-8
            for cell, bounds in zip(cells, bounds_by_cell)
        )

    minimum = measure(min_width_scale)
    for sizes in product(*candidates):
        if fits(minimum, sizes):
            break
    else:
        raise ValueError(f"Нет стандартного размера для ячеек: {[v for c in cells for _, v in c.lines]}")

    width_scale = 1.0
    measured = measure(width_scale)
    if not fits(measured, sizes):
        lower, upper = min_width_scale, 1.0
        for _ in range(32):
            trial = (lower + upper) / 2
            if fits(measure(trial), sizes):
                lower = trial
            else:
                upper = trial
        width_scale = lower
        measured = measure(width_scale)

    result = []
    for cell, bounds in zip(cells, measured):
        left, top, right, bottom = cell.box
        cx, cy = (left + right) / 2, (top + bottom) / 2
        width, _ = cell.size
        block = sum((b - t) * h for (_, t, _, b), h in zip(bounds, sizes)) + (lines - 1) * leading
        current = cy + (top_margin - bottom_margin - block) / 2
        positioned = []
        for (element, _), (l, t, r, b), size in zip(cell.lines, bounds, sizes):
            if cell.alignment == "start":
                x = cx - width / 2 + margin_x - l * size
            elif cell.alignment == "end":
                x = cx + width / 2 - margin_x - r * size
            else:
                x = cx - (l + r) * size / 2
            y = current - t * size
            shear = f"translate(0 {y:.9g}) {SHEAR_MATRIX} translate(0 {-y:.9g})"
            if width_scale < 1:
                shear = (f"translate({x:.9g} {y:.9g}) {SHEAR_MATRIX} "
                         f"scale({width_scale:.10g} 1) translate({-x:.9g} {-y:.9g})")
            if cell.turn:
                shear = f"rotate({cell.turn} {cx:.9g} {cy:.9g}) {shear}"
            element.attrib.update({
                "x": f"{x:.9g}", "y": f"{y:.9g}", "font-size": f"{size / height_per_em():.10g}",
                "text-anchor": "start", "transform": shear,
                "data-fit-box": " ".join(f"{coordinate:.9g}" for coordinate in cell.box),
                "data-fit-turn": str(cell.turn),
                "data-width-scale": f"{width_scale:.10g}",
            })
            positioned.append((x + l * size, current, x + r * size, y + b * size))
            current = y + b * size + leading
        result.append(positioned)
    return result
