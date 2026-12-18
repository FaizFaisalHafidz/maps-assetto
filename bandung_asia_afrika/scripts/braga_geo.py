"""
braga_geo.py: small pure-Python mesh helpers for the bandung_braga_crossing slice
(geometry dicts {verts, faces, uvs, material_indices}, 2D polylines, bisection).
Used by build_braga_crossing.py, asset_kai_train.py and asset_rail_crossing.py.
"""

import math

def new_geo():
    return {"verts": [], "faces": [], "uvs": [], "material_indices": []}


def add(g, verts, faces, mat=0):
    verts, faces, seen = [tuple(v) for v in verts], [tuple(f) for f in faces], set()
    for k, f in enumerate(faces):                     # back face on the same verts (double-sided quads): give it its own
        key = frozenset(f)                            # verts, else Blender's mesh.validate() deletes it as a duplicate
        if key in seen:
            faces[k] = tuple(range(len(verts), len(verts) + len(f)))
            verts += [verts[i] for i in f]
        seen.add(key)
    b = len(g["verts"])
    g["verts"] += verts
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


def wheel(g, xf, cx, cz, r, w, mat_tyre, mat_rim, seg=20, discs=True):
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
    for y, s in ((-w / 2 + 0.01, -1), (w / 2 - 0.01, 1)) if discs else ():             # rim discs (5-spoke look via hub ring)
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
    wheel(g, xf, cx, cz, r, w, m_tyre, m_tyre, seg=24, discs=False)     # tyre ring only: the spokes stay visible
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


def gerobak_pkl(g, xf, m, L=1.7, D=0.66, roof=False, seed=0):
    """Bandung street-food cart with a tall glass case (gerobak etalase, SV 003_x691 180 deg, Jl. Embong 2024).
    Local: x = length (push handles + support legs at -x, two bicycle wheels near +x), y = depth (-y customer side,
    +y seller side), z up. Painted wood frame (corner posts, rails) holding inset panels; counter-top plank; glass
    case with mid shelf, sliding back panes and goods inside; LPG 3 kg + bucket on the seller shelf.
    m keys: frame, panel, wood, glass, alu, tyre, steel, goods (list of slots), lpg, roof, sticker (optional photo slot)."""
    import random
    R = random.Random(seed)
    B = lambda *a: box(g, *a[:6], a[6], xf=xf)
    x0, x1, y0, y1 = -L / 2, L / 2, -D / 2, D / 2
    zb, zt = 0.4, 0.9                                                    # cabinet bottom / counter top
    zc = zt + 0.62                                                       # glass case top
    p = 0.045                                                            # frame post size
    # chassis: two steel rails, axle
    for y in (y0 + 0.08, y1 - 0.08):
        B(x0 - 0.05, x1, y - 0.02, y + 0.02, zb - 0.05, zb, m["steel"])
    # cabinet frame + inset panels
    for x in (x0, x1 - p):
        for y in (y0, y1 - p):
            B(x, x + p, y, y + p, zb, zt, m["frame"])
    for (ya, yb) in ((y0, y0 + p), (y1 - p, y1)):                       # top / bottom rails, long sides
        B(x0, x1, ya, yb, zb, zb + 0.05, m["frame"])
        B(x0, x1, ya, yb, zt - 0.06, zt - 0.02, m["frame"])
    for (xa, xb) in ((x0, x0 + p), (x1 - p, x1)):                       # rails, ends
        B(xa, xb, y0, y1, zb, zb + 0.05, m["frame"])
        B(xa, xb, y0, y1, zt - 0.06, zt - 0.02, m["frame"])
    B(x0 + 0.01, x1 - 0.01, y0 + 0.012, y0 + 0.02, zb + 0.05, zt - 0.06, m["panel"])        # customer panel (inset)
    for xm in (x0 + L / 3, x0 + 2 * L / 3):                                                    # mid stiles
        B(xm - 0.02, xm + 0.02, y0, y0 + 0.02, zb + 0.05, zt - 0.06, m["frame"])
    for xa in (x0 + 0.012, x1 - 0.02):                                                          # end panels
        B(xa, xa + 0.008, y0 + 0.01, y1 - 0.01, zb + 0.05, zt - 0.06, m["panel"])
    B(x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02, zb + 0.05, zb + 0.07, m["wood"])           # cabinet floor
    B(x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02, zb + 0.27, zb + 0.29, m["wood"])           # mid shelf
    for xa, xb in ((x0 + 0.05, -0.02), (0.02, x1 - 0.05)):                                     # seller doors (upper)
        B(xa, xb, y1 - 0.02, y1 - 0.01, zb + 0.3, zt - 0.07, m["panel"])
        B(xb - 0.09 if xa < 0 else xa + 0.06, xb - 0.06 if xa < 0 else xa + 0.09, y1 - 0.01, y1 + 0.005, zb + 0.4, zb + 0.43,
          m["steel"])                                                                         # knob
    cylinder(g, 0, 0, 0, 0.28, 0.13, 16, m["lpg"], xf=lambda q: xf((x0 + 0.3 + q[0], y1 - 0.2 + q[1], zb + 0.07 + q[2])))
    cylinder(g, 0, 0, 0.28, 0.33, 0.13, 16, m["lpg"], r_top=0.06,
             xf=lambda q: xf((x0 + 0.3 + q[0], y1 - 0.2 + q[1], zb + 0.07 + q[2])))           # LPG 3 kg shoulder
    cylinder(g, 0, 0, 0.33, 0.37, 0.025, 8, m["steel"], xf=lambda q: xf((x0 + 0.3 + q[0], y1 - 0.2 + q[1], zb + 0.07 + q[2])))
    B(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, zt - 0.02, zt + 0.015, m["wood"])           # counter plank
    # glass case
    zg = zt + 0.015
    for x in (x0 + 0.02, x1 - 0.055):
        for y in (y0 + 0.02, y1 - 0.055):
            B(x, x + 0.035, y, y + 0.035, zg, zc, m["frame"])
    for z in (zg, zc - 0.04):
        B(x0 + 0.02, x1 - 0.02, y0 + 0.02, y0 + 0.055, z, z + 0.04, m["frame"])
        B(x0 + 0.02, x1 - 0.02, y1 - 0.055, y1 - 0.02, z, z + 0.04, m["frame"])
        B(x0 + 0.02, x0 + 0.055, y0 + 0.02, y1 - 0.02, z, z + 0.04, m["frame"])
        B(x1 - 0.055, x1 - 0.02, y0 + 0.02, y1 - 0.02, z, z + 0.04, m["frame"])
    zs = zg + 0.3
    B(x0 + 0.02, x1 - 0.02, y0 + 0.02, y0 + 0.045, zs, zs + 0.03, m["alu"])                  # front mid rail
    B(x0 + 0.04, x1 - 0.04, y0 + 0.03, y1 - 0.04, zs + 0.01, zs + 0.018, m["glass"])         # shelf glass
    B(x0 + 0.055, x1 - 0.055, y0 + 0.032, y0 + 0.038, zg + 0.04, zc - 0.04, m["glass"])      # front glass
    for xa in (x0 + 0.032, x1 - 0.038):
        B(xa, xa + 0.006, y0 + 0.055, y1 - 0.055, zg + 0.04, zc - 0.04, m["glass"])          # end glass
    for (xa, xb, dy) in ((x0 + 0.055, 0.03, 0.0), (-0.03, x1 - 0.055, 0.012)):              # sliding back panes
        B(xa, xb, y1 - 0.045 + dy, y1 - 0.04 + dy, zg + 0.04, zc - 0.04, m["glass"])
        B(xa, xb, y1 - 0.047 + dy, y1 - 0.038 + dy, zg + 0.04, zg + 0.06, m["alu"])
    B(x0 + 0.005, x1 - 0.005, y0 + 0.005, y1 - 0.005, zc, zc + 0.02, m["wood"])               # case lid
    if m.get("sticker") is not None:                                                          # vinyl menu sticker on the
        c_, w_ = xf((0.0, y0 + 0.029, zs + 0.03 + (zc - 0.07 - zs) / 2)), (zc - 0.07 - zs) * 0.92   # front glass, upper pane
        ex, ez = xf((1.0, y0 + 0.029, 0.0)), xf((0.0, y0 + 0.029, 1.0))
        o_ = xf((0.0, y0 + 0.029, 0.0))
        photo_quad(g, c_, tuple(ex[i] - o_[i] for i in range(3)), tuple(ez[i] - o_[i] for i in range(3)), w_ * 768 / 432, w_,
                   m["sticker"])
    for z_, n_ in ((zg + 0.01, 3), (zs + 0.02, 4)):                                             # goods: trays / jars / packs
        for k in range(n_):
            xc = x0 + 0.15 + (k + 0.5) * (L - 0.3) / n_ + R.uniform(-0.05, 0.05)
            mt = m["goods"][R.randrange(len(m["goods"]))]
            if R.random() < 0.4:
                cylinder(g, xc, -0.02, z_, z_ + R.uniform(0.14, 0.22), 0.07, 12, m["glass"], xf=xf)        # jar
                cylinder(g, xc, -0.02, z_ + 0.005, z_ + 0.1, 0.06, 10, mt, xf=xf)                          # contents
            else:
                hz = R.uniform(0.04, 0.12)
                B(xc - 0.16, xc + 0.16, -0.15, 0.12, z_, z_ + hz, mt)                                       # tray / pack
    if roof:                                                                                      # roof on 4 posts
        zr = zc + 0.42
        for x in (x0 + 0.03, x1 - 0.05):
            for y in (y0 + 0.03, y1 - 0.05):
                B(x, x + 0.02, y, y + 0.02, zc, zr, m["steel"])
        B(x0 - 0.15, x1 + 0.15, y0 - 0.25, y1 + 0.15, zr, zr + 0.025, m["roof"])
        B(x0 - 0.15, x1 + 0.15, y0 - 0.27, y0 - 0.25, zr - 0.16, zr + 0.025, m["frame"])         # menu fascia
    # running gear: bicycle wheels near +x, support legs + push handles at -x
    xw, rw = x1 - 0.3, 0.29                                              # 24" bicycle wheel
    for y in (y0 - 0.05, y1 + 0.05):
        spoked_wheel(g, lambda q, y=y: xf((q[0], q[1] + y, q[2])), xw, rw, rw, m["tyre"], m["steel"], m["steel"])
    B(xw - 0.02, xw + 0.02, y0 - 0.09, y1 + 0.09, rw - 0.02, rw + 0.02, m["steel"])           # axle
    for y in (y0 + 0.08, y1 - 0.08):
        B(xw - 0.015, xw + 0.015, y - 0.015, y + 0.015, rw, zb - 0.05, m["steel"])             # axle hangers
        B(x0 + 0.1, x0 + 0.13, y - 0.015, y + 0.015, 0.0, zb - 0.05, m["steel"])                # support legs
        B(x0 + 0.07, x0 + 0.16, y - 0.04, y + 0.04, 0.0, 0.015, m["steel"])                     # leg feet
        B(x0 - 0.5, x0, y - 0.015, y + 0.015, zb + 0.32, zb + 0.35, m["steel"])                  # push handles
    cylinder(g, 0, 0, y0 + 0.05, y1 - 0.05, 0.02, 10, m["steel"], xf=lambda q: xf((x0 - 0.5 + q[0], q[2], zb + 0.335 + q[1])))


def tarp_sag(g, xf, x0, x1, y_back, y_front, z_back, z_front, mat, sag=0.12, drop=0.28, seed=0, nx=12, ny=6):
    """Plastic tarp (terpal) tied along a back line (wall top) and a front line (poles): sagging grid, wavy hanging
    front edge (valance) and short side drapes. One face per quad with an upward normal: give it a double-sided
    material so the underside reads lit / translucent like the real blue tarps."""
    import random
    R = random.Random(seed)
    W = lambda u, v: R.uniform(-1, 1) * 0.015 * math.sin(math.pi * v)     # small wrinkles
    rows = []
    for j in range(ny + 1):
        v = j / ny
        row = []
        for i in range(nx + 1):
            u = i / nx
            x = x0 + (x1 - x0) * u
            y = y_back + (y_front - y_back) * v
            z = z_back + (z_front - z_back) * v - sag * math.sin(math.pi * v) * (0.4 + 0.6 * math.sin(math.pi * u)) + W(u, v)
            row.append((x, y, z))
        rows.append(row)
    for j in range(ny + 1):                                              # sides droop a little between ties
        for i in (0, nx):
            x, y, z = rows[j][i]
            rows[j][i] = (x, y, z - 0.05 * math.sin(math.pi * j / ny))
    hang = []                                                            # front valance, scalloped between ties
    for i in range(nx + 1):
        u = i / nx
        x, y, z = rows[ny][i]
        hang.append((x, y + 0.02, z - drop * (0.75 + 0.25 * abs(math.sin(math.pi * u * 3))) + R.uniform(-0.02, 0.02)))
    v, f = [], []
    for row in rows:
        v += [xf(q) for q in row]
    n = nx + 1
    for j in range(ny):
        for i in range(nx):
            a = j * n + i
            f.append((a, a + n, a + n + 1, a + 1))                       # CCW seen from +z when x->right, y->front
    hb = len(v)
    v += [xf(q) for q in hang]
    for i in range(nx):
        a = ny * n + i
        f.append((a, a + 1, hb + i + 1, hb + i) if (x1 - x0) * (y_front - y_back) > 0 else (hb + i, hb + i + 1, a + 1, a))
    if (x1 - x0) * (y_front - y_back) > 0:                               # keep the grid normal up
        f[:nx * ny] = [q[::-1] for q in f[:nx * ny]]
    add(g, v, f, mat)


def stool_plastic(g, xf, mat):
    """Low plastic stool (kursi plastik pendek, warung PKL): square seat with a skirt, four splayed legs."""
    box(g, -0.14, 0.14, -0.14, 0.14, 0.38, 0.405, mat, xf=xf)
    for (a, b, c, d) in ((-0.13, 0.13, -0.135, -0.125), (-0.13, 0.13, 0.125, 0.135), (-0.135, -0.125, -0.13, 0.13), (0.125, 0.135, -0.13, 0.13)):
        box(g, a, b, c, d, 0.32, 0.38, mat, xf=xf)                       # skirt
    for sx in (-1, 1):
        for sy in (-1, 1):
            cylinder(g, 0, 0, 0.0, 0.33, 0.024, 8, mat, r_top=0.018,
                     xf=lambda q, sx=sx, sy=sy: xf((sx * (0.15 - q[2] * 0.12) + q[0], sy * (0.15 - q[2] * 0.12) + q[1], q[2])))


def bucket_plastic(g, xf, mat, r=0.14, h=0.28):
    """Plastic bucket: tapered wall (open top seen from above), rim lip, wire handle."""
    cylinder(g, 0, 0, 0.0, h, r * 0.85, 16, mat, r_top=r, xf=xf)
    cylinder(g, 0, 0, h - 0.025, h, r + 0.012, 16, mat, xf=xf)
    box(g, -r, r, -0.003, 0.003, h, h + 0.1, mat, xf=lambda q: xf((q[0], q[1], h + (q[2] - h) * (1 - (q[0] / r) ** 2))))


def round_corners(pts, r, seg=4):
    """Open 2D polyline with every inner corner replaced by a circular arc of radius r (seg segments)."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d0 = (b[0] - a[0], b[1] - a[1]); l0 = math.hypot(*d0); d0 = (d0[0] / l0, d0[1] / l0)
        d1 = (c[0] - b[0], c[1] - b[1]); l1 = math.hypot(*d1); d1 = (d1[0] / l1, d1[1] / l1)
        turn = math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0[0] * d1[0] + d0[1] * d1[1])
        t = min(r * math.tan(abs(turn) / 2), l0 / 2, l1 / 2)
        if abs(turn) < 1e-3 or t <= 0:
            out.append(b); continue
        p0 = (b[0] - d0[0] * t, b[1] - d0[1] * t)
        rr = t / math.tan(abs(turn) / 2)
        sgn = 1 if turn > 0 else -1
        cen = (p0[0] - d0[1] * rr * sgn, p0[1] + d0[0] * rr * sgn)
        a0 = math.atan2(p0[1] - cen[1], p0[0] - cen[0])
        for k in range(seg + 1):
            a_ = a0 + turn * k / seg
            out.append((cen[0] + rr * math.cos(a_), cen[1] + rr * math.sin(a_)))
    out.append(pts[-1])
    return out


def sweep_miter(g, path, profile, mats, xf=None):
    """Extrude a closed (lateral, z) profile along an open 2D path [(x, y), ...] with mitred joints (corners keep the
    profile width, unlike sweep_path); lateral = left of travel. Ends capped. xf maps (x, y, z) -> world."""
    n = len(profile)
    mats = list(mats) if isinstance(mats, (list, tuple)) else [mats] * n
    if signed_area(profile) > 0:
        profile, mats = _reverse_closed(profile, mats)
    X = xf or (lambda p: p)
    rings = []
    for i, p in enumerate(path):
        dirs = []
        for a, b in ((path[i - 1], p) if i > 0 else (p, path[1]), (p, path[i + 1]) if i < len(path) - 1 else (path[i - 1], p)):
            L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            dirs.append((-(b[1] - a[1]) / L, (b[0] - a[0]) / L))
        nx, ny = dirs[0][0] + dirs[1][0], dirs[0][1] + dirs[1][1]
        L = math.hypot(nx, ny) or 1.0
        nx, ny = nx / L, ny / L
        s = 1.0 / max(0.3, nx * dirs[0][0] + ny * dirs[0][1])                 # mitre stretch 1 / cos(half angle)
        rings.append([X((p[0] + nx * l * s, p[1] + ny * l * s, z)) for l, z in profile])
    for i in range(len(path) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(n):
            k1 = (k + 1) % n
            add(g, [r0[k], r1[k], r1[k1], r0[k1]], [(0, 1, 2, 3)], mats[k])
    add(g, rings[0][::-1], [tuple(range(n))], mats[0])
    add(g, rings[-1], [tuple(range(n))], mats[0])


def rbox(g, xf, x0, x1, y0, y1, z0, z1, r, mat, seg=3):
    """Box with rounded vertical edges (plan corner radius r), local coords through xf; closed (top + bottom caps)."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    ring = []
    for (cx, cy, a0) in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            ring.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    n = len(ring)
    v = [xf((x, y, z0)) for x, y in ring] + [xf((x, y, z1)) for x, y in ring]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    add(g, v, f, mat)


def dispenser_tatsuno(g, xf, m, label_slot, num_slot, nozzle_green=()):
    """Pertamina twin-sided fuel dispenser as at SPBU 34-40127 (user_spbu_59 / 65, Tatsuno): stainless kick plate,
    white lower body with two black holsters per side holding aluminium nozzles (spout, body, coloured grip, guard),
    cup dish, red perforated grille band, red upper body with the display face (photo), grey top hood, 'Hak Konsumen'
    plate on two posts; small black retractor pulleys at the upper sides, hoses hanging down the side edges into the
    grips (user_spbu_56 / 61; user 2026-12-18: no tall masts, no loops across the face). Local: x along the island (+-0.56),
    y = the two customer faces (+-0.31), z up from the island top. m keys: steel, white, red, dark, grey, rubber,
    face, konsumen, side; label_slot / num_slot: product label + pump number photos; nozzle_green: nozzle indices
    (0..2) with the green Dex grip."""
    from mesh_primitives import tube

    def pq(c, right, w, h, slot):                                         # photo quad in local coords
        o = xf(c)
        e = xf((c[0] + right[0], c[1] + right[1], c[2]))
        u = xf((c[0], c[1], c[2] + 1.0))
        photo_quad(g, o, tuple(e[i] - o[i] for i in range(3)), tuple(u[i] - o[i] for i in range(3)), w, h, slot)

    box(g, -0.57, 0.57, -0.32, 0.32, 0.0, 0.08, m["steel"], xf=xf)                     # kick plate
    rbox(g, xf, -0.55, 0.55, -0.3, 0.3, 0.08, 0.85, 0.05, m["white"])                   # lower body
    rbox(g, xf, -0.555, 0.555, -0.305, 0.305, 0.85, 0.87, 0.05, m["dark"])              # grille band: dark backing ...
    rbox(g, xf, -0.54, 0.54, -0.29, 0.29, 0.87, 0.96, 0.05, m["dark"])
    for zb in (0.875, 0.9, 0.925, 0.95):                                                # ... with red perforated bars
        rbox(g, xf, -0.552, 0.552, -0.302, 0.302, zb, zb + 0.012, 0.05, m["red"])
    rbox(g, xf, -0.555, 0.555, -0.305, 0.305, 0.96, 1.9, 0.05, m["red"])                # red upper body
    rbox(g, xf, -0.575, 0.575, -0.32, 0.32, 1.9, 2.0, 0.06, m["grey"])                  # top hood
    for xp in (-0.48, 0.48):                                                            # plate posts
        box(g, xp - 0.02, xp + 0.02, -0.02, 0.02, 2.0, 2.58, m["dark"], xf=xf)
    box(g, -0.45, 0.45, -0.015, 0.015, 2.04, 2.54, m["white"], xf=xf)
    for s in (-1, 1):
        ys = s * 0.3
        pq((0.0, s * 0.307, 1.43), (-s, 0, 0), 1.08, 0.88, m["face"])                   # display face (photo)
        pq((0.0, s * 0.017, 2.29), (-s, 0, 0), 0.86, 0.46, m["konsumen"])
        pq((-0.1, s * 0.306, 0.8), (-s, 0, 0), 0.4, 0.07, label_slot)
        pq((0.13, s * 0.306, 0.6), (-s, 0, 0), 0.12, 0.16, num_slot)                     # pump number (photo 59)
        box(g, -0.08, 0.02, min(ys, ys + s * 0.07), max(ys, ys + s * 0.07), 0.6, 0.62, m["steel"], xf=xf)   # cup dish
        box(g, -0.08, 0.02, min(ys + s * 0.06, ys + s * 0.07), max(ys + s * 0.06, ys + s * 0.07), 0.62, 0.66, m["steel"], xf=xf)
        Y = lambda d: ys + s * d                                                         # depth out of this face
        for j, aj in enumerate((-0.36, 0.36)):                                          # two nozzles per face (photo 59)
            box(g, aj - 0.08, aj + 0.08, min(Y(-0.005), Y(0.07)), max(Y(-0.005), Y(0.07)), 0.36, 0.7, m["dark"], xf=xf)  # holster
            box(g, aj - 0.085, aj + 0.085, min(Y(0.06), Y(0.08)), max(Y(0.06), Y(0.08)), 0.66, 0.72, m["dark"], xf=xf)   # lip
            grip = m["green"] if j in nozzle_green else m["rubber"]
            extend(g, tube([xf((aj, Y(0.035), 0.46)), xf((aj, Y(0.04), 0.64)), xf((aj, Y(0.08), 0.73))], 0.014, 8, 0),
                   m["steel"])                                                           # spout (in the holster)
            box(g, aj - 0.034, aj + 0.034, min(Y(0.07), Y(0.18)), max(Y(0.07), Y(0.18)), 0.68, 0.79, m["steel"], xf=xf)  # body
            box(g, aj - 0.036, aj + 0.036, min(Y(0.09), Y(0.17)), max(Y(0.09), Y(0.17)), 0.79, 0.81, grip, xf=xf)  # top cap
            extend(g, tube([xf((aj, Y(0.16), 0.74)), xf((aj, Y(0.22), 0.64)), xf((aj, Y(0.24), 0.5))], 0.026, 10, 0),
                   grip)                                                                 # handle grip
            box(g, aj - 0.012, aj + 0.012, min(Y(0.09), Y(0.23)), max(Y(0.09), Y(0.23)), 0.59, 0.61, m["steel"], xf=xf)  # guard
            box(g, aj - 0.01, aj + 0.01, min(Y(0.11), Y(0.17)), max(Y(0.11), Y(0.17)), 0.61, 0.68, m["steel"], xf=xf)    # lever
            sx = 1 if aj > 0 else -1                                                     # hose (photos 56 / 61): small black
            xp, yp, zp_ = sx * 0.63, s * 0.2, 2.12                                       # retractor pulley at the upper side
            box(g, min(sx * 0.555, sx * 0.6), max(sx * 0.555, sx * 0.6), yp - 0.02, yp + 0.02, zp_ - 0.02, zp_ + 0.02,
                m["dark"], xf=xf)                                                        # pulley arm
            pul = lambda q, xp=xp, yp=yp: xf((xp + q[1], yp + q[2], zp_ + q[0]))         # wheel in the x-z plane
            cylinder(g, 0, 0, -0.025, 0.025, 0.09, 18, m["rubber"], xf=pul)
            cylinder(g, 0, 0, -0.032, 0.032, 0.03, 10, m["grey"], xf=pul)
            P0, P3 = (xp + sx * 0.09, yp, zp_), (aj, Y(0.25), 0.48)                      # hangs down the side edge, small
            P1 = (xp + sx * 0.1, yp + s * 0.04, 0.7)                                      # sag near the island top, into
            P2 = (aj + sx * 0.12, Y(0.32), 0.12)                                         # the end of the grip
            hose = [tuple((1 - t) ** 3 * P0[i] + 3 * (1 - t) ** 2 * t * P1[i] + 3 * (1 - t) * t * t * P2[i] + t ** 3 * P3[i]
                          for i in range(3)) for t in (i_ / 16 for i_ in range(17))]
            extend(g, tube([xf(q) for q in hose], 0.016, 8, 0), m["rubber"])
    for s in (-1, 1):                                                                   # side panels with product labels
        pq((s * 0.556, 0.0, 0.47), (0, s, 0), 0.5, 0.7, m["side"])
