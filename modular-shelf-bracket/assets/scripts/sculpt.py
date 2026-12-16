"""Build the editable exterior controls in Blender's millimeter, Z-up frame."""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
import studio


def body_sections(name, sections, group, across=False):
    """Loft the figure through elliptical cross sections specified by anatomical landmarks."""
    vertices, faces = [], []
    count = 64
    sections = np.array(sections, dtype=float)
    slopes = np.gradient(sections, axis=0)
    rings = []
    for i in range(len(sections)-1):
        for t in np.arange(8)/8:
            rings.append((2*t**3-3*t*t+1)*sections[i]+(t**3-2*t*t+t)*slopes[i]
                         +(-2*t**3+3*t*t)*sections[i+1]+(t**3-t*t)*slopes[i+1])
    for i,(x,y,width,low,high) in enumerate([*rings,sections[-1]]):
        for j in range(count):
            t=2*math.pi*j/count
            point=(x,y+width*math.cos(t),(high+low)/2+(high-low)/2*math.sin(t))
            vertices.append((point[1],-point[0],point[2]) if across else point)
            if i:
                a=i*count+j
                b=i*count+(j+1)%count
                faces.append((a-count,b-count,b,a))
    faces.extend((tuple(reversed(range(count))), tuple(range(len(vertices)-count,len(vertices)))))
    return studio.mesh_obj(name,vertices,faces,group)


def body_hollow(body, group, *, step=.35, thickness=2.5):
    """An inward offset of the finished anatomy keeps thin appendages solid."""
    import openvdb
    mesh=body.data
    mesh.calc_loop_triangles()
    points=np.asarray([v.co[:] for v in mesh.vertices],dtype=np.float32)
    triangles=np.asarray([t.vertices[:] for t in mesh.loop_triangles],dtype=np.uint32)
    grid=openvdb.FloatGrid.createLevelSetFromPolygons(
        points,triangles,transform=openvdb.createLinearTransform(step),halfWidth=thickness/step+3)
    v,t,q=grid.convertToPolygons(-thickness,.18)
    # OpenVDB winds its polygons toward the interior of a negative-inside level set.
    return studio.mesh_obj(f"Body interior, {thickness} mm inset",v,[*t[:,::-1],*q[:,::-1]],group)


def face_stroke(name, surface, yz, radius, group, frame):
    points = []
    normal = (frame.to_3x3() @ Vector((1,0,0))).normalized()
    for i,(y,z) in enumerate(yz):
        found, point, _, _ = surface.ray_cast(frame @ Vector((80,y,z)),-normal)
        if not found:
            raise ValueError(f"{name} misses the face at {(y,z)}")
        r = radius*math.sin(math.pi*i/(len(yz)-1))**.52
        points.append((*(point-.12*normal),r,r))
    return studio.lock(name,points,normal,group)


def upright_head(name,rings,frame,group):
    # Loft the chin up through the cheeks and crown. Each ring gives its back and front.
    sections=[(z,0,width,-front,-back) for z,back,front,width in rings]
    obj=body_sections(name,sections,group)
    obj.data.transform(frame @ Matrix.Rotation(-math.pi/2,4,"Y"))
    return obj


def remove_subvoxel_fragments(obj, voxel_size):
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    remaining=set(mesh.verts)
    components=[]
    while remaining:
        vertices=[]
        stack=[remaining.pop()]
        while stack:
            vertex=stack.pop()
            vertices.append(vertex)
            for edge in vertex.link_edges:
                adjacent=edge.other_vert(vertex)
                if adjacent in remaining:
                    remaining.remove(adjacent)
                    stack.append(adjacent)
        components.append(vertices)
    for small in sorted(components,key=len,reverse=True)[1:]:
        extent=np.ptp(np.array([v.co[:] for v in small]),axis=0)
        if extent.max() >= voxel_size:
            raise ValueError(f"Detached shell in {obj.name}: {extent} mm")
        bmesh.ops.delete(mesh,geom=small,context='VERTS')
    if len(components)>1:
        mesh.to_mesh(obj.data)
        obj.data.update()
    mesh.free()
    return obj
