"""Analytical mesh geometry and the applicable rows of the key standard."""
from dataclasses import dataclass
from math import acos, cos, degrees, gcd, pi, radians, sin, sqrt
from types import SimpleNamespace

from task12_math import Geometry, rotate
from task13_parameters import KEY_LENGTHS, PITCH_BACKLASH

@dataclass(frozen=True)
class Key:
    width: float
    height: float
    t1: float
    t2: float
    length: float
    execution: int
    chamfer: float

    @property
    def designation(self):
        prefix = "" if self.execution == 1 else f"{self.execution}-"
        return f"Шпонка {prefix}{self.width:g}×{self.height:g}×{self.length:g} ГОСТ 23360-78"


def key(diameter,module,execution):
    if 17 < diameter <= 22:
        section = (6,6,3.5,2.8)
    elif 22 < diameter <= 30:
        section = (8,7,4.,3.3)
    else:
        raise ValueError(f"Ø{diameter:g}: требуется назначить другую строку ГОСТ 23360-78.")
    lengths = [x for x in KEY_LENGTHS if 8*module <= x <= 11*module-2 and x>=28]
    if not lengths:
        raise ValueError("Нет проверенной стандартной длины шпонки.")
    return Key(*section,lengths[0],execution,.3)


def gear_geometry(p,index):
    teeth = (p.pinion_teeth,p.gear_teeth)[index]
    return Geometry(SimpleNamespace(teeth=teeth,module=p.module,pressure_angle=p.pressure_angle))


class WorkingProfile:
    """Rotate each original flank and transition inward by half the thinning angle."""
    def __init__(self,nominal):
        self.nominal = nominal
        self.delta = PITCH_BACKLASH/(4*nominal.r)
        self.root_angle = nominal.root_angle-self.delta
        self.tip_angle = nominal.tip_angle-self.delta

    def __getattr__(self,name):
        return getattr(self.nominal,name)

    def involute(self,t):
        return rotate(self.nominal.involute(t),-self.delta)

    def fillet(self,t):
        return rotate(self.nominal.fillet(t),-self.delta)


def metrics(p):
    pinion, wheel = [gear_geometry(p,i) for i in range(2)]
    a = pinion.r+wheel.r
    alpha = radians(p.pressure_angle)
    add = [sqrt(g.ra**2-g.rb**2) for g in (pinion,wheel)]
    contact = sum(add)-a*sin(alpha)
    base_pitch = pi*p.module*cos(alpha)
    profile_join = [(g.rb*g.t0) for g in (pinion,wheel)]
    reserve = [a*sin(alpha)-add[1]-profile_join[0],
               a*sin(alpha)-add[0]-profile_join[1]]
    assert min(reserve)>0
    return dict(center=a,ratio=wheel.p.teeth/pinion.p.teeth,pitch=pi*p.module,
                base_pitch=base_pitch,nominal_thickness=pi*p.module/2,
                working_thickness=pi*p.module/2-PITCH_BACKLASH/2,
                radial_clearance=.25*p.module,contact_length=contact,contact_ratio=contact/base_pitch,
                undercut_limit=2/sin(alpha)**2,involute_contact_reserve=reserve,
                full_repeat=[wheel.p.teeth//gcd(wheel.p.teeth,pinion.p.teeth),
                             pinion.p.teeth//gcd(wheel.p.teeth,pinion.p.teeth)],
                gears=[dict(teeth=g.p.teeth,reference=2*g.r,tip=2*g.ra,root=2*g.rf,base=2*g.rb,
                            tip_pressure=degrees(acos(g.rb/g.ra)),
                            root_involute_defined=g.rf>=g.rb) for g in (pinion,wheel)])


def rotations(p,drive):
    return 90.+drive, -90.+180./p.gear_teeth-drive*p.pinion_teeth/p.gear_teeth
