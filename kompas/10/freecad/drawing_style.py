"""Common TechDraw sheets, views, dimension styles and color schemes."""
import os
import re
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import FreeCAD as App
import FreeCADGui as Gui
import TechDrawGui
from PySide import QtCore, QtGui
from drawing_cells import TextCell, place_cell_text
from drawing_lettering import (
    DIMENSION_MARKER, DIMENSION_TEXT_SCALE, FONT, FONT_FILE, outline_lettering, prepare_lettering,
)
from project_config import AUTHOR, ORGANIZATION, REVIEWER, drawing_date

V = App.Vector
OUTLINE = 0.6
THIN = 0.25
SOLID = 1
CHAIN = 4
SECTION_EXPORT_INKS = {"hatch": "#020405", "thread": "#030506"}
PROJECTED_PLAN_LIFT_MM = 18
SCHEMES = {
    "kompas": {
        "contour": "#0078C8", "hidden": "#0078C8", "frame": "#0078C8",
        "axis": "#B5A06A", "dimension": "#303030", "hatch": "#303030",
        "text": "#202020", "template_text": "#202020", "background": "#FFFFFF",
    },
    "monochrome": {
        "contour": "#212529", "hidden": "#212529", "frame": "#111111",
        "axis": "#000000", "dimension": "#212529", "hatch": "#000000",
        "text": "#212529", "template_text": "#111111", "background": "#FFFFFF",
    },
}
SCHEME = os.environ.get("KOMPAS_SCHEME", "kompas")
COLORS = SCHEMES[SCHEME]
SVG = "{http://www.w3.org/2000/svg}"


def color(role):
    value = COLORS[role].lstrip("#")
    return tuple(int(value[index:index + 2], 16) / 255 for index in (0, 2, 4)) + (1.0,)


def register_font():
    font_id = QtGui.QFontDatabase.addApplicationFont(str(FONT_FILE))
    if FONT not in QtGui.QFontDatabase.applicationFontFamilies(font_id):
        raise RuntimeError(f"Не удалось загрузить {FONT} из {FONT_FILE}.")


def configure_colors():
    preferences = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Colors")
    for key, role in (("NormalColor", "contour"), ("HiddenColor", "hidden")):
        preferences.SetUnsigned(key, int(COLORS[role][1:] + "FF", 16))


def svg_tree(path):
    for _, (prefix, namespace) in ET.iterparse(path, events=("start-ns",)):
        ET.register_namespace(prefix, namespace)
    ET.register_namespace("", SVG[1:-1])
    return ET.parse(path)


def position_template_cells(root, fields):
    groups = defaultdict(list)
    for element in root.iter(SVG + "text"):
        if "data-cell" not in element.attrib:
            continue
        box = tuple(map(float, element.attrib.pop("data-cell").split()))
        role = element.attrib.pop("data-role")
        align = element.attrib.pop("data-align")
        turn = int(element.attrib.pop("data-turn"))
        key = next((value for name, value in element.attrib.items() if name.endswith("}editable")), None)
        value = fields.get(key, "".join(element.itertext()).strip())
        if key == "Subtitle" and not value:
            continue
        if key == "Title" and fields["Subtitle"]:
            box = (*box[:3], (box[1] + box[3]) / 2)
        groups[role].append(TextCell(box, ((element, value),), align, turn))
    options = {
        "drawing-title": {"limits": (7,)},
        "footer": {"limits": (2.5,)},
        "designation": {"limits": (7,)},
        "reverse-designation": {"limits": (7,)},
        "date": {"margin_x": 0.25},
        # The lower local margin faces the thinner inner rule after rotation.
        "side-register": {"margin_y": (0.30, 0.15), "max_fill": 0.91},
    }
    for role, cells in groups.items():
        place_cell_text(cells, **options.get(role, {}))


def load_template(template, source, fields):
    tree = svg_tree(source)
    root = tree.getroot()
    for element in root.iter():
        if element.get("stroke") not in (None, "none"):
            element.set("stroke", COLORS["frame"])
        if element.get("fill") not in (None, "none"):
            element.set("fill", COLORS["template_text"])
    position_template_cells(root, fields)
    prepare_lettering(root, 1)
    paper_background(root)
    with TemporaryDirectory() as directory:
        path = Path(directory) / source.name
        tree.write(path, encoding="utf-8", xml_declaration=True)
        template.Template = str(path)


def paper_background(root):
    x, y, width, height = root.attrib["viewBox"].split()
    root.insert(0, ET.Element(SVG + "rect", {
        "id": "paper-background", "x": x, "y": y, "width": width, "height": height,
        "fill": COLORS["background"],
    }))


def deduplicate_outline_intervals(edges):
    """Unite partially coincident straight outlines before stitching joints."""
    spans = []
    for group, path, (a, b) in edges:
        start, end = sorted((a, b))
        length = ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5
        if length > 1e-6:
            spans.append((start, end, group, path))
    spans.sort(key=lambda span: span[:2])
    merged = []
    for a, b, group, path in spans:
        for index, (first_group, first_path, (c, d)) in enumerate(merged):
            dx, dy = d[0] - c[0], d[1] - c[1]
            norm = (dx * dx + dy * dy) ** 0.5
            ac, bc = ((point[0] - c[0], point[1] - c[1]) for point in (a, b))
            if abs(dx * ac[1] - dy * ac[0]) > 1e-5 * norm or abs(dx * bc[1] - dy * bc[0]) > 1e-5 * norm:
                continue
            start = (dx * ac[0] + dy * ac[1]) / norm
            if start >= norm - 1e-5 or start < -1e-5:
                continue
            # Reuse CAD endpoints, including for the longer interval.
            end = max(b, d)
            first_path.set("d", f"M{c[0]:.10g},{c[1]:.10g} L{end[0]:.10g},{end[1]:.10g}")
            group.remove(path)
            merged[index] = (first_group, first_path, (c, end))
            break
        else:
            merged.append((group, path, (a, b)))
    return merged


def section_path_command(start, segments, closed=False):
    def coordinate(point):
        return f"{point[0]:.10g},{point[1]:.10g}"

    return "M" + coordinate(start) + "".join(
        (" C" if len(points) == 3 else " L") + " ".join(map(coordinate, points))
        for points in segments
    ) + (" Z" if closed else "")


def join_section_outlines(edges, curves=()):
    """Stitch CAD endpoints into shared bevel joins, including curved rims."""
    primitives = [(group, path, a, ((b,),)) for group, path, (a, b) in edges] + list(curves)
    incident = defaultdict(list)
    for index, (_, _, start, segments) in enumerate(primitives):
        incident[start].append(index)
        incident[segments[-1][-1]].append(index)
    used = set()
    for index, (_, first_path, start, segments) in enumerate(primitives):
        if index in used:
            continue
        chain = list(segments)
        used.add(index)
        for prepend in (False, True):
            endpoint = start if prepend else chain[-1][-1]
            while len(incident[endpoint]) == 2:
                candidate = next((i for i in incident[endpoint] if i not in used), None)
                if candidate is None:
                    break
                group, path, first, commands = primitives[candidate]
                last = commands[-1][-1]
                used.add(candidate)
                group.remove(path)
                reverse = (first == endpoint) if prepend else (last == endpoint)
                if reverse:
                    begins = (first,) + tuple(points[-1] for points in commands[:-1])
                    commands = tuple(tuple(reversed(points[:-1])) + (begin,)
                                     for begin, points in reversed(tuple(zip(begins, commands))))
                    first, last = last, first
                if prepend:
                    chain[:0] = commands
                    start = endpoint = first
                else:
                    chain.extend(commands)
                    endpoint = last
        first_path.set("d", section_path_command(start, chain, chain[-1][-1] == start))


def section_material_path(view, regions):
    """Project closed CAD faces into the local SVG coordinate system."""
    bounds = [source.Shape.BoundBox for source in view.Source]
    cx = (min(box.XMin for box in bounds) + max(box.XMax for box in bounds)) / 2
    cz = (min(box.ZMin for box in bounds) + max(box.ZMax for box in bounds)) / 2
    factor = view.Scale * 10
    paths = []
    for region in regions:
        for face in region.Faces:
            for wire in face.Wires:
                points = wire.discretize(Deflection=THIN / (16 * view.Scale))
                paths.append("M" + " L".join(f"{(p.x - cx) * factor:.10g},{(cz - p.z) * factor:.10g}"
                                            for p in points) + " Z")
    return " ".join(paths)


def configure_section_layers(view):
    view.addProperty("App::PropertyStringList", "HatchStrokeTags", "Projection")
    view.addProperty("App::PropertyStringList", "ThreadStrokeTags", "Projection")
    view.addProperty("App::PropertyString", "HatchMaterialPath", "Projection")


def finish_section_strokes(root, section):
    """Use flush endpoints and suppress duplicate straight section strokes."""
    outline_width = section.ViewObject.LineWidth * 10
    page_height = float(root.get("viewBox").split()[-1])
    origin = (section.X.Value * 10, page_height - section.Y.Value * 10)
    number = r"[-+\d.eE]+"
    segment = re.compile(rf"M({number}),({number}) L({number}),({number}) *")
    drawing = next((node for node in root.iter() if node.get("id") == "DrawingContent"), None)
    if drawing is None:
        return
    seen = set()
    outlines = []
    curves = []
    curved = re.compile(rf"M({number}),({number}) ((?:C?{number},{number} +)+)")
    layers = {"hatch": [], "thread": [], "outline": []}
    material_path = getattr(section, "HatchMaterialPath", "")
    for group in drawing.findall(SVG + "g"):
        transform = group.get("transform", "")
        if not transform.startswith("matrix(1,0,0,1,"):
            continue
        x, y = map(float, transform[len("matrix(1,0,0,1,"):-1].split(","))
        if abs(x - origin[0]) > 1e-4 or abs(y - origin[1]) > 1e-4:
            continue
        ink = group.get("stroke", "").lower()
        role = next((name for name, marker in SECTION_EXPORT_INKS.items() if marker == ink), None)
        if ink == COLORS["contour"].lower() and float(group.get("stroke-width", "0")) == outline_width:
            role = "outline"
        if role is not None and material_path:
            layers[role].append(group)
        if role is None and ink not in (COLORS["contour"].lower(), "#000000", COLORS["hatch"].lower()):
            continue
        for path in group.findall(SVG + "path"):
            match = segment.fullmatch(path.get("d", ""))
            if match is None:
                if role == "outline" and getattr(section, "SuppressedSectionEdges", ()):
                    parsed = curved.fullmatch(path.get("d", ""))
                    if parsed and "C" in parsed[3]:
                        coords = [(round(float(x), 5), round(float(y), 5))
                                  for x, y in re.findall(rf"({number}),({number})", parsed[3])]
                        if coords and len(coords) % 3 == 0:
                            start = tuple(round(float(value), 5) for value in parsed.groups()[:2])
                            commands = tuple(tuple(coords[i:i + 3]) for i in range(0, len(coords), 3))
                            path.set("stroke-linecap", "butt")
                            path.set("stroke-linejoin", "bevel")
                            begins = (start,) + tuple(points[-1] for points in commands[:-1])
                            reverse = tuple(tuple(reversed(points[:-1])) + (begin,)
                                            for begin, points in reversed(tuple(zip(begins, commands))))
                            signature = min((start, commands), (commands[-1][-1], reverse))
                            key = (ink, group.get("stroke-width"), signature)
                            if key in seen:
                                group.remove(path)
                            else:
                                seen.add(key)
                                curves.append((group, path, start, commands))
                continue
            x1, y1, x2, y2 = (round(float(value), 5) for value in match.groups())
            key = (group.get("stroke"), group.get("stroke-width"),
                   tuple(sorted(((x1, y1), (x2, y2)))))
            if key in seen:
                group.remove(path)
            else:
                seen.add(key)
                path.set("stroke-linecap", "butt")
                path.set("stroke-linejoin", "bevel")
                if (getattr(section, "SuppressedSectionEdges", ()) and
                        group.get("stroke", "").lower() == COLORS["contour"].lower()
                        and float(group.get("stroke-width", "0")) == outline_width):
                    outlines.append((group, path, ((x1, y1), (x2, y2))))
    join_section_outlines(deduplicate_outline_intervals(outlines), curves)
    if material_path:
        clip_id = "SectionHatchMaterial"
        ordered = []
        for role, groups in layers.items():
            for group in groups:
                if role == "hatch":
                    group.set("stroke", COLORS["hatch"])
                    group.set("clip-path", f"url(#{clip_id})")
                elif role == "thread":
                    group.set("stroke", "#000000")
                drawing.remove(group)
                ordered.append(group)
        for group in reversed(ordered):
            drawing.insert(0, group)
        defs = ET.SubElement(root, SVG + "defs")
        clip = ET.SubElement(defs, SVG + "clipPath", {"id": clip_id, "clipPathUnits": "userSpaceOnUse"})
        ET.SubElement(clip, SVG + "path", {"d": material_path, "clip-rule": "evenodd"})


def finish_svg(path, section=None, dimension_text_scale=DIMENSION_TEXT_SCALE):
    tree = svg_tree(path)
    root = tree.getroot()
    if not any(element.get("id") == "paper-background" for element in root.iter()):
        paper_background(root)
    if section is not None:
        finish_section_strokes(root, section)
    prepare_lettering(root, 10, dimension_text_scale)
    for element in root.iter():
        for attribute in ("fill", "stroke"):
            if element.get(attribute, "").lower() == DIMENSION_MARKER:
                element.set(attribute, COLORS["dimension"])
    if SCHEME == "kompas":
        for element in root.iter(SVG + "text"):
            # Native dimensions use one color for strokes and text.
            element.set("fill", COLORS["text"])
    tree.write(path, encoding="utf-8", xml_declaration=True)
    outline_lettering(root)
    tree.write(path.with_name(f"{path.stem}-outlines.svg"), encoding="utf-8", xml_declaration=True)


def sheet(doc, designation, title, scale, subtitle="", paper="A4", template_path=None, *,
          developed_on=None, material="", mass_kg=None):
    configure_colors()
    QtCore.QLocale.setDefault(QtCore.QLocale(QtCore.QLocale.Language.Russian))
    doc.Label = f"{designation} — {title}"
    page = doc.addObject("TechDraw::DrawPage", "Page")
    page.Label = f"{title} — {paper}"
    template = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    stamp_date = drawing_date(developed_on)
    fields = {
        "Designation": designation, "DesignationRotated": designation,
        "Title": title, "Subtitle": subtitle, "Organization": ORGANIZATION,
        "Author": AUTHOR, "Reviewer": REVIEWER, "Material": material,
        "Mass": "" if mass_kg is None else f"{mass_kg:.3g}".replace(".", ","),
        "Date": stamp_date, "ReviewerDate": stamp_date,
        "Scale": f"{scale:g}:1".replace(".", ","), "Sheet": "1", "Sheets": "1",
    }
    load_template(template, template_path or Path(__file__).parent / "templates" / f"ESKD_{paper}.svg", fields)
    page.Template = template
    page.Scale = scale
    for key, value in fields.items():
        template.setEditFieldContent(key, value)
    return page


def projection(doc, page, part, name, direction, x, y, x_axis=V(1, 0, 0), hidden=False):
    view = doc.addObject("TechDraw::DrawViewPart", name)
    view.Source = part if isinstance(part, list) else [part]
    view.Direction = direction
    view.XDirection = x_axis
    page.addView(view)
    view.X, view.Y = x, y
    view.LockPosition = True
    view.HardHidden = hidden
    style = view.ViewObject
    style.LineWidth = OUTLINE
    style.HiddenWidth = THIN
    style.ExtraWidth = THIN
    style.FaceTransparency = 100
    return view


def dimension(doc, page, view, name, kind, refs, x, y, fmt=None):
    item = doc.addObject("TechDraw::DrawViewDimension", name)
    item.Type = kind
    item.References2D = [(view, tuple(refs))]
    page.addView(item)
    item.X, item.Y = x, y
    if fmt:
        item.FormatSpec = fmt
    style = item.ViewObject
    style.Font = FONT
    style.Fontsize = 3.5 * DIMENSION_TEXT_SCALE
    style.LineWidth = THIN
    style.Color = color("dimension")
    return item


def line(view, start, end, style=CHAIN, weight=THIN, role=None):
    role = role or ("axis" if style == CHAIN else "contour")
    tag = view.makeCosmeticLine3D(start, end, style, weight, cosmetic_ink(role))
    if not tag:
        raise RuntimeError(f"Не удалось построить линию на виде {view.Name}")
    if style == CHAIN:
        edges = view.CosmeticEdges
        for edge in edges:
            if edge.Tag == tag:
                edge.Format = {**edge.Format, "lineNumber": CHAIN}
                break
        view.CosmeticEdges = edges
        view.refreshCosmeticEdges()
    return tag


def centerline(view, stations):
    """Draw a thin chain line with long strokes through given intersections.

    FreeCAD's default ISO export renders the dot as a second dash. Drawing
    the marks as TechDraw cosmetic segments preserves the paper pattern in
    FCStd and in both exports.
    """
    scale = view.Scale
    origin = stations[0]
    axis = stations[-1] - origin
    axis.normalize()
    positions = [((station - origin).dot(axis)) * scale for station in stations]
    gap, dot = 4.0, 0.12
    strokes = []
    for first, last in zip(positions, positions[1:]):
        length = last - first
        spaces = max(0, int((length + 1) / 11))
        dash = (length - spaces * gap) / (spaces + 1)
        for index in range(spaces + 1):
            start = first + index * (dash + gap)
            end = start + dash
            if strokes and abs(strokes[-1][1] - start) < 1e-8:
                strokes[-1] = (strokes[-1][0], end)
            else:
                strokes.append((start, end))
            if index < spaces:
                midpoint = end + gap / 2
                strokes.append((midpoint - dot / 2, midpoint + dot / 2))
    for start, end in strokes:
        line(view, origin + axis * (start / scale), origin + axis * (end / scale), SOLID, role="axis")


def cosmetic_ink(role):
    return color(role) if SCHEME == "kompas" else color("axis")


def arc(view, center, radius, start=25, end=295):
    if not view.makeCosmeticCircleArc3d(center, radius, start, end, SOLID, THIN, cosmetic_ink("contour")):
        raise RuntimeError(f"Не удалось построить дугу на виде {view.Name}")


def note(doc, page, lines, x=112, y=104):
    annotation = doc.addObject("TechDraw::DrawViewAnnotation", "Notes")
    annotation.Text = lines
    annotation.Font = FONT
    annotation.TextStyle = "Normal"
    annotation.TextSize = 3.5
    annotation.TextColor = color("text")
    page.addView(annotation)
    annotation.X, annotation.Y = x, y
    return annotation


def update(doc, page):
    doc.recompute()
    Gui.activeDocument().getObject(page.Name).show()
    Gui.updateGui()
    views = [view for view in page.Views if hasattr(view, "getVisibleEdges")]
    for _ in range(120):
        if all(view.getVisibleEdges() for view in views):
            break
        loop = QtCore.QEventLoop()
        QtCore.QTimer.singleShot(20, loop.quit)
        loop.exec()
    else:
        raise RuntimeError("TechDraw не завершил построение проекций.")
    doc.recompute()


def section_edge_visible(view, index):
    """Match native construction rims to exact projected model coordinates."""
    points = getattr(view, "SuppressedSectionEdges", ())
    if not points:
        return True
    edge = view.getEdgeByIndex(index)
    if len(edge.Vertexes) != 2 or abs(edge.Length - (edge.Vertexes[1].Point - edge.Vertexes[0].Point).Length) > 1e-6:
        return True
    for start, end in zip(points[::2], points[1::2]):
        if all(abs(vertex.Point.y - start.y) < 1e-6
               and start.x - 1e-6 <= vertex.Point.x <= end.x + 1e-6
               for vertex in edge.Vertexes):
            return False
    return True


def section_duplicate_edges(view, count):
    """Suppress native straight edges contained in another visible outline."""
    if not getattr(view, "SuppressedSectionEdges", ()):
        return set()
    edges = []
    for index in range(count):
        if not section_edge_visible(view, index):
            continue
        shape = view.getEdgeByIndex(index)
        if len(shape.Vertexes) != 2:
            continue
        start, end = [vertex.Point for vertex in shape.Vertexes]
        delta = end - start
        length = delta.Length
        if length > 1e-6 and abs(shape.Length - length) < 1e-6:
            edges.append((index, start, end, length))
    covered = set()
    for index, start, end, length in edges:
        for other, origin, tip, extent in edges:
            if extent < length - 1e-6 or (abs(extent - length) < 1e-6 and other >= index):
                continue
            axis = (tip - origin) / extent
            displacements = (start - origin, end - origin)
            if all(vector.cross(axis).Length < 1e-6 and
                   -1e-6 <= vector.dot(axis) <= extent + 1e-6 for vector in displacements):
                covered.add(index)
                break
    return covered


def store_projection_colors(page):
    # TechDraw numbers native visible edges, native hidden edges, then cosmetic edges.
    for view in page.Views:
        if not hasattr(view, "getVisibleEdges"):
            continue
        visible = len(view.getVisibleEdges()) - len(view.CosmeticEdges)
        covered = section_duplicate_edges(view, visible)
        for index in range(visible):
            view.formatGeometricEdge(index, SOLID, view.ViewObject.LineWidth, color("contour"),
                                     int(index not in covered and section_edge_visible(view, index)))
        for index in range(visible, visible + len(view.getHiddenEdges())):
            view.formatGeometricEdge(index, 2, view.ViewObject.HiddenWidth, color("hidden"), 1)
        view.requestPaint()


def export(doc, page, output, basename):
    update(doc, page)
    store_projection_colors(page)
    update(doc, page)
    svg_path = output / f"{basename}.svg"
    # TechDraw emits no role attribute for dimension text; a temporary ink marks it.
    styles = [view.ViewObject for view in page.Views if view.TypeId == "TechDraw::DrawViewDimension"]
    original = [style.Color for style in styles]
    marker = tuple(int(DIMENSION_MARKER[index:index + 2], 16) / 255 for index in (1, 3, 5)) + (1.0,)
    section = doc.getObject("MainSection")
    section_formats = {}
    if section is not None and hasattr(section, "HatchStrokeTags"):
        tags = {tag: role for role, values in (("hatch", section.HatchStrokeTags),
                                               ("thread", section.ThreadStrokeTags)) for tag in values}
        edges = section.CosmeticEdges
        for edge in edges:
            if edge.Tag in tags:
                section_formats[edge.Tag] = edge.Format
                value = SECTION_EXPORT_INKS[tags[edge.Tag]]
                rgb = tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))
                edge.Format = {**edge.Format, "color": (*rgb, 1.0)}
        section.CosmeticEdges = edges
        section.refreshCosmeticEdges()
    try:
        for style in styles:
            style.Color = marker
        Gui.updateGui()
        TechDrawGui.exportPageAsSvg(page, str(svg_path))
    finally:
        for style, ink in zip(styles, original):
            style.Color = ink
        if section_formats:
            edges = section.CosmeticEdges
            for edge in edges:
                if edge.Tag in section_formats:
                    edge.Format = section_formats[edge.Tag]
            section.CosmeticEdges = edges
            section.refreshCosmeticEdges()
    finish_svg(svg_path, section, getattr(page, "DimensionTextScale", DIMENSION_TEXT_SCALE))
    doc.saveAs(str(output / f"{basename}.FCStd"))
    App.closeDocument(doc.Name)
