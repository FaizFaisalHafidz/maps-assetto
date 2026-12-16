"""
detect_trees_ortho.py: tree crowns from the stitched Esri ortho (data/references/ortho/*.png + .json): green dark pixels
-> 1 m grid -> greedy square-crown packing (largest crowns first). Analysis only, the imagery is not used in the map.

    blender -b --factory-startup --python scripts/tools/detect_trees_ortho.py -- ortho.png out.geojson [X0 X1 Y0 Y1]
"""
import json
import math
import os
import sys

import bpy
import numpy as np

a = sys.argv[sys.argv.index("--") + 1:]
src, dst = os.path.abspath(a[0]), os.path.abspath(a[1])
X0, X1, Y0, Y1 = (float(v) for v in a[2:6]) if len(a) >= 6 else (-330, 940, -90, 300)
O = (-6.9024715, 107.6187018)
KX, KY = 111320 * math.cos(math.radians(O[0])), 110574.0
meta = json.load(open(src[:-4] + ".json"))
im = bpy.data.images.load(src)
W, H = im.size
px = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1, :, :3]          # row 0 = north
(nlat, wlon), (slat, elon) = meta["nw_latlon"], meta["se_latlon"]
my = lambda lat: math.asinh(math.tan(math.radians(lat)))
r, g, b = px[..., 0], px[..., 1], px[..., 2]
lum = (r + g + b) / 3
green = (g > r * 1.04) & (g > b * 1.02) & (lum < 0.42) & (lum > 0.03)

# resample to a 1 m grid in local metres
xs = np.arange(X0, X1, 1.0)
ys = np.arange(Y1, Y0, -1.0)                                  # north -> south
lon = O[1] + xs / KX
lat = O[0] + ys / KY
u = ((lon - wlon) / (elon - wlon) * W).astype(int).clip(0, W - 1)
v = ((my(nlat) - np.array([my(t) for t in lat])) / (my(nlat) - my(slat)) * H).astype(int).clip(0, H - 1)
# fraction of green pixels per 1 m cell (3x3 pixel neighbourhood)
gf = np.zeros((len(ys), len(xs)), dtype=np.float32)
for dv in (-1, 0, 1):
    for du in (-1, 0, 1):
        gf += green[(v + dv).clip(0, H - 1)][:, (u + du).clip(0, W - 1)]
gf /= 9.0


def box_mean(m, rad):
    c = np.pad(m, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    k = 2 * rad + 1
    out = np.full(m.shape, -1.0, dtype=np.float32)
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    out[rad:rad + s.shape[0], rad:rad + s.shape[1]] = s / (k * k)
    return out


free = gf.copy()
trees = []
for rad in (7, 6, 5, 4, 3):
    while True:
        sc = box_mean(free, rad)
        i = int(np.argmax(sc))
        iy, ix = divmod(i, sc.shape[1])
        if sc[iy, ix] < 0.62:
            break
        trees.append((xs[ix], ys[iy], rad + 0.5, float(sc[iy, ix])))
        free[max(0, iy - rad):iy + rad + 1, max(0, ix - rad):ix + rad + 1] = 0.0
feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(O[1] + x / KX, 7), round(O[0] + y / KY, 7)]},
          "properties": {"id": f"T{k:04d}", "crown_radius_m": r_, "score": round(s_, 2),
                         "source": "Esri World Imagery z19 (visual analysis only, crown detection)", "confidence": "ESTIMATED",
                         "imagery_shift_m": [0.0, 0.0]}} for k, (x, y, r_, s_) in enumerate(trees)]
json.dump({"type": "FeatureCollection", "description": "Tree crowns from the Esri ortho (green dark cells, greedy square packing). "
           "Positions +-2 m, species UNKNOWN.", "features": feats}, open(dst, "w"), indent=1)
print(f"TREES {len(trees)} crowns -> {dst}")
