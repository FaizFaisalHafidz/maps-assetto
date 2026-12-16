"""
measure_sheet.py: put sv_facade.py survey strips (same ppm, z = 0 at the bottom) side by side with a red line every
3 m and a thin one every metre, so storey heights / roof lines can be read off directly.

    blender -b --factory-startup --python scripts/tools/measure_sheet.py -- DIR OUT.jpg PPM LOT [LOT ...]
"""
import os
import sys

import bpy
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
src, out, ppm, lots = a[0], a[1], float(a[2]), a[3:]
cols = []
for nm in lots:
    im = bpy.data.images.load(os.path.abspath(os.path.join(src, f"facade_{nm.lower()}_albedo.png")))
    p = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)            # row 0 = bottom (z = 0)
    for m in range(0, int(im.size[1] / ppm) + 1):
        r = int(m * ppm)
        if r < p.shape[0]:
            p[r, :, :3] = (1, 0, 0) if m % 3 == 0 else (1, 1, 0)
    cols.append(p)
    cols.append(np.ones((p.shape[0], 8, 4)))
img = np.hstack(cols)
o = bpy.data.images.new("m", img.shape[1], img.shape[0])
o.pixels[:] = img.ravel()
o.filepath_raw = os.path.abspath(out)
o.file_format = "JPEG"
o.save()
print("SHEET", out, img.shape)
