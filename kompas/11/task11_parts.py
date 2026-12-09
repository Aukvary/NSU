"""Detail drawings derived from the task 11 assembly models and parameters."""

from math import isclose

import FreeCAD as App

from drawing_style import SOLID, THIN, V, centerline, cosmetic_ink, dimension, note, projection, sheet, update
from fasteners import HEAD_HEIGHT, PILOT, WASHER_INSIDE, WASHER_OUTSIDE, nut, washer
from thread_drawing import axial_thread, thread_end, thread_limit
from task11_drawings import STANDARDS
from task11_threads import external_radius, internal_radius, tip_inset
import task11_model as model
import task11_parameters as p


def checked_dimensions(doc, page, view, specifications):
    pending = []
    for name, points, kind, x, y, value in specifications:
        tags = [view.makeCosmeticVertex3d(point) for point in points]
        pending.append((name, tags, kind, x, y, value))
    view.refreshCosmeticVertexes()
    update(doc, page)
    references = {}
    for index in range(len(view.getVisibleVertexes()) + len(view.CosmeticVertexes) + 32):
        ref = f"Vertex{index}"
        point = view.getCosmeticVertexBySelection(ref)
        if point is not None:
            references[point.Tag] = ref
    checks = [
        (dimension(doc, page, view, name, kind, [references[tag] for tag in tags], x, y), value)
        for name, tags, kind, x, y, value in pending
    ]
    update(doc, page)
    check_sizes(checks)


def check_sizes(checks):
    for item, value in checks:
        if not isclose(item.getRawValue(), value, abs_tol=0.001):
            raise RuntimeError(f"{item.Name}: {item.getRawValue()} вместо {value}")


def plate_shapes():
    doc = App.newDocument("Task11PlateSource")
    try:
        plates, _, _ = model.geometry(doc)
        return tuple(item.Shape.copy() for item in plates)
    finally:
        App.closeDocument(doc.Name)


def plate(position, shape):
    upper = position == 1
    title = "Пластина верх" if upper else "Пластина низ"
    doc = App.newDocument(f"Task11Plate{position}")
    z = shape.BoundBox.ZMin
    part = model.feature(doc, "Solid", title, shape)
    model.set_plate_material(part)
    page = sheet(doc, f"{p.DOCUMENT_CODE[:-2]}{position:03}", title, 1, material=p.PLATE_MATERIAL)
    # A4 width cannot take 214 mm at 1:1. Rotate both projections on the sheet.
    front = projection(doc, page, part, "Front", V(0, -1, 0), 97, 170, V(0, 0, -1))
    plan = projection(doc, page, part, "Plan", V(0, 0, 1 if upper else -1), 145, 170,
                      V(0, -1 if upper else 1, 0))
    update(doc, page)
    length, width, thickness = p.PLATE_LENGTH, p.PLATE_WIDTH, p.PLATE_THICKNESS
    checked_dimensions(doc, page, plan, [
        ("Length", (V(0, width, z), V(length, width, z)), "DistanceY", 39, 0, length),
        ("Width", (V(length, 0, z), V(length, width, z)), "DistanceX", 0, 117, width),
    ])
    checked_dimensions(doc, page, front, [
        ("Thickness", (V(length, 0, z), V(length, 0, z + thickness)), "DistanceX", 0, 117, thickness),
    ])
    for x in p.COLUMN_X:
        centerline(plan, tuple(V(x, y, z) for y in (8, *p.ROW_Y, 40)))
    for y in (*p.ROW_Y, width / 2):
        stations = p.COLUMN_X if y in p.ROW_Y else tuple(x for x, _ in p.PIN_CENTERS)
        centerline(plan, tuple(V(x, y, z) for x in (stations[0] - 6, *stations, stations[-1] + 6)))
    for x, y in p.PIN_CENTERS:
        centerline(plan, (V(x, y - 5, z), V(x, y, z), V(x, y + 5, z)))

    # Coordinate callouts refer to the same origin on both plates.
    line_text = [
        "База координат — левый нижний угол вида.",
        "X вверх, Y вправо; Y симметричны.",
        "Ряды отверстий: Y = 12 и 36.",
    ]
    if upper:
        line_text += [
            "X 44, 62: 4 отв. Ø4,8 H14 насквозь.",
            "X 62: 2 зенковки Ø8,6 H13 × 90°±1°.",
            "X 80, 98, 116, 134: 8 отв. Ø4,3 H12.",
            "X 116, 134: 4 зенковки Ø6,4 H14.",
            "Угол заводской зенковки 90°-2°.",
            "X 152, 170: 4 отв. Ø7 H14.",
            "X 20, 194; Y 24: 2 отв. Ø6 D8.",
        ]
    else:
        x, y = p.PIN_CENTERS[-1]
        for start in range(0, 360, 60):
            plan.makeCosmeticCircleArc3d(V(x, y, z), p.D / 2, start, start + 40,
                                         SOLID, THIN, cosmetic_ink("hidden"))
        for x, r in [(x, p.SCREW_D / 2) for x in p.COLUMN_X[:2]] + [(p.COLUMN_X[-2], p.D / 2)]:
            for y in p.ROW_Y:
                thread_end(plan, V(x, y, z), internal_radius(plan, r * 2,
                           p.M4_TAP_DRILL if r < p.D / 2 else p.M6_TAP_DRILL))
        line_text += [
            "X 44, 62: 4 резьбы М4-6H насквозь.",
            "X 152: 2 резьбы М6-6H насквозь.",
            "Входные фаски 0,5 и 1 × 45° со стыка.",
            "X 80, 98, 116, 134: 8 отв. Ø4,3 H12.",
            "X 98, 134: 4 зенковки Ø7 H13.",
            "Угол замыкающей зенковки 90°±1°.",
            "X 170: 2 отв. Ø7 H14 насквозь.",
            "X 20, 194; Y 24: 2 отв. Ø6 N7.",
            "X 20: насквозь. X 194: глухое.",
            "Глубина Ø6 от стыка 3,8±0,05.",
            "Угол сверла 140°±2°.",
        ]
    # On opposite faces Y is mirrored; the pattern is symmetric about Y=24.
    line_text += [
        "",
        "Общие допуски по ГОСТ 30893.1 — m.",
        "Координаты центров от баз ±0,05.",
        "Зенковки соосно проходам в пределах Ø0,10.",
        "Посадки штифтов обработать парно.",
        "Проверить сборку по обоим штифтам.",
        "Ra 1,6 для штифтовых отверстий.",
        "Ra 3,2 для стыка и опор крепежа.",
        "Ra 6,3 для прочих обработанных поверхностей.",
        "Заусенцы удалить.",
    ]
    info = note(doc, page, line_text, 54, 158)
    info.TextSize = 2.5
    part.Visibility = False
    return doc, page, f"11-part-{position:02}-A4"


def standard_part(position):
    designation = STANDARDS[position][0]
    name, standard = designation.split(" ГОСТ ")
    specifications = {
        5: ("Болт М6×22", model.bolt, 2.5),
        6: ("Винт М4×12", lambda: model.screw(False), 5),
        7: (f"Винт потайной М4×{p.SUNK_SCREW_LENGTH:g}", lambda: model.screw(True), 5),
        8: ("Гайка М6", nut, 5),
        13: ("Шайба А.6", washer, 5),
        14: ("Шпилька М6×20", model.stud, 2.5),
        15: ("Штифт 6×12", model.pin, 5),
    }
    rivet = next((item for item in p.RIVETS if item.position == position), None)
    if rivet is None:
        title, make_shape, scale = specifications[position]
        shape = make_shape()
    else:
        title, scale = f"Заклёпка 4×{rivet.length:g}", 5
        shape = model.rivet_blank(rivet)

    doc = App.newDocument(f"Task11Standard{position}")
    part = model.feature(doc, "Solid", name, shape)
    page = sheet(doc, "ГОСТ " + standard, title, scale)
    bottom, top = shape.BoundBox.ZMin, shape.BoundBox.ZMax
    mid = (bottom + top) / 2
    side = projection(doc, page, part, "Front", V(0, -1, 0), 82, 189, V(0, 0, 1),
                      hidden=position in (8, 13))
    end_source = part
    if position == 8:
        # Keep the pilot as the major visible ring on the thread end view.
        bore = model.cylinder(PILOT, p.NUT_HEIGHT)
        end_source = model.feature(doc, "ThreadEnd", title, shape.fuse(
            model.cylinder(6.76, p.NUT_HEIGHT)).cut(bore).removeSplitter())
        end_source.Visibility = False
    elif position == 14:
        end_source = model.feature(doc, "ThreadEnd", title, model.external_thread_end(shape, p.D, 1))
        end_source.Visibility = False
    end = projection(doc, page, end_source, "End", V(0, 0, 1), 162, 189)
    update(doc, page)
    specs = []
    notes = []

    def axial(key, start, finish, ordinate):
        r = 0 if position in (8, 13, 15) else (p.SCREW_D / 2 if position in (6, 7) else p.D / 2)
        points = V(-r, 0, start), V(-r, 0, finish)
        specs.append((key, points, "DistanceX", scale * ((start + finish) / 2 - mid),
                      ordinate, finish - start))

    def external(diameter, pitch, start, finish, boundary=None):
        root = external_radius(side, diameter, pitch)
        point = lambda radius, z: V(radius, 0, z)
        axial_thread(side, point, root, start, finish)
        if boundary is not None:
            thread_limit(side, point, diameter / 2, boundary)

    if position == 5:
        bearing, boundary = p.STACK_THICKNESS, bottom + p.BOLT_THREAD_LENGTH
        axial("Length", bottom, bearing, -33)
        axial("HeadHeight", bearing, bearing + HEAD_HEIGHT, -33)
        axial("ThreadLength", bottom, boundary, 26)
        external(p.D, 1, bottom + tip_inset(side, p.D, 1, 1), boundary, boundary)
        notes = ["Исполнение 1. М6-6g, шаг 1. Фаска 1 × 45°.",
                 "Под ключ 10. Диаметр описанной окружности не менее 11,1."]
    elif position in (6, 7):
        sunk = position == 7
        boundary = model.screw_head_base(sunk) - model.SCREW_PITCH
        axial("Length", bottom, top if sunk else p.STACK_THICKNESS, -33)
        if not sunk:
            crown = model.screw_head_blank(False).BoundBox.ZMax
            axial("HeadHeight", model.screw_datum(False), crown, -33)
        inset = tip_inset(side, p.SCREW_D, model.SCREW_PITCH, model.SCREW_TIP_CHAMFER)
        external(p.SCREW_D, model.SCREW_PITCH, bottom + inset, boundary, boundary)
        notes = ["Исполнение 1. М4-6g, шаг 0,7. Торец 0,5 × 45°.",
                 "Головка Ø7,4 × 90°, высота не более 2,2." if sunk else
                 "Головка Ø7, высота 2,8, радиус сферы около 3,6.",
                 f"Прямой шлиц 1,06…1,20. Глубина {'0,8…1,1' if sunk else '1,6…2'}."]
        if not sunk:
            notes.append("Высота до вершины исходной сферы, до нарезания шлица.")
    elif position == 14:
        axial("InsertLength", bottom, p.STUD_INSERTION, -32)
        axial("Length", p.STUD_INSERTION, top, -32)
        boundary = top - p.STUD_NUT_THREAD_LENGTH
        axial("NutThreadLength", boundary, top, 26)
        inset = tip_inset(side, p.D, 1, 1)
        external(p.D, 1, bottom + inset, p.STUD_INSERTION, p.STUD_INSERTION)
        external(p.D, 1, boundary, top - inset, boundary)
        thread_end(end, V(0, 0, top), external_radius(end, p.D, 1))
        notes = ["Исполнение 1. М6-6g, шаг 1. Фаски 1 × 45°."]
    elif position == 8:
        axial("Thickness", bottom, top, -36)
        axial_thread(side, lambda radius, z: V(radius, 0, z), p.D / 2, bottom, top, hidden=True)
        thread_end(end, V(0, 0, top), internal_radius(end, p.D, PILOT))
        notes = ["Исполнение 1. М6-6H насквозь, шаг 1. Под ключ 10.",
                 "Размер e не менее 10,9. Опорный диаметр не менее 9."]
    elif position == 13:
        axial("Thickness", bottom, top, -36)
        inner = f"{WASHER_INSIDE:g}".replace(".", ",")
        notes = [f"Ø{WASHER_OUTSIDE:g} наружный. Ø{inner} внутренний.",
                 "Исполнение 1, класс точности А, сталь 08кп."]
    elif position == 15:
        axial("Length", bottom, top, -33)
        notes = ["Исполнение 1. Ø6 m6. Сферический торец R около 6.",
                 "Заходная фаска c около 1,2, угол около 15°."]
    else:
        sunk = rivet.factory_head == "countersunk"
        axial("Length", bottom, rivet.length, -33)
        notes = ["Заготовка до клёпки. Стержень Ø4, класс точности В.",
                 "Закладная головка Ø7 × 90°, H = 1,6 по таблице." if sunk else
                 "Закладная головка Ø7,1, высота 2,4."]

    checked_dimensions(doc, page, side, specs)
    centerline(side, (V(0, 0, bottom - 2 / scale), V(0, 0, top + 2 / scale)))
    radius = max(shape.BoundBox.XLength, shape.BoundBox.YLength) / 2 + 2 / scale
    for x, y in ((radius, 0), (0, radius)):
        centerline(end, (V(-x, -y, top), V(0, 0, top), V(x, y, top)))
    note(doc, page, notes + [designation], 112, 106)
    part.Visibility = False
    return doc, page, f"11-part-{position:02}-A4"
