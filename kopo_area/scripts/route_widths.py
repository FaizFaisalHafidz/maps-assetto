"""
route_widths.py: route polyline GT Kopo -> RS Maranatha from data/osm/kopo.osm (shortest path over the named route
roads), sampled every STEP m; for each sample an Esri z19 ortho crop ROTATED so the road runs vertically (40 m wide,
1 m ruler across), tiled 8 per sheet for reading carriageway / median / sidewalk widths.

    blender -b --factory-startup --python scripts/route_widths.py
Writes data/widths/route.json (polyline, samples) and data/widths/sheet_<n>.jpg.
"""
import heapq
import json
import math
import os
import xml.etree.ElementTree as ET

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "widths")
O = (-6.9556, 107.5800)
STEP = 100.0
NAMES = ("Jalan Akses Tol Kopo", "Jalan Kopo Sayati", "Jalan Taman Kopo Indah 1", "Jalan Taman Kopo Indah 2",
         "Jalan Taman Kopo Indah 3", "Simpang Susun Kopo", None)
START, END = (0.0, 0.0), (-3368.0, -1601.0)          # GT Kopo, RS Maranatha
Z = 19
C = math.cos(math.radians(O[0]))


def xy(lat, lon):
    return ((lon - O[1]) * 110574 * C, (lat - O[0]) * 110574)


def graph():
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nodes = {n.get("id"): xy(float(n.get("lat")), float(n.get("lon"))) for n in r.findall("node")}
    G = {}
    for w in r.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        hw = t.get("highway", "")
        if hw not in ("motorway_link", "primary", "primary_link", "secondary", "secondary_link", "trunk_link") or \
                t.get("name") not in NAMES:
            continue
        ids = [x.get("ref") for x in w.findall("nd") if x.get("ref") in nodes]
        ow = t.get("oneway") == "yes"
        for a, b in zip(ids, ids[1:]):
            d = math.dist(nodes[a], nodes[b]) * (1.0 if t.get("name") else 3.0)
            G.setdefault(a, []).append((b, d))
            if not ow:
                G.setdefault(b, []).append((a, d))
    return nodes, G


def route():
    nodes, G = graph()
    near = lambda p: min(G, key=lambda n: math.dist(nodes[n], p))
    s, e = near(START), near(END)
    dist, prev, pq = {s: 0.0}, {}, [(0.0, s)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == e:
            break
        if d > dist.get(u, 1e18):
            continue
        for v, w in G.get(u, []):
            if d + w < dist.get(v, 1e18):
                dist[v], prev[v] = d + w, u
                heapq.heappush(pq, (d + w, v))
    path, u = [e], e
    while u != s:
        u = prev[u]
        path.append(u)
    return [nodes[n] for n in path[::-1]]


def sample(pl):
    out, acc = [], 0.0
    target = 0.0
    for a, b in zip(pl, pl[1:]):
        L = math.dist(a, b)
        while target <= acc + L:
            t = (target - acc) / L if L else 0
            hd = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, hd, target))
            target += STEP
        acc += L
    return out, acc


TCACHE = {}


def tile(tx, ty):
    if (tx, ty) not in TCACHE:
        f = os.path.join(OUT, "tiles", f"{ty}_{tx}.jpg")
        if not os.path.isfile(f):
            import urllib.request
            open(f, "wb").write(urllib.request.urlopen(urllib.request.Request(
                f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{Z}/{ty}/{tx}",
                headers={"User-Agent": "KAI-map-research/1.0"}), timeout=60).read())
        im = bpy.data.images.load(f)
        TCACHE[(tx, ty)] = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
        bpy.data.images.remove(im)
    return TCACHE[(tx, ty)]


def pix(x, y):
    lat, lon = O[0] + y / 110574, O[1] + x / (110574 * C)
    n = 2 ** Z
    return (lon + 180) / 360 * n * 256, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256


def crop(x, y, hd, size=480, span=40.0):
    """size px image, span m wide, road (heading hd) running bottom -> top. Bilinear from the z19 tiles."""
    s = span / size
    a = math.radians(hd)
    fx, fy = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))     # up = road direction, right = +90 deg
    img = np.zeros((size, size, 3))
    for j in range(size):
        for i in range(size):
            pass
    ii, jj = np.meshgrid(np.arange(size) - size / 2, size / 2 - np.arange(size))
    wx = x + (ii * fy[0] + jj * fx[0]) * s
    wy = y + (ii * fy[1] + jj * fx[1]) * s
    lat = O[0] + wy / 110574
    lon = O[1] + wx / (110574 * C)
    n = 2 ** Z
    PX = (lon + 180) / 360 * n * 256
    PY = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n * 256
    tx = (PX // 256).astype(int)
    ty = (PY // 256).astype(int)
    for (u, v) in set(zip(tx.ravel().tolist(), ty.ravel().tolist())):
        m = (tx == u) & (ty == v)
        t = tile(u, v)
        img[m] = t[np.clip((PY[m] - v * 256).astype(int), 0, 255), np.clip((PX[m] - u * 256).astype(int), 0, 255)]
    for k in range(-20, 21):                                        # ruler across (1 m ticks, 5 m bars, centre red)
        c = int(size / 2 + k / s)
        col = (1, 0, 0) if k == 0 else ((1, 1, 0) if k % 5 == 0 else (0, 1, 1))
        h = 22 if k % 5 == 0 else 10
        img[size // 2 - h:size // 2 + h, max(0, c - 1):c + 2] = col
    return img


def main():
    os.makedirs(os.path.join(OUT, "tiles"), exist_ok=True)
    pl = route()
    pts, L = sample(pl)
    print("ROUTE", round(L), "m", len(pts), "samples")
    json.dump({"polyline": pl, "samples": [{"k": k, "x": round(p[0], 1), "y": round(p[1], 1), "heading": round(p[2], 1), "s": p[3]}
                                           for k, p in enumerate(pts)]}, open(os.path.join(OUT, "route.json"), "w"), indent=1)
    for sh in range(0, len(pts), 8):
        tiles = [crop(*pts[k][:3]) for k in range(sh, min(sh + 8, len(pts)))]
        while len(tiles) < 8:
            tiles.append(np.ones_like(tiles[0]))
        for t, k in zip(tiles, range(sh, sh + 8)):                 # sample number bar on top
            t[:14, :14 + 6 * (k % 10)] = (1, 1, 1)
        rows = [np.hstack(tiles[0:4]), np.hstack(tiles[4:8])]
        sheet = np.vstack(rows)
        im = bpy.data.images.new("s", sheet.shape[1], sheet.shape[0])
        im.pixels[:] = np.concatenate([sheet[::-1], np.ones(sheet.shape[:2] + (1,))], 2).ravel()
        im.filepath_raw = os.path.join(OUT, f"sheet_{sh // 8:02d}.jpg")
        im.file_format = "JPEG"
        im.save()
        print("SHEET", sh // 8, flush=True)


main()
