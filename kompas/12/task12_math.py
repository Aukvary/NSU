"""Analytical involute and generated tooth-root coordinates, without FreeCAD."""
from math import atan, atan2, cos, hypot, pi, radians, sin, sqrt, tan


def rotate(point, angle):
    x, y = point
    return x * cos(angle) - y * sin(angle), x * sin(angle) + y * cos(angle)


class Geometry:
    def __init__(self, p):
        self.p = p
        self.alpha = radians(p.pressure_angle)
        self.r = p.module * p.teeth / 2
        self.rb = self.r * cos(self.alpha)
        self.ra = self.r + p.module
        self.rf = self.r - 1.25 * p.module
        self.rho = .38 * p.module
        self.pitch_angle = 2 * pi / p.teeth
        self.pitch = pi * p.module
        self.thickness = self.pitch / 2
        self.inv_alpha = tan(self.alpha) - self.alpha
        self.flank_angle = self.pitch_angle / 4 + self.inv_alpha
        self.fillet_end = pi / 2 - self.alpha
        join = self.fillet(self.fillet_end)
        self.t0 = sqrt((hypot(*join) / self.rb) ** 2 - 1)
        self.t1 = sqrt((self.ra / self.rb) ** 2 - 1)
        self.root_angle = atan2(*reversed(self.fillet(0)))
        self.tip_angle = atan2(*reversed(self.involute(self.t1)))
        if not (0 < self.tip_angle < self.root_angle < self.pitch_angle / 2):
            raise ValueError("Tooth geometry overlaps the next tooth or requires another rack envelope")
        if hypot(*(a-b for a,b in zip(join, self.involute(self.t0)))) > 1e-8:
            raise ValueError("The rack envelope does not join the external involute")
        self.span_teeth = round(p.teeth * self.alpha / pi + .5)
        self.normal = p.module * cos(self.alpha) * (
            pi * (self.span_teeth - .5) + p.teeth * self.inv_alpha
        )

    def involute(self, t):
        x = self.rb * (cos(t) + t * sin(t))
        y = self.rb * (sin(t) - t * cos(t))
        return rotate((x, -y), self.flank_angle)

    def fillet(self, theta):
        # Cutter tip circle, with center inside the cutter material.
        vc = -1.25 * self.p.module + self.rho
        pc = self.thickness / 2 - vc * tan(self.alpha) + self.rho / cos(self.alpha)
        v = vc - self.rho * cos(theta)
        p = pc - self.rho * sin(theta)
        q = v * tan(theta)
        return rotate((self.r + v, q), (p - q) / self.r)
