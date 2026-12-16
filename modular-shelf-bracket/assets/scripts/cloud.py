"""Cloud. Trace the reference silhouette, blend five puffs and place the face."""
import math
from pathlib import Path

import imbuf
import numpy as np
import openvdb
from mathutils import Vector, Matrix

from sculpt import body_hollow
import studio

REFERENCE = Path(__file__).resolve().parents[2]/"cloud/preview/reference.png"
TILT = 45.
SCALE = 1.189569091796875
TRANSLATION = (14.5125, 1.71875, -14.84375)


def silhouette(reference):
    im=imbuf.load(str(reference))
    with im.with_buffer() as buf:
     a=np.asarray(buf)[::-1].astype(float)
    m=a[:,:,0]-a[:,:,1]>9
    for n in range(2):
     m=np.maximum.accumulate(m,1)&np.maximum.accumulate(m[:,::-1],1)[:,::-1]
     m=m.T
    m=m[104:529,38:601]
    pad=np.pad(m,1)
    edge=m&~(pad[2:,1:-1]&pad[:-2,1:-1]&pad[1:-1,:-2]&pad[1:-1,2:])
    d=np.full(m.shape,1e6)
    d[edge]=0
    for x in [d,d.T]:
        u=np.arange(x.shape[1])
        delta=(u[:,None]-u)**2
        for row in x:
            row[:]=np.min(row+delta,axis=1)
    d=np.sqrt(d)*np.where(m,1,-1)
    from numpy.fft import rfft2,irfft2
    def blur(v,r):
        a=np.pad(v,70,mode="edge")
        g=np.fft.fftfreq(len(a))[:,None]**2+np.fft.rfftfreq(a.shape[1])[None,:]**2
        return irfft2(rfft2(a)*np.exp(-2*np.pi**2*r*r*g),s=a.shape)[70:-70,70:-70]
    d=blur(d,7)
    core=blur(d,20)
    return (np.where(d<0,d,d+(core-d)*np.clip(d/50,0,1)))


def field(x,y,z,D):
    h,w=D.shape[0]-2,D.shape[1]-2
    u=np.clip(1+(w-1)/2+y*10,0,w+.99)
    v=np.clip(1+(h-1)/2-z*10,0,h+.99)
    i,j=u.astype(int),v.astype(int)
    a,b=u-i,v-j
    d=((D[j,i]*(1-a)+D[j,i+1]*a)*(1-b)+(D[j+1,i]*(1-a)+D[j+1,i+1]*a)*b)/D.max()
    raw=(np.abs(x/16.4)**2.4+np.maximum(1-d,0)**2-1)*8
    # Centers and radii measured in the front view, depth inferred.
    front=8*((x/16.85)**2+((y-3.6)/20.2)**2+((z+2)/15.8)**2-1)
    for cy,cz,ry,rz,nose in [(-1.7,4.3,16.8,16.9,16.1),(11.6,5,9.8,10.6,12.9),(-11.5,-5.8,16.55,14.25,16.65),(16.2,-6.6,11.9,10.95,14.5),(4,-9.4,11.9,11.8,15.6)]:
        part=8*((x/nose)**2+((y-cy)/ry)**2+((z-cz)/rz)**2-1)
        k=1.05+1.6*np.clip((x-8)/6,0,1)
        front=np.minimum(front,part)-np.maximum(k-np.abs(front-part),0)**2/(4*k)
    t=np.clip((x+6)/6,0,1)*np.clip((12+x+z)/10,0,1)
    body=raw+(front-raw)*t*t*(3-2*t)
    X=14.5125+.841151*(x+z)
    Z=-14.84375+.841151*(z-x)
    Y=1.71875+1.189569*y
    shoulder=np.sqrt((X-27.25)**2+np.maximum(abs(Y)-5,0)**2+(Z+1.5)**2)-8.55
    return np.minimum(body,shoulder)-np.maximum(2.8-np.abs(body-shoulder),0)**2/11.2


def cloud(group):
    D=np.pad(silhouette(REFERENCE),1,constant_values=-1)
    c,s=np.cos(np.radians(TILT)),np.sin(np.radians(TILT))
    R=Matrix(((c,0,s),(0,1,0),(-s,0,c)))
    pitch=.245
    origin=np.array([-29,-33,-32])
    x,y,z=[v.astype(np.float32) for v in np.ogrid[-29:29:pitch,-33:33:pitch,-32:32:pitch]]
    grid=openvdb.FloatGrid(10.)
    grid.copyFromArray(field(x,y,z,D).astype(np.float32))
    grid.transform=openvdb.createLinearTransform(pitch)
    v,t,q=grid.convertToPolygons(0.,0.)
    raw=studio.mesh_obj("Upright",np.asarray(v)+origin,[*t[:,::-1],*q[:,::-1]],group)
    skin=studio.sculpt("Cloud",[raw],group,.2,2)
    def front(u,v):
        hit,pt,n,_=skin.ray_cast(Vector((40,(u-319)*.1,(316-v)*.1)),Vector((-1,0,0)))
        assert hit
        return pt,n
    marks=[]
    for u,v in [(259,327),(459,324)]:
        pt,n=front(u,v)
        eye=studio.solid("Eye",(0,0,0),(2.35,2.55,1.45),group)
        eye.data.transform(Matrix.Translation(pt-n*.22) @ n.to_track_quat("Z","Y").to_matrix().to_4x4())
        marks.append(eye)
    knots=[]
    for u in np.linspace(-1,1,29):
        pt,n=front(362+46*u,385-23*u*u-5*u**4)
        r=.51*min(1,math.sqrt(10*(1-abs(u))))
        knots.append((*(pt-n*.14),r,r))
    marks.append(studio.lock("Smile",knots,Vector((1,0,0)),group))
    black=studio.sculpt("Face",marks,group,.11,3)
    for obj in [skin,black]:
        studio.duplicate(obj,"Upright "+("body" if obj==skin else "eyes"),group)
        obj.data.transform(R.to_4x4())
        studio.duplicate(obj,"Tilted "+("body" if obj==skin else "eyes"),group)
    translation,scale=TRANSLATION,SCALE
    print("scale",scale,"translation",translation,flush=True)
    for obj in [skin,black]:
        p=np.array([v.co[:] for v in obj.data.vertices])
        obj.data.transform(Matrix.Translation(Vector(translation)) @ Matrix.Scale(scale,4))
        delta=np.max(abs((np.array([v.co[:] for v in obj.data.vertices])-translation)/scale-p))
        print("inverse residual",delta)
        assert delta<1e-5
    return {"skin":skin,"black":black,"hollow":body_hollow(skin,group,step=.25,thickness=2.)}
