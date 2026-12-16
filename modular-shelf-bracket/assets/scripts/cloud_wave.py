"""Build the cloud and three flat-backed inlays in millimeters."""
import json
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from xml.etree import ElementTree as ET

import numpy as np
from bambu import build_ams, native_save, mark_process_overrides, check_process
from plates import package, metadata
from bracket import OUT, ams, block, md, read_bracket, write_part, reference
from covers import read_cover
from interface_review import motion
from orientation import to_print

CLEARANCE = .16
SEAT = .72
FLOOR = 1.2
FACE_DIR = np.array([1.,0.,-1.])/np.sqrt(2)


def make_piece(cloud,part):
    data=part.to_mesh64()
    points=data.vert_properties[:,:3]
    # The short principal axis points along the local insertion direction.
    normal=np.linalg.eigh(np.cov(points.T))[1][:,0]
    if normal@FACE_DIR<0:
        normal=-normal
    up=np.cross(normal,[0.,1.,0.])
    up/=np.linalg.norm(up)
    basis=np.array([np.cross(up,normal),up,normal])
    origin=data.vert_properties[:,:3].mean(axis=0)
    local=np.column_stack((basis,-basis@origin))
    world=np.column_stack((basis.T,origin))
    front=cloud.transform(local)
    # Offset the projection to avoid coincident edges on the curved face.
    silhouette=part.transform(local).project().offset(.035).simplify(.025)
    assert len(silhouette.to_polygons())==1
    opening=silhouette.offset(CLEARANCE).simplify(.01)
    rim=opening.to_polygons()[0]
    depths=[front.ray_cast((x,y,6),(x,y,-6))[0].position[2] for x,y in rim]
    seat=min(depths)-SEAT
    def prism(profile,start,end):
        return profile.extrude(end-start).translate((0,0,start))
    pocket=prism(opening,seat,6)
    pad=prism(opening.offset(.8),seat-FLOOR,seat)
    piece=(front ^ prism(silhouette,seat,6)).simplify(.002)
    assert len(piece.decompose())==1
    return pocket.transform(world),pad.transform(world),piece.translate((0,0,-seat)),piece.transform(world),normal


def build(folder):
    cloud=read_cover(OUT/"cloud/bracket-v1-cloud-monochrome.stl")
    black=read_cover(OUT/"cloud/bracket-v1-cloud-ams-black.stl")
    parts=sorted(black.decompose(),key=lambda p:p.bounding_box()[1])
    assert len(parts)==3
    body=cloud
    inserts=md.Manifold()
    for part,x in zip(parts,(-13.,0.,13.)):
        pocket,pad,flat,installed,normal=make_piece(cloud,part)
        body=((body+pad)-pocket).simplify(.0001)
        inserts+=flat.translate((x,0,0))
        for travel in np.arange(0,4.1,.1):
            assert (installed.translate(normal*travel)^body).volume()<.0001
    assert len(body.decompose())==1 and len(inserts.decompose())==3
    write_part(folder/"bracket-v1-cloud-non-ams-body.stl",body,lambda v:to_print("cloud",v))
    write_part(folder/"bracket-v1-cloud-non-ams-face.stl",inserts,lambda v:v-inserts.bounding_box()[:3])
    printed=read_cover(folder/"bracket-v1-cloud-non-ams-body.stl")
    assert (reference("receiver_insert_assembly")-printed).volume()<.0001
    return motion(printed,read_bracket())



def add_settings(node,settings):
    for key,value in settings.items():
        ET.SubElement(node,"metadata",key=key,value=value)


def wave_project(executable,source,target,body,ams_face):
    # Keep the receiver solid while allowing sparse infill between the cloud skins.
    vertices,_=ams.read_stl(body)
    center=(vertices.min(0)+vertices.max(0))/2
    cube=block((-4.5,-11,-16.5),(4.5,11,16.5)).to_mesh64()
    verts="".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x,y,z in cube.vert_properties[:,:3])
    faces="".join(f'<triangle v1="{i}" v2="{j}" v3="{k}"/>' for i,j,k in cube.tri_verts)
    solid={"wall_loops":"6","sparse_infill_density":"100%"}
    with TemporaryDirectory(dir=target.parent) as tmp:
        seed=Path(tmp)/"wave.3mf"
        with zipfile.ZipFile(source) as src,zipfile.ZipFile(seed,"w",zipfile.ZIP_DEFLATED) as dst:
            model=src.read(ams.MODEL_PATH)
            tree=ET.fromstring(model)
            item=tree.find(".//"+ams.q("item"))
            tx=np.fromstring(item.get("transform"),sep=" ").reshape(4,3)
            assert np.allclose(tx[:3],np.eye(3))
            pos=np.array([90.,90.,0.])-center*[1,1,0]+[4.5,0,16.5]-tx[3]
            move=" ".join(map(str,pos))
            ids=[int(o.get("id")) for o in tree.iter(ams.q("object"))]
            ids.extend(int(o.get("objectid")) for o in tree.iter(ams.q("component")))
            mid=str(max(ids)+1)
            component=f'<component p:path="/3D/Objects/object_1.model" objectid="{mid}" p:UUID="{uuid4()}" transform="1 0 0 0 1 0 0 0 1 {move}"/>'
            geometry=f'<object id="{mid}" p:UUID="{uuid4()}" type="model"><mesh><vertices>{verts}</vertices><triangles>{faces}</triangles></mesh></object>'
            for name in src.namelist():
                data=src.read(name)
                if name==ams.MODEL_PATH:
                    data=model.replace(b"</components>",component.encode()+b"</components>",1)
                elif name=="3D/Objects/object_1.model":
                    data=data.replace(b"</resources>",geometry.encode()+b"</resources>")
                elif name=="Metadata/model_settings.config":
                    config=ET.fromstring(data)
                    objects=config.findall("object")
                    modifier=ET.SubElement(objects[0],"part",id=mid,subtype="modifier_part",uuid=str(uuid4()))
                    add_settings(modifier,{"name":"Solid receiver",**solid})
                    if not ams_face:
                        add_settings(objects[1],{**solid,"enable_support":"1"})
                    data=ET.tostring(config,encoding="utf-8",xml_declaration=True)
                elif name=="Metadata/project_settings.config":
                    settings=json.loads(data)
                    settings.update(wall_loops="1",outer_wall_line_width="0.46",
                                    sparse_infill_pattern="gyroid",sparse_infill_density="15%",
                                    layer_height="0.2",top_shell_layers="3",bottom_shell_layers="3",
                                    top_shell_thickness="0.6",support_top_z_distance="0.2",
                                    support_bottom_z_distance="0.2")
                    if ams_face:
                        settings.update(enable_prime_tower="1",wipe_tower_x=["15"],wipe_tower_y=["130"],
                                        flush_into_support="0",flush_volumes_matrix=["0","320","800","0"])
                    mark_process_overrides(settings)
                    data=json.dumps(settings).encode()
                dst.writestr(name,data)
        native_save(executable,seed,target)


def verify(executable,target,count):
    with TemporaryDirectory(dir=target.parent) as tmp:
        checks=[]
        for index in range(1,count+1):
            sliced=Path(tmp)/f"{index}.3mf"
            native_save(executable,target,sliced,"--slice",str(index))
            with zipfile.ZipFile(sliced) as z:
                settings=check_process(z)
                overrides=set(settings["different_settings_to_system"][0].split(";"))
                assert {"wall_loops","sparse_infill_pattern","sparse_infill_density"}<=overrides
                assert settings["sparse_infill_pattern"]=="gyroid" and settings["wall_loops"]=="1"
                cfg=ET.fromstring(z.read("Metadata/model_settings.config"))
                if index==1:
                    mod,=cfg.findall(".//part[@subtype='modifier_part']")
                    assert metadata(mod)["wall_loops"]=="6" and metadata(mod)["sparse_infill_density"]=="100%"
                plate,=ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate")
                info=metadata(plate)
                code=z.read(f"Metadata/plate_{index}.gcode")
                warnings=[w.get("msg") for w in plate.findall("warning")]
                assert all(w=="not_support_traditional_timelapse" for w in warnings)
                assert info["outside"]=="false" and all(obj.get("skipped")=="false" for obj in plate.findall("object"))
                assert b"; FEATURE: Outer wall" in code
                if index==1:
                    assert b"; FEATURE: Sparse infill" in code and b"; FEATURE: Support interface" in code
                else:
                    assert b"; FEATURE: Sparse infill" not in code
                    assert b"; FEATURE: Support" not in code
                checks.append(dict(plate=index,weight_g=float(info["weight"]),seconds=int(info["prediction"]),
                                   warnings=warnings,support_paths=b"; FEATURE: Support" in code))
        return checks


def main(executable):
    cloud=OUT/"cloud"
    with TemporaryDirectory(dir=cloud) as tmp:
        folder=Path(tmp)
        report={"motion":build(folder),"side_clearance_mm":CLEARANCE,"minimum_seat_target_mm":SEAT}
        body=folder/"bracket-v1-cloud-non-ams-body.stl"
        face=folder/"bracket-v1-cloud-non-ams-face.stl"
        base=folder/"base.3mf"
        groups={"White cloud":{"Body":(body,1)},"Black face":{"Eyes and smile":(face,1)}}
        package(executable,base,("white",),groups)
        glue=folder/"bracket-v1-cloud-non-ams.3mf"
        wave_project(executable,base,glue,body,False)
        report[glue.name]=verify(executable,glue,2)
        ams_cloud=folder/"bracket-v1-cloud-ams.3mf"
        source=folder/"ams-source.3mf"
        build_ams(executable,"cloud",source)
        wave_project(executable,source,ams_cloud,cloud/"bracket-v1-cloud-ams-white.stl",True)
        report[ams_cloud.name]=verify(executable,ams_cloud,1)
        for file in (body,face,glue,ams_cloud):
            file.replace(cloud/file.name)
        (cloud/"assets/cloud-wave-checks.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
