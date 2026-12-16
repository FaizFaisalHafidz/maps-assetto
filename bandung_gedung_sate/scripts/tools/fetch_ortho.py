"""
fetch_ortho.py: download Esri World Imagery tiles for a lat/lon box and stitch them into one PNG (reference only,
for measuring road / median / sidewalk widths; not used as a game texture).

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/fetch_ortho.py -- S W N E ZOOM out.png

Writes out.png plus out.json (lat/lon of the image corners, metres per pixel, local origin offsets).
"""
import json
import math
import os
import sys
import urllib.request

import bpy
import numpy as np

S, W, N, E, Z = (float(a) for a in sys.argv[sys.argv.index("--") + 1:][:5])
OUT = os.path.abspath(sys.argv[-1])
Z = int(Z)
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def tile_xy(lat, lon):
    n = 2 ** Z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


x0, y0 = (int(v) for v in tile_xy(N, W))
x1, y1 = (int(v) for v in tile_xy(S, E))
cache = os.path.join(os.path.dirname(os.path.abspath(OUT)), "tiles")
os.makedirs(cache, exist_ok=True)
rows = []
for ty in range(y0, y1 + 1):
    row = []
    for tx in range(x0, x1 + 1):
        p = os.path.join(cache, f"{Z}_{tx}_{ty}.jpg")
        if not os.path.isfile(p):
            req = urllib.request.Request(URL.format(z=Z, x=tx, y=ty), headers={"User-Agent": "bandung-ac-map/1.0 (personal research)"})
            open(p, "wb").write(urllib.request.urlopen(req, timeout=60).read())
        img = bpy.data.images.load(p)
        a = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)[::-1]
        bpy.data.images.remove(img)
        row.append(a)
    rows.append(np.concatenate(row, axis=1))
mosaic = np.concatenate(rows, axis=0)
h, w = mosaic.shape[:2]
out = bpy.data.images.new("ortho", w, h)
out.pixels[:] = mosaic[::-1].ravel()
out.filepath_raw = OUT
out.file_format = "PNG"
out.save()


def tile_latlon(tx, ty):
    n = 2 ** Z
    lon = tx / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty / n))))
    return lat, lon


nw, se = tile_latlon(x0, y0), tile_latlon(x1 + 1, y1 + 1)
mpp = 156543.03392 * math.cos(math.radians((nw[0] + se[0]) / 2)) / 2 ** Z
json.dump({"nw_latlon": nw, "se_latlon": se, "size_px": [w, h], "m_per_px": mpp, "zoom": Z, "source": "Esri World Imagery"},
          open(OUT[:-4] + ".json", "w"), indent=1)
print(f"ORTHO {w}x{h} px, {mpp:.3f} m/px, {(x1 - x0 + 1) * (y1 - y0 + 1)} tiles -> {OUT}")
