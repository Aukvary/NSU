"""Расчётные параметры задания 11. Допущения описаны в task11_calculations.md."""

from dataclasses import dataclass

LESSON = 11
GROUP = "25945"
TITLE = "Разъёмные соединения №2"
DOCUMENT_CODE = f"{LESSON}.{GROUP}.00"

D = 6.0
SCREW_D = 4.0
RIVET_D = 4.0
PLATE_WIDTH = 8 * D
PLATE_THICKNESS = D
STACK_THICKNESS = 2 * PLATE_THICKNESS
COLUMN_PITCH = 3 * D
ROW_PITCH = 4 * D
PIN_END_OFFSET = 20.0
LEFT_PIN_TO_COLUMN = 4 * D
RIGHT_COLUMN_TO_PIN = LEFT_PIN_TO_COLUMN  # Принято по симметрии.
COLUMN_POSITIONS = ((6,), (7,), (9,), (10,), (12,), (11,), (14, 8, 13), (5, 8, 13))
COLUMN_X = tuple(
    PIN_END_OFFSET + LEFT_PIN_TO_COLUMN + i * COLUMN_PITCH
    for i in range(len(COLUMN_POSITIONS))
)
PLATE_LENGTH = COLUMN_X[-1] + RIGHT_COLUMN_TO_PIN + PIN_END_OFFSET
ROW_Y = ((PLATE_WIDTH - ROW_PITCH) / 2, (PLATE_WIDTH + ROW_PITCH) / 2)
PIN_CENTERS = ((PIN_END_OFFSET, PLATE_WIDTH / 2),
               (PLATE_LENGTH - PIN_END_OFFSET, PLATE_WIDTH / 2))

SCREW_CLEARANCE = 4.8  # H14
M6_CLEARANCE = 7.0  # H14
RIVET_CLEARANCE = 4.3  # H12, первый ряд
RIVET_CLEARANCE_MAX = RIVET_CLEARANCE + 0.12
M4_TAP_DRILL = 3.30
M6_TAP_DRILL = 4.95
SCREW_LENGTH = 12.0
SUNK_SCREW_LENGTH = 11.0
SCREW_SEAT_DIAMETER = 8.6
FACTORY_RIVET_SEAT_DIAMETER = 6.4
PLATE_MATERIAL = "Ст3сп ГОСТ 380-2005"
PLATE_DENSITY = 7850
BOLT_LENGTH = 22.0
BOLT_THREAD_LENGTH = 18.0
STUD_LENGTH = 20.0  # Без ввинчиваемого конца.
STUD_INSERTION = D
STUD_NUT_THREAD_LENGTH = 15.0
NUT_HEIGHT = 5.2
WASHER_THICKNESS = 1.6
PIN_LENGTH = 12.0  # Одинаковая стандартная длина для обеих посадок.


@dataclass(frozen=True)
class Rivet:
    position: int
    factory_head: str
    closing_head: str
    length: float


RIVETS = (
    Rivet(9, "round", "round", 20.0),
    Rivet(10, "round", "countersunk", 18.0),
    Rivet(11, "countersunk", "countersunk", 18.0),
    Rivet(12, "countersunk", "round", 20.0),
)


def rivet_required_length(closing_head: str) -> float:
    """Расчёт по приложению А ГОСТ Р 70118-2022 для полного пакета."""
    area_ratio = (RIVET_CLEARANCE_MAX / RIVET_D) ** 2
    if closing_head == "round":
        return RIVET_D + area_ratio * STACK_THICKNESS
    if closing_head == "countersunk":
        filling_allowance = (STACK_THICKNESS - 0.8 * RIVET_D) * (area_ratio - 1)
        return STACK_THICKNESS + 0.6 * RIVET_D + filling_allowance
    raise ValueError(f"Unknown closing head: {closing_head}")


ASSEMBLY_HEIGHT = BOLT_LENGTH + STUD_LENGTH - PLATE_THICKNESS
