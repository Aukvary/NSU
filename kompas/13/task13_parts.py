"""BRep gear, shaft and standard key builders. The shaft direction is Z."""
from dataclasses import fields
from math import degrees

import FreeCAD as App
import Part

from task12_profile import wire
from task13_calculations import WorkingProfile, gear_geometry, key, rotations
from task13_parameters import (GEAR_CHAMFER, MATERIALS, NAMES, SHAFT_EXTENSION,
                               Parameters)

V = App.Vector
Z = V(0,0,1)


def parameters(obj):
    return Parameters(**{f.name:getattr(obj,f.name) for f in fields(Parameters)})


def station(p,index):
    d = (p.pinion_shaft,p.gear_shaft)[index]
    return d, key(d,p.module,1 if index==0 else 2)


def axial_sizes(p):
    return p.width_coefficient*p.module, 11*p.module


def rectangle_face(points):
    vectors = [V(*point) for point in points]
    return Part.Face(Part.makePolygon(vectors+vectors[:1]))


def cylinder(r,begin,end):
    return Part.makeCylinder(r,end-begin,V(0,0,begin))


def bevel_envelope(r,b,c):
    return cylinder(r,-b/2+c,b/2-c).fuse([
        Part.makeCone(r-c,r,c,V(0,0,-b/2)),
        Part.makeCone(r,r-c,c,V(0,0,b/2-c))])


def capsule(k,start,end):
    profile = Part.makeBox(end-start,k.width,k.length,
                           V(start,-k.width/2,-k.length/2))
    if k.execution==2:
        return profile
    ends = (k.length-k.width)/2
    middle = Part.makeBox(end-start,k.width,2*ends,V(start,-k.width/2,-ends))
    return middle.fuse([Part.makeCylinder(k.width/2,end-start,V(start,0,z),V(1,0,0))
                        for z in (-ends,ends)]).removeSplitter()


def groove_box(xstart,xend,width,begin,end,radius=.16):
    result = Part.makeBox(xend-xstart,width,end-begin,V(xstart,-width/2,begin))
    bottom = [e for e in result.Edges if abs(e.CenterOfMass.x-xend)<1e-8
              and e.BoundBox.ZLength>end-begin-1e-7]
    return result.makeFillet(radius,bottom)


def hub_and_bore(p,index,blank,angle=0):
    d,k = station(p,index)
    _,b = axial_sizes(p)
    hub = cylinder(.75*d,-b/2,b/2)
    cut = groove_box(0,d/2+k.t2,k.width,-b/2-1,b/2+1)
    cut.rotate(V(),Z,angle)
    return blank.fuse(hub).cut(cylinder(d/2,-b/2-1,b/2+1)).cut(cut).removeSplitter()


def orientation(p,index):
    initial = rotations(p,0)[index]
    return (0 if index==0 else 90)-initial


def gear_shape(p,index):
    g = WorkingProfile(gear_geometry(p,index))
    b,_ = axial_sizes(p)
    outline,_ = wire(g)
    blank = Part.Face(outline).extrude(V(0,0,b))
    blank.translate(V(0,0,-b/2))
    blank = blank.common(bevel_envelope(g.ra,b,GEAR_CHAMFER))
    return hub_and_bore(p,index,blank,orientation(p,index))


def shaft_shape(p,index):
    d,k = station(p,index)
    _,b = axial_sizes(p)
    shoulder = d*1.2/2 if index==0 else d/2
    shaft = cylinder(d/2,-b/2,b/2).fuse(cylinder(shoulder,b/2,b/2+SHAFT_EXTENSION))
    # Fit the bottom at the normative t1. The key chamfer clears the seat edges.
    floor = d/2-k.t1
    cut = capsule(k,floor,d/2+1)
    floor_edges = [edge for edge in cut.Edges
                   if abs(edge.BoundBox.XMin-floor)<1e-7
                   and abs(edge.BoundBox.XMax-floor)<1e-7]
    cut = cut.makeFillet(.20,floor_edges)
    cut.rotate(V(),Z,orientation(p,index))
    return shaft.cut(cut).removeSplitter()


def key_shape(p,index):
    d,k = station(p,index)
    low = d/2-k.t1
    high = low+k.height
    solid = capsule(k,low,high)
    perimeters = [edge for edge in solid.Edges
                  if edge.BoundBox.XLength<1e-7 and
                  min(abs(edge.CenterOfMass.x-low),abs(edge.CenterOfMass.x-high))<1e-7]
    solid=solid.makeChamfer(k.chamfer,perimeters)
    return solid.transformGeometry(App.Rotation(Z,orientation(p,index)).toMatrix())


class PhysicalPart:
    def __init__(self,pos):
        self.pos = pos

    def execute(self,obj):
        p = parameters(obj.Input)
        index = 0 if self.pos in (1,3,8) else 1
        builder = gear_shape if self.pos in (1,2) else shaft_shape if self.pos in (3,4) else key_shape
        shape = builder(p,index)
        if not shape.isValid() or len(shape.Solids)!=1:
            raise RuntimeError(f"Недопустимое тело поз. {self.pos}")
        obj.Shape = shape
        obj.MassKg = shape.Volume*MATERIALS[self.pos][1]*1e-9
        if self.pos in (7,8):
            obj.Designation = station(p,index)[1].designation

    def dumps(self):
        return self.pos

    def loads(self,state):
        self.pos=state


def input_object(doc):
    obj = doc.addObject("App::FeaturePython","Parameters")
    obj.Label = "Исходные параметры"
    for f in fields(Parameters):
        v = getattr(Parameters(),f.name)
        obj.addProperty("App::PropertyInteger" if isinstance(v,int) else "App::PropertyFloat",f.name)
        setattr(obj,f.name,v)
    obj.addProperty("App::PropertyAngle","Drive")
    return obj


def component(doc,source,pos):
    obj = doc.addObject("Part::FeaturePython",f"Part{pos}")
    obj.Label = f"{pos}. {NAMES[pos]}"
    obj.addProperty("App::PropertyLink","Input")
    obj.Input = source
    obj.addProperty("App::PropertyString","Designation")
    obj.Designation = f"13.25945.{pos:03d}" if pos<7 else ""
    obj.addProperty("App::PropertyString","Material")
    obj.Material = MATERIALS[pos][0]
    obj.addProperty("App::PropertyFloat","MassKg")
    obj.setEditorMode("MassKg",1)
    obj.Proxy = PhysicalPart(pos)
    return obj
