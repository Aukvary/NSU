"""Conventional thread marks; solid geometry retains nominal envelopes."""
import Part

from drawing_style import SOLID, THIN, V, line

BLACK = (0., 0., 0., 1.)


def unsectioned_ring_mask(shape, x, y, radius):
    """Opaque longitudinal projection of unsectioned annular hardware."""
    bounds = shape.BoundBox
    filler = Part.makeCylinder(radius, bounds.ZLength, V(x, y, bounds.ZMin))
    return shape.fuse(filler).removeSplitter()


def axial_thread(view, point, radius, start, end, *, hidden=False, foreground=()):
    """Mark one visible axial interval, with point(radial_offset, station)."""
    if end <= start:
        return
    tags = []
    cuts = {start, end}
    for shape in foreground:
        bounds = shape.BoundBox
        cuts.update(z for z in (bounds.ZMin, bounds.ZMax) if start < z < end)
    cuts = sorted(cuts)
    for offset in (-radius, radius):
        for first, last in zip(cuts, cuts[1:]):
            middle = point(offset, (first + last) / 2)
            # The main view looks along +Y. Test the nearer half of the ray.
            ray = Part.makeLine(middle - V(0, 100, 0), middle)
            if any(shape.common(ray).Length > 1e-6 for shape in foreground):
                continue
            tag = view.makeCosmeticLine3D(point(offset, first), point(offset, last),
                                          2 if hidden else SOLID, THIN, BLACK)
            if not tag:
                raise RuntimeError(f"Не построена линия резьбы на виде {view.Name}.")
            tags.append(tag)
    if hasattr(view, "ThreadStrokeTags"):
        view.ThreadStrokeTags = list(view.ThreadStrokeTags) + tags


def thread_limit(view, point, radius, station):
    line(view, point(-radius, station), point(radius, station), SOLID, view.ViewObject.LineWidth)


def thread_end(view, center, radius):
    """Draw a three-quarter thin arc with its opening off the axes."""
    if not view.makeCosmeticCircleArc3d(center, radius, 25, 295, SOLID, THIN, BLACK):
        raise RuntimeError(f"Не удалось построить дугу резьбы на виде {view.Name}.")
