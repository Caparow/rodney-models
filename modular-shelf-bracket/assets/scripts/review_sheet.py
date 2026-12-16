"""Generate the four-cover visual review PNG from exported STLs and renders.

blender -b --python-exit-code 1 -P assets/scripts/review_sheet.py
"""
import argparse
from pathlib import Path
import sys

import blf
import imbuf
import numpy as np


def generate(root, output, models):
    sys.path.insert(0, str(root / "assets" / "scripts"))
    from materials import cover_stl
    from ams_export import read_stl
    from orientation import to_assembly

    margin, label_width, gap = 54, 306, 18
    column_width, image_height, row_height = 520, 408, 440
    top = 206
    width = 2 * margin + label_width + 5 * (column_width + gap) - gap
    height = top + row_height * len(models) + 52
    sheet = imbuf.new((width, height))
    with sheet.with_buffer(write=True) as buffer:
        np.asarray(buffer)[:] = (247, 246, 241, 255)

    def text(x, y, value, size):
        blf.size(0, size)
        blf.color(0, .09, .13, .14, 1)
        blf.position(0, x, height - y, 0)
        with blf.bind_imbuf(0, sheet):
            blf.draw_buffer(0, value)

    def picture(path, column, row, concept):
        image = imbuf.load(str(path))
        w, h = image.size
        if concept:
            image.crop((0, h // 2), (w // 2 - 1, h - 1))
            w, h = image.size
        scale = min(column_width / w, image_height / h)
        w, h = round(w * scale), round(h * scale)
        image.resize((w, h), method='BILINEAR')
        x = margin + label_width + column * (column_width + gap) + (column_width - w) // 2
        y = height - row - (image_height + h) // 2
        with sheet.with_buffer(write=True) as dst, image.with_buffer() as src:
            np.asarray(dst)[y:y+h, x:x+w] = np.asarray(src)

    text(margin, 85, "Shelf bracket covers", 69)
    text(margin, 135, "Mounted dimensions measured on the printable STL, in millimeters.", 30)
    headers = ("Concept art", "CAD · installed", "CAD · front", "CAD · side", "CAD · top")
    for column, title in enumerate(headers):
        text(margin + label_width + column * (column_width + gap), top - 20, title, 31)

    for index, model in enumerate(models):
        row = top + index * row_height
        vertices, _ = read_stl(root / model / cover_stl(model,"monochrome"))
        depth, width_mm, height_mm = np.ptp(to_assembly(model, vertices), axis=0)
        text(margin, row + 93, model.title(), 51)
        for j, (label, value) in enumerate((("Width", width_mm), ("Depth", depth), ("Height", height_mm))):
            text(margin, row + 166 + j * 49, label, 30)
            text(margin + 136, row + 166 + j * 49, f"{value:.1f}", 30)
        if model in ("cloud","owl"):
            picture(root / model / "preview" / "reference.png", 0, row, False)
        else:
            picture(root / model / "assets" / f"{model}.png", 0, row, True)
        for column, view in enumerate(("installed", "front", "side", "top"), 1):
            picture(root / model / "preview" / f"{view}.png", column, row, False)
        with sheet.with_buffer(write=True) as buffer:
            y = height - row - image_height - 15
            np.asarray(buffer)[y:y+2, margin:-margin] = (194, 199, 195, 255)
    text(margin, height - 18, "Orthographic views are fitted independently. Depth extends outward from the wall.", 25)
    output.parent.mkdir(parents=True, exist_ok=True)
    imbuf.write(sheet, filepath=str(output))


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args.add_argument("--output", type=Path)
    options = args.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    root = options.root.resolve()
    generate(root, options.output or root / "preview" / "cover-review.png", ("cloud", "unicorn", "owl"))
