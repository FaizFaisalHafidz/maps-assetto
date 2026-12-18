"""akses_analysis.py: GT Kopo -> Kopo Sayati T (user 2026-12-17 "bangunan harus persis dengan yang di reallife").
Reads the cached Esri z19 tiles (data/widths/tiles, analysis only: the imagery is never put in the map) and writes
data/akses/sat_analysis.json: per OSM building the mean roof colour and a roof class (tile / metal / rust / dark), and tree
crowns (green blobs outside footprints). Run with plain python3 (PIL):  python3 scripts/akses_analysis.py"""
import json
import math
import os
import xml.etree.ElementTree as ET

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = (-6.9556, 107.5800)
C = math.cos(math.radians(O[0]))
Z = 19
BOX = (-130.0, 320.0, -250.0, 110.0)                                # x0 x1 y0 y1 (local m)


def txy(x, y):
    lat, lon = O[0] + y / 110574.0, O[1] + x / (110574.0 * C)
    return ((lon + 180) / 360 * 2 ** Z * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** Z * 256)


tiles = {}


def px(x, y):
    u, v = txy(x, y)
    k = (int(v // 256), int(u // 256))
    if k not in tiles:
        f = os.path.join(ROOT, "data", "widths", "tiles", f"{k[0]}_{k[1]}.jpg")
        tiles[k] = Image.open(f).convert("RGB") if os.path.isfile(f) else None
    im = tiles[k]
    return im.getpixel((int(u % 256), int(v % 256))) if im else None


def inside(p, poly):
    c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


def roof_class(r, g, b):
    if g > r + 4 and g > b:
        return "tree"                                               # crown over the roof: decided by size later
    if r > g + 18 and r > b + 30:
        return "tile" if r - b > 55 else "rust"
    if (r + g + b) / 3 < 85:
        return "dark"
    return "metal"


def main():
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nd = {n.get("id"): ((float(n.get("lon")) - O[1]) * 110574 * C, (float(n.get("lat")) - O[0]) * 110574) for n in r.findall("node")}
    out, polys = {"buildings": {}, "trees": []}, []
    for w in r.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        if "building" not in t:
            continue
        ring = [nd[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nd]
        ring = ring[:-1] if ring and ring[0] == ring[-1] else ring
        if len(ring) < 3 or not all(BOX[0] < x < BOX[1] and BOX[2] < y < BOX[3] for x, y in ring):
            continue
        polys.append(ring)
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        cols = []
        for gx in range(int(min(xs)), int(max(xs)) + 1):            # 1 m grid, 0.6 m inside the outline
            for gy in range(int(min(ys)), int(max(ys)) + 1):
                q = (gx + 0.5, gy + 0.5)
                if inside(q, ring) and all(inside((q[0] + dx, q[1] + dy), ring) for dx, dy in ((0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6))):
                    c = px(*q)
                    if c:
                        cols.append(c)
        if not cols:
            continue
        cls = [roof_class(*c) for c in cols]
        best = max(("tile", "rust", "metal", "dark"), key=cls.count)
        m = [round(sum(c[k] for c in cols) / len(cols)) for k in range(3)]
        out["buildings"][w.get("id")] = {"roof": best, "rgb": m, "share": round(cls.count(best) / len(cls), 2)}
    # tree crowns: 3 m cells mostly green, outside footprints, one crown per 6 m
    cells = []
    for gx in range(int(BOX[0]), int(BOX[1]), 3):
        for gy in range(int(BOX[2]), int(BOX[3]), 3):
            ps = [px(gx + a, gy + b) for a in (0.5, 1.5, 2.5) for b in (0.5, 1.5, 2.5)]
            if None in ps:
                continue
            gr = sum(1 for p in ps if p[1] - max(p[0], p[2]) >= 12 and sum(p) < 360) / 9
            if gr >= 0.67 and not any(inside((gx + 1.5, gy + 1.5), P) for P in polys):
                cells.append((gr, gx + 1.5, gy + 1.5))
    for gr, x, y in sorted(cells, reverse=True):
        if all(math.dist((x, y), (t[0], t[1])) > 6.0 for t in out["trees"]):
            out["trees"].append([round(x, 1), round(y, 1)])
    json.dump(out, open(os.path.join(ROOT, "data", "akses", "sat_analysis.json"), "w"), indent=0)
    from collections import Counter
    print("BUILDINGS", len(out["buildings"]), Counter(b["roof"] for b in out["buildings"].values()), "TREES", len(out["trees"]))


if __name__ == "__main__":
    main()
