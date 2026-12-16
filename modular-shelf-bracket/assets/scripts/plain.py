"""A plain rounded cover following the wall leg and shelf rail."""
from sculpt import body_hollow
import studio


def plain(group):
    outline=[(-5,4),(-5,-35),(7,-35),(25,-26),(35,-13),(37,-9),(37,4)]
    count=len(outline)
    vertices=[(x,y,z) for y in (-15.8,15.8) for x,z in outline]
    faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]
    for i in range(count):
        j=(i+1)%count
        faces.append((i,i+count,j+count,j))
    skin=studio.mesh_obj("Rounded corner wedge",vertices,faces,group)
    bevel=skin.modifiers.new("Rounded edges","BEVEL")
    bevel.width=2.4
    bevel.segments=8
    studio.apply(skin,bevel)
    return {"skin":skin,"hollow":body_hollow(skin,group)}
