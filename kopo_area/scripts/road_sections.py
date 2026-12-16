"""
road_sections.py: ortho crops across the Kopo route for measuring real carriageway / median / sidewalk widths
(Esri World Imagery z19, analysis only - never copied into the map). Each crop is 40 m x 40 m, north up, centred on a
route point, with a 1 m tick ruler drawn along the cross-section. Writes data/widths/sec_<k>.png + sections.json.

    blender -b --factory-startup --python scripts/road_sections.py
"""
import json
import math
import os
import time
import urllib.request

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "widths")
TILES = os.path.join(OUT, "tiles")
O = (-6.9556, 107.5800)                                  # GT Kopo
Z = 19
UA = "KAI-map-research/1.0 (neoflashtech@gmail.com)"
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
# route sample points (local m) + road direction (deg, compass) - one per character change of the road
SECS = [("akses_gt", 40, -20, 300), ("kopo_jct", 250, -140, 210), ("kopo_miko", 60, -420, 210),
        ("kopo_tol", -30, -540, 210), ("kopo_whoosh", -120, -660, 210), ("kopo_s1", -320, -940, 205),
        ("kopo_tki1", -440, -1180, 200), ("tki1_a", -700, -1200, 280), ("tki1_b", -1200, -1040, 290),
        ("tki1_c", -1650, -880, 290), ("tki2_a", -2000, -830, 300), ("tki2_bund", -2262, -700, 0),
        ("tki3_a", -2450, -620, 245), ("tki3_b", -2900, -1200, 210), ("tki3_c", -3250, -1650, 230)]


def ll_of(x, y):
    return O[0] + y / 110574.0, O[1] + x / (110574.0 * math.cos(math.radians(O[0])))


def tile_xy(lat, lon):
    n = 2 ** Z
    return ((lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def tile(tx, ty):
    f = os.path.join(TILES, f"{ty}_{tx}.jpg")
    if not os.path.isfile(f):
        for k in range(3):
            try:
                open(f, "wb").write(urllib.request.urlopen(urllib.request.Request(URL.format(z=Z, x=tx, y=ty),
                                                                                 headers={"User-Agent": UA}), timeout=60).read())
                break
            except Exception as e:                       # noqa: BLE001
                print("retry", e)
                time.sleep(2)
    im = bpy.data.images.load(f)
    a = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
    bpy.data.images.remove(im)
    return a


def main():
    os.makedirs(TILES, exist_ok=True)
    mpp = 156543.03392 * math.cos(math.radians(O[0])) / 2 ** Z          # metres per pixel
    half = int(20 / mpp)
    meta = []
    for k, (name, x, y, hd) in enumerate(SECS):
        fx, fy = tile_xy(*ll_of(x, y))
        px, py = int(fx * 256), int(fy * 256)
        tx0, ty0, tx1, ty1 = (px - half) // 256, (py - half) // 256, (px + half) // 256, (py + half) // 256
        mos = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3))
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                mos[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = tile(tx, ty)
        cx, cy = px - tx0 * 256, py - ty0 * 256
        crop = np.repeat(np.repeat(mos[cy - half:cy + half, cx - half:cx + half], 5, 0), 5, 1)   # 5x nearest, ruler sharp
        mpp_c = mpp / 5
        a = math.radians(hd + 90)                                       # cross-section direction (compass)
        dx, dy = math.sin(a), -math.cos(a)                               # image axes (y down)
        for m in range(-20, 21):                                         # ruler: dots every 1 m, bars every 5 m
            qx, qy = half * 5 + dx * m / mpp_c, half * 5 + dy * m / mpp_c
            r = 2 if m % 5 else 5
            col = (1, 0, 0) if m % 5 else (1, 1, 0)
            crop[int(qy) - r:int(qy) + r, int(qx) - r:int(qx) + r] = col
        img = bpy.data.images.new("c", crop.shape[1], crop.shape[0])
        rgba = np.concatenate([crop[::-1], np.ones(crop.shape[:2] + (1,))], axis=2)
        img.pixels[:] = rgba.ravel()
        img.filepath_raw = os.path.join(OUT, f"sec_{k:02d}_{name}.png")
        img.file_format = "PNG"
        img.save()
        meta.append({"k": k, "name": name, "xy": [x, y], "heading": hd, "m_per_px": round(mpp, 4)})
        print("SEC", k, name, flush=True)
    json.dump(meta, open(os.path.join(OUT, "sections.json"), "w"), indent=1)


main()
