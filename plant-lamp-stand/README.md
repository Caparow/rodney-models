# Plant lamp stand

A round base for a vertical 8 mm lamp pin. From the center of the base, look toward the socket. The cable clip is on your **left**. It has straight outer walls, a curved cradle and inward-sloping arms with rounded tips.

[Print project](plant-lamp-stand.3mf) · [STL](plant-lamp-stand.stl) · [Blender](plant-lamp-stand.blend)

![Plant lamp stand](preview/stand.png)

| Feature | Size |
| --- | --- |
| Base | 90 mm diameter × 5 mm thick |
| Holder | 12.2 mm outside diameter, 2 mm wall, 21 mm above the base |
| Closed socket | 8.2 mm bore, 21 mm usable depth |
| Socket center | 15 mm inside the rim, 30 mm from the base center |
| Wire clip | 3 mm wire, 5 mm outside width, 1 mm side walls, 2 mm long along the wire |
| Clip opening | 2 mm between the tips, each rounded to a 0.5 mm radius |
| Clip height | 4.5 mm above the platform |
| Placement | 3 mm between the clip end and the straight holder wall |

[Top view](preview/top.png) · [Clip detail](preview/clip.png)

## Printing and fit

**First print started on 16 December 2026** with 15% gyroid infill. Pin fit, cable retention and stability with the lamp installed still need physical verification.

Print flat at 100% scale. The A1 mini project uses a 0.4 mm nozzle, 0.16 mm layers and Generic PLA. The platform uses 15% gyroid infill, six wall loops and five solid layers each on top and bottom. Automatic tree supports are enabled. The [slice report](assets/slice.json) records 23.22 g and about 1 h 2 min. The slicer generated no support paths.

The socket allows 0.2 mm nominal diametral clearance. Check that the pin seats fully and the base stays flat with the lamp extended. If the clip tips resist opening, feed the wire through an open end.

## Rebuild

Run `nix develop` at the repository root, then run the following commands. The scripts reuse the repository’s STL and Bambu Studio tools.

```sh
cd plant-lamp-stand
python3 assets/build.py /Applications/BambuStudio.app/Contents/MacOS/BambuStudio
blender -b -q --python-exit-code 1 -P assets/scene.py
```

[All collections](../README.md)
