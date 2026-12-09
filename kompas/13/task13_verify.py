"""BRep checks and independent dense mesh-envelope sampling."""
import itertools
import json
from math import cos, radians, sin
from bisect import bisect_left,bisect_right

import Part

from task12_profile import sample
from task13_assembly import axis_y, location
from task13_calculations import WorkingProfile, gear_geometry, metrics, rotations
from task13_parameters import MATERIALS, NAMES, POSITIONS
from task13_parts import V, axial_sizes, parameters, station


def points(g):
    right = (sample(g.fillet,0,g.fillet_end,110) + sample(g.involute,g.t0,g.t1,110)[1:])
    left = [(x,-y) for x,y in right]
    tip = [(g.ra*cos(t),g.ra*sin(t)) for t in
           sample(lambda t:t,-g.tip_angle,g.tip_angle,24)[1:-1]]
    root = [(g.rf*cos(t),g.rf*sin(t)) for t in
            sample(lambda t:t,g.root_angle,g.pitch_angle-g.root_angle,24)[1:-1]]
    return left+tip+list(reversed(right))+root


def crossing_intervals(g,angle,center,ys):
    results = [[] for y in ys]
    tooth = points(g)
    for i in range(g.p.teeth):
        phi = angle+i*g.pitch_angle
        co,si=cos(phi),sin(phi)
        edge=[(x*co-y*si,center+x*si+y*co) for x,y in tooth]
        x,y=tooth[0]
        end=phi+g.pitch_angle
        edge.append((x*cos(end)-y*sin(end),center+x*sin(end)+y*cos(end)))
        for (x1,y1),(x2,y2) in zip(edge,edge[1:]):
            if abs(y2-y1)<1e-12:
                continue
            start=bisect_left(ys,min(y1,y2))
            stop=bisect_left(ys,max(y1,y2))
            dx=(x2-x1)/(y2-y1)
            for k in range(start,stop):
                results[k].append(x1+(ys[k]-y1)*dx)
    return results


def dense_check(p):
    gears=[WorkingProfile(gear_geometry(p,i)) for i in range(2)]
    a=axis_y(p,1)
    lo,hi=a-gears[1].ra,gears[0].ra
    ys=[lo+(hi-lo)*(i+.5)/240 for i in range(240)]
    max_overlap=0.
    for j in range(121):
        turns=360*j/(120*p.pinion_teeth)
        angles=rotations(p,turns)
        first,second=[crossing_intervals(g,radians(angle),center,ys)
                      for g,angle,center in zip(gears,angles,(0,a))]
        for xs,xt in zip(first,second):
            s,t=sorted(xs),sorted(xt)
            for x1,x2 in zip(s[::2],s[1::2]):
                for y1,y2 in zip(t[::2],t[1::2]):
                    max_overlap=max(max_overlap,min(x2,y2)-max(x1,y1))
    return dict(phase_samples=121,transverse_scanlines=240,maximum_sampled_overlap_mm=max_overlap)


def verify(doc,out):
    p=parameters(doc.Parameters)
    solids={i:doc.getObject(f"Component{i}").Shape for i in POSITIONS}
    rows=[]
    for i,s in solids.items():
        assert s.isValid() and len(s.Solids)==1,(i,s)
        rows.append(dict(position=i,name=NAMES[i],material=MATERIALS[i][0],density=MATERIALS[i][1],
                         volume=s.Volume,mass=s.Volume*MATERIALS[i][1]*1e-9,quantity=1))
    pairwise={f"{i}-{j}":solids[i].common(solids[j]).Volume
              for i,j in itertools.combinations(POSITIONS,2)}
    mesh={}
    for frac in (.125,.25,.5,.75,.875):
        shapes=[]
        for i in range(2):
            s=doc.getObject(f"Part{i+1}").Shape.copy()
            s.Placement=location(p,i,360*frac/p.pinion_teeth)
            shapes.append(s)
        mesh[str(frac)]=shapes[0].common(shapes[1]).Volume
    data=metrics(p)
    data.update(mass_kg=sum(r["mass"] for r in rows),components=rows,
                common_volumes_mm3=pairwise,mesh_common_volumes_mm3=mesh,dense_mesh=dense_check(p))
    (out/"13-check.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
    assert max([*pairwise.values(),*mesh.values()])<1e-5, (pairwise,mesh)
    assert data["dense_mesh"]["maximum_sampled_overlap_mm"]<1e-5,data["dense_mesh"]
