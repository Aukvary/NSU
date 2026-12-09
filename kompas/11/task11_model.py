"""Nominal Part geometry for assignment 11."""

from itertools import combinations
from math import radians, tan

import Part

from drawing_style import V
from fasteners import HEAD_HEIGHT, bolt as task10_bolt, nut, washer
import task11_parameters as p

TOLERANCE = 1e-5
PIN_DRILL_FLOOR = 2.2
PIN_DRILL_ANGLE = 140
PIN_LEFT_DEPTH = 1.4 * p.D
PIN_LEFT_BOTTOM = p.STACK_THICKNESS - PIN_LEFT_DEPTH
PIN_RIGHT_BOTTOM = 2.4
PIN_TIP_HEIGHT = (p.D / 2) / tan(radians(PIN_DRILL_ANGLE / 2))
SCREW_SLOT_WIDTH = 1.13
SCREW_SLOT_ANGLE = 45
SUNK_SCREW_DIAMETER = 7.4
SUNK_RIVET_DIAMETER = 7.0


def cylinder(diameter, height, z=0):
    return Part.makeCylinder(diameter / 2, height, V(0, 0, z))


def cone(diameter1, diameter2, height, z):
    return Part.makeCone(diameter1 / 2, diameter2 / 2, height, V(0, 0, z))


def placed(shape, x, y, z=0):
    result = shape.copy()
    result.translate(V(x, y, z))
    return result


def cap(diameter, height, z, radius=None):
    """Spherical head with its base on the given station."""
    radius = radius or ((diameter / 2) ** 2 + height ** 2) / (2 * height)
    sphere = Part.makeSphere(radius, V(0, 0, z + height - radius))
    return sphere.common(Part.makeBox(20, 20, height, V(-10, -10, z)))


def reverse(shape):
    result = shape.copy()
    result.rotate(V(), V(1, 0, 0), 180)
    return result


def countersink(outside, inside, surface, upper=True):
    height = (outside - inside) / 2
    if upper:
        return cone(inside, outside, height, surface - height)
    return cone(outside, inside, height, surface)


def tapped_hole(major, pilot, chamfer):
    bore = cylinder(pilot, p.PLATE_THICKNESS)
    # The 45° chamfer is measured from the major thread profile.
    mouth = major + 2 * chamfer
    entry = countersink(mouth, pilot, p.PLATE_THICKNESS)
    return bore.fuse(entry)


SCREW_PITCH = 0.7
SCREW_TIP_CHAMFER = 0.5
ROUND_HEAD_DIAMETER = 7.0
ROUND_HEAD_HEIGHT = 2.8
ROUND_SLOT_DEPTH = 1.8
SUNK_SLOT_DEPTH = 0.95

def external_thread_end(shape, diameter, chamfer, x=0, y=0):
    """Projection envelope with a single main circle at the thread end."""
    top = shape.BoundBox.ZMax
    cover = Part.makeCylinder(diameter / 2, chamfer, V(x, y, top - chamfer))
    return shape.fuse(cover).removeSplitter()


def screw_length(countersunk):
    return p.SUNK_SCREW_LENGTH if countersunk else p.SCREW_LENGTH


def screw_datum(countersunk, installed=False):
    if countersunk and installed:
        return p.STACK_THICKNESS - (p.SCREW_SEAT_DIAMETER - SUNK_SCREW_DIAMETER) / 2
    return p.STACK_THICKNESS


def screw_head_base(countersunk, installed=False):
    datum = screw_datum(countersunk, installed)
    return datum - (SUNK_SCREW_DIAMETER - p.SCREW_D) / 2 if countersunk else datum


def screw_head_blank(countersunk):
    if countersunk:
        return countersink(SUNK_SCREW_DIAMETER, p.SCREW_D, screw_datum(True))
    return cap(ROUND_HEAD_DIAMETER, ROUND_HEAD_HEIGHT, screw_datum(False))


def screw(countersunk, installed=False):
    datum = screw_datum(countersunk)
    tip = datum - screw_length(countersunk)
    base = screw_head_base(countersunk)
    chamfer = SCREW_TIP_CHAMFER
    shank = cone(p.SCREW_D - 2 * chamfer, p.SCREW_D, chamfer, tip).fuse(
        cylinder(p.SCREW_D, base - tip - chamfer, tip + chamfer))
    head = screw_head_blank(countersunk)
    slot_top = datum if countersunk else head.BoundBox.ZMax
    slot_depth = SUNK_SLOT_DEPTH if countersunk else ROUND_SLOT_DEPTH
    slot = Part.makeBox(10, SCREW_SLOT_WIDTH, slot_depth + 0.25,
                        V(-5, -SCREW_SLOT_WIDTH / 2, slot_top - slot_depth))
    slot.rotate(V(), V(0, 0, 1), SCREW_SLOT_ANGLE)
    shape = shank.fuse(head).cut(slot).removeSplitter()
    return placed(shape, 0, 0, screw_datum(countersunk, installed) - datum)


def bolt():
    top = p.STACK_THICKNESS
    tip = top - p.BOLT_LENGTH
    head = reverse(task10_bolt().common(
        Part.makeBox(20, 20, HEAD_HEIGHT, V(-10, -10, -HEAD_HEIGHT))))
    head.rotate(V(), V(0, 0, 1), 30)
    body = cylinder(p.D, p.BOLT_LENGTH - 1, tip + 1)
    body = body.fuse([cone(p.D - 2, p.D, 1, tip), placed(head, 0, 0, top)])
    return body.removeSplitter()


def stud():
    length = p.STUD_INSERTION + p.STUD_LENGTH
    return cylinder(p.D, length - 2, 1).fuse([
        cone(p.D - 2, p.D, 1, 0),
        cone(p.D, p.D - 2, 1, length - 1),
    ]).removeSplitter()


def rivet_blank(kind):
    if kind.factory_head == "round":
        shank = cylinder(p.RIVET_D, kind.length)
        head = cap(7.1, 2.4, kind.length)
    else:
        height = (SUNK_RIVET_DIAMETER - p.RIVET_D) / 2
        shank = cylinder(p.RIVET_D, kind.length - height)
        head = countersink(SUNK_RIVET_DIAMETER, p.RIVET_D, kind.length)
    return shank.fuse(head).removeSplitter()


def rivet(rivet_type):
    """Installed nominal geometry after forming the closing head."""
    top = p.STACK_THICKNESS
    shank = cylinder(p.RIVET_CLEARANCE, top)
    factory_top = top + (SUNK_RIVET_DIAMETER - p.FACTORY_RIVET_SEAT_DIAMETER) / 2
    factory = (cap(7.1, 2.4, top) if rivet_type.factory_head == "round"
               else countersink(SUNK_RIVET_DIAMETER, p.RIVET_CLEARANCE, factory_top))
    closing = (reverse(cap(7.1, 2.4, 0)) if rivet_type.closing_head == "round"
               else countersink(SUNK_RIVET_DIAMETER, p.RIVET_CLEARANCE, 0, upper=False))
    return shank.fuse([factory, closing]).removeSplitter()


PIN_ENTRY_CHAMFER = 1.2


def pin_crown_height():
    radius = p.D / 2
    return p.D - (p.D ** 2 - radius ** 2) ** 0.5


def pin():
    chamfer = PIN_ENTRY_CHAMFER
    crown = pin_crown_height()
    rim = p.PIN_LENGTH - crown
    end = cone(p.D - 2 * chamfer * tan(radians(15)), p.D, chamfer, 0)
    return cylinder(p.D, rim - chamfer, chamfer).fuse(
        [end, cap(p.D, crown, rim, p.D)]).removeSplitter()


def feature(doc, name, label, shape):
    item = doc.addObject("Part::Feature", name)
    item.Label, item.Shape = label, shape
    return item


def set_plate_material(part):
    part.addProperty("App::PropertyString", "MaterialDesignation", "Материал")
    part.addProperty("App::PropertyFloat", "DensityKgPerM3", "Материал")
    part.MaterialDesignation = p.PLATE_MATERIAL
    part.DensityKgPerM3 = p.PLATE_DENSITY


def geometry(doc):
    top = p.STACK_THICKNESS
    thickness = p.PLATE_THICKNESS
    rivets = {rivet_type.position: rivet_type for rivet_type in p.RIVETS}
    shapes = {5: bolt(), 6: screw(False), 7: screw(True, installed=True), 14: stud()}
    shapes.update({pos: rivet(kind) for pos, kind in rivets.items()})
    upper_cut, lower_cut, installed = [], [], []
    expected_threads, contacts = {}, set()

    def attach(pos, x, y, shape, suffix):
        obj = feature(doc, f"Item{pos}_{suffix}", f"Поз. {pos}, X={x:g}, Y={y:g}", placed(shape, x, y))
        obj.addProperty("App::PropertyInteger", "Position", "Спецификация")
        obj.Position = pos
        installed.append((x, y, obj))
        return obj

    for column, (x, positions) in enumerate(zip(p.COLUMN_X, p.COLUMN_POSITIONS)):
        pos = positions[0]
        if pos in (6, 7):
            upper = cylinder(p.SCREW_CLEARANCE, thickness, thickness)
            lower = tapped_hole(p.SCREW_D, p.M4_TAP_DRILL, 0.5)
            if pos == 7:
                upper = upper.fuse(countersink(p.SCREW_SEAT_DIAMETER, p.SCREW_CLEARANCE, top))
        elif pos in rivets:
            upper = cylinder(p.RIVET_CLEARANCE, thickness, thickness)
            lower = cylinder(p.RIVET_CLEARANCE, thickness)
            if rivets[pos].factory_head == "countersunk":
                upper = upper.fuse(countersink(p.FACTORY_RIVET_SEAT_DIAMETER, p.RIVET_CLEARANCE, top))
            if rivets[pos].closing_head == "countersunk":
                lower = lower.fuse(countersink(SUNK_RIVET_DIAMETER, p.RIVET_CLEARANCE, 0, upper=False))
        else:
            upper = cylinder(p.M6_CLEARANCE, thickness, thickness)
            lower = (tapped_hole(p.D, p.M6_TAP_DRILL, 1) if pos == 14
                     else cylinder(p.M6_CLEARANCE, thickness))
        for row, y in enumerate(p.ROW_Y):
            suffix = f"{column}_{row}"
            upper_cut.append(placed(upper, x, y))
            lower_cut.append(placed(lower, x, y))
            item = attach(pos, x, y, shapes[pos], suffix)
            if pos in (6, 7, 14):
                major = p.D if pos == 14 else p.SCREW_D
                expected_threads[frozenset(("Lower", item.Name))] = placed(cylinder(major, thickness), x, y)
            if pos in (5, 6, 7) or pos in rivets:
                contacts.add(frozenset(("Upper", item.Name)))
            if pos in rivets:
                contacts.add(frozenset(("Lower", item.Name)))
            if pos in (5, 14):
                up = pos == 14
                facing = (lambda shape: shape) if up else reverse
                bearing = top if up else 0
                nut_z = bearing + p.WASHER_THICKNESS * (1 if up else -1)
                ring = attach(13, x, y, placed(facing(washer()), 0, 0, bearing), suffix)
                nut_shape = facing(nut())
                nut_shape.rotate(V(), V(0, 0, 1), 30)
                hexnut = attach(8, x, y, placed(nut_shape, 0, 0, nut_z), suffix)
                expected_threads[frozenset((item.Name, hexnut.Name))] = placed(
                    cylinder(p.D, p.NUT_HEIGHT, nut_z if up else nut_z - p.NUT_HEIGHT), x, y)
                contacts.update((frozenset((ring.Name, hexnut.Name)),
                                 frozenset((ring.Name, "Upper" if up else "Lower"))))

    for index, (x, y) in enumerate(p.PIN_CENTERS):
        upper_cut.append(placed(cylinder(p.D, thickness, thickness), x, y))
        lower = cylinder(p.D, thickness)
        if index:
            lower = cylinder(p.D, thickness - PIN_DRILL_FLOOR, PIN_DRILL_FLOOR).fuse(
                cone(0, p.D, PIN_TIP_HEIGHT, PIN_DRILL_FLOOR - PIN_TIP_HEIGHT))
        lower_cut.append(placed(lower, x, y))
        item = attach(15, x, y, placed(pin(), 0, 0, PIN_RIGHT_BOTTOM if index else PIN_LEFT_BOTTOM), str(index))
        contacts.add(frozenset(("Lower", item.Name)))

    plates = [
        feature(doc, name, label, Part.makeBox(p.PLATE_LENGTH, p.PLATE_WIDTH, thickness,
                 V(0, 0, z)).cut(Part.makeCompound(cuts)).removeSplitter())
        for name, label, z, cuts in (
            ("Upper", "1 — Пластина верх", thickness, upper_cut),
            ("Lower", "2 — Пластина низ", 0, lower_cut),
        )
    ]
    for plate in plates:
        set_plate_material(plate)
    contacts.add(frozenset(("Upper", "Lower")))
    actual = plates + [item for _, _, item in installed]
    thread_overlap = verify(actual, expected_threads, contacts)
    volumes = {}
    for part in actual:
        position = getattr(part, "Position", 1 if part.Name == "Upper" else 2)
        volumes[position] = volumes.get(position, 0) + part.Shape.Volume
    # Formed heads represent the assembly envelope, whereas material
    # accounting follows the blanks. No loss of metal is assumed.
    for kind in p.RIVETS:
        formed = volumes[kind.position]
        blanks = sum(item.Position == kind.position for _, _, item in installed) * rivet_blank(kind).Volume
        print(f"Клёпка: поз. {kind.position}, до {blanks:.6f}, после {formed:.6f}, "
              f"разница {blanks - formed:.6f} мм³")
        volumes[kind.position] = blanks
    density_steel = 7850
    density_washer = 7871
    plate_volume = volumes[1] + volumes[2]
    mass = ((sum(volumes.values()) - thread_overlap - volumes[13] - plate_volume) * density_steel
            + plate_volume * p.PLATE_DENSITY + volumes[13] * density_washer) * 1e-9
    for position, volume in sorted(volumes.items()):
        print(f"Масса: поз. {position}, объём {volume:.3f} мм³")
    print(f"Масса: перекрытие {thread_overlap:.3f} мм³, итог {mass:.6f} кг")
    return plates, installed, mass


def verify(actual, expected_threads, contacts):
    thread_overlap = 0
    for item in actual:
        if not item.Shape.isValid() or len(item.Shape.Solids) != 1 or item.Shape.Volume <= 0:
            raise RuntimeError(f"Некорректное тело {item.Label}")
    for first, second in combinations(actual, 2):
        names = frozenset((first.Name, second.Name))
        a, b = first.Shape, second.Shape
        if names in contacts and a.distToShape(b)[0] > TOLERANCE:
            raise RuntimeError(f"Зазор между {first.Label} и {second.Label}")
        if not a.BoundBox.intersect(b.BoundBox):
            continue
        overlap = a.common(b)
        if overlap.Volume <= TOLERANCE:
            if names in expected_threads:
                raise RuntimeError(f"Отсутствует номинальное резьбовое зацепление {names}")
            continue
        envelope = expected_threads.get(names)
        if envelope is None or overlap.cut(envelope).Volume > TOLERANCE:
            raise RuntimeError(f"Недопустимое пересечение {names}, {overlap.Volume:.3g} мм³")
        thread_overlap += overlap.Volume
    upper = [obj.Shape.BoundBox.ZMax for obj in actual if obj.Name.startswith("Item14_")]
    lower = [obj.Shape.BoundBox.ZMin for obj in actual if obj.Name.startswith("Item5_")]
    if abs(max(upper) - min(lower) - p.ASSEMBLY_HEIGHT) > TOLERANCE:
        raise RuntimeError("Нарушена размерная цепь габарита.")
    for part in actual:
        if getattr(part, "Position", None) in (6, 7):
            bounds = part.Shape.BoundBox
            countersunk = part.Position == 7
            length_datum = bounds.ZMax if countersunk else screw_datum(False)
            if (abs(length_datum - bounds.ZMin - screw_length(countersunk)) > TOLERANCE
                    or abs(bounds.ZMin - (screw_datum(countersunk, True) - screw_length(countersunk))) > TOLERANCE):
                raise RuntimeError(f"Длина или положение торца {part.Label} не соответствует сборке.")
    print(f"Проверено {len(actual)} тел, {len(actual)*(len(actual)-1)//2} пар и {len(expected_threads)} резьбовых сопряжений.")
    return thread_overlap
