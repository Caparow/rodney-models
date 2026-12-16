"""Round the exposed bracket edges and export the core on its side, in millimeters."""
from pathlib import Path
import hashlib
import json
import math
import ams_export as ams

import manifold3d as md
import numpy as np
from orientation import RAIL_WIDTH, SHELF_GAP, DETENT_X

ROOT = Path(__file__).resolve().parents[2]

OUT = ROOT
ASSETS = ROOT/"bracket/assets/mechanical"

STEM_WIDTH = 15.
CLEARANCE = .15
KEY_HEIGHT = .40
TAB_ROOT = 11.
TAB_END = DETENT_X+1.6
TAB_TOP = -1.4
TAB_EDGE = RAIL_WIDTH/2+CLEARANCE
NOTCH_DEPTH = .55
RECEIVER_HALF_WIDTH = 10.50
BRIDGE_START = 30.30
BRIDGE_END = 33.
RAIL_BOTTOM = -8.8


def mesh(v, f):
    solid = md.Manifold(md.Mesh64(np.ascontiguousarray(v, dtype=float),
                                  np.ascontiguousarray(f, dtype=np.uint64)))
    if solid.status() != md.Error.NoError:
        raise ValueError(str(solid.status()))
    return solid


def reference(name):
    v, f = ams.read_stl(ROOT/"bracket/assets/mechanical"/(name+".stl"))
    return mesh(v*[1,-1,-1],f)


def block(low, high):
    return md.Manifold.cube(np.subtract(high,low)).translate(low)


def rounded_prism(outline, low, high, radius):
    inset = md.CrossSection([outline]).offset(-radius, md.JoinType.Miter)
    middle = inset.extrude(high-low-2*radius).translate((0,0,low+radius))
    return middle.minkowski_sum(md.Manifold.sphere(radius,64))


WALL = 3.
EDGE = .30


def rail_body(rounded):
    half = RAIL_WIDTH/2
    stem_half = STEM_WIDTH/2
    def prism(outline, low, high, radius):
        if rounded:
            return rounded_prism(outline,low,high,radius)
        return md.CrossSection([outline]).extrude(high-low).translate((0,0,low))
    wall = prism([(0,-half),(WALL,-half),(WALL,half),(0,half)],-30,0,EDGE)
    stem = prism([(0,-stem_half),(30,-stem_half),(30,stem_half),(0,stem_half)],-WALL,0,EDGE)
    inner = stem_half-WALL
    rail = prism([(0,inner),(30,inner),(30,stem_half),(0,stem_half)],-2*WALL,0,EDGE)
    ledge = prism([(0,inner),(30,inner),(30,half),(0,half)],-2*WALL,-WALL,EDGE)
    rib = across_y([(2,-5),(2,-19.98),(16.98,-5)],inner,stem_half)
    side = rail+ledge+rib
    body = wall+stem+side+side.mirror((0,1,0))
    def countersink(thickness):
        # Circumscribe the nominal circular bore so the screw gauge clears every facet.
        scale = 1/math.cos(math.pi/128)
        seat = -thickness+.35
        rim, bore = 4.25*scale, 2.15*scale
        profile = md.CrossSection([[(0,-2),(rim,-2),(rim,0),(bore,2.1),(bore,12),(0,12)]])
        return profile.revolve(128).translate((0,0,seat))
    return body-countersink(WALL).translate((20,0,0))-countersink(WALL).rotate((0,-90,0)).translate((0,0,-20))


def across_y(outline, low, high):
    return md.CrossSection([outline]).extrude(high-low).rotate((90,0,0)).translate((0,high,0))


def rail_pair(outline, inner, outer):
    return across_y(outline,inner,outer)+across_y(outline,-outer,-inner)


def flange_cuts():
    x=DETENT_X
    floor=-WALL-NOTCH_DEPTH
    # Each notch opens to the outer edge of the ledge and is visible from above.
    return rail_pair([(x-1.60,-WALL+1),(x-1.60,-WALL),(x-1.15,floor),(x+1.15,floor),
                      (x+1.60,-WALL),(x+1.60,-WALL+1)],STEM_WIDTH/2,RAIL_WIDTH/2+.2)


def receiver_parts():
    half=RAIL_WIDTH/2+CLEARANCE
    stem=STEM_WIDTH/2+CLEARANCE
    roof=-WALL
    x=DETENT_X
    keys=rail_pair([(x-1.10,roof+.05),(x-1.10,roof),(x-.50,roof-KEY_HEIGHT),
                    (x+.50,roof-KEY_HEIGHT),(x+1.10,roof),(x+1.10,roof+.05)],7.75,8.90)
    entry=-.6
    void=block((entry,-stem,-14),(BRIDGE_START,stem,1))
    void+=block((entry,-half,-14),(BRIDGE_START,half,roof))
    void+=block((entry-.1,-half,-31),(5.55,half,1))
    for side in (-1,1):
        lo,hi=sorted((side*5.00,side*8.60))
        void+=across_y([(entry,-23.0),(16.0,-6.40),(entry,-6.40)],lo,hi)
    # Free the sides and tip of each tongue and leave lift space beneath the shelf.
    for side in (-1,1):
        def slot(start,end,inner,outer,bottom):
            lo,hi=sorted((side*inner,side*outer))
            return block((start,lo,bottom),(end,hi,1))
        void+=slot(TAB_ROOT,TAB_END+.7,TAB_EDGE,TAB_EDGE+.55,roof)
        void+=slot(TAB_END,TAB_END+.7,stem,TAB_EDGE,roof)
        void+=slot(TAB_ROOT,TAB_END,stem,TAB_EDGE,TAB_TOP)
    void-=keys
    void+=block((entry,-RECEIVER_HALF_WIDTH,-13.25),(BRIDGE_END,RECEIVER_HALF_WIDTH,RAIL_BOTTOM))
    void+=block((BRIDGE_START,-RECEIVER_HALF_WIDTH,-13.25),(BRIDGE_END,RECEIVER_HALF_WIDTH,-2.55))
    rails=block((.35,-RECEIVER_HALF_WIDTH,RAIL_BOTTOM),(BRIDGE_END,RECEIVER_HALF_WIDTH,-SHELF_GAP))-void
    return void,rails,keys


def write_part(path, solid, rotate):
    data = solid.to_mesh64()
    return ams.write_binary_stl(path,rotate(data.vert_properties[:,:3]),data.tri_verts)["validation"]


def bracket_print(v):
    return np.column_stack((v[:,0],-v[:,2],v[:,1]+RAIL_WIDTH/2))


def read_bracket():
    v,f = ams.read_stl(OUT/"bracket/bracket-v1.stl")
    return mesh(np.column_stack((v[:,0],v[:,2]-RAIL_WIDTH/2,-v[:,1])),f)


def main():
    cuts = flange_cuts()
    void,insert,bumps = receiver_parts()
    manifest_path = ASSETS/"asset_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    params = manifest["source_parameters"]
    for old in ("shelf_gap","vertical_play","free_clearance_below_keys","bump_width","bump_abs_y","bump_length","bump_tip_abs_y","bump_ellipsoid_length",
                "exposed_bump_length","exposed_bump_vertical_span","bump_z_down","interference",
                "detent_clearance","cantilever_root_x","rail_outer_relief","bridge_floor_thickness",
                "bridge_bottom_z_down","rail_center_open_width","tab_root_x","tab_end_x","tab_width",
                "tab_slot","shell_skin","side_skin"):
        params.pop(old,None)
    params.update(rail_width=RAIL_WIDTH,stem_width=STEM_WIDTH,clearance=CLEARANCE,
                  top=SHELF_GAP,tab_root=TAB_ROOT,tab_end=TAB_END,tab_top=TAB_TOP,bump_height=KEY_HEIGHT,bump_count=2,bump_x=DETENT_X,
                  bump_face="underside of cover lips",seat_depth=NOTCH_DEPTH,
                  key_floor_clearance=NOTCH_DEPTH-KEY_HEIGHT,
                  wall_thickness=WALL,stem_height=WALL,channel_width=9.,tip_chamfer=0.,rail_sidewall=round(RECEIVER_HALF_WIDTH-TAB_EDGE,2),bridge_start_x=BRIDGE_START,
                  bridge_end_x=BRIDGE_END,rail_bottom_z_down=-RAIL_BOTTOM,bridge_top_thickness=2.55-SHELF_GAP,
                  rib_inner=STEM_WIDTH/2-WALL,body_inset=2.0)
    manifest["parts"].pop("core_without_bump_assembly",None)
    manifest["parts"].pop("flex_region_assembly",None)
    for key,solid in (("core_assembly",rail_body(False)-cuts),
                      ("interface_cavity_assembly",void),("receiver_insert_assembly",insert),
                      ("cover_bumps_assembly",bumps)):
        path = ASSETS/(key+".stl")
        validation = write_part(path,solid,lambda v:v*[1,-1,-1])
        manifest["parts"][key]={"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                                "bounds_assembly_mm":validation["bounds_mm"],"mesh_validation":validation}
    manifest_path.write_text(json.dumps(manifest,indent=2)+"\n")
    write_part(OUT/"bracket/bracket-v1.stl",(rail_body(True)-cuts).simplify(.0001),bracket_print)
    assert np.allclose(read_bracket().bounding_box(),(0,-9,-30,30,9,0),atol=1e-5)


if __name__ == "__main__":
    main()
