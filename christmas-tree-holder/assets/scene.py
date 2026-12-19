"""Build christmas-tree-holder.blend and render matched preview views from exported STLs."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent / "modular-shelf-bracket/assets/scripts"))
from ams_export import read_stl

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = "MILLIMETERS"


def make_pine_material():
    mat = bpy.data.materials.new("Pine Green PLA")
    mat.diffuse_color = (0.18, 0.435, 0.251, 1.0)
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        # Linear RGB calibrated to read as rich pine green (#2E6F40) under Cycles lighting.
        bsdf.inputs["Base Color"].default_value = (0.042, 0.215, 0.082, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.42
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.45
    return mat


def load_half(filename: str, obj_name: str, mat):
    v, f = read_stl(root / filename)
    mesh = bpy.data.meshes.new(obj_name)
    mesh.from_pydata(v.tolist(), [], f.tolist())
    mesh.update()
    obj = bpy.data.objects.new(obj_name, mesh)
    scene.collection.objects.link(obj)
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.set_sharp_from_angle(angle=0.55)
    obj.data.materials.append(mat)
    return obj


mat = make_pine_material()
half_a = load_half("christmas-tree-holder-half-a.stl", "Half A (Front)", mat)
half_b = load_half("christmas-tree-holder-half-b.stl", "Half B (Back)", mat)

# Bright studio world background matching plant-lamp-stand style.
world = bpy.data.worlds.new("Studio Light")
if world.node_tree is None:
    world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg is not None:
    bg.inputs["Color"].default_value = (0.86, 0.89, 0.89, 1.0)
    bg.inputs["Strength"].default_value = 0.85
else:
    world.color = (0.78, 0.82, 0.82)
scene.world = world

scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

# Balanced studio area lights covering front portals, interior cavity, top bore, and underside.
lights = [
    ("Key", (90, -140, 145), 320000, 90, (0, 0, 50)),
    ("Fill", (-110, -110, 80), 170000, 85, (0, 0, 50)),
    ("Rim", (70, 130, 110), 140000, 75, (0, 0, 50)),
    ("TopBore", (0, -15, 220), 160000, 60, (0, 0, 20)),
    ("Under", (-50, -90, -120), 220000, 80, (0, 0, 10)),
]
for name, loc, power, size, aim in lights:
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.object
    light.name = f"Light_{name}"
    light.data.energy = power
    light.data.shape = "DISK"
    light.data.size = size
    light.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

preview_dir = root / "preview"
preview_dir.mkdir(parents=True, exist_ok=True)


def render_view(name: str, target, offset, ortho_scale: float, w: int, h: int, *, top_down: bool = False):
    bpy.ops.object.camera_add(location=Vector(target) + Vector(offset))
    cam = scene.camera = bpy.context.object
    cam.name = f"Cam_{name}"
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ortho_scale
    cam.data.clip_start = 1.0
    cam.data.clip_end = 1000.0
    cam.rotation_euler = (0.0, 0.0, 0.0) if top_down else (-Vector(offset)).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.filepath = str(preview_dir / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    return cam


# 1. Assembled 3/4 isometric (front screw portals + top rim).
cam_assembled = render_view("assembled", (0, 0, 50), (78, -135, 62), 126.0, 900, 1100)

# 2. Top-down view (Ø40 cavity, 21 mm opposing boss clear span, Ø20 stem bore).
render_view("top", (0, 0, 50), (0, 0, 160), 58.0, 800, 800, top_down=True)

# 3. Bottom 3/4 view (annular floor, Ø20 stem bore, outer/inner/seam chamfers, full uncropped body).
render_view("bottom", (0, 0, 44), (52, -78, -145), 116.0, 880, 1020)

# 4. Exploded view (Half A at Y = -26, Half B at Y = +10).
half_a.location = (0.0, -26.0, 0.0)
half_b.location = (0.0, 10.0, 0.0)
render_view("exploded", (0, -8, 50), (145, -85, 58), 144.0, 1100, 1000)

# 5. Section / front interior elevation of Half B alone (#o   o# / #     # / #o   o# / ##   ##).
half_a.location = (0.0, 0.0, 0.0)
half_b.location = (0.0, 0.0, 0.0)
half_a.hide_render = True
render_view("section", (0, 11.5, 50), (0, -160, 0), 116.0, 820, 1100)

# Restore assembled pose & active camera before saving the editable .blend file.
half_a.hide_render = False
half_a.location = (0.0, 0.0, 0.0)
half_b.location = (0.0, 0.0, 0.0)
scene.camera = cam_assembled
scene.render.resolution_x = 900
scene.render.resolution_y = 1100
scene.render.filepath = "//preview/assembled.png"

bpy.ops.object.select_all(action="DESELECT")
half_a.select_set(True)
half_b.select_set(True)
bpy.context.view_layer.objects.active = half_a

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_distance = 175
            area.spaces.active.region_3d.view_location = (0, 0, 50)

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "christmas-tree-holder.blend"), compress=True)
