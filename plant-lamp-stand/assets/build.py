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
RECESS_RADIUS = 35.
RECESS_DEPTH = 1.
SOCKET_RADIUS = 4.1
POST_RADIUS = SOCKET_RADIUS + 2.
SOCKET_DEPTH = 21.
CABLE_RADIUS = 1.5
CLIP_WALL = 2.
CLIP_Z = BASE_HEIGHT + CLIP_WALL + CABLE_RADIUS
CLIP_LENGTH = 4.
POST_Y = (POST_RADIUS + 3. + CLIP_LENGTH/2)/2
CLIP_Y = -POST_Y
POST_X = CLIP_X = -math.sqrt((BASE_RADIUS-15.)**2 - POST_Y**2)
THROAT = 2.5
ROOT_RADIUS = 1.
END_RADIUS = .5
TIP_Z = 2.
STEM = "plant-lamp-stand"


def arc(x, z, radius, start, end, count):
    return [(x + radius*math.cos(t), z + radius*math.sin(t))
            for t in np.linspace(math.radians(start), math.radians(end), count+1)]


def loft(sections):
    """Join matching counterclockwise profiles in order of increasing height."""
    n = len(sections[0][1])
    vertices = [(x,y,z) for z,profile in sections for x,y in profile]
    faces = md.triangulate([np.array(sections[0][1])])[:,::-1].tolist()
    for k in range(len(sections)-1):
        for i in range(n):
            a,b = k*n+i,k*n+(i+1)%n
            faces.extend([(a,b,b+n),(a,b+n,a+n)])
    faces.extend((md.triangulate([np.array(sections[-1][1])])+len(vertices)-n).tolist())
    return mesh(vertices,faces)


def clip_profile(inset):
    tip = CLIP_WALL/2
    cx = THROAT/2 + tip
    # Common tangent between the curved shoulder and the semicircular tip.
    sx,sz = CABLE_RADIUS-tip,.5
    dx,dz = cx-sx,TIP_Z-sz
    angle = math.degrees(math.atan2(dz,dx)-math.acos(CLIP_WALL/math.hypot(dx,dz)))
    side = [(CABLE_RADIUS+CLIP_WALL-inset,BASE_HEIGHT-CLIP_Z+.25),
            *arc(sx,sz,tip+CLIP_WALL-inset,0,angle,8),
            *arc(cx,TIP_Z,tip-inset,angle,180,48),
            *arc(cx,TIP_Z,tip-inset,180,180+angle,8)[1:],
            *arc(sx,sz,tip+inset,angle,0,8)]
    radius = (CABLE_RADIUS+inset)/math.cos(math.pi/192)
    cradle = arc(0,0,radius,-90/96,-180+90/96,95)
    return side + cradle + [(-x,z) for x,z in reversed(side)]


def clip():
    half = CLIP_LENGTH/2
    x = CABLE_RADIUS+CLIP_WALL-END_RADIUS
    y = half-END_RADIUS
    end = [(pos,clip_profile(END_RADIUS-r)) for pos,r in arc(y,0,END_RADIUS,90,0,12)]
    body = loft([(-pos,p) for pos,p in reversed(end)]+end).rotate((90,0,0))
    # Expand all four rounded corners continuously into the platform.
    foot = []
    for extra,z in arc(ROOT_RADIUS,ROOT_RADIUS,ROOT_RADIUS,-90,-180,16):
        rim = []
        for a,b,start in [(x,y,0),(-x,y,90),(-x,-y,180),(x,-y,270)]:
            rim.extend(arc(a,b,END_RADIUS+extra,start,start+90,12))
        foot.append((z,rim))
    return (body.translate((0,0,CLIP_Z)) + loft(foot).translate((0,0,BASE_HEIGHT))).translate((CLIP_X,CLIP_Y,0))


def model():
    r = BASE_RADIUS
    b = BASE_HEIGHT
    p = POST_RADIUS
    top = b + SOCKET_DEPTH
    # Circumscribe the bore so the facets never narrow the nominal opening.
    bore = SOCKET_RADIUS/math.cos(math.pi/192)
    base = md.CrossSection([[(0,0),(r-.4,0),(r,.4),*arc(r-1,b-1,1,0,90,16),(0,b)]]).revolve(384)
    lip = .8
    post = md.CrossSection([[(bore,b-.2),(p+ROOT_RADIUS,b-.2),
                             *arc(p+ROOT_RADIUS,b+ROOT_RADIUS,ROOT_RADIUS,-90,-180,16),
                             *arc(p-lip,top-lip,lip,0,90,16),
                             *arc(bore+lip,top-lip,lip,90,180,16)]]).revolve(192)
    recess = md.Manifold.cylinder(RECESS_DEPTH+.2,RECESS_RADIUS,RECESS_RADIUS,384).translate((0,0,-.2))
    return (base - recess) + post.translate((POST_X,POST_Y,0)) + clip()


def measure(solid):
    assert len(solid.decompose())==1
    assert np.allclose(solid.bounding_box(),(-45,-45,0,45,45,26))
    hits = solid.ray_cast((POST_X,POST_Y,30),(POST_X,POST_Y,-1))
    assert np.allclose([hit.position[2] for hit in hits],[5,1])
    def widths(x,y,z,span):
        hits = solid.ray_cast((x-span,y,z),(x+span,y,z))
        return np.array([hit.position[0]-x for hit in hits])
    assert np.allclose(widths(0,0,.5,46),[-45,-35,35,45],atol=.001)
    for z in [6.1,15.,25.1]:
        assert np.allclose(widths(POST_X,POST_Y,z,9),[-6.1,-4.1,4.1,6.1],atol=.001)
    z = CLIP_Z
    for offset in (-1.,0.,.4):
        inner = math.sqrt(1.5**2-min(offset,0)**2)
        assert np.allclose(widths(CLIP_X,CLIP_Y,z+offset,4),[-3.5,-inner,inner,3.5],atol=.001)
    mouth = widths(CLIP_X,CLIP_Y,z+TIP_Z,4)
    assert np.allclose(mouth[1:3],[-1.25,1.25],atol=.001)
    ends = solid.ray_cast((CLIP_X+2.5,CLIP_Y-3,z),(CLIP_X+2.5,CLIP_Y+3,z))
    assert np.allclose([hit.position[1] for hit in ends],[-7.55,-3.55],atol=.001)
    assert np.allclose([math.hypot(POST_X,POST_Y),math.hypot(CLIP_X,CLIP_Y)],[30,30])
    floor = solid.ray_cast((CLIP_X,CLIP_Y,15),(CLIP_X,CLIP_Y,-1))
    assert np.allclose([hit.position[2] for hit in floor],[7,1],atol=.001)
    pin = md.Manifold.cylinder(30,4,4,160).translate((POST_X,POST_Y,5))
    wire = md.Manifold.cylinder(CLIP_LENGTH+2,1.5,1.5,160).rotate((90,0,0)).translate((CLIP_X,CLIP_Y+CLIP_LENGTH/2+1,z))
    print("Gauge overlap mm³", (pin ^ solid).volume(), (wire ^ solid).volume())
    assert (pin ^ solid).volume()<.0001 and (wire ^ solid).volume()<.0001


def build(executable):
    part = model().to_mesh64()
    stl = ROOT/(STEM+".stl")
    ams.write_binary_stl(stl,part.vert_properties[:,:3],part.tri_verts)
    measure(mesh(*ams.read_stl(stl)))
    project = ROOT/(STEM+".3mf")
    process = dict(sparse_infill_density="15%",top_shell_layers="6",bottom_shell_layers="6",
                   top_shell_thickness="0.96")
    package(executable,project,("white",),{"Plant lamp stand":{"Stand":(stl,1)}},process_overrides=process)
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
            assert b"; FEATURE: Support" in code, "Missing support under recess"
            print(info,warnings,flush=True)
            report = dict(weight_g=float(info["weight"]),seconds=int(info["prediction"]),
                          layer_height_mm=float(settings["layer_height"]),warnings=warnings,
                          support_paths=b"; FEATURE: Support" in code)
            (ROOT/"assets/slice.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    build(Path(sys.argv[1]).resolve())
