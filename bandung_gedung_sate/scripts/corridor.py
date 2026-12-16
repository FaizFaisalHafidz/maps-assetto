"""
corridor.py: Jl. Diponegoro as ONE continuous road corridor (user 2026-10-09: no patched road pieces, no broken
sidewalks - 'nyambung kayak Braga'). Replaces the per-OSM-way roads / junction fillets / joint discs of the blockout.

Cross section (south -> north), swept every 1 m along x:
    walk S | kerb | carriageway S | (median kerb | grass | median kerb) | carriageway N | kerb | walk N
  x < 58     one two-way carriageway, 14 m, centred on the OSM line
  58..82     carriageway edges blend to the split layout
  x > 82     two one-way carriageways (7.6 m each, two lanes) around a raised grass median (grows 0 -> 2.5 m by x 95,
             opened where a side street crosses it)
Sidewalks and kerbs run unbroken, except at side-street mouths, which get curved kerb corners (Bezier fillets) that
continue into the side-street stub (road + 2.5 m walks, 30 m long, closed by water barriers in the track).
Driveways (public lots, user: McD / shops / mosque) keep the sidewalk continuous: dropped kerb + walk ramp.
Heights: sampled from the blockout roads before they are removed (DEM profile, smoothed).
All numbers ESTIMATED from the R2 survey; the knobs are the constants below.
"""
import json
import math
import os

X0, X1, STEP = -255.0, 905.0, 1.0
TWO_WAY_W, CW_W, MEDIAN_W, WALK_W, KERB_H = 14.0, 7.6, 2.5, 3.6, 0.15
SPLIT_A, SPLIT_B, NOSE = 58.0, 82.0, 95.0
STUB_L, STUB_WALK, R_CORNER = 30.0, 2.5, 4.5
STUB_OVERRIDES = {"Jalan Supratman": {"len": 70.0, "open": (-1, 18.0, 60.0)}}   # Alfamart lot opens the east walk
O = (-6.9024715, 107.6187018)
KX, KY = 111320 * math.cos(math.radians(O[0])), 110574.0


def lonlat_to_local(c):
    return ((c[0] - O[1]) * KX, (c[1] - O[0]) * KY)


def interp_line(pts, x):
    pts = sorted(pts)
    if x <= pts[0][0]:
        (a, ya), (b, yb) = pts[0], pts[1]
    elif x >= pts[-1][0]:
        (a, ya), (b, yb) = pts[-2], pts[-1]
    else:
        for (a, ya), (b, yb) in zip(pts, pts[1:]):
            if a <= x <= b:
                break
    return ya + (yb - ya) * (x - a) / ((b - a) or 1e-6)


class Corridor:
    def __init__(self, root):
        G = json.load(open(os.path.join(root, "data", "roads", "diponegoro_osm.geojson"), encoding="utf-8"))
        ways = {f["properties"]["id"]: [lonlat_to_local(c) for c in f["geometry"]["coordinates"]] for f in G["features"]}
        self.two = sorted(p for k in ("OSM_320423244", "OSM_1537034993", "OSM_318052006") for p in ways[k])
        self.north = sorted(ways["OSM_1218970842"])
        self.south = sorted(ways["OSM_154007027"])
        S = json.load(open(os.path.join(root, "data", "roads", "side_streets_osm.geojson"), encoding="utf-8"))
        self.side_streets = [(f["properties"].get("name", "?"), [lonlat_to_local(c) for c in f["geometry"]["coordinates"]])
                             for f in S["features"]]

    # ---- plan
    def centre(self, x):
        if x <= SPLIT_A:
            return interp_line(self.two, x)
        split = (interp_line(self.north, x) + interp_line(self.south, x)) / 2
        if x >= SPLIT_B:
            return split
        t = (x - SPLIT_A) / (SPLIT_B - SPLIT_A)
        return interp_line(self.two, SPLIT_A) * (1 - t) + split * t

    def median(self, x):
        """Median width at x (0 = none)."""
        if x < SPLIT_B:
            return 0.0
        w = MEDIAN_W * min(1.0, (x - SPLIT_B) / (NOSE - SPLIT_B))
        for a, b in self.median_open:
            if a <= x <= b:
                return 0.0
        return w

    def half(self, x):
        """Half width kerb to kerb."""
        split_h = CW_W + MEDIAN_W / 2
        if x <= SPLIT_A:
            return TWO_WAY_W / 2
        if x >= SPLIT_B:
            return split_h
        t = (x - SPLIT_A) / (SPLIT_B - SPLIT_A)
        return TWO_WAY_W / 2 * (1 - t) + split_h * t

    def kerb_s(self, x):
        return self.centre(x) - self.half(x)

    def kerb_n(self, x):
        return self.centre(x) + self.half(x)

    # ---- side streets: where they cross the kerb lines
    def mouths(self):
        raw, self.median_open = [], [(826.0, 882.0)]                # the Pusdai / Supratman junction box
        for name, pts in self.side_streets:
            crossed = []
            for side, kf in ((-1, self.kerb_s), (1, self.kerb_n)):
                for p, q in zip(pts, pts[1:]):
                    fp, fq = p[1] - kf(p[0]), q[1] - kf(q[0])
                    if fp * fq < 0 and X0 + 10 < p[0] < X1 - 10:
                        a, b = p, q
                        for _ in range(40):
                            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                            if (m[1] - kf(m[0])) * fp > 0:
                                a = m
                            else:
                                b = m
                        k = ((a[0] + b[0]) / 2, kf((a[0] + b[0]) / 2))
                        d = (q[0] - p[0], q[1] - p[1])
                        L = math.hypot(*d)
                        d = (d[0] / L, d[1] / L)
                        if d[1] * side < 0:
                            d = (-d[0], -d[1])
                        raw.append({"name": name, "side": side, "k": k, "d": d})
                        crossed.append(side)
            inner = [p for p in pts if self.kerb_s(p[0]) < p[1] < self.kerb_n(p[0])]
            if len(set(crossed)) == 2 or any((p[1] - self.centre(p[0])) * (-crossed[0] if crossed else 0) > 0 for p in inner):
                xs = [p[0] for p in inner] + [m["k"][0] for m in raw[-len(crossed):]] if crossed else [p[0] for p in inner]
                if xs:
                    self.median_open.append((min(xs) - 7.0, max(xs) + 7.0))
        merged = []                                                  # one mouth for parallel one-way pairs
        for m in sorted(raw, key=lambda m: (m["side"], m["k"][0])):
            if merged and merged[-1]["side"] == m["side"] and abs(merged[-1]["k"][0] - m["k"][0]) < 16.0:
                g = merged[-1]
                g["xs"].append(m["k"][0])
                g["ds"].append(m["d"])
            else:
                merged.append({"side": m["side"], "name": m["name"], "xs": [m["k"][0]], "ds": [m["d"]], "k": m["k"]})
        out = []
        for g in merged:
            xk = sum(g["xs"]) / len(g["xs"])
            dx = sum(d[0] for d in g["ds"]) / len(g["ds"])
            dy = sum(d[1] for d in g["ds"]) / len(g["ds"])
            L = math.hypot(dx, dy)
            w = 8.0 + (max(g["xs"]) - min(g["xs"]))
            kf = self.kerb_s if g["side"] < 0 else self.kerb_n
            out.append({"name": g["name"], "side": g["side"], "x": xk, "y": kf(xk), "d": (dx / L, dy / L), "w": w})
        self.mouth_list = out
        return out


# ------------------------------------------------------------------------------------------------- geometry helpers
class Geo:
    def __init__(self):
        self.verts, self.faces, self.uvs, self.mats, self.slot_names = [], [], [], [], []

    def S(self, name):
        if name not in self.slot_names:
            self.slot_names.append(name)
        return self.slot_names.index(name)

    def quad(self, a, b, c, d, slot, uv=None, up=True):
        b0 = len(self.verts)
        self.verts += [a, b, c, d]
        self.uvs += uv or [(p[0] / 3.0, p[1] / 3.0) for p in (a, b, c, d)]
        self.faces.append((b0, b0 + 1, b0 + 2, b0 + 3) if up else (b0 + 3, b0 + 2, b0 + 1, b0))
        self.mats.append(self.S(slot))

    def fan(self, centre, ring, slot, up=True):
        for p, q in zip(ring, ring[1:]):
            b0 = len(self.verts)
            self.verts += [centre, p, q]
            self.uvs += [(v[0] / 3.0, v[1] / 3.0) for v in (centre, p, q)]
            self.faces.append((b0, b0 + 1, b0 + 2) if up else (b0, b0 + 2, b0 + 1))
            self.mats.append(self.S(slot))

    def dict(self):
        return {"verts": self.verts, "faces": self.faces, "uvs": self.uvs, "material_indices": self.mats}


def kerb_wall(G, p, q, z_low_p, z_low_q, h, slot="curb_painted", outward=None, along0=0.0):
    """Vertical kerb face p -> q from road level up by h (+ 15 cm kerb top strip outward)."""
    L = math.dist(p[:2], q[:2])
    uv = [(0.0, along0), (0.0, along0 + L), (1.0, along0 + L), (1.0, along0)]
    a, b = (p[0], p[1], z_low_p), (q[0], q[1], z_low_q)
    c, d = (q[0], q[1], z_low_q + h), (p[0], p[1], z_low_p + h)
    G.quad(a, b, c, d, slot, uv=uv)
    G.quad(d, c, b, a, slot, uv=uv)                                 # both sides (kerbs face both ways at medians)
    return along0 + L


def bezier(a, c, b, n=8):
    return [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])
            for t in (k / n for k in range(n + 1))]


# ------------------------------------------------------------------------------------------------- build
def build(root, zf_road, driveways):
    """zf_road(x, y) -> old road / ground z. driveways: [(x0, x1, side)]. Returns dict of geometry dicts:
    ROAD_DIPONEGORO, SIDEWALK_DIPONEGORO, CURB_DIPONEGORO, MEDIAN_DIPONEGORO and the Corridor (for queries)."""
    C = Corridor(root)
    C.median_open = []
    mouths = C.mouths()
    xs = [X0 + k * STEP for k in range(int((X1 - X0) / STEP) + 1)]
    # smoothed road z along the corridor (old carriageway surfaces)
    zr_raw = []
    for x in xs:
        if x >= SPLIT_B:
            zr_raw.append((zf_road(x, interp_line(C.north, x)) + zf_road(x, interp_line(C.south, x))) / 2)
        else:
            zr_raw.append(zf_road(x, C.centre(x)))
    zr = []
    for i in range(len(xs)):
        win = zr_raw[max(0, i - 6):i + 7]
        zr.append(sum(win) / len(win))
    zf = lambda x: zr[min(len(xs) - 1, max(0, int(round((x - X0) / STEP))))]

    road, walk, kerb, med = Geo(), Geo(), Geo(), Geo()

    for m in mouths:                                                      # corner geometry first: the walk gap = A..A
        side, d, w = m["side"], m["d"], m["w"]
        n_ = (d[1], -d[0])
        kf = C.kerb_s if side < 0 else C.kerb_n
        K = (m["x"], m["y"])
        m["corners"] = []
        for sgn in (-1, 1):
            off = (n_[0] * sgn * w / 2, n_[1] * sgn * w / 2)
            t = 0.0
            for _ in range(30):
                px, py = K[0] + off[0] + d[0] * t, K[1] + off[1] + d[1] * t
                t -= (py - kf(px)) / (d[1] if abs(d[1]) > 0.2 else 0.2)
            Q = (K[0] + off[0] + d[0] * t, kf(K[0] + off[0] + d[0] * t))
            e = 1.0 if (Q[0] - K[0]) > 0 else -1.0
            A = (Q[0] + e * R_CORNER, kf(Q[0] + e * R_CORNER))
            B = (Q[0] + d[0] * R_CORNER, Q[1] + d[1] * R_CORNER)
            m["corners"].append((sgn, A, Q, B))
        m["xa"] = min(c[1][0] for c in m["corners"])
        m["xb"] = max(c[1][0] for c in m["corners"])

    def in_mouth(x, side):
        return any(m["side"] == side and m["xa"] <= x <= m["xb"] for m in mouths)

    def drive_at(x, side):
        return any(a <= x <= b and s == side for a, b, s in driveways)

    along = {"s": 0.0, "n": 0.0, "m0": 0.0, "m1": 0.0}
    for x, xn in zip(xs, xs[1:]):
        za, zb = zf(x), zf(xn)
        ksa, ksb, kna, knb = C.kerb_s(x), C.kerb_s(xn), C.kerb_n(x), C.kerb_n(xn)
        ca, cb = C.centre(x), C.centre(xn)
        ma, mb = C.median(x), C.median(xn)
        if ma > 0.05 and mb > 0.05:                                       # carriageways + raised median
            m0a, m0b, m1a, m1b = ca - ma / 2, cb - mb / 2, ca + ma / 2, cb + mb / 2
            road.quad((x, ksa, za), (xn, ksb, zb), (xn, m0b, zb), (x, m0a, za), "asphalt")
            road.quad((x, m1a, za), (xn, m1b, zb), (xn, knb, zb), (x, kna, za), "asphalt")
            med.quad((x, m0a, za + KERB_H), (xn, m0b, zb + KERB_H), (xn, m1b, zb + KERB_H), (x, m1a, za + KERB_H), "turf_green")
            along["m0"] = kerb_wall(kerb, (x, m0a), (xn, m0b), za, zb, KERB_H, along0=along["m0"])
            along["m1"] = kerb_wall(kerb, (x, m1a), (xn, m1b), za, zb, KERB_H, along0=along["m1"])
        else:
            road.quad((x, ksa, za), (xn, ksb, zb), (xn, knb, zb), (x, kna, za), "asphalt")
            if ma > 0.05 or mb > 0.05:                                    # median nose end cap
                pass
        for side, ka, kb, key in ((-1, ksa, ksb, "s"), (1, kna, knb, "n")):
            xm = (x + xn) / 2
            if in_mouth(xm, side):
                continue
            ba, bb = ka + side * WALK_W, kb + side * WALK_W
            drv = drive_at(xm, side)
            hk = 0.02 if drv else KERB_H                                  # dropped kerb at driveways
            walk.quad((x, ka, za + hk), (xn, kb, zb + hk), (xn, bb, zb + KERB_H), (x, ba, za + KERB_H), "sidewalk_andesite",
                      up=side > 0)
            along[key] = kerb_wall(kerb, (x, ka), (xn, kb), za, zb, hk, along0=along[key])
            walk.quad((x, ba, za + KERB_H), (xn, bb, zb + KERB_H), (xn, bb, zb - 0.6), (x, ba, za - 0.6), "concrete",
                      up=side < 0)                                         # back skirt
    # median nose caps (where the median starts / stops)
    prev = 0.0
    for x in xs:
        m = C.median(x)
        if (prev < 0.05) != (m < 0.05):
            mm = max(m, prev)
            c = C.centre(x)
            kerb_wall(kerb, (x, c - mm / 2), (x, c + mm / 2), zf(x), zf(x), KERB_H)
            med.quad((x - 0.3, c - mm / 2, zf(x) + KERB_H), (x + 0.3, c - mm / 2, zf(x) + KERB_H),
                     (x + 0.3, c + mm / 2, zf(x) + KERB_H), (x - 0.3, c + mm / 2, zf(x) + KERB_H), "turf_green")
        prev = m
    # mouths: curved kerb corners, mouth road, stub road + walks
    stubs = []
    for m in mouths:
        side, d, w = m["side"], m["d"], m["w"]
        n_ = (d[1], -d[0])                                                 # perpendicular to the stub
        kf = C.kerb_s if side < 0 else C.kerb_n
        K = (m["x"], m["y"])
        zk = zf(m["x"])
        edge_pts = []
        for sgn, A, Q, B in m["corners"]:
            arc = bezier(A, Q, B, 10)
            edge_pts.append((A, Q, B, arc, 0))
            # kerb along the arc
            al = 0.0
            for p, q in zip(arc, arc[1:]):
                al = kerb_wall(kerb, p, q, zk, zk, KERB_H, along0=al)
            # corner sidewalk: fan from the outer corner (main walk back x stub walk back)
            A_back = (A[0], A[1] + side * WALK_W)
            sw = (n_[0] * sgn * STUB_WALK, n_[1] * sgn * STUB_WALK)
            B_back = (B[0] + sw[0], B[1] + sw[1])
            P = (B_back[0] - d[0] * (abs(B_back[1] - A_back[1]) / max(abs(d[1]), 0.3)), A_back[1])
            ring = [A_back] + list(arc) + [B_back]
            walk.fan((P[0], P[1], zk + KERB_H), [(p[0], p[1], zk + KERB_H) for p in ring], "sidewalk_andesite", up=(sgn * side > 0))
            walk.fan((P[0], P[1], zk + KERB_H), [(p[0], p[1], zk + KERB_H) for p in ring], "sidewalk_andesite", up=(sgn * side < 0))
        (AL, QL, BL, arcL, _), (AR, QR, BR, arcR, _) = edge_pts
        poly = list(arcL) + list(reversed(arcR))                            # mouth road between the arcs
        cen = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        ring = [(p[0], p[1], zk) for p in poly] + [(poly[0][0], poly[0][1], zk)]
        road.fan((cen[0], cen[1], zk), ring, "asphalt", up=True)
        road.fan((cen[0], cen[1], zk), ring, "asphalt", up=False)
        # stub road + walks
        zprev = zk
        ov = STUB_OVERRIDES.get(m["name"], {})
        segs = int(ov.get("len", STUB_L) / 2)
        m["stub_len"] = ov.get("len", STUB_L)
        for k in range(segs):
            t0, t1 = k * 2.0, (k + 1) * 2.0
            c0 = (K[0] + d[0] * (R_CORNER + t0), K[1] + d[1] * (R_CORNER + t0))
            c1 = (K[0] + d[0] * (R_CORNER + t1), K[1] + d[1] * (R_CORNER + t1))
            zt = zf_road(c1[0], c1[1])
            blend = min(1.0, t1 / 8.0)
            z1 = zk * (1 - blend) + zt * blend
            z0 = zprev
            hw = w / 2
            L0, R0 = (c0[0] - n_[0] * hw, c0[1] - n_[1] * hw), (c0[0] + n_[0] * hw, c0[1] + n_[1] * hw)
            L1, R1 = (c1[0] - n_[0] * hw, c1[1] - n_[1] * hw), (c1[0] + n_[0] * hw, c1[1] + n_[1] * hw)
            road.quad((L0[0], L0[1], z0), (R0[0], R0[1], z0), (R1[0], R1[1], z1), (L1[0], L1[1], z1), "asphalt", up=True)
            road.quad((L0[0], L0[1], z0), (R0[0], R0[1], z0), (R1[0], R1[1], z1), (L1[0], L1[1], z1), "asphalt", up=False)
            for sgn, E0, E1 in ((-1, L0, L1), (1, R0, R1)):
                op = ov.get("open")
                if op and op[0] == sgn and op[1] <= t0 and t1 <= op[2]:
                    continue
                o0 = (E0[0] + n_[0] * sgn * STUB_WALK, E0[1] + n_[1] * sgn * STUB_WALK)
                o1 = (E1[0] + n_[0] * sgn * STUB_WALK, E1[1] + n_[1] * sgn * STUB_WALK)
                for up in (True, False):
                    walk.quad((E0[0], E0[1], z0 + KERB_H), (E1[0], E1[1], z1 + KERB_H), (o1[0], o1[1], z1 + KERB_H),
                              (o0[0], o0[1], z0 + KERB_H), "sidewalk_andesite", up=up)
                kerb_wall(kerb, E0, E1, z0, z1, KERB_H, along0=t0)
            zprev = z1
        stubs.append({"name": m["name"], "end": (K[0] + d[0] * (R_CORNER + STUB_L), K[1] + d[1] * (R_CORNER + STUB_L))})
    return {"ROAD_DIPONEGORO": road, "SIDEWALK_DIPONEGORO": walk, "CURB_DIPONEGORO": kerb, "MEDIAN_DIPONEGORO": med,
            "corridor": C, "zf": zf, "mouths": mouths}


# ------------------------------------------------------------------------------------------------- Pass B road dressing
def details(R, seed=7):
    """Small things that make the street read as real at camera distance: round manhole covers in the lanes, kerb-side
    drain grates, darker asphalt repair patches (raised 3 mm), oil / dirt stains (alpha decals from the grime atlas),
    dirt along the kerbs. Returns {object name: Geo}."""
    import random
    rnd = random.Random(seed)
    C, zf = R["corridor"], R["zf"]
    plates, patch, stain = Geo(), Geo(), Geo()
    xs = [X0 + 6 + k * 1.0 for k in range(int(X1 - X0 - 12))]

    def disc(G, x, y, z, r, slot, n=16):
        ring = [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n), z) for k in range(n + 1)]
        G.fan((x, y, z), ring, slot)

    def decal(G, x, y, z, w, h, row, ang):
        c, s_ = math.cos(ang), math.sin(ang)
        pts = [(x + c * a - s_ * b, y + s_ * a + c * b, z) for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        off = rnd.random() * 30.0
        v0, v1 = row * 0.25 + 0.004, (row + 1) * 0.25 - 0.004
        G.quad(*pts, "grime_decals", uv=[(off, v0), (off + w, v0), (off + w, v1), (off, v1)])

    for x in xs[::37]:                                                      # manholes, one per ~37 m, inside a lane
        ks, kn, m = C.kerb_s(x), C.kerb_n(x), C.median(x)
        lanes = [(ks + 1.8, ks + 3.5)] + ([(kn - 3.5, kn - 1.8)] if m > 0.05 else [(C.centre(x) + 1.5, kn - 2.0)])
        a, b = rnd.choice(lanes)
        y = rnd.uniform(a, b)
        z = zf(x) + 0.004
        disc(plates, x, y, z, 0.42, "metal_dark")
        disc(plates, x, y, z + 0.002, 0.34, "utility_rust_heavy", n=12)
    for x in xs[::23]:                                                      # kerb drains both sides
        for side in (-1, 1):
            if (side < 0 and x % 46 < 23) or (side > 0 and x % 46 >= 23):
                continue
            k = C.kerb_s(x) if side < 0 else C.kerb_n(x)
            y0 = k - side * 0.05
            z = zf(x) + 0.003
            plates.quad((x - 0.5, y0, z), (x + 0.5, y0, z), (x + 0.5, y0 - side * 0.45, z), (x - 0.5, y0 - side * 0.45, z),
                        "metal_dark", up=side < 0)
            for j in range(6):                                              # grate slots
                xx = x - 0.4 + j * 0.16
                plates.quad((xx, y0 - side * 0.06, z + 0.002), (xx + 0.05, y0 - side * 0.06, z + 0.002),
                            (xx + 0.05, y0 - side * 0.39, z + 0.002), (xx, y0 - side * 0.39, z + 0.002), "cafe_interior_dark", up=side < 0)
    for x in xs[::17]:                                                      # repair patches
        if rnd.random() < 0.55:
            ks, kn = C.kerb_s(x), C.kerb_n(x)
            y = rnd.uniform(ks + 0.8, kn - 0.8)
            if C.median(x) > 0.05 and abs(y - C.centre(x)) < C.median(x) / 2 + 0.4:
                continue
            w, h = rnd.uniform(1.2, 3.5), rnd.uniform(0.8, 2.2)
            z = zf(x) + 0.003
            patch.quad((x - w / 2, y - h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z), (x - w / 2, y + h / 2, z), "asphalt_patch")
    for x in xs[::5]:                                                       # stains: oil in the lanes, dirt by the kerbs
        ks, kn = C.kerb_s(x), C.kerb_n(x)
        z = zf(x) + 0.006
        if rnd.random() < 0.45:
            y = rnd.uniform(ks + 1.0, kn - 1.0)
            if not (C.median(x) > 0.05 and abs(y - C.centre(x)) < C.median(x) / 2 + 0.3):
                decal(stain, x, y, z, rnd.uniform(0.8, 2.0), rnd.uniform(0.6, 1.4), 3, rnd.uniform(0, 3.14))
        for side in (-1, 1):
            k = ks if side < 0 else kn
            decal(stain, x + 2.5, k - side * 0.35, z, 5.2, 0.6, 0, 0.0)          # gutter dirt band
            decal(stain, x + 2.5, k + side * (WALK_W - 0.4), z + KERB_H, 5.2, 0.7, 0, 0.0)   # walk dirt at the back
    return {"ROAD_DETAIL_PLATES": plates, "ROAD_DETAIL_PATCHES": patch, "DECAL_ROAD_STAINS": stain}
