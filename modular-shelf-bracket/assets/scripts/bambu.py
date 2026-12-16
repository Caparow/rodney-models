"""Save unsliced Bambu projects with explicit AMS colors and validate native readback."""
import argparse
from tempfile import TemporaryDirectory
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
from covers import COLORS, OUT, ams
from a1mini import plate_center, FILAMENT, PRINTER, profile_options, tray_color, trays

from materials import cover_stl, SWATCHES, SINGLE_MATERIAL


# Studio can restore system preset values for process keys absent from this list.
PROCESS_KEYS = frozenset("""
    enable_support support_type support_threshold_angle support_interface_top_layers
    support_top_z_distance support_bottom_z_distance layer_height initial_layer_print_height
    wall_loops outer_wall_line_width sparse_infill_density sparse_infill_pattern
    top_shell_thickness top_shell_layers bottom_shell_layers brim_type enable_prime_tower
    flush_into_support
""".split())


def mark_process_overrides(settings):
    assert settings["enable_support"]=="1" and settings["support_type"]=="tree(auto)"
    overrides=settings.setdefault("different_settings_to_system",[""]*(len(settings["filament_colour"])+2))
    keys=set(overrides[0].split(";"))-{""}
    overrides[0]=";".join(sorted(keys | (PROCESS_KEYS & settings.keys())))


def check_process(archive):
    settings=json.loads(archive.read("Metadata/project_settings.config"))
    assert settings["enable_support"]=="1" and settings["support_type"]=="tree(auto)"
    keys=set(settings["different_settings_to_system"][0].split(";"))
    assert "enable_support" in keys, "Support missing from process overrides"
    return settings


def native_save(executable, source, target, *options):
    environment=os.environ.copy()
    if sys.platform=="darwin":
        state=target.parent/"macos-preview"
        state.mkdir(exist_ok=True)
        environment.update(CFFIXED_USER_HOME=str(state),ApplePersistenceIgnoreState="YES")
    subprocess.run([str(executable),*options,"--outputdir",str(target.parent),"--export-3mf",target.name,
                    str(source)],cwd=target.parent,env=environment,timeout=600,check=True)


def inspect(path, name):
    colors=COLORS[name]
    with zipfile.ZipFile(path) as archive:
        settings=json.loads(archive.read("Metadata/project_settings.config"))
        assert settings["filament_colour"]==[SWATCHES[k] for k in trays(name)]
        assert settings["printer_settings_id"]==PRINTER and settings["nozzle_diameter"]==["0.4"]
        assert settings["filament_settings_id"]==[FILAMENT]*len(trays(name))
        assert settings["enable_support"]=="1" and settings["enable_prime_tower"]=="0"
        config=ET.fromstring(archive.read("Metadata/model_settings.config"))
        objects=config.findall("object")
        assert len(objects)==1
        slots=[]
        for part in objects[0].findall("part"):
            fields={m.get("key"):m.get("value") for m in part.findall("metadata")}
            slots.append((fields["name"],int(fields["extruder"])))
        assert slots==[(k.title(),trays(name).index(tray_color(name,k))+1) for k in colors]
        model=ET.fromstring(archive.read(ams.MODEL_PATH))
        build_items=model.findall(".//"+ams.q("item"))
        assert len(build_items)==1 and model.get("unit")=="millimeter"
        components=model.findall(".//"+ams.q("component"))
        assert len(components)==len(colors)
        translation=None
        bounds=[]
        max_error=0.
        for color,comp in zip(colors,components,strict=True):
            uri=comp.get("{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}path").lstrip("/")
            child=ET.fromstring(archive.read(uri)).find(".//"+ams.q("object")+"[@id='"+comp.get("objectid")+"']")
            v=np.array([[float(p.get(k)) for k in "xyz"] for p in child.iter(ams.q("vertex"))])
            f=np.array([[int(p.get(k)) for k in ("v1","v2","v3")] for p in child.iter(ams.q("triangle"))])
            for node in (comp,build_items[0]):
                tx=np.fromstring(node.get("transform"),sep=" ").reshape(4,3)
                v=v@tx[:3]+tx[3]
            bounds.extend([v.min(axis=0),v.max(axis=0)])
            stl,faces=ams.read_stl(OUT/name/cover_stl(name,color))
            delta=v[f]-stl[faces]
            if translation is None:
                translation=delta[0,0]
            max_error=max(max_error,float(np.abs(delta-translation).max()))
        lo,hi=np.min(bounds,axis=0),np.max(bounds,axis=0)
        assert abs(lo[2])<.001 and np.allclose((lo[:2]+hi[:2])/2,plate_center(0),atol=.001)
        assert max_error<2e-5,(name,max_error)
    return {"project_palette":settings["filament_colour"],"parts":slots,"geometry_max_error_mm":max_error}


def build_ams(executable,name,target):
    folder=OUT/name
    with TemporaryDirectory(dir=folder,prefix=".bambu-") as dirname:
        tmp=Path(dirname)
        original=tmp/"native.3mf"
        seed=tmp/"with_palette.3mf"
        final=tmp/target.name
        colors=trays(name)
        geometry=tmp/"layout.3mf"
        parts=[{"file":str(folder/cover_stl(name,k)),"name":k.title(),"color":colors.index(tray_color(name,k))}
               for k in COLORS[name]]
        ams.export_3mf(geometry,[{"name":name.title(),"parts":parts,"center_xy":plate_center(0)}],
                       palette=[{"name":c.title(),"color":SWATCHES[c]+"FF"} for c in colors],
                       title=name.title()+" shelf cover",margin=22,write_report=False)
        native_save(executable,geometry,original,"--arrange","0",*profile_options(executable,tmp,colors))
        count=len(colors)
        with zipfile.ZipFile(original) as src, zipfile.ZipFile(seed,"w",zipfile.ZIP_DEFLATED) as dst:
            for entry in src.infolist():
                if entry.filename.endswith(".png"):
                    continue  # Bambu regenerates thumbnails after the palette change.
                data=src.read(entry)
                if entry.filename=="Metadata/project_settings.config":
                    settings=json.loads(data)
                    settings.update(curr_bed_type="Textured PEI Plate",
                        flush_volumes_matrix=[str(0 if a==b else 650 if a=="black" and b=="white" else
                                                  450 if b=="white" else 320) for a in colors for b in colors],
                        flush_volumes_vector=["140"]*(2*count),
                        filament_colour=[SWATCHES[k] for k in colors],filament_self_index=[str(i+1) for i in range(count)],
                        filament_extruder_variant=[settings["filament_extruder_variant"][0]]*count,
                        filament_map=["1"]*count)
                    mark_process_overrides(settings)
                    data=json.dumps(settings).encode()
                dst.writestr(entry,data)
        native_save(executable,seed,final)
        inspect(final,name)
        reopened=tmp/"ams_reopened.3mf"
        native_save(executable,final,reopened)
        print(name,inspect(reopened,name),flush=True)
        final.replace(target)


def build(executable,name):
    if name=="cloud":
        from cloud_wave import main as build_cloud
        build_cloud(executable)
    else:
        build_ams(executable,name,OUT/name/f"bracket-v1-{name}-ams.3mf")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("executable",type=Path)
    p.add_argument("variants",nargs="+",choices=tuple(k for k in COLORS if k not in SINGLE_MATERIAL))
    args=p.parse_args()
    for variant in args.variants:
        build(args.executable,variant)
