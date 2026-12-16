"""Hollow the Blender exteriors and export one registered material group per cover."""
import argparse
from pathlib import Path

import numpy as np
import manifold3d as md
from bracket import BRIDGE_START, BRIDGE_END, RAIL_BOTTOM, RECEIVER_HALF_WIDTH, OUT, ams, block, mesh, receiver_parts, write_part

from materials import cover_stl, COLORS, SINGLE_MATERIAL
from orientation import SHELF_GAP, to_assembly, to_print


def source(folder,key):
    with np.load(folder/(key+".npz")) as d:
        return mesh(d["v"],d["f"])


def read_cover(path):
    v,f = ams.read_stl(path)
    return mesh(to_assembly(path.parent.name,v),f)


def conform_interfaces(facets):
    """Split a long edge wherever an adjacent material ends partway along it."""
    counts = [sum(len(tris) for tris in sheets) for sheets in facets.values()]
    triangles = np.concatenate([tris for sheets in facets.values() for tris in sheets])
    v,idx = np.unique(triangles.reshape(-1,3).round(9),axis=0,return_inverse=True)
    faces = np.split(idx.reshape(-1,3),np.cumsum(counts)[:-1])
    borders = []
    for f in faces:
        edges = np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
        edges,n = np.unique(edges,axis=0,return_counts=True)
        borders.extend(edges[n==1])
    splits = {}
    if borders:
        borders = np.unique(borders,axis=0)
        tips = np.unique(borders)
        for a,b in borders:
            delta = v[b]-v[a]
            t = (v[tips]-v[a])@delta/(delta@delta)
            hit = (t>0)&(t<1)&(tips!=a)&(tips!=b)
            hit &= np.linalg.norm(v[tips]-v[a]-t[:,None]*delta,axis=1)<4e-9
            if hit.any():
                splits[a*len(v)+b] = list(tips[hit][np.argsort(t[hit])])
    def divide(tri):
        candidates = []
        for i in range(3):
            a,b = tri[i],tri[(i+1)%3]
            key = min(a,b)*len(v)+max(a,b)
            if key in splits:
                candidates.append((key,i))
        if not candidates:
            return [tri]
        key,i = min(candidates)
        a,b,c = np.roll(tri,-i)
        chain = [a,*(splits[key] if a<b else reversed(splits[key])),b]
        return [face for p,q in zip(chain,chain[1:]) for face in divide((p,q,c))]
    parts = {}
    for color,f in zip(facets,faces,strict=True):
        other = np.roll(f,-1,axis=1)
        keys = np.minimum(f,other)*len(v)+np.maximum(f,other)
        mask = np.isin(keys,list(splits)).any(axis=1)
        if mask.any():
            f = np.vstack([f[~mask],[piece for tri in f[mask] for piece in divide(tri)]])
        parts[color] = (v,f)
    return parts


def registered_layers(layers,cutout):
    """Use each exterior facet once and each material interface twice, with opposite winding."""
    facets = {k:[] for k in layers }
    void = cutout.as_original()
    owners = {void.original_id():None}
    occupied = void
    for color,shape in layers.items():
        solid = shape.as_original()
        owners[solid.original_id()] = color
        cut = (solid-occupied).to_mesh64()
        for run,owner in enumerate(cut.run_original_id):
            if owners[owner] != color:
                lo,hi = cut.run_index[run:run+2]
                triangles = cut.vert_properties[cut.tri_verts[lo//3:hi//3],:3]
                facets[color].append(triangles)
                if owners[owner] is not None:
                    facets[owners[owner]].append(triangles[:,::-1])
        occupied += solid
    outside = occupied.to_mesh64()
    for run,owner in enumerate(outside.run_original_id):
        if owners[owner] is None:
            continue
        lo,hi = outside.run_index[run:run+2]
        facets[owners[owner]].append(outside.vert_properties[outside.tri_verts[lo//3:hi//3],:3])
    parts = conform_interfaces(facets)
    # Shared material faces occur twice with opposite winding. Keeping only the
    # unpaired faces gives the monochrome STL the same exterior triangulation.
    vertices = next(iter(parts.values()))[0]
    faces = np.concatenate([f for _,f in parts.values()])
    _,first,counts = np.unique(np.sort(faces,axis=1),axis=0,return_index=True,return_counts=True)
    assert counts.max()==2
    return (vertices,faces[first[counts==1]]),parts


def partition(name, inputs):
    trim = block((.35,-65,-80),(90,65,-SHELF_GAP))
    cavity,receiver,_ = receiver_parts()
    stock = block((.35,-RECEIVER_HALF_WIDTH,RAIL_BOTTOM),(BRIDGE_END,RECEIVER_HALF_WIDTH,-SHELF_GAP))
    inside = source(inputs,"hollow") ^ block((-60,-65,-90),(90,65,-2.35 if name in ("cloud","owl") else -2.55))
    hollow = max(inside.decompose(),key=lambda part:part.volume())
    assert hollow.volume()>0 and hollow.bounding_box()[0]<.35
    cutout = (hollow-stock)+cavity
    if name == "unicorn":
        layers = {color:source(inputs,color)
                  for color in ("black","gold","pink","white")}
        clipping = block((-65,-80,-100),(.35,80,60))+block((-65,-80,-SHELF_GAP),(110,80,60))
        solid = md.Manifold.batch_boolean(list(layers.values()),md.OpType.Add)-clipping-cavity
        print("Unhollowed and hollowed figure volumes (mm³)",solid.volume(),(solid-hollow).volume(),flush=True)
        layers["pink"] += stock
        return registered_layers(layers,cutout+clipping)
    if name=="owl":
        cutout = (hollow-receiver)+(cavity ^ block((-2,-20,-40),(BRIDGE_START,20,2)))
        stock = block((-1,-10.5,-8.8),(30,10.5,1))+block((29,-10.5,-2.55),(BRIDGE_END,10.5,1))
        return ((source(inputs,"skin")+stock) ^ trim)-cutout,{}
    if name=="cloud":
        cutout = (hollow-receiver)+(cavity ^ block((-2,-20,-40),(BRIDGE_START,20,2)))
        sides = block((-1,-10.5,-8.8),(30,10.5,1))
        bridge = block((29,-10.5,-2.55),(BRIDGE_END,10.5,1))
        layers={"black":source(inputs,"black"),"white":source(inputs,"skin")+sides+bridge}
        clipping=block((-80,-80,-95),(95,80,60))-trim
        return registered_layers(layers,cutout+clipping)
    skin = source(inputs,"skin") ^ trim
    shell = (skin+stock)-cutout
    print("Unhollowed and hollowed body volumes (mm³)",(skin-cavity).volume(),shell.volume(),flush=True)
    assert name in SINGLE_MATERIAL
    components=sorted(shell.decompose(),key=lambda s:s.volume(),reverse=True)
    for chip in components[1:]:
        bounds=chip.bounding_box()
        assert np.max(np.subtract(bounds[3:],bounds[:3]))<.001,(name,bounds)
    shell=components[0]
    return shell,{}


def export(name, inputs):
    mono,parts = partition(name, inputs)
    folder = OUT/name
    def print_frame(vertices):
        return to_print(name,vertices)
    if name in ("cloud","unicorn"):
        vertices,faces = mono
        ams.write_binary_stl(folder/cover_stl(name,"monochrome"),print_frame(vertices),faces)
    else:
        write_part(folder/cover_stl(name,"monochrome"),mono,print_frame)
    for color in parts:
        path = folder/cover_stl(name,color)
        if name in ("cloud","unicorn"):
            vertices,faces = parts[color]
            ams.write_binary_stl(path,print_frame(vertices),faces)
        else:
            write_part(path,parts[color],print_frame)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant",choices=COLORS)
    parser.add_argument("inputs",type=Path)
    args=parser.parse_args()
    export(args.variant,args.inputs)
