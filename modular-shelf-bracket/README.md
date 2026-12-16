# Modular shelf bracket

## MakerWorld · Smiling Cloud

Hide the mounting screws under a smiling cloud. Install the bracket once, then slide the cloud onto its rails until both tabs engage. The bracket provides supplementary support for a shelf with an existing hidden mount. Load capacity has not been tested.

### Three print profiles

Print **Bracket V1** once and choose one cloud profile. Both cloud projects contain the cover only.

| Download | Contents | PLA | Estimated time |
| --- | --- | ---: | ---: |
| [bracket-v1.3mf](bracket/bracket-v1.3mf) | **Bracket V1** · Permanent mount | 5.46 g | 23 min |
| [bracket-v1-cloud-ams.3mf](cloud/bracket-v1-cloud-ams.3mf) | **Cloud AMS** · White cloud and black face printed together | 43.17 g | 2 h 55 min |
| [bracket-v1-cloud-non-ams.3mf](cloud/bracket-v1-cloud-non-ams.3mf) | **Cloud Non-AMS** · White body on plate 1, black eyes and smile on plate 2 | 13.18 g | 1 h 12 min |

Open the files as projects in Bambu Studio. All three use a 0.4 mm nozzle, 0.20 mm layers and automatic tree supports. Both clouds use the [physically tested non-AMS wall settings](cloud/README.md) with one perimeter per surface, 15% gyroid infill and a solid receiver.

The non-AMS version uses about 70% less filament than the AMS version. Dry-fit the eyes and smile, then glue their flat backs into the matching recesses. The AMS version needs no glue.

For manual slicing, use the [bracket STL](bracket/bracket-v1.stl) and the [cloud STL guide](cloud/README.md#stl-files). The STLs contain geometry only. Use the 3MF profiles to retain supports, wall settings and the solid receiver.

## bracket-v1 — frozen for installation

**I will install [bracket-v1](bracket/bracket-v1.3mf) and keep it in place when changing covers.** This bracket steadies the edge of a shelf with an existing hidden mount. Use the [frozen STL](bracket/bracket-v1.stl) at 100% scale.

Keep the bracket, screw locations, rails, gussets, notches and matching receiver geometry fixed. Fit future covers to this interface. Give incompatible hardware a new version and separate files. Preserve the [bracket-v1 checksums](bracket-v1.sha256) so existing installations remain reproducible.

**Physical fit passed** with the bracket and small owl receiver sample. The original cloud fit the bracket and the non-AMS cloud printed successfully with the glue-in face. The other covers, repeated removal, wear and load capacity remain untested.

## Choose a model

Install the bracket once. Each cover hides the screws and slides onto the same rails without glue. To change covers, pull straight out, then slide the replacement toward the wall until both tabs engage.

| Model and guide | Width × depth × height | Bambu Studio project |
| --- | --- | --- |
| [Bracket v1](bracket/README.md) | 18 × 30 × 30 mm | [Bracket](bracket/bracket-v1.3mf) |
| [Smiling cloud](cloud/README.md) | 67 × 37.4 × 39.1 mm | [Non-AMS](cloud/bracket-v1-cloud-non-ams.3mf) · [AMS](cloud/bracket-v1-cloud-ams.3mf) |
| [Sleeping owl](owl/README.md) | 40.8 × 38.4 × 47.8 mm | [Single color](owl/bracket-v1-owl.3mf) · [Bracket and owl](owl/bracket-v1-owl-set.3mf) |
| [Plain cover](plain/README.md) | 31.6 × 36.7 × 35 mm | [Single color](plain/bracket-v1-plain.3mf) |
| [Unicorn](unicorn/README.md) | 30.9 × 47.3 × 45 mm | [Four colors](unicorn/bracket-v1-unicorn-ams.3mf) |

Dimensions describe each part in its installed orientation. Width runs along the shelf, depth extends from the wall and height runs down from the shelf. [Pumpkin](pumpkin/README.md) and [sun](sun/README.md) are editable drafts.

![Three covers shown installed and from multiple angles](preview/cover-review.png)

Name each cover project `bracket-v<version>-<figurine>.3mf`. Append `-ams` or `-non-ams` for filament variants and `-set` for a project that includes the bracket. Use the same base name for the STL and append the material or part, such as `bracket-v1-cloud-ams-white.stl` or `bracket-v1-cloud-non-ams-face.stl`. Keep one file per variant in the model folder.

Each model folder contains its README and model files. Open `preview/` for views and `assets/` for references or measurements. Shared [scripts](assets/scripts/) and [comparisons](preview/) serve the whole system.

## Printing

Use 100% scale. The combined owl project puts the bracket on plate 1 and the owl on plate 2. If you already have bracket-v1, print only the cover.

Open the 3MF as a project to load its process settings. Check the sliced rails, slots and notches before printing and clear support material before assembly.

### Other covers

The [slice report](assets/print-checks.json) records the A1 mini estimates, warnings and file hashes. All projects use PLA, a 0.4 mm nozzle and textured PEI. Estimates include both plates where applicable.

| Project | Layer height | Supports | PLA and estimated time |
| --- | --- | --- | --- |
| [bracket-v1-owl-set.3mf](owl/bracket-v1-owl-set.3mf) | 0.16 mm | Tree | 20.32 g · 2 h 0 min |
| [bracket-v1-owl.3mf](owl/bracket-v1-owl.3mf) | 0.16 mm | Tree | 15.05 g · 1 h 29 min |
| [bracket-v1-plain.3mf](plain/bracket-v1-plain.3mf) | 0.16 mm | Tree | 13.00 g · 53 min |
| [bracket-v1-unicorn-ams.3mf](unicorn/bracket-v1-unicorn-ams.3mf) | 0.16 mm | Tree | 139.08 g · 11 h 28 min |

See the [cloud slice report](cloud/assets/cloud-wave-checks.json) for the lighter wall configuration used in the two cloud downloads above.

### Rebuild and verify the print projects

From this directory in the development shell, run the following commands. The [exporter](assets/scripts/print_projects.py) preserves bracket-v1, rebuilds the cover projects and slices temporary copies of each plate.

```sh
python3 assets/scripts/print_projects.py /Applications/BambuStudio.app/Contents/MacOS/BambuStudio
```

Check the object list, materials, warnings and estimates against the new report. Inspect the sliced channels and notches for trapped supports before printing. Update the table if estimates change.

## Active drafts

[Pumpkin ideas](pumpkin/assets/pumpkin.png) · [Sun ideas](sun/assets/sun.png) · [Mounted concepts](preview/suggestions/mounted.png)

These ImageGen sketches explore styling. Their prompts sit beside the images. The [CAD comparison](preview/draft-comparison.png) shows separate variations of the traced models. Rebuild those with `blender -b --python-exit-code 1 -P assets/scripts/draft_views.py -- pumpkin sun --variants 03 04`.

[Compare the original sculptures, installed covers and receivers](preview/drafts.png)

| Cover | Editable model | References | Fit |
| --- | --- | --- | --- |
| Pumpkin | [Blender](pumpkin/pumpkin-draft-02.blend) | [ImageGen reference](pumpkin/assets/draft-02/reference.png) | [Mounted](pumpkin/preview/pumpkin-draft-02/installed.png) · [Receiver](pumpkin/preview/pumpkin-draft-02/receiver.png) · [Checks](pumpkin/preview/pumpkin-draft-02/trace.json) |
| Sun | [Blender](sun/sun-draft-02.blend) | [ImageGen reference](sun/assets/draft-02/reference.png) | [Mounted](sun/preview/sun-draft-02/installed.png) · [Receiver](sun/preview/sun-draft-02/receiver.png) · [Checks](sun/preview/sun-draft-02/trace.json) |

The [shape script](assets/scripts/draft_shapes.py) traces both bodies at 55 mm high, excluding the stem and rays. The pumpkin’s side views are reversed. The measured body depths exceed the 40 mm prompt target. Preserve the common scale. The fitted pumpkin tips its stem forward and the sun sweeps the ray tips forward for clearance. These studies have no print exports.

## Minimum dimensions before ImageGen

For this bracket at **45° downward tilt**, reuse the following local body dimensions in millimeters. Only recalculate when the hardware, pose, seating travel or allowance changes.

| Upright frame | Width across shelf | Depth along face normal | Height along face |
| --- | ---: | ---: | ---: |
| Bracket and receiver across seating positions | 21.00 | 27.524 | 44.388 |
| With 2 mm on each side, rounded up | 25.00 | 31.53 | 48.39 |
| Prompt minimum, rounded up | 25 | 32 | 49 |

1. Set the **continuous body** size before generation. Exclude stems, rays and facial relief. Allow more for rounded corners. At this tilt the front needs at least 25 × 48.39 mm, side 31.53 × 48.39 mm and top 25 × 31.53 mm. These are projection bounds, not a solid rectangular insert.
2. Give ImageGen the target body dimensions, overall limits and a common frame for six orthographic views. Save the prompt and sheet. Check view directions, measure opposing contours and apply one scale. Record actual spans separately from prompt targets.
3. Verify the posed body alone encloses the hardware before adding details or trimming. Adjust placement or regenerate if needed. Keep the receiver fixed. Cut at the wall and shelf, then run slide, seating, retention and concealment checks.

To reproduce the bounds, use the assembly frame with Z up. Combine the bracket and the seated receiver. Rotate that union −45° around Y. Read the Y, X and Z spans for width, depth and height, then add 4 mm to each. The open insertion path is checked separately. These allowances do not certify finished wall thickness.

## Geometry and fit

Owl measures 38.43 mm deep × 40.75 mm wide × 47.80 mm tall in assembly coordinates. The STL contains one watertight shell in print orientation. The shell targets 2 mm, with a 2.30 mm flat ceiling and a 2.50 mm receiver bridge.

Cloud measures 37.41 mm deep × 67.01 mm wide × 39.10 mm tall. Its face tilts down 45°. The shell targets 2 mm, with a 2.30 mm flat ceiling and a 2.50 mm receiver bridge. Keep the black and white meshes aligned when importing them.

Bracket was reconstructed from its five saved views and the 3 mm thickness specification. The wall plate and channel roof are 3 mm thick. The 15 mm wide top spans a 9 mm open channel. The 3 mm ledges meet the roof directly, giving a 6 mm total height and an 18 mm span. The 3 mm gussets align with the channel at ±4.5 mm. The 30 mm arms retain the earlier 20 mm screw centers, 4.3 mm bores and 8.5 mm countersinks. The exposed edges have a 0.30 mm radius. The original views remain alongside the rebuilt renders.

Use the new bracket and cover together. The keys and notches now sit 25.6 mm from the wall, leaving 2.8 mm beyond the notch. The seated cover has 0.15 mm lateral clearance per side, 0.35 mm at the wall and **0.05 mm at the shelf**. Print variation or shelf unevenness may consume that gap.

Each 0.40 mm key rides on a recessed 16.2 × 1.5 × 1.6 mm tab. The side slot is 0.55 mm wide with at least 0.80 mm of surrounding rail material. The tabs flex toward the shelf. The cover no longer needs a vertical seating stroke.

The owl, cloud, [unicorn](unicorn/assets/unicorn-bracket-review.json) and [plain cover](plain/assets/plain-bracket-review.json) passed the 33 mm slide and removal check with a modeled 0.55 mm tip rise. Both undeformed keys obstruct a 2 mm withdrawal even with the cover lifted to the shelf. The checks approximate tab movement with a linear displacement and do not predict release force, print tolerances or fatigue. Each cover concealed the bracket on all 1,708 sampled rays. The cloud review also checks screw access and color alignment.

All four covers overlap the older below-flange gauge. The cloud and owl also overlap the older end-bridge gauge. These gauges extend beyond bracket-v1. The table shows occupied volume in each gauge. The original cloud fit in the physical test despite the overlaps.

| Cover | Below flange (mm³) | Below end bridge (mm³) |
| --- | ---: | ---: |
| Cloud | 15.08 | 11.91 |
| Owl | 56.75 | 112.10 |
| Plain | 15.01 | 0.00 |
| Unicorn | 15.01 | 0.00 |

## Modeling notes

- **Preserve the cloud silhouette.** Compare [upright](cloud/preview/upright-front.png) and [tilted](cloud/preview/tilted-front.png) before cutting the wall and shelf. Rotate the whole cloud 45°, use one scale for the face and all five puffs, then translate toward the wall. Adjust the blend between puffs to sharpen their boundaries without cutting grooves.
- **Check the owl from both sides.** The [six views](owl/assets/axes.png) came from this [prompt](owl/assets/prompt.txt). The [initial trace](owl/assets/trace.json) scored above 0.96 in every normalized projection, yet the [side profile](owl/preview/side.png) still needed a smoother crown. Use the paired side contours for the nape and feather tips. Inspect the feet from below.
- **Separate the sculpture from the fitted cover.** Use the [side profiles](owl/preview/profiles.png) to check the intended arc. The [mounted side](owl/preview/mounted-side.png) also has to clear the shelf. Keep the rail lands and bridge fixed. Taper the surrounding shell gradually into the 21 mm wide receiver. A short transition created a lip below the shelf.
- **Check the mesh before chasing a highlight.** The [receiver view](owl/preview/receiver.png) once showed a lip and orange triangles. The lip was real. The orange triangles on the flat top came from coloring whole faces by their centers. Check several cross-sections, shade the planar cut flat and keep the rail highlight off the top face.
- **Rebuild the complete cover.** The owl script supplies the exterior and hollow. [covers.py](assets/scripts/covers.py) cuts the receiver and ceiling. [build.py](assets/scripts/build.py) places the seated cover. Copying only the sculpture script can change the fit. Compare the reopened assembly with the [main scene](owl/owl.blend) and check the exported mesh in assembly coordinates.

## Verify the existing models

Run `nix develop` at the repository root, then use these commands to check the current meshes. The second command verifies the frozen files and the third refreshes the four geometry reports.

```sh
cd modular-shelf-bracket
shasum -a 256 -c bracket-v1.sha256
python3 assets/scripts/review.py --pair
```

The `--pair` check tests motion and visibility against the actual bracket. Running `review.py` without that flag also enforces the historical clearance gauges above and currently stops at the plain cover. A successful slice does not establish physical fit.

## Rebuild the main models

Run `nix develop` at the repository root, then run the commands below. Stop on a checksum mismatch and restore the frozen files before continuing. Cover builds reuse the existing bracket. The generator `assets/scripts/bracket.py` overwrites the mechanical meshes, so run it only in a separate checkout when reproducing bracket-v1 and verify the result against the original checksums. Builds replace the corresponding working scenes, meshes and previews. [Mechanical reference meshes](bracket/assets/mechanical/asset_manifest.json) use millimeters with X away from the wall, Y across the shelf and Z down. Blender uses Z up.

```sh
set -e
cd modular-shelf-bracket
shasum -a 256 -c bracket-v1.sha256
blender -b --python-exit-code 1 -P assets/scripts/build.py -- bracket
blender -b --python-exit-code 1 -P assets/scripts/build.py -- cloud
blender -b --python-exit-code 1 -P assets/scripts/build.py -- owl
blender -b --python-exit-code 1 -P assets/scripts/build.py -- unicorn
blender -b --python-exit-code 1 -P assets/scripts/build.py -- plain
blender -b --python-exit-code 1 -P assets/scripts/clamp_preview.py -- owl cloud
python3 assets/scripts/review.py --pair
blender -b --python-exit-code 1 -P assets/scripts/review_sheet.py
# Rebuild the active drafts separately
blender -b --python-exit-code 1 -P assets/scripts/draft_views.py -- pumpkin sun
```

`review.py --pair` checks all four exported covers against the bracket and records STL hashes. The section and mounted-side images, drafts 01 and the original draft collage predate the new rails. Use the receiver images for current sections.

For an exterior study, run `blender -b --python-exit-code 1 -P assets/scripts/quick_preview.py -- cloud /tmp/cloud.png`. The [six-view tracing workflow](assets/concepts/trace.md) uses a separate example. Both quick previews require a graphics device. See the [concept sheets](assets/concepts/README.md) and [model scripts](assets/scripts/).
