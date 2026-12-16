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
