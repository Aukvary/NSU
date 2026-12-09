"""Assembly and separate specification for assignment 11."""

from os import environ
from math import ceil, cos, floor, isclose, radians, sin, tan
from pathlib import Path
from xml.etree import ElementTree as ET

import FreeCAD as App
import Part

from drawing_annotations import position_group
from drawing_cells import TextCell, place_cell_text
from drawing_style import COLORS, SCHEME, configure_section_layers, section_material_path
from drawing_specification import write_specification_template
from drawing_style import (SOLID, SVG, V, arc, centerline, dimension, line, note,
                           projection, sheet, svg_tree, update)
from thread_drawing import axial_thread, thread_end, thread_limit, unsectioned_ring_mask
from task11_model import (PIN_LEFT_BOTTOM, PIN_LEFT_DEPTH, PIN_RIGHT_BOTTOM, SCREW_SLOT_ANGLE,
                          SCREW_SLOT_WIDTH, SCREW_PITCH, SCREW_TIP_CHAMFER, ROUND_HEAD_HEIGHT, feature, geometry,
                          PIN_ENTRY_CHAMFER, pin_crown_height, screw_head_base, screw_length, screw_datum, external_thread_end)
from task11_threads import external_radius, tip_inset
import task11_parameters as p

SCALE = 1
# Compare complete assembly sheets at the same physical print scale.
ASSEMBLY_OUTLINE = {"0.5": 0.5, "0.6": 0.6}[environ.get("TASK11_ASSEMBLY_OUTLINE", "0.5")]
# At 1:1, the 0.8 mm minimum cannot intersect the M4 chamfer (0.5 mm).
M4_ASSEMBLY_THREAD_GAP = 0.45
PAGE_X = 217.5
MAIN_Y = 196
PLAN_Y = 134

if SCHEME == "kompas":
    COLORS["axis"] = "#9A8246"
SECTION_Y = p.ROW_Y[-1]
CENTER_Z = (p.PLATE_THICKNESS + p.STUD_LENGTH + p.STACK_THICKNESS - p.BOLT_LENGTH) / 2
MID_X = p.PLATE_LENGTH / 2
MID_Y = p.PLATE_WIDTH / 2
REFERENCE = Path(__file__).resolve().parents[1] / "10/freecad/templates/ESKD_A4.svg"

STANDARDS = {
    5: (f"Болт М6-6g×{p.BOLT_LENGTH:g}.58 ГОСТ 7805-70", 2),
    6: (f"Винт А.М4-6g×{p.SCREW_LENGTH:g}.48 ГОСТ 17473-80", 2),
    7: (f"Винт А.М4-6g×{p.SUNK_SCREW_LENGTH:g}.48 ГОСТ 17475-80", 2),
    8: ("Гайка М6-6H.5 ГОСТ 5915-70", 4),
    13: ("Шайба А.6.01.08кп.016 ГОСТ 11371-78", 4),
    14: (f"Шпилька М6-6g×{p.STUD_LENGTH:g}.58 ГОСТ 22032-76", 2),
    15: (f"Штифт 6×{p.PIN_LENGTH:g} ГОСТ 3128-70", 2),
}
for rivet in p.RIVETS:
    standard = "10299-80" if rivet.factory_head == "round" else "10300-80"
    STANDARDS[rivet.position] = (f"Заклёпка {p.RIVET_D:g}×{rivet.length:g}.00 ГОСТ {standard}", 2)


def form2_template(path):
    """Adapt the shared A4 frame to the specification title block (form 2)."""
    tree = svg_tree(REFERENCE)
    root = tree.getroot()
    major, minor = root.findall(SVG + "path")
    major.set("d", "M20 5H205V292H20Z M20 252H205 M85 252V292 M85 267H205 "
              "M150 267V292 M150 272H205 M150 277H205 "
              "M27 252V262 M37 252V262 M60 252V262 M75 252V292 M20 262H85 "
              "M8 5H20V125H8Z M8 147H20V292H8Z")
    minor.set("d", "M20 257H85 M20 267H85 M20 272H85 M20 277H85 M20 282H85 "
              "M20 287H85 M37 262V292 M155 272V277 M160 272V277 M165 267V277 "
              "M185 267V277 M13 5V125 M8 65H20 M13 147V292 "
              "M8 182H20 M8 207H20 M8 232H20 M8 267H20")
    group = root.find(SVG + "g")
    remove = { "Material", "Mass", "Scale", "DesignationRotated"}
    boxes = {"Designation": "85 252 205 267", "Title": "85 268 150 279", "Subtitle": "85 279 150 291",
             "Organization": "150 277 205 292", "Sheet": "175 272 185 277",
             "Sheets": "185 272 205 277", "Лит.": "150 267 165 272",
             "Лист": "165 267 185 272", "Листов": "185 267 205 272"}
    for element in list(group):
        key = next((value for name, value in element.attrib.items() if name.endswith("}editable")), None)
        value = "".join(element.itertext())
        if key in remove or value in ("Масса", "Масштаб"):
            group.remove(element)
        elif key in boxes or value in ("Лит.", "Листов") or (
                value == "Лист" and element.get("data-cell", "").startswith("155 ")):
            element.set("data-cell", boxes[key or value])
            element.set("data-align", "middle")
            if key in ("Title", "Subtitle"):
                element.attrib.pop("data-cell")
                text = "Разъёмные" if key == "Title" else "соединения №2"
                box = tuple(map(float, boxes[key].split()))
                place_cell_text([TextCell(box, ((element, text),))], limits=(7,))
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def specification(work):
    blank = ("",) * 7
    rows = [
        blank, ("", "", "", "", "Документация", "", ""), blank,
        ("А3", "", "", p.DOCUMENT_CODE + " СБ", "Сборочный чертёж", "", ""),
        blank, ("", "", "", "", "Детали", "", ""), blank,
        ("А4", "", "1", f"{p.DOCUMENT_CODE[:-2]}001", "Пластина верх", "1", ""),
        ("А4", "", "2", f"{p.DOCUMENT_CODE[:-2]}002", "Пластина низ", "1", ""),
        blank, blank, ("", "", "", "", "Стандартные изделия", "", ""), blank,
    ]
    first_standard = len(rows)
    rows.extend(("", "", str(pos), "", name, str(count), "") for pos, (name, count) in sorted(STANDARDS.items()))
    last_standard = len(rows)
    rows.append(blank)
    section_rows = (1, 5, 11)
    frame, table = work / "SpecForm2.svg", work / "SpecA4.svg"
    form2_template(frame)
    write_specification_template(table, rows, section_rows=section_rows,
                                 standard_rows=range(first_standard, last_standard),
                                 columns=(20, 26, 32, 38, 90, 183, 192, 205),
                                 top=5, header=15, bottom=252, source=frame, text_margin=1.1)
    tree = svg_tree(table)
    for rule in tree.getroot().findall(SVG + "path"):
        if rule.get("d", "").count("H205") == len(rows) - 1:
            rule.attrib.pop("stroke")
            rule.set("style", "stroke:#111111")
    for group in tree.getroot().findall(SVG + "g"):
        for underline in group.findall(SVG + "path"):
            underline.attrib.pop("stroke", None)
            underline.set("style", "stroke:#111111")
    tree.write(table, encoding="utf-8", xml_declaration=True)
    doc = App.newDocument("Task11Specification")
    page = sheet(doc, p.DOCUMENT_CODE, "Разъёмные", 1, "соединения №2", template_path=table)
    # The specification stamp follows form 2 and has no scale field.
    template = page.Template
    for row, fields in enumerate(rows):
        if row not in section_rows:
            for col, value in enumerate(fields):
                if value:
                    template.setEditFieldContent(f"Spec{row}_{col}", value)
    return doc, page, "11-specification-A4"


def rectangle(x1, x2, y, z1=-1, z2=13):
    vertices = [V(x1, y, z1), V(x2, y, z1), V(x2, y, z2), V(x1, y, z2)]
    return Part.Face(Part.makePolygon(vertices + vertices[:1]))


def plate_sections(doc, plates, installed):
    """Section through the rear fastener row, offset at the pin stations."""
    group = doc.addObject("App::DocumentObjectGroup", "SectionGeometry")
    group.Label = "Проекционная геометрия местных разрезов"
    sources, faces = [], []
    for plate in plates:
        strips = []
        for x1, x2, y in ((-1, 31, MID_Y), (31, 183, SECTION_Y), (183, 215, MID_Y)):
            cut = plate.Shape.common(rectangle(x1, x2, y))
            if plate.Name == "Lower" and y == SECTION_Y:
                for x, row, fastener in installed:
                    if row == y and x1 < x < x2 and fastener.Position in (6, 7, 14):
                        cut = cut.cut(fastener.Shape).removeSplitter()
            cut.translate(V(0, SECTION_Y - y, 0))
            strips.extend(cut.Faces)
        strips = [face.extrude(V(0, 0.15, 0)) for face in strips]
        slab = strips[0].fuse(strips[1:]).removeSplitter()
        sources.append(feature(doc, plate.Name + "Section", plate.Label + ", разрез", slab))
        section_face = slab.common(rectangle(-1, p.PLATE_LENGTH + 1, SECTION_Y))
        group.addObject(sources[-1])
        faces.append(section_face)
    return sources, faces


def hatch(main, faces):
    """Use wavy local-section boundaries and opposite hatches of the plates."""
    configure_section_layers(main)
    regions, tags = [], []
    windows = [(20, 8), (44, 7.3), (62, 7.3), (80, 7.3), (98, 7.3),
               (116, 7.3), (134, 7.3), (152, 8), (170, 8), (194, 8)]
    for center, radius in windows:
        curves, poles = [], []
        for side in (-1, 1):
            points = [V(center + side * radius + delta, SECTION_Y, z)
                      for z, delta in ((0, 0.15), (3, -0.5), (6, 0.15), (9, 0.5), (12, -0.15))]
            spline = Part.BSplineCurve()
            spline.interpolate(points)
            curves.append(spline.toShape())
            poles.append(points)
        left, right = curves
        right.reverse()
        mask = Part.Face(Part.Wire([left, Part.makeLine(poles[0][-1], poles[1][-1]),
                                  right, Part.makeLine(poles[1][0], poles[0][0])]))
        for face, direction, phase in zip(faces, (1, -1), (0.32, 0.71)):
            region = face.common(mask)
            regions.append(region)
            for curve in curves:
                for edge in curve.common(face).Edges:
                    points = edge.discretize(Deflection=0.07)
                    for a, b in zip(points, points[1:]):
                        line(main, a, b, SOLID, role="hatch")
            bounds = region.BoundBox
            corners = [z - direction * x for x in (bounds.XMin, bounds.XMax)
                       for z in (bounds.ZMin, bounds.ZMax)]
            pitch = 2.55
            for index in range(floor((min(corners) - phase) / pitch),
                               ceil((max(corners) - phase) / pitch) + 1):
                offset = index * pitch + phase
                a, b = center - 10, center + 10
                probe = Part.makeLine(V(a, SECTION_Y, offset + direction * a),
                                      V(b, SECTION_Y, offset + direction * b))
                for edge in region.common(probe).Edges:
                    if edge.Length > 0.05:
                        tags.append(line(main, *(vert.Point for vert in edge.Vertexes), SOLID, role="hatch"))
    main.HatchStrokeTags = tags
    main.HatchMaterialPath = section_material_path(main, regions)


def threads_and_axes(main, plan, foreground):
    top = p.STACK_THICKNESS
    m6_root = external_radius(main, p.D, 1)
    m4_root = p.SCREW_D / 2 - M4_ASSEMBLY_THREAD_GAP
    m6_inset = tip_inset(main, p.D, 1, 1)
    stud_top = p.STUD_INSERTION + p.STUD_LENGTH
    for x, positions in zip(p.COLUMN_X, p.COLUMN_POSITIONS):
        pos = positions[0]
        if pos == 14:
            spans = ((m6_inset, p.STUD_INSERTION, m6_root),
                     (stud_top - p.STUD_NUT_THREAD_LENGTH, stud_top - m6_inset, m6_root))
        elif pos == 5:
            tip = top - p.BOLT_LENGTH
            spans = ((tip + m6_inset, tip + p.BOLT_THREAD_LENGTH, m6_root),)
        elif pos in (6, 7):
            tip = screw_datum(pos == 7, installed=True) - screw_length(pos == 7)
            root_on_chamfer = tip + SCREW_TIP_CHAMFER - M4_ASSEMBLY_THREAD_GAP
            end = screw_head_base(pos == 7, installed=True) - SCREW_PITCH
            spans = ((root_on_chamfer, end, m4_root),)
        else:
            spans = ()
        for z1, z2, radius in spans:
            axial_thread(main, lambda delta, z: V(x + delta, SECTION_Y, z),
                         radius, z1, z2, foreground=foreground.get(x, ()))
        if pos == 7:
            # From the lower face to the recessed tip only the tapped part is visible.
            axial_thread(main, lambda delta, level: V(x + delta, SECTION_Y, level),
                         p.M4_TAP_DRILL / 2 + M4_ASSEMBLY_THREAD_GAP, 0, tip)
        if pos in (6, 7):
            thread_limit(main, lambda delta, level: V(x + delta, SECTION_Y, level),
                         p.SCREW_D / 2, end)
        if pos in (5, 14):
            z = top - p.BOLT_LENGTH + p.BOLT_THREAD_LENGTH if pos == 5 else (
                p.PLATE_THICKNESS + p.STUD_LENGTH - p.STUD_NUT_THREAD_LENGTH)
            thread_limit(main, lambda delta, level: V(x + delta, SECTION_Y, level), p.D / 2, z)
        low, high = {5: (-11.6, 18), 14: (-1.8, 27.5), 6: (-1.5, 16.3),
                     7: (-1.5, 14), 9: (-4, 16), 10: (-1.5, 16),
                     12: (-4, 13.5), 11: (-1.5, 13.5)}[pos]
        centerline(main, (V(x, SECTION_Y, low), V(x, SECTION_Y, 6), V(x, SECTION_Y, high)))
        lower, upper = p.ROW_Y
        centerline(plan, tuple(V(x, y, top) for y in (lower - 8, lower, upper, upper + 8)))
        if pos == 14:
            for y in p.ROW_Y:
                thread_end(plan, V(x, y, stud_top), external_radius(plan, p.D, 1))
    for y in (*p.ROW_Y, MID_Y):
        stations = p.COLUMN_X if y != MID_Y else [x for x, _ in p.PIN_CENTERS]
        first, last = (stations[0] - 12, stations[-1] + 12) if y != MID_Y else (-2, p.PLATE_LENGTH + 2)
        centerline(plan, tuple(V(x, y, top) for x in (first, *stations, last)))
    for x, y in p.PIN_CENTERS:
        centerline(main, (V(x, SECTION_Y, -1.5), V(x, SECTION_Y, 6), V(x, SECTION_Y, 16.4)))
        centerline(plan, (V(x, y - 5, top), V(x, y, top), V(x, y + 5, top)))


def markings(doc, page, main, plan, assembly_bounds):
    top = p.STACK_THICKNESS
    checks = []

    def x_model(page_x, page_y):
        return V(page_x - PAGE_X + MID_X, SECTION_Y, page_y - MAIN_Y + CENTER_Z)

    def label_anchor(position, x, z, shelf_x=None):
        position_group(doc, page, main, V(x, SECTION_Y, z), x_model, position,
                       PAGE_X + x - MID_X - 4.5 if shelf_x is None else shelf_x,
                       257, spacing=7.6, shelf=9, dot=0.28)

    label_anchor((1,), 6, 9.5, 68)
    label_anchor((2,), 10, 2.5, 86)
    label_anchor((15,), p.PIN_CENTERS[0][0], 8.2, 119)
    for x, positions, z in zip(p.COLUMN_X, p.COLUMN_POSITIONS, (14, 11, 8, 7, 7, 7, 21, 14)):
        labels = (8, 13, 14) if positions[0] == 14 else positions
        shift = 6 if positions[0] == 5 else (3 if positions[0] == 12 else -5)
        anchor_x = x + 1.5 if positions[0] in (6, 7) else x
        label_anchor(labels, anchor_x, z, PAGE_X + x - MID_X + shift)

    requests = []

    def size(view, identifier, points, horizontal, x, y, value, fmt=None):
        tags = []
        for a, b in points:
            # Cosmetic vertices and native dimension references use opposite
            # vertical coordinates in the TechDraw projection.
            v = 2 * (MID_Y if view == plan else CENTER_Z) - b
            model = V(a, v, top) if view == plan else V(a, SECTION_Y, v)
            tag = view.makeCosmeticVertex3d(model)
            if tag is None:
                raise RuntimeError(f"Не создана опорная вершина {identifier}.")
            tags.append(tag)
        requests.append((view, identifier, tags, horizontal, x, y, value, fmt))

    main_z = MAIN_Y - CENTER_Z
    sheet_x = PAGE_X - MID_X
    for name, a, b, z, lift in (
        ("LeftPinOffset", 0, p.PIN_CENTERS[0][0], 0, -17),
        ("RightPinOffset", p.PIN_CENTERS[-1][0], p.PLATE_LENGTH, 0, -17),
        ("PinToScrew", p.PIN_CENTERS[0][0], p.COLUMN_X[0], top, 23),
        ("ColumnPitch", p.COLUMN_X[0], p.COLUMN_X[1], top, 13),
        ("ColumnSpan", p.COLUMN_X[0], p.COLUMN_X[-1], top, 23),
        ("BoltToPin", p.COLUMN_X[-1], p.PIN_CENTERS[-1][0], top, 23),
    ):
        stations = tuple((x, z + ROUND_HEAD_HEIGHT if x == p.COLUMN_X[0] else z)
                         for x in (a, b))
        size(main, name, stations, True, sheet_x + (a + b) / 2 - (1.5 if name == "ColumnSpan" else 0),
             main_z + z + lift, b - a,
             f"{len(p.COLUMN_X) - 1}×{p.COLUMN_PITCH:g}=%.0f" if name == "ColumnSpan" else None)
    for name, x0, a, b, x, fmt in (
        ("UpperThickness", 214, 6, 12, 339, "%.0f*"),
        ("LowerThickness", 214, 0, 6, 339, "%.0f*"),
        ("AssemblyHeight", 170, -10, 26, 357, "%.0f*"),
    ):
        first_x = 170 if name == "AssemblyHeight" else x0
        second_x = 152 if name == "AssemblyHeight" else x0
        size(main, name, ((first_x, a), (second_x, b)), False, x, main_z + (a + b) / 2, b - a, fmt)
    xmin, xmax = assembly_bounds.XMin, assembly_bounds.XMax
    size(plan, "AssemblyLength", ((xmin, 0), (xmax, 0)), True,
         sheet_x + (xmin + xmax) / 2, PLAN_Y - 47, assembly_bounds.XLength, "%.0f*")
    size(plan, "Width", ((0, 0), (0, 48)), False, 91, PLAN_Y, 48, "%.0f*")
    size(plan, "RowPitch", ((44, 12), (44, 36)), False, 143, PLAN_Y, 24)
    for x, label, diameter in zip(p.COLUMN_X, ("M4", "M4", "Ø4", "Ø4", "Ø4", "Ø4", "M6", "M6"),
                                  (4, 4, 4, 4, 4, 4, 6, 6)):
        if x == p.COLUMN_X[-1]:
            z = -8.5
        elif label.startswith("M"):
            # Extend the projected nominal cylinder from the lower face so
            # this witness line cannot overpaint the screw in the plate.
            z = 0
        else:
            z = 4
        y_page = main_z - (22 if x == p.COLUMN_X[-1] else 19 if label == "Ø4" else 16)
        mark = "М%.0f" if label.startswith("M") else "Ø%.0f*"
        size(main, f"FastenerDiameter{int(x)}", ((x - diameter / 2, z), (x + diameter / 2, z)),
             True, sheet_x + x + (5.4 if label == "Ø4" else 6.4), y_page, diameter, mark)
    size(main, "PinDiameter", ((17, 11), (23, 11)), True, sheet_x + 27,
         main_z + 20, p.D, "Ø%.0f*")
    pin_x = p.PIN_CENTERS[0][0]
    pin_tip_radius = p.D / 2 - PIN_ENTRY_CHAMFER * tan(radians(15))
    size(main, "LeftPinEngagement", ((pin_x - pin_tip_radius, PIN_LEFT_BOTTOM), (0, top)),
         False, sheet_x - 15, main_z + (top + PIN_LEFT_BOTTOM) / 2, PIN_LEFT_DEPTH, "%.1f")
    size(main, "BlindPinProjection", ((p.PLATE_LENGTH, top), (194, p.PIN_LENGTH + PIN_RIGHT_BOTTOM)), False, sheet_x + 207,
         main_z + 18, PIN_RIGHT_BOTTOM, "%.1f")
    slot_angle = radians(SCREW_SLOT_ANGLE)
    ux, uy = cos(slot_angle), sin(slot_angle)
    for x in p.COLUMN_X[:2]:
        y = p.ROW_Y[0]
        anchor_x, anchor_y = x - 2 * ux, y - 2 * uy
        half = SCREW_SLOT_WIDTH / 2
        points = ((anchor_x + half * uy, anchor_y - half * ux),
                  (anchor_x - half * uy, anchor_y + half * ux))
        size(plan, f"SlotWidth{int(x)}", points, "Distance", sheet_x + x + 10,
             PLAN_Y - 29, SCREW_SLOT_WIDTH, "%.2f*")
    for x, upper in ((98, False), (116, True), (134, True), (134, False)):
        z = top + (7 - p.FACTORY_RIVET_SEAT_DIAMETER) / 2 if upper else 0
        sign = 1 if upper else -1
        # The cone generatrices extrapolate to a virtual apex on the axis.
        points = ((x - 3.5, z), (x, z - sign * 3.5), (x + 3.5, z))
        size(main, f"RivetAngle{int(x)}{'Top' if upper else 'Bottom'}", points,
             "Angle3Pt", sheet_x + x + (4 if upper else -0.3), main_z + z + (6 if upper else -7), 90, "%.0f*" if upper else None)
    for view in (main, plan):
        view.refreshCosmeticVertexes()
    update(doc, page)
    references = {}
    for view in (main, plan):
        for index in range(len(view.getVisibleVertexes()) + len(view.CosmeticVertexes) + 32):
            ref = f"Vertex{index}"
            cosmetic = view.getCosmeticVertexBySelection(ref)
            if cosmetic is not None:
                references[cosmetic.Tag] = ref
    for view, identifier, tags, horizontal, x, y, value, fmt in requests:
        if any(tag not in references for tag in tags):
            raise RuntimeError(f"Не определена опорная вершина {identifier}.")
        kind = horizontal if isinstance(horizontal, str) else ("DistanceX" if horizontal else "DistanceY")
        item = dimension(doc, page, view, identifier, kind,
                         [references[tag] for tag in tags], x - view.X.Value, y - view.Y.Value, fmt)
        # Small angular inscriptions lie between the adjacent witness lines.
        item.ViewObject.Fontsize = 2.5 if identifier.endswith("Bottom") else 3.5
        checks.append((item, value))
    item = note(doc, page, ["Замыкающие потайные головки выполнить заподлицо.", "* Размеры для справок"], 154, 72)
    item.TextSize = 3.5
    variant = note(doc, page, [f"d = {p.D:g}", f"dв = {p.SCREW_D:g}", f"dз = {p.RIVET_D:g}"], 380, 272)
    variant.TextSize = 3.5
    update(doc, page)
    for item, expected in checks:
        if not isclose(item.getRawValue(), expected, abs_tol=0.001):
            raise RuntimeError(f"Размер {item.Name}: {item.getRawValue()} вместо {expected}.")


def axial_profile(doc, item, x, y, section_y, rotation=0):
    """Use one exact axial silhouette for a round fastener in the section."""
    shape = item.Shape.copy()
    if rotation:
        shape.rotate(V(x, y, 0), V(0, 0, 1), rotation)
    box = shape.BoundBox
    profile = shape.common(rectangle(box.XMin - 1, box.XMax + 1, y,
                                     box.ZMin - 1, box.ZMax + 1))
    if len(profile.Faces) != 1:
        raise RuntimeError(f"Не получен осевой профиль {item.Label}.")
    profile.translate(V(0, section_y - y, 0))
    result = feature(doc, item.Name + "SectionProjection", item.Label,
                     profile.extrude(V(0, 0.15, 0)).removeSplitter())
    result.Visibility = False
    return result


def assembly():
    doc = App.newDocument("Task11Assembly")
    plates, installed, mass = geometry(doc)
    page = sheet(doc, p.DOCUMENT_CODE + " СБ", p.TITLE, SCALE, "Сборочный чертёж", paper="A3", mass_kg=mass)
    page.addProperty("App::PropertyFloat", "DimensionTextScale", "Projection")
    page.DimensionTextScale = 1.0
    assembly_bounds = Part.makeCompound(
        [solid.Shape for solid in plates + [item for _, _, item in installed]]
    ).BoundBox
    for actual, nominal in zip(
        (assembly_bounds.XLength, assembly_bounds.YLength, assembly_bounds.ZLength),
        (p.PLATE_LENGTH, p.PLATE_WIDTH, p.ASSEMBLY_HEIGHT),
    ):
        if not isclose(actual, nominal, abs_tol=0.001):
            raise RuntimeError(f"Габарит {actual:g} мм вместо {nominal:g}.")
    sections, faces = plate_sections(doc, plates, installed)
    rear = []
    foreground = {}
    for x, y, item in installed:
        if y == p.ROW_Y[0]:
            continue
        if item.Position in (8, 13):
            radius = 3.5 if item.Position == 8 else 3.200001
            mask = unsectioned_ring_mask(item.Shape, x, y, radius)
            foreground.setdefault(x, []).append(mask)
            item = feature(doc, item.Name + "SectionProjection", item.Label, mask)
            item.Visibility = False
        elif item.Position in (6, 7, 9, 10, 11, 12, 14, 15):
            rotation = 90 - SCREW_SLOT_ANGLE if item.Position in (6, 7) else 0
            item = axial_profile(doc, item, x, y, SECTION_Y, rotation)
        rear.append(item)
    main = projection(doc, page, sections + rear, "MainSection", V(0, -1, 0), PAGE_X, MAIN_Y)
    main.Label = "Главный вид с местными разрезами"
    main.ViewObject.LineWidth = ASSEMBLY_OUTLINE
    main.addProperty("App::PropertyVectorList", "SuppressedSectionEdges", "Projection")
    rims = []
    for x, y, item in installed:
        position = item.Position
        if y == p.ROW_Y[0] or position not in (5, 6, 7, 14, 15):
            continue
        box = item.Shape.BoundBox
        diameter = p.SCREW_D if position in (6, 7) else p.D
        if position == 15:
            stations = (box.ZMax - pin_crown_height(), box.ZMin + PIN_ENTRY_CHAMFER)
        elif position in (6, 7):
            stations = (box.ZMin + SCREW_TIP_CHAMFER,)
        elif position == 14:
            stations = (box.ZMin + 1, box.ZMax - 1)
        else:
            stations = (box.ZMin + 1,)
        rims.extend(V(x + offset - MID_X, z - CENTER_Z, 0)
                    for z in stations for offset in (-diameter / 2, diameter / 2))
    main.SuppressedSectionEdges = rims
    plan_sources = list(plates)
    for x, y, item in installed:
        if item.Position == 14:
            end = feature(doc, item.Name + "EndProjection", item.Label,
                          external_thread_end(item.Shape, p.D, 1, x, y))
            end.Visibility = False
            plan_sources.append(end)
        elif item.Position == 8 and x == p.COLUMN_X[-2]:
            bounds = item.Shape.BoundBox
            opaque = unsectioned_ring_mask(item.Shape, x, y, 3.5)
            bore = Part.makeCylinder(p.D / 2, bounds.ZLength, V(x, y, bounds.ZMin))
            end = feature(doc, item.Name + "EndProjection", item.Label,
                          opaque.cut(bore).removeSplitter())
            end.Visibility = False
            plan_sources.append(end)
        else:
            plan_sources.append(item)
    plan = projection(doc, page, plan_sources, "Plan", V(0, 0, 1), PAGE_X, PLAN_Y)
    plan.Label = "Вид сверху"
    plan.ViewObject.LineWidth = ASSEMBLY_OUTLINE
    for obj in plates + sections + [item for _, _, item in installed]:
        obj.Visibility = False
    update(doc, page)
    if main.X != plan.X or main.Scale != plan.Scale:
        raise RuntimeError("Нарушена проекционная связь.")
    hatch(main, faces)
    threads_and_axes(main, plan, foreground)
    markings(doc, page, main, plan, assembly_bounds)
    return doc, page, "11-assembly-A3"
