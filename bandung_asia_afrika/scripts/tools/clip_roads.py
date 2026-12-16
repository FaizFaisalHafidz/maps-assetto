"""
clip_roads.py — Clip a road GeoJSON to the terrain area (minus a margin) so roads do not run
off the terrain. Each LineString keeps its longest piece inside the box.

    blender --background --factory-startup --python scripts/tools/clip_roads.py -- <in.geojson> <out.geojson> [margin_m]
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from coordinate import GeoReference  # noqa: E402


def clip_polyline(pts, box):
    x0, y0, x1, y1 = box
    inside = lambda p: x0 <= p[0] <= x1 and y0 <= p[1] <= y1
    pieces, cur = [], []
    for i, p in enumerate(pts):
        if inside(p):
            if not cur and i > 0:                               # entering: boundary point
                cur.append(_cut(pts[i - 1], p, box))
            cur.append(p)
        elif cur:                                               # leaving
            cur.append(_cut(cur[-1], p, box))
            pieces.append(cur)
            cur = []
    if cur:
        pieces.append(cur)
    length = lambda c: sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(c, c[1:]))
    return max(pieces, key=length) if pieces else []


def _cut(a, b, box):
    """Point where segment a(in) -> b(out) (or reverse) crosses the box."""
    x0, y0, x1, y1 = box
    best = 1.0
    for k, lo, hi in ((0, x0, x1), (1, y0, y1)):
        d = b[k] - a[k]
        for lim in (lo, hi):
            if abs(d) > 1e-9:
                t = (lim - a[k]) / d
                if 0.0 <= t <= 1.0:
                    q = [a[j] + (b[j] - a[j]) * t for j in range(len(a))]
                    if x0 - 1e-6 <= q[0] <= x1 + 1e-6 and y0 - 1e-6 <= q[1] <= y1 + 1e-6:
                        best = min(best, t) if (a[0] - x0) * (x1 - a[0]) >= 0 and (a[1] - y0) * (y1 - a[1]) >= 0 else best
    t = best
    return [a[j] + (b[j] - a[j]) * t for j in range(len(a))]


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    src, dst = args[0], args[1]
    margin = float(args[2]) if len(args) > 2 else 20.0
    project = json.load(open(os.path.join(ROOT, "data", "project.json"), encoding="utf-8"))
    o = project["origin"]
    g = GeoReference(o["lat"], o["lon"], o.get("ele", 0.0))
    s, w, n, e = project["terrain"]["aoi_south_west_north_east"]
    xa, ya, _ = g.to_local(s, w)
    xb, yb, _ = g.to_local(n, e)
    box = (min(xa, xb) + margin, min(ya, yb) + margin, max(xa, xb) - margin, max(ya, yb) - margin)
    data = json.load(open(os.path.join(ROOT, src), encoding="utf-8"))
    kept = []
    for f in data["features"]:
        coords = f["geometry"]["coordinates"]
        pts = [list(g.to_local(c[1], c[0])[:2]) + list(c[2:]) for c in coords]
        piece = clip_polyline(pts, box)
        if len(piece) < 2:
            print(f"CLIP drop {f['properties'].get('id')} (outside)")
            continue
        out = []
        for p in piece:
            lat, lon, _ = g.to_wgs84(p[0], p[1])
            out.append([round(lon, 8), round(lat, 8)] + list(p[2:]))
        if len(out) != len(coords):
            f["properties"]["clipped_to_terrain_area"] = True
        f["geometry"]["coordinates"] = out
        kept.append(f)
    data["features"] = kept
    data["description"] = data.get("description", "") + " Clipped to the terrain area minus %.0f m." % margin
    json.dump(data, open(os.path.join(ROOT, dst), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"CLIP kept {len(kept)} feature(s) -> {dst}")


main()
