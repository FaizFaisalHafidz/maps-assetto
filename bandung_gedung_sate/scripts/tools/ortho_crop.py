"""
ortho_crop.py: crop the stitched ortho around local points (origin Gedung Sate) and draw a 10 m grid.

    blender -b --factory-startup --python scripts/tools/ortho_crop.py -- ortho.png out_dir name:x0:x1:y0:y1 ...
"""
import json
import math
import os
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
src, out_dir, boxes = os.path.abspath(args[0]), os.path.abspath(args[1]), args[2:]
meta = json.load(open(src[:-4] + ".json"))
O = (-6.9024715, 107.6187018)
img = bpy.data.images.load(src)
W, H = img.size
a = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]          # row 0 = north
(nlat, wlon), (slat, elon) = meta["nw_latlon"], meta["se_latlon"]


def merc_y(lat):
    return math.asinh(math.tan(math.radians(lat)))


def px(x, y):
    lon = O[1] + x / (111320 * math.cos(math.radians(O[0])))
    lat = O[0] + y / 110574
    u = (lon - wlon) / (elon - wlon) * W
    v = (merc_y(nlat) - merc_y(lat)) / (merc_y(nlat) - merc_y(slat)) * H
    return u, v


os.makedirs(out_dir, exist_ok=True)
for b in boxes:
    name, x0, x1, y0, y1 = b.split(":")
    x0, x1, y0, y1 = float(x0), float(x1), float(y0), float(y1)
    u0, v0 = px(x0, y1)
    u1, v1 = px(x1, y0)
    c = a[int(v0):int(v1), int(u0):int(u1)].copy()
    for gx in range(int(math.ceil(x0 / 10) * 10), int(x1) + 1, 10):              # 10 m grid, 50 m lines red
        u = int(px(gx, 0)[0] - u0)
        if 0 <= u < c.shape[1]:
            c[:, u, :3] = (1, 0, 0) if gx % 50 == 0 else (1, 1, 0)
    for gy in range(int(math.ceil(y0 / 10) * 10), int(y1) + 1, 10):
        v = int(px(0, gy)[1] - v0)
        if 0 <= v < c.shape[0]:
            c[v, :, :3] = (1, 0, 0) if gy % 50 == 0 else (1, 1, 0)
    o = bpy.data.images.new(name, c.shape[1], c.shape[0])
    o.pixels[:] = c[::-1].ravel()
    o.filepath_raw = os.path.join(out_dir, name + ".png")
    o.file_format = "PNG"
    o.save()
    print("CROP", name, c.shape[1], c.shape[0])
