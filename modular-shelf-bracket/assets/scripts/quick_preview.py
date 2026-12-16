"""Fast sculpt preview: concept quadrants above Workbench renders of the trimmed exterior.

blender -b -P assets/scripts/quick_preview.py -- <cover> <output.png>
Skips the mechanical interface, hollowing, Cycles and checks; use build.py for release geometry.
"""
from importlib import import_module
from pathlib import Path
import sys

import bpy
import imbuf
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import studio

COLORS = {"white": (.9, .89, .86), "black": (.02, .02, .02), "pink": (.92, .45, .62),
          "gold": (.85, .6, .15), "skin": (.9, .89, .86)}
TINT = {"owl": (.72, .42, .3), "plain": (.9, .89, .86)}
DIRECTIONS = {"cloud": (122, -52, -48), "owl": (116, -82, -36),
              "unicorn": (62, -120, -32), "plain": (85, -105, -42)}
PANEL_W, PANEL_H = 600, 450


def trimmed(obj, keep):
    mod = obj.modifiers.new("Trim at wall and shelf", 'BOOLEAN')
    mod.operation, mod.solver, mod.object = 'INTERSECT', 'MANIFOLD', keep
    studio.apply(obj, mod)


def render_views(kind, folder):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    scratch = studio.collection("Construction")
    shown = studio.collection("Preview")
    module = import_module(kind)
    shapes = getattr(module, kind)(scratch)
    keep = studio.box("Keep", (.35, -80, -90), (90, 80, -.35), scratch)
    parts = []
    for key, obj in shapes.items():
        if key == "hollow":
            continue
        copy = studio.duplicate(obj, key, shown)
        trimmed(copy, keep)
        rgb = TINT[kind] if kind in TINT and key == "skin" else COLORS[key]
        copy.color = (*rgb, 1)
        parts.append(copy)
    for obj in scratch.objects:
        obj.hide_render = True
    views = {"installed": DIRECTIONS[kind], "front": (130, 0, 0), "side": (0, -130, 0), "top": (0, 0, 130)}
    return render_parts(parts, views, folder, transparent=False)


def render_parts(parts, views, folder, *, transparent):
    stage = studio.collection("Mount")
    for name, low, high, rgb in [("Shelf", (-6, -90, 0), (64, 90, 6), (.64, .43, .26)),
                                 ("Wall", (-6, -90, -120), (0, 90, 12), (.55, .62, .66))]:
        panel = studio.box(name, low, high, stage)
        panel.color = (*rgb, 1)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light, shading.color_type = 'STUDIO', 'OBJECT'
    shading.show_shadows = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = .9
    scene.render.resolution_x, scene.render.resolution_y = 1000, 790
    scene.world.color = (.24, .28, .30)
    points = np.concatenate([np.asarray([v.co[:] for v in o.data.vertices]) for o in parts])
    target = Vector((points.min(axis=0)+points.max(axis=0))/2)
    data = bpy.data.cameras.new("Preview")
    data.type, data.clip_end = 'ORTHO', 500
    cam = bpy.data.objects.new("Preview", data)
    stage.objects.link(cam)
    scene.camera = cam
    for name, offset in views.items():
        scene.render.film_transparent = transparent and name != "installed"
        cam.location = target+Vector(offset)
        if transparent and name in ("top", "bottom"):
            # Keep +Y to the right and +X down in plan, up underneath.
            from mathutils import Matrix
            sign = 1 if name == "top" else -1
            cam.rotation_euler = Matrix(((0, -sign, 0), (1, 0, 0), (0, 0, sign))).to_euler()
        else:
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
        basis = cam.rotation_euler.to_matrix()
        local = (points-np.asarray(cam.location))@np.asarray(basis)
        lo, hi = local.min(axis=0), local.max(axis=0)
        cam.location += basis@Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, 0))
        data.ortho_scale = (1.32 if name == "installed" else 1.14)*max(hi[0]-lo[0], (hi[1]-lo[1])/.79)
        stage.hide_render = name != "installed"
        for panel in stage.objects:
            panel.hide_render = name != "installed"
        scene.render.filepath = str(folder/(name+".png"))
        bpy.ops.render.render(write_still=True)
    return [folder/(v+".png") for v in views]


def sheet(kind, renders, output):
    out = imbuf.new((4*PANEL_W, 2*PANEL_H))
    with out.with_buffer(write=True) as b:
        np.asarray(b)[:] = (255, 255, 255, 255)
    def place(img, col, row):
        w, h = img.size
        s = min(PANEL_W/w, PANEL_H/h)
        img.resize((max(1, round(w*s)), max(1, round(h*s))), method='BILINEAR')
        w, h = img.size
        x, y = col*PANEL_W+(PANEL_W-w)//2, (1-row)*PANEL_H+(PANEL_H-h)//2
        with out.with_buffer(write=True) as d, img.with_buffer() as src:
            np.asarray(d)[y:y+h, x:x+w] = np.asarray(src)
    concept = HERE.parents[1]/kind/"assets"/(kind+".png")
    if kind == "cloud":
        import cloud
        for col, name in enumerate(("reference","upright-front","tilted-front","installed")):
            place(imbuf.load(str(cloud.REFERENCE.with_name(name+".png"))), col, 0)
    else:
        w, h = imbuf.load(str(concept)).size
        # Concept quadrants: hero, front, side, top (imbuf rows start at the bottom).
        for col, (x0, y0) in enumerate([(0, h//2), (w//2, h//2), (0, 0), (w//2, 0)]):
            q = imbuf.load(str(concept))
            q.crop((x0, y0), (x0+w//2-1, y0+h//2-1))
            place(q, col, 0)
    for col, path in enumerate(renders):
        place(imbuf.load(str(path)), col, 1)
    imbuf.write(out, filepath=str(output))


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    kind, output = sys.argv[sys.argv.index("--")+1:][:2]
    with TemporaryDirectory(prefix="quick-preview-") as tmp:
        sheet(kind, render_views(kind, Path(tmp)), Path(output).resolve())
