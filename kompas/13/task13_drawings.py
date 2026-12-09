"""Two TechDraw sheets linked to one transmission document."""
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree as ET

import FreeCAD as App
import FreeCADGui as Gui
import Part
import TechDrawGui
from PySide import QtCore

import drawing_style as style
from drawing_cells import TextCell, place_cell_text
from drawing_style import (SOLID, SVG, THIN, centerline, cosmetic_ink, dimension,
                           line, note, projection, sheet, update)
from drawing_specification import EDITABLE
from fasteners import circle_edge
from task13_assembly import axis_y
from task13_calculations import gear_geometry
from task13_parameters import DOCUMENT,NAMES,TITLE,SHAFT_EXTENSION
from task13_parts import V,axial_sizes,parameters,station
from task13_projections import local_end_material,section_geometry,source

BASE=Path(__file__).resolve().parents[1]/"10/freecad/templates"


def numeral(value):
    return f"{value:g}".replace(".",",")


def table_fields(p):
    return {"InputModule":f"m = {numeral(p.module)}",
            "InputPinion":f"z1 = {p.pinion_teeth}","InputWheel":f"z2 = {p.gear_teeth}",
            "InputShaft1":f"D1 = {numeral(p.pinion_shaft)}",
            "InputShaft2":f"D2 = {numeral(p.gear_shaft)}",
            "Key7":station(p,1)[1].designation,"Key8":station(p,0)[1].designation}


def composition_rows(p):
    rows = {pos:("","",str(pos),f"{DOCUMENT[:-2]}{pos:03d}",NAMES[pos],"1","3D-модель")
            for pos in (1,2,3,4)}
    for pos,index in ((7,1),(8,0)):
        rows[pos]=("","",str(pos),"",station(p,index)[1].designation,"1","")
    return rows


def text_cell(root,box,text,height=2.5,align="start",key=None):
    element=ET.SubElement(root,SVG+"text",{"fill":"#111111"})
    if key:
        element.set(f"{{{EDITABLE}}}editable",key)
    element.text=text
    place_cell_text([TextCell(box,((element,text),),align)],limits=(height,),margin_x=.9)


def main_template(path,p):
    tree=style.svg_tree(BASE/"ESKD_A3.svg")
    root=tree.getroot()
    x=(230,237,244,253,321,389,397,415)
    ys=[91,106,114,122,130,138,146,154,162,170,178,186,194,202,210,218,226,237]
    for i,y in enumerate(ys):
        ET.SubElement(root,SVG+"path",{"d":f"M230 {y}H415","stroke":"#111",
                                      "stroke-width":".5" if i in (0,1,len(ys)-1) else ".25"})
    for c in x:
        ET.SubElement(root,SVG+"path",{"d":f"M{c} 91V237","stroke":"#111","stroke-width":".5"})
    for i,label in enumerate(("Ф.","З.","Поз.","Обозначение","Наименование","Кол.","Примеч.")):
        text_cell(root,(x[i],91,x[i+1],106),label,2.5,"middle")
    fields=table_fields(p)
    for i,name in enumerate(("InputModule","InputPinion","InputWheel","InputShaft1","InputShaft2")):
        text_cell(root,(354,18+8*i,402,26+8*i),fields[name],3.5,"start",name)
    rows={2:("","","","","Детали","",""),10:("","","","","Стандартные изделия","","")}
    components=composition_rows(p)
    for row,pos in zip((4,5,6,7,12,13),(1,2,3,4,7,8)):
        rows[row]=components[pos]
    for row,values in rows.items():
        for i,value in enumerate(values):
            if value:
                key=f"Key{values[2]}" if row in (12,13) and i==4 else None
                text_cell(root,(x[i],ys[row],x[i+1],ys[row+1]),value,2.5,
                          "middle" if i in (0,1,2,5,6) or row in (2,10) else "start",key)
    tree.write(path,encoding="utf-8",xml_declaration=True)


def next_template(path):
    tree=style.svg_tree(BASE/"ESKD_A4.svg")
    root=tree.getroot()
    major,minor=root.findall(SVG+"path")
    major.set("d","M20 5H205V292H20Z M20 277H205 M85 277V292 M195 277V292 "
                  "M195 284H205 M27 277V292 M37 277V292 M60 277V292 M75 277V292 "
                  "M20 287H85 M20 5H90V19H20Z M8 147H20V292H8Z")
    minor.set("d","M20 282H85 M13 147V292 M8 182H20 M8 207H20 M8 232H20 M8 267H20")
    group=root.find(SVG+"g")
    keep={"Designation","DesignationRotated","Sheet"}
    for el in list(group):
        box=el.get("data-cell","").split()
        key=el.get(f"{{{EDITABLE}}}editable")
        txt="".join(el.itertext())
        if key in keep:
            dest={"Designation":"85 277 195 292","Sheet":"195 284 204 292"}.get(key)
            if key=="Sheet": el.set("data-align","middle")
            if dest: el.set("data-cell",dest)
        elif txt in ("Изм.","Лист","№ докум.","Подп.","Дата") and box and float(box[0])<85:
            el.set("data-cell",f"{box[0]} 287 {box[2]} 292")
        elif box and float(box[0])<20 and float(box[1])>=147:
            pass
        elif txt in ("Формат А4","Копировал"):
            pass
        else:
            group.remove(el)
    text_cell(root,(195,277,205,284),"Лист",2.5,"middle")
    tree.write(path,encoding="utf-8",xml_declaration=True)


def circle_dashes(view,center,r):
    for angle in range(0,360,18):
        for start,end in ((angle,angle+13),(angle+15.2,angle+15.8)):
            view.makeCosmeticCircleArc3d(center,r,start,end,SOLID,THIN,cosmetic_ink("axis"))


def axis(p,sec,views):
    for i in range(2):
        g=gear_geometry(p,i)
        y=axis_y(p,i)
        _,B=axial_sizes(p)
        centerline(sec,(V(0,y,-B/2-3),V(0,y,0),V(0,y,B/2+SHAFT_EXTENSION+3)))
        for sign in (-1,1):
            t=y+sign*g.r
            begin=-p.width_coefficient*p.module/2
            centerline(sec,(V(0,t,begin-2),V(0,t,0),V(0,t,-begin+2)))
        for view in views:
            over=g.ra+3/view.Scale
            center=V(0,y,0)
            centerline(view,(center+V(-over,0,0),center,center+V(over,0,0)))
            if view.Name=="EndSimplified":
                circle_dashes(view,center,g.r)
                view.makeCosmeticCircle3d(center,g.rf,SOLID,THIN,cosmetic_ink("dimension"))
    for view in views:
        low=-gear_geometry(p,0).ra-3/view.Scale
        high=axis_y(p,1)+gear_geometry(p,1).ra+3/view.Scale
        centerline(view,(V(0,low,0),V(),V(0,axis_y(p,1),0),V(0,high,0)))


def hatch(view,faces,plane,step,sign=1,center=None):
    if faces.isNull():
        return
    if plane=="section":
        box=faces.BoundBox
        low=box.YMin-box.ZLength
        high=box.YMax+box.ZLength
        for offset in range(int(low/step)-1,int(high/step)+2):
            t=(offset+.31)*step
            ray=Part.makeLine(V(0,t-sign*90,-90),V(0,t+sign*90,90))
            for edge in faces.common(ray).Edges:
                if edge.Length>1e-4:
                    line(view,*(q.Point for q in edge.Vertexes),SOLID,role="hatch")
    else:
        for i in range(-10,11):
            a=center+V(-18,-18*sign+i*step,0)
            ray=Part.makeLine(a,a+V(36,36*sign,0))
            for edge in faces.common(ray).Edges:
                if edge.Length>1e-4:
                    line(view,*(q.Point for q in edge.Vertexes),SOLID,role="hatch")


def witnesses(view,points):
    for mark in list(view.CosmeticVertexes):
        view.removeCosmeticVertex(mark.Tag)
    tags=[view.makeCosmeticVertex3d(point) for point in points]
    view.refreshCosmeticVertexes()
    refs={}
    for i in range(len(view.getVisibleVertexes())+len(tags)+32):
        key=f"Vertex{i}"
        mark=view.getCosmeticVertexBySelection(key)
        if mark is not None:
            refs[mark.Tag]=key
    return [refs[tag] for tag in tags]


def section_dimensions(p,small):
    b,B=axial_sizes(p)
    y=axis_y(p,1)
    d1,k1=station(p,0)
    d2,k2=station(p,1)
    bottom=-gear_geometry(p,0).ra
    yc=(y+gear_geometry(p,1).ra+bottom)/2
    if small:
        return [("CenterDistance","DistanceY",[(0,0,-B/2),(0,y,-B/2)],
                 -25,(y/2-yc)*.5,"%.2w")]
    rows=[]
    for i,(center,d) in enumerate(((0,d1),(y,d2)),1):
        for name,r,z,x in ((f"Bore{i}",d/2,-B/2,-31),(f"Hub{i}",.75*d,B/2,33)):
            rows.append((name,"DistanceY",[(0,center-r,z),(0,center+r,z)],
                         x,center-yc,"Ø%.2w"))
    r=.6*d1
    rows.append(("ShaftShoulder","DistanceY",[(0,-r,B/2+SHAFT_EXTENSION),(0,r,B/2+SHAFT_EXTENSION)],
                 27,-yc,"Ø%.2w"))
    for name,length,datum,delta,fmt in (
        ("RimWidth",b,bottom,-11,"%.2w"),
        ("HubWidth",B,-.75*d1,bottom-18+.75*d1,"%.2w"),
        ("KeywayLength",k1.length,k1.width/2,-8.5,"%.2w")):
        rows.append((name,"DistanceX",[(0,datum,-length/2),(0,datum,length/2)],
                    -6,datum-yc+delta,fmt))
    # Chamfer width is the projection onto the shaft axis.
    for i in range(2):
        g=gear_geometry(p,i)
        center=axis_y(p,i)
        side=-1 if not i else 1
        rows.append((f"Chamfer{i+1}","DistanceX",
                     [(0,center+side*(g.ra-2),-b/2),(0,center+side*g.ra,-b/2+2)],
                     -29,center+side*g.ra-yc+3,"%.2w×45°"))
    return rows


def rebind(doc,page,view,rows,create=False):
    # The cosmetic vertex API supplies the page Y sign for this lateral view;
    # dimensions consume Cartesian Y. Mirror about the projection centre.
    box=doc.SectionSource.Shape.BoundBox
    refs=witnesses(view,[V(x,box.YMin+box.YMax-y,z)
                         for row in rows for x,y,z in row[2]])
    for i,(name,kind,points,x,y,fmt) in enumerate(rows):
        if create:
            item=dimension(doc,page,view,name,kind,refs[2*i:2*i+2],x,y,fmt)
            item.ViewObject.Fontsize=3.5
        else:
            item=doc.getObject(name)
            item.References2D=[(view,tuple(refs[2*i:2*i+2]))]
            item.X,item.Y=x,y


POSITION_SHELVES = {1:(106,63),2:(95,260),3:(24,124),4:(92,164),7:(110,240),8:(96,44)}


def projected_annotations(doc,p,sec):
    yc=(axis_y(p,1)+gear_geometry(p,1).ra-gear_geometry(p,0).ra)/2
    zc=SHAFT_EXTENSION/2
    d1,k1=station(p,0)
    d2,k2=station(p,1)
    targets={1:V(0,-29,5),2:V(0,145,-4),3:V(0,6,-6),
             4:V(0,axis_y(p,1)-2,22),7:V(0,axis_y(p,1)+d2/2,0),8:V(0,0,12)}
    for pos,point in targets.items():
        x,y=POSITION_SHELVES[pos]
        target=lambda xx,yy:V(0,yc+yy-sec.Y.Value,zc+xx-sec.X.Value)
        point_x=sec.X.Value+point.z-zc
        shelf_end=x+8 if point_x>x+4 else x
        line(sec,point,target(shelf_end,y),SOLID,role="dimension")
        line(sec,target(x,y),target(x+8,y),SOLID,role="dimension")
        sec.makeCosmeticCircle3d(point,.15,SOLID,.40,cosmetic_ink("dimension"))


class DrawingData:
    @staticmethod
    def signature(d):
        p=parameters(d.Parameters)
        return repr((tuple(getattr(p,name) for name in p.__dataclass_fields__),
                     float(d.Parameters.Drive.Value),float(d.Transmission.MassKg),
                     d.DrawingData.Scheme))

    def execute(self,obj):
        d=obj.Document
        signature=self.signature(d)
        if signature==obj.LastSignature or obj.RefreshQueued:
            return
        obj.RefreshQueued=True
        self.refresh(d.Name,token=obj.RefreshToken,signature=signature)

    @staticmethod
    def refresh(doc_name,attempt=0,token=None,signature=None):
        d=App.listDocuments().get(doc_name)
        if d is None: return
        try:
            data=d.DrawingData
            if token is not None and data.RefreshToken!=token:
                return
            signature=DrawingData.signature(d)
        except ReferenceError:
            return
        views=[d.MainSection,d.SmallSection,d.EndDetailed,d.EndSimplified]
        if not all(v.getVisibleEdges() for v in views):
            if attempt<85:
                QtCore.QTimer.singleShot(100,lambda:DrawingData.refresh(
                    doc_name,attempt+1,token,signature))
            else:
                data.RefreshQueued=False
                App.Console.PrintError("Task13: TechDraw projection timed out.\n")
            return
        p=parameters(d.Parameters)
        old=style.SCHEME,style.COLORS
        style.SCHEME=d.DrawingData.Scheme
        style.COLORS=style.SCHEMES[style.SCHEME]
        try:
            for field,value in {**table_fields(p),"Mass":f"{d.Transmission.MassKg:.3g}".replace(".",",")}.items():
                if d.Template.EditableTexts.get(field)!=value:
                    d.Template.setEditFieldContent(field,value)
            for view in views: view.clearCosmeticEdges()
            _,materials=section_geometry(p,d.Parameters.Drive.Value)
            for sec in views[:2]:
                for i,face in enumerate(materials):
                    hatch(sec,face,"section",2.55/sec.Scale,(-1)**i)
                axis(p,sec,[views[2 if sec==views[0] else 3]])
            c,boundary,disk=local_end_material(p,d.Parameters.Drive.Value)
            patch_plane=Part.Face(Part.Wire(Part.makeCircle(19,c,V(0,0,1))))
            for pos,spacing,direction in ((2,2.5,1),(4,2.7,-1),(7,1.8,1)):
                transverse=d.getObject(f"Component{pos}").Shape.common(disk)
                hatch(d.EndDetailed,transverse,"end",spacing,sign=direction,center=c)
                section=d.getObject(f"Component{pos}").Shape.section(patch_plane)
                for edge in section.Edges:
                    for part in edge.common(disk).Edges:
                        curve=part.discretize(Deflection=.015)
                        for start,end in zip(curve,curve[1:]):
                            if (end-start).Length>1e-5:
                                line(d.EndDetailed,start,end,SOLID,THIN,"dimension")
            outline=boundary.discretize(Deflection=.015)
            for start,end in zip(outline,outline[1:]):
                line(d.EndDetailed,start,end,SOLID,role="dimension")
            projected_annotations(d,p,d.MainSection)
            rebind(d,d.Page,d.MainSection,section_dimensions(p,False))
            rebind(d,d.Page001,d.SmallSection,section_dimensions(p,True))
            for i in range(2):
                item=d.getObject(f"Outside{i+1}")
                item.References2D=[(d.EndSimplified,(circle_edge(d.EndSimplified,2*gear_geometry(p,i).ra),))]
            for view in views: view.refreshCosmeticEdges()
            data.LastSignature=signature
            data.RefreshQueued=False
        except Exception as error:
            try: data.RefreshQueued=False
            except ReferenceError: pass
            App.Console.PrintError(f"Task13: drawing refresh failed: {error}\n")
        finally:
            style.SCHEME,style.COLORS=old

    def dumps(self):
        return None

    def loads(self,state):
        pass


def build(doc,state,work):
    p=parameters(state.Input)
    main,nextpage=work/"Task13A3.svg",work/"Task13A4.svg"
    main_template(main,p)
    next_template(nextpage)
    page=sheet(doc,DOCUMENT+" СБ",TITLE,1,"Сборочный чертёж",paper="A3",
               template_path=main,mass_kg=state.MassKg)
    page.Template.setEditFieldContent("Sheets","2")
    sub=sheet(doc,DOCUMENT+" СБ",TITLE,.5,template_path=nextpage)
    sub.Template.setEditFieldContent("Sheet","2")
    section=source(doc,state,"SectionSource","section")
    real=source(doc,state,"DetailedSource","real")
    simple=source(doc,state,"SimplifiedSource","simple")
    for pos in (1,2,3,4,7,8): doc.getObject(f"Component{pos}").Visibility=False
    sec=projection(doc,page,section,"MainSection",V(-1,0,0),59,151,V(0,0,1))
    end=projection(doc,page,real,"EndDetailed",V(0,0,1),162,151)
    small=projection(doc,sub,section,"SmallSection",V(-1,0,0),65,151,V(0,0,1))
    plan=projection(doc,sub,simple,"EndSimplified",V(0,0,1),147,151)
    for sheet_obj in (page,sub):
        sheet_obj.addProperty("App::PropertyFloat","DimensionTextScale")
        sheet_obj.DimensionTextScale=1
        update(doc,sheet_obj)
    rebind(doc,page,sec,section_dimensions(p,False),True)
    rebind(doc,sub,small,section_dimensions(p,True),True)
    for i,(x,y) in enumerate(((39,-52),(40,49))):
        item=dimension(doc,sub,plan,f"Outside{i+1}","Diameter",
                       [circle_edge(plan,2*gear_geometry(p,i).ra)],x,y,"Ø%.2w*")
        item.ViewObject.RenderingExtent="Confined"
        item.ViewObject.StandardAndStyle="ISO Referencing"
        item.ViewObject.Fontsize=3.5
    for pos,(x,y) in POSITION_SHELVES.items():
        item=note(doc,page,[str(pos)],x+4,y+3)
        item.TextSize=5
    note(doc,sub,["Зубчатая передача. Упрощённое изображение"],113,242).TextSize=5
    note(doc,sub,["(1:2)"],113,222).TextSize=3.5
    note(doc,sub,["* Размеры для справок."],146,79).TextSize=2.5
    data=doc.addObject("App::FeaturePython","DrawingData")
    data.addProperty("App::PropertyLinkList","Sources")
    data.Sources=[state,section,real,simple]
    data.addProperty("App::PropertyString","Scheme")
    data.Scheme=style.SCHEME
    data.addProperty("App::PropertyString","RefreshToken")
    data.RefreshToken=uuid4().hex
    data.addProperty("App::PropertyString","LastSignature")
    data.addProperty("App::PropertyBool","RefreshQueued")
    data.RefreshQueued=False
    data.Proxy=DrawingData()
    update(doc,page)
    update(doc,sub)
    return page,sub


def export(doc,pages,output):
    for i,page in enumerate(pages,1):
        update(doc,page)
        style.store_projection_colors(page)
        filename=output/f"13-assembly-{i}.svg"
        TechDrawGui.exportPageAsSvg(page,str(filename))
        style.finish_svg(filename,dimension_text_scale=1.)
    for page in pages:
        page.ViewObject.hide()
    doc.recompute()
    doc.saveAs(str(output/"13-assembly.FCStd"))
    App.closeDocument(doc.Name)
