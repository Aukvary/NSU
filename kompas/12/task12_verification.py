"""Numerical checks and a diagnostic vector plot of one tooth."""
import json
from math import acos, atan, atan2, cos, degrees, hypot, sin, tan

import Part

from task12_math import Geometry
from task12_model import parameters
from task12_profile import V, sample, wire


def verify(part, out):
    p = parameters(part)
    g = Geometry(p)
    contour, curves = wire(g)
    solid = part.Shape
    assert solid.isValid() and len(solid.Solids) == 1
    assert len(contour.Edges) == 6*p.teeth
    assert all(face.Area > 1e-8 for face in solid.Faces)
    assert abs(solid.BoundBox.ZLength-p.width) < 1e-6
    section_height = p.width/2
    slice_face = solid.common(Part.makePlane(2*g.ra+4,2*g.ra+4,V(-g.ra-2,-g.ra-2,section_height)))
    radii = [edge.Curve.Radius for edge in slice_face.Edges
             if isinstance(edge.Curve, Part.Circle)
             and edge.Curve.Center.sub(V(0,0,section_height)).Length < 1e-7]
    assert sum(abs(radius-g.ra)<1e-6 for radius in radii) == p.teeth
    assert sum(abs(radius-g.rf)<1e-6 for radius in radii) == p.teeth
    errors = []
    for edge, function, start, end in zip(curves, (g.fillet,g.involute),
                                         (0,g.t0),(g.fillet_end,g.t1)):
        errors.append(max(edge.distToShape(Part.Vertex(V(x,y,0)))[0]
                          for x,y in sample(function,start,end,301)))
    t = tan(g.alpha)
    pitch_angle = atan2(*reversed(g.involute(t)))
    assert abs(2*g.r*pitch_angle-g.thickness) < 1e-8
    for fraction in (.25,.5,.75,1):
        radius = g.rb*(1+(g.t0+fraction*(g.t1-g.t0))**2)**.5
        t_actual = (radius**2/g.rb**2-1)**.5
        polar = g.pitch_angle/4 + tan(g.alpha)-g.alpha - (t_actual-atan(t_actual))
        assert hypot(*(a-b for a,b in zip(g.involute(t_actual),
                                         (radius*cos(polar),radius*sin(polar))))) < 1e-9
    join = g.fillet(g.fillet_end)
    root = g.fillet(0)
    def angle_between(a,b):
        return degrees(acos(min(1.0, abs(a.dot(b))/(a.Length*b.Length))))
    fillet, flank = curves
    root_error = angle_between(fillet.tangentAt(fillet.FirstParameter), V(-root[1],root[0],0))
    join_error = angle_between(fillet.tangentAt(fillet.LastParameter), flank.tangentAt(flank.FirstParameter))
    assert max(errors)<.001 and max(root_error,join_error)<.15
    bolt_radius = p.hole_pitch_diameter/2
    web = p.width-2*p.recess_depth
    clear = [bolt_radius-p.hole_diameter/2-p.recess_inside/2,
             p.recess_outside/2-bolt_radius-p.hole_diameter/2,
             2*bolt_radius*sin(g.pitch_angle*p.teeth/(2*p.holes))-p.hole_diameter,
             p.recess_inside/2-hypot(p.bore/2+p.key_depth,p.key_width/2),
             g.rf-p.recess_outside/2, web]
    assert min(clear)>0
    result = {
        "teeth":p.teeth,"tip_radius":g.ra,"base_radius":g.rb,"root_radius":g.rf,
        "half_pitch_flank_angle_rad":pitch_angle,"pitch_thickness_mm":2*g.r*pitch_angle,
        "transition_join_radius":hypot(*g.fillet(g.fillet_end)),
        "curve_errors_mm":errors,"tangency_error_deg":[root_error,join_error],
        "minimum_walls_mm":clear,"volume_mm3":solid.Volume,"mass_kg":part.MassKg,
        "bbox_mm":[solid.BoundBox.XLength,solid.BoundBox.YLength,solid.BoundBox.ZLength],
        "section_tip_circles":sum(abs(radius-g.ra)<1e-6 for radius in radii),
    }
    (out/"12-geometry-check.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result,flush=True)


def diagnostic(part,out):
    g=Geometry(parameters(part))
    colors=("#275cad","#4f823b","#be7732","#a4414d")
    colors_radius=list(zip(colors,(g.rb,g.r,g.ra,g.rf),
                           ("Основная","Делительная","Вершин","Впадин")))
    w,h=900,650
    elements=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
              '<rect width="100%" height="100%" fill="white"/>',
              '<text x="35" y="46" font-family="sans-serif" font-size="26">Эвольвента и огибающая скруглённого инструмента</text>']
    # Preserve physical scale in both axes.
    def path(points):
        return "M" + " L".join(f"{105+(x-g.rf)*61:.3f},{306-y*61:.3f}" for x,y in points)
    for i,(ink,radius,label) in enumerate(colors_radius):
        pts=[(radius*cos(t),radius*sin(t)) for t in (j/750 for j in range(-95,96))]
        elements.append(f'<path d="{path(pts)}" fill="none" stroke="{ink}" stroke-width="2" stroke-dasharray="7 5"/>')
        elements.append(f'<text x="34" y="{542+i*24}" fill="{ink}" font-family="sans-serif" font-size="17">{label}, R {radius:.6f} мм</text>')
    for sign in (-1,1):
        for f,a,b,ink in ((g.fillet,0,g.fillet_end,"#71369c"),(g.involute,g.t0,g.t1,"#17242b")):
            pts=[(x,sign*y) for x,y in sample(f,a,b,120)]
            elements.append(f'<path d="{path(pts)}" fill="none" stroke="{ink}" stroke-width="3"/>')
    for radius,start,end in ((g.ra,-g.tip_angle,g.tip_angle),
                             (g.rf,-.137,-g.root_angle),(g.rf,g.root_angle,.137)):
        pts=sample(lambda t:(radius*cos(t),radius*sin(t)),start,end,30)
        elements.append(f'<path d="{path(pts)}" fill="none" stroke="#17242b" stroke-width="3"/>')
    elements += [
        '<text x="640" y="510" fill="#71369c" font-family="sans-serif" font-size="17">Переход ножки</text>',
        '</svg>']
    (out/"12-tooth-diagnostic.svg").write_text("\n".join(elements),encoding="utf-8")
