# Smiling cloud · modular shelf cover

Five rounded puffs form a cloud with a recessed black smile and closed eyes. Its face tilts down 45° so you can see it from below the shelf.

**67 × 37.4 × 39.1 mm** wide × deep × high in the installed orientation. Fits [bracket-v1](../bracket/README.md).

[bracket-v1-cloud-ams.3mf](bracket-v1-cloud-ams.3mf) · [bracket-v1-cloud-non-ams.3mf](bracket-v1-cloud-non-ams.3mf) · [Single-color STL](bracket-v1-cloud-monochrome.stl) · [Blender model](cloud.blend)

![Smiling cloud under the shelf](preview/installed.png)

## STL files

Choose one row for manual slicing. All meshes use millimeters. Print at 100% scale.

| Version | Files | How to use them |
| --- | --- | --- |
| AMS | [White body](bracket-v1-cloud-ams-white.stl) · [Black details](bracket-v1-cloud-ams-black.stl) | Import together as parts of one object. Preserve their alignment and assign white and black PLA. |
| Non-AMS | [Recessed body](bracket-v1-cloud-non-ams-body.stl) · [Face pieces](bracket-v1-cloud-non-ams-face.stl) | Print separately. Both eyes and the smile share one STL with three flat-backed pieces. |
| Monochrome | [Complete cloud](bracket-v1-cloud-monochrome.stl) | Print the body and raised face as a single part in one color. |

The AMS details follow the curved surface. Use the flat-backed non-AMS pieces for gluing. All three versions fit the same [bracket](../bracket/bracket-v1.stl).

## Cloud Non-AMS

[bracket-v1-cloud-non-ams.3mf](bracket-v1-cloud-non-ams.3mf) · 13.18 g · 1 h 12 min

The single-filament project uses one spool at a time. Both plates appear white in the preview. Use a 0.4 mm nozzle, PLA, 0.20 mm layers and 100% scale.

| Plate | Filament and parts | Support paths | Estimate |
| --- | --- | --- | --- |
| 1 | White cloud with three recesses | Tree | 12.97 g · 1 h 04 min |
| 2 | Black eyes and smile | None | 0.21 g · 8 min |

![Recesses in the white body](preview/recesses.png)
![Flat-backed face pieces on plate 2](preview/inserts.png)

Open the 3MF as a project. Under **Process → Global → Support**, check that **Enable support** is on and the type is **Tree (auto)**. Slice plate 1 and select **Line Type** in Preview. The flat backs of the face pieces sit directly on plate 2, so automatic supports generate no paths there.

![Side and front projections of the white cloud toolpaths](preview/supports.png)

The two projections show the sliced cloud in grey, tree supports in green and support interfaces in orange.

1. Print the white body first. Load black PLA before starting plate 2.
2. Keep the left and right eyes in plate order. Dry-fit each piece flat side down in its matching recess. Allow 0.16 mm nominal clearance per side. The tips of the smile are delicate.
3. Apply a small amount of PLA-compatible glue to the backs. Seat the pieces and let the glue cure before mounting.

The 2 mm body wall uses one 0.46 mm perimeter at each surface and 15% gyroid infill between them. The slicer fills narrow tips and sloping regions more densely. A local modifier keeps the receiver solid. Retain the 3MF settings to reproduce these walls. The STL files contain geometry only.

## Cloud AMS

[bracket-v1-cloud-ams.3mf](bracket-v1-cloud-ams.3mf) · 43.17 g · 2 h 55 min

This variant keeps the original face geometry and uses the same gyroid settings. It enables the prime tower, disables flushing into supports and sets the black-to-white flush volume to 800 mm³. The effect on grey bands has not been physically tested.

Both variants passed [digital checks and slicing](assets/cloud-wave-checks.json). The non-AMS version printed successfully with the lighter walls and glue-in face. Rebuild from the project directory with `python3 assets/scripts/cloud_wave.py /Applications/BambuStudio.app/Contents/MacOS/BambuStudio` in the development shell.

## Fitting

Clear the [rail channels and tab slots](preview/receiver.png). Slide the cover toward the wall until both tabs engage. Pull straight out to remove it. The rails require no glue or separate fasteners.

The cover passed [digital fit checks](assets/cloud-bracket-review.json). The original printed cloud fit bracket-v1. The bracket supplements an existing shelf mount.

[Front](preview/front.png) · [Side](preview/side.png) · [All models](../README.md)
