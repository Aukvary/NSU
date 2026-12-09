"""Reusable A3 specification grid and one-line standard designations."""

from pathlib import Path
from xml.etree import ElementTree as ET

from drawing_cells import TextCell, place_cell_text
from drawing_lettering import FONT

SVG = "http://www.w3.org/2000/svg"
EDITABLE = "http://www.freecadweb.org/wiki/index.php?title=Svg_Namespace"


def write_specification_template(destination, rows, *, section_rows, standard_rows,
                                 columns=(230, 236, 242, 250, 319, 383, 393, 415),
                                 top=126, header=14, bottom=237, source=None, text_margin=0.45):
    """Add an editable specification table to a sheet template."""
    ET.register_namespace("", SVG)
    ET.register_namespace("freecad", EDITABLE)
    original = source or Path(__file__).parent / "templates" / "ESKD_A3.svg"
    root = ET.parse(original).getroot()
    step = (bottom - top - header) / len(rows)
    border = (
        f"M{columns[0]} {top}H{columns[-1]}V{bottom}H{columns[0]}Z "
        + " ".join(f"M{x} {top}V{bottom}" for x in columns[1:-1])
        + f" M{columns[0]} {top + header}H{columns[-1]}"
    )
    ruled = " ".join(f"M{columns[0]} {top + header + row * step:.3f}H{columns[-1]}"
                     for row in range(1, len(rows)))
    for path, weight in ((border, 0.5), (ruled, 0.25)):
        ET.SubElement(root, f"{{{SVG}}}path", d=path, stroke="#111", fill="none",
                      attrib={"stroke-width": str(weight)})
    group = ET.SubElement(root, f"{{{SVG}}}g", attrib={
        "fill": "#111", "font-family": FONT,
    })

    def text(content, key=None):
        attrs = {f"{{{EDITABLE}}}editable": key} if key else {}
        element = ET.SubElement(group, f"{{{SVG}}}text", attrs)
        ET.SubElement(element, f"{{{SVG}}}tspan").text = content
        return element, content

    vertical_headers, horizontal_headers, headings = [], [], []
    for idx, label in enumerate(("Формат", "Зона", "Поз.", "Обозначение", "Наименование", "Кол.")):
        box = (columns[idx], top, columns[idx + 1], top + header)
        if idx in (0, 1, 2, 5):
            vertical_headers.append(TextCell(box, (text(label),), turn=-90))
        else:
            horizontal_headers.append(TextCell(box, (text(label),)))
    place_cell_text(vertical_headers)
    place_cell_text(horizontal_headers, limits=(5,))
    place_cell_text([TextCell((columns[6], top, columns[7], top + header),
                              (text("Приме-"), text("чание")))], limits=(5, 5))

    labels, identifiers, formats, standards = [], [], [], []
    for row, fields in enumerate(rows):
        y = top + header + row * step
        for col, value in enumerate(fields):
            if not value:
                continue
            left, right = columns[col:col + 2]
            box = (left, y, right, y + step)
            key = f"Spec{row}_{col}"
            if row in section_rows:
                headings.append(TextCell(box, (text(value),)))
            elif row in standard_rows and col == 4:
                standards.append(TextCell(box, (text(value, key),), "start"))
            elif col == 0:
                formats.append(TextCell(box, (text(value, key),)))
            elif col == 4:
                labels.append(TextCell(box, (text(value, key),), "start"))
            else:
                alignment = "middle" if col in (0, 1, 2, 5, 6) else "start"
                identifiers.append(TextCell(box, (text(value, key),), alignment))
    place_cell_text(identifiers)
    place_cell_text(formats)
    place_cell_text(labels)
    place_cell_text(standards, margin_x=text_margin, min_width_scale=0.92)
    for ((x1, _, x2, y2),) in place_cell_text(headings, margin_y=0.65):
        yy = y2 + 0.26
        ET.SubElement(group, f"{{{SVG}}}path", d=f"M{x1:.6f} {yy:.6f}H{x2:.6f}",
                      stroke="#111", attrib={"stroke-width": "0.25"})
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)
