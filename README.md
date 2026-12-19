# Rodney models

Printable models and editable Bambu Studio projects. Open a 3MF as a project to retain its plate layout, filament assignments and process settings.

## Collections

| Collection | Projects |
| --- | --- |
| [Modular shelf bracket](modular-shelf-bracket/README.md) | Frozen bracket-v1 mount, four interchangeable covers and two design studies |
| [Christmas wreath](christmas-kranz/README.md) | Separate wreath and bow projects |
| [Christmas tree holder](christmas-tree-holder/README.md) | [A1 mini print project](christmas-tree-holder/christmas-tree-holder.3mf) · split 46 × 100 mm collar, Ø40 cavity / Ø20 stem, 4× 4×16 wood screws, support-free |
| [Plant lamp stand](plant-lamp-stand/README.md) | [A1 mini print project](plant-lamp-stand/plant-lamp-stand.3mf) · 90 mm base, 8 mm lamp pin, 3 mm cable, 15% gyroid infill |
| [Snow ducks](snow-ducks/README.md) | Two plates of miniature ducks, with and without hats |

## Smiling cloud

Print [bracket-v1](modular-shelf-bracket/bracket/bracket-v1.3mf) once, then choose a cover.

- [Cloud without AMS](modular-shelf-bracket/cloud/bracket-v1-cloud-non-ams.3mf) uses a white body and three black pieces that glue into recesses. This version was physically tested.
- [Cloud with AMS](modular-shelf-bracket/cloud/bracket-v1-cloud-ams.3mf) prints both colors together.

See the [cloud guide](modular-shelf-bracket/cloud/README.md) for plate order, print estimates and standalone STL files. The bracket supplements a shelf with an existing hidden mount.

## Get the model files

Git LFS stores `.3mf`, `.blend` and `.stl` files. With Git LFS installed, run the following commands for a new checkout.

```sh
git lfs install
git clone https://github.com/Caparow/rodney-models.git
cd rodney-models
git lfs pull
git lfs fsck
```

For an existing checkout, run the last two commands from the repository root. A file starting with `version https://git-lfs.github.com/spec/v1` is an LFS pointer.

## Development

Run `nix develop` here for Blender, Python, NumPy and Manifold. On Apple Silicon the shell uses the Blender application installed in `/Applications`.

The [bracket guide](modular-shelf-bracket/README.md#verify-the-existing-models) covers geometry checks and rebuilding. The slicer commands use the installed Bambu Studio application. Keep each model’s deliverables in its folder and use `assets/` for sources and `preview/` for rendered views.
