---
name: 3d-modeling
description: Build or revise dimensioned CAD and Blender models, verify assembly fit, and prepare printable parts, fit samples and 3MF projects.
---

# Build and verify a 3D model

## Establish the design constraints

Inspect the target project instructions, source model, reference geometry and existing checks. Identify the intended use, units, axes, origin, critical dimensions, interfaces and requested files. Resolve conflicts against measured geometry and the owner’s requirements. Flag consequential unknowns before relying on them.

For concept exploration, use [3d-modeling-draft](../3d-modeling-draft/SKILL.md). Carry over the chosen form and proportions. Keep inferred dimensions separate from confirmed constraints.

## Model in the editable source

Preserve the project’s modeling conventions and stable interfaces. For revisions, capture baseline measurements and change the smallest relevant feature set. Keep mating geometry and inspection aids separate from deliverable parts. Use repeatable export settings and preserve shared alignment across components.

For fitted covers, keep the interface fixed while placing the exterior. Hollow the finished surface with an inward offset. Preserve functional features and required openings when joining the shell to the interface.

## Modular shelf bracket

- Read `modular-shelf-bracket/README.md` and the model guide. Check `shasum -a 256 -c bracket-v1.sha256` from the project directory. Preserve the frozen installation and receiver. Version incompatible hardware separately.
- Keep the README, Blender scene, STLs and 3MFs in the model folder, references in `assets/` and views in `preview/`. Build intermediates in a temporary directory. Rename files in place and update exporters, links and verification reports together.
- Use `bracket-v<version>` for the mount and `bracket-v<version>-<figurine>` for covers. Append `-ams` or `-non-ams` for variants and the material or part for separate STLs. Use `-monochrome.stl` for the complete single-color mesh.
- Preserve manual plate settings. Verify process overrides after reopening, including supports and wall settings. Check actual sliced paths on every plate. For the cloud, retain the tested non-AMS walls and solid receiver in both profiles.

## Fit the exterior around a fixed interface

- Keep the motion path, mating surfaces and required clearances in assembly coordinates. Move the exterior toward its constraints before reducing its uniform scale. Check the available wall thickness after each move.
- Section through contact faces, just outside their edges and near the ends of travel. Sample the outer profile at successive depths to find abrupt changes. Spread a transition over the available surface while holding contact geometry fixed.
- Check the complete insertion path, final seating and intended removal separately. For a retaining feature, also test the motion it should block. Record interference volumes and the positions tested. Check concealment in the seated pose using rays from exposed directions and report the sample counts.
- Run clearance gauges separately from collision tests against the actual mating part. If they disagree, identify the occupied region, measure the overlap and report both results. Keep the existing acceptance criteria visible.

## Make a small fit sample

When a full print would waste material, section the final part around the complete interface. Keep full scale, contact surfaces, stops, retention features and enough surrounding material to hold them in position. Preserve the production orientation, material and layer settings where they affect fit.

Reopen the sample and compare it with the original interface. Check for missing contact geometry and detached pieces. Repeat the motion and retention checks with the mating part. Document the physical test sequence and what the sample cannot establish, such as whole-part stiffness.

## Package and check a 3MF project

- Put independently printable items on the plate as separate objects. Keep registered material regions together as parts of one object. Verify the intended filament assignments after import.
- Reopen the saved project in the target slicer. Apply component and instance transforms before comparing geometry with source meshes. Check units, plate membership, bed contact, spacing and orientation. Inspect the actual plate preview for missing or misplaced parts.
- When a matching profile is available, slice a temporary copy. Check for skipped objects, out-of-bounds paths, warnings, supports at mating surfaces and expected material changes. Keep the editable project available. Record the profile, estimates, warnings and verified file hashes separately from physical test results.

## Verify the requested result

Choose checks that exercise the intended use.

- **Dimensions** — Measure critical features and overall extents in the intended coordinate frame. Compare actual and target values with the specified tolerances.
- **Appearance** — Compare matched views and the intended viewing angle. Inspect transitions, surface continuity and details at the final scale.
- **Assemblies** — Check clearances and interference through insertion, motion and removal. Verify intended contacts, retention and tool access where relevant.
- **Covers** — Inspect sections through the interface and beside it for extra solids, gaps and thin walls. Measure thickness normal to the exported surface. Where concealment matters, check the mounted assembly from each exposed direction, including below.
- **Prints** — Check solid integrity, wall thickness, feature size, orientation and material registration against the manufacturing process. Inspect sliced layers and supports when a print profile is available.
- **Exports** — Reopen the delivered files. Verify units, dimensions, transforms, part count and alignment. Check that construction geometry stayed out of the export.

Report artifact paths, measured results and remaining uncertainties. Distinguish digital checks, manufacturing estimates and physical tests.

## Promote an approved revision

1. Preserve the approved draft and archive the previous source, exports and matching previews together. Identify shared operations that affect the result, including trimming, hollowing and assembly placement.
2. Rebuild from the main entry point. Reopen the editable scene and compare geometry and world transforms with the approved scene. For an unchanged mesh, compare vertices and faces directly. Convert manufacturing exports back to assembly coordinates before comparing extents.
3. Repeat the relevant checks on the exported files. Record units, file hashes, measured results and failed checks. Refresh comparison sheets and links. Label any retained snapshots or manufacturing packages with the revision they represent.
