"""Measure SVG styling and PDF physical sizes for both drawing palettes."""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from fontTools.ttLib import TTFont

folder=Path(sys.argv[1])
font=TTFont("/usr/share/fonts/truetype/gost/GOST_AU.ttf")
gly=font["glyf"][font.getBestCmap()[ord("I")]]
cap=(gly.yMax-gly.yMin)/font["head"].unitsPerEm
data={}
for scheme in ("kompas","monochrome"):
    for n,mm in ((1,(420,297)),(2,(210,297))):
        base=folder/scheme/f"13-assembly-{n}"
        root=ET.parse(base.with_suffix(".svg")).getroot()
        assert tuple(map(float,root.get("viewBox").split()[2:]))==tuple(10*i for i in mm)
        text={''.join(i.itertext()).strip():i for i in root.iter() if i.tag.endswith("}text")}
        check="Ø20" if n==1 else "97,5"
        size=float(text[check].get("font-size"))*cap/10
        assert abs(size-3.5)<.001,size
        line_widths={float(i.get("stroke-width"))/10 for i in root.iter()
                     if i.get("stroke-width") and "matrix" in i.get("transform","")}
        assert {.25,.6}.issubset(line_widths),line_widths
        if n==1:
            heights=[float(text[str(pos)].get("font-size"))*cap/10 for pos in (1,2,3,4,7,8)]
            assert any(abs(h-5)<.001 for h in heights)
            assert all(key in text for key in ("m = 3","z1 = 25","z2 = 40","D1 = 20","D2 = 25"))
        else:
            assert all(key in text for key in ("Ø81*","Ø126*","(1:2)"))
        png=base.with_suffix(".png").read_bytes()
        dimensions=struct.unpack(">II",png[16:24])
        assert all(abs(px-300/25.4*length)<2 for px,length in zip(dimensions,mm)),dimensions
        pdf=subprocess.check_output(["pdfinfo",str(base.with_suffix(".pdf"))],text=True)
        measured=tuple(float(i)*25.4/72 for i in re.search(
            r"Page size:\s+([0-9.]+) x ([0-9.]+)",pdf).groups())
        assert all(abs(x-y)<.01 for x,y in zip(measured,mm))
        data[f"{scheme}-{n}"]={"paper_mm":measured,"png_pixels":dimensions,
                                "nominal_dimension_cap_mm":size,"visible_mm":.6,"auxiliary_mm":.25}
    pdf=subprocess.check_output(["pdfinfo",str(folder/scheme/"13-assembly.pdf")],text=True)
    assert re.search(r"^Pages:\s+2$",pdf,re.M),pdf
(folder/"verification/13-exports.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
