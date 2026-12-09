"""Assignment 12 design inputs, in millimetres and degrees."""
from dataclasses import dataclass

DESIGNATION = "12.25945.001"
TITLE = "Колесо зубчатое"
MATERIAL = "Сталь 40Х ГОСТ 4543-2016"


@dataclass(frozen=True)
class Parameters:
    module: float = 2.5
    teeth: int = 24
    width: float = 25
    pressure_angle: float = 20
    bore: float = 12
    key_width: float = 4
    key_depth: float = 1.8
    key_radius: float = 0.1
    recess_outside: float = 40
    recess_inside: float = 20
    recess_depth: float = 8.25
    holes: int = 6
    hole_diameter: float = 7.1
    hole_pitch_diameter: float = 30
    chamfer: float = 1
    density: float = 7820
