"""Inspect the actual released STL/3MF files. Pass --bambu with a Studio executable to reopen every native project."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import itertools
import json
import math
import re
import xml.etree.ElementTree as ET
import zipfile

import manifold3d as md
import numpy as np

from bambu import inspect as inspect_ams, native_save
from plates import metadata, plate_layout, plate_parts, verify as verify_plate
from a1mini import trays
from bracket import OUT, ams, block, mesh, read_bracket, reference
from orientation import SHELF_GAP, to_assembly, to_print
from covers import COLORS, read_cover
from materials import cover_stl, SINGLE_MATERIAL
from interface_review import bracket_sections, mechanism, motion

LIMIT = .0001  # mm³, including binary STL roundoff


def visibility(cover, core):
    results = {}
    for label,axis,sign in [("front",0,1),("left",1,-1),("right",1,1),("underside",2,-1)]:
        transverse = [i for i in range(3) if i != axis]
        ranges = [(0,30),(-9,9),(-30,0)]
        hits = exposed = 0
        for a in np.arange(*ranges[transverse[0]],1.0)+.5:
            for b in np.arange(*ranges[transverse[1]],1.0)+.5:
                start = np.zeros(3)
                start[transverse] = (a,b)
                start[axis] = sign*90
                end = start.copy()
                end[axis] *= -1
                bracket_hits = core.ray_cast(start,end)
                if bracket_hits:
                    hits += 1
                    skin_hits = cover.ray_cast(start,end)
                    if not skin_hits or skin_hits[0].distance >= bracket_hits[0].distance:
                        exposed += 1
        results[label] = {"bracket_rays":hits,"exposed":exposed}
    return results


def topology(path):
    r = ams.validate_mesh(*ams.read_stl(path))
    assert r["passed"] and min(r["shell_signed_volumes_mm3"]) > 0, (path,r)
    return r


def bracket_review(core):
    old = reference("core_assembly")
    feature_checks = {}
    for name,edge,a,b,radius in [
        ("flange_lead",(30,8,-6),(1,0,0),(0,0,-1),.30),
        ("stem_lead",(30,0,0),(1,0,0),(0,0,1),.30),
        ("flange_shoulder",(18,9,-3),(0,1,0),(0,0,1),.30),
        ("wall_tip",(3,0,-30),(1,0,0),(0,0,-1),.30),
        ("wall_side",(3,9,-12),(1,0,0),(0,1,0),.30)]:
        a,b = np.asarray(a),np.asarray(b)
        center = np.asarray(edge)-radius*(a+b)
        sizes = []
        for angle in np.radians(np.arange(5,90,5)):
            ray = math.cos(angle)*a+math.sin(angle)*b
            hit = core.ray_cast(center+3*radius*ray,center)[0]
            sizes.append(float(np.linalg.norm(hit.position-center)))
        assert max(abs(v-radius) for v in sizes)<.002,(name,sizes)
        feature_checks[name] = [min(sizes),max(sizes)]
    added,removed = core-old,old-core
    assert added.volume()<LIMIT and 0 < removed.volume()<.01*old.volume()
    assert np.allclose(core.bounding_box(),(0,-9,-30,30,9,0),atol=1e-5)
    section_sizes=bracket_sections(core)
    screws = {}
    for kind in ("wall","shelf"):
        screw = reference("screw_"+kind+"_inspection")
        driver = md.Manifold.cylinder(38,3,3,64)
        driver = (driver.rotate((0,90,0)).translate((2.651,0,-20)) if kind=="wall"
                  else driver.rotate((180,0,0)).translate((20,0,-2.651)))
        overlap,access = (screw ^ core).volume(),(driver ^ core).volume()
        assert max(overlap,access)<LIMIT,(kind,overlap,access)
        screws[kind]={"seated_screw_mesh_mm3":overlap,"driver_mm3":access}
    return {"topology":topology(OUT/"bracket/bracket-v1.stl"),"added_mm3":added.volume(),
            "removed_mm3":removed.volume(),"measured_radius_ranges_mm":feature_checks,
            "bracket_sections":section_sizes,"screw_checks":screws}


def check_slice(path,name,combined,*,single=False):
    with zipfile.ZipFile(path) as archive:
        plate,=ET.fromstring(archive.read("Metadata/slice_info.config")).findall("plate")
        summary=metadata(plate)
        assert summary["outside"]=="false" and summary["support_used"]=="true",summary
        warnings=[w.get("msg") for w in plate.findall("warning")]
        assert all(w=="not_support_traditional_timelapse" for w in warnings),warnings
        names=[obj.get("name") for obj in plate.findall("object") if obj.get("skipped")=="false"]
        assert sorted(names)==sorted([name.title()]+(["Rounded bracket"] if combined else [])),names
        bed=json.loads(archive.read("Metadata/plate_1.json"))
        assert min(bed["bbox_all"][:2])>=0 and max(bed["bbox_all"][2:])<=180,bed["bbox_all"]
        gcode=archive.read("Metadata/plate_1.gcode")
        features=["Inner wall","Outer wall","Support","Support interface"]
        tower_sections=gcode.count(b"; FEATURE: Prime tower\n")
        assert tower_sections==0,(path,tower_sections)
        for feature in features:
            assert ("; FEATURE: "+feature+"\n").encode() in gcode,(path,feature)
        layers=int(re.search(rb"; total layer number: (\d+)",gcode)[1])
        assert layers>1 and b"; LAYER_HEIGHT: 0.16\n" in gcode
        used=plate.findall("filament")
        assert len(used)==(1 if single else len(trays(name))) and all(float(f.get("used_g"))>0 for f in used)
        result={"layers":layers,"prime_tower_sections":tower_sections,"filament_g":float(summary["weight"]),
                "estimated_seconds":int(summary["prediction"]),"first_layer_bounds_mm":bed["bbox_all"]}
        if name=="cloud":
            black=[n.get("layer_ranges") for n in plate.findall("layer_filament_lists/layer_filament_list")
                   if "1" in n.get("filament_list").split()]
            assert black, "No black inlays in sliced cloud"
            result["black_layer_ranges_zero_based"]=black
        return result


def registration(name,native):
    if name=="cloud":
        from cloud_wave import verify
        report=json.loads((OUT/name/"assets/cloud-wave-checks.json").read_text())
        return {file:verify(native,OUT/name/file,count) if native else report[file]
                for file,count in (("bracket-v1-cloud-ams.3mf",1),("bracket-v1-cloud-non-ams.3mf",2))}
    folder=OUT/name
    if name in SINGLE_MATERIAL:
        single_plate=folder/f"bracket-v1-{name}-set.3mf"
        palette,parts=plate_layout(name,True)
        result={"single_color_gap_mm":verify_plate(single_plate,parts,palette)}
        if native:
            with TemporaryDirectory(prefix="shelf-readback-") as dirname:
                sliced=Path(dirname)/single_plate.name
                native_save(native,single_plate,sliced,"--slice","1")
                verify_plate(sliced,parts,palette)
                result["single_color_slice"]=check_slice(sliced,name,True,single=True)
        return result
    cover=folder/f"bracket-v1-{name}-ams.3mf"
    plate=folder/f"bracket-v1-{name}-ams-set.3mf"
    colors=trays(name)
    result={"native_project":inspect_ams(cover,name),
            "plate_gap_mm":verify_plate(plate,plate_parts(name),colors)}
    single_plate=folder/f"bracket-v1-{name}-set.3mf"
    if name=="unicorn":
        palette,parts=plate_layout(name,True)
        result["single_color_gap_mm"]=verify_plate(single_plate,parts,palette)
    if native:
        with TemporaryDirectory(prefix="shelf-readback-") as dirname:
            for source,combined in ((cover,False),(plate,True)):
                sliced=Path(dirname)/source.name
                native_save(native,source,sliced,"--slice","1")
                if combined:
                    result["reopened_plate_gap_mm"]=verify_plate(sliced,plate_parts(name),colors)
                else:
                    result["reopened_native_project"]=inspect_ams(sliced,name)
                result["plate_slice" if combined else "cover_slice"]=check_slice(sliced,name,combined)
            if name=="unicorn":
                sliced=Path(dirname)/single_plate.name
                native_save(native,single_plate,sliced,"--slice","1")
                verify_plate(sliced,parts,palette)
                result["single_color_slice"]=check_slice(sliced,name,True,single=True)
    return result


def pose(name,mono,core):
    if name=="cloud":
        def face(y,z):
            return mono.ray_cast((80,y,z),(0,y,z))[0].position[0]
        relief=face(0,-25)-(face(-7,-25)+face(7,-25))/2
        angle=math.degrees(math.atan2(face(0,-25)-face(0,-31),6))
        inlays=read_cover(OUT/name/cover_stl(name,"black")).decompose()
        assert np.isclose(relief,1.186,atol=.02) and np.isclose(angle,45,atol=1) and len(inlays)==3,(relief,angle,len(inlays))
        return {"face_curvature_sagitta_over_14mm_chord_mm":relief,"face_downward_angle_deg":angle,
                "eye_and_smile_parts":len(inlays)}
    if name=="unicorn":
        horn=read_cover(OUT/name/"gold.stl")
        assert len(horn.decompose())==1 and horn.bounding_box()[0]>34
        assert len(read_cover(OUT/name/cover_stl(name,"black")).decompose())==2
        near_wall=mono.ray_cast((4,5,-60),(4,5,-15))[0].position[2]
        fore=mono.ray_cast((34,6,-50),(34,6,-15))[0].position[2]
        assert near_wall<-40 and fore>near_wall+12,(near_wall,fore)
        return {"horn_to_shelf_mm":-horn.bounding_box()[5],"trailing_hoof_z_mm":near_wall,"forehoof_z_mm":fore}
    return {}


def cover_review(name,core,native):
    folder=OUT/name
    checks={k:topology(folder/cover_stl(name,k)) for k in dict.fromkeys(("monochrome",*COLORS[name]))}
    mono=read_cover(folder/cover_stl(name,"monochrome"))
    bb=np.array(mono.bounding_box())
    tolerance=1e-6
    assert checks["monochrome"]["closed_shell_count"]==1 and bb[0]>=.35-tolerance and bb[5]<=-SHELF_GAP+tolerance
    # Use the serialized bed coordinates to compare shared material faces exactly.
    printed=mesh(*ams.read_stl(folder/cover_stl(name,"monochrome")))
    parts=[mesh(*ams.read_stl(folder/cover_stl(name,k))) for k in COLORS[name]]
    union=md.Manifold.batch_boolean(parts,md.OpType.Add)
    errors=[(printed-union).volume(),(union-printed).volume()]
    overlaps=[(a ^ b).volume() for a,b in itertools.combinations(parts,2)]
    assert len(union.decompose())==1 and max(errors+overlaps)<LIMIT,(name,errors,overlaps)
    return {"topology":checks,"size_depth_width_height_mm":(bb[3:]-bb[:3]).tolist(),
            "color_union_missing_extra_mm3":errors,"largest_pair_overlap_mm3":max(overlaps,default=0.),
            "pose":pose(name,mono,core),"fit":motion(mono,core),"interface":mechanism(name,mono,core,visibility),"package":registration(name,native)}


def review_pair():
    """Check the current models independently of historical print packages."""
    core=read_bracket()
    bracket=bracket_review(core)
    for name in ("cloud","owl","plain","unicorn"):
        cover=read_cover(OUT/name/cover_stl(name,"monochrome"))
        report={"bracket":bracket,
                name:{k:topology(OUT/name/cover_stl(name,k)) for k in sorted({"monochrome",*COLORS[name]})},
                "motion":motion(cover,core),"visibility":visibility(cover,core),
                "receiver_missing_mm3":(reference("receiver_insert_assembly")-cover).volume()}
        assert report["receiver_missing_mm3"]<LIMIT,report["receiver_missing_mm3"]
        assert all(not v["exposed"] for v in report["visibility"].values()),report["visibility"]
        if name=="cloud":
            report["face"]=pose(name,cover,core)
            white,black=[read_cover(OUT/name/cover_stl(name,k)) for k in ("white","black")]
            report["color_errors_mm3"]=[(white^black).volume(),(cover-(white+black)).volume(),((white+black)-cover).volume()]
            assert max(report["color_errors_mm3"])<LIMIT
        report["legacy_gauge_occupancy_mm3"]={"below_flange":(cover^block((.36,-9.29,-13.24),(32.99,9.29,-7.01))).volume(),
            "below_end_bridge":(cover^block((30.31,-10.49,-13.24),(32.99,10.49,-2.56))).volume()}
        report["sha256"]={str(f.relative_to(OUT)):hashlib.sha256(f.read_bytes()).hexdigest() for folder in ["bracket",name] for f in (OUT/folder).glob("*.stl")}
        (OUT/name/"assets"/(name+"-bracket-review.json")).write_text(json.dumps(report,indent=2)+"\n")
        print("Motion and concealment passed. Legacy gauge occupancy (mm³)", report["legacy_gauge_occupancy_mm3"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bambu",type=Path)
    parser.add_argument("--pair",action="store_true",help="Check the current bracket and current cover meshes")
    args=parser.parse_args()
    if args.pair:
        return review_pair()
    core=read_bracket()
    report={"intersection_limit_mm3":LIMIT,"bracket":bracket_review(core),"covers":{}}
    for k in COLORS:
        report["covers"][k]=cover_review(k,core,args.bambu)
        print(k,"passed",flush=True)
    report["sha256"]={p.relative_to(OUT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(OUT.glob("*/*")) if p.suffix in (".stl",".3mf")}
    (OUT/"assets/verification.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Bracket and cover checks passed",flush=True)


if __name__=="__main__":
    main()
