---
name: 3d-modeling-draft
description: Explore 3D design variants with ImageGen, trace scaled references and compare quick CAD or Blender drafts before detailed modeling.
---

# Draft a 3D model

Start with the decision the preview should resolve, such as pose, proportions, silhouette or how a part sits in context. Reuse the source model, references and preview tools already available. For dimensioned deliverables and verification, use [3d-modeling](../3d-modeling/SKILL.md).

## Size the reference before generation

1. Read the project guide for the required spans, pose, clearances and wall allowance. Reuse documented values while the interface and pose are unchanged. If missing, transform the required geometry into the subject's local frame, include its relevant positions, take the extrema along each axis and add the specified allowances once. Record the result, units, axis order and assumptions in the project guide.
2. Choose compact body dimensions that contain these spans. Leave room for rounded edges and recesses. Separate the continuous body from protruding details that cannot enclose the required volume. Specify any overall size limit separately.
3. Put the body width, depth, height, projected aspect ratios and scale anchor in the image prompt. Use the same physical frame for all views. Front shows width by height, side depth by height and plan width by depth.
4. Before modeling, measure the generated body excluding accessories. Verify view orientation and shared spans against the targets at one scale. Regenerate incompatible views or proportions. Never stretch individual axes or add a backing to compensate for an undersized reference.
5. Before hollowing or trimming, check that the posed body itself encloses the required geometry. Bounding spans alone cannot guarantee corner coverage. Adjust placement and uniform scale within the size budget, then check again.

## Explore alternatives when asked for ideas

- Propose distinct designs yourself. Give ImageGen the existing reference, size constraints and a short description per panel. Vary silhouette, relief or expression while keeping the viewpoint, scale and lighting consistent. Specify that each panel shows a different design.
- Recommend a shortlist with a visual reason for each choice. For designs seen in context, show the strongest options in place at the intended viewing angle. Label generated mockups as concepts. Reserve fit claims for measured geometry.
- Save the sheets and prompts together. Once a direction is chosen, use it as the reference for a separate turnaround of one object. For small geometry changes, reuse that turnaround and compare matched CAD renders.

## From reference to geometry

- For an existing model, render a baseline with the same cameras and scale used for revisions. For a measured part, start from its dimensions and mating surfaces.
- For tracing, request six orthographic views of the same design at a common scale. Specify view order, facing directions, clear margins and a contrasting background without perspective, labels or cast shadows. Check for duplicated or reversed views before combining profiles.
- Set scale from a known length. With parallel projection, multiply each pixel measurement by known length divided by its pixel span. Compare shared dimensions across views before combining them. Record inferred or occluded dimensions as estimates. Without a scale reference, keep proportions relative.
- Trace major contours and landmarks. Use sections, fitted primitives or curves where silhouette intersection creates flat faces or hides concavities. Defer fine details until the main forms read clearly.
- Build the complete form in its local frame. Rotate it into position, fit it with one uniform scale and translation, then trim against the environment. Keep mating parts fixed. Change proportions only when requested.
- For rounded forms, adjust the overlap and blend radius of adjacent volumes to define their edges. Reserve grooves for actual recesses in the reference. Keep unrelated landmarks fixed.

## Refine a traced shape

- Save the prompt, source image, view order and scale anchor with the draft. Mirror opposing profiles into the same frame and compare shared landmarks. Record any disagreement before averaging. A score from resized masks can hide a proportion error. Compare the original pixel spans and physical extents too.
- Keep the complete form and fitted version separately viewable. Compare the same profile before and after fitting to locate the operation that introduced a flat spot or bulge. Check an oblique view and the underside for overlapping features that merge or end abruptly.
- For an intended circular arc, sample one section at fixed intervals, fit a circle and record the largest radial deviation. Blend the arc into neighboring curves with a common tangent. Repeat the same measurement and inspect the perpendicular profile.
- For a suspected ridge, sample adjacent sections across it. A local reversal in width can reveal a real lip. If the points lie on a plane, inspect shading normals and material boundaries with a neutral render before changing geometry.

## Review each revision

Inspect one compact reference/render comparison and a short measurement summary. Check the intended viewing angle as well as the orthographic views. Use full renders or logs to investigate specific discrepancies. Change the geometry responsible for the largest mismatch and compare again with the same framing.

Lock camera, framing, lighting and pixels per unit across revisions. Crop the same region from both renders for small changes. Keep the reference and a compact before-and-after image with the draft.

Before cleaning up a selected draft, save the editable model, generation inputs, transforms and scale assumptions. Reopen it and verify the key dimensions or reproduce a matched view. Record unresolved differences and what remains to verify for production.
