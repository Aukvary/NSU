"""Gear drawing sources driven by the same input and transmission as the BRep."""
from math import cos,sin,tau

import Part

from task12_profile import wire
from task13_assembly import axis_y, location
from task13_calculations import WorkingProfile, gear_geometry
from task13_parts import (App,V,Z,axial_sizes,bevel_envelope,capsule,cylinder,hub_and_bore,
                          orientation,parameters,rectangle_face,station)
from task13_parameters import SHAFT_EXTENSION


def transform(shape,p,index,drive):
    result = shape.copy()
    result.Placement = location(p,index,drive).multiply(result.Placement)
    return result


def outline_circle(r,center):
    return Part.makeCircle(r,center,Z)


def end_geometry(p,drive,real):
    edges = []
    for i in range(2):
        g = gear_geometry(p,i)
        y = axis_y(p,i)
        d,k = station(p,i)
        center = V(0,y,0)
        if real:
            profile,_ = wire(WorkingProfile(g))
            edges.extend(transform(profile,p,i,drive).Edges)
        else:
            edges.append(outline_circle(g.ra,center))
        edges.append(outline_circle(.75*d,center))
        blank = hub_and_bore(p,i,cylinder(.75*d,-.5,.5))
        plane = Part.Face(Part.Wire(Part.makeCircle(.75*d+1,V(),Z)))
        local = blank.common(plane)
        inner = [edge for edge in local.Edges
                 if not (hasattr(edge.Curve,"Radius") and abs(edge.Curve.Radius-.75*d)<1e-6)]
        for edge in inner:
            e=edge.copy()
            e.rotate(V(),Z,orientation(p,i))
            edges.append(transform(e,p,i,drive))
        q0 = d/2
        q1 = q0+k.height-k.t1
        key = rectangle_face([(q0,-k.width/2,0),(q1,-k.width/2,0),
                              (q1,k.width/2,0),(q0,k.width/2,0)])
        key.rotate(V(),Z,orientation(p,i))
        edges.extend(transform(key,p,i,drive).Edges)
    return Part.makeCompound(edges)


def section_geometry(p,drive):
    edges, material = [], []
    b,B = axial_sizes(p)
    maxr = gear_geometry(p,1).ra
    a = axis_y(p,1)
    plane = rectangle_face([(0,-maxr-5,-B),(0,a+maxr+5,-B),
                            (0,a+maxr+5,B+SHAFT_EXTENSION),(0,-maxr-5,B+SHAFT_EXTENSION)])
    for i in range(2):
        g = gear_geometry(p,i)
        y = axis_y(p,i)
        d,k = station(p,i)
        blank = hub_and_bore(p,i,bevel_envelope(g.ra,b,2))
        blank.rotate(V(),Z,orientation(p,i))
        skin = transform(blank,p,i,drive).common(plane)
        if i==1:
            mesh_y = gear_geometry(p,0).ra
            keep = rectangle_face([(0,mesh_y,-B),(0,y+g.ra+1,-B),
                                   (0,y+g.ra+1,B),(0,mesh_y,B)])
            skin = skin.common(keep)
        clip = rectangle_face([(0,y-g.rf,-B),(0,y+g.rf,-B),
                               (0,y+g.rf,B),(0,y-g.rf,B)])
        stock = skin.common(clip)
        material.append(stock)
        edges.extend(skin.Edges)
        for t in (y-g.rf,y+g.rf):
            edges.append(Part.makeLine(V(0,t,-b/2),V(0,t,b/2)))
        for start,end,r in ((-B/2,B/2,d/2),(B/2,B/2+SHAFT_EXTENSION,d*(.6 if i==0 else .5))):
            points=[(0,y-r,start),(0,y+r,start),(0,y+r,end),(0,y-r,end)]
            edges.extend(rectangle_face(points).Edges)
        if i==0:
            shape = capsule(k,0,1)
            key_plane = rectangle_face([(0,-k.width,-B),(0,k.width,-B),
                                        (0,k.width,B),(0,-k.width,B)])
            section = shape.common(key_plane)
            section.translate(V(0,y,0))
            edges.extend(section.Edges)
        else:
            top = y+d/2+k.height-k.t1
            base = y+d/2-k.t1
            edges.extend(rectangle_face([(0,base,-k.length/2),(0,top,-k.length/2),
                                        (0,top,k.length/2),(0,base,k.length/2)]).Edges)
    return Part.makeCompound(edges),material


def local_end_material(p,drive):
    d,k=station(p,1)
    center=V(0,axis_y(p,1),0)
    local_direction=location(p,1,drive).Rotation.multVec(
        App.Rotation(Z,orientation(p,1)).multVec(V(1,0,0)))
    c=center+local_direction*(d/2+k.t2)
    angles=[tau*i/48 for i in range(48)]
    radii=[13+.55*sin(5*t)+.22*cos(8*t) for t in angles]
    points=[c+V(r*cos(t),r*sin(t),0) for t,r in zip(angles,radii)]
    curve=Part.BSplineCurve()
    curve.interpolate(Points=points,PeriodicFlag=True)
    boundary=curve.toShape()
    disk=Part.Face(Part.Wire(boundary))
    return c,boundary,disk


class ProjectionGeometry:
    def __init__(self,mode):
        self.mode=mode

    def execute(self,obj):
        p=parameters(obj.Input)
        drive=obj.Input.Drive.Value
        shape = (section_geometry(p,drive)[0] if self.mode=="section"
                 else end_geometry(p,drive,self.mode=="real"))
        if self.mode=="real":
            _,_,disk=local_end_material(p,drive)
            shape=Part.makeCompound([piece for edge in shape.Edges for piece in edge.cut(disk).Edges])
        obj.Shape=shape

    def dumps(self):
        return self.mode

    def loads(self,state):
        self.mode=state


def source(doc,state,name,mode):
    obj=doc.addObject("Part::FeaturePython",name)
    obj.addProperty("App::PropertyLink","Input")
    obj.Input=state.Input
    obj.Proxy=ProjectionGeometry(mode)
    obj.Visibility=False
    return obj
