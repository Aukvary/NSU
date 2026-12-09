"""Common diagram annotations made of native TechDraw objects."""

from drawing_style import SOLID, THIN, cosmetic_ink, line, note


def position_group(doc, page, view, anchor, model_at, labels, x, y, spacing=9, shelf=10, dot=None):
    """A common leader and a vertical stack of position shelves."""
    bottom = y - (len(labels) - 1) * spacing
    line(view, anchor, model_at(x, bottom), SOLID, role="dimension")
    if len(labels) > 1:
        line(view, model_at(x, bottom), model_at(x, y), SOLID, role="dimension")
    radius = 0.12 if dot is None else dot / view.Scale
    weight = THIN if dot is None else max(THIN, 2 * dot)
    view.makeCosmeticCircle3d(anchor, radius, SOLID, weight, cosmetic_ink("dimension"))
    for index, label in enumerate(labels):
        yy = y - index * spacing
        line(view, model_at(x, yy), model_at(x + shelf, yy), SOLID, role="dimension")
        item = note(doc, page, [str(label)], x + shelf / 2, yy + 3.2)
        item.Label = f"Позиция {label}"
        item.TextSize = 4.6
