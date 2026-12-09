"""Task 10 standard hardware. Thread solids use nominal envelopes."""
import math

import FreeCAD as App
import Part

from thread_drawing import axial_thread, thread_end, thread_limit

from drawing_style import V, SOLID, OUTLINE, arc, dimension, line, note, projection, sheet, update

D, P = 6, 1
S = 10
CHAMFER = 1  # ГОСТ 10549-80, табл. 1, P = 1, прочие случаи
HEAD_ANGLE = 30
PILOT = 4.95  # ГОСТ 19257-73, табл. 1, М6-6H
BOLT_LENGTH, BOLT_THREAD, HEAD_HEIGHT = 25, 18, 4
STUD_LENGTH, STUD_INSERT = 18, 6
STUD_THREAD = STUD_LENGTH - D / 2 - 2 * P
NUT_HEIGHT, NUT_FACE, NUT_ENTRY = 5.2, 9.0, 6.75
WASHER_OUTSIDE, WASHER_INSIDE, WASHER_HEIGHT = 12, 6.4, 1.6
WASHER_MATERIAL = "Сталь 08кп"
WASHER_DENSITY = 7871  # kg/m³, substrate; coating 016 is not included in the BRep
STANDARD_DESIGNATIONS = {
    "bolt": "Болт М6-6g×25.58 ГОСТ 7805-70",
    "nut": "Гайка М6-6H.5 ГОСТ 5915-70",
    "washer": "Шайба А.6.01.08кп.016 ГОСТ 11371-78",
    "stud": "Шпилька М6-6g×18.58 ГОСТ 22032-76",
}


def hexagon(across_flats, start, height):
    radius = across_flats / math.sqrt(3)
    corners = [
        V(radius * math.cos(math.pi / 6 + i * math.pi / 3),
          radius * math.sin(math.pi / 6 + i * math.pi / 3), start)
        for i in range(6)
    ]
    return Part.Face(Part.makePolygon(corners + corners[:1])).extrude(V(0, 0, height))


def bevel(radius, start, height, reverse=False):
    """Conical envelope for the chamfer around a hexagonal face."""
    large = radius + height / math.tan(math.radians(HEAD_ANGLE))
    radii = (large, radius) if reverse else (radius, large)
    return Part.makeCone(*radii, height, V(0, 0, start))


def bolt():
    head = hexagon(S, -HEAD_HEIGHT, HEAD_HEIGHT).common(bevel(0.95 * S / 2, -HEAD_HEIGHT, HEAD_HEIGHT))
    shank = Part.makeCylinder(D / 2, BOLT_LENGTH - CHAMFER)
    end = Part.makeCone(D / 2, D / 2 - CHAMFER, CHAMFER, V(0, 0, BOLT_LENGTH - CHAMFER))
    return head.fuse([shank, end]).removeSplitter()


def stud():
    length = STUD_LENGTH + STUD_INSERT
    start = Part.makeCone(D / 2 - CHAMFER, D / 2, CHAMFER)
    middle = Part.makeCylinder(D / 2, length - 2 * CHAMFER, V(0, 0, CHAMFER))
    end = Part.makeCone(D / 2, D / 2 - CHAMFER, CHAMFER, V(0, 0, length - CHAMFER))
    return middle.fuse([start, end]).removeSplitter()


def nut():
    body = hexagon(S, 0, NUT_HEIGHT)
    body = body.common(bevel(NUT_FACE / 2, 0, NUT_HEIGHT))
    body = body.common(bevel(NUT_FACE / 2, 0, NUT_HEIGHT, reverse=True))
    bore = Part.makeCylinder(PILOT / 2, NUT_HEIGHT)
    depth = (NUT_ENTRY - PILOT) / 2  # 90° included, per ГОСТ 5915-70
    entry_a = Part.makeCone(NUT_ENTRY / 2, PILOT / 2, depth)
    entry_b = Part.makeCone(PILOT / 2, NUT_ENTRY / 2, depth, V(0, 0, NUT_HEIGHT - depth))
    return body.cut(bore.fuse([entry_a, entry_b])).removeSplitter()


def washer():
    return Part.makeCylinder(WASHER_OUTSIDE / 2, WASHER_HEIGHT).cut(
        Part.makeCylinder(WASHER_INSIDE / 2, WASHER_HEIGHT)
    ).removeSplitter()


DATA = {
    "bolt": (bolt, "ГОСТ 7805-70", "Болт М6×25", -HEAD_HEIGHT, BOLT_LENGTH),
    "stud": (stud, "ГОСТ 22032-76", "Шпилька М6×18", 0, STUD_INSERT + STUD_LENGTH),
    "nut": (nut, "ГОСТ 5915-70", "Гайка М6", 0, NUT_HEIGHT),
    "washer": (washer, "ГОСТ 11371-78", "Шайба А.6", 0, WASHER_HEIGHT),
}


def vertex(view, x=None, y=None, prefer_high=True):
    """Find a TechDraw vertex on the requested axial or transverse station."""
    matches = []
    for index in range(len(view.getVisibleVertexes()) + len(view.CosmeticVertexes) + 32):
        try:
            point = view.getVertexByIndex(index).Point
        except (RuntimeError, ValueError, AttributeError, IndexError):
            break
        if ((x is None or math.isclose(x, point.x, abs_tol=1e-5))
                and (y is None or math.isclose(y, point.y, abs_tol=1e-5))):
            matches.append((index, point))
    if not matches:
        raise RuntimeError(f"{view.Name}: нет вершины ({x}, {y})")
    key = (lambda match: match[1].y) if y is None else (lambda match: match[1].x)
    index, _ = (max if prefer_high else min)(matches, key=key)
    return f"Vertex{index}"


def circle_edge(view, diameter):
    for index in range(len(view.getVisibleEdges()) * 2):
        try:
            curve = view.getEdgeByIndex(index).Curve
        except (RuntimeError, ValueError, AttributeError, IndexError):
            break
        if hasattr(curve, "Radius") and math.isclose(curve.Radius * 2, diameter, abs_tol=1e-6):
            return f"Edge{index}"
    raise RuntimeError(f"{view.Name}: нет окружности ⌀{diameter}")


def thread_lines(view, start, end, reverse=False):
    # Basic external metric minor diameter, shown conventionally.
    root = (D - 1.226869 * P) / 2
    point = lambda offset, z: V(offset, 0, z)
    axial_thread(view, point, root, start + CHAMFER if reverse else start,
                 end if reverse else end - CHAMFER)
    thread_limit(view, point, D / 2, end if reverse else start)


def side_dimensions(doc, page, side, target, z_min, z_max):
    dimensions = []
    center = (z_min + z_max) / 2

    def axial(name, left, right, y):
        refs = [vertex(side, z - center, prefer_high=y > 0) for z in (left, right)]
        offset = side.Scale * ((left + right) / 2 - center)
        size = dimension(doc, page, side, name, "DistanceX", refs, offset, y)
        dimensions.append((size, right - left))

    if target in ("bolt", "stud"):
        boundaries = (BOLT_LENGTH - BOLT_THREAD,) if target == "bolt" else (STUD_INSERT, z_max - STUD_THREAD)
        for z in boundaries:
            for radius in (-D / 2, D / 2):
                side.makeCosmeticVertex3d(V(radius, 0, z))
        side.refreshCosmeticVertexes()

    if target == "bolt":
        axial("Length", 0, BOLT_LENGTH, -32)
        axial("HeadHeight", -HEAD_HEIGHT, 0, -32)
        axial("ThreadLength", BOLT_LENGTH - BOLT_THREAD, BOLT_LENGTH, 27)
    elif target == "stud":
        axial("InsertLength", 0, STUD_INSERT, -32)
        axial("Length", STUD_INSERT, z_max, -32)
        axial("ThreadLength", z_max - STUD_THREAD, z_max, 28)
    else:
        axial("Thickness", z_min, z_max, -36)
    return dimensions


def add_end_dimensions(doc, page, view, target):
    dimensions = []
    if target in ("bolt", "nut"):
        refs = [vertex(view, x) for x in (-S / 2, S / 2)]
        size = dimension(doc, page, view, "AcrossFlats", "DistanceX", refs, 0, -33)
        dimensions.append((size, S))
    if target == "washer":
        for name, diameter, dx, dy in (("Outside", WASHER_OUTSIDE, 28, 38), ("Inside", WASHER_INSIDE, -30, -32)):
            size = dimension(doc, page, view, name, "Diameter", (circle_edge(view, diameter),), dx, dy)
            dimensions.append((size, diameter))
    return dimensions


def notes(target):
    return {
        "bolt": [
            "Исполнение 1. Резьба М6, шаг 1.",
            "Фаска на конце 1 × 45°.",
            "Фаска головки 30°. D около 9,5. Размер e не менее 11,1.",
            "Радиус под головкой — по ГОСТ 24670.",
        ],
        "stud": [
            "Исполнение 1. Резьба М6, шаг 1 на обоих концах.",
            "Фаски 1 × 45° на обоих концах.",
        ],
        "nut": [
            "Исполнение 1. Резьба М6–6H, шаг 1, сквозная.",
            "Размер e не менее 10,9. Опорный диаметр не менее 9.",
            "Наружные фаски 30°. Входы резьбы ⌀6,75 × 90°.",
        ],
        "washer": ["Исполнение 1, класс точности А."],
    }[target]


def build(target):
    make_shape, designation, title, start, end = DATA[target]
    doc = App.newDocument(target.capitalize())
    part = doc.addObject("Part::Feature", "Solid")
    part.Label = title
    part.Shape = make_shape()
    scale = {"bolt": 2.5, "stud": 5, "nut": 5, "washer": 5}[target]
    material = WASHER_MATERIAL if target == "washer" else ""
    mass_kg = part.Shape.Volume * WASHER_DENSITY * 1e-9 if material else None
    page = sheet(doc, designation, title, scale, material=material, mass_kg=mass_kg)
    side_x = {"bolt": 82, "stud": 111, "nut": 79, "washer": 79}[target]
    side = projection(doc, page, part, "Front", V(0, -1, 0), side_x, 184, V(0, 0, 1),
                      hidden=target in ("washer", "nut"))
    face = None
    if target != "stud":
        end_source = part
        if target == "nut":
            end_source = doc.addObject("Part::Feature", "ThreadEndGeometry")
            end_source.Shape = part.Shape.fuse(Part.makeCylinder(3.5, NUT_HEIGHT)).cut(
                Part.makeCylinder(PILOT / 2, NUT_HEIGHT)).removeSplitter()
            end_source.Visibility = False
        face = projection(doc, page, end_source, "End", V(0, 0, -1), 158, 184)
    update(doc, page)
    checks = side_dimensions(doc, page, side, target, start, end)
    if face:
        checks.extend(add_end_dimensions(doc, page, face, target))
    note(doc, page, notes(target) + [STANDARD_DESIGNATIONS[target]], y=106)
    update(doc, page)
    for item, expected in checks:
        value = item.getRawValue()
        if not math.isclose(value, expected, abs_tol=1e-6):
            raise RuntimeError(f"{target}/{item.Name}: размер {value}, ожидался {expected}")

    line(side, V(0, 0, start - 2), V(0, 0, end + 2))
    if face:
        extent = WASHER_OUTSIDE / 2 + 1.5 if target == "washer" else S / math.sqrt(3) + 1.5
        line(face, V(-extent, 0, start), V(extent, 0, start))
        line(face, V(0, -extent, start), V(0, extent, start))
    if target == "bolt":
        thread_lines(side, BOLT_LENGTH - BOLT_THREAD, BOLT_LENGTH)
    if target == "stud":
        thread_lines(side, start, STUD_INSERT, reverse=True)
        thread_lines(side, end - STUD_THREAD, end)
    if target == "nut":
        thread_end(face, V(0, 0, start), D / 2)
        axial_thread(side, lambda offset, z: V(offset, 0, z), D / 2, start, end, hidden=True)
    return doc, page, part, f"{target}-A4"
