"""
braga_geo.py: small pure-Python mesh helpers for the bandung_braga_crossing slice
(geometry dicts {verts, faces, uvs, material_indices}, 2D polylines, bisection).
Used by build_braga_crossing.py, asset_kai_train.py and asset_rail_crossing.py.
"""

import math

def new_geo():
    return {"verts": [], "faces": [], "uvs": [], "material_indices": []}


def add(g, verts, faces, mat=0):
    b = len(g["verts"])
    g["verts"] += [tuple(v) for v in verts]
    g["uvs"] += [(v[0], v[1] + v[2]) for v in verts]
    g["faces"] += [tuple(i + b for i in f) for f in faces]
    g["material_indices"] += [mat] * len(faces)


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return lambda p: (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return lambda p: (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def shift(dx, dy, dz, f=None):
    return lambda p: (lambda q: (q[0] + dx, q[1] + dy, q[2] + dz))(f(p) if f else p)


def box(g, x0, x1, y0, y1, z0, z1, mat=0, xf=None):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    add(g, [xf(p) for p in v] if xf else v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)


def cylinder(g, cx, cy, z0, z1, r, seg=8, mat=0, xf=None, r_top=None):
    seg = max(seg, min(32, int(2 * math.pi * max(r, r_top or 0.0) / 0.06)))   # 2026-10-10: round, not faceted (6 cm arcs)
    rt = r if r_top is None else r_top
    v = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z0) for i in range(seg)]
    v += [(cx + rt * math.cos(2 * math.pi * i / seg), cy + rt * math.sin(2 * math.pi * i / seg), z1) for i in range(seg)]
    f = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)] + [tuple(range(seg, 2 * seg))]
    add(g, [xf(p) for p in v] if xf else v, f, mat)


def ellipsoid(g, c, rx, rz, rings=5, seg=8, mat=0):
    v, f = [], []
    for j in range(1, rings):
        t = math.pi * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            v.append((c[0] + rx * math.sin(t) * math.cos(a), c[1] + rx * math.sin(t) * math.sin(a), c[2] + rz * math.cos(t)))
    top, bot = len(v), len(v) + 1
    v += [(c[0], c[1], c[2] + rz), (c[0], c[1], c[2] - rz)]
    for j in range(rings - 2):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            f.append((a, a + seg, b + seg, b))
    for i in range(seg):
        f.append((top, i, (i + 1) % seg))
        last = (rings - 2) * seg
        f.append((bot, last + (i + 1) % seg, last + i))
    add(g, v, f, mat)


def signed_area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def prism(g, poly, z0, z1, mat=0):
    poly = poly if signed_area(poly) > 0 else poly[::-1]
    n = len(poly)
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    add(g, v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n, 2 * n))], mat)


def frustum(g, poly, z0, z1, scale_top, mat=0):
    poly = poly if signed_area(poly) > 0 else poly[::-1]
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    top = [(cx + (x - cx) * scale_top, cy + (y - cy) * scale_top) for x, y in poly]
    n = len(poly)
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in top]
    add(g, v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n, 2 * n)),
                                                                              tuple(range(n - 1, -1, -1))], mat)


def quad_facing(g, a, b, c, d, expect, mat=0):
    """Quad a-b-c-d, flipped if its normal points away from `expect`."""
    u = [b[i] - a[i] for i in range(3)]
    w = [d[i] - a[i] for i in range(3)]
    nrm = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    if sum(nrm[i] * expect[i] for i in range(3)) < 0:
        a, b, c, d = a, d, c, b
    add(g, [a, b, c, d], [(0, 1, 2, 3)], mat)


# ----------------------------------------------------------------------------- 2D polylines


class Line:
    def __init__(self, pts):
        self.p = [tuple(q) for q in pts]
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    @property
    def length(self):
        return self.s[-1]

    def _seg(self, s):
        s = min(max(s, 0.0), self.length)
        for i in range(len(self.s) - 1):
            if s <= self.s[i + 1] or i == len(self.s) - 2:
                return i, s

    def at(self, s):
        i, s = self._seg(s)
        L = self.s[i + 1] - self.s[i]
        t = 0.0 if L == 0 else (s - self.s[i]) / L
        a, b = self.p[i], self.p[i + 1]
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

    def tangent(self, s):
        i, _ = self._seg(s)
        a, b = self.p[i], self.p[i + 1]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        return ((b[0] - a[0]) / L, (b[1] - a[1]) / L)

    def normal(self, s):  # left normal
        t = self.tangent(s)
        return (-t[1], t[0])

    def offset_point(self, s, lateral):
        p, n = self.at(s), self.normal(s)
        return (p[0] + n[0] * lateral, p[1] + n[1] * lateral)

    def resampled(self, step):
        n = max(1, int(self.length / step))
        return Line([self.at(self.length * i / n) for i in range(n + 1)])

    def offset(self, lateral):
        return Line([self.offset_point(s, lateral) for s in self.s])

    def clip_x(self, x0, x1):
        """Assumes x increases along the line."""
        s0 = bisect(lambda s: self.at(s)[0] - x0, 0, self.length)
        s1 = bisect(lambda s: self.at(s)[0] - x1, 0, self.length)
        inner = [self.at(s0)] + [p for p, s in zip(self.p, self.s) if s0 < s < s1] + [self.at(s1)]
        return Line(inner)

    def distance(self, q):
        best = 1e9
        for a, b in zip(self.p, self.p[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
            best = min(best, math.hypot(q[0] - a[0] - t * dx, q[1] - a[1] - t * dy))
        return best


def bisect(f, lo, hi, it=60):
    flo = f(lo)
    if flo * f(hi) > 0:
        raise ValueError("bisect: no sign change")
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def side_of(q, d, p):
    return d[0] * (p[1] - q[1]) - d[1] * (p[0] - q[0])


def point_in_poly(pt, poly):
    x, y, inside = pt[0], pt[1], False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside



# ----------------------------------------------------------------------------- R4 additions


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def chain_xf(*fs):
    """Apply transforms left to right."""
    def f(p):
        for fn in fs:
            p = fn(p)
        return p
    return f


def extend(g, other, mat=None, xf=None):
    """Append another geometry dict (e.g. from mesh_primitives); mat overrides its material indices."""
    b = len(g["verts"])
    vs = [xf(v) for v in other["verts"]] if xf else [tuple(v) for v in other["verts"]]
    g["verts"] += vs
    g["uvs"] += [(v[0], v[1] + v[2]) for v in vs]
    g["faces"] += [tuple(i + b for i in f) for f in other["faces"]]
    mi = other.get("material_indices") or [0] * len(other["faces"])
    g["material_indices"] += [mat] * len(other["faces"]) if mat is not None else list(mi)


def _reverse_closed(profile, mats):
    """Reverse a closed profile; segment j of the result is segment (n - 2 - j) mod n of the input."""
    n = len(profile)
    return profile[::-1], [mats[(n - 2 - j) % n] for j in range(n)]


def sweep_x(g, profile, x0, x1, mats, closed=True, caps=True, xf=None):
    """Extrude a (y, z) profile along X from x0 to x1. mats: one material per profile segment
    (or a single int). Closed profiles are re-oriented so faces point outward."""
    n = len(profile)
    segs = n if closed else n - 1
    mats = list(mats) if isinstance(mats, (list, tuple)) else [mats] * segs
    if closed and signed_area(profile) < 0:
        profile, mats = _reverse_closed(profile, mats)
    for i in range(segs):
        (y0, z0), (y1, z1) = profile[i], profile[(i + 1) % n]
        v = [(x0, y0, z0), (x0, y1, z1), (x1, y1, z1), (x1, y0, z0)]
        add(g, [xf(p) for p in v] if xf else v, [(0, 1, 2, 3)], mats[i])
    if closed and caps:
        for x, order in ((x0, range(n - 1, -1, -1)), (x1, range(n))):
            v = [(x, profile[k][0], profile[k][1]) for k in order]
            add(g, [xf(p) for p in v] if xf else v, [tuple(range(n))], mats[0])


def sweep_path(g, path, profile, mats, z0=0.0, closed=False):
    """Extrude a (lateral, z) profile along a 2D polyline path [(x, y), ...]; lateral = left of travel.
    Closed profiles are re-oriented so faces point outward; open profiles: order by increasing lateral
    for an upward-facing surface."""
    n = len(profile)
    segs = n if closed else n - 1
    mats = list(mats) if isinstance(mats, (list, tuple)) else [mats] * segs
    if closed and signed_area(profile) > 0:
        profile, mats = _reverse_closed(profile, mats)
    rings = []
    for i, p in enumerate(path):
        a = path[max(0, i - 1)]
        b = path[min(len(path) - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        rings.append([(p[0] + nx * l, p[1] + ny * l, z0 + z) for l, z in profile])
    for i in range(len(path) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(segs):
            k1 = (k + 1) % n
            add(g, [r0[k], r1[k], r1[k1], r0[k1]], [(0, 1, 2, 3)], mats[k])


def disc(g, center, r, seg, normal_axis, mat=0, thickness=0.0):
    """Flat polygon (seg sides) facing +normal_axis ('x', 'y' or 'z'); optional thickness backwards."""
    cx, cy, cz = center
    pts = []
    for i in range(seg):
        a = 2 * math.pi * (i + 0.5) / seg
        u, v = r * math.cos(a), r * math.sin(a)
        pts.append({"x": (cx, cy + u, cz + v), "y": (cx - u, cy, cz + v), "z": (cx + u, cy + v, cz)}[normal_axis])
    if thickness:
        back = [(p[0] - (thickness if normal_axis == "x" else 0), p[1] - (thickness if normal_axis == "y" else 0),
                 p[2] - (thickness if normal_axis == "z" else 0)) for p in pts]
        add(g, pts + back, [tuple(range(seg)), tuple(range(2 * seg - 1, seg - 1, -1))] +
            [(i, seg + i, seg + (i + 1) % seg, (i + 1) % seg) for i in range(seg)], mat)
    else:
        add(g, pts, [tuple(range(seg))], mat)


def photo_quad(g, center, right, up, w, h, mat=0):
    """Quad with UV 0..1 (u along `right`, v along `up`); faces right x up."""
    cx, cy, cz = center
    pts = []
    for su, sv in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
        pts.append((cx + right[0] * w * su + up[0] * h * sv, cy + right[1] * w * su + up[1] * h * sv,
                    cz + right[2] * w * su + up[2] * h * sv))
    add(g, pts, [(0, 1, 2, 3)], mat)
    g["uvs"][-4:] = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def wheel(g, xf, cx, cz, r, w, mat_tyre, mat_rim, seg=20):
    """Wheel standing in the x-z plane (axle along y), local coords through xf: tyre tread + both side walls + rim disc."""
    tw = r * 0.28                                                     # tyre wall height (rim radius = r - tw)
    ang = [2 * math.pi * k / seg for k in range(seg)]
    P = lambda rr, a, y: xf((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
    v, f = [], []
    for a in ang:
        v += [P(r, a, -w / 2), P(r, a, w / 2), P(r - tw, a, -w / 2), P(r - tw, a, w / 2)]
    for k in range(seg):
        a, b = 4 * k, 4 * ((k + 1) % seg)
        f += [(a, b, b + 1, a + 1),                                    # tread
              (a + 2, b + 2, b, a), (a + 1, b + 1, b + 3, a + 3)]       # side walls
    add(g, v, f, mat_tyre)
    for y, s in ((-w / 2 + 0.01, -1), (w / 2 - 0.01, 1)):             # rim discs (5-spoke look via hub ring)
        rv = [xf((cx, y, cz))] + [P(r - tw, a, y) for a in ang]
        rf = [(0, 1 + (k + 1) % seg, 1 + k) if s > 0 else (0, 1 + k, 1 + (k + 1) % seg) for k in range(seg)]
        add(g, rv, rf, mat_rim)


def scooter(g, xf, body, dark, chrome, seat=None):
    """Indonesian automatic scooter (Beat / Vario / NMAX-like), length 1.85 m, local x = forward, y = left, z = up.
    Round wheels, curved front apron, floorboard, rear body, seat, handlebar with mirrors, headlight, tail light, side stand."""
    seat = dark if seat is None else seat
    wheel(g, xf, 0.66, 0.255, 0.255, 0.1, dark, chrome)               # front 14"
    wheel(g, xf, -0.62, 0.255, 0.255, 0.12, dark, chrome)             # rear
    box(g, -0.7, -0.45, -0.07, 0.07, 0.22, 0.32, dark, xf=xf)         # swing arm / CVT case
    box(g, -0.58, -0.2, 0.06, 0.14, 0.18, 0.36, chrome, xf=xf)        # muffler
    # front fork + mudguard
    box(g, 0.6, 0.66, -0.06, 0.06, 0.25, 0.85, chrome, xf=xf)
    sec = 8
    for k in range(sec):                                              # mudguard arc over the front wheel
        a0, a1 = math.pi * (0.15 + 0.6 * k / sec), math.pi * (0.15 + 0.6 * (k + 1) / sec)
        p = [(0.66 + 0.31 * math.cos(a), 0.255 + 0.31 * math.sin(a)) for a in (a0, a1)]
        add(g, [xf((p[0][0], -0.07, p[0][1])), xf((p[1][0], -0.07, p[1][1])), xf((p[1][0], 0.07, p[1][1])), xf((p[0][0], 0.07, p[0][1]))],
            [(0, 1, 2, 3), (3, 2, 1, 0)], body)
    # front apron: curved shield (profile in x-z, width tapers to the top)
    prof = [(0.48, 0.35, 0.2), (0.56, 0.6, 0.22), (0.58, 0.85, 0.2), (0.52, 1.02, 0.15)]
    for (x0, z0, w0), (x1, z1, w1) in zip(prof, prof[1:]):
        add(g, [xf((x0, -w0, z0)), xf((x1, -w1, z1)), xf((x1, w1, z1)), xf((x0, w0, z0))], [(0, 1, 2, 3), (3, 2, 1, 0)], body)
        add(g, [xf((x0 - 0.12, -w0 * 0.9, z0)), xf((x1 - 0.12, -w1 * 0.9, z1)), xf((x1 - 0.12, w1 * 0.9, z1)),
                xf((x0 - 0.12, w0 * 0.9, z0))], [(0, 1, 2, 3), (3, 2, 1, 0)], dark)          # inner leg shield
        for s in (-1, 1):
            add(g, [xf((x0, s * w0, z0)), xf((x1, s * w1, z1)), xf((x1 - 0.12, s * w1 * 0.9, z1)), xf((x0 - 0.12, s * w0 * 0.9, z0))],
                [(0, 1, 2, 3), (3, 2, 1, 0)], body)
    box(g, -0.15, 0.42, -0.16, 0.16, 0.3, 0.36, dark, xf=xf)          # floorboard
    # rear body: tapered block with a rounded tail
    rb = [(-0.15, 0.36, 0.17, 0.62), (-0.45, 0.36, 0.2, 0.72), (-0.78, 0.45, 0.13, 0.7), (-0.88, 0.55, 0.07, 0.66)]
    for (x0, zb0, w0, zt0), (x1, zb1, w1, zt1) in zip(rb, rb[1:]):
        for s in (-1, 1):
            add(g, [xf((x0, s * w0, zb0)), xf((x1, s * w1, zb1)), xf((x1, s * w1, zt1)), xf((x0, s * w0, zt0))],
                [(0, 1, 2, 3), (3, 2, 1, 0)], body)
        add(g, [xf((x0, -w0, zb0)), xf((x1, -w1, zb1)), xf((x1, w1, zb1)), xf((x0, w0, zb0))], [(0, 1, 2, 3), (3, 2, 1, 0)], dark)
    add(g, [xf((-0.88, -0.07, 0.55)), xf((-0.88, 0.07, 0.55)), xf((-0.88, 0.07, 0.66)), xf((-0.88, -0.07, 0.66))],
        [(0, 1, 2, 3), (3, 2, 1, 0)], body)
    box(g, -0.9, -0.86, -0.06, 0.06, 0.58, 0.63, chrome, xf=xf)        # tail light (chrome slot = lens)
    # seat: two-step cushion
    box(g, -0.78, -0.12, -0.15, 0.15, 0.72, 0.8, seat, xf=xf)
    box(g, -0.8, -0.5, -0.14, 0.14, 0.8, 0.85, seat, xf=xf)
    # steering column, handlebar cover, grips, mirrors, headlight
    box(g, 0.44, 0.52, -0.05, 0.05, 0.85, 1.1, body, xf=xf)
    box(g, 0.4, 0.58, -0.2, 0.2, 1.05, 1.16, body, xf=xf)
    box(g, 0.47, 0.51, -0.36, 0.36, 1.08, 1.12, dark, xf=xf)
    for s in (-1, 1):
        box(g, 0.46, 0.48, s * 0.26 - 0.01, s * 0.26 + 0.01, 1.12, 1.35, chrome, xf=xf)
        box(g, 0.44, 0.49, s * 0.26 - 0.06, s * 0.26 + 0.06, 1.35, 1.42, dark, xf=xf)
    box(g, 0.57, 0.6, -0.1, 0.1, 1.0, 1.1, chrome, xf=xf)             # headlight
    box(g, -0.2, -0.17, 0.12, 0.14, 0.0, 0.3, dark, xf=xf)            # side stand


def traffic_signal(g, xf, arm_len, m):
    """Indonesian traffic signal (local x = along the arm, y = toward approaching traffic = head front, z up).
    m: slot dict pole, dark, red, amber, green, off, white, timer. Galvanised pole with base plate, cantilever arm with brace,
    main 3-aspect head (visors, back plate) over the lane, near-side head + countdown box + pedestrian head on the pole."""
    H = 6.2
    cylinder(g, 0, 0, 0.0, 0.03, 0.22, 12, m["pole"], xf=xf)                     # base plate
    cylinder(g, 0, 0, 0.03, 0.5, 0.11, 16, m["pole"], xf=xf, r_top=0.095)        # flared foot
    cylinder(g, 0, 0, 0.5, H, 0.095, 16, m["pole"], xf=xf, r_top=0.08)
    cylinder(g, 0, 0, H, H + 0.06, 0.1, 12, m["dark"], xf=xf)                     # cap
    box(g, 0.0, arm_len, -0.05, 0.05, H - 0.45, H - 0.35, m["pole"], xf=xf)       # arm
    for k in range(6):                                                             # brace (diagonal, stepped boxes)
        x0, x1 = arm_len * 0.08 * k, arm_len * 0.08 * (k + 1)
        z0 = H - 1.6 + (1.15 * k / 6)
        box(g, x0, x1, -0.03, 0.03, z0, z0 + 0.06, m["pole"], xf=xf)

    def head(cx, cz, vertical=True, aspects=("red", "amber", "green"), lit="red"):
        n = len(aspects)
        hw, hh = 0.19, 0.42 * n / 2
        box(g, cx - hw - 0.12, cx + hw + 0.12, -0.02, 0.0, cz - hh - 0.1, cz + hh + 0.1, m["dark"], xf=xf)   # back plate
        box(g, cx - hw, cx + hw, 0.0, 0.26, cz - hh, cz + hh, m["dark"], xf=xf)                         # housing
        for i, a in enumerate(aspects):
            zc = cz + hh - 0.21 - 0.42 * i
            slot = m[a] if a == lit else m["off"]
            ring = [(cx + 0.14 * math.cos(2 * math.pi * k / 16), zc + 0.14 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
            add(g, [xf((cx, 0.265, zc))] + [xf((u, 0.265, w)) for u, w in ring], [(0, 1 + (k + 1) % 16, 1 + k) for k in range(16)], slot)
            for k in range(9):                                                     # hooded visor (upper half ring)
                a0, a1 = math.pi * k / 8 - 0.1, math.pi * (k + 1) / 8 - 0.1
                if k == 8:
                    break
                p0 = (cx + 0.17 * math.cos(a0), zc + 0.17 * math.sin(a0))
                p1 = (cx + 0.17 * math.cos(a1), zc + 0.17 * math.sin(a1))
                add(g, [xf((p0[0], 0.26, p0[1])), xf((p1[0], 0.26, p1[1])), xf((p1[0], 0.48, p1[1])), xf((p0[0], 0.48, p0[1]))],
                    [(0, 1, 2, 3), (3, 2, 1, 0)], m["dark"])
    head(arm_len - 0.4, H - 0.4 - 0.75)                                            # over the lane
    head(0.0 + 0.0, 3.4)                                                           # near-side head on the pole
    box(g, -0.24, 0.24, 0.12, 0.3, 4.45, 4.85, m["dark"], xf=xf)                   # countdown timer
    box(g, -0.18, 0.18, 0.305, 0.31, 4.5, 4.8, m["timer"], xf=xf)
    box(g, -0.15, 0.15, -0.38, -0.12, 2.3, 2.9, m["dark"], xf=xf)                 # pedestrian head (side)
    box(g, -0.1, 0.1, -0.385, -0.38, 2.62, 2.85, m["red"], xf=xf)
    box(g, -0.1, 0.1, -0.385, -0.38, 2.35, 2.58, m["off"], xf=xf)
    box(g, 0.1, 0.24, -0.06, 0.06, 1.1, 1.35, m["white"], xf=xf)                 # push-button / control box


def ac_outdoor(g, xf, m, pipe_up=1.2):
    """Split-AC outdoor unit on wall brackets (local: x along the wall, y out of the wall, z up; origin = wall foot of the
    unit's left edge). 0.78 x 0.29 x 0.55 m casing, round fan grille with rings + spokes, side louvres, valve cover,
    steel L-brackets, two foam-insulated pipes + drain hose running up the wall. m: casing, grille, pipe, bracket."""
    W, D, H, z0 = 0.78, 0.29, 0.55, 0.0
    box(g, 0.0, W, 0.02, D, z0, z0 + H, m["casing"], xf=xf)
    box(g, -0.01, W + 0.01, 0.01, D + 0.01, z0 + H, z0 + H + 0.02, m["casing"], xf=xf)        # top lip
    cx, cz, R = W * 0.4, z0 + H / 2, 0.21
    seg = 24
    ring = [(cx + R * math.cos(2 * math.pi * k / seg), cz + R * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    add(g, [xf((cx, D + 0.001, cz))] + [xf((u, D + 0.001, w)) for u, w in ring],
        [(0, 1 + (k + 1) % seg, 1 + k) for k in range(seg)], m["grille"])                       # dark fan opening
    for rr in (0.07, 0.13, 0.19, R):                                                             # grille rings
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p0 = (cx + rr * math.cos(a0), cz + rr * math.sin(a0)); p1 = (cx + rr * math.cos(a1), cz + rr * math.sin(a1))
            add(g, [xf((p0[0], D + 0.012, p0[1] - 0.004)), xf((p1[0], D + 0.012, p1[1] - 0.004)),
                    xf((p1[0], D + 0.012, p1[1] + 0.004)), xf((p0[0], D + 0.012, p0[1] + 0.004))], [(0, 1, 2, 3)], m["casing"])
    for k in range(4):                                                                           # spokes
        a = math.pi * k / 4
        box(g, cx - 0.005, cx + 0.005, D + 0.008, D + 0.014, cz - R, cz + R, m["casing"],
            xf=lambda q, a=a: xf((cx + (q[0] - cx) * math.cos(a) - (q[2] - cz) * math.sin(a), q[1],
                                  cz + (q[0] - cx) * math.sin(a) + (q[2] - cz) * math.cos(a))))
    for k in range(7):                                                                           # right-side louvres
        zz = z0 + 0.08 + k * 0.06
        box(g, W - 0.16, W - 0.03, D, D + 0.012, zz, zz + 0.02, m["grille"], xf=xf)
    box(g, W - 0.02, W + 0.02, 0.06, 0.2, z0 + 0.05, z0 + 0.3, m["casing"], xf=xf)               # valve cover
    for bx_ in (0.08, W - 0.08):                                                                 # L-brackets
        box(g, bx_ - 0.02, bx_ + 0.02, 0.0, D + 0.08, z0 - 0.05, z0 - 0.01, m["bracket"], xf=xf)
        box(g, bx_ - 0.02, bx_ + 0.02, 0.0, 0.03, z0 - 0.45, z0, m["bracket"], xf=xf)
        for k in range(6):                                                                       # diagonal strut
            box(g, bx_ - 0.012, bx_ + 0.012, 0.03 + k * 0.05, 0.08 + k * 0.05, z0 - 0.42 + k * 0.065, z0 - 0.36 + k * 0.065,
                m["bracket"], xf=xf)
    for k, py in enumerate((0.07, 0.13)):                                                        # insulated pipes up the wall
        px = W + 0.06 + k * 0.06
        box(g, W + 0.02, px + 0.025, py - 0.022, py + 0.022, z0 + 0.13 + 0.06 * k, z0 + 0.18 + 0.06 * k, m["pipe"], xf=xf)
        box(g, px - 0.022, px + 0.022, py - 0.022, py + 0.022, z0 + 0.13 + 0.06 * k, z0 + pipe_up, m["pipe"], xf=xf)
    box(g, 0.05, 0.065, D - 0.05, D - 0.035, z0 - 1.6, z0, m["pipe"], xf=xf)                    # drain hose down


def spoked_wheel(g, xf, cx, cz, r, m_tyre, m_rim, m_spoke, w=0.045, spokes=16):
    """Bicycle-type cart wheel (axle along y): rubber tyre, steel rim channel, hub, wire spokes, axle stub."""
    wheel(g, xf, cx, cz, r, w, m_tyre, m_tyre, seg=24)                  # tyre (closed both sides = side walls)
    ri = r - r * 0.28
    seg = 24
    for k in range(seg):                                                # rim band (inner face of the tyre, steel)
        a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
        p = [(cx + ri * math.cos(a), cz + ri * math.sin(a)) for a in (a0, a1)]
        add(g, [xf((p[0][0], -w / 2, p[0][1])), xf((p[1][0], -w / 2, p[1][1])), xf((p[1][0], w / 2, p[1][1])),
                xf((p[0][0], w / 2, p[0][1]))], [(0, 1, 2, 3), (3, 2, 1, 0)], m_rim)
    cylinder(g, 0, 0, -0.04, 0.04, 0.035, 12, m_rim, xf=lambda q: xf((cx + q[0], q[2], cz + q[1])))      # hub
    for k in range(spokes):                                             # spokes: thin strips hub -> rim, alternating sides
        a = 2 * math.pi * k / spokes
        y = 0.012 if k % 2 else -0.012
        h0, h1 = (cx + 0.03 * math.cos(a), cz + 0.03 * math.sin(a)), (cx + ri * math.cos(a), cz + ri * math.sin(a))
        nx, nz = -math.sin(a) * 0.004, math.cos(a) * 0.004
        add(g, [xf((h0[0] - nx, y, h0[1] - nz)), xf((h1[0] - nx, y, h1[1] - nz)), xf((h1[0] + nx, y, h1[1] + nz)),
                xf((h0[0] + nx, y, h0[1] + nz))], [(0, 1, 2, 3), (3, 2, 1, 0)], m_spoke)


def gerobak(g, xf, m, L=1.6, D=0.62, roof=True):
    """Indonesian push cart (gerobak dorong, nasi / cakwe / gorengan): local x = length (handles at -x), y = depth
    (seller side +y), z up. Painted plank body with framed side panels, aluminium-framed glass display case with
    sliding back doors, zinc roof on 4 thin posts, two spoked wheels under the middle, front support leg, push handles,
    a gas bottle + wok shelf on the seller side. m: wood, paint, alu, glass, roof, tyre, steel."""
    zb, zt = 0.42, 0.95                                                  # body bottom / top
    box(g, -L / 2, L / 2, -D / 2, D / 2, zb, zb + 0.04, m["wood"], xf=xf)                    # floor plank
    box(g, -L / 2, L / 2, -D / 2, D / 2, zt - 0.04, zt, m["wood"], xf=xf)                    # counter top
    for (y0, y1) in ((-D / 2, -D / 2 + 0.025), (D / 2 - 0.025, D / 2)):                       # front / back walls
        box(g, -L / 2, L / 2, y0, y1, zb, zt, m["paint"], xf=xf)
    for x0 in (-L / 2, L / 2 - 0.025):
        box(g, x0, x0 + 0.025, -D / 2, D / 2, zb, zt, m["paint"], xf=xf)
    for k in range(4):                                                   # framed panels on the customer side
        x0 = -L / 2 + 0.06 + k * (L - 0.12) / 4
        x1 = x0 + (L - 0.12) / 4 - 0.04
        for (a, b, c, d) in ((x0, x1, zt - 0.1, zt - 0.06), (x0, x1, zb + 0.06, zb + 0.1), (x0, x0 + 0.04, zb + 0.06, zt - 0.06),
                             (x1 - 0.04, x1, zb + 0.06, zt - 0.06)):
            box(g, a, b, -D / 2 - 0.012, -D / 2, c, d, m["wood"], xf=xf)
    # glass display case: alu frame, glass sides, top shelf
    gz0, gz1 = zt, zt + 0.5
    for x in (-L / 2 + 0.03, L / 2 - 0.03):
        for y in (-D / 2 + 0.03, D / 2 - 0.03):
            box(g, x - 0.015, x + 0.015, y - 0.015, y + 0.015, gz0, gz1, m["alu"], xf=xf)
    for z in (gz0 + 0.01, gz1 - 0.02, gz0 + 0.27):
        box(g, -L / 2 + 0.02, L / 2 - 0.02, -D / 2 + 0.02, -D / 2 + 0.04, z, z + 0.02, m["alu"], xf=xf)
        box(g, -L / 2 + 0.02, L / 2 - 0.02, D / 2 - 0.04, D / 2 - 0.02, z, z + 0.02, m["alu"], xf=xf)
    box(g, -L / 2 + 0.04, L / 2 - 0.04, -D / 2 + 0.025, -D / 2 + 0.03, gz0, gz1, m["glass"], xf=xf)   # front glass
    for (x0, x1) in ((-L / 2 + 0.04, 0.02), (-0.02, L / 2 - 0.04)):                          # sliding back panes
        box(g, x0, x1, D / 2 - 0.035 + (0.01 if x0 < 0 else 0), D / 2 - 0.03 + (0.01 if x0 < 0 else 0), gz0, gz1, m["glass"], xf=xf)
    for x in (-L / 2 + 0.025, L / 2 - 0.03):
        box(g, x, x + 0.005, -D / 2 + 0.04, D / 2 - 0.04, gz0, gz1, m["glass"], xf=xf)
    box(g, -L / 2 + 0.02, L / 2 - 0.02, -D / 2 + 0.02, D / 2 - 0.02, gz1 - 0.02, gz1, m["alu"], xf=xf)  # case lid
    box(g, -L / 2 + 0.06, L / 2 - 0.06, -D / 2 + 0.06, D / 2 - 0.06, gz0 + 0.25, gz0 + 0.265, m["glass"], xf=xf)  # shelf
    if roof:
        rz = gz1 + 0.75
        for x in (-L / 2 + 0.03, L / 2 - 0.03):
            for y in (-D / 2 + 0.03, D / 2 - 0.03):
                box(g, x - 0.012, x + 0.012, y - 0.012, y + 0.012, gz1, rz, m["alu"], xf=xf)
        for k in range(9):                                               # corrugated zinc roof, overhanging, slight pitch
            x0 = -L / 2 - 0.15 + k * (L + 0.3) / 9
            x1 = x0 + (L + 0.3) / 9
            zc = 0.015 if k % 2 else 0.0
            add(g, [xf((x0, -D / 2 - 0.25, rz + zc)), xf((x1, -D / 2 - 0.25, rz + 0.015 - zc)), xf((x1, D / 2 + 0.2, rz + 0.06 + 0.015 - zc)),
                    xf((x0, D / 2 + 0.2, rz + 0.06 + zc))], [(0, 1, 2, 3), (3, 2, 1, 0)], m["roof"])
        box(g, -L / 2 - 0.15, L / 2 + 0.15, -D / 2 - 0.27, -D / 2 - 0.25, rz - 0.18, rz, m["paint"], xf=xf)   # menu fascia
    for y in (-D / 2 - 0.05, D / 2 + 0.05):                              # two spoked wheels outside the body, middle
        spoked_wheel(g, lambda q, y=y: xf((q[0], q[1] + y, q[2])), 0.1, 0.3, 0.3, m["tyre"], m["steel"], m["steel"])
    box(g, 0.05, 0.15, -D / 2 - 0.08, D / 2 + 0.08, 0.28, 0.32, m["steel"], xf=xf)          # axle
    box(g, L / 2 - 0.12, L / 2 - 0.08, -0.03, 0.03, 0.0, zb, m["steel"], xf=xf)            # front support leg
    box(g, L / 2 - 0.16, L / 2 - 0.04, -0.06, 0.06, 0.0, 0.02, m["steel"], xf=xf)
    for y in (-D / 2 + 0.06, D / 2 - 0.06):                              # push handles
        box(g, -L / 2 - 0.45, -L / 2, y - 0.015, y + 0.015, zb + 0.18, zb + 0.21, m["steel"], xf=xf)
    box(g, -L / 2 - 0.47, -L / 2 - 0.42, -D / 2 + 0.04, D / 2 - 0.04, zb + 0.17, zb + 0.22, m["steel"], xf=xf)
    cylinder(g, 0, 0, 0, 0.42, 0.13, 16, m["paint"], xf=lambda q: xf((-0.4 + q[0], D / 2 + 0.25 + q[1], q[2])))   # 3 kg gas
    box(g, 0.1, 0.6, D / 2 - 0.01, D / 2 + 0.3, zt - 0.05, zt - 0.02, m["steel"], xf=xf)    # wok shelf
