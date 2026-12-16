"""Build the finalized Bambu Studio projects and test their sliced readback."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
import zipfile

import bambu
from bracket import OUT
from plates import metadata, package, plate_layout


def check_plate(executable,path,index,expected,settings):
    with TemporaryDirectory(dir=path.parent) as folder:
        sliced=Path(folder)/path.name
        bambu.native_save(executable,path,sliced,"--slice",str(index))
        with zipfile.ZipFile(sliced) as archive:
            bambu.check_process(archive)
            plate,=ET.fromstring(archive.read("Metadata/slice_info.config")).findall("plate")
            info=metadata(plate)
            assert info["outside"]=="false" and int(info["index"])==index,info
            obj,=plate.findall("object")
            assert obj.get("skipped")=="false" and obj.get("name")==expected,obj.attrib
            warnings=[w.get("msg") for w in plate.findall("warning")]
            assert all(w=="not_support_traditional_timelapse" for w in warnings),warnings
            base=f"Metadata/plate_{index}"
            bounds=json.loads(archive.read(base+".json"))["bbox_all"]
            assert min(bounds[:2])>=0 and max(bounds[2:])<=180,bounds
            code=archive.read(base+".gcode")
            assert b"; FEATURE: Outer wall" in code
            supports=info["support_used"]=="true"
            assert (b"; FEATURE: Support" in code)==supports==(settings["enable_support"]=="1")
            count=1 if expected=="Rounded bracket" else len(settings["filament_colour"])
            used=[f for f in plate.findall("filament") if float(f.get("used_g"))>0]
            assert len(used)==count,(path,index,len(used))
            return dict(plate=index,object=expected,weight_g=float(info["weight"]),
                        seconds=int(info["prediction"]),supports=supports,warnings=warnings)


def check(executable,path,names):
    with zipfile.ZipFile(path) as archive:
        settings=json.loads(archive.read("Metadata/project_settings.config"))
        config=ET.fromstring(archive.read("Metadata/model_settings.config"))
        assert len(config.findall("plate"))==len(names)
        assert settings["nozzle_diameter"]==["0.4"]
    plates=[check_plate(executable,path,i,name,settings) for i,name in enumerate(names,1)]
    return dict(plates=plates,layer_height_mm=float(settings["layer_height"]),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def main(executable):
    projects=[(OUT/"bracket/bracket-v1.3mf",["Rounded bracket"])]
    for name in ("owl","plain"):
        colors,groups=plate_layout(name,True)
        title=name.title()
        path=OUT/name/f"bracket-v1-{name}.3mf"
        package(executable,path,colors,{title:groups[title]})
        projects.append((path,[title]))
        if name=="owl":
            pair=OUT/name/"bracket-v1-owl-set.3mf"
            package(executable,pair,colors,groups)
            projects.append((pair,["Rounded bracket",title]))
    bambu.build(executable,"cloud")
    bambu.build(executable,"unicorn")
    projects.append((OUT/"unicorn/bracket-v1-unicorn-ams.3mf",["Unicorn"]))
    report={}
    for path,names in projects:
        report[path.name]=check(executable,path,names)
        print(path.name,report[path.name],flush=True)
    (OUT/"assets/print-checks.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
