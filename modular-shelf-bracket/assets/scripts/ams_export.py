"""Write and validate millimeter STL meshes and multipart Core 3MF packages."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
import zipfile

import numpy as np


CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_PATH = "3D/3dmodel.model"
MODEL_REL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
ET.register_namespace("", CORE)

DEFAULT_PALETTE = [
    {"name": "White body", "color": "#F4F4F0FF"},
    {"name": "Black eyes", "color": "#171A20FF"},
    {"name": "Green accents - may be remapped to red", "color": "#42B85CFF"},
]


def q(name):
    return "{" + CORE + "}" + name


def _xml(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def _fmt(value):
    return format(float(value), ".12g")


def _rgba(value):
    value = value.upper()
    if re.fullmatch(r"#[0-9A-F]{6}", value):
        return value + "FF"
    if not re.fullmatch(r"#[0-9A-F]{8}", value):
        raise ValueError(f"Invalid RGBA color: {value!r}")
    return value


def weld(vertices, faces, decimals=7):
    """Merge duplicate points to 0.0000001 mm; do not delete/reverse faces."""
    v = np.asarray(vertices, dtype=np.float64).reshape((-1, 3))
    f = np.asarray(faces, dtype=np.int64).reshape((-1, 3))
    if not len(v) or not len(f) or not np.isfinite(v).all():
        raise ValueError("Mesh must contain finite vertices and triangles")
    if f.min() < 0 or f.max() >= len(v):
        raise ValueError("Triangle references a vertex outside the mesh")
    _, unique_indices, inv = np.unique(np.round(v, decimals), axis=0,
                                        return_index=True, return_inverse=True)
    return v[unique_indices], inv[f]


def read_stl(path):
    """Read binary or ASCII STL, preserving winding and all faces."""
    data = Path(path).read_bytes()
    if len(data) >= 84 and len(data) == 84 + 50 * struct.unpack_from("<I", data, 80)[0]:
        n = struct.unpack_from("<I", data, 80)[0]
        dtype = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
        raw = np.frombuffer(data, dtype=dtype, count=n, offset=84)
        vertices = raw["v"].reshape((-1, 3)).astype(np.float64)
    else:
        pattern = rb"\bvertex\s+([+\-.0-9eE]+)\s+([+\-.0-9eE]+)\s+([+\-.0-9eE]+)"
        rows = re.findall(pattern, data)
        if not rows or len(rows) % 3:
            raise ValueError(f"Invalid or empty STL: {path}")
        vertices = np.asarray(rows, dtype=np.float64)
    faces = np.arange(len(vertices), dtype=np.int64).reshape((-1, 3))
    return weld(vertices, faces)


def sanitize_mesh(vertices, faces, stl_precision=True):
    """Canonicalize precision and drop ONLY collapsed zero-area triangles.

    CAD tessellators sometimes emit degenerate triangles at a spherical pole.
    Welding the coincident pole vertices makes these triangles [a,a,b]. They
    cover no area and enclose no volume. Removing them is not hole filling or
    remeshing. Noncollapsed small triangles, holes, duplicate faces, winding,
    and other topology defects are deliberately left for validation to reject.

    When stl_precision=True, coordinates are quantized to binary STL float32
    first. Use these returned arrays for BOTH STL and 3MF so rounding cannot
    create different color-part meshes in the two formats. A volume change
    >=0.001 percent raises an error instead of silently changing the model.
    Returns (vertices, faces, cleanup_report).
    """
    source_v = np.asarray(vertices, dtype=np.float64).reshape((-1, 3))
    source_f = np.asarray(faces, dtype=np.int64).reshape((-1, 3))
    if not len(source_v) or not len(source_f) or not np.isfinite(source_v).all():
        raise ValueError("Cannot sanitize an empty/nonfinite mesh")
    if source_f.min() < 0 or source_f.max() >= len(source_v):
        raise ValueError("Cannot sanitize invalid triangle indices")
    tri = source_v[source_f]
    before_volume = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
    canonical_v = source_v.astype(np.float32).astype(np.float64) if stl_precision else source_v.copy()
    if not np.isfinite(canonical_v).all():
        raise ValueError("Coordinate outside STL precision range")
    quantization = float(np.abs(canonical_v - source_v).max(initial=0))
    v, f = weld(canonical_v, source_f)
    collapsed = (f[:, 0] == f[:, 1]) | (f[:, 0] == f[:, 2]) | (f[:, 1] == f[:, 2])
    removed = int(np.count_nonzero(collapsed))
    f = f[~collapsed]
    if not len(f):
        raise ValueError("All triangles collapsed")
    used, inverse = np.unique(f, return_inverse=True)
    v = v[used]
    f = inverse.reshape((-1, 3))
    tri = v[f]
    after_volume = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
    relative_change = abs(after_volume - before_volume) / max(abs(before_volume), 1e-12)
    if relative_change >= 1e-5:
        raise ValueError(f"Canonicalization changed signed volume by {100*relative_change:.9g}%")
    cleanup = {
        "operation": "Merge coincident vertices; discard only repeated-index zero-area triangles",
        "stl_float32_precision": bool(stl_precision),
        "input_vertices": len(source_v), "output_vertices": len(v),
        "input_triangles": len(source_f), "output_triangles": len(f),
        "removed_collapsed_triangles": removed,
        "max_coordinate_quantization_mm": quantization,
        "volume_before_mm3": before_volume, "volume_after_mm3": after_volume,
        "volume_change_percent": 100 * relative_change,
        "hole_filling": False, "remeshing": False, "face_reorientation": False,
    }
    return v, f, cleanup


def write_binary_stl(path, vertices, faces):
    """Write validated canonical mesh; return the SAME arrays for 3MF export."""
    v, f, cleanup = sanitize_mesh(vertices, faces, stl_precision=True)
    validation = validate_mesh(v, f)
    if not validation["passed"]:
        raise ValueError(f"Refusing to write invalid STL {path}: {validation}")
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    dtype = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    records = np.zeros(len(f), dtype=dtype)
    records["normal"] = n
    records["v"] = tri
    header = b"OpenAI CAD canonical mesh; zero-area pole triangles removed".ljust(80, b" ")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + struct.pack("<I", len(f)) + records.tobytes())
    # STL roundtrip is a separate parse, including its actual float32 bytes.
    rv, rf = read_stl(path)
    reread = validate_mesh(rv, rf)
    if not reread["passed"] or abs(reread["volume_mm3"] - validation["volume_mm3"]) > max(1e-8, validation["volume_mm3"] * 1e-10):
        raise ValueError(f"STL readback changed mesh or topology: {path}")
    return {"vertices": v, "faces": f, "cleanup": cleanup, "validation": reread}


def validate_mesh(vertices, faces):
    """Check manifold edges, triangle winding, component and signed volume."""
    v, f = weld(vertices, faces)
    tri = v[f]
    doubled_area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    repeated = (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 2] == f[:, 0])
    degenerate = int(np.count_nonzero((doubled_area < 1e-12) | repeated))
    edges = np.stack((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]), axis=1).reshape((-1, 2))
    ordered = np.sort(edges, axis=1)
    unique_edges, inv, counts = np.unique(ordered, axis=0, return_inverse=True, return_counts=True)
    signs = np.where(edges[:, 0] < edges[:, 1], 1, -1)
    balances = np.bincount(inv, weights=signs, minlength=len(counts))
    boundary = int(np.count_nonzero(counts == 1))
    nonmanifold = int(np.count_nonzero(counts > 2))
    inconsistent = int(np.count_nonzero((counts == 2) & (balances != 0)))
    _, face_counts = np.unique(np.sort(f, axis=1), axis=0, return_counts=True)
    duplicates = int(np.sum(face_counts - 1))
    # Component connectivity through triangle edges. Point-only contacts do not
    # fuse parts for this report, which avoids silently accepting such a joint.
    parent = np.arange(len(f), dtype=np.int64)
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = int(parent[a])
        return a
    edge_first = {}
    for i, edge_id in enumerate(inv):
        face_id = i // 3
        old = edge_first.setdefault(int(edge_id), face_id)
        a, b = find(old), find(face_id)
        if a != b:
            parent[a] = b
    labels = np.asarray([find(i) for i in range(len(f))])
    distinct = np.unique(labels)
    signed = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])) / 6
    volumes = [float(signed[labels == label].sum()) for label in distinct]
    report = {
        "vertices": len(v), "triangles": len(f),
        "boundary_edges": boundary, "nonmanifold_edges": nonmanifold,
        "inconsistently_wound_edges": inconsistent,
        "degenerate_triangles": degenerate, "duplicate_triangles": duplicates,
        "watertight": boundary == 0 and nonmanifold == 0,
        "consistent_winding": inconsistent == 0,
        "closed_shell_count": len(distinct), "shell_signed_volumes_mm3": volumes,
        "volume_mm3": float(signed.sum()),
        "bounds_mm": [v.min(axis=0).tolist(), v.max(axis=0).tolist()],
    }
    report["passed"] = (report["watertight"] and report["consistent_winding"] and
                         not degenerate and not duplicates and report["volume_mm3"] > 0)
    return report


def _load_part(part, base_dir):
    if "file" in part:
        return read_stl(Path(base_dir) / part["file"])
    return weld(part["vertices"], part["faces"])


def export_3mf(path, objects, palette=None, title="Modular shelf bracket",
               base_dir=".", margin=10.0, gap=12.0, bambu_hints=True,
               thumbnail=None, write_report=True):
    """Export grouped color objects and verify the package by reading it back.

    `objects` is a list of {name, parts[, transform, center_xy]}. Each part is {name,
    color, file}, or {name, color, vertices, faces}. Color is a zero-based index
    into `palette`. All parts of a group retain the same relative coordinates.
    Layout is one row, with each group's minimum Z set to 0. Filament slot
    hints are logical indices 1..N, not physical AMS tray IDs.
    """
    path = Path(path)
    palette = [dict(p) for p in (DEFAULT_PALETTE if palette is None else palette)]
    for p in palette:
        p["color"] = _rgba(p["color"])
    if not objects or not palette:
        raise ValueError("At least one printable object and one color are required")
    root = ET.Element(q("model"), {"unit": "millimeter", "{http://www.w3.org/XML/1998/namespace}lang": "en-US"})
    for k, value in (("Title", title), ("Application", "OpenAI-CAD-3MF-exporter-1.0"),
                     ("Description", "Unsliced, grouped color geometry. Select your printer and map logical colors to actual filaments.")):
        ET.SubElement(root, q("metadata"), {"name": k}).text = value
    resources = ET.SubElement(root, q("resources"))
    materials = ET.SubElement(resources, q("basematerials"), {"id": "1"})
    for p in palette:
        ET.SubElement(materials, q("base"), {"name": p["name"], "displaycolor": p["color"]})
    build = ET.SubElement(root, q("build"))
    config = ET.Element("config")
    manifest_objects = []
    object_id, x_offset = 2, float(margin)
    for object_index, obj in enumerate(objects):
        if not obj.get("parts"):
            raise ValueError(f"No parts in {obj.get('name')!r}")
        transform = np.asarray(obj.get("transform", np.eye(4)), dtype=float)
        if transform.shape != (4, 4) or not np.isfinite(transform).all() or not np.allclose(transform[3], [0, 0, 0, 1]):
            raise ValueError("Object transform must be a finite affine 4x4 matrix")
        det = np.linalg.det(transform[:3, :3])
        if abs(det) < 1e-12:
            raise ValueError("Singular object transform")
        parts = []
        for part in obj["parts"]:
            color_index = int(part.get("color", 0))
            if color_index < 0 or color_index >= len(palette):
                raise ValueError(f"Color index {color_index} has no palette entry")
            vertices, faces = _load_part(part, base_dir)
            vertices = vertices @ transform[:3, :3].T + transform[:3, 3]
            if det < 0:
                faces = faces[:, [0, 2, 1]]
            report = validate_mesh(vertices, faces)
            if not report["passed"]:
                raise ValueError(f"Invalid mesh {part['name']}: {report}")
            parts.append((part, color_index, vertices, faces, report))
        lower = np.min([v.min(axis=0) for _, _, v, _, _ in parts], axis=0)
        upper = np.max([v.max(axis=0) for _, _, v, _, _ in parts], axis=0)
        translation = np.asarray([x_offset, margin, 0.0]) - lower
        if "center_xy" in obj:
            translation[:2] = np.asarray(obj["center_xy"]) - (lower[:2] + upper[:2])/2
        part_ids, part_reports = [], []
        for part, color_index, vertices, faces, report in parts:
            oid = object_id
            object_id += 1
            part_ids.append(oid)
            # Translate every part by the SAME vector; alignment is retained.
            vertices = vertices + translation
            element = ET.SubElement(resources, q("object"), {
                "id": str(oid), "type": "model", "name": part["name"],
                "pid": "1", "pindex": str(color_index)})
            mesh = ET.SubElement(element, q("mesh"))
            vs, ts = ET.SubElement(mesh, q("vertices")), ET.SubElement(mesh, q("triangles"))
            for vertex in vertices:
                ET.SubElement(vs, q("vertex"), dict(zip("xyz", map(_fmt, vertex))))
            for a, b, c in faces:
                ET.SubElement(ts, q("triangle"), {"v1": str(int(a)), "v2": str(int(b)), "v3": str(int(c))})
            part_reports.append({"id": oid, "name": part["name"], "palette_index": color_index,
                                 "logical_filament": color_index + 1, "validation": report})
        gid = object_id
        object_id += 1
        group = ET.SubElement(resources, q("object"), {"id": str(gid), "type": "model", "name": obj["name"]})
        components = ET.SubElement(group, q("components"))
        for oid in part_ids:
            ET.SubElement(components, q("component"), {"objectid": str(oid)})
        ET.SubElement(build, q("item"), {"objectid": str(gid), "printable": "1"})
        co = ET.SubElement(config, "object", {"id": str(gid)})
        ET.SubElement(co, "metadata", {"key": "name", "value": obj["name"]})
        ET.SubElement(co, "metadata", {"key": "extruder", "value": str(parts[0][1] + 1)})
        for oid, (part, color_index, _, faces, _) in zip(part_ids, parts):
            cp = ET.SubElement(co, "part", {"id": str(oid), "subtype": "normal_part"})
            ET.SubElement(cp, "metadata", {"key": "name", "value": part["name"]})
            ET.SubElement(cp, "metadata", {"key": "extruder", "value": str(color_index + 1)})
        manifest_objects.append({"id": gid, "name": obj["name"], "parts": part_reports,
                                 "translation_mm": translation.tolist(),
                                 "bounds_mm": [(lower + translation).tolist(), (upper + translation).tolist()]})
        x_offset += upper[0] - lower[0] + gap
    # A simple model_settings config is deliberately separate from printer,
    # filament, or process presets; it only names parts and hints color slots.
    relationships = ET.Element("Relationships", {"xmlns": RELS})
    ET.SubElement(relationships, "Relationship", {"Target": "/" + MODEL_PATH,
                    "Id": "rel-model", "Type": MODEL_REL_TYPE})
    content_types = ET.Element("Types", {"xmlns": TYPES})
    for extension, content_type in (("rels", "application/vnd.openxmlformats-package.relationships+xml"),
                                    ("model", "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"),
                                    ("config", "application/xml"), ("json", "application/json")):
        ET.SubElement(content_types, "Default", {"Extension": extension, "ContentType": content_type})
    if thumbnail is not None:
        ET.SubElement(content_types, "Default", {"Extension": "png", "ContentType": "image/png"})
        ET.SubElement(relationships, "Relationship", {"Target": "/Metadata/thumbnail.png", "Id": "rel-thumbnail",
                        "Type": "http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"})
    manifest = {"title": title, "units": "millimeter", "palette": palette, "objects": manifest_objects,
                "native_slicer_validation": False, "sliced": False,
                "notes": "Geometry, colors, and optional part filament hints only. Actual AMS trays, printer, material and process settings are selected in the slicer."}
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        package.writestr("[Content_Types].xml", _xml(content_types))
        package.writestr("_rels/.rels", _xml(relationships))
        package.writestr(MODEL_PATH, _xml(root))
        if bambu_hints:
            package.writestr("Metadata/model_settings.config", _xml(config))
        package.writestr("Metadata/color_manifest.json", json.dumps(manifest, indent=2))
        if thumbnail is not None:
            package.write(thumbnail, "Metadata/thumbnail.png")
    result = verify_3mf(path)
    if write_report:
        path.with_suffix(".validation.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def verify_3mf(path):
    """Read the written package independently; check grouping/color/mesh data."""
    path = Path(path)
    with zipfile.ZipFile(path) as package:
        if package.testzip() is not None:
            raise ValueError("ZIP checksum error")
        for name in package.namelist():
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("Unsafe package entry")
        root = ET.fromstring(package.read(MODEL_PATH))
        if root.get("unit") != "millimeter":
            raise ValueError("Expected millimeter units")
        resources = root.find(q("resources"))
        materials = resources.find(q("basematerials"))
        material_id = int(materials.get("id"))
        palette = [{"name": m.get("name"), "color": _rgba(m.get("displaycolor"))}
                   for m in materials.findall(q("base"))]
        mesh_reports, group_map = {}, {}
        for obj in resources.findall(q("object")):
            oid = int(obj.get("id"))
            if oid in mesh_reports or oid in group_map or oid == material_id:
                raise ValueError("Duplicate resource ID")
            mesh = obj.find(q("mesh"))
            if mesh is not None:
                vs = np.asarray([[float(p.get(k)) for k in "xyz"] for p in mesh.find(q("vertices"))])
                ts = np.asarray([[int(p.get(k)) for k in ("v1", "v2", "v3")] for p in mesh.find(q("triangles"))])
                report = validate_mesh(vs, ts)
                color = int(obj.get("pindex"))
                if int(obj.get("pid")) != material_id or not 0 <= color < len(palette):
                    raise ValueError("Invalid material reference")
                if not report["passed"]:
                    raise ValueError(f"Mesh failed after 3MF readback: {obj.get('name')}")
                mesh_reports[oid] = {"name": obj.get("name"), "palette_index": color, "mesh": report}
            else:
                components = obj.find(q("components"))
                if components is None:
                    raise ValueError("Resource object has neither mesh nor components")
                leaves = [int(c.get("objectid")) for c in components]
                if not leaves or any(c not in mesh_reports for c in leaves):
                    raise ValueError("Missing or forward component reference")
                group_map[oid] = {"name": obj.get("name"), "part_ids": leaves}
        builds = [int(i.get("objectid")) for i in root.find(q("build"))]
        if len(builds) != len(set(builds)) or set(builds) != set(group_map):
            raise ValueError("Build items must be unique complete groups")
        usage = Counter(p for g in group_map.values() for p in g["part_ids"])
        if set(usage) != set(mesh_reports) or any(v != 1 for v in usage.values()):
            raise ValueError("All color meshes must belong to exactly one build object")
        objects = []
        for gid in builds:
            group = group_map[gid]
            parts = [{"id": oid, **mesh_reports[oid]} for oid in group["part_ids"]]
            bounds = np.asarray([p["mesh"]["bounds_mm"] for p in parts])
            lower, upper = bounds[:, 0].min(axis=0), bounds[:, 1].max(axis=0)
            if abs(lower[2]) > 1e-6 or lower[0] < 0 or lower[1] < 0:
                raise ValueError(f"Group is not placed on the positive bed: {group['name']}")
            objects.append({"id": gid, "name": group["name"], "parts": parts,
                            "bounds_mm": [lower.tolist(), upper.tolist()]})
        for i, a in enumerate(objects):
            for b in objects[:i]:
                alo, ahi = np.asarray(a["bounds_mm"])
                blo, bhi = np.asarray(b["bounds_mm"])
                if np.all(np.minimum(ahi[:2], bhi[:2]) - np.maximum(alo[:2], blo[:2]) > 1e-7):
                    raise ValueError("Different build objects have overlapping XY envelopes")
        hints = "Metadata/model_settings.config" in package.namelist()
        if hints:
            config = ET.fromstring(package.read("Metadata/model_settings.config"))
            hinted_ids = set()
            for obj in config.findall("object"):
                gid = int(obj.get("id"))
                if gid not in group_map:
                    raise ValueError("Bambu metadata references unknown parent")
                hinted_ids.add(gid)
                ids = []
                for part in obj.findall("part"):
                    oid = int(part.get("id")); ids.append(oid)
                    keys = {m.get("key"): m.get("value") for m in part.findall("metadata")}
                    if int(keys["extruder"]) != mesh_reports[oid]["palette_index"] + 1:
                        raise ValueError("Filament hint differs from part color")
                if ids != group_map[gid]["part_ids"]:
                    raise ValueError("Bambu metadata loses or reorders a color part")
            if hinted_ids != set(group_map):
                raise ValueError("Incomplete Bambu object hints")
    return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size, "units": "millimeter", "palette": palette,
            "build_object_count": len(objects), "mesh_count": len(mesh_reports),
            "bambu_part_filament_hints": hints, "objects": objects, "passed": True,
            "limits": "No physical print, CAD Boolean interference, elasticity, self-intersection, support, native slicer import, or G-code validation is implied."}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--no-bambu-hints", action="store_true")
    args = parser.parse_args()
    if args.verify:
        result = verify_3mf(args.verify)
    else:
        if args.manifest is None or args.output is None:
            parser.error("Use --manifest and --output, or --verify")
        manifest = json.loads(args.manifest.read_text())
        result = export_3mf(args.output, manifest["objects"],
                           palette=manifest.get("palette"), title=manifest.get("title", "Modular shelf bracket"),
                           base_dir=args.manifest.parent, bambu_hints=not args.no_bambu_hints,
                           thumbnail=manifest.get("thumbnail"))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
