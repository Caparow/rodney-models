"""A sleeping barn owl with a heart-shaped facial ruff and folded wings."""
import math

from sculpt import remove_subvoxel_fragments
import numpy as np

from mathutils import Matrix, Vector

from sculpt import body_hollow
import studio


def interpolated_outline(points, subdivisions=7):
    points=np.asarray(points,float)
    sections=[]
    for i,p in enumerate(points):
        q=points[(i+1)%len(points)]
        m=(q-points[i-1])/2
        n=(points[(i+2)%len(points)]-p)/2
        for t in np.arange(subdivisions)/subdivisions:
            sections.append((2*t**3-3*t*t+1)*p+(t**3-2*t*t+t)*m
                            +(-2*t**3+3*t*t)*q+(t**3-t*t)*n)
    return np.asarray(sections)


def facial_relief(y,z,ruff):
    # Signed distance to the heart crease controls the gentle roll into the
    # sockets. The ruff and eyes share their vertices with the skull.
    distances=np.full_like(y,np.inf)
    inside=np.zeros(len(y),dtype=bool)
    ny,nz=np.zeros_like(y),np.zeros_like(z)
    for a,b in zip(ruff,np.roll(ruff,-1,axis=0)):
        dy,dz=b-a
        t=np.clip(((y-a[0])*dy+(z-a[1])*dz)/(dy*dy+dz*dz),0,1)
        ey,ez=y-a[0]-t*dy,z-a[1]-t*dz
        squared=ey*ey+ez*ez
        nearest=squared<distances
        ny[nearest],nz[nearest]=ey[nearest],ez[nearest]
        distances=np.minimum(distances,squared)
        if dz!=0:
            inside^=((a[1]>z)!=(b[1]>z))&(y<a[0]+(z-a[1])*dy/dz)
    d=np.sqrt(distances)*np.where(inside,1.,-1.)
    cavity=1/(1+np.exp(np.clip(-(d-.68)/.43,-60,60)))
    chin=np.clip((-z-12)/8,0,1)
    chin=chin*chin*(3-2*chin)
    roll=(.88-.48*chin)*np.exp(-((d+.50)/(1.95-.4*chin))**2)
    relief=(roll-1.68*cavity*(.7+.30*np.clip((-z-5)/8,0,1)))*(1+.7*(np.abs(y)/17.8)**2)
    t=(np.abs(y)-8.4)/4.3
    eye_width=np.maximum(0,1-t*t)**1.12
    crease=-14.7+.98*t+1.35*t*t
    relief-=1.4*eye_width*np.exp(-((z-crease+.38)/.62)**2)
    overhang=.24*chin*np.exp(-((d+.28)/1.04)**2)
    outward=-overhang*np.sign(d)/np.maximum(np.abs(d),1e-6)
    return relief,outward*ny,outward*nz


def mantle_shell(group,landmarks):
    half=[(0,-30.4),(3.5,-27.7),(7.6,-25.3),(11.4,-22.9),
          (14.7,-20.0),(16.9,-16.4),(17.6,-12.2),(17.0,-8.2),
          (15.2,-5.2),(12.6,-3.5),(9.6,-3.0),(6.6,-3.5),
          (3.8,-4.6),(1.6,-5.7),(0,-6.3)]
    ruff=interpolated_outline(half+[(-y,z) for y,z in half[-2:0:-1]])
    levels=np.linspace(landmarks[0,0],landmarks[-1,0],302)
    theta=np.linspace(0,math.tau,352,endpoint=False)
    z,angle=np.meshgrid(levels,theta,indexing='ij')
    z,angle=z.ravel(),angle.ravel()
    back,front,width=(np.interp(z,landmarks[:,0],column) for column in landmarks.T[1:])
    cosine=np.cos(angle)
    y=width*np.sin(angle)
    top=np.clip((z+12)/13,0,1)
    exponent=1-.31*(top*top*(3-2*top))
    x=(back+front)/2+(front-back)/2*np.sign(cosine)*np.abs(cosine)**exponent
    forward=cosine>0
    weight=np.clip(cosine[forward]/.45,0,1)
    weight=weight*weight*(3-2*weight)
    depth,across,height=facial_relief(y[forward],z[forward],ruff)
    x[forward]+=weight*depth
    y[forward]+=weight*across
    z[forward]+=weight*height
    # Paired upper outlines at 16 px intervals in the two side masks.
    prof=np.array([[70,68,64,59,52,42,32,23,17,11,7,3,1,0,0],
                   [69,66,63,58,50,40,31,23,16,11,7,4,1,0,0]])
    mm=40.8/381
    depth=.90*x-1.55
    drop=prof.mean(axis=0)*mm
    crown=np.interp(depth,np.arange(1,16)*16*mm,drop)
    # Curve the outer nape around the two fixed receiver lips.
    h=-.90*z-.1
    neck=10.85+.06*h+.038*depth+1.65*np.logaddexp(0,(h-crown+.95)/1.55)
    thickness=np.abs(.90*y)
    blend=np.clip((22-depth)/10,0,1)
    blend=blend*blend*(3-2*blend)
    excess=1.25*np.logaddexp(0,(thickness-neck)/1.25)
    y-=np.sign(y)*blend*excess/.90
    # Keep the receiver lands fixed and roll the exposed crown into the shelf.
    shoulder=np.maximum(abs(.90*y)-10.6,0)
    brow=np.maximum(depth-32.9,0)
    radius=6.8
    roll=np.hypot(shoulder,brow)
    limit=1.65-radius+np.sqrt(np.maximum(radius**2-roll**2,.25))
    fade=np.clip((.9*z+.1+9)/6,0,1)
    z-=1.45*np.logaddexp(0,(.90*z+.1-limit)/1.45)*fade**2*(3-2*fade)/.9
    # Ease the sides into the rail walls at the shelf.
    cap=12.6+.86*(-.9*z-.45)
    inset=1.1*np.logaddexp(0,(abs(.9*y)-cap)/1.1)
    y-=np.sign(y)*inset/.9
    vertices=np.column_stack((x,y,z))
    count=len(theta)
    rings=np.arange(len(vertices)-count)
    next_vertex=rings//count*count+(rings+1)%count
    faces=np.column_stack((rings,next_vertex,next_vertex+count,rings+count)).tolist()
    faces.extend([tuple(reversed(range(count))),tuple(range(len(vertices)-count,len(vertices)))])
    return studio.mesh_obj("Continuous crown, facial ruff, eyelids and breast",vertices,faces,group)


def eyelid(mantle,side,group):
    # Only the low edge of the hood stands clear of the socket. The broad
    # upper surface meets the forehead continuously.
    cross=interpolated_outline([(1.0,-.50),(.66,-.70),(.26,-.72),(.01,-.55),
        (-.085,.08),(-.092,.55),(-.045,.70),(.13,1.05),(.38,.62),
        (.59,.30),(.79,.0),(.93,-.25)],4)
    vertices,faces=[],[]
    count=len(cross)
    for i,t in enumerate(np.linspace(-.998,.998,67)):
        span=(1-t*t)**.76
        y=side*(8.4+4.3*t)
        crease=-14.7+.98*t+1.35*t*t
        for j,(h,d) in enumerate(cross):
            z=crease+5.8*h*span
            hit,point,_,_=mantle.ray_cast(Vector((80,y,z)),Vector((-1,0,0)))
            if not hit:
                raise ValueError("Eyelid misses the socket")
            smooth=point.x+(1-t*t)**1.12*math.exp(-((z-crease+.38)/.62)**2)
            vertices.append((smooth+d*span,y,z))
            if i:
                a,b=i*count+j,i*count+(j+1)%count
                faces.append((a-count,b-count,b,a))
    faces.extend((tuple(reversed(range(count))),tuple(range(len(vertices)-count,len(vertices)))))
    obj=studio.mesh_obj("Closed upper eyelid",vertices,faces,group)
    if side<0:
        obj.data.flip_normals()
    return obj


def wing_rank(name,outline,center,layer,side,landmarks,group):
    # Wrap each broad feather tier onto the flank. The convex leading
    # surface turns under at the scalloped edge over the tier below.
    boundary=interpolated_outline(outline)
    center=np.asarray(center)
    count=len(boundary)
    vertices,faces=[],[]
    for r,relief in [(0.04,-4.),(.70,-4.),(.89,-3.6),(.95,-3.05),(.984,-2.25),(.998,-1.35),(1.0,-.54),(.996,layer+.08),
                     (.985,layer+.40),(.925,layer+.68),
                     *((r,layer+1.05+.82*(1-(r/.78)**2)) for r in np.linspace(.78,.05,12))]:
        x,h=(center+r*(boundary-center)).T
        x=x+1.85*np.clip((15-x)/12,0,1)
        z=-h
        back,front,width=(np.interp(z,landmarks[:,0],column) for column in landmarks.T[1:])
        wrap=np.clip((h-15)/10,0,1)*np.clip((51-h)/8,0,1)
        x=x+wrap*np.clip((x-16)/14,0,1)*1.3
        t=(2*x-front-back)/(front-back)
        flank=width*np.sqrt(np.maximum(.01,1-t*t))+wrap*1.2
        # Continue the flight feathers past the breast on their own curved surface.
        fall=np.clip((h-29)/14,0,1)
        fall=fall*fall*(3-2*fall)
        sweep=17.4-.15*(h-36)-.016*(h-36)**2-.012*(x-12)**2
        y=flank+(sweep-flank)*fall
        # Raised overlapping vanes roll into the shoulder.
        emergence=np.clip((h-11)/18,0,1)
        emergence=(emergence*emergence*(3-2*emergence))*.83
        tip=np.clip((h-45)/6.5,0,1)
        taper=1-.25*tip*tip*(3-2*tip)
        # Give each overlapping row a rounded lower lip.
        curl=np.clip((h-center[1]+1)/4,0,1)
        edge=np.exp(-((r-.84)/.19)**2)
        offset=relief if relief<0 else taper*(relief*emergence+.46*edge*curl)
        start=len(vertices)
        vertices.extend(np.column_stack((x,side*(y+offset),z)))
        if start:
            for j in range(count):
                a,b=start+j,start+(j+1)%count
                faces.append((a-count,b-count,b,a))
    faces.extend((tuple(reversed(range(count))),tuple(range(len(vertices)-count,len(vertices)))))
    obj=studio.mesh_obj(name,vertices,faces,group)
    if side<0:
        obj.data.flip_normals()
    return obj


def owl(group):
    # Height, wall-side and room-side depths, and half-width in installed mm.
    sections=np.array([(-50.9,8,17,3.),(-50.15,1.5,23,8.1),(-48,1.6,27.5,11.0),
        (-46,.2,29.8,12.3),(-42,-3.5,32.1,13.3),(-37,-6,34.2,14.9),(-32,-7,35.5,15.3),
        (-27,-6,36.6,15.9),(-22,-7,39.2,17.5),(-17,-8,43.1,19.2),(-12,-8,45,19.9),
        (-8,-7.5,44.5,19.7),(-4.5,-6,43.75,19.25),(-2,-5.5,43.25,18.95),
        (0,-4.5,42.65,18.45),(2.5,-3.5,40.7,17.0),(5.,-1,30,13.4),(7.2,4.2,25,9.2)])
    # Interpolate the broad changes in curvature before building sided surfaces.
    padded=np.vstack((2*sections[0]-sections[1],sections,2*sections[-1]-sections[-2]))
    landmarks=[]
    for a,b,c,d in zip(padded,padded[1:],padded[2:],padded[3:]):
        for t in np.arange(12)/12:
            landmarks.append((2*t**3-3*t*t+1)*b+(t**3-2*t*t+t)*(c-a)/2
                             +(-2*t**3+3*t*t)*c+(t**3-t*t)*(d-b)/2)
    landmarks=np.asarray([*landmarks,sections[-1]])
    mantle=mantle_shell(group,landmarks)
    pieces=[mantle,eyelid(mantle,-1,group),eyelid(mantle,1,group)]
    beak=[]
    for z,offset,a,b in [(-15.8,-1.4,0,0),(-17.0,-.5,1.48,1.05),(-18.1,.85,2.02,1.40),
                         (-19.5,.95,1.82,1.34),(-20.9,.95,1.20,.98),(-22.2,.65,.52,.50),
                         (-22.8,0,0,0)]:
        hit,point,_,_=mantle.ray_cast(Vector((80,0,z)),Vector((-1,0,0)))
        if not hit:
            raise ValueError("Beak misses the face")
        beak.append((point.x+offset,0,z,a,b))
    pieces.append(studio.lock("Seed beak",beak,(0,1,0),group))
    primary=[(2.15,49.4),(2.92,51.4),(4.6,51.45),(9,49.6),(16.8,46.3),(22.6,41.9),
             (27.5,36.4),(30,31),(31,26.5),(29.6,20),(25.4,15.4),(19.4,13.6),
             (13,15),(6.6,20),(2.1,30),(1.1,42)]
    # Wing landmarks traced from the side reference, in the unscaled frame.
    lower_front=[(28,20),(19,24),(12.6,31),(10.4,37.9),(12.6,39.5),(17,39.0),
                 (22,35.1),(25.7,34.7),(29.1,31.7),(30.3,26.4)]
    lower_back=[(18,26),(10,27),(3.7,32),(1.7,38),(1.8,42),(4.7,43.1),
                (8.6,42),(13.6,38.3),(17.7,33.8)]
    middle_front=[(26.5,16.4),(19,18),(15,22),(13.3,27.4),(15.7,30.1),
                  (20.6,29.6),(25.7,26.1),(28.4,21.2)]
    middle_back=[(20.8,17.9),(13.6,18.7),(6.2,22),(2.8,28),(2.1,33.6),
                 (4.8,34.8),(9.4,34.0),(14.8,31.1),(19.1,27.0),(22,21.1)]
    top=[(4.0,25.3),(6.8,26.0),(11.2,25.2),(16.7,23.1),(21.2,19.2),
         (23.4,15.4),(20.2,12.6),(14.5,12.6),(9.0,16.1),(5.7,20.4)]
    # Paired overlapping contours measured on the right-facing profile.
    def from_side(points):
        return [((u-592)*.116-0.15,(v-26)*.116) for u,v in points]
    top=from_side([(623,234),(638,211),(674,162),(722,136),(766,140),(784,164),
                   (772,188),(745,213),(701,235),(660,245),(632,244)])
    middle_back=from_side([(608,302),(625,249),(661,213),(727,183),(776,180),
                            (764,228),(731,272),(680,306),(632,319),(611,315)])
    lower_back=from_side([(604,371),(613,330),(630,289),(691,263),(733,258),
                          (736,294),(700,355),(655,385),(622,389)])
    for side in (-1,1):
        for name,outline,center,layer in [
                ("Tapered flight feathers",primary,(15.5,32.0),.15),
                ("Lower scalloped feather",lower_back,(8.2,36.6),2.5),
                ("Lower scalloped feather",lower_front,(22.5,31.5),2.1),
                ("Middle scalloped feather",middle_back,(10.8,27.0),4.25),
                ("Middle scalloped feather",middle_front,(23.5,22.8),3.85),
                ("Rounded shoulder coverts",top,(13.0,19.5),5.85)]:
            pieces.append(wing_rank(name,outline,center,layer,side,landmarks,group))
        pieces.append(studio.solid("Tucked foot",(22.8,side*3.4,-49.6),(3.9,3.2,3.2),group))
        for toe in (-1,0,1):
            pieces.append(studio.solid("Curled toe",(23.9-.55*toe*toe,side*(3.37+1.46*toe),-50.25+.46*toe*toe),
                                       (3.25,1.94,3.05),group,tilt=-.18,yaw=side*.12*toe))
    skin=remove_subvoxel_fragments(studio.sculpt("Sleeping barn owl",pieces,group,.15,8),.15)
    skin.data.transform(Matrix.Translation((-1.55,0,.1)) @ Matrix.Scale(.90,4))
    return {"skin":skin,"hollow":remove_subvoxel_fragments(body_hollow(skin,group,step=.25,thickness=2.),.25)}
