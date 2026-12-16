"""Build a mounted Blender scene, its printable cover and assembly views."""
from tempfile import TemporaryDirectory
from importlib import import_module
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from sculpt import ROOT, studio
from materials import cover_stl, COLORS, SINGLE_MATERIAL
from orientation import DETENT_X, SHELF_GAP, RAIL_WIDTH, to_assembly
from a1mini import tray_color


def from_print(path, name, group, is_bracket):
    v,f = studio.ams.read_stl(path)
    xyz = np.column_stack((v[:,0],v[:,2]-RAIL_WIDTH/2,-v[:,1])) if is_bracket else to_assembly(path.parent.name,v)
    return studio.mesh_obj(name,xyz,f,group)


def main():
    kind = sys.argv[sys.argv.index("--")+1]
    scene = bpy.context.scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = .001
    scene.unit_settings.length_unit = 'MILLIMETERS'
    source = studio.collection("Editable construction")
    final = studio.collection("Print geometry")
    references = studio.collection("Mechanical references")
    studio_stage = studio.collection("Lighting and cameras")
    mounting = studio.collection("Wall and shelf")
    character = kind in ("cloud","unicorn") or kind in SINGLE_MATERIAL
    palette = {k:studio.material(k,rgb) for k,rgb in
        {"white":(.88,.86,.78),"green":(.095,.42,.095) if character else (.082,.45,.23),"black":(.013,.018,.021),
         "terracotta":(.50,.213,.12),
         "pink":(.92,.30,.51),"gold":(.83,.45,.055)}.items()}
    if character:
        for mat in palette.values():
            mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.17 if kind=="cloud" and mat==palette["black"] else .72
    output = ROOT
    core_path = output/"bracket/bracket-v1.stl"
    core = from_print(core_path,"Rounded permanent bracket",final if kind=="bracket" else references,True)
    studio.paint(core,studio.material("Bracket",(.31,.38,.42)))
    core.data.set_sharp_from_angle(angle=np.radians(30))
    if kind != "bracket":
        builder = getattr(import_module(kind),kind)
        shapes = builder(source)
        with TemporaryDirectory(prefix="shelf-sculpt-") as dirname:
            tmp=Path(dirname)
            for key,obj in shapes.items():
                obj.data.calc_loop_triangles()
                np.savez(tmp/(key+".npz"),v=np.asarray([v.co[:] for v in obj.data.vertices]),
                         f=np.asarray([f.vertices[:] for f in obj.data.loop_triangles]))
            subprocess.run([shutil.which("python3"),str(HERE/"covers.py"),kind,dirname],check=True)
        for color in COLORS[kind]:
            path = output/kind/cover_stl(kind,color)
            obj = from_print(path,color.title(),final,False)
            studio.paint(obj,palette[tray_color(kind,color)])
            obj.data.set_sharp_from_angle(angle=np.radians(31))
            if kind=="owl":
                for face in obj.data.polygons:
                    if abs(face.center.z+SHELF_GAP)<1e-5 and face.normal.z>.99999:
                        face.use_smooth=False
        for key in ("interface_cavity_assembly","receiver_insert_assembly","cover_bumps_assembly"):
            v,f = studio.ams.read_stl(ROOT/"bracket/assets/mechanical"/(key+".stl"))
            studio.mesh_obj(key,v*[1,-1,-1],f,references)
    source.hide_render = source.hide_viewport = True
    references.hide_render = references.hide_viewport = True
    views = studio.cameras(studio_stage,character)
    target = Vector((16,0,-17)) if kind!="bracket" else Vector((13,0,-12))
    directions = {"portrait":(120,26,-19),"front":(130,0,-6),"side":(36,120,-15),
                  "installed":(122,38,-56),"receiver":(-110,38,64)}
    if character:
        points=np.concatenate([np.asarray([v.co[:] for v in obj.data.vertices]) for obj in final.objects])
        target=Vector((points.min(axis=0)+points.max(axis=0))/2)
        top=views["front"].copy()
        top.data=top.data.copy()
        top.name="top"
        studio_stage.objects.link(top)
        views["top"]=top
        angle={"plain":(85,-105,-42),"owl":(116,-82,-36),"cloud":(122,-52,-48),"unicorn":(62,-120,-32)}[kind]
        key=studio_stage.objects["Softbox"]
        key.location=(86,-75,-38)
        key.rotation_euler=(target-key.location).to_track_quat('-Z','Y').to_euler()
        directions.update(portrait=angle,installed=angle,front=(130,0,0),side=(0,-130,0),top=(0,0,130))
    if kind=="bracket":
        directions["portrait"] = (96,82,-66)
        views["mounting_faces"]=views.pop("receiver")
        views["mounting_faces"].name="mounting_faces"
        directions["mounting_faces"]=directions.pop("receiver")
    for key,cam in views.items():
        cam.location = target+Vector(directions[key])
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale = {"bracket":62}.get(kind,94)+(14 if key=="installed" else 0)
        if character:
            basis=cam.rotation_euler.to_matrix()
            local=(points-np.asarray(cam.location))@np.asarray(basis)
            lo,hi=local.min(axis=0),local.max(axis=0)
            center=(lo+hi)/2
            cam.location+=basis@Vector((center[0],center[1],0))
            margin=1.32 if key=="installed" else 1.14
            cam.data.ortho_scale=margin*max(hi[0]-lo[0],(hi[1]-lo[1])/0.79)
    if kind=="bracket":
        detail=views["portrait"].copy()
        detail.data=detail.data.copy()
        studio_stage.objects.link(detail)
        detail.name="rail_ends"
        target=Vector((DETENT_X,-8.1,-3.9))
        detail.location=target+Vector((45,-100,68))
        detail.rotation_euler=(target-detail.location).to_track_quat('-Z','Y').to_euler()
        detail.data.ortho_scale=12
        views["rail_ends"]=detail
    if kind=="cloud":
        for key,span_mm in (("installed",103),("front",86),("top",101)):
            views[key].location=Vector((18,1,-20))+Vector(directions[key])
            views[key].data.ortho_scale=span_mm
    if kind=="owl":
        for key,span_mm,loc in [("front",76.378212,[152.3464355,0,-26.814386]),("side",76.37822,[22.346428,-130,-26.8144]),("installed",98.590805,[136.531509,-84.627777,-62.676906])]:
            views[key].location=Vector(loc)
            views[key].data.ortho_scale=span_mm
    span=130
    depth=64
    for name,low,high,rgb in [("Shelf",(-6,-span,0),(depth,span,6),(.64,.43,.26) if character else (.44,.29,.17)),
                              ("Wall",(-6,-span,-120),(0,span,12),(.32,.44,.48) if character else (.22,.32,.34))]:
        panel = studio.box(name,low,high,mounting)
        mat=studio.material(name,rgb)
        if character:
            mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=.50
        panel.data.materials.append(mat)
    if kind!="bracket":
        studio.duplicate(core,"Installed bracket",mounting)
    folder = ROOT/kind/"preview"
    studio.render(views,mounting,folder,character)
    view = "installed" if character else "portrait"
    scene.camera = views[view]
    mounting.hide_viewport = mounting.hide_render = not character
    scene.render.filepath = "//preview/"+view+".png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = 'MATERIAL'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/kind/(kind+".blend")),compress=True)
    if kind!="bracket":
        from clamp_preview import render_clamp
        render_clamp(kind)


if __name__=="__main__":
    main()
