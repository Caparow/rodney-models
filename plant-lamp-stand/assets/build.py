"""Build and check the option A plant lamp stand in millimeters."""
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import xml.etree.ElementTree as ET

import manifold3d as md
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "modular-shelf-bracket/assets/scripts"))
from bracket import ams, mesh
from plates import metadata, package
from bambu import check_process, native_save

BASE_RADIUS = 45.
BASE_HEIGHT = 5.
POST_X = 15. - BASE_RADIUS
SOCKET_RADIUS = 4.1
POST_RADIUS = SOCKET_RADIUS + 2.
SOCKET_DEPTH = 21.
CABLE_RADIUS = 1.5
CLIP_WALL = 1.
CLIP_Z = BASE_HEIGHT + CLIP_WALL + CABLE_RADIUS
CLIP_LENGTH = 2.
CLIP_X = POST_X
CLIP_Y = -(POST_RADIUS + 3. + CLIP_LENGTH/2)
THROAT = 2.
STEM = "plant-lamp-stand"


def arc(x, z, radius, start, end, count):
    return [(x + radius*math.cos(t), z + radius*math.sin(t))
            for t in np.linspace(math.radians(start), math.radians(end), count+1)]


def clip():
    outer = CABLE_RADIUS + CLIP_WALL
    tip = CLIP_WALL/2
    cx = THROAT/2 + tip
    angle = math.atan(.5)
    start = math.degrees(angle)
    shoulder = CABLE_RADIUS + (tip-(outer-cx)*math.cos(angle))/math.sin(angle)
    side = [(outer,BASE_HEIGHT-CLIP_Z-.2),(outer,shoulder),
            *arc(cx,CABLE_RADIUS,tip,start,180,48),
            *arc(cx,CABLE_RADIUS,tip,180,180+start,12)[1:],
            (CABLE_RADIUS,.5)]
    # Tangent segments keep the full cable diameter clear along the cradle.
    step = 180/96
    cradle = arc(0,0,CABLE_RADIUS/math.cos(math.radians(step/2)),-step/2,-180+step/2,95)
    profile = side + cradle + [(-x,z) for x,z in reversed(side)]
    body = md.CrossSection([profile]).extrude(CLIP_LENGTH).rotate((90,0,0))
    return body.translate((CLIP_X,CLIP_Y+CLIP_LENGTH/2,CLIP_Z))


def model():
    r = BASE_RADIUS
    b = BASE_HEIGHT
    p = POST_RADIUS
    top = b + SOCKET_DEPTH
    # Circumscribe the bore so the facets never narrow the nominal opening.
    bore = SOCKET_RADIUS/math.cos(math.pi/192)
    base = md.CrossSection([[(0,0),(r-.4,0),(r,.4),*arc(r-1,b-1,1,0,90,16),(0,b)]]).revolve(384)
    post = md.CrossSection([[(bore,b-.2),(p,b-.2),
                             *arc(p-.45,top-.45,.45,0,90,10),(bore+.35,top),
                             (bore,top-.35)]]).revolve(192)
    return base + post.translate((POST_X,0,0)) + clip()


def measure(solid):
    assert len(solid.decompose())==1
    assert np.allclose(solid.bounding_box(),(-45,-45,0,45,45,26))
    hits = solid.ray_cast((POST_X,0,30),(POST_X,0,-1))
    assert np.allclose([hit.position[2] for hit in hits],[5,0])
    def widths(x,y,z,span):
        hits = solid.ray_cast((x-span,y,z),(x+span,y,z))
        return np.array([hit.position[0]-x for hit in hits])
    for z in [5.1,15.,25.5]:
        assert np.allclose(widths(POST_X,0,z,9),[-6.1,-4.1,4.1,6.1],atol=.001)
    z = CLIP_Z
    for offset in (-1.,0.,.4):
        inner = math.sqrt(1.5**2-min(offset,0)**2)
        assert np.allclose(widths(CLIP_X,CLIP_Y,z+offset,4),[-2.5,-inner,inner,2.5],atol=.001)
    mouth = widths(CLIP_X,CLIP_Y,z+1.5,4)
    assert np.allclose(mouth[1:3],[-1,1],atol=.001)
    ends = solid.ray_cast((CLIP_X+2,CLIP_Y-2,z),(CLIP_X+2,CLIP_Y+2,z))
    assert np.allclose([hit.position[1] for hit in ends],[-11.1,-9.1],atol=.001)
    floor = solid.ray_cast((CLIP_X,CLIP_Y,15),(CLIP_X,CLIP_Y,-1))
    assert np.allclose([hit.position[2] for hit in floor],[6,0],atol=.001)
    pin = md.Manifold.cylinder(30,4,4,160).translate((POST_X,0,5))
    wire = md.Manifold.cylinder(CLIP_LENGTH+2,1.5,1.5,160).rotate((90,0,0)).translate((CLIP_X,CLIP_Y+CLIP_LENGTH/2+1,z))
    print("Gauge overlap mm³", (pin ^ solid).volume(), (wire ^ solid).volume())
    assert (pin ^ solid).volume()<.0001 and (wire ^ solid).volume()<.0001


def build(executable):
    part = model().to_mesh64()
    stl = ROOT/(STEM+".stl")
    ams.write_binary_stl(stl,part.vert_properties[:,:3],part.tri_verts)
    measure(mesh(*ams.read_stl(stl)))
    project = ROOT/(STEM+".3mf")
    package(executable,project,("white",),{"Plant lamp stand":{"Stand":(stl,1)}},infill_density="15%")
    with TemporaryDirectory(dir=ROOT) as tmp:
        path = Path(tmp)/project.name
        native_save(executable,project,path,"--slice","1")
        with ZipFile(path) as archive:
            settings = check_process(archive)
            assert settings["sparse_infill_density"]=="15%" and settings["sparse_infill_pattern"]=="gyroid"
            plate, = ET.fromstring(archive.read("Metadata/slice_info.config")).findall("plate")
            info = metadata(plate)
            obj, = plate.findall("object")
            assert obj.get("skipped")=="false" and info["outside"]=="false"
            warnings = [w.get("msg") for w in plate.findall("warning")]
            code = archive.read("Metadata/plate_1.gcode")
            assert b"; FEATURE: Outer wall" in code
            assert b"; FEATURE: Support" not in code
            print(info,warnings,flush=True)
            report = dict(weight_g=float(info["weight"]),seconds=int(info["prediction"]),
                          layer_height_mm=float(settings["layer_height"]),warnings=warnings,
                          support_paths=b"; FEATURE: Support" in code)
            (ROOT/"assets/slice.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve())
