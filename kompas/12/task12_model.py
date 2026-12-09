"""Parameterized gear and associative TechDraw projection geometry."""
from dataclasses import asdict
from math import cos, pi, sin, sqrt

import FreeCAD as App
import Part

from task12_math import Geometry
from task12_parameters import MATERIAL, Parameters, TITLE
from task12_profile import wire

V = App.Vector


def body(p, g, blank, chamfer=True):
    height = p.width
    if not (p.bore / 2 < p.recess_inside / 2 < p.recess_outside / 2 < g.rf
            and 0 < 2 * p.recess_depth < height):
        raise ValueError("Некорректные размеры тела колеса")
    if chamfer:
        c = p.chamfer
        envelope = Part.makeCylinder(g.ra, height - 2*c, V(0, 0, c)).fuse([
            Part.makeCone(g.ra-c, g.ra, c),
            Part.makeCone(g.ra, g.ra-c, c, V(0, 0, height-c)),
        ])
        blank = blank.common(envelope)
    for start in (0, height - p.recess_depth):
        outside = Part.makeCylinder(p.recess_outside/2, p.recess_depth, V(0, 0, start))
        inside = Part.makeCylinder(p.recess_inside/2, p.recess_depth, V(0, 0, start))
        blank = blank.cut(outside.cut(inside))
    bore = Part.makeCylinder(p.bore/2, height)
    key = Part.makeBox(p.bore/2+p.key_depth, p.key_width, height, V(0, -p.key_width/2, 0))
    corners = [edge for edge in key.Edges
               if abs(edge.CenterOfMass.x-(p.bore/2+p.key_depth)) < 1e-6
               and edge.BoundBox.ZLength > height-1e-6]
    key = key.makeFillet(p.key_radius, corners)
    cutters = [bore, key]
    for index in range(p.holes):
        angle = 2*pi*index/p.holes
        r = p.hole_pitch_diameter / 2
        cutters.append(Part.makeCylinder(p.hole_diameter/2, height-p.recess_depth*2,
                                         V(r*cos(angle), r*sin(angle), p.recess_depth)))
    return blank.cut(cutters).removeSplitter()


def parameters(obj):
    return Parameters(**{name: getattr(obj, name) for name in asdict(Parameters())})


class Gear:
    def execute(self, obj):
        p = parameters(obj)
        g = Geometry(p)
        profile, _ = wire(g)
        solid = body(p, g, Part.Face(profile).extrude(V(0, 0, p.width)))
        assert solid.isValid() and len(solid.Solids) == 1
        obj.Shape = solid
        obj.MassKg = solid.Volume * p.density * 1e-9

    def dumps(self):
        return None

    def loads(self, state):
        return None


def gear(doc):
    obj = doc.addObject("Part::FeaturePython", "Gear")
    obj.Label = TITLE
    for name, value in asdict(Parameters()).items():
        obj.addProperty("App::PropertyInteger" if name in ("teeth", "holes") else
                        "App::PropertyFloat", name, "Параметры")
        setattr(obj, name, value)
    obj.addProperty("App::PropertyString", "MaterialDesignation", "Материал")
    obj.MaterialDesignation = MATERIAL
    obj.addProperty("App::PropertyFloat", "MassKg", "Материал")
    obj.setEditorMode("MassKg", 1)
    obj.Proxy = Gear()
    doc.recompute()
    assert not obj.Shape.isNull()
    return obj


class ConventionalView:
    def __init__(self, mode):
        self.mode = mode

    def execute(self, obj):
        p = parameters(obj.Source)
        g = Geometry(p)
        if self.mode == "plan":
            obj.Shape = body(p, g, Part.makeCylinder(g.ra, p.width), False)
        else:
            envelope = body(p, g, Part.makeCylinder(g.ra, p.width))
            corners = [V(x, 0, z) for x, z in
                       ((-g.ra-1, -1), (g.ra+1, -1), (g.ra+1, p.width+1), (-g.ra-1, p.width+1))]
            section = envelope.common(Part.Face(Part.makePolygon(corners + corners[:1])))
            obj.Shape = section

    def dumps(self):
        return self.mode

    def loads(self, state):
        self.mode = state


def projection_source(doc, source, name, mode):
    obj = doc.addObject("Part::FeaturePython", name)
    obj.addProperty("App::PropertyLink", "Source", "Проекция")
    obj.Source = source
    obj.Proxy = ConventionalView(mode)
    doc.recompute()
    assert not obj.Shape.isNull()
    obj.Visibility = False
    return obj
