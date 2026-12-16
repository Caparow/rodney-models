"""Measure the reference sheets in pixels, pose each sculpt, then cut the receiver."""
import json
from pathlib import Path
import sys
import numpy as np
from manifold3d import Manifold as M
from bracket import block, receiver_parts, read_bracket
from orientation import SHELF_GAP
from review import motion, visibility

ROOT=Path(__file__).resolve().parents[2]
def oval(radii, position, segments=48):
    return M.sphere(1,segments).scale(radii).translate(position)

def round_hull(points):
    return M.batch_hull([M.sphere(r,32).translate(p) for p,r in points])

def pumpkin(revision):
    # Front x=94..440, y=73..487. Mirrored side x=596..940.
    mm=55/414
    rib_count,groove,rounding={"02":(8,.064,.78),"03":(8,.112,.62),"04":(10,.095,.67)}[revision]
    def ribs(v):
        x,y,z=v.T
        a=np.arctan2(y,x)
        r=np.hypot(x,y)**rounding*(1-groove*((1-np.cos(rib_count*a))/2)**3)*(1-.065*z)
        return np.column_stack((172*mm*r*np.cos(a),173*mm*r*np.sin(a),207*mm*z))
    body=M.sphere(1,192).warp_batch(ribs)
    stem=round_hull([((0,0,24),4),((0,1.7,30),3.2)])
    stem+=round_hull([((0,1.7,30),3.2),((0,4.5,32),2.6),((0,6,31),1.8)])
    if revision!="02":
        stem+=round_hull([((0,6,31),1.8),((0,7.1,29.2),1.3)])
    return body,stem,mm,[(203,228),(335,228),(252,243),(269,259)],(269,280),17.

def sun(revision):
    # Front disc 360 x 356 px, opposing profiles 360 px deep.
    mm=55/356
    body=oval((180*mm,180*mm,178*mm),(0,0,0),144)
    count,tip,half,phase={"02":(10,2.6,5,0),"03":(12,1.7,4.3,15),"04":(10,2,5.2,0)}[revision]
    def ray(i):
        length=231*mm-(3.3 if revision=="04" and i%2 else 0)
        part=round_hull([((1,0,length-tip),tip)]+[
            ((x,y,25),2.6) for x in (-3,3) for y in (-half,half)])
        return part.rotate((360*i/count+phase,0,0))
    rays=ray(0)
    for i in range(1,count):
        rays+=ray(i)
    return body,rays,mm,[(197,236),(331,236),(243,256),(264,273)],(264,250),23.

def face(body,mm,marks,center,revision):
    def point(y,z):
        p=body.ray_cast((50,y,z),(0,y,z))[0].position
        return (p[0]-.12,y,z)
    left,right,start,bottom=(np.array(marks)-center)*[mm,-mm]
    def stroke(points,radius):
        knots=[(point(y,z),radius) for y,z in points]
        result=round_hull(knots[:2])
        for a,b in zip(knots[1:],knots[2:]):
            result+=round_hull([a,b])
        return result
    if revision!="02":
        left[1]=right[1]=2.5
        start,bottom=(-3.5,-.6),(0,-3.1)
    if revision=="04":
        eyes=[stroke([(y+2.6*t,z+1.35*t*t) for t in np.linspace(-1,1,13)],.68)
              for y,z in (left,right)]
    else:
        size=.83 if revision=="03" else 1.
        eyes=[oval((1.52,14*mm*size,16.5*mm*size),point(*xy)) for xy in (left,right)]
    smile=stroke([(-start[0]*np.sin(t),start[1]+(bottom[1]-start[1])*np.cos(t))
                  for t in np.linspace(-1.48,1.48,17)],.64)
    return M.compose(eyes+[smile])

def save(path,parts):
    arrays={}
    for key,part in parts.items():
        m=part.to_mesh64()
        arrays[key]=m.vert_properties[:,:3]
        arrays[key+"_faces"]=m.tri_verts
    np.savez(path,**arrays)

def build(name,tmp,revision):
    body,detail,mm,marks,center,shift={"pumpkin":pumpkin,"sun":sun}[name](revision)
    features=face(body,mm,marks,center,revision)
    original={"body":body,"detail":detail,"face":features}
    save(tmp/"original.npz",original)
    def pose(m):
        return m.rotate((0,45,0)).translate(((shift+1)/np.sqrt(2),0,(1-shift)/np.sqrt(2)))
    if name=="pumpkin":
        detail=detail.rotate((0,31,0))
    else:
        # Sweep the outer tips forward to clear both mounting planes.
        detail=detail.warp_batch(lambda v: v+np.column_stack((np.maximum(0,np.hypot(v[:,1],v[:,2])-18)*.91, np.zeros((len(v),2)))))
    trim=block((.35,-70,-80),(90,70,-SHELF_GAP))
    exterior=pose(body)
    core=read_bracket()
    cavity,receiver,_=receiver_parts()
    required=core+receiver
    outside=(required-exterior).volume()
    print(name,"outside",outside,flush=True)
    assert outside<.0001
    shell=exterior^trim
    inner=pose(body.scale((.90,.90,.92)))
    cut=(inner^block((-1,-60,-80),(80,60,-2.35)))+cavity
    shell=(shell-cut)+receiver
    accent=(pose(detail)-exterior)^trim
    eyes=pose(features)-shell
    solid=(((exterior+pose(detail)+pose(features))^trim)-cut)+receiver
    bounds=np.array(solid.bounding_box())
    report=dict(revision=revision,mm_per_front_pixel=mm,front_marks_px=marks,tilt_deg=45,
        body_width_depth_height_mm=np.ptp(np.array(body.bounding_box()).reshape(2,3),axis=0)[[1,0,2]].tolist(),outside_body_mm3=outside,
        translation_mm=[(shift+1)/np.sqrt(2),0,(1-shift)/np.sqrt(2)],stem_tilt_deg=31 if name=='pumpkin' else None,
        size_depth_width_height_mm=(bounds[3:]-bounds[:3]).tolist(),
        components=len(solid.decompose()),motion=motion(solid,core),
        visibility=visibility(solid,core))
    print(name,report,flush=True)
    assert report["components"]==1 and all(v["exposed"]==0 for v in report["visibility"].values())
    (ROOT/name/"preview"/(name+"-draft-"+revision)/"trace.json").write_text(json.dumps(report,indent=2)+"\n")
    save(tmp/"fitted.npz",dict(body=shell,detail=accent,face=eyes))

if __name__=="__main__":
    build(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
