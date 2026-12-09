"""Smooth OCC edges for the exact analytical flank and rounded rack envelope."""
import math

import FreeCAD as App
import Part

from task12_math import rotate

V = App.Vector


def sample(function, start, end, intervals):
    return [function(start + (end - start) * i / intervals) for i in range(intervals + 1)]


def arc(radius, start, end):
    return Part.makeCircle(radius, V(), V(0, 0, 1), math.degrees(start), math.degrees(end))


def wire(g):
    fillet = sample(g.fillet, 0, g.fillet_end, 44)
    flank = sample(g.involute, g.t0, g.t1, 44)

    def spline(points):
        curve = Part.BSplineCurve()
        curve.interpolate([V(x, y, 0) for x, y in points])
        return curve.toShape()

    right = (spline(fillet), spline(flank))
    left = tuple(spline([(x, -y) for x, y in points]) for points in (fillet, flank))
    tooth = (*left, arc(g.ra, 2 * math.pi - g.tip_angle, 2 * math.pi + g.tip_angle),
             *right, arc(g.rf, g.root_angle, g.pitch_angle - g.root_angle))
    edges = []
    for index in range(g.p.teeth):
        for edge in tooth:
            copy = edge.copy()
            copy.rotate(V(), V(0, 0, 1), math.degrees(index * g.pitch_angle))
            edges.append(copy)
    ordered, = Part.sortEdges(edges)
    result = Part.Wire(ordered)
    assert result.isClosed() and result.isValid()
    return result, right
