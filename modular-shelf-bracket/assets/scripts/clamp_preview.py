"""Show the removable bracket and a measured section of the printed receiver."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import blf
import bpy
import imbuf
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
sys.path.insert(0,str(HERE))
from materials import cover_stl
from ams_export import read_stl
from orientation import DETENT_X, SHELF_GAP, RAIL_WIDTH, to_assembly
from studio import material


def section(vertices, faces, position):
    """Intersect triangles with the constant-X plane, returning edges in Y,Z."""
    tris=vertices[faces]
    tris=tris[(tris[:,:,0].min(axis=1)<position)&(tris[:,:,0].max(axis=1)>position)]
    following=np.roll(tris,-1,axis=1)
    crosses=(tris[:,:,0]<position)!=(following[:,:,0]<position)
    a,b=tris[crosses],following[crosses]
    t=(position-a[:,0])/(b[:,0]-a[:,0])
    return (a[:,1:]+t[:,None]*(b[:,1:]-a[:,1:])).reshape(-1,2,2)


def section_mask(edges, ys, zs):
    """Fill each scanline using the even-odd rule, including enclosed holes."""
    a,b=edges[:,0],edges[:,1]
    result=np.zeros((len(zs),len(ys)),bool)
    for row,z in enumerate(zs):
        use=(a[:,1]>z)!=(b[:,1]>z)
        start,end=a[use],b[use]
        xs=start[:,0]+(z-start[:,1])*(end[:,0]-start[:,0])/(end[:,1]-start[:,1])
        assert len(xs)%2==0
        result[row]=np.searchsorted(np.sort(xs),ys)%2!=0
    return result


def render_clamp(name):
    folder=ROOT/name/"preview"
    scene=bpy.context.scene
    bpy.data.collections["Wall and shelf"].hide_render=True
    group=bpy.data.collections["Print geometry"]
    core=bpy.data.objects["Rounded permanent bracket"].copy()
    core.data=core.data.copy()
    group.objects.link(core)
    core.location.x=-54
    core.hide_render=False
    core.data.materials.clear()
    core.data.materials.append(material("Bracket blue",(.055,.32,.52)))
    rv,rf=read_stl(ROOT/"bracket/assets/mechanical/receiver_insert_assembly.stl")
    rv=rv*[1,-1,-1]
    receiver_tree=BVHTree.FromPolygons(rv.tolist(),rf.tolist(),all_triangles=True)
    amber=material("Receiver highlight",(.90,.32,.065))
    clouds=[]
    for obj in group.objects:
        coords=np.array([v.co[:] for v in obj.data.vertices])
        clouds.append(coords+np.array(obj.location))
        if obj==core:
            continue
        slot=len(obj.data.materials)
        obj.data.materials.append(amber)
        for face in obj.data.polygons:
            x,y,z=face.center
            if name=="owl" and abs(z+SHELF_GAP)<1e-5 and face.normal.z>.99999:
                continue
            if .34<=x<=33.01 and abs(y)<10.52 and -8.82<=z<=-SHELF_GAP+.01:
                if receiver_tree.find_nearest(face.center,.0001)[0] is not None:
                    face.material_index=slot
    camera=bpy.data.objects["receiver"]
    offset=Vector((-77,-124,75))
    camera.rotation_euler=(-offset).to_track_quat('-Z','Y').to_euler()
    basis=np.asarray(camera.rotation_euler.to_matrix())
    local=np.concatenate(clouds)@basis
    center=(local.min(axis=0)+local.max(axis=0))/2
    camera.location=Vector(basis@center)+offset
    w,h=840,570
    camera.data.ortho_scale=1.13*max(np.ptp(local[:,0]),np.ptp(local[:,1])*w/h)
    scene.camera=camera
    scene.render.resolution_x,scene.render.resolution_y=w,h
    scene.render.resolution_percentage=100
    with TemporaryDirectory(prefix="receiver-view-") as tmp:
        scene.render.filepath=str(Path(tmp)/"exploded.png")
        bpy.ops.render.render(write_still=True)
        photo=imbuf.load(scene.render.filepath)
        W,H=1550,820
        sheet=imbuf.new((W,H))
        with sheet.with_buffer(write=True) as buf,photo.with_buffer() as src:
            pixels=np.asarray(buf)[::-1]
            pixels[:]=(247,246,242,255)
            pixels[139:139+h,30:30+w]=np.asarray(src)[::-1]

        def label(x,y,value,size):
            blf.size(0,size)
            blf.color(0,.09,.13,.15,1)
            blf.position(0,x,H-y,0)
            with blf.bind_imbuf(0,sheet):
                blf.draw_buffer(0,value)
        label(30,61,name.title()+"  /  Bracket clamp",47)
        label(30,117,"Parts separated along the slide direction",28)
        label(901,117,"Seated at the two detents",28)
        v,f=read_stl(ROOT/name/cover_stl(name,"monochrome"))
        cover=section(to_assembly(name,v),f,DETENT_X)
        v,f=read_stl(ROOT/"bracket/bracket-v1.stl")
        bracket=section(np.column_stack((v[:,0],v[:,2]-RAIL_WIDTH/2,-v[:,1])),f,DETENT_X)
        rails=section(rv,rf,DETENT_X)
        blue=(57,121,157,255)
        gold=(218,132,62,255)
        def draw(x,y,width,height,center_y,center_z,scale):
            ys=center_y+(np.arange(width)+.5-width/2)/scale
            zs=center_z-(np.arange(height)+.5-height/2)/scale
            shell=section_mask(cover,ys,zs)
            with sheet.with_buffer(write=True) as buf:
                box=np.asarray(buf)[::-1][y:y+height,x:x+width]
                box[:]=(231,235,234,255)
                box[shell]=(173,163,148,255)
                box[shell & section_mask(rails,ys,zs)]=gold
                box[section_mask(bracket,ys,zs)]=blue
        draw(900,139,620,270,0,-5.8,22)
        label(901,464,"Detail of the right bump and recess",27)
        draw(900,487,620,222,8.35,-3.12,93)
        with sheet.with_buffer(write=True) as buf:
            pix=np.asarray(buf)[::-1]
            pix[747:770,32:55]=blue
            pix[747:770,274:297]=gold
        label(67,770,"Fixed bracket",25)
        label(309,770,"Rails on the cover",25)
        label(901,770,f"Section {DETENT_X} mm from the wall",25)
        imbuf.write(sheet,filepath=str(folder/"receiver.png"))


if __name__=="__main__":
    for name in sys.argv[sys.argv.index("--")+1:]:
        bpy.ops.wm.open_mainfile(filepath=str(ROOT/name/(name+".blend")))
        render_clamp(name)
