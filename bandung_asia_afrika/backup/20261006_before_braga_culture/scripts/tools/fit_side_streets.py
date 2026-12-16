"""
fit_side_streets.py — Fit carriageway width, sidewalks and a centerline shift for side streets so they
sit between the OSM building footprints instead of cutting through them.

For every road of the given GeoJSON, rays are cast left and right from the centerline every 2 m; the
distance to the first building wall is collected per side. A low percentile of those distances is the
usable half-space per side. The carriageway keeps its default width when it fits, sidewalks get what is
left (max 3 m), and the centerline is shifted to the middle of the street canyon.
Result: entries in data/roads/road_overrides.json marked "FITTED (OSM building footprints)" - an
ESTIMATE, not a measurement. Existing entries without "fitted": true are never touched.

    blender --background --factory-startup --python scripts/tools/fit_side_streets.py -- <roads.geojson>
"""

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from coordinate import GeoReference  # noqa: E402

STEP_M = 2.0
RAY_M = 18.0
END_SKIP_M = 10.0          # junction areas: corner buildings are not the street wall
PERCENTILE = 0.15
CURB_M = 0.15
MIN_SIDEWALK_M = 1.2
MAX_SIDEWALK_M = 2.5        # old-town Bandung sidewalks are narrow; the carriageway gets the space first
MIN_WIDTH_M = 4.5
LANE_M = 3.5
MAJOR = ("primary", "secondary", "tertiary")


def width_default(p, lane_w=LANE_M, fallback=6.5):
    """Wanted carriageway: 3.5 m lanes + 1.5 m for kerb-side parking / shoulder on major streets
    (user 2026-10-02: Braga / ABC looked too narrow at 6 m)."""
    extra = 1.5 if p.get("highway") in MAJOR else 0.5
    try:
        return max(5.5, int(p.get("lanes")) * lane_w + extra)
    except (TypeError, ValueError):
        return fallback + (1.0 if p.get("highway") in MAJOR else 0.0)


def ray_hit(o, d, segs):
    best = None
    for (ax, ay), (bx, by) in segs:
        ex, ey = bx - ax, by - ay
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-9:
            continue
        t = ((ax - o[0]) * ey - (ay - o[1]) * ex) / den
        u = ((ax - o[0]) * d[1] - (ay - o[1]) * d[0]) / den
        if 0.0 <= u <= 1.0 and 0.0 <= t <= RAY_M and (best is None or t < best):
            best = t
    return best


def inside(pt, ring):
    x, y = pt
    c = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


def pct(vals, q):
    v = sorted(vals)
    return v[min(len(v) - 1, int(q * len(v)))] if v else None


def main():
    src = sys.argv[sys.argv.index("--") + 1]
    project = json.load(open(os.path.join(ROOT, "data", "project.json"), encoding="utf-8"))
    o = project["origin"]
    g = GeoReference(o["lat"], o["lon"], o.get("ele", 0.0))
    loc = lambda c: tuple(g.to_local(c[1], c[0])[:2])

    rings = []
    bdata = json.load(open(os.path.join(ROOT, "data", "buildings", "asia_afrika_buildings_osm.geojson"), encoding="utf-8"))
    for f in bdata["features"]:
        if f["geometry"]["type"] != "Polygon":
            continue
        ring = [loc(c) for c in f["geometry"]["coordinates"][0]]
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        rings.append((ring, (min(xs), min(ys), max(xs), max(ys))))

    ov_path = os.path.join(ROOT, "data", "roads", "road_overrides.json")
    ov = json.load(open(ov_path, encoding="utf-8"))
    roads = json.load(open(os.path.join(ROOT, src), encoding="utf-8"))
    for f in roads["features"]:
        p = f["properties"]
        rid = p["id"]
        if rid in ov["roads"] and not ov["roads"][rid].get("fitted"):
            print(f"FIT {rid}: has a manual override, kept")
            continue
        pts = [loc(c) for c in f["geometry"]["coordinates"]]
        total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        dist = {"L": [], "R": []}
        s0 = 0.0
        for a, b in zip(pts, pts[1:]):
            seg = math.dist(a, b)
            if seg < 1e-6:
                continue
            tx, ty = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
            nl = (-ty, tx)                                       # left normal
            s = math.ceil(s0 / STEP_M) * STEP_M
            while s <= s0 + seg:
                if END_SKIP_M <= s <= total - END_SKIP_M:
                    q = (a[0] + tx * (s - s0), a[1] + ty * (s - s0))
                    near = [r for r, bb in rings if bb[0] - RAY_M <= q[0] <= bb[2] + RAY_M
                            and bb[1] - RAY_M <= q[1] <= bb[3] + RAY_M]
                    if not any(inside(q, r) for r in near):
                        segs = [e for r in near for e in zip(r, r[1:])]
                        for side, d in (("L", nl), ("R", (-nl[0], -nl[1]))):
                            h = ray_hit(q, d, segs)
                            if h is not None:
                                dist[side].append(h)
                s += STEP_M
            s0 += seg
        dl, dr = pct(dist["L"], PERCENTILE), pct(dist["R"], PERCENTILE)
        if dl is None and dr is None:
            print(f"FIT {rid} {p.get('name')}: no building walls found, defaults kept")
            continue
        dl = dl if dl is not None else (dr if dr is not None else 8.0)
        dr = dr if dr is not None else dl
        avail = dl + dr
        w0 = width_default(p)
        w = min(w0, max(MIN_WIDTH_M, avail - 2 * (MIN_SIDEWALK_M + CURB_M)))
        side_w = max(0.0, min(MAX_SIDEWALK_M, (avail - w) / 2 - CURB_M))
        if side_w < 0.8:
            side_w = 0.0
        w = min(w0, avail - 2 * (side_w + CURB_M)) if side_w else min(w0, avail)
        shift = round((dl - dr) / 2, 2)                          # + = left
        entry = {
            "_name": p.get("name"),
            "fitted": True,
            "width_m": round(max(w, 3.0), 2),
            "width_note": "FITTED between OSM building footprints (street canyon %.1f m = left %.1f + right %.1f, "
                          "%d%% percentile of %d/%d rays) - ESTIMATED, REQUIRES_REFERENCE" % (
                              avail, dl, dr, PERCENTILE * 100, len(dist["L"]), len(dist["R"])),
            "sidewalk_left_m": round(side_w, 2),
            "sidewalk_right_m": round(side_w, 2),
            "centerline_offset_m": [[0.0, shift]] if abs(shift) > 0.3 else [],
            "status": "ESTIMATED",
        }
        ov["roads"][rid] = entry
        print(f"FIT {rid} {p.get('name')}: canyon {avail:.1f} (L {dl:.1f} R {dr:.1f}) -> width {entry['width_m']} "
              f"sidewalks {side_w:.2f} shift {shift:+.2f}")
    json.dump(ov, open(ov_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)


main()
