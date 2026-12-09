"""A4 working drawing with conventional TechDraw gear images."""
from math import cos, sin, tau
from pathlib import Path
from xml.etree import ElementTree as ET

import FreeCAD as App
import Part
from PySide import QtCore
import drawing_style as style

from drawing_cells import TextCell, place_cell_text
from drawing_style import (SOLID, SVG, THIN, V, centerline, color, configure_section_layers,
                           cosmetic_ink, dimension, line, note, projection, sheet, svg_tree, update)
from drawing_specification import EDITABLE
from fasteners import circle_edge, vertex
from task12_math import Geometry
from task12_model import parameters, projection_source
from task12_parameters import DESIGNATION, MATERIAL, TITLE


def comma(value, digits=3):
    return f"{value:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",")


def table_values(g):
    nominal = (g.p.module, g.p.teeth, g.p.pressure_angle) == (2.5, 24, 20)
    return {
        "GearModule": comma(g.p.module), "GearTeeth": str(g.p.teeth),
        "GearAngle": f"{comma(g.p.pressure_angle)}°", "GearShift": "0",
        "GearAccuracy": "8-В ГОСТ 1643-81" if nominal else "Проверить допуски",
        "GearNormal": comma(g.normal), "GearUpper": "-0,100" if nominal else " ",
        "GearLower": "-0,200" if nominal else " ", "GearSpan": str(g.span_teeth),
        "GearPitchDiameter": comma(2*g.r), "GearBaseDiameter": comma(2*g.rb),
        "GearRootDiameter": comma(2*g.rf),
    }


def template(path, g):
    tree = svg_tree(Path(__file__).resolve().parents[1] / "10/freecad/templates/ESKD_A4.svg")
    root = tree.getroot()
    x, y, symbol, split, right, row = 95, 13, 160, 170, 205, 7
    rows = (
        ("Модуль", "m", "GearModule"),
        ("Число зубьев", "z", "GearTeeth"),
        ("Угол профиля", "α", "GearAngle"),
        ("Исходный контур", "", "ГОСТ 13755-2015"),
        ("Коэффициент смещения", "x", "GearShift"),
        ("Точность и вид сопряжения", "", "GearAccuracy"),
        ("Длина общей нормали", "W", "GearNormal"),
        ("Число охватываемых зубьев", "", "GearSpan"),
        ("Делительный диаметр", "d", "GearPitchDiameter"),
        ("Основной диаметр", "", "GearBaseDiameter"),
        ("Диаметр впадин", "", "GearRootDiameter"),
    )
    values = table_values(g)
    ink = "rgb({},{},{})".format(*(round(v*255) for v in color("frame")[:3]))
    for i, (name, mark, value) in enumerate(rows):
        bottom = y + row
        fields = [(x,y,symbol,bottom,name,"start",2.5),
                  (symbol,y,split,bottom,mark,"middle",2.5),
                  (split,y,right,bottom,value,"middle",2.5)]
        if mark == "W":
            fields[-1:] = [(split,y,188,bottom,value,"end",2.5),
                           (188,y,201,y+row/2,"GearUpper","start",1.8),
                           (188,y+row/2,201,bottom,"GearLower","start",1.8)]
        for a,top,b,lower,word,align,size in fields:
            if word:
                element = ET.SubElement(root, SVG+"text", {"fill": "#202020"})
                value = values.get(word,word)
                if word in values:
                    element.set(f"{{{EDITABLE}}}editable", word)
                element.text = value
                cell = TextCell((a,top,b,lower),((element,value),),align)
                place_cell_text([cell], limits=(size,), margin_x=1)
        ET.SubElement(root, SVG+"path", {
            "d": f"M{x} {y}H{right} M{x} {y}V{bottom} M{symbol} {y}V{bottom} M{split} {y}V{bottom} M{right} {y}V{bottom}",
            "fill":"none", "stroke":ink, "stroke-width":".6" if i in (0,6,8) else ".25"})
        y = bottom
    ET.SubElement(root, SVG+"path", {"d":f"M{x} {y}H{right}","stroke":ink,"stroke-width":".6"})
    # General Ra and the parenthesised sign for the locally specified surfaces.
    ET.SubElement(root, SVG+"path", {
        "d":"M175 9.5 l1.2 1.6 l1.9 -3.2 H189 M175 9.5 H177.15 M195 9.3 l1 1.3 l1.5 -2.6",
        "fill":"none","stroke":style.COLORS["text"],"stroke-width":"0.38"})
    for word,box in (("6,3",(178,5.15,190,7.85)),("(",(192.2,7,195,11)),
                     (")",(198,7,201,11))):
        element = ET.SubElement(root, SVG+"text", {"fill":style.COLORS["text"]})
        element.text = word
        place_cell_text([TextCell(box,((element,word),))],limits=(2.5,),margin_x=.05,margin_y=0)
    tree.write(path, encoding="utf-8", xml_declaration=True)


def axes(view, g):
    limit = g.ra + 3
    for start, finish in ((V(-limit,0,0),V(limit,0,0)),(V(0,-limit,0),V(0,limit,0))):
        centerline(view, (start,V(),finish))


def pitch_circle(view, radius):
    ink = cosmetic_ink("axis")
    for start in range(0, 360, 18):
        view.makeCosmeticCircleArc3d(V(), radius, start, start + 13, SOLID, THIN, ink)
        view.makeCosmeticCircleArc3d(V(), radius, start + 15.4, start + 15.8, SOLID, THIN, ink)


def hatch(view, section, g):
    p = g.p
    corners = [V(x,0,z) for x,z in ((-g.rf,-1),(g.rf,-1),(g.rf,p.width+1),(-g.rf,p.width+1))]
    material = section.common(Part.Face(Part.makePolygon(corners + corners[:1])))
    tags = []
    for i in range(-95, 96):
        z = i * 1.4 + .31
        probe = Part.makeLine(V(-g.ra-1,0,z-g.ra-1),V(g.ra+1,0,z+g.ra+1))
        for edge in material.common(probe).Edges:
            if edge.Length > 1e-4:
                tags.append(line(view, *(q.Point for q in edge.Vertexes), SOLID, role="hatch"))
    view.HatchStrokeTags = tags
    factor = 10*view.Scale
    paths = []
    for face in material.Faces:
        for boundary in face.Wires:
            points = boundary.discretize(Deflection=.005)
            paths.append("M" + " L".join(f"{(v.z-p.width/2)*factor:.9g},{v.x*factor:.9g}" for v in points) + " Z")
    view.HatchMaterialPath = " ".join(paths)
    centerline(view, (V(0,0,-3), V(0,0,p.width/2), V(0,0,p.width+3)))
    for index in range(p.holes):
        angle = tau*index/p.holes
        if abs(sin(angle)*p.hole_pitch_diameter/2) < 1e-8:
            x = cos(angle)*p.hole_pitch_diameter/2
            overrun = 2/view.Scale
            centerline(view, (V(x,0,p.recess_depth-overrun),
                              V(x,0,p.width/2),
                              V(x,0,p.width-p.recess_depth+overrun)))
    for sign in (-1,1):
        for r, style, role in ((g.r,None,"axis"),(g.rf,SOLID,"contour")):
            points = (V(sign*r,0,0),V(sign*r,0,p.width))
            if style is None:
                centerline(view, points)
            else:
                line(view,*points,style,view.ViewObject.LineWidth,role)


def witness_refs(view,p):
    pitch = p.hole_pitch_diameter/2
    points = [V(-p.bore/2,0,0),V(p.bore/2+p.key_depth,0,0),V(-pitch,0,0),V(pitch,0,0)]
    existing = [edge.Tag for edge in view.CosmeticVertexes]
    for tag in existing:
        view.removeCosmeticVertex(tag)
    tags = [view.makeCosmeticVertex3d(point) for point in points]
    view.refreshCosmeticVertexes()
    references = {}
    for index in range(len(view.getVisibleVertexes()) + len(view.CosmeticVertexes) + 32):
        ref = f"Vertex{index}"
        marker = view.getCosmeticVertexBySelection(ref)
        if marker is not None:
            references[marker.Tag] = ref
    return [references[tag] for tag in tags]


def requirements(p):
    hole_quantity = "Шесть отверстий" if p.holes == 6 else f"{p.holes} отверстий"
    key_note = ("Паз сквозной. Радиусы сопряжений паза 0,08–0,16 мм."
                if 10 < p.bore <= 12 and p.key_width == 4 and p.key_depth == 1.8
                and .08 <= p.key_radius <= .16
                else "Параметры паза проверить по ГОСТ 23360-78.")
    indent = "\u00a0" * 3
    return [
        f"{indent}1. Общие допуски по ГОСТ 30893.1 — m.",
        f"{indent}2. {hole_quantity} расположить равномерно. Ось одного отверстия",
        "расположить в плоскости симметрии шпоночного паза со стороны паза.",
        f"{indent}3. {key_note}",
        f"{indent}4. Заусенцы удалить.",
    ]


def hole_centers(view,p):
    pitch = p.hole_pitch_diameter/2
    overrun = p.hole_diameter/2+1.4
    for i in range(p.holes):
        angle = tau*i/p.holes
        u = V(cos(angle),sin(angle),0)
        v = V(-u.y,u.x,0)
        center = u*pitch
        # The wheel centreline already marks the radial direction on its axis.
        for axis in (v,) if abs(u.x*u.y)<1e-8 else (u,v):
            centerline(view,(center-axis*overrun,center,center+axis*overrun))


class DrawingData:
    """Refresh drafting objects after their linked model sources recompute."""

    def execute(self,obj):
        self.refresh(obj.Document.Name)

    @staticmethod
    def refresh(doc_name,attempt=0):
        doc = App.listDocuments().get(doc_name)
        if doc is None:
            return
        obj = doc.DrawingData
        sec, end = doc.MainSection, doc.EndView
        if not (sec.getVisibleEdges() and end.getVisibleEdges()):
            if attempt >= 60:
                App.Console.PrintError("TechDraw: проекции задания 12 не готовы.\n")
                return
            QtCore.QTimer.singleShot(100,lambda:DrawingData.refresh(doc_name,attempt+1))
            return
        p = parameters(obj.Gear)
        g = Geometry(p)
        template = doc.Template
        values = {**table_values(g), "Mass": f"{obj.Gear.MassKg:.3g}".replace(".",",")}
        for key,value in values.items():
            if template.EditableTexts.get(key) != value:
                template.setEditFieldContent(key,value)
        doc.getObject(obj.NotesName).Text = requirements(p)
        doc.Drilling.FormatSpec = f"{p.holes} отв. Ø%.2w"
        old_scheme, old_colors = style.SCHEME, style.COLORS
        style.SCHEME, style.COLORS = obj.Scheme, style.SCHEMES[obj.Scheme]
        try:
            sec.clearCosmeticEdges()
            end.clearCosmeticEdges()
            hatch(sec,obj.SectionSource.Shape,g)
            roughness(doc,sec,g)
            axes(end,g)
            hole_centers(end,p)
            section_marks(end,g)
            pitch_circle(end,g.r)
            pitch_circle(end,p.hole_pitch_diameter/2)
            refs = witness_refs(end,p)
            doc.KeyDepth.References2D = [(end,tuple(refs[:2]))]
            doc.HolePitch.References2D = [(end,tuple(refs[2:]))]
            sec.refreshCosmeticEdges()
            end.refreshCosmeticEdges()
        finally:
            style.SCHEME, style.COLORS = old_scheme, old_colors

    def dumps(self):
        return None

    def loads(self,state):
        pass


def attach_drawing_data(doc,gear,section,end,notes_name):
    obj = doc.addObject("App::FeaturePython","DrawingData")
    obj.Label = "Обновление оформления"
    for name,value in (("Gear",gear),("SectionSource",section),("EndSource",end)):
        obj.addProperty("App::PropertyLink",name)
        setattr(obj,name,value)
    for name,value in (("Scheme",style.SCHEME),("NotesName",notes_name)):
        obj.addProperty("App::PropertyString",name)
        setattr(obj,name,value)
    obj.Proxy = DrawingData()
    return obj


def roughness(doc,view,g):
    p = g.p
    s = view.Scale
    def mark(name,model_x,z):
        anchor = V(model_x,0,z)
        def point(dx,dy):
            return anchor + V(-dy/s,0,dx/s)
        polyline = (point(-1.3,1.8),anchor,point(2.4,4.4),point(10.2,4.4))
        for start,end in zip(polyline,polyline[1:]):
            line(view,start,end,SOLID,THIN,"dimension")
        # A horizontal bar denotes material removal.
        line(view,point(-1.3,1.8),point(.98,1.8),SOLID,THIN,"dimension")
        label = doc.getObject(name)
        label.X = view.X.Value + (z-p.width/2)*s + 6.1
        label.Y = view.Y.Value - model_x*s + 6.0

    line(view,V(g.r,0,p.width),V(g.r,0,p.width+3),SOLID,THIN,"axis")
    mark("RoughnessTeeth",g.r,p.width+3)
    bore_surface = -p.bore/2
    z = p.width*.59
    anchor = bore_surface+10/s
    line(view,V(bore_surface,0,z-2),V(anchor,0,z),SOLID,THIN,"dimension")
    mark("RoughnessBore",anchor,z)


def drilling_edge(view,p):
    candidates = []
    target = V(p.hole_pitch_diameter/4,-p.hole_pitch_diameter*3**.5/4,0)
    for index in range(len(view.getVisibleEdges())):
        curve = view.getEdgeByIndex(index).Curve
        if hasattr(curve,"Radius") and abs(curve.Radius-p.hole_diameter/2)<1e-6:
            candidates.append(((curve.Center-target).Length,index))
    return f"Edge{min(candidates)[1]}"


def section_marks(view,g):
    for sign in (-1,1):
        x = sign*(g.ra+6)
        line(view,V(x,0,0),V(x+sign*4,0,0),SOLID,.7,"contour")
        line(view,V(x,-7,0),V(x,0,0),SOLID,.6,"contour")
        for offset in (-.6,.6):
            line(view,V(x,0,0),V(x+offset,-2.5,0),SOLID,.6,"contour")


def build(doc, part, work):
    p = parameters(part)
    g = Geometry(p)
    source = work / "Task12A4.svg"
    template(source,g)
    page = sheet(doc, DESIGNATION, TITLE, 2, template_path=source,
                 material=MATERIAL, mass_kg=part.MassKg)
    page.addProperty("App::PropertyFloat", "DimensionTextScale", "Projection")
    page.DimensionTextScale = 1.0
    sec_obj = projection_source(doc,part,"SectionSource","section")
    front_obj = projection_source(doc,part,"EndSource","plan")
    sec = projection(doc,page,sec_obj,"MainSection",V(0,-1,0),62,155,V(0,0,1))
    sec.ScaleType = "Custom"
    sec.Scale = 2
    end = projection(doc,page,front_obj,"EndView",V(0,0,1),155,151)
    end.ScaleType = "Custom"
    end.Scale = 1
    part.Visibility = False
    update(doc,page)

    checks = []
    def dim(view,name,kind,refs,x,y,value,fmt=None,limits=None):
        obj = dimension(doc,page,view,name,kind,refs,x,y,fmt)
        obj.ViewObject.Fontsize = 3.5
        if kind == "Diameter":
            obj.ViewObject.RenderingExtent = "Confined"
            obj.ViewObject.StandardAndStyle = "ISO Referencing"
        if limits:
            obj.EqualTolerance = False
            obj.OverTolerance, obj.UnderTolerance = limits
            # FreeCAD displays zero as a second row in the default formatter.
            # Keep the numeric limits and use explicit strings for the stacked rows.
            obj.ArbitraryTolerances = True
            obj.FormatSpecOverTolerance, obj.FormatSpecUnderTolerance = (
                f"{value:+.1f}".replace(".", ",") if value else " " for value in limits
            )
        checks.append((obj,value))

    half = p.width/2
    dim(sec,"RimWidth","DistanceX",[vertex(sec,x,prefer_high=True) for x in (-half,half)],
        0,77,p.width)
    dim(sec,"OuterRecess","DistanceY",[vertex(sec,y=y,prefer_high=False) for y in
                                    (-p.recess_outside/2,p.recess_outside/2)],
        -34,0,p.recess_outside,"Ø%.2w")
    dim(sec,"Hub","DistanceY",[vertex(sec,y=y,prefer_high=True) for y in
                                    (-p.recess_inside/2,p.recess_inside/2)],
        35,0,p.recess_inside,"Ø%.2w")
    dim(end,"Outside","Diameter",[circle_edge(end,2*g.ra)],29,37,2*g.ra,"Ø%.2w",(0,-.2))
    # The interrupted bore is an arc in the projection. The key base is
    # dimensioned independently in the corresponding technical note.
    dim(end,"Bore","Diameter",[circle_edge(end,p.bore)],-39,18,p.bore,"Ø%.2w H7")
    dim(end,"Drilling","Diameter",[drilling_edge(end,p)],26,-39,p.hole_diameter,
        f"{p.holes} отв. Ø%.2w",(.2,0))
    depth = p.recess_depth
    dim(sec,"RecessDepth","DistanceX",
        [vertex(sec,x,y=-p.recess_outside/2) for x in (-half,-half+depth)],
        -17,-30,depth,"%.2f")
    dim(sec,"RightRecessDepth","DistanceX",
        [vertex(sec,x,y=-p.recess_outside/2) for x in (half-depth,half)],
        17,-30,depth,"%.2f")
    dim(sec,"Chamfers","DistanceX",
        [vertex(sec,-half,y=-g.ra+p.chamfer), vertex(sec,-half+p.chamfer,y=-g.ra)],
        -6,-76,p.chamfer,"2 фаски %.2w×45°")

    key = p.key_width/2
    dim(end,"KeyWidth","DistanceY",[vertex(end,y=y) for y in (-key,key)],
        26,8,p.key_width,"%.2w Js9")
    refs = witness_refs(end,p)
    dim(end,"KeyDepth","DistanceX",refs[:2],3,-23,p.bore+p.key_depth,"%.2w",(.1,0))
    dim(end,"HolePitch","DistanceX",refs[2:],0,47,p.hole_pitch_diameter,"Ø%.2w")
    update(doc,page)
    for obj,expected in checks:
        if abs(obj.getRawValue()-expected) > .001:
            raise RuntimeError(f"{obj.Name}: {obj.getRawValue()}, expected {expected}")
    configure_section_layers(sec)
    item = note(doc,page,["(1:1)"],155,106)
    item.TextSize = 3.5
    for x in (113,196):
        marker = note(doc,page,["А"],x,144)
        marker.TextSize = 3.5
    title = note(doc,page,["А—А"],62,242)
    title.TextSize = 3.5
    for label,value in (("RoughnessTeeth","3,2"),("RoughnessBore","1,6")):
        remark = doc.addObject("TechDraw::DrawViewAnnotation",label)
        remark.Text = [value]
        remark.Font = item.Font
        remark.TextStyle = "Normal"
        remark.TextSize = 2.5
        remark.TextColor = color("text")
        page.addView(remark)
    info = note(doc,page,requirements(p),138,78)
    info.TextSize = 2.5
    info.Label = "Технические требования"
    attach_drawing_data(doc,part,sec_obj,front_obj,info.Name)
    update(doc,page)
    return page
