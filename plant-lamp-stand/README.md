# Plant lamp stand

A round base for a vertical 8 mm lamp pin. From the center of the base, look toward the socket. The cable clip is on your **left**. It has straight outer walls, a curved cradle and inward-sloping arms with rounded tips.

[Print project](plant-lamp-stand.3mf) · [STL](plant-lamp-stand.stl) · [Blender](plant-lamp-stand.blend)

![Plant lamp stand](preview/stand.png)

| Feature | Size |
| --- | --- |
| Base | 90 mm diameter × 5 mm thick |
| Holder | 12.2 mm outside diameter, 2 mm wall, 21 mm above the base |
| Closed socket | 8.2 mm bore, 21 mm usable depth |
| Socket and clip centers | Both 15 mm inside the rim, 30 mm from the base center |
| Alignment | Centers 11.1 mm apart, each 5.55 mm to either side of the radius through their midpoint |
| Adhesive recess | Centered underneath, 70 mm diameter × 1 mm deep, 10 mm rim |
| Wire clip | 3 mm wire, 7 mm outside width, 2 mm side walls, 4 mm long along the wire |
| Clip opening | 2.5 mm between tips, each rounded to a 1 mm radius |
| Clip height | 6.5 mm above the platform |
| Edge radii | 1 mm around both roots and the platform rim, 0.8 mm on both socket lips, 0.5 mm around both clip ends |
| Placement | 3 mm between the straight walls, 1 mm between the root fillets |

[Top view](preview/top.png) · [Clip detail](preview/clip.png) · [Adhesive recess](preview/bottom.png)

## Printing and fit

**The revised stand has been sliced and awaits a physical test.** Print flat with the recess facing down. The A1 mini project uses Generic PLA, a 0.4 mm nozzle, 0.16 mm layers, six wall loops and 15% gyroid infill. The [slice report](assets/slice.json) estimates 24.92 g and about 1 h 15 min. The slicer warns that traditional timelapse is unavailable.

Both shell counts are six. The sliced center has 0.96 mm of solid layers on each face. The bottom of the rim has 1.00 mm including the 0.20 mm first layer. Keep automatic supports enabled for the underside recess.

1. Let the plate cool to room temperature before removal. Remove the support from the recess. Check the rim on a flat surface immediately and again after ten minutes.
2. Check that the pin seats fully. The socket allows 0.2 mm nominal diametral clearance. Feed the cable through an open end if possible. A rigid 3 mm wire would require each tip to move outward 0.25 mm during symmetric top insertion. Stop if the arms resist.
3. Choose adhesive that projects slightly beyond the 1 mm recess before compression. Verify contact and check stability with the lamp extended.

## First print

On 16 December 2026 the original Bambu PLA base was flat on the bed. Its center warped within about a minute after warm removal. The original clip (1 mm walls, 2 mm length, 2 mm opening) fractured at the root on first use. The original center had seven solid layers on top and five underneath. The cause of the warping remains unconfirmed.

## Rebuild

Run `nix develop` at the repository root, then run the following commands. The scripts reuse the repository’s STL and Bambu Studio tools.

```sh
cd plant-lamp-stand
python3 assets/build.py /Applications/BambuStudio.app/Contents/MacOS/BambuStudio
blender -b -q --python-exit-code 1 -P assets/scene.py
```

[All collections](../README.md)
