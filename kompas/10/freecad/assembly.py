"""Install the saved task 10 components and create the assembly TechDraw sheet."""

from itertools import combinations
from math import ceil, floor, isclose
from pathlib import Path

import FreeCAD as App
import Part

from drawing_style import (
    DIMENSION_TEXT_SCALE, OUTLINE, PROJECTED_PLAN_LIFT_MM, SOLID, THIN, V, arc, centerline, dimension, line,
    note, projection, sheet, update,
)
from drawing_annotations import position_group
from thread_drawing import axial_thread, thread_end, thread_limit, unsectioned_ring_mask
from drawing_specification import write_specification_template
from fasteners import (
    BOLT_LENGTH, BOLT_THREAD, CHAMFER, D, HEAD_HEIGHT, NUT_HEIGHT, PILOT, STUD_INSERT,
    STANDARD_DESIGNATIONS, STUD_LENGTH, STUD_THREAD, WASHER_HEIGHT, WASHER_INSIDE, vertex,
)

DESIGNATION = "10.25945.00 СБ"
STEM = "10.25945.00-SB-A3"
ASSEMBLY_SCALE = 2.5
PROJECTION_X = 128
TOLERANCE = 1e-6

PARTS = {
    "Upper": ("10.25945.001-A4", "Cut2", "1 — Пластина верх"),
    "Lower": ("10.25945.002-A4", "Cut2", "2 — Пластина низ"),
    "Bolt": ("bolt-A4", "Solid", "3 — Болт М6×25"),
    "Nut": ("nut-A4", "Solid", "4 — Гайка М6"),
    "Washer": ("washer-A4", "Solid", "5 — Шайба А.6"),
    "Stud": ("stud-A4", "Solid", "6 — Шпилька М6×18"),
}


def read_models(directory):
    shapes, axes = {}, {}
    for key, (basename, name, _) in PARTS.items():
        path = directory / f"{basename}.FCStd"
        if not path.is_file():
            raise FileNotFoundError(f"Сначала сформируйте модель детали: {path}")
        source = App.openDocument(str(path))
        try:
            shape = source.getObject(name).Shape.copy()
            if not shape.isValid() or len(shape.Solids) != 1:
                raise RuntimeError(f"Некорректное тело {path}")
            shapes[key] = shape
            if key in ("Upper", "Lower"):
                p = source.Parameters
                axes[key] = tuple(getattr(p, field).Value for field in ("FirstX", "Pitch", "AxisY", "Thickness"))
        finally:
            App.closeDocument(source.Name)
    return shapes, axes


def make_components(doc, shapes, axes):
    lower_x, pitch, y, lower_h = axes["Lower"]
    upper_x, upper_pitch, upper_y, upper_h = axes["Upper"]
    if not (isclose(pitch, upper_pitch) and isclose(y, upper_y)):
        raise ValueError("Шаг или поперечная координата отверстий пластин различаются.")

    shift = lower_x - upper_x
    x_stud = lower_x + pitch
    top = lower_h + upper_h
    placements = (
        ("Upper", "Upper", V(shift, 0, lower_h)),
        ("Lower", "Lower", V(0, 0, 0)),
        ("Bolt", "Bolt", V(lower_x, y, top)),
        ("BoltNut", "Nut", V(lower_x, y, -WASHER_HEIGHT - NUT_HEIGHT)),
        ("BoltWasher", "Washer", V(lower_x, y, -WASHER_HEIGHT)),
        ("Stud", "Stud", V(x_stud, y, lower_h - STUD_INSERT)),
        ("StudNut", "Nut", V(x_stud, y, top + WASHER_HEIGHT)),
        ("StudWasher", "Washer", V(x_stud, y, top)),
    )
    group = doc.addObject("App::DocumentObjectGroup", "Components")
    group.Label = "Детали сборки"
    parts = {}
    hex_rotation = App.Rotation(V(0, 0, 1), 30)
    for name, kind, base in placements:
        part = doc.addObject("Part::Feature", name)
        part.Shape = shapes[kind].copy()
        part.Label = PARTS[kind][2]
        if kind in ("Nut", "Washer"):
            part.Label += " (болт)" if name.startswith("Bolt") else " (шпилька)"
        rotation = App.Rotation()
        if kind in ("Bolt", "Nut"):
            rotation = hex_rotation
        if name == "Bolt":
            rotation = hex_rotation.multiply(App.Rotation(V(1, 0, 0), 180))
        part.Placement = App.Placement(base, rotation)
        group.addObject(part)
        parts[name] = part
    doc.recompute()
    return parts, (lower_x, x_stud, y, lower_h, top)


def matching_cylinder(shape, x, y, radius):
    return any(
        isinstance(face.Surface, Part.Cylinder)
        and abs(abs(face.Surface.Axis.z) - 1) < TOLERANCE
        and abs(face.Surface.Center.x - x) < TOLERANCE
        and abs(face.Surface.Center.y - y) < TOLERANCE
        and abs(face.Surface.Radius - radius) < TOLERANCE
        for face in shape.Faces
    )


def verify(parts, data):
    bolt_x, stud_x, y, lower_h, top = data
    for name, x, radius in (
        ("Upper", bolt_x, 3.5), ("Upper", stud_x, 3.5),
        ("Lower", bolt_x, 3.5), ("Lower", stud_x, PILOT / 2),
        ("Bolt", bolt_x, D / 2), ("Stud", stud_x, D / 2),
        ("BoltWasher", bolt_x, 3.2), ("StudWasher", stud_x, 3.2),
        ("BoltNut", bolt_x, PILOT / 2), ("StudNut", stud_x, PILOT / 2),
    ):
        if not matching_cylinder(parts[name].Shape, x, y, radius):
            raise RuntimeError(f"Не совпала ось или радиус цилиндра детали {name}.")

    # The simplified thread envelopes can overlap only within an intended engagement.
    bolt_tip = top - BOLT_LENGTH
    stud_tip = lower_h + STUD_LENGTH
    # nut bounds must fit the cylindrical threaded portions before the terminal chamfer
    if not (bolt_tip + CHAMFER <= -WASHER_HEIGHT - NUT_HEIGHT
            and -WASHER_HEIGHT <= bolt_tip + BOLT_THREAD
            and stud_tip - STUD_THREAD <= top + WASHER_HEIGHT
            and top + WASHER_HEIGHT + NUT_HEIGHT <= stud_tip - CHAMFER
            and 0 <= lower_h - STUD_INSERT):
        raise RuntimeError("Резьбовые участки не перекрывают заданную длину сопряжения.")
    allowed = {
        ("Lower", "Stud"): (stud_x, lower_h - STUD_INSERT, lower_h),
        ("Bolt", "BoltNut"): (bolt_x, -WASHER_HEIGHT - NUT_HEIGHT, -WASHER_HEIGHT),
        ("Stud", "StudNut"): (stud_x, top + WASHER_HEIGHT, top + WASHER_HEIGHT + NUT_HEIGHT),
    }
    for first, second in combinations(parts, 2):
        overlap = parts[first].Shape.common(parts[second].Shape)
        volume = overlap.Volume
        if volume <= TOLERANCE:
            continue
        if (first, second) not in allowed:
            raise RuntimeError(f"Пересечение {first}/{second}: {volume:.6f} мм³.")
        x, start, end = allowed[first, second]
        envelope = Part.makeCylinder(D / 2 + TOLERANCE, end - start + 2 * TOLERANCE,
                                     V(x, y, start - TOLERANCE))
        if overlap.cut(envelope).Volume > TOLERANCE:
            raise RuntimeError(f"Пересечение за пределами резьбы {first}/{second}.")
        print(f"Условное перекрытие резьбовых оболочек {first}/{second}: {volume:.3f} мм³.")
    for first, second in (("Upper", "Lower"), ("Upper", "Bolt"), ("Upper", "StudWasher"),
                          ("Lower", "BoltWasher"), ("BoltWasher", "BoltNut"), ("StudWasher", "StudNut")):
        if parts[first].Shape.distToShape(parts[second].Shape)[0] > TOLERANCE:
            raise RuntimeError(f"Зазор на опорных поверхностях {first}/{second}.")
    print("Оси, длины зацепления, опорные контакты и 28 пар компонентов проверены.")


def add_specification(directory):
    rows = (
        ("", "", "", "", "", "", ""),
        ("", "", "", "", "Детали", "", ""),
        ("", "", "", "", "", "", ""),
        ("А4", "", "1", "10.25945.001", "Пластина верх", "1", ""),
        ("А4", "", "2", "10.25945.002", "Пластина низ", "1", ""),
        ("", "", "", "", "", "", ""),
        ("", "", "", "", "Стандартные изделия", "", ""),
        ("", "", "", "", "", "", ""),
        ("", "", "3", "", STANDARD_DESIGNATIONS["bolt"], "1", ""),
        ("", "", "4", "", STANDARD_DESIGNATIONS["nut"], "2", ""),
        ("", "", "5", "", STANDARD_DESIGNATIONS["washer"], "2", ""),
        ("", "", "6", "", STANDARD_DESIGNATIONS["stud"], "1", ""),
    )
    result = directory.parent / "AssemblyTemplate.svg"
    write_specification_template(result, rows, section_rows=(1, 6), standard_rows=range(8, 12),
                                 columns=(230, 236, 242, 250, 291, 383, 393, 415),
                                 text_margin=0.9)
    return result

def section_views(doc, page, parts, data):
    bolt_x, stud_x, y, lower_h, top = data
    group = doc.addObject("App::DocumentObjectGroup", "SectionGeometry")
    group.Label = "Геометрия продольного разреза"
    clipped = []
    stud_shape = parts["Stud"].Shape
    cutting_face = Part.Face(Part.makePolygon([
        V(-5, y, -15), V(90, y, -15), V(90, y, 35), V(-5, y, 35), V(-5, y, -15),
    ]))
    hatch_faces = []
    for name in ("Upper", "Lower"):
        cut = doc.addObject("Part::Feature", name + "Section")
        cut.Label = f"{parts[name].Label}, разрез"
        face = parts[name].Shape.common(cutting_face)
        if name == "Lower":
            face = face.cut(stud_shape).removeSplitter()
        if not face.Faces:
            raise RuntimeError(f"Плоскость разреза не пересекла деталь {name}.")
        cut.Shape = face.extrude(V(0, 0.1, 0)).removeSplitter()
        group.addObject(cut)
        clipped.append(cut)
        hatch_faces.append(face)
        cut.Visibility = False
    # HLR needs disjoint envelopes at mating threads. Use display-only bodies;
    # the original component shapes and their thread engagement remain available.
    nut_profiles = {}
    for name in ("BoltNut", "StudNut"):
        nut = parts[name]
        bounds = nut.Shape.BoundBox
        x = bolt_x if name == "BoltNut" else stud_x
        bore = Part.makeCylinder(D / 2, bounds.ZLength, V(x, y, bounds.ZMin))
        fill = Part.makeCylinder(3.5, bounds.ZLength, V(x, y, bounds.ZMin))
        profile = nut.Shape.fuse(fill).cut(bore).removeSplitter()
        display = doc.addObject("Part::Feature", name + "Projection")
        display.Shape = profile
        group.addObject(display)
        display.Visibility = False
        nut_profiles[name] = display
    for bore, shaft in ((clipped[1], parts["Stud"]), (nut_profiles["BoltNut"], parts["Bolt"]),
                        (nut_profiles["StudNut"], parts["Stud"])):
        if bore.Shape.common(shaft.Shape).Volume > TOLERANCE:
            raise RuntimeError(f"Пересечение тел проекции {bore.Name}/{shaft.Name}.")
    section_profiles = {}
    foreground = {}
    # Fasteners in the longitudinal section are viewed uncut. Fill their
    # projected bore for HLR, leaving facets, chamfers and bearing faces intact.
    # These are optical masks; physical interference is checked on the models.
    for prefix, x in (("Bolt", bolt_x), ("Stud", stud_x)):
        foreground[prefix] = []
        for suffix, fill_radius in (("Nut", 3.5), ("Washer", WASHER_INSIDE / 2 + TOLERANCE)):
            name = prefix + suffix
            part = parts[name]
            silhouette = doc.addObject("Part::Feature", name + "SectionProjection")
            silhouette.Shape = unsectioned_ring_mask(part.Shape, x, y, fill_radius)
            group.addObject(silhouette)
            silhouette.Visibility = False
            section_profiles[name] = silhouette
            foreground[prefix].append(silhouette.Shape)
    fasteners = [section_profiles.get(name, part) for name, part in parts.items()
                 if name not in ("Upper", "Lower")]
    stud_display = doc.addObject("Part::Feature", "StudEndProjection")
    stud_display.Shape = parts["Stud"].Shape.fuse(
        Part.makeCylinder(D / 2, CHAMFER, V(stud_x, y, lower_h + STUD_LENGTH - CHAMFER))
    ).removeSplitter()
    group.addObject(stud_display)
    stud_display.Visibility = False
    main = projection(doc, page, clipped + fasteners, "MainSection", V(0, -1, 0), PROJECTION_X, 187)
    main.Label = "Главный вид, продольный разрез"
    plan = projection(doc, page, [nut_profiles.get(name, stud_display if name == "Stud" else part)
                                       for name, part in parts.items()], "Plan", V(0, 0, 1), PROJECTION_X, 72 + PROJECTED_PLAN_LIFT_MM)
    plan.Label = "Вид сверху"
    update(doc, page)
    xmin, xmax = [min(part.Shape.BoundBox.XMin for part in main.Source),
                  max(part.Shape.BoundBox.XMax for part in main.Source)]
    if not (main.Scale == plan.Scale == ASSEMBLY_SCALE and main.X == plan.X
            and isclose(xmin, min(part.Shape.BoundBox.XMin for part in plan.Source))
            and isclose(xmax, max(part.Shape.BoundBox.XMax for part in plan.Source))):
        raise RuntimeError("Нарушена проекционная связь главного вида и вида сверху.")
    return main, plan, hatch_faces, foreground


def section_windows(main, faces, data):
    """Graphic break boundaries for the local sections in the reference."""
    bolt_x, stud_x, y, lower_h, top = data
    masks = []
    for axis, offsets in (
        (bolt_x, ((-9.0, -8.7, -9.1, -8.4), (7.5, 8.6, 8.0, 8.5))),
        (stud_x, ((-5.8, -8.1, -7.0, -7.2), (7.0, 7.6, 6.9, 7.7))),
    ):
        zs = (0, 0.30 * lower_h, lower_h, top)
        profiles = []
        for side in offsets:
            average = sum(side) / len(side)
            profiles.append([V(axis + average + 0.40 * (delta - average), y, z)
                             for delta, z in zip(side, zs)])
        sides = []
        for points in profiles:
            curve = Part.BSplineCurve()
            curve.interpolate(points)
            sides.append(curve.toShape())
        left_edge, right_edge = sides
        right_edge.reverse()
        wire = Part.Wire([
            left_edge, Part.makeLine(profiles[0][-1], profiles[1][-1]),
            right_edge, Part.makeLine(profiles[1][0], profiles[0][0]),
        ])
        masks.append(Part.Face(wire))
        for edge in sides:
            for face in faces:
                for segment in edge.common(face).Edges:
                    points = segment.discretize(Deflection=0.035)
                    for start, end in zip(points, points[1:]):
                        line(main, start, end, SOLID, role="hatch")
    return masks


def configure_section_edges(main, parts, data):
    """The insertion chamfer's near rim is not a thread limit."""
    _, x, y, lower_h, top = data
    z = lower_h - STUD_INSERT + CHAMFER
    bounds = parts["Stud"].Shape.BoundBox
    x_center = (min(source.Shape.BoundBox.XMin for source in main.Source) +
                max(source.Shape.BoundBox.XMax for source in main.Source)) / 2
    z_center = (min(source.Shape.BoundBox.ZMin for source in main.Source) + bounds.ZMax) / 2
    main.addProperty("App::PropertyVectorList", "SuppressedSectionEdges", "Projection")
    main.SuppressedSectionEdges = [V(x - D / 2 - x_center, z - z_center, 0),
                                   V(x + D / 2 - x_center, z - z_center, 0)]


def hatching(view, faces, masks, y):
    """Clip hatch centerlines in CAD and the full hatch stroke in SVG."""
    x_center, z_center = section_center(view)
    path_parts = []
    hatch_tags = []
    for face, direction, phase in zip(faces, (1, -1), (0.17, 0.39)):
        pitch = 3.8 / view.Scale
        for mask in masks:
            region = face.common(mask)
            for area in region.Faces:
                for wire in area.Wires:
                    points = wire.discretize(Deflection=THIN / (16 * view.Scale))
                    coordinates = [
                        f"{(point.x - x_center) * view.Scale * 10:.10g},"
                        f"{(z_center - point.z) * view.Scale * 10:.10g}"
                        for point in points
                    ]
                    path_parts.append("M" + " L".join(coordinates) + " Z")
            bounds = region.BoundBox
            corners = [z - direction * x for x in (bounds.XMin, bounds.XMax)
                       for z in (bounds.ZMin, bounds.ZMax)]
            for index in range(floor((min(corners) - phase) / pitch),
                               ceil((max(corners) - phase) / pitch) + 1):
                intercept = index * pitch + phase
                start = V(-2, y, intercept - 2 * direction)
                end = V(46, y, intercept + 46 * direction)
                for edge in region.common(Part.makeLine(start, end)).Edges:
                    if edge.Length > TOLERANCE:
                        endpoints = [vert.Point for vert in edge.Vertexes]
                        hatch_tags.append(line(view, *endpoints, SOLID, THIN, role="hatch"))
    view.HatchStrokeTags = hatch_tags
    view.HatchMaterialPath = " ".join(path_parts)


def section_center(view):
    bounds = [source.Shape.BoundBox for source in view.Source]
    return ((min(box.XMin for box in bounds) + max(box.XMax for box in bounds)) / 2,
            (min(box.ZMin for box in bounds) + max(box.ZMax for box in bounds)) / 2)


def threads_and_axes(main, plan, data, foreground):
    bolt_x, stud_x, y, lower_h, top = data
    bolt_tip, stud_tip = top - BOLT_LENGTH, lower_h + STUD_LENGTH
    root = (D - 1.226869) / 2
    for x, start, end, limit in (
        (bolt_x, bolt_tip + CHAMFER, bolt_tip + BOLT_THREAD, bolt_tip + BOLT_THREAD),
        (stud_x, stud_tip - STUD_THREAD, stud_tip - CHAMFER, stud_tip - STUD_THREAD),
        (stud_x, lower_h - STUD_INSERT + CHAMFER - (D / 2 - root), lower_h, lower_h),
    ):
        def point(offset, z):
            return V(x + offset, y, z)

        masks = foreground["Bolt" if x == bolt_x else "Stud"]
        # On the insertion end the nominal root first becomes visible where
        # it meets the 45 degree chamfer, rather than at its major-diameter rim.
        axial_thread(main, point, root, start, end, foreground=masks)
        if limit != lower_h:
            thread_limit(main, point, D / 2, limit)
    axial_thread(main, lambda offset, z: V(stud_x + offset, y, z),
                 D / 2, 0, lower_h - STUD_INSERT)
    centerline(main, (V(bolt_x, y, bolt_tip - 0.8), V(bolt_x, y, top + HEAD_HEIGHT + 1.5)))
    centerline(main, (V(stud_x, y, -1.5), V(stud_x, y, stud_tip + 0.9)))
    centerline(plan, (V(bolt_x - 8, y, top), V(bolt_x, y, top),
                      V(stud_x, y, top), V(stud_x + 8, y, top)))
    for x in (bolt_x, stud_x):
        centerline(plan, (V(x, y - 8, top), V(x, y, top), V(x, y + 8, top)))
    thread_end(plan, V(stud_x, y, stud_tip), root)


def markings(doc, page, main, plan, data):
    bolt_x, stud_x, y, lower_h, top = data
    bolt_tip, stud_tip = top - BOLT_LENGTH, lower_h + STUD_LENGTH
    view_center_x = (main.Source[0].Shape.BoundBox.XMax + main.Source[1].Shape.BoundBox.XMin) / 2
    view_center_z = (bolt_tip + stud_tip) / 2

    bearing_edge = main.Source[1].Shape.BoundBox.XMax
    tip_z = lower_h - STUD_INSERT
    # Use a witness point on the edge of the section, at the same Z as the
    # inserted tip. The dimension extension is kept outside the threaded joint.
    witness_tag = main.makeCosmeticVertex3d(V(bearing_edge, y, 2 * view_center_z - tip_z))
    main.refreshCosmeticVertexes()
    update(doc, page)
    for index in range(len(main.getVisibleVertexes()) + len(main.CosmeticVertexes) + 32):
        witness = f"Vertex{index}"
        marker = main.getCosmeticVertexBySelection(witness)
        if marker is not None and marker.Tag == witness_tag:
            break
    else:
        raise RuntimeError("Не найдена опорная вершина размера ввинчивания.")

    def zsize(name, first, last, paper_x, fmt=None):
        refs = [vertex(main, y=z - view_center_z, prefer_high=paper_x > main.X.Value)
                for z in (first, last)]
        if name == "StudEngagement":
            refs[0] = witness
        return dimension(doc, page, main, name, "DistanceY", refs, paper_x - main.X.Value,
                         ((first + last) / 2 - view_center_z) * main.Scale, fmt), last - first

    checks = [
        zsize("UpperThickness", lower_h, top, 66),
        zsize("LowerThickness", 0, lower_h, 66),
        zsize("BoltReach", bolt_tip, top, 59),
        zsize("StudReach", lower_h, stud_tip, 196),
        zsize("OverallHeight", bolt_tip, stud_tip, 52, "%.3g*"),
        zsize("StudEngagement", lower_h - STUD_INSERT, lower_h, 205),
    ]
    for label, x, z, position in (
        ("BoltThread", bolt_x, bolt_tip + CHAMFER, bolt_tip - 1.15),
        ("StudThread", stud_x, stud_tip - CHAMFER, stud_tip + 1.65),
    ):
        refs = [vertex(main, xx - view_center_x, z - view_center_z) for xx in (x - D / 2, x + D / 2)]
        size = dimension(doc, page, main, label, "DistanceX", refs,
                         (x - view_center_x) * main.Scale,
                         (position - view_center_z) * main.Scale, "М%.2g")
        checks.append((size, D))
    for x in (bolt_x, stud_x):
        if not plan.makeCosmeticVertex3d(V(x, y, top)):
            raise RuntimeError("Не создана опорная вершина межосевого размера.")
    plan.refreshCosmeticVertexes()
    refs = [vertex(plan, x - view_center_x, 0) for x in (bolt_x, stud_x)]
    checks.append((dimension(doc, page, plan, "Pitch", "DistanceX", refs, 0, -37), stud_x - bolt_x))
    for item, _ in checks:
        item.ViewObject.Fontsize = 3.2 * DIMENSION_TEXT_SCALE

    # Page coordinates converted back to the projection plane for position leaders.
    def to_model(x, y_page):
        return V(view_center_x + (x - main.X.Value) / main.Scale,
                 y, view_center_z + (y_page - main.Y.Value) / main.Scale)

    for labels, anchor, x, y_page in (
        ((1,), V(19, y, top - 2.5), 140, 251),
        ((2,), V(37.5, y, 3.3), 190, 114),
        ((3, 4), V(bolt_x, y, top + 2.6), 110, 251),
        ((4, 5, 6), V(stud_x + 3.6, y, top + WASHER_HEIGHT), 180, 254),
    ):
        position_group(doc, page, main, anchor, to_model, labels, x, y_page)
    note(doc, page, ["* Размеры для справок."], 318, 178)
    update(doc, page)
    for item, value in checks:
        if not isclose(item.getRawValue(), value, abs_tol=TOLERANCE):
            raise RuntimeError(f"Размер {item.Name}: {item.getRawValue()} вместо {value}.")


def build(directory, output):
    models, axes = read_models(directory)
    doc = App.newDocument("DetachableJoints")
    parts, data = make_components(doc, models, axes)
    verify(parts, data)
    page = sheet(doc, DESIGNATION, "Разъёмные соединения", ASSEMBLY_SCALE, "Сборочный чертеж",
                 paper="A3", template_path=add_specification(output))
    main, plan, faces, foreground = section_views(doc, page, parts, data)
    configure_section_edges(main, parts, data)
    main.addProperty("App::PropertyStringList", "HatchStrokeTags", "Projection")
    main.addProperty("App::PropertyStringList", "ThreadStrokeTags", "Projection")
    main.addProperty("App::PropertyString", "HatchMaterialPath", "Projection")
    hatching(main, faces, section_windows(main, faces, data), data[2])
    threads_and_axes(main, plan, data, foreground)
    markings(doc, page, main, plan, data)
    return doc, page, STEM
