"""Prepare Bambu Studio's bundled A1 mini presets for the command-line slicer."""
import json

from materials import COLORS, SINGLE_MATERIAL

PRINTER = "Bambu Lab A1 mini 0.4 nozzle"
PROCESS = "0.20mm Strength @BBL A1M"
FILAMENT = "Generic PLA @BBL A1M"


# Bambu Studio places the next virtual A1 mini bed 1.2 bed widths to the right.
def plate_center(index):
    bed = 180
    return (bed/2 + index*1.2*bed, bed/2)


def tray_color(name,color):
    if name in SINGLE_MATERIAL:
        return SINGLE_MATERIAL[name]
    return color


def trays(name):
    return tuple(dict.fromkeys(tray_color(name,c) for c in COLORS[name]))


def preset(folder,name):
    data=json.loads((folder/(name+".json")).read_text())
    result=preset(folder,data["inherits"]) if "inherits" in data else {}
    for template in data.get("include",[]):
        result.update(preset(folder,template))
    result.update(data)
    for key in ("include","inherits"):
        result.pop(key,None)
    return result


def profile_options(executable,tmp,colors):
    profiles=executable.parents[1]/"Resources/profiles/BBL"
    machine=preset(profiles/"machine",PRINTER)
    process=preset(profiles/"process",PROCESS)
    filament=preset(profiles/"filament",FILAMENT)
    assert len(machine["machine_start_gcode"])>1000 and len(machine["change_filament_gcode"])>1000
    process.update(layer_height="0.16",initial_layer_print_height="0.2",
                   top_shell_layers="5",bottom_shell_layers="5",sparse_infill_pattern="gyroid",
                   enable_support="1",support_type="tree(auto)",
                   support_top_z_distance="0.16",support_bottom_z_distance="0.16",
                   support_interface_top_layers="3",support_threshold_angle="35",
                   enable_prime_tower="0",brim_type="auto_brim")
    paths=[]
    for key,settings in (("machine",machine),("process",process),("filament",filament)):
        path=tmp/(key+".json")
        path.write_text(json.dumps(settings))
        paths.append(str(path))
    return ("--load-settings",";".join(paths[:2]),"--load-filaments",";".join([paths[2]]*len(colors)))
