"""Shared input values for the six components and both TechDraw sheets."""
from dataclasses import dataclass

DOCUMENT = "13.25945.00"
TITLE = "Зацепление зубчатое"
NAMES = {1:"Шестерня",2:"Колесо зубчатое",3:"Вал шестерни. Фрагмент",
         4:"Вал колеса зубчатого. Фрагмент",7:"Шпонка колеса",8:"Шпонка шестерни"}
POSITIONS = tuple(NAMES)
MATERIALS = {1:("Сталь 40Х ГОСТ 4543-2016",7820),2:("Сталь 40Х ГОСТ 4543-2016",7820),
             3:("Сталь 45 ГОСТ 1050-2013",7850),4:("Сталь 45 ГОСТ 1050-2013",7850),
             7:("Сталь для шпонок ГОСТ 8787-68",7850),8:("Сталь для шпонок ГОСТ 8787-68",7850)}
KEY_LENGTHS = (12,14,16,18,20,22,25,28,32,36,40,45,50)
GEAR_CHAMFER = 2.
SHAFT_EXTENSION = 12.
PITCH_BACKLASH = .08

@dataclass(frozen=True)
class Parameters:
    module: float = 3.
    pinion_teeth: int = 25
    gear_teeth: int = 40
    pinion_shaft: float = 20.
    gear_shaft: float = 25.
    width_coefficient: float = 9.
    pressure_angle: float = 20.
