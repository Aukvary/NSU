# -*- coding: utf-8 -*-
"""Generate the editable A4 landscape album cover in FreeCAD TechDraw.

Run in FreeCAD's Python console with:
  import runpy; runpy.run_path('/absolute/path/generate_title_page.py')
The text parameters below are intentionally kept together for easy editing.
"""
from pathlib import Path
import os

import FreeCAD as App
import FreeCADGui as Gui


# User parameters
STUDENT_NAME = "Долгих А.А."
GROUP = "25945"
TEACHER_NAME = "Гавриченко Н.Е."
SPECIALTY_CODE = "09.03.03"
COURSE_NAME = "Компьютерная инженерная графика"
YEAR = "2026"
MINISTRY = "Министерство науки и высшего образования Российской Федерации"
UNIVERSITY = "Новосибирский государственный университет"

ROOT = Path(__file__).resolve().parent
SVG_PATH = ROOT / "01.svg"
FCSTD_PATH = ROOT / "01.FCStd"
PNG_PATH = ROOT / "01.png"
PDF_PATH = ROOT / "01.pdf"
ALBUM_PNG_PATH = ROOT / "album_png" / "01.png"
BLUE = "#0078C8"
BLACK = "#000000"
FONT = "GOST Type BU"
SVG_NS = "http://www.w3.org/2000/svg"
FC_NS = "https://www.freecad.org/wiki/index.php?title=Svg_Namespace"


def incline(y):
    # 75 degrees to the horizontal: shear the glyphs 15 degrees from vertical
    # while keeping each text baseline at its specified X coordinate.
    return f'transform="translate({0.2679491924 * y:.6f} 0) skewX(-15)"'


def build_svg():
    # A4 landscape, SVG coordinates are physical millimetres. Text baselines
    # follow the supplied cover reference; left register reproduces its four
    # narrow vertical ESKD fields.
    rail = []
    for x in (6, 10, 15, 20):
        rail.append(f'<path d="M{x} 105V190"/>')
    for y in (105, 120, 135, 150, 165, 190):
        rail.append(f'<path d="M6 {y}H20"/>')
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="{SVG_NS}" xmlns:freecad="{FC_NS}" width="297mm" height="210mm" viewBox="0 0 297 210">
 <rect x="0" y="0" width="297" height="210" fill="#FFFFFF"/>
 <g id="frame" fill="none" stroke="{BLUE}" stroke-width="0.25">
  <path d="M20 5H292V205H20Z"/>
  {''.join(rail)}
 </g>
 <g font-family="{FONT}" font-size="5" fill="{BLACK}" text-anchor="middle">
  <text id="ministry" x="148.5" y="17" {incline(17)} freecad:editable="Ministry">{MINISTRY}</text>
  <text id="university" x="148.5" y="23" {incline(23)} freecad:editable="University">{UNIVERSITY}</text>
 </g>
 <g font-family="{FONT}" fill="{BLACK}">
  <text id="specialty" x="280" y="58" {incline(58)} font-size="8" text-anchor="end" freecad:editable="Specialty">Специальность {SPECIALTY_CODE}</text>
  <text id="title" x="153" y="99" {incline(99)} font-size="18" text-anchor="middle" freecad:editable="Title">АЛЬБОМ ЧЕРТЕЖЕЙ</text>
  <text id="course" x="153" y="112" {incline(112)} font-size="8" text-anchor="middle" freecad:editable="Course">по курсу «{COURSE_NAME}»</text>
  <text id="student" x="36" y="134" {incline(134)} font-size="6" text-anchor="start" freecad:editable="Student">Выполнил студент группы {GROUP} {STUDENT_NAME}</text>
  <text id="teacher" x="36" y="149" {incline(149)} font-size="6" text-anchor="start" freecad:editable="Teacher">Преподаватель: {TEACHER_NAME}</text>
  <text id="cityyear" x="153" y="193" {incline(193)} font-size="6" text-anchor="middle" freecad:editable="CityYear">г. Новосибирск – {YEAR} г.</text>
 </g>
 <g font-family="{FONT}" font-size="1.8" fill="{BLACK}" text-anchor="middle">
  <text x="8" y="117.5" transform="rotate(-90 8 117.5)">Подп. и дата</text>
  <text x="8" y="132.5" transform="rotate(-90 8 132.5)">Инв. № дубл.</text>
  <text x="8" y="147.5" transform="rotate(-90 8 147.5)">Взам. инв. №</text>
  <text x="8" y="177.5" transform="rotate(-90 8 177.5)">Инв. № подл.</text>
 </g>
</svg>'''


def main():
    # Confirm the requested drafting typeface is present before producing a file.
    import subprocess
    fonts = subprocess.run(["fc-list"], check=True, capture_output=True, text=True).stdout
    if "/usr/share/fonts/truetype/gost/GOST_BU.ttf" not in fonts:
        raise RuntimeError("GOST Type BU font is unavailable; install GOST_BU.ttf")
    SVG_PATH.write_text(build_svg(), encoding="utf-8")

    doc = App.newDocument("AlbumTitlePage")
    doc.Label = "Титульный лист альбома чертежей"
    page = doc.addObject("TechDraw::DrawPage", "Page")
    page.Label = "Титульный лист — А4, альбомный"
    template = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    template.Template = str(SVG_PATH)
    page.Template = template
    fields = {
        "Ministry": MINISTRY,
        "University": UNIVERSITY,
        "Specialty": f"Специальность {SPECIALTY_CODE}",
        "Title": "АЛЬБОМ ЧЕРТЕЖЕЙ",
        "Course": f"по курсу «{COURSE_NAME}»",
        "Student": f"Выполнил студент группы {GROUP} {STUDENT_NAME}",
        "Teacher": f"Преподаватель: {TEACHER_NAME}",
        "CityYear": f"г. Новосибирск – {YEAR} г.",
    }
    for key, value in fields.items():
        template.setEditFieldContent(key, value)
    doc.recompute()
    Gui.activeDocument().activeView().viewTop()
    Gui.activeDocument().activeView().fitAll()
    Gui.updateGui()
    doc.recompute()
    # Keep the SVG as the editable template source. TechDraw's page SVG exporter
    # exports drawing views, but omits template artwork on some FreeCAD builds.
    doc.saveAs(str(FCSTD_PATH))
    for executable, args in (
        ("rsvg-convert", ["--format=pdf", "--output=" + str(PDF_PATH), str(SVG_PATH)]),
        ("rsvg-convert", ["--background-color=white", "--dpi-x=600", "--dpi-y=600", "--output=" + str(PNG_PATH), str(SVG_PATH)]),
    ):
        subprocess.run([executable] + args, check=True)
    ALBUM_PNG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ALBUM_PNG_PATH.write_bytes(PNG_PATH.read_bytes())
    print("Created", FCSTD_PATH, SVG_PATH, PDF_PATH, PNG_PATH, ALBUM_PNG_PATH)


if __name__ in ("__main__", "<run_path>"):
    main()
