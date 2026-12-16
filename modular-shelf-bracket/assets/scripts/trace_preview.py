"""Build an editable exterior study from six orthographic silhouettes."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import bpy
import imbuf
import numpy as np
import openvdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import quick_preview
import studio

VIEWS = dict(front=(130, 0, 0), side=(0, -130, 0), top=(0, 0, 130),
             rear=(-130, 0, 0), opposite=(0, 130, 0), bottom=(0, 0, -130))
BACKGROUND = 235
RESOLUTION = 224
CLEARANCE = .35
TILE = 360
REVIEW_TILE = 192


def pixels(path):
    image = imbuf.load(str(path))
    with image.with_buffer() as buf:
        return np.asarray(buf)[::-1].copy()


def bounds(mask):
    y, x = np.nonzero(mask)
    if not len(y):
        raise ValueError("Empty silhouette")
    return np.s_[y.min():y.max()+1, x.min():x.max()+1]


def split_sheet(rgb):
    ink = rgb.mean(axis=2) < BACKGROUND
    # ImageGen may offset a cell beyond the nominal grid line.
    def cuts(occupied, count):
        n = len(occupied)
        gaps = np.flatnonzero(~occupied)
        for i in range(1, count):
            target = n*i/count
            if not len(gaps) or min(abs(gaps-target)) > n/(count*4):
                raise ValueError("Expected white gutters between views")
            yield gaps[np.argmin(abs(gaps-target))]

    panels = []
    for row in np.split(rgb, list(cuts(ink.any(axis=1), 2))):
        for panel in np.split(row, list(cuts((row.mean(axis=2) < BACKGROUND).any(axis=0), 3)), axis=1):
            crop = panel[bounds(panel.mean(axis=2) < BACKGROUND)]
            h, w = crop.shape[:2]
            if min(h, w) < 32 or h == len(row) or w == panel.shape[1]:
                raise ValueError("Expected six complete, separated silhouettes")
            panels.append(crop)
    return panels


def resize(a, height, width):
    y = ((np.arange(height)+.5)*len(a)/height).astype(int)
    x = ((np.arange(width)+.5)*a.shape[1]/width).astype(int)
    return a[y[:, None], x]


def trace(panels, width):
    sizes = np.array([p.shape[:2] for p in panels])
    span = sizes[[0, 2, 3, 5], 1]
    depth = np.r_[sizes[[1, 4], 1], sizes[[2, 5], 0]]
    drop = sizes[[0, 1, 3, 4], 0]
    dimensions = np.median([depth, span, drop], axis=1)*width/np.median(span)
    pitch = dimensions.max()/RESOLUTION
    x, y, z = np.rint(dimensions/pitch).astype(int)
    shapes = [(z, y), (z, x), (x, y)]
    masks = [resize(p.mean(axis=2) < BACKGROUND, *shapes[i % 3]) for i, p in enumerate(panels)]
    front, side, top, rear, opposite, bottom = masks
    # Index the volume by depth, span and downward drop.
    volume = ((front & rear[:, ::-1]).T[None, :, :] &
              (side & opposite[:, ::-1]).T[:, None, :] &
              (top & bottom[::-1])[:, :, None])
    if not volume.any():
        raise ValueError("Views have no common volume")
    return dimensions, pitch, volume


def rounded_parts(path, panels, shape, pitch):
    """Front bounding rectangle and side depth interval, in cropped image pixels."""
    front_h, front_w = panels[0].shape[:2]
    side_w = panels[1].shape[1]
    axes = np.ogrid[tuple(slice(n) for n in shape)]
    field = np.full(shape, np.inf, np.float32)
    measurements = []
    for left, top, right, bottom, back, nose in json.loads(path.read_text()):
        low = np.array([back/side_w, left/front_w, top/front_h])
        high = np.array([nose/side_w, right/front_w, bottom/front_h])
        if not np.all((0 <= low) & (low < high) & (high <= 1)):
            raise ValueError("Expected ordered bounds inside the cropped views")
        centre = (low+high)*shape/2
        radii = (high-low)*shape/2
        measurements.append(dict(centre_mm=(centre*pitch).round(2).tolist(),
                                 radii_mm=(radii*pitch).round(2).tolist()))
        distance = (np.sqrt(sum(((a+.5-c)/r)**2 for a, c, r in zip(axes, centre, radii)))-1)*min(radii)
        blend = 3/pitch
        field = np.minimum(field, distance)-np.maximum(blend-abs(field-distance), 0)**2/(4*blend)
    if not measurements:
        raise ValueError("No parts to trace")
    return field < 0, measurements


def surface(name, volume, pitch, group, color, passes):
    pad = passes+1
    field = np.pad(volume.astype(np.float32), pad)
    for _ in range(passes):
        for axis in range(3):
            field = (np.roll(field, 1, axis)+field+np.roll(field, -1, axis))/3
    grid = openvdb.FloatGrid(1.)
    grid.copyFromArray(.5-field)
    v, t, q = grid.convertToPolygons(0., .025)
    if not len(v):
        raise ValueError(f"No surface for {name}")
    v = (v-pad+.5)*pitch
    v[:, 0] += CLEARANCE
    v[:, 1] -= volume.shape[1]*pitch/2
    v[:, 2] = -CLEARANCE-v[:, 2]
    # Reflection in Z reverses VDB's inward winding.
    obj = studio.mesh_obj(name, v, [*t, *q], group)
    obj.data.polygons.foreach_set("use_smooth", np.ones(len(obj.data.polygons), bool))
    obj.color = (*color, 1)
    return obj


def study(volume, pitch, front, marks):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    group = studio.collection("Exterior study")
    parts = [surface("Traced exterior", volume, pitch, group, (.68, .78, .88), 6)]
    if marks:
        x, y, z = volume.shape
        dark = resize(front.max(axis=2) < 45, z, y).T
        depth = x-1-volume[::-1].argmax(axis=0)
        strokes = dark & volume.any(axis=0) & (abs(np.arange(x+2)[:, None, None]-depth) <= 1)
        parts.append(surface("Front markings", strokes, pitch, group, (.01, .01, .01), 1))
    return parts


def write_png(sheet, path):
    image = imbuf.new((sheet.shape[1], sheet.shape[0]))
    with image.with_buffer(write=True) as buf:
        np.asarray(buf)[:] = sheet[::-1]
    imbuf.write(image, filepath=str(path))


def compare(panels, folder, output):
    sheet = np.full((4*TILE, 3*TILE, 4), 255, np.uint8)
    review = np.full((2*TILE, 4*TILE, 4), 255, np.uint8)
    worst = float("inf")
    scores = {}
    for i, (name, panel) in enumerate(zip(VIEWS, panels)):
        render = pixels(folder/(name+".png"))
        render = render[bounds(render[:, :, 3] > 127)]
        h, w = panel.shape[:2]
        target = panel.mean(axis=2) < BACKGROUND
        fit = resize(render[:, :, 3] > 127, h, w)
        scores[name] = round(float((target & fit).sum()/(target | fit).sum()), 4)
        if scores[name] < worst:
            worst = scores[name]
            diff = np.full((h, w, 3), 255, np.uint8)
            diff[target & fit] = (186, 196, 205)
            diff[target & ~fit] = (221, 78, 35)
            diff[fit & ~target] = (0, 104, 185)
            scale = (TILE-28)/max(h, w)
            a, b = round(h*scale), round(w*scale)
            y, x = TILE+(TILE-a)//2, 3*TILE+(TILE-b)//2
            review[TILE:, 3*TILE:] = 255
            review[y:y+a, x:x+b, :3] = resize(diff, a, b)
        for j, rgb in enumerate((panel, np.where(render[:, :, 3:] > 127, render[:, :, :3], 255))):
            scale = (TILE-28)/max(rgb.shape[:2])
            a, b = np.rint(np.array(rgb.shape[:2])*scale).astype(int)
            y = (2*(i//3)+j)*TILE+(TILE-a)//2
            x = i%3*TILE+(TILE-b)//2
            sheet[y:y+a, x:x+b, :3] = resize(rgb, a, b)
    write_png(sheet, output/"comparison.png")
    review[:, :3*TILE] = sheet[:2*TILE]
    installed = pixels(folder/"installed.png")
    height = round(TILE*len(installed)/installed.shape[1])
    y = (TILE-height)//2
    review[y:y+height, 3*TILE:] = resize(installed, height, TILE)
    write_png(resize(review, 2*REVIEW_TILE, 4*REVIEW_TILE), output/"review.png")
    return scores


def main(args):
    start = perf_counter()
    panels = split_sheet(pixels(args.sheet)[:, :, :3])
    dimensions, pitch, volume = trace(panels, args.width)
    measurements = []
    if args.parts:
        volume, measurements = rounded_parts(args.parts, panels, volume.shape, pitch)
    parts = study(volume, pitch, panels[0], args.marks)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.context.view_layer.update()
    report = dict(sheet=str(args.sheet), width_mm=args.width, marks=args.marks,
                  parts=measurements,
                  view_hw_px={k: p.shape[:2] for k, p in zip(VIEWS, panels)},
                  inferred_xyz_mm=dimensions.round(2).tolist(),
                  body_xyz_mm=np.round(parts[0].dimensions[:], 2).tolist())
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"study.blend"))
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        quick_preview.render_parts(parts, {**VIEWS, "installed": (125, -60, -55)}, folder, transparent=True)
        (out/"installed.png").write_bytes((folder/"installed.png").read_bytes())
        report["normalized_iou"] = compare(panels, folder, out)
    report["seconds"] = round(perf_counter()-start, 2)
    result = json.dumps(report, indent=2)
    (out/"trace.json").write_text(result+"\n")
    scores = report["normalized_iou"]
    worst = min(scores, key=scores.get)
    print(f"XYZ {report['body_xyz_mm']} mm | lowest IoU {worst} {scores[worst]:.1%} | {out}/review.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=float, required=True)
    parser.add_argument("--marks", action="store_true")
    parser.add_argument("--parts", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not np.isfinite(args.width) or args.width <= 0:
        parser.error("Width must be positive and finite")
    main(args)
