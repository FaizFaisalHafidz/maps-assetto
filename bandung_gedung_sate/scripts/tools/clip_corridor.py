"""
clip_corridor.py: keep only the stubs of side streets near the route: every LineString is cut to the band
|y - road_y(x)| <= HALF (local metres, origin Gedung Sate) and X0 <= x <= X1; the longest piece that touches the
route is kept, pieces shorter than 8 m are dropped.

    python scripts/tools/clip_corridor.py in.geojson out.geojson [HALF=60]
"""
import json
import math
import sys

O = (-6.9024715, 107.6187018)
KX, KY = 111320 * math.cos(math.radians(O[0])), 110574.0
ROUTE = [(-380, 175), (-301, 122), (-195, 125), (0, 128), (72, 138), (300, 146), (550, 150), (860, 155), (960, 157)]
X0, X1 = -330.0, 940.0


def road_y(x):
    for (a, ya), (b, yb) in zip(ROUTE, ROUTE[1:]):
        if a <= x <= b:
            return ya + (yb - ya) * (x - a) / (b - a)
    return ROUTE[0][1] if x < ROUTE[0][0] else ROUTE[-1][1]


def inside(p, half):
    return X0 <= p[0] <= X1 and abs(p[1] - road_y(p[0])) <= half


def clip(pts, half):
    pieces, cur = [], []
    for i, p in enumerate(pts):
        if inside(p, half):
            if not cur and i > 0:                                   # entering: bisect the boundary
                cur.append(edge(pts[i - 1], p, half))
            cur.append(p)
        elif cur:
            cur.append(edge(p, pts[i - 1], half))
            pieces.append(cur)
            cur = []
    if cur:
        pieces.append(cur)
    length = lambda c: sum(math.dist(a, b) for a, b in zip(c, c[1:]))
    pieces = [c for c in pieces if length(c) >= 8.0]
    return max(pieces, key=length) if pieces else None


def edge(out, inn, half):
    a, b = out, inn                                                # out = outside point, inn = inside point
    for _ in range(30):
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        a, b = (a, m) if inside(m, half) else (m, b)
    return b


def main():
    src, dst = sys.argv[1], sys.argv[2]
    half = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    G = json.load(open(src, encoding="utf-8"))
    keep = []
    for f in G["features"]:
        pts = [((lo - O[1]) * KX, (la - O[0]) * KY) for lo, la in f["geometry"]["coordinates"]]
        c = clip(pts, half)
        if c:
            f["geometry"]["coordinates"] = [[O[1] + x / KX, O[0] + y / KY] for x, y in c]
            keep.append(f)
    G["features"] = keep
    json.dump(G, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"CLIP kept {len(keep)} feature(s): " + ", ".join(sorted({f['properties'].get('name', '?') for f in keep})))


if __name__ == "__main__":
    assert road_y(0) == 128 and road_y(72) == 138 and inside((0, 150), 60) and not inside((0, 300), 60)
    main()
