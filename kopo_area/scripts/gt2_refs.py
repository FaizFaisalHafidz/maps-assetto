"""
gt2_refs.py: private modelling references for Gerbang Tol Kopo 2 (entry: Jl. Kopo Sayati -> Tol Padaleunyi) and the
plaza area around both gates (user 2026-12-16: "download saja").

    python scripts/gt2_refs.py sv [SEED_PANO]
        walk Street View neighbour links inside a corridor around the OSM entry carriageway, then for every sample point
        along it pick the newest pano (2024+ preferred) and save ahead / left / right views
        -> data/streetview/gt2/p<k>_<view>.jpg + panos.json
    blender -b --factory-startup --python scripts/gt2_refs.py -- sat
        Esri World Imagery z19 mosaic of both plazas, north up, 10 m local grid + OSM entry / exit lines
        -> data/widths/gt_plaza_sat.png (+ tiles in data/widths/tiles/)
"""
import json
import math
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = (-6.9556, 107.5800)
C = math.cos(math.radians(O[0]))
# entry carriageway, travel order (OSM w570831182, w46141361, w852252737, w686006671, w773764920, w773764921, w255737210)
ENTRY = [(213, -179), (198, -139), (168, -119), (153, -108), (134, -95), (101, -74), (28, -28), (17, -21), (8, -15),
         (-9, -1), (-31, 20), (-59, 41), (-79, 57), (-145, 104), (-161, 114), (-178, 120), (-195, 125), (-212, 128)]
GT2 = (-59.0, 41.0)                                  # OSM toll_booth n5348639901
SEED = "Bi0AgiYJH0WhQF5rGNRDNw"                      # GT Kopo 1 pano (toll_gate.py)
UA_BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
META = ("https://www.google.com/maps/photometa/v1?authuser=0&hl=en&gl=us&pb=!1m4!1smaps_sv.tactile!11m2!2m1!1b1!2m2!1sen!2sus"
        "!3m3!1m2!1e2!2s{pid}!4m57!1e1!1e2!1e3!1e4!1e5!1e6!1e8!1e12!2m1!1e1!4m1!1i48!5m1!1e1!5m1!1e2!6m1!1e1!6m1!1e2!9m36"
        "!1m3!1e2!2b1!3e2!1m3!1e2!2b0!3e3!1m3!1e3!2b1!3e2!1m3!1e3!2b0!3e3!1m3!1e8!2b0!3e3!1m3!1e1!2b0!3e3!1m3!1e4!2b0!3e3"
        "!1m3!1e10!2b1!3e2!1m3!1e10!2b0!3e3")
THUMB = ("https://streetviewpixels-pa.googleapis.com/v1/thumbnail?cb_client=maps_sv.tactile&w=1600&h=1000&pitch={p}"
         "&panoid={pid}&yaw={y}&thumbfov={f}")
NEIGH = re.compile(r'\[\[2,"([A-Za-z0-9_-]{22})"\],null,\[\[null,null,(-?\d+\.\d+),(-?\d+\.\d+)\]')
SAMPLE_STEP, CORRIDOR, MAX_PANOS = 45.0, 30.0, 600


def xy(lat, lon):
    return ((lon - O[1]) * 110574 * C, (lat - O[0]) * 110574)


def get(url, ua=UA_BROWSER):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Referer": "https://www.google.com/"})
    return urllib.request.urlopen(req, timeout=60).read()


def seg_dist(p, pl):
    best = 1e9
    for a, b in zip(pl, pl[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1e-9)))
        best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
    return best


def samples():
    """Points every SAMPLE_STEP m along ENTRY with travel heading (compass deg)."""
    out, carry = [], 0.0
    for a, b in zip(ENTRY, ENTRY[1:]):
        L = math.dist(a, b)
        hd = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360
        t = carry
        while t < L:
            out.append(((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L), hd))
            t += SAMPLE_STEP
        carry = t - L
    return out


def sv(seed):
    out = os.path.join(ROOT, "data", "streetview", "gt2")
    os.makedirs(out, exist_ok=True)
    cache = os.path.join(out, "panos_all.json")
    panos = json.load(open(cache)) if os.path.isfile(cache) else {}
    seen, todo = set(), [seed] + list(panos)
    while todo and len(seen) < MAX_PANOS:
        pid = todo.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        try:
            txt = get(META.format(pid=pid)).decode("utf-8", "replace")
        except Exception as e:                                       # noqa: BLE001
            print("META fail", pid, e)
            continue
        date = re.search(r'"launch",\[\d+\]\],null,\[(20\d\d),(\d{1,2})\]', txt) or re.search(r'\[(20\d\d),(\d{1,2})\]', txt)
        for nid, lat, lon in NEIGH.findall(txt):
            p = xy(float(lat), float(lon))
            if nid == pid:
                panos[pid] = {"x": round(p[0], 1), "y": round(p[1], 1),
                              "date": f"{date.group(1)}-{int(date.group(2)):02d}" if date else ""}
            elif nid not in seen and (seg_dist(p, ENTRY) < CORRIDOR or math.dist(p, (0, 0)) < 80):
                todo.append(nid)
        time.sleep(0.25)
    json.dump(panos, open(cache, "w"), indent=0)
    print("PANOS", len(panos), "on the entry road:", sum(seg_dist((v["x"], v["y"]), ENTRY) < 8 for v in panos.values()))
    picked = {}
    views = [(k, p, hd, (("ahead", 0, 5, 90), ("left", -90, 12, 90), ("right", 90, 12, 90))) for k, (p, hd) in enumerate(samples())]
    k_gt = len(views)
    views.append((k_gt, (GT2[0] + 25, GT2[1] - 19), 307, (("canopy", 0, -6, 70),)))      # 30 m before GT2, canopy front
    views.append((k_gt + 1, (GT2[0] - 30, GT2[1] + 22), 127, (("back", 0, -2, 90),)))     # past GT2, looking back
    views.append((k_gt + 2, GT2, 307, (("lane", 0, 2, 100), ("booth", 90, 0, 100))))       # in the gate
    for k, p, hd, vs in views:
        cand = [(v["date"] >= "2024", v["date"], -math.dist((v["x"], v["y"]), p), pid) for pid, v in panos.items()
                if math.dist((v["x"], v["y"]), p) < 15 and seg_dist((v["x"], v["y"]), ENTRY) < 8]
        if not cand:
            print("NO PANO near", k, [round(c) for c in p])
            continue
        _, date, nd, pid = max(cand)
        for tag, dyaw, pitch, fov in vs:
            f = os.path.join(out, f"p{k:02d}_{tag}.jpg")
            if not os.path.isfile(f):
                open(f, "wb").write(get(THUMB.format(p=pitch, pid=pid, y=round((hd + dyaw) % 360, 1), f=fov)))
                time.sleep(0.2)
        picked[f"p{k:02d}"] = {"pano": pid, "date": date, "pano_xy": [panos[pid]["x"], panos[pid]["y"]],
                               "sample_xy": [round(c, 1) for c in p], "heading": round(hd, 1), "views": [v[0] for v in vs]}
        print("P", k, pid, date, round(-nd, 1), "m", flush=True)
    json.dump(picked, open(os.path.join(out, "panos.json"), "w"), indent=1)


def sat(X0=-190.0, X1=110.0, Y0=-70.0, Y1=150.0, name="gt_plaza_sat"):
    import bpy
    import numpy as np
    Z, URL = 19, "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
    tiles = os.path.join(ROOT, "data", "widths", "tiles")
    os.makedirs(tiles, exist_ok=True)
    ll = lambda x, y: (O[0] + y / 110574.0, O[1] + x / (110574.0 * C))
    txy = lambda lat, lon: ((lon + 180) / 360 * 2 ** Z * 256,
                            (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** Z * 256)
    (pxa, pya), (pxb, pyb) = txy(*ll(X0, Y1)), txy(*ll(X1, Y0))
    tx0, ty0, tx1, ty1 = int(pxa // 256), int(pya // 256), int(pxb // 256), int(pyb // 256)
    mos = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3))
    n = 0
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            f = os.path.join(tiles, f"{ty}_{tx}.jpg")
            if not os.path.isfile(f):
                open(f, "wb").write(get(URL.format(z=Z, x=tx, y=ty), ua="kopo-map-research/1.0"))
                n += 1
                time.sleep(0.2)
            im = bpy.data.images.load(f)
            mos[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = \
                np.array(im.pixels[:]).reshape(256, 256, 4)[::-1, :, :3]
            bpy.data.images.remove(im)
    print("TILES", (tx1 - tx0 + 1) * (ty1 - ty0 + 1), "downloaded", n)
    S = 4                                                            # upscale (nearest) so lines stay sharp
    mos = np.repeat(np.repeat(mos, S, 0), S, 1)
    to_px = lambda x, y: ((txy(*ll(x, y))[0] - tx0 * 256) * S, (txy(*ll(x, y))[1] - ty0 * 256) * S)

    def dot(x, y, col, r=2):
        u, v = to_px(x, y)
        if r <= u < mos.shape[1] - r and r <= v < mos.shape[0] - r:
            mos[int(v) - r:int(v) + r, int(u) - r:int(u) + r] = col
    for gx in range(int(X0) // 10 * 10, int(X1) + 1, 10):            # 10 m grid (dots every 2 m)
        for gy in range(int(Y0) // 10 * 10, int(Y1) + 1, 2):
            dot(gx, gy, (1, 1, 1) if gx % 50 else (1, 1, 0), 2)
    for gy in range(int(Y0) // 10 * 10, int(Y1) + 1, 10):
        for gx in range(int(X0) // 10 * 10, int(X1) + 1, 2):
            dot(gx, gy, (1, 1, 1) if gy % 50 else (1, 1, 0), 2)
    for pl, col in ((ENTRY, (1, 0.45, 0)), ([(-279, 139), (-229, 138), (-177, 128), (-140, 112), (-105, 87), (-49, 51),
                                             (-30, 37), (-15, 18), (8, -3), (25, -15), (45, -29), (66, -44), (100, -51)],
                                            (0.2, 0.5, 1))):
        for a, b in zip(pl, pl[1:]):
            for k in range(int(math.dist(a, b) * 2)):
                t = k / (math.dist(a, b) * 2)
                dot(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, col, 1)
    for x, y in ((31, -5), (28, -11), (25, -15), GT2):                # toll_booth nodes
        dot(x, y, (1, 0, 0), 5)
    img = bpy.data.images.new("sat", mos.shape[1], mos.shape[0])
    img.pixels[:] = np.concatenate([mos[::-1], np.ones(mos.shape[:2] + (1,))], axis=2).ravel()
    img.filepath_raw = os.path.join(ROOT, "data", "widths", name + ".png")
    img.file_format = "PNG"
    img.save()
    print("SAT", img.filepath_raw, mos.shape[1], "x", mos.shape[0], "px,",
          round(156543.03392 * C / 2 ** Z / S, 3), "m/px; grid 10 m (yellow every 50 m), x0", X0, "y1", Y1)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if args and args[0] == "sat":                                     # sat [X0 X1 Y0 Y1 name]
        sat(*[float(v) for v in args[1:5]], *args[5:6]) if len(args) > 5 else sat()
    else:
        sv(args[1] if len(args) > 1 else SEED)
