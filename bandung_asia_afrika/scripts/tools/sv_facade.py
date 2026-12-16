"""
sv_facade.py: MEASUREMENT reference (not a texture, user 2026-10-15: no pasted photos) for a Braga row facade, projected EXACTLY from a Street View panorama (zoom-5 tiles,
16384 x 8192) onto the lot's facade plane: every texel = facade point (u, z) -> direction from the pano camera ->
equirectangular pixel. No hand-picked corners, so the result is straight and to scale (user 2026-10-15: hybrid
photo + model, 'semirip mungkin').

    blender -b --factory-startup --python scripts/tools/sv_facade.py -- LOT_NAME [LOT_NAME ...] [--pano ID] [--ppm 80]

Writes assets/textures/facade_<lot>_albedo.png (+ flat normal, roughness) and prints the chosen pano / date.
The facade frame is braga_row_buildings.Fac: u along the lot (viewer's right = -u), d out to the street, z = 0 at the
sidewalk. Pano camera assumed 2.35 m above the sidewalk (Google car roof ~2.5 m over the road, walk +0.15 m).
"""
import json
import math
import os
import re
import sys
import time
import urllib.request

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from texture_generator import write_png  # noqa: E402

SV = os.path.join(ROOT, "data", "references", "photos", "braga_culture_sv")
TILES = os.path.join(SV, "tiles")
TEX = os.path.join(ROOT, "assets", "textures")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
META = ("https://www.google.com/maps/photometa/v1?authuser=0&hl=en&gl=us&pb=!1m4!1smaps_sv.tactile!11m2!2m1!1b1!2m2!1sen!2sus"
        "!3m3!1m2!1e2!2s{pid}!4m57!1e1!1e2!1e3!1e4!1e5!1e6!1e8!1e12!2m1!1e1!4m1!1i48!5m1!1e1!5m1!1e2!6m1!1e1!6m1!1e2!9m36"
        "!1m3!1e2!2b1!3e2!1m3!1e2!2b0!3e3!1m3!1e3!2b1!3e2!1m3!1e3!2b0!3e3!1m3!1e8!2b0!3e3!1m3!1e1!2b0!3e3!1m3!1e4!2b0!3e3"
        "!1m3!1e10!2b1!3e2!1m3!1e10!2b0!3e3")
TILE = "https://streetviewpixels-pa.googleapis.com/v1/tile?cb_client=maps_sv.tactile&panoid={pid}&x={x}&y={y}&zoom=5"
PW, PH, TS = 16384, 8192, 512
CAM_Z = 2.35


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.google.com/"})
    return urllib.request.urlopen(req, timeout=60).read()


def pano_pose(pid):
    """(heading, tilt, roll) of the pano from photometa."""
    cache = os.path.join(TILES, pid, "pose.json")
    if os.path.isfile(cache):
        return json.load(open(cache))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    txt = get(META.format(pid=pid)).decode("utf-8", "replace")
    m = re.search(r'\[\[null,null,-?\d+\.\d+,-?\d+\.\d+\],\[[^\]]*\],\[(-?\d+\.?\d*),(-?\d+\.?\d*),(-?\d+\.?\d*)\]', txt)
    pose = [float(m.group(1)), float(m.group(2)), float(m.group(3))] if m else [0.0, 90.0, 0.0]
    json.dump(pose, open(cache, "w"))
    return pose


def tile(pid, x, y):
    f = os.path.join(TILES, pid, f"z5_{x}_{y}.jpg")
    if not os.path.isfile(f):
        for k in range(3):
            try:
                open(f, "wb").write(get(TILE.format(pid=pid, x=x, y=y)))
                break
            except Exception as e:                                       # noqa: BLE001
                print("tile retry", x, y, e)
                time.sleep(1.0)
    im = bpy.data.images.load(f)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]   # row 0 = top
    bpy.data.images.remove(im)
    return a


def pick_pano(lot, panos, min_date="2023"):
    """Newest pano across / in front of the facade: 5..16 m out, centred on the lot (penalise off-centre)."""
    A, N = lot["A"], lot["N"]
    U = (N[1], -N[0])
    best = None
    for pid, p in panos.items():
        if not p["date"] or p["date"] < min_date:
            continue
        dx, dy = p["x"] - A[0], p["y"] - A[1]
        u, d = dx * U[0] + dy * U[1], dx * N[0] + dy * N[1]
        if not (4.0 <= d <= 16.0) or not (-4.0 <= u <= lot["length"] + 4.0):
            continue
        score = (p["date"][:4], -abs(u - lot["length"] / 2) - 0.3 * abs(d - 10.0))
        if best is None or score > best[0]:
            best = (score, pid, p, u, d)
    return best


def rectify(lot, pid, p, ppm, z_top):
    heading, tilt, roll = pano_pose(pid)
    A, N = lot["A"], lot["N"]
    U = (N[1], -N[0])
    L = lot["length"]
    W, H = int(L * ppm), int(z_top * ppm)
    # texel centres: image column 0 = viewer's left = u = L (viewer's right is -u), row 0 = top (z_top)
    us = L - (np.arange(W) + 0.5) / ppm
    zs = z_top - (np.arange(H) + 0.5) / ppm
    uu, zz = np.meshgrid(us, zs)
    wx = A[0] + U[0] * uu - p["x"]                                      # world offsets from the camera
    wy = A[1] + U[1] * uu - p["y"]
    wz = zz - CAM_Z
    yaw = np.degrees(np.arctan2(wx, wy))
    pitch = np.degrees(np.arctan2(wz, np.hypot(wx, wy)))
    # pano tilt (90 = level) tips the horizon toward `heading`: correct the pitch by the component along each ray
    pitch = pitch + (tilt - 90.0) * np.cos(np.radians(yaw - heading))
    px = (((yaw - heading) / 360.0 + 0.5) % 1.0) * PW
    py = (0.5 - pitch / 180.0) * PH
    tx0, tx1 = int(px.min() // TS), int(px.max() // TS)
    ty0, ty1 = int(max(0, py.min()) // TS), int(min(PH - 1, py.max()) // TS)
    if tx1 - tx0 > 16:                                                  # wraps around the seam: fetch all columns
        tx0, tx1 = 0, PW // TS - 1
    mosaic = np.zeros(((ty1 - ty0 + 1) * TS, (tx1 - tx0 + 1) * TS, 3), np.float32)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            t = tile(pid, tx, ty)
            mosaic[(ty - ty0) * TS:(ty - ty0) * TS + t.shape[0], (tx - tx0) * TS:(tx - tx0) * TS + t.shape[1]] = t[:TS, :TS]
    fx = np.clip(px - tx0 * TS, 0, mosaic.shape[1] - 1.001)              # bilinear sample
    fy = np.clip(py - ty0 * TS, 0, mosaic.shape[0] - 1.001)
    x0, y0 = fx.astype(int), fy.astype(int)
    ax, ay = (fx - x0)[..., None], (fy - y0)[..., None]
    img = (mosaic[y0, x0] * (1 - ax) * (1 - ay) + mosaic[y0, x0 + 1] * ax * (1 - ay) +
           mosaic[y0 + 1, x0] * (1 - ax) * ay + mosaic[y0 + 1, x0 + 1] * ax * ay)
    return img, (heading, tilt, roll), (tx1 - tx0 + 1) * (ty1 - ty0 + 1)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    force = a[a.index("--pano") + 1] if "--pano" in a else None
    ppm = float(a[a.index("--ppm") + 1]) if "--ppm" in a else 80.0
    ztop = float(a[a.index("--ztop") + 1]) if "--ztop" in a else None      # survey mode: tall strip to measure heights
    outdir = a[a.index("--out") + 1] if "--out" in a else os.path.join(SV, "measure")
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--pano", "--ppm", "--ztop", "--out"))]
    lots = {b["name"]: b for b in json.load(open(os.path.join(ROOT, "data", "braga_crossing", "braga_row.json"),
                                                  encoding="utf-8"))["buildings"]}
    panos = json.load(open(os.path.join(SV, "panos_all.json")))
    for nm in names:
        lot = lots[nm]
        if force:
            p = panos[force]
            pid = force
        else:
            pick = pick_pano(lot, panos)
            if not pick:
                print("NOPANO", nm)
                continue
            _, pid, p, u, d = pick
        z_top = ztop or lot.get("photo_z_top", lot.get("height", 10.0) + 3.0)
        img, pose, nt = rectify(lot, pid, p, ppm, z_top)
        out = os.path.join(outdir, f"facade_{nm.lower()}_albedo.png")
        os.makedirs(outdir, exist_ok=True)
        write_png(out, img)
        if outdir == TEX:
            write_png(os.path.join(TEX, f"facade_{nm.lower()}_normal.png"), np.ones((8, 8, 3)) * np.array([0.5, 0.5, 1.0]))
            write_png(os.path.join(TEX, f"facade_{nm.lower()}_roughness.png"), np.full((8, 8), 0.85))
        print("FACADE", nm, "pano", pid, p["date"], "pose", pose, "tiles", nt, "size", img.shape[1], "x", img.shape[0],
              "z_top", z_top, "->", out)


main()
