"""Separate A4 composition record for the A3 assembly drawing."""
from xml.etree import ElementTree as ET

import FreeCAD as App

import drawing_style as style
from drawing_specification import EDITABLE
from task13_drawings import BASE,composition_rows,text_cell
from task13_parameters import DOCUMENT,TITLE


def export_specification(p,masses,work,output):
    tree=style.svg_tree(BASE/"ESKD_A4.svg")
    root=tree.getroot()
    major,minor=root.findall(style.SVG+"path")
    major.set("d","M20 5H205V292H20Z M20 252H205 M85 252V292 M85 267H205 "
              "M150 267V292 M150 272H205 M150 277H205 "
              "M27 252V262 M37 252V262 M60 252V262 M75 252V292 M20 262H85 "
              "M8 5H20V125H8Z M8 147H20V292H8Z")
    minor.set("d","M20 257H85 M20 267H85 M20 272H85 M20 277H85 M20 282H85 "
              "M20 287H85 M37 262V292 M155 272V277 M160 272V277 M165 267V277 "
              "M185 267V277 M13 5V125 M8 65H20 M13 147V292 M8 182H20 M8 207H20 M8 232H20 M8 267H20")
    group=root.find(style.SVG+"g")
    boxes={"Designation":"85 252 205 267","Title":"85 268 150 280",
           "Organization":"150 277 205 292","Sheet":"175 272 185 277","Sheets":"185 272 205 277"}
    for el in list(group):
        key=el.get(f"{{{EDITABLE}}}editable")
        txt="".join(el.itertext())
        if key in boxes:
            el.set("data-cell",boxes[key])
            el.set("data-align","middle")
        elif key in ("Material","Mass","Scale","DesignationRotated","Subtitle") or txt in ("Масса","Масштаб","Лит.","Лист","Листов"):
            if txt!="Лист" or not el.get("data-cell","").startswith("27 "):
                group.remove(el)
    text_cell(root,(165,267,185,272),"Лист",2.5,"middle")
    text_cell(root,(185,267,205,272),"Листов",2.5,"middle")
    text_cell(root,(151,267,165,272),"Лит.",2.5,"middle")
    x=(20,26,32,40,104,167,177,205)
    levels=[5,20]+[20+8*i for i in range(1,30)]
    levels=[y for y in levels if y<252]+[252]
    for i,y in enumerate(levels):
        ET.SubElement(root,style.SVG+"path",{"d":f"M20 {y}H205","stroke":"#111",
                  "stroke-width":".5" if i<2 or y==252 else ".25"})
    for c in x:
        ET.SubElement(root,style.SVG+"path",{"d":f"M{c} 5V252","stroke":"#111","stroke-width":".5"})
    for i,label in enumerate(("Ф.","З.","Поз.","Обозначение","Наименование","Кол.","Примечание")):
        text_cell(root,(x[i],5,x[i+1],20),label,2.5,"middle")
    rows={2:("","","","","Документация","",""),
          4:("*","","",DOCUMENT+" СБ","Сборочный чертёж","","* А3, А4"),
          6:("","","","","Детали","",""),
          13:("","","","","Стандартные изделия","","")}
    components=composition_rows(p)
    for row,pos in zip((8,9,10,11,15,16),(1,2,3,4,7,8)):
        rows[row]=components[pos]
    for row,values in rows.items():
        for i,value in enumerate(values):
            if value:
                text_cell(root,(x[i],levels[row],x[i+1],levels[row+1]),value,2.5,
                          "middle" if i in (0,1,2,5) or row in (2,6,13) else "start")
    for row,width in ((2,18),(6,9),(13,24)):
        cx = (x[4]+x[5])/2
        y = (levels[row]+levels[row+1])/2+1.6
        ET.SubElement(root,style.SVG+"path",{"d":f"M{cx-width/2} {y}h{width}",
                                              "fill":"none","stroke":"#111","stroke-width":".25"})
    template=work/"Task13Spec.svg"
    tree.write(template,encoding="utf-8",xml_declaration=True)
    doc=App.newDocument("Task13Spec")
    page=style.sheet(doc,DOCUMENT,TITLE,1,template_path=template)
    style.export(doc,page,output,"13-specification")
