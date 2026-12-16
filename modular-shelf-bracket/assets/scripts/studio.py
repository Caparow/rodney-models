"""Blender sculpting, lighting and rendering for the shelf covers."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import ams_export as ams

SCENE = bpy.context.scene


def collection(name):
    group = bpy.data.collections.new(name)
    SCENE.collection.children.link(group)
    return group


def move(obj, group):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    group.objects.link(obj)
    return obj


def mesh_obj(name, vertices, faces, group):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    return obj


def solid(name, center, radii, group, tilt=0, yaw=0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=28)
    obj = bpy.context.object
    obj.name = name
    transform = (Matrix.Translation(center) @ Matrix.Rotation(yaw, 4, 'Z')
                 @ Matrix.Rotation(tilt, 4, 'Y') @ Matrix.Diagonal((*radii, 1)))
    obj.data.transform(transform)
    return move(obj, group)


def box(name, low, high, group):
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.object
    obj.name = name
    a, b = Vector(low), Vector(high)
    obj.data.transform(Matrix.Translation((a+b)/2) @ Matrix.Diagonal((*((b-a)/2), 1)))
    return move(obj, group)


def lock(name, knots, normal, group, flutes=0):
    """Loft elliptical sections along an interpolating spline with pointed ends."""
    p = np.asarray(knots, float)
    slopes = np.gradient(p, axis=0)
    sections = []
    for i in range(len(p)-1):
        for t in np.arange(8)/8:
            sections.append((2*t**3-3*t*t+1)*p[i] + (t**3-2*t*t+t)*slopes[i]
                            + (-2*t**3+3*t*t)*p[i+1] + (t**3-t*t)*slopes[i+1])
    sections.append(p[-1])
    vertices = [sections[0][:3]]
    faces = []
    sides = 96 if flutes else 32
    for i, (x,y,z,a,b) in enumerate(sections[1:-1], 1):
        tangent = Vector(sections[i+1][:3]-sections[i-1][:3]).normalized()
        v = tangent.cross(Vector(normal)).normalized()
        u = v.cross(tangent)
        for j in range(sides):
            angle = 2*math.pi*j/sides
            relief = 1-.12*((1+math.cos(flutes*angle+.75*i/len(sections)))/2)**3 if flutes else 1
            vertices.append(Vector((x,y,z))+u*float(a*relief*math.cos(angle))+v*float(b*relief*math.sin(angle)))
            here = 1+(i-1)*sides+j
            after = 1+(i-1)*sides+(j+1)%sides
            if i == 1:
                faces.append((0,after,here))
            else:
                faces.append((here-sides,after-sides,after,here))
    tip = len(vertices)
    vertices.append(sections[-1][:3])
    for j in range(sides):
        faces.append((tip-sides+j,tip-sides+(j+1)%sides,tip))
    return mesh_obj(name, vertices, faces, group)


def duplicate(obj, name, group):
    copy = obj.copy()
    copy.data = obj.data.copy()
    copy.name = name
    group.objects.link(copy)
    return copy


def apply(obj, mod):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def sculpt(name, pieces, group, spacing, smoothing=9):
    bpy.ops.object.select_all(action='DESELECT')
    copies = [duplicate(obj, name, group) for obj in pieces]
    for obj in copies:
        obj.select_set(True)
    obj = copies[0]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    obj.name = name
    mod = obj.modifiers.new("Fuse sculpt volumes", 'REMESH')
    mod.mode = 'VOXEL'
    mod.voxel_size = spacing
    mod.use_smooth_shade = True
    apply(obj, mod)
    mod = obj.modifiers.new("Soften junctions", 'SMOOTH')
    mod.factor = 1
    mod.iterations = smoothing
    apply(obj, mod)
    mod = obj.modifiers.new("Reduce planar facets", 'DECIMATE')
    mod.ratio = 0.26
    apply(obj, mod)
    return obj


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color,1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs['Base Color'].default_value = (*color,1)
    shader.inputs['Roughness'].default_value = 0.34
    return mat


def paint(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.material_index = 0
        poly.use_smooth = len(poly.vertices) < 6


def cameras(stage,character):
    def aim(obj, target):
        obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    lights = [
        ("Softbox", (79,-88,14), 108000, 56), ("Fill", (75,55,-45), 37000, 75),
        ("Rim", (-24,-36,48), 170000, 60), ("Bounce", (50,32,-74), 15000, 50)]
    if not character:
        lights=[("Softbox",(105,58,66),220000,65),("Fill",(55,-75,18),98000,75),
                ("Rim",(-24,-36,48),170000,60),("Bounce",(50,32,-74),65000,50)]
    for name,pos,energy,size in lights:
        lamp = bpy.data.lights.new(name,'AREA')
        lamp.energy, lamp.shape, lamp.size = energy,'DISK',size
        obj = bpy.data.objects.new(name,lamp)
        stage.objects.link(obj)
        obj.location = pos
        aim(obj,(26,0,-20))
    views = {}
    for name, offset, scale in [
        ("portrait",(112,70,-10),90),("side",(130,5,-4),91),
        ("front",(8,130,-5),76),("installed",(122,73,-50),112),
        ("receiver",(-110,-32,75),91)]:
        data = bpy.data.cameras.new(name)
        data.type, data.ortho_scale, data.clip_end = 'ORTHO',scale,500
        obj = bpy.data.objects.new(name,data)
        stage.objects.link(obj)
        target = Vector((17,0,-22)) if name != "installed" else Vector((17,0,-15))
        obj.location = target+Vector(offset)
        aim(obj,target)
        views[name] = obj
    return views


def render(views, mounting, folder, character):
    folder.mkdir(parents=True,exist_ok=True)
    SCENE.render.engine = 'CYCLES'
    SCENE.cycles.samples = 20
    SCENE.cycles.use_denoising = True
    SCENE.render.resolution_x, SCENE.render.resolution_y = (1000,790)
    SCENE.render.resolution_percentage = 100
    background = SCENE.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.24,.28,.30,1) if character else (.12,.20,.22,1)
    background.inputs["Strength"].default_value = .5
    for name, cam in views.items():
        mounting.hide_render = name != "installed"
        SCENE.camera = cam
        SCENE.render.filepath = str(folder/(name+".png"))
        bpy.ops.render.render(write_still=True)
    mounting.hide_render = True
    SCENE.camera = views["portrait"]
