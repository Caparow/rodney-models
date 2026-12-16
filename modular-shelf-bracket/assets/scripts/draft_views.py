"""Build both draft scenes with isolated and mounted views."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import shutil
import blf
import imbuf
import subprocess
import sys
import bpy
import numpy as np
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import studio
from build import from_print

ROOT=HERE.parents[1]
def render(name,revision):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    studio.SCENE=scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.001
    scene.unit_settings.length_unit="MILLIMETERS"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    folder=ROOT/name/"preview"/(name+"-draft-"+revision)
    folder.mkdir(exist_ok=True)
    if revision!="02":
        for file in ("prompt.txt","reference.png","axes.png"):
            shutil.copyfile(ROOT/name/"preview"/(name+"-draft-02")/file,folder/file)
    original=studio.collection("Original")
    fitted=studio.collection("Fitted")
    mounting=studio.collection("Wall and shelf")
    views=studio.cameras(studio.collection("Studio"),True)
    colors=((1,.16,.012),(.26,.36,.044)) if name=="pumpkin" else ((1,.59,.015),(1,.215,.01))
    with TemporaryDirectory() as tmp:
        subprocess.run(["python3",str(HERE/"draft_shapes.py"),name,tmp,revision],check=True)
        for label,group in [("original",original),("fitted",fitted)]:
            with np.load(Path(tmp)/(label+".npz")) as data:
                for key,color in zip(("body","detail","face"),(*colors,(.016,.009,.014))):
                    obj=studio.mesh_obj(key,data[key].tolist(),data[key+"_faces"].tolist(),group)
                    studio.paint(obj,studio.material(key,color))
                    obj.data.set_sharp_from_angle(angle=np.radians(32))
                    if group==fitted:
                        for poly in obj.data.polygons:
                            if abs(poly.normal.z)>.99999 or abs(poly.normal.x)>.99999:
                                poly.use_smooth=False
    core=from_print(ROOT/"bracket/bracket-v1.stl","Bracket",mounting,True)
    studio.paint(core,studio.material("Bracket",(.12,.27,.39)))
    core.data.set_sharp_from_angle(angle=.55)
    for key,low,high,col in [("Shelf",(-8,-150,0),(59,150,8),(.67,.46,.29)),
                              ("Wall",(-8,-150,-130),(0,150,30),(.54,.47,.4))]:
        studio.box(key,low,high,mounting).data.materials.append(studio.material(key,col))
    scene.render.engine="CYCLES"
    scene.cycles.samples=10
    scene.cycles.use_denoising=True
    scene.render.resolution_x=920
    scene.render.resolution_y=790
    scene.render.resolution_percentage=100
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.22,.27,.30,1)
    for key,direction,span in [("original",(130,0,0),94),("front",(95,0,-95),94),
            ("side",(0,-130,0),76),("receiver",(-86,-80,94),85),
            ("installed",(110,-59,-83),93)]:
        original.hide_render=original.hide_viewport=key!="original"
        fitted.hide_render=fitted.hide_viewport=key=="original"
        mounting.hide_render=mounting.hide_viewport=key!="installed"
        target=Vector((0,0,2 if name=="pumpkin" else 0)) if key=="original" else Vector((20,0,-20))
        cam=views["portrait"] if key=="original" else views[key]
        cam.name=key
        cam.location=target+Vector(direction)
        cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
        cam.data.ortho_scale=span
        scene.camera=cam
        scene.render.filepath=str(folder/(key+".png"))
        bpy.ops.render.render(write_still=True)
    scene.render.filepath="//preview/"+folder.name+"/installed.png"
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.region_3d.view_perspective="CAMERA"
            area.spaces.active.overlay.show_overlays=False
            area.spaces.active.shading.color_type="MATERIAL"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/name/(folder.name+".blend")),compress=True)

def compare(names,revisions):
    width,height=460,395
    header=48
    sheet=imbuf.new(((width+6)*len(revisions)-6,header+(height+6)*len(names)-6))
    with sheet.with_buffer(write=True) as buf:
        a=np.asarray(buf)
        a[:]=(248,246,240,255)
        for row,name in enumerate(reversed(names)):
            for i,revision in enumerate(revisions):
                source=ROOT/name/"preview"/f"{name}-draft-{revision}"/"installed.png"
                img=imbuf.load(str(source))
                img.resize((width,height),method="BILINEAR")
                x,y=(width+6)*i,(height+6)*row
                with img.with_buffer() as data:
                    a[y:y+height,x:x+width]=np.asarray(data)
    blf.size(0,22)
    blf.color(0,.12,.16,.17,1)
    with blf.bind_imbuf(0,sheet):
        for i,revision in enumerate(revisions):
            label="Draft "+revision
            blf.position(0,(width+6)*i+(width-blf.dimensions(0,label)[0])/2,sheet.size[1]-32,0)
            blf.draw_buffer(0,label)
    imbuf.write(sheet,filepath=str(ROOT/"preview"/"draft-comparison.png"))

parser=argparse.ArgumentParser()
parser.add_argument("names",choices=["pumpkin","sun"],nargs="+")
parser.add_argument("--variants",choices=["02","03","04"],nargs="+",default=["02"])
options=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
for revision in options.variants:
    for name in options.names:
        render(name,revision)
if options.variants!=["02"]:
    compare(options.names,list(dict.fromkeys(["02",*options.variants])))
