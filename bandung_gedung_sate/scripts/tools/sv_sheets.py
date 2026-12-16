"""
sv_sheets.py: 2 x 2 contact sheet per surveyed pano (yaw 0 / 90 top, 180 / 270 bottom) with a label strip.

    blender -b --factory-startup --python scripts/tools/sv_sheets.py -- data/references/sv_survey data/references/sv_survey/sheets
"""
import glob
import os
import sys

import bpy
import numpy as np

src, out = (os.path.abspath(a) for a in sys.argv[sys.argv.index("--") + 1:][:2])
os.makedirs(out, exist_ok=True)


def load(p):
    im = bpy.data.images.load(p)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)
    bpy.data.images.remove(im)
    return a                                                   # rows bottom-up (Blender)


for f0 in sorted(glob.glob(os.path.join(src, "*_0.jpg"))):
    base = f0[:-6]
    t = {y: load(f"{base}_{y}.jpg") for y in (0, 90, 180, 270)}
    top = np.concatenate([t[0], t[90]], axis=1)
    bot = np.concatenate([t[180], t[270]], axis=1)
    sheet = np.concatenate([top, bot], axis=0)                  # bottom-up: first rows = bottom of the image
    sheet = np.concatenate([bot, top], axis=0)
    im = bpy.data.images.new(os.path.basename(base), sheet.shape[1], sheet.shape[0])
    im.pixels[:] = sheet.ravel()
    im.filepath_raw = os.path.join(out, os.path.basename(base) + ".jpg")
    im.file_format = "JPEG"
    im.save()
print("SHEETS", len(glob.glob(os.path.join(out, "*.jpg"))))
