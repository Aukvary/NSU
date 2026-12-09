"""Kinematic placements and links to the six components."""
from task13_calculations import gear_geometry, rotations
from task13_parameters import POSITIONS
from task13_parts import App, V, Z, component, input_object, parameters


def axis_y(p,index):
    return 0 if index==0 else sum(gear_geometry(p,i).r for i in range(2))


def location(p,index,drive):
    return App.Placement(V(0,axis_y(p,index),0),App.Rotation(Z,rotations(p,drive)[index]))


def group_index(pos):
    return 0 if pos in (1,3,8) else 1


class Kinematics:
    def execute(self,obj):
        p = parameters(obj.Input)
        doc = obj.Document
        for pos in POSITIONS:
            link = doc.getObject(f"Component{pos}")
            link.LinkPlacement = location(p,group_index(pos),obj.Input.Drive.Value)
        obj.CenterDistance = axis_y(p,1)
        obj.MassKg = sum(doc.getObject(f"Part{pos}").MassKg for pos in POSITIONS)

    def dumps(self):
        return None

    def loads(self,state):
        pass


def assembly(doc):
    source = input_object(doc)
    for pos in POSITIONS:
        part = component(doc,source,pos)
        link = doc.addObject("App::Link",f"Component{pos}")
        link.setLink(part)
        link.Label = part.Label
        part.Visibility = False
    state = doc.addObject("App::FeaturePython","Transmission")
    state.addProperty("App::PropertyLink","Input")
    state.Input = source
    state.addProperty("App::PropertyLinkList","PhysicalParts")
    state.PhysicalParts = [doc.getObject(f"Part{pos}") for pos in POSITIONS]
    state.addProperty("App::PropertyFloat","CenterDistance")
    state.addProperty("App::PropertyFloat","MassKg")
    state.Proxy = Kinematics()
    doc.recompute()
    return state
