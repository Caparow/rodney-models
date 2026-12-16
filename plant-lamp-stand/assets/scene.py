"""Create the editable scene and matched views from the exported STL."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/"modular-shelf-bracket/assets/scripts"))
from ams_export import read_stl

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = .001
scene.unit_settings.length_unit = "MILLIMETERS"
v,f = read_stl(root/"plant-lamp-stand.stl")
mesh = bpy.data.meshes.new("Stand")
mesh.from_pydata(v.tolist(),[],f.tolist())
mesh.update()
stand = bpy.data.objects.new("Plant lamp stand",mesh)
scene.collection.objects.link(stand)
for face in mesh.polygons:
    face.use_smooth=True
mesh.set_sharp_from_angle(angle=.55)
mat=bpy.data.materials.new("Sage PLA")
mat.diffuse_color=(.20,.45,.37,1)
stand.data.materials.append(mat)
scene.world=bpy.data.worlds.new("Soft white")
scene.world.color=(.72,.77,.78)
scene.render.engine="CYCLES"
scene.cycles.samples=14
scene.cycles.use_denoising=True
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
for loc,power,size in [((-40,-60,90),165000,65),((40,60,65),90000,50),((-70,-30,-40),110000,35)]:
    bpy.ops.object.light_add(type="AREA",location=loc)
    light=bpy.context.object
    light.data.energy=power
    light.data.shape="DISK"
    light.data.size=size
    light.rotation_euler=(-Vector(loc)).to_track_quat("-Z","Y").to_euler()
for name,target,offset,width,w,h in [
        ("top",(0,0,0),(0,0,130),101,800,800),
        ("bottom",(0,0,0),(0,-45,-130),101,800,800),
        ("clip",(-29.48,-5.55,8.25),(16,-100,11),13,850,590),
        ("stand",(0,0,4),(48,-103,84),109,1100,820)]:
    bpy.ops.object.camera_add(location=Vector(target)+Vector(offset))
    cam=scene.camera=bpy.context.object
    cam.name=name
    cam.data.type="ORTHO"
    cam.data.ortho_scale=width
    cam.rotation_euler=(-Vector(offset)).to_track_quat("-Z","Y").to_euler() if name!="top" else (0,0,0)
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(root/"preview"/(name+".png"))
    bpy.ops.render.render(write_still=True)
scene.render.filepath="//preview/stand.png"
bpy.ops.object.select_all(action="DESELECT")
stand.select_set(True)
bpy.context.view_layer.objects.active=stand
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            area.spaces.active.region_3d.view_distance=130
            area.spaces.active.region_3d.view_location=(0,0,5)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/"plant-lamp-stand.blend"),compress=True)
