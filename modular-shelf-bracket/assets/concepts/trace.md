# Fast figurine review

1. Use built-in ImageGen once per concept. Reuse the [cloud prompt](../../cloud/assets/cloud-axes.txt) with the subject and proportions replaced. Keep the grid, orientation and contrast. Save the sheet and prompt under the model’s `assets/` folder. Reuse the sheet for geometry revisions.
2. From modular-shelf-bracket run the command below. Set width to the intended span in mm. For a first automatic silhouette intersection omit both optional flags. Use a fresh temporary directory per variant.
3. Inspect only review.png and the summary. Top row shows front, side, top and installed. Bottom shows the corresponding meshes and the worst normalized silhouette difference across six views. Orange indicates missing volume in projection, blue indicates excess. Check pose, facial curvature and limb separation from below. High overlap can hide square ridges. Open comparison.png for all six pairs only when needed.

```sh
blender -b -q --factory-startup --python-exit-code 1 -P assets/scripts/trace_preview.py -- cloud/assets/cloud-axes.png /tmp/cloud-study --width 58 --marks --parts cloud/assets/cloud-axes.json
```

On this Mac use /Applications/Blender.app/Contents/MacOS/Blender with Metal access. Keep -q before --python-exit-code.

The script estimates XYZ from median depth, span and drop in pixels across views at a common scale. It normalizes each silhouette to that box and intersects mirrored opposing pairs. IoU compares tightly cropped masks after resizing, so check physical extents separately in trace.json.

For rounded shapes, estimate each ellipsoid from the cropped front and side images. Pass a JSON array of [left, top, right, bottom, back, nose] pixel bounds, first four from front and last two from side, origin upper left. See [example](../../cloud/assets/cloud-axes.json). Hidden bounds are estimates. This replaces the intersection with blended ellipsoids, retaining six-view scale and evaluation. Reported centres start at the back, left and top of the tracing box. Use --marks only for near-black front details.

study.blend contains the exterior in Blender coordinates. The installed image shows wall and shelf only. No hollowing, receiver, fit or concealment checks. Transfer selected shapes to the cover source and use the project release checks before printing.
