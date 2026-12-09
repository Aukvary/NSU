"""Render assembly joint crops at ten times the 300 dpi sheet scale."""

import argparse
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import task11_parameters as p

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", "http://www.inkscape.org/namespaces/inkscape")


def fragments(output, dpi=3000):
    # The A3 page has 10 SVG units per mm; project model X onto the section.
    from_sheet_left = 217.5 - p.PLATE_LENGTH / 2
    extents = [
        ("pin-left", p.PIN_CENTERS[0][0], 38, 13, 77, 41),
        ("pin-right", p.PIN_CENTERS[1][0], 12, 16, 77, 41),
    ]
    joints = ("screw-round", "screw-countersunk", "rivet-09", "rivet-10",
              "rivet-12", "rivet-11", "stud-joint", "bolt-joint")
    extents.extend((name, x, 11, 12, 76, 54) for name, x in zip(joints, p.COLUMN_X))
    root = ET.parse(output / "11-assembly-A3-outlines.svg").getroot()
    folder = output / "fragments"
    folder.mkdir(exist_ok=True)
    for name, x, left, right, y, height in extents:
        width = left + right
        bounds = (from_sheet_left + x - left, y, width, height)
        root.set("viewBox", " ".join(f"{bound * 10:g}" for bound in bounds))
        root.set("width", f"{width:g}mm")
        root.set("height", f"{height:g}mm")
        subprocess.run(["rsvg-convert", "--background-color=white", "--dpi-x", str(dpi),
                        "--dpi-y", str(dpi), "--output", str(folder / f"{name}.png")],
                       input=ET.tostring(root, encoding="utf-8"), check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    fragments(parser.parse_args().output)
