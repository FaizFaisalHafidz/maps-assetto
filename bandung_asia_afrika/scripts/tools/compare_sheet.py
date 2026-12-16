"""
compare_sheet.py: Street View photo (top) vs current model (bottom) per survey view, tiled into one sheet.

    blender -b --factory-startup --python scripts/tools/compare_sheet.py -- SURVEY_DIR OUT.jpg station_side_view ...
    e.g. ... -- data/references/photos/braga_culture_sv out.jpg s032_W_front s032_W_up
"""
import os
import sys

import bpy
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
src, out, keys = os.path.abspath(a[0]), a[1], a[2:]
W, H = 640, 400


def load(path):
    im = bpy.data.images.load(path)
    im.scale(W, H)
    p = np.array(im.pixels[:]).reshape(H, W, 4)
    bpy.data.images.remove(im)
    return p


cols = []
for k in keys:
    ph = os.path.join(src, "survey", k + ".jpg")
    md = os.path.join(src, "model_now", k + ".png")
    blank = np.ones((H, W, 4))
    top = load(ph) if os.path.isfile(ph) else blank
    bot = load(md) if os.path.isfile(md) else blank
    cols.append(np.vstack([bot, np.full((6, W, 4), 1.0), top]))      # image rows are bottom-up
img = np.hstack([np.hstack([c, np.ones((c.shape[0], 6, 4))]) for c in cols])
o = bpy.data.images.new("s", img.shape[1], img.shape[0])
o.pixels[:] = img.ravel()
o.filepath_raw = os.path.abspath(out)
o.file_format = "JPEG"
o.save()
print("SHEET", out, len(keys))
