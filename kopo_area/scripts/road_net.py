"""Seamless road network surface (user 2026-12-16: "mending buat jalan lagi dari awal, jadi ga putus-putus").

Every road piece adds flat 2D bands (class, road id). One constrained Delaunay overlay of all bands
(mathutils.geometry.delaunay_2d_cdt) splits the plane wherever they overlap and each triangle takes the highest-priority
class covering it, so junction mouths, corners and islands come out of the union instead of being stitched by hand.
Heights: carriageway 0, kerb / walk / median KERB_H, verge KERB_H where it touches a raised class, else 0. Vertical faces
wherever neighbouring classes differ in height (kerb fronts); collision walls along the outer edge of the paved area."""
import math
from mathutils.geometry import delaunay_2d_cdt

PRIO = {"verge": 0, "walk": 1, "median": 2, "kerb": 3, "asphalt": 4, "concrete": 5, "island": 6}   # island: roundabout centre
CAR = ("asphalt", "concrete")
RAISED = ("kerb", "walk", "median", "island")
SLOT = {"verge": "ground_dirt_grass", "median": "turf_green", "island": "turf_green", "walk": "sidewalk_andesite", "kerb": "curb_painted",
        "asphalt": "asphalt", "concrete": "toll_rigid_pavement"}


def resample(pl, step):
    out = []
    for a, b in zip(pl, pl[1:]):
        L = math.dist(a, b)
        out += [(a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L) for t in [k * step for k in range(int(L / step) + 1)]
                if t < L - 1e-6]
    return out + [tuple(pl[-1])]


def normals(pts, w=3):
    """Right-of-travel normals from a wide tangent (k +- w): no folded quads at kinks."""
    out = []
    for k in range(len(pts)):
        a, b = pts[max(0, k - w)], pts[min(len(pts) - 1, k + w)]
        L = math.dist(a, b) or 1.0
        out.append(((b[1] - a[1]) / L, -(b[0] - a[0]) / L))
    return out


class Net:
    def __init__(self):
        self.q = []                                                 # (class, road id, 4 xy corners)

    def quad(self, cls, rid, a, b, c, d):
        area = ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) +
                (c[0] - a[0]) * (d[1] - a[1]) - (c[1] - a[1]) * (d[0] - a[0]))
        if abs(area) < 1e-3:
            return
        self.q.append((cls, rid, [a, b, c, d] if area > 0 else [d, c, b, a]))

    def road(self, rid, pl, half, walk=1.5, verge=3.0, kerb=0.2, cls="asphalt", step=2.0):
        """Road along polyline pl: carriageway +-half, then kerb, walk, verge on both sides. -> samples, normals"""
        pts = resample(pl, step)
        nv = normals(pts)
        bands = [(cls, -half, half)]
        for sg in (-1, 1):
            o = half
            for c_, w in (("kerb", kerb), ("walk", walk), ("verge", verge)):
                if w > 0:
                    bands.append((c_, sg * o, sg * (o + w)))
                    o += w
        P = lambda k, o: (pts[k][0] + nv[k][0] * o, pts[k][1] + nv[k][1] * o)
        for k in range(len(pts) - 1):
            for c_, o0, o1 in bands:
                self.quad(c_, rid, P(k, o0), P(k + 1, o0), P(k + 1, o1), P(k, o1))
        return pts, nv


class Surface:
    """Overlay result: Geos per material + owner lookup for markings."""

    def __init__(self, net, Geo, kerb_h, zf=None, seam=None, zv=None, kslot=None):
        """zf(rid, xy) -> base height of road rid at xy (None: everything at 0). seam(A, B): open boundary edge (joins a
        road of another network, e.g. a bridge deck): no wall, no drop face. zv(rid, xy): verge height away from the
        paved area (embankments; None: ground). kslot(A, B): material for the kerb face on edge A-B (None: curb_painted)."""
        zf = zf or (lambda rid, p: 0.0)
        self.kslot = kslot
        V, F, C = [], [], []
        for cls, rid, q in net.q:
            F.append(tuple(range(len(V), len(V) + 4)))
            V += q
            C.append((cls, rid))
        vo, _, fo, _, _, _ = delaunay_2d_cdt(V, [], F, 1, 1e-4, True)
        # classify by the triangle centroid inside the input bands (CDT's orig_faces leak through thin slivers)
        qgrid = {}
        for k, (cls, rid, q) in enumerate(net.q):
            xs, ys = [p[0] for p in q], [p[1] for p in q]
            for gx in range(int(math.floor(min(xs) / 5)), int(math.floor(max(xs) / 5)) + 1):
                for gy in range(int(math.floor(min(ys) / 5)), int(math.floor(max(ys) / 5)) + 1):
                    qgrid.setdefault((gx, gy), []).append(k)

        def inside(p, q):                                           # crossing test, any simple 4-gon
            c = False
            for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
                if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) * (bx - ax) / (by - ay):
                    c = not c
            return c
        tris, cls_t, own_t, rid_t = [], [], [], []
        for f in fo:
            if len(f) != 3:
                continue
            m_ = self._centroid(vo, f)
            o = [k for k in qgrid.get((int(math.floor(m_[0] / 5)), int(math.floor(m_[1] / 5))), ()) if inside(m_, net.q[k][2])]
            if not o:
                continue
            kw = max(o, key=lambda k: PRIO[C[k][0]])
            tris.append(tuple(f))
            cls_t.append(C[kw][0])
            rid_t.append(C[kw][1])
            own_t.append({C[k][1] for k in o if C[k][0] in CAR})
        raised_v = {v for t, c in zip(tris, cls_t) if c in RAISED for v in t}

        pz = {}                                                     # carriageway height per vertex (first owner wins)
        for k, (t, c) in enumerate(zip(tris, cls_t)):
            if c in CAR:
                for v in t:
                    pz.setdefault(v, zf(rid_t[k], vo[v]))

        def zt(k, v):                                               # height of vertex v in triangle k
            c, rid = cls_t[k], rid_t[k]
            if c == "verge" and v not in raised_v:
                if v in pz:
                    return pz[v]                                    # verge edge on the carriageway: same height
                return zv(rid, vo[v]) if zv else 0.0                # outer verge: embankment slope / ground
            return zf(rid, vo[v]) + (kerb_h if c != "asphalt" and c != "concrete" else 0.0)
        self.road, self.kerb, self.walk, self.grass, self.wall = (
            Geo(["asphalt", "toll_rigid_pavement"]), Geo(["curb_painted", "toll_island_kerb"]), Geo(["sidewalk_andesite"]),
            Geo(["ground_dirt_grass", "turf_green"]), Geo(["collision_invisible"]))
        geo = {"asphalt": self.road, "concrete": self.road, "kerb": self.kerb, "walk": self.walk, "median": self.grass,
               "island": self.grass, "verge": self.grass}
        edges = {}
        ZT = [{v: zt(k, v) for v in t} for k, t in enumerate(tris)]
        for k, (t, c) in enumerate(zip(tris, cls_t)):
            a, b, d = (tuple(vo[v]) for v in t)
            if (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) < 0:
                t = (t[0], t[2], t[1])
            geo[c].tri(SLOT[c], *((vo[v][0], vo[v][1], ZT[k][v]) for v in t))
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                edges.setdefault((min(e), max(e)), []).append(k)
        paved = CAR + ("kerb", "walk")
        self.edges = []                                             # outer paved edges (A, B, zA, zB, rid): guardrails
        for (va, vb), ks in edges.items():
            A, B = tuple(vo[va]), tuple(vo[vb])
            L = math.dist(A, B)
            if len(ks) == 2:
                c1, c2 = cls_t[ks[0]], cls_t[ks[1]]
                if c1 == c2:
                    continue
                za, zb = (ZT[ks[0]][va], ZT[ks[0]][vb]), (ZT[ks[1]][va], ZT[ks[1]][vb])
                if max(abs(za[0] - zb[0]), abs(za[1] - zb[1])) > 1e-3:
                    lo = ks[0] if za[0] + za[1] < zb[0] + zb[1] else ks[1]
                    self._vert(A, B, min(za[0], zb[0]), min(za[1], zb[1]), max(za[0], zb[0]), max(za[1], zb[1]),
                               self._centroid(vo, tris[lo]), "kerb" if CAR[0] in (c1, c2) or CAR[1] in (c1, c2) else "verge", L)
                if (c1 in paved) != (c2 in paved):                  # paved meets verge: wall
                    kp = ks[0] if c1 in paved else ks[1]
                    self._wall(A, B, ZT[kp][va], ZT[kp][vb])
                    self.edges.append((A, B, ZT[kp][va], ZT[kp][vb], rid_t[kp]))
            else:
                c = cls_t[ks[0]]
                if seam and seam(A, B):
                    continue
                if c in RAISED or c == "verge":                     # drop to the ground, facing out
                    h0, h1 = ZT[ks[0]][va], ZT[ks[0]][vb]
                    if h0 > 1e-3 or h1 > 1e-3:
                        cen_ = self._centroid(vo, tris[ks[0]])
                        out = (2 * (A[0] + B[0]) / 2 - cen_[0], 2 * (A[1] + B[1]) / 2 - cen_[1])
                        self._vert(A, B, 0.0, 0.0, h0, h1, out, c, L)
                if c in paved:
                    self._wall(A, B, ZT[ks[0]][va], ZT[ks[0]][vb])
                    self.edges.append((A, B, ZT[ks[0]][va], ZT[ks[0]][vb], rid_t[ks[0]]))
        # owner lookup for markings: 10 m grid of carriageway triangles
        self.grid = {}
        for t, c, own in zip(tris, cls_t, own_t):
            if c not in CAR:
                continue
            P = [tuple(vo[v]) for v in t]
            xs, ys = [p[0] for p in P], [p[1] for p in P]
            for gx in range(int(math.floor(min(xs) / 10)), int(math.floor(max(xs) / 10)) + 1):
                for gy in range(int(math.floor(min(ys) / 10)), int(math.floor(max(ys) / 10)) + 1):
                    self.grid.setdefault((gx, gy), []).append((P, own))
        print("NET bands", len(net.q), "tris", len(tris))

    @staticmethod
    def _centroid(vo, t):
        return (sum(vo[v][0] for v in t) / 3, sum(vo[v][1] for v in t) / 3)

    def _vert(self, A, B, z0a, z0b, z1a, z1b, towards, cls, L):
        """Vertical face on edge A-B from z0 up to z1, facing the point `towards`."""
        n = (B[1] - A[1], -(B[0] - A[0]))                           # right of A->B
        if n[0] * (towards[0] - A[0]) + n[1] * (towards[1] - A[1]) < 0:   # quad A,B,B^,A^ faces right of A->B: swap
            A, B, z0a, z0b, z1a, z1b = B, A, z0b, z0a, z1b, z1a
        g = self.kerb if cls in ("kerb", "walk") else self.grass
        sl = SLOT["kerb"] if g is self.kerb else SLOT["verge"]
        if g is self.kerb and self.kslot:
            sl = self.kslot(A, B) or sl
        g.quad(sl, (*A, z0a), (*B, z0b), (*B, z1b), (*A, z1a),
               [(0, z0a), (L, z0b), (L, z1b), (0, z1a)])

    def _wall(self, A, B, za=0.0, zb=0.0):
        self.wall.quad("collision_invisible", (*A, za - 1.0), (*B, zb - 1.0), (*B, zb + 3.0), (*A, za + 3.0))
        self.wall.quad("collision_invisible", (*A, za + 3.0), (*B, zb + 3.0), (*B, zb - 1.0), (*A, za - 1.0))

    def owners(self, p):
        """Road ids owning the carriageway at p (empty: not on a carriageway)."""
        for P, own in self.grid.get((int(math.floor(p[0] / 10)), int(math.floor(p[1] / 10))), ()):
            (ax, ay), (bx, by), (cx, cy) = P
            d1 = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
            d2 = (cx - bx) * (p[1] - by) - (cy - by) * (p[0] - bx)
            d3 = (ax - cx) * (p[1] - cy) - (ay - cy) * (p[0] - cx)
            if (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0):
                return own
        return set()

    def clip_marks(self, g, rid):
        """Drop marking faces of road `rid` that lie on another road's carriageway (junction mouths) or off the asphalt."""
        keep = [k for k, f in enumerate(g.f)
                if rid in self.owners((sum(g.v[i][0] for i in f) / len(f), sum(g.v[i][1] for i in f) / len(f)))]
        g.f, g.mi = [g.f[k] for k in keep], [g.mi[k] for k in keep]
        return g
