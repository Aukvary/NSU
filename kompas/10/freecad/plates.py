"""Parameterized upper and lower plates for task 10."""
import math

import FreeCAD as App
from thread_drawing import axial_thread, thread_end
from drawing_style import V, arc, centerline, dimension, note, projection, sheet, update


def parameters(doc, lower):
    obj = doc.addObject("App::FeaturePython", "Parameters")
    obj.Label = "Параметры пластины"
    for name, value, description in (
        ("Nominal", 6, "Номинальный диаметр крепежа по варианту"),
        ("Length", 40 if lower else 43, "Конструктивная длина"),
        ("Width", 22, "Конструктивная ширина"),
        ("Thickness", 7.2 if lower else 6, "Толщина по образцу"),
        ("FirstX", 9.5 if lower else 8.5, "Координата первой оси от левого торца"),
        ("AxisY", 11, "Координата общей оси от нижней кромки"),
        ("Pitch", 24, "Межосевое расстояние по образцу"),
        ("HoleDiameter", 7, "ГОСТ 11284-75, третий ряд"),
    ):
        obj.addProperty("App::PropertyLength", name, "Пластина", description)
        setattr(obj, name, value)
    obj.setExpression("Thickness", "1.2 * Nominal" if lower else "Nominal")
    obj.setExpression("Pitch", "4 * Nominal")
    for name in ("Nominal", "HoleDiameter"):
        obj.setEditorMode(name, 1)
    if lower:
        obj.addProperty("App::PropertyLength", "TapDrill", "Пластина", "ГОСТ 19257-73, табл. 1, М6-6H")
        obj.TapDrill = 4.95
        obj.setEditorMode("TapDrill", 1)
    return obj


def plate_solid(doc, p, title, lower):
    blank = doc.addObject("Part::Box", "Blank")
    blank.Label = "Заготовка"
    for target, source in [("Length", "Length"), ("Width", "Width"), ("Height", "Thickness")]:
        blank.setExpression(target, "Parameters." + source)
    current = blank
    for index, center in enumerate(("Parameters.FirstX", "Parameters.FirstX + Parameters.Pitch"), 1):
        drill = doc.addObject("Part::Cylinder", f"Drill{index}")
        drill.Label = f"Инструмент отверстия {index}"
        depth = "TapDrill" if lower and index == 2 else "HoleDiameter"
        drill.setExpression("Radius", f"Parameters.{depth} / 2")
        drill.setExpression("Height", "Parameters.Thickness")
        drill.setExpression("Placement.Base.x", center)
        drill.setExpression("Placement.Base.y", "Parameters.AxisY")
        cut = doc.addObject("Part::Cut", f"Cut{index}")
        cut.Base, cut.Tool = current, drill
        drill.Visibility = current.Visibility = False
        current = cut
    current.Label = title
    doc.recompute()
    length, width, thickness, x, y, pitch, diameter = (
        getattr(p, key).Value for key in
        ("Length", "Width", "Thickness", "FirstX", "AxisY", "Pitch", "HoleDiameter")
    )
    other = p.TapDrill.Value if lower else diameter
    r1, r2 = diameter / 2, (p.Nominal.Value if lower else other) / 2
    if not (x > r1 and x + pitch + r2 < length and pitch > r1 + r2
            and max(r1, r2) < y < width - max(r1, r2)):
        raise ValueError("Отверстия должны лежать внутри пластины и не пересекаться.")
    volume = (length * width - math.pi * (diameter**2 + other**2) / 4) * thickness
    if not math.isclose(current.Shape.Volume, volume, rel_tol=1e-8):
        raise RuntimeError("Объём пластины отличается от расчётного.")
    return current, (length, width, thickness, x, y, pitch, diameter)


def build(lower=False):
    doc = App.newDocument("LowerPlate" if lower else "UpperPlate")
    designation = "10.25945.002" if lower else "10.25945.001"
    title = "Пластина низ" if lower else "Пластина верх"
    p = parameters(doc, lower)
    part, values = plate_solid(doc, p, title, lower)
    length, width, thickness, x, y, pitch, diameter = values
    page = sheet(doc, designation, title, 2)
    front = projection(doc, page, part, "Front", V(0, -1, 0), 112, 228, hidden=True)
    top = projection(doc, page, part, "Top", V(0, 0, 1), 112, 163)
    front.Label, top.Label = "Главный вид", "Вид сверху"
    update(doc, page)

    sizes = [
        (front, "Thickness", "DistanceY", ("Vertex0", "Vertex1"), -56, 0, None, thickness),
        (top, "Length", "DistanceX", ("Vertex0", "Vertex2"), 0, -47, None, length),
        (top, "Width", "DistanceY", ("Vertex2", "Vertex3"), 56, 0, None, width),
        (top, "EdgeDistance", "DistanceX", ("Vertex0", "Vertex6"), -36, -34, None, x),
        (top, "Pitch", "DistanceX", ("Vertex6", "Vertex9"), -2, -34, None, pitch),
        (top, "AxisOffset", "DistanceY", ("Vertex0", "Vertex6"), -56, -11, None, y),
    ]
    if lower:
        sizes.extend([
            (top, "Clearance", "Diameter", ("Edge4",), -42, 34, "⌀%.2g H14", diameter),
            (top, "Thread", "Diameter", ("Edge5",), 38, 35, None, p.TapDrill.Value),
        ])
    else:
        sizes.append((top, "Diameter", "Diameter", ("Edge5",), 39, 38, "2 отв. ⌀%.2g H14", diameter))
    checks = [
        (dimension(doc, page, view, name, kind, refs, dx, dy, fmt), expected)
        for view, name, kind, refs, dx, dy, fmt, expected in sizes
    ]
    if lower:
        thread = checks[-1][0]
        thread.Arbitrary = True
        thread.FormatSpec = "М6–6H"
        note(doc, page, ["Резьба М6–6H сквозная.", "Отверстие под резьбу ⌀4,95 по ГОСТ 19257-73."], y=88)

    update(doc, page)
    for item, expected in checks:
        if not math.isclose(item.getRawValue(), expected, abs_tol=1e-7):
            raise RuntimeError(f"{item.Name}: неверный размер {item.getRawValue()}")
    extension = 2.5
    centerline(top, (V(x - diameter / 2 - extension, y, thickness),
                     V(x, y, thickness), V(x + pitch, y, thickness),
                     V(x + pitch + (3 if lower else diameter / 2) + extension, y, thickness)))
    for center, radius in ((x, diameter / 2), (x + pitch, 3 if lower else diameter / 2)):
        centerline(front, (V(center, y, -extension), V(center, y, thickness / 2),
                           V(center, y, thickness + extension)))
        centerline(top, (V(center, y - radius - extension, thickness), V(center, y, thickness),
                         V(center, y + radius + extension, thickness)))
    if lower:
        thread_end(top, V(x + pitch, y, thickness), 3)
        axial_thread(front, lambda offset, z: V(x + pitch + offset, y, z),
                     3, 0, thickness, hidden=True)
    return doc, page, part, designation + "-A4"
