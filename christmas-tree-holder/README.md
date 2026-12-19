# Christmas tree holder

A two-half split cylindrical reinforcement collar that clamps around a ~20 mm Christmas tree stem to gather, support and fixate its lowest branches. Both halves meet on the `y = 0` split plane with four self-aligning pyramidal registration lugs and fasten from one side (Half A, front) using four Müller 4.0 × 16 mm countersunk wood screws into blind pilot holes in Half B (back).

[Print project](christmas-tree-holder.3mf) · [Half A STL (Front)](christmas-tree-holder-half-a.stl) · [Half B STL (Back)](christmas-tree-holder-half-b.stl) · [Blender](christmas-tree-holder.blend)

![Christmas tree holder](preview/assembled.png)

| Feature | Size |
| --- | --- |
| Overall dimensions | 46.0 mm outside diameter × 100.0 mm tall |
| Cylindrical shell wall | 3.0 mm (`OD 46.0 mm`, `ID 40.0 mm` upper cavity) |
| Bottom stem bore | 20.0 mm circumscribed diameter through a 4.0 mm annular floor |
| Unobstructed branch cavity | 40.0 mm diameter × 50.0 mm clear height (`z = 21.0..71.0 mm`) |
| Internal screw bosses | `|x| >= 10.5 mm` (`21.0 mm` opposing clear span, `0.5 mm` radial margin around a 20 mm stem) |
| Screw positions | Four axes at `x = ±16.0 mm`, `z = 12.0 mm` and `z = 88.0 mm` (`76.0 mm` vertical clamping span) |
| Upper boss underside ramp | 45° self-supporting plane (`|x| + z = 91.0`, from `z = 71.0 mm` to `80.5 mm`) |
| Half A screw path | Ø8.6 mm teardrop access tunnel (`y <= -7.1 mm`), 90° countersink seat (`y = -7.1..-5.0 mm`), Ø4.4 mm clearance bore (`y = -5.0..0.0 mm`) |
| Half B pilot path | 45° seam lead-in (`y = 0.0..+0.5 mm`), Ø3.4 mm teardrop blind pilot (`y = +0.5..+10.8 mm`), `5.72 mm` axial backing (`2.26 mm` min radial wall) |
| Seam registration lugs | Four tapered frustums on Half B at `(±16.0, 0, 4.5)` and `(±16.0, 0, 95.5)`, `1.40 mm` protrusion, 30° side draft / 45° vertical slope, mating into `1.80 mm` pockets in Half A (`0.25 mm` normal clearance, `0.40 mm` end gap) |
| Edge conditioning | 1.0 mm quarter-round top outer rim, 1.0 mm × 45° top inner bevel, 0.5 mm × 45° bottom outer, stem bore and `y = 0` seam chamfers, 0.45 mm × 45° top stem-bore lip chamfer |

[Exploded view](preview/exploded.png) · [Interior section (Half B)](preview/section.png) · [Top view](preview/top.png) · [Bottom view](preview/bottom.png)

## Hardware and assembly

- **Fasteners**: 4× Müller 4.0 × 16 mm countersunk wood screws (90° flat head, ~Ø7.5–8.0 mm head, Ø4.0 mm major thread). Nominal Ø8.0 mm heads seat recessed `0.30 mm` inside the access tunnel at `y = -6.80 mm`, leaving `1.60 mm` tip clearance inside the `10.8 mm` blind pilot (`1.35 mm` for Ø7.5 mm heads).
- **Driver tool reach**: Use a fixed-blade PH2/PZ2/T20 screwdriver (`<= Ø6 mm` shaft) or a `>= 50 mm` long 1/4" power bit. A 25 mm stubby insert bit in an 11–14 mm OD magnetic holder will collide with the curved outer wall before seating.
- **Bench pre-tapping**: Before clamping around the tree, drive all four screws into Half B's blind pilot holes on a workbench (optionally lightly waxed) to cut clean threads, then back them out.
- **Clamping**: Seat the four registration lugs of Half B into Half A's pockets around the stem, then snug all four screws evenly in an X pattern so the mating seam closes flush without over-tightening.

## Printing and verification

**The holder has passed all digital geometry, gauge, native 3MF roundtrip and slicing checks, and awaits a physical test print.**

- **Print profile**: Single Plate 1 Bambu Lab A1 mini project (`0.4 mm` nozzle, Textured PEI Plate, Generic PLA in pine green `#2E6F40`, `0.20 mm` layers, `4` wall loops, `5` top/bottom shell layers, `20%` gyroid infill, **supports disabled**, `5 mm` outer-only brim). Both halves print upright (`z = 0` on bed so hoop and clamping loads lie in-plane with XY layers) and rotated `+90°` around Z to align their 46 mm span with the Y bed-travel axis.
- **Digital verification**:
  - Watertight single-shell binary STLs (`28.29 cm³` Half A, `30.94 cm³` Half B, `59.22 cm³` total).
  - Zero assembled half overlap (`0.0 mm³`), zero Ø20 mm stem gauge overlap (`0.0 mm³`), zero Half A continuous screw+access gauge overlap (`1.0e-9 mm³`), zero Half B Ø3.2 mm core gauge overlap (`0.0 mm³`), and `26.80 mm³` thread engagement per Ø4.0 mm screw in Half B.
  - Registration lugs clear at `±0.28 mm` X, `±0.35 mm` Z and `-0.35 mm` Y (`0.0 mm³`) and mechanically engage at `±0.35 mm` X and `±0.45 mm` Z (`>= 1.03 mm³`).
  - Per-triangle overhang audit confirms every non-bridge downward face is `<= 45.01°` (teardrop crown bridges `<= 1.0 mm` wide).
  - Native Bambu Studio reopen roundtrip confirms exact mesh preservation (`7.7e-6 mm` max error), bed contact (`z = 0`), Plate 1 spacing, all 13 process overrides and zero stale support keys.
- **Slice estimates ([slice.json](assets/slice.json))**: **61.96 g** total filament, **2 h 36 min** (`9357 s`), **0 support paths** (`support_paths: false`), outer brim paths present (`brim_paths: true`). Slicer warnings: `not_support_traditional_timelapse` only (standard A1 mini notice).
- **Verified SHA-256 hashes**:
  - `christmas-tree-holder-half-a.stl`: `808df33879db12a14596417727f30df92de9bcd826d72f077e7dc8998f6a326b`
  - `christmas-tree-holder-half-b.stl`: `e5e70b1e148cf6f228d5f6ec970d91409eb4f5cee47baa1068d319037da76ca8`
  - `christmas-tree-holder.3mf`: `1e6725cc3068b0f597268bbbf6c8558e9ee572f025561e855e6ef57550487d78`

### Physical test checklist

1. Print Plate 1 in PLA and let the Textured PEI plate cool before removing the parts and peeling off the 5 mm outer brim.
2. Dry-fit Half A and Half B: confirm the four registration lugs seat cleanly and the mating seam closes flush with no brim interference along the bottom chamfer.
3. Bench pre-tap all four Müller 4.0 × 16 mm wood screws into Half B and verify crisp thread bite without boss cracking or outer-wall bulging.
4. Clamp around a ~20 mm stem with a fixed-blade driver (`<= Ø6 mm`) or `>= 50 mm` power bit and check branch retention and rigidity.

## Rebuild

Run `nix develop` at the repository root, then run:

```sh
cd christmas-tree-holder
python3 assets/build.py /Applications/BambuStudio.app/Contents/MacOS/BambuStudio
blender -b -q --python-exit-code 1 -P assets/scene.py
```

[All collections](../README.md)
