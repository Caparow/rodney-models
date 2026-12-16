"""Compact leaping unicorn with a single sweeping mane and four material groups."""
import math

import numpy as np
from mathutils import Vector

from sculpt import body_hollow, body_sections
from sculpt import remove_subvoxel_fragments
import studio


def loft(name,knots,power,group):
    # Rounded-box sections (centre x, centre z, half width, half thickness)
    # swept along a path in the XZ plane.
    knots=np.array(knots,float)
    slope=np.gradient(knots,axis=0)
    rows=[]
    for i in range(len(knots)-1):
        for t in np.arange(8)/8:
            rows.append((2*t**3-3*t*t+1)*knots[i]+(t**3-2*t*t+t)*slope[i]
                       +(-2*t**3+3*t*t)*knots[i+1]+(t**3-t*t)*slope[i+1])
    rows=np.array([*rows,knots[-1]])
    tangent=np.gradient(rows[:,:2],axis=0)
    tangent/=np.linalg.norm(tangent,axis=1)[:,None]
    vertices,faces=[],[]
    count=100
    for i,((x,z,width,thickness),(tx,tz)) in enumerate(zip(rows,tangent)):
        for j in range(count):
            a=2*math.pi*j/count
            c,s=math.cos(a),math.sin(a)
            out=thickness*math.copysign(abs(s)**power,s)
            vertices.append((x-tz*out,width*math.copysign(abs(c)**power,c),z+tx*out))
            if i:
                p=i*count+j
                q=i*count+(j+1)%count
                faces.append((p-count,q-count,q,p))
    faces.extend([tuple(reversed(range(count))),tuple(range(len(vertices)-count,len(vertices)))])
    return studio.mesh_obj(name,vertices,faces,group)


def mane(group):
    # The squared casing fills the corner around the rail and gussets. The
    # rounded ribbon from the poll to the rump hides it except deep in the corner.
    casing=loft("Mane casing around the rail and gussets",[
        (-5,-5,11.9,29),(0,-5,11.9,27),(5,-5,11.9,20),(8,-5,11.9,14),(10,-5,11.9,10),
        (22,-5,11.9,10),(25,-5,8,7),(26.5,-5,2,4)],.3,group)
    ribbon=loft("Mane ribbon from the poll to the rump",[
        (36.4,-1,5,2.5),(35.4,-1.5,11,5),(33,-2,14,7.5),(29,-2,15,9.5),
        (24,-2.5,15,11),(19,-3.5,15,11.5),(14.5,-5,15,11.5),(10.5,-7.5,14.8,11.5),
        (7,-10.5,14.5,11.5),(3.5,-14,14,11),(0,-17.5,13,10),(-3.5,-21,9,7)],.5,group)
    return [casing,ribbon]


def unicorn(group):
    def limb(name,knots):
        return studio.lock(name,knots,(0,1,0),group)

    body=[body_sections("Pear-shaped haunch, barrel, chest and neck",[
        (-5,0,8.5,-38,-29),(0,0,12.2,-37.5,-24),(5,0,12.8,-38.5,-22),
        (10,0,12.8,-38.5,-18.5),(15,0,12.2,-37.5,-15),(20,0,11.4,-36,-12),
        (25,0,10.7,-34.5,-10),(30,0,10.2,-32,-8.5),(34,0,9.6,-30,-8.5),
        (37,0,7,-27,-11),(39,0,2,-24,-16)],group),
        body_sections("Rounded cheek and lifted muzzle",[
        (24,0,3.41,-21.07,-13.62),(27,0,9.08,-22.8,-8.06),(30.4,0,12.04,-23.88,-5.14),
        (34.0,0,12.6,-22.31,-4.06),(37.5,0,11.55,-19.56,-4.55),(40.3,0,8.86,-17.51,-5.6),
        (43.6,0,8.03,-16.05,-5.2),(45.8,0,6.38,-14.97,-6.6),(47.2,0,3.58,-13.24,-8.6),(47.7,0,0.77,-11.62,-10.33)],group),
        loft("Crest of the neck under the ribbon",[(15,-17,1,1),
        (18.5,-14.5,8,3),(22,-12,11.6,4.2),(25,-10.5,12.3,5),(30,-10,12.3,5),(34,-10,12,4.5),
        (35.8,-10,9,2.5),(36.8,-10,1,1)],.3,group)]
    for side in (-1,1):
        step=-.75*(side+1)
        y=side*3.8
        body.append(limb("Tucked foreleg",[
            (31+step,y*.8,-20.5+step,0,0),(35.5+step,y,-21.5+step,4.2,4.4),
            (39.5+step,y,-22.5+step,3.9,4.1),(41.2+step,y,-24.8+step,3.6,3.7),
            (40.5+step,y,-27.4+step,3.4,3.5),(39.3+step,y,-28.6+step,2.1,2.2),
            (38.6+step,y,-28.8+step,0,0)]))
        body.append(limb("Trailing hind leg",[
            (23,y*.8,-31,0,0),(19,y*1.15,-36,4.2,4.4),(14-step,y*1.15,-39.5-step,3.5,3.7),
            (9.5-step,y*1.15,-41.5-step,3.0,3.1),(5.5-step,y*1.15,-42.4-step,2.7,2.7),
            (2.5-step,y*1.15,-42.6-step,2.4,2.4),(.8-step,y*1.15,-42.6-step,1.6,1.6),
            (-.5-step,y*1.15,-42.6-step,0,0)]))
        # Leaf-shaped ears stand in front of the mane and lean back toward it.
        ear=studio.lock("Leaf ear",[(37.8,side*6.2,-9.5,0,0),
            (37.4,side*7.3,-7.5,2.1,3.1),(36.7,side*8.8,-5.2,2.3,3.0),
            (36.0,side*10.2,-3.3,1.9,2.2),(35.6,side*11.0,-2.3,1.2,1.3),
            (35.4,side*11.4,-1.8,0,0)],(1,0,0),group)
        axis=Vector((-.3,side*.6,.75)).normalized()
        normal=Vector((1,side*.25,0))
        normal=(normal-axis*normal.dot(axis)).normalized()
        across=axis.cross(normal)
        for v in ear.data.vertices:
            offset=v.co-Vector((36.6,side*8.9,-5.0))
            position=offset.dot(normal)
            if position>0:
                hollow=math.exp(-(offset.dot(axis)/2.6)**2-(offset.dot(across)/1.15)**2)
                v.co-=normal*(.7*hollow*min(1.,position/1.5))
        body.append(ear)
    horse=remove_subvoxel_fragments(studio.sculpt("Ivory pony",body,group,.23,35),.23)
    crest=mane(group)
    tail=limb("Single swept tail",[(7,-8,-21.5,0,0),(6,-10.5,-25,2.8,3.0),
        (4.7,-12,-29,3.3,3.3),(3.6,-12.5,-32.5,3.4,3.4),(2.9,-12.5,-36,3.2,3.2),(2.4,-12,-39,2.7,2.7),
        (3,-11.2,-41.3,2.1,2.1),(4.8,-10.4,-42.8,1.3,1.3),(6.4,-10,-43.4,0,0)])
    pink=remove_subvoxel_fragments(studio.sculpt("Rose mane and tail",[*crest,tail],group,.22,30),.22)
    horn=limb("Rounded tapered horn",[(37.1,0,-8.3,0,0),(37.6,0,-6.7,2.55,2.55),
        (38.0,0,-5.85,2.85,2.85),(39,0,-3.8,2.09,2.09),(40.05,0,-1.55,1.00,1.00),
        (40.40,0,-.89,.56,.56),(40.50,0,-.60,0,0)])
    ink=[]
    for side in (-1,1):
        normal=Vector((.52,side*.84,.17)).normalized()
        along=Vector((.85,-side*.53,0)).normalized()
        points=[]
        for t in np.linspace(-1,1,25):
            target=Vector((38.5,side*9.9,-10.85))+along*(float(t)*3.05)
            target.z+=1.7*(1-t*t)+.38*t
            hit,p,_,_=horse.ray_cast(target+normal*24,-normal)
            if not hit:
                raise ValueError("Closed eyelid misses cheek")
            r=.56*max(0,1-t*t)**.55
            points.append((*(p-.04*normal),r,r))
        ink.append(studio.lock("Closed eyelid",points,normal,group))
    black=studio.sculpt("Closed black eyelids",ink,group,.085,5)
    full=remove_subvoxel_fragments(studio.sculpt("Combined figure for offset",
        [horse,pink,horn,black],group,.23,8),.23)
    return {"white":horse,"pink":pink,"gold":horn,"black":black,
            "hollow":remove_subvoxel_fragments(body_hollow(full,group),.35)}
