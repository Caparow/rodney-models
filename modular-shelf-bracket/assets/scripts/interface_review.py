"""Measure cover-side detents, bracket seats and travel in installed coordinates (mm)."""
import itertools
import numpy as np
from bracket import (CLEARANCE, DETENT_X, KEY_HEIGHT, SHELF_GAP, TAB_EDGE, TAB_END, TAB_ROOT,
                     TAB_TOP, WALL, block, mesh, receiver_parts)
from orientation import to_assembly, to_print


LIMIT = .0001


def bracket_sections(core):
    measurements = {}
    for label,x,z,expected in (("stem",17,-2,15),("flange",17,-5.5,18)):
        hits=core.ray_cast((x,-13,z),(x,13,z))
        width=hits[-1].position[1]-hits[0].position[1]
        assert abs(width-expected)<.002,(label,width)
        measurements[label+"_width_mm"]=width
    for x,y,expected in [(12,0,[0,-3]), (17,8.25,[-3,-6]), (20,0,[])]:
        hits=core.ray_cast((x,y,1),(x,y,-8))
        assert np.allclose([hit.position[2] for hit in hits],expected,atol=.002), (x,y,hits)
    assert (core ^ block((3.01,-4.49,-7),(30,4.49,-3.01))).volume()<LIMIT
    for z,edges in [(-3.5,[-9,-4.5,4.5,9]),(-8,[-7.5,-4.5,4.5,7.5])]:
        hits=core.ray_cast((8,-12,z),(8,12,z))
        assert np.allclose([hit.position[1] for hit in hits],edges,atol=.002)
    depths=[]
    for y in (-8.25,8.25):
        land=core.ray_cast((23,y,1),(23,y,-9))[0].position[2]
        notch=core.ray_cast((DETENT_X,y,1),(DETENT_X,y,-9))[0].position[2]
        depths.append(land-notch)
    assert np.allclose(depths,.55,atol=.002),depths
    return {**measurements,"left_right_notch_depths_mm":depths}


def motion(cover,core):
    assert abs(cover.bounding_box()[5]+SHELF_GAP)<.001
    for side in (-1,1):
        for z,expected in [(-2,7.5+CLEARANCE),(-5,TAB_EDGE)]:
            hit=cover.ray_cast((17,0,z),(17,side*14,z))[0]
            assert abs(hit.position[1]-side*expected)<.001
        hits=cover.ray_cast((DETENT_X,side*8.25,0),(DETENT_X,side*8.25,-6))
        assert np.allclose([h.position[2] for h in hits],[TAB_TOP,-WALL-KEY_HEIGHT],atol=.001)
    seated=(cover ^ core).volume()
    assert seated<LIMIT,seated
    collisions=[]
    for lift in (0,SHELF_GAP):
        blocked=cover.translate((2,0,lift)) ^ core
        hits=sorted(part.volume() for part in blocked.decompose() if part.volume()>LIMIT)
        assert len(hits)==2 and min(hits)>.05,hits
        collisions.append(hits)
    bearing=(cover.translate((0,0,-.02)) ^ core).volume()
    assert bearing>.1,bearing

    # Kinematic envelope only. Bound the swept contact by the two flexible keys.
    eps=.000001
    swept=core.minkowski_sum(block((-33,-eps,-eps),(0,eps,eps)))
    _,_,keys=receiver_parts()
    rigid_contact=cover ^ swept
    outside_keys=(rigid_contact-keys).volume()
    assert outside_keys<LIMIT,outside_keys
    # Approximate deflection by a linear rise from the root to the free end.
    rise=.55
    tabs=block((TAB_ROOT,-TAB_EDGE-.1,-WALL),(TAB_END+.1,TAB_EDGE+.1,0))
    tabs+=block((TAB_ROOT,-9,-WALL-KEY_HEIGHT-.01),(TAB_END+.1,9,-WALL))
    moving=cover ^ tabs
    left,right=[part for part in moving.decompose() if part.volume()>LIMIT]
    moving=left+right
    raised=moving.warp_batch(lambda v:v+np.column_stack((np.zeros((len(v),2)),
                             (v[:,0]-TAB_ROOT)*rise/(TAB_END-TAB_ROOT))))
    assert raised.bounding_box()[5]<0
    interference=(raised ^ swept).volume()+(raised ^ (cover-tabs)).volume()
    assert interference<LIMIT,interference
    return {"slide_and_removal_mm":33,"seated_mm3":seated,"shelf_gap_mm":SHELF_GAP,
            "lateral_clearance_per_side_mm":CLEARANCE,"tab_tip_rise_tested_mm":rise,
            "raised_tab_interference_mm3":interference,"slide_overlap_outside_keys_mm3":outside_keys,
            "withdrawal_2mm_seated_and_at_shelf_mm3":collisions,
            "bearing_overlap_after_extra_0p02mm_drop_mm3":bearing}


def mechanism(name,cover,core,visibility):
    _,receiver,_ = receiver_parts()
    data = receiver.to_mesh64()
    v = to_assembly(name,to_print(name,data.vert_properties[:,:3]).astype(np.float32).astype(float))
    missing = (mesh(v,data.tri_verts.copy())-cover).volume()
    assert missing<LIMIT, (name,missing)
    contact_dimensions = {}
    for label,x,z,expected in (("stem_running",17,-2,7.5+CLEARANCE),("flange_running",17,-5.5,TAB_EDGE),
                               ("flange_at_notch",DETENT_X,-5.5,TAB_EDGE)):
        measured = []
        for side in (-1,1):
            hit=cover.ray_cast((x,0,z),(x,side*14,z))[0]
            measured.append(abs(hit.position[1]))
        assert np.allclose(measured,expected,atol=.001),(name,label,measured)
        contact_dimensions[label+"_half_widths_mm"]=measured
    heights=[]
    for y in (-8.25,8.25):
        land=cover.ray_cast((20,y,-6),(20,y,1))[0].position[2]
        tip=cover.ray_cast((DETENT_X,y,-6),(DETENT_X,y,1))[0].position[2]
        heights.append(land-tip)
    assert np.allclose(heights,KEY_HEIGHT,atol=.001),heights
    contact_dimensions["downward_key_heights_mm"]=heights
    empty = {
        "open_channel":block((.36,-6.29,-9.09),(30.29,6.29,-.351)),
        "below_flange":block((.36,-9.29,-13.24),(32.99,9.29,-7.01)),
        "below_end_bridge":block((30.31,-10.49,-13.24),(32.99,10.49,-2.56)),
        "rear_gauge":block((-.5,-3,-16),(18,3,-10)),
        "hollow":block((8,-4,-21),(24,4,-13.3))}
    occupied={key:(cover ^ gauge).volume() for key,gauge in empty.items()}
    assert max(occupied.values())<LIMIT,(name,occupied)
    thickness=[]
    for y,z in itertools.product((-10,-4,4,10),(-16,-22)):
        hits=cover.ray_cast((90,y,z),(-30,y,z))
        width=hits[0].position[0]-hits[1].position[0]
        assert width>=1.8,(name,y,z,width)
        thickness.append([y,z,width])
    views=visibility(cover,core)
    assert all(v["bracket_rays"] and not v["exposed"] for v in views.values()),views
    return {"receiver_missing_mm3":missing,"gauge_occupancy_mm3":occupied,**contact_dimensions,
            "shell_sections_y_z_thickness_mm":thickness,"visibility":views}
