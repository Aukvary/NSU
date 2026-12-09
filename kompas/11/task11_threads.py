"""Conventional drawing coordinates independent of the CAD thread envelope."""

MIN_PAPER_GAP = 0.8
METRIC_ROOT_DEPTH = 1.226869 / 2


def external_radius(view, diameter, pitch):
    gap = max(MIN_PAPER_GAP / view.Scale, METRIC_ROOT_DEPTH * pitch)
    return diameter / 2 - gap


def internal_radius(view, diameter, bore):
    return max(diameter / 2, bore / 2 + MIN_PAPER_GAP / view.Scale)


def tip_inset(view, diameter, pitch, chamfer):
    # The 45° chamfer gains one unit of radius per unit of axial travel.
    # A symbolic line inside the flat tip reaches the end contour itself.
    root = external_radius(view, diameter, pitch)
    return max(0, root - (diameter / 2 - chamfer))
