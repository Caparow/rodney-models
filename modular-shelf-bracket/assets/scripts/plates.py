"""Package and reopen separate plates for the bracket and cover."""
import argparse
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

from bambu import SWATCHES, native_save, mark_process_overrides
from covers import COLORS, OUT, ams
from a1mini import plate_center, profile_options, tray_color, trays
from materials import cover_stl, SINGLE_MATERIAL


def metadata(node):
    return {m.get("key"):m.get("value") for m in node.findall("metadata")}


def verify(path, groups, colors):
    with zipfile.ZipFile(path) as archive:
        settings=json.loads(archive.read("Metadata/project_settings.config"))
        assert settings["enable_prime_tower"]=="0" and settings["enable_support"]=="1"
        assert settings["filament_colour"]==[SWATCHES[c] for c in colors]
        config=ET.fromstring(archive.read("Metadata/model_settings.config"))
        model=ET.fromstring(archive.read(ams.MODEL_PATH))
        objects={o.get("id"):o for o in config.findall("object")}
        items={i.get("objectid"):i for i in model.findall(".//"+ams.q("item"))}
        plates=config.findall("plate")
        assert len(plates)==len(groups)
        instances=[]
        for plate in plates:
            instance,=plate.findall("model_instance")
            instances.append(metadata(instance)["object_id"])
        assert model.get("unit")=="millimeter"
        assert len(instances)==len(groups) and set(instances)==items.keys()==objects.keys()
        assert {metadata(obj)["name"] for obj in objects.values()}==groups.keys()
        bounds={}
        for oid,obj in objects.items():
            name=metadata(obj)["name"]
            parts=groups[name]
            component_root=model.find(".//"+ams.q("object")+"[@id='"+oid+"']")
            components={c.get("objectid"):c for c in component_root.iter(ams.q("component"))}
            config_parts=obj.findall("part")
            assert len(components)==len(config_parts)==len(parts)
            assert {metadata(part)["name"] for part in config_parts}==parts.keys()
            points=[]
            translation=None
            for part in config_parts:
                fields=metadata(part)
                source,slot=parts[fields["name"]]
                assert int(fields.get("extruder",metadata(obj)["extruder"]))==slot
                comp=components[part.get("id")]
                uri=comp.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path")
                child=ET.fromstring(archive.read(uri.lstrip("/"))).find(
                    ".//"+ams.q("object")+"[@id='"+part.get("id")+"']")
                v=np.array([[float(p.get(k)) for k in "xyz"] for p in child.iter(ams.q("vertex"))])
                f=np.array([[int(p.get(k)) for k in ("v1","v2","v3")] for p in child.iter(ams.q("triangle"))])
                for node in (comp,items[oid]):
                    tx=np.fromstring(node.get("transform"),sep=" ").reshape(4,3)
                    v=v@tx[:3]+tx[3]
                stl,faces=ams.read_stl(source)
                delta=v[f]-stl[faces]
                if translation is None:
                    translation=delta[0,0]
                assert np.max(np.abs(delta-translation))<3e-5,(path,name,fields["name"])
                points.extend((v.min(axis=0),v.max(axis=0)))
            bounds[name]=(np.min(points,axis=0),np.max(points,axis=0))
            assert abs(bounds[name][0][2])<3e-5,(path,name,bounds[name])
            lo,hi=bounds[name]
            plate_index=instances.index(oid)
            assert np.allclose((lo[:2]+hi[:2])/2,plate_center(plate_index),atol=.001),(name,lo,hi)
            if name=="Rounded bracket":
                assert plate_index==0


def plate_parts(name):
    colors=trays(name)
    return {name.title():{c.title():(OUT/name/cover_stl(name,c),colors.index(tray_color(name,c))+1) for c in COLORS[name]},
            "Rounded bracket":{"White":(OUT/"bracket/bracket-v1.stl",1)}}


def plate_layout(name,single):
    if single:
        color=SINGLE_MATERIAL.get(name,"white")
        return (color,),{name.title():{name.title():(OUT/name/cover_stl(name,"monochrome"),1)},
                "Rounded bracket":{"White":(OUT/"bracket/bracket-v1.stl",1)}}
    return trays(name),plate_parts(name)


def build(executable, name, *, single=False):
    colors,groups=plate_layout(name,single)
    target=OUT/name/("bracket-v1-"+name+("-set" if single else "-ams-set")+".3mf")
    package(executable,target,colors,groups)


def package(executable,target,colors,groups,*,infill_density=None):
    single=len(colors)==1
    assert single or infill_density is None
    folder=target.parent
    objects=[{"name":title,"parts":[{"name":part,"file":str(p),"color":slot-1}
                                     for part,(p,slot) in parts.items()]} for title,parts in groups.items()]
    objects.sort(key=lambda obj:obj["name"]!="Rounded bracket")
    for index,obj in enumerate(objects):
        obj["center_xy"]=plate_center(index)
    with TemporaryDirectory(dir=folder,prefix=".plate-") as dirname:
        tmp=Path(dirname)
        portable=tmp/"layout.3mf"
        ams.export_3mf(portable,objects,palette=[{"name":c.title(),"color":SWATCHES[c]+"FF"} for c in colors],
                       title=" and ".join(groups),margin=22,write_report=False)
        imported=tmp/"imported.3mf"
        options=profile_options(executable,tmp,colors) if single else ()
        native_save(executable,portable,imported,"--arrange","0",*options)
        seed=tmp/"palette.3mf"
        donor_project=nullcontext() if single else zipfile.ZipFile(folder/f"bracket-v1-{folder.name}-ams.3mf")
        with donor_project as cover, zipfile.ZipFile(imported) as src, \
             zipfile.ZipFile(seed,"w",zipfile.ZIP_DEFLATED) as dst:
            for entry in src.infolist():
                if not entry.filename.endswith(".png"):
                    donor=cover if entry.filename=="Metadata/project_settings.config" and not single else src
                    data=donor.read(entry.filename)
                    if single and entry.filename=="Metadata/project_settings.config":
                        settings=json.loads(data)
                        settings.update(filament_colour=[SWATCHES[colors[0]]],curr_bed_type="Textured PEI Plate",
                                        enable_prime_tower="0")
                        if infill_density is not None:
                            settings["sparse_infill_density"]=infill_density
                        mark_process_overrides(settings)
                        data=json.dumps(settings).encode()
                    if entry.filename=="Metadata/model_settings.config":
                        config=ET.fromstring(data)
                        for plate in config.findall("plate"):
                            config.remove(plate)
                        by_name={metadata(obj)["name"]:obj for obj in config.findall("object")}
                        for index,source in enumerate(objects,1):
                            title=source["name"]
                            plate=ET.SubElement(config,"plate")
                            for key,value in (("plater_id",str(index)),("plater_name",title)):
                                ET.SubElement(plate,"metadata",key=key,value=value)
                            obj=by_name[title]
                            instance=ET.SubElement(plate,"model_instance")
                            for key,value in (("object_id",obj.get("id")),("instance_id","0"),("identify_id",str(index))):
                                ET.SubElement(instance,"metadata",key=key,value=value)
                        data=ET.tostring(config,encoding="utf-8",xml_declaration=True)
                    dst.writestr(entry,data)
        final=tmp/target.name
        native_save(executable,seed,final)
        verify(final,groups,colors)
        reopened=tmp/"reopened.3mf"
        native_save(executable,final,reopened)
        verify(reopened,groups,colors)
        final.replace(target)
        print(target.name,len(groups),"plate(s)",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable",type=Path)
    args=parser.parse_args()
    for variant in COLORS:
        if variant=="cloud":
            continue  # Preserve the manually arranged two-plate project.
        build(args.executable,variant,single=variant in SINGLE_MATERIAL)
        if variant=="unicorn":
            build(args.executable,variant,single=True)
