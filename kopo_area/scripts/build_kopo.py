"""
build_kopo.py: Kopo Area phase 1 (user 2026-10-16: drivable road first, buildings later).
Route GT Kopo -> Kopo Sayati -> Taman Kopo Indah 1 / 2 / 3 -> RS Maranatha (data/widths/route.json), cross-sections from
data/widths/widths.json (edit there, rebuild). Flat ground (z 0) for now.

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/build_kopo.py [-- --export]

Builds output/kopo_area.blend:
  1ROAD_KOPO (asphalt), 1KERB_KOPO (kerbs, median kerbs), 1SIDEWALK_KOPO (walks + median top), 1GRASS_KOPO (verges,
  ground), MARKINGS_KOPO (lane / edge lines), TOLL_PLAZA (booths + canopy at the OSM booth nodes), BARRIERS (plastic
  water barriers across every side-road mouth: Wahid Hasyim, Cibolerang, Sukamenak ...), 1WALL_KOPO (invisible
  walls behind the walks), AC_START_n / AC_PIT_n / AC_HOTLAP_START_0 spawn empties (local -Y = forward).
--export also writes output/ac_export_kopo/kopo_area.fbx (+ .fbx.ini, texture/) and the track folder
output/ac_track/kopo_area (data/surfaces.ini, map.ini, map.png, ui/ui_track.json); the user saves the KN5 in ksEditor.
"""
import json
import math
import os
import shutil
import sys
import xml.etree.ElementTree as ET

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAM = os.path.join(os.path.dirname(ROOT), "bandung_asia_afrika")          # shared materials / textures / helpers
sys.path.insert(0, os.path.join(BAM, "scripts"))
sys.path.insert(0, os.path.join(BAM, "scripts", "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_mesh import create_shared_mesh  # noqa: E402
from material_generator import build_material  # noqa: E402
from texture_generator import write_png  # noqa: E402

CAT = json.load(open(os.path.join(BAM, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
TEX = os.path.join(BAM, "assets", "textures")
O = (-6.9556, 107.5800)
C = math.cos(math.radians(O[0]))
STEP = 2.0
# exit link upstream of the route start, back toward Tol Padaleunyi (OSM w1334970305 head + w46141320 reversed, local m)
APPROACH_PL = [(-1.3, 5.2), (-15, 18), (-30, 37), (-49, 51), (-105, 87), (-123, 100), (-140, 112), (-158, 120), (-177, 128),
               (-193, 133), (-211, 136), (-229, 138), (-247, 138), (-263, 139), (-279, 139)]
APPROACH = sum(math.dist(a, b) for a, b in zip(APPROACH_PL, APPROACH_PL[1:]))     # ~320 m of exit link before s 0
GATE_XY = (31.0, -4.5)               # Gerbang Tol Kopo 1 booth line (OSM toll_booth nodes, local m)
GATE_PLAZA = (-40.0, 45.0)           # plaza (full 27.8 m width) relative to the gate along the route
GATE_TAPER = 30.0                    # satellite: the exit link keeps its width until ~70 m before the booths
GT2_XY = (-59.0, 41.0)               # Gerbang Tol Kopo 2 (entry) booth, OSM n5348639901
ENTRY_W = 7.5                        # entry link: 2 lanes (SV 2026 p04 / p07 / p09)
# Kopo Sayati T "depan showroom" (SV 2026-11 data/streetview/junction, Esri data/widths/junction_sat.png): the exit link
# turns right to Miko Mall, Kopo Sayati goes on north to Cibolerang; island + link lane to the westbound carriageway inside
JUNC = (241.0, -154.0)               # OSM island zig-zag centre (the route used to fold here)
JUNC_R = 10.0                        # centreline radius of the right turn
KS_MID = 4.25                        # Kopo Sayati mapped as two one-ways for 130 m: drive on their midline
KS_JOIN = (152.0, -271.0)            # ... where they become one two-way line again
STUB = [(242.6, -132.7), (262.6, -102.2), (282.6, -71.8)]       # Kopo Sayati north (to Cibolerang), midline = SV panos
                                                                  # junction_left_cibolerang / from_cibolerang (left lane) moved
                                                                  # 3.5 m to the centre; stub_start extends it into the turn
STUB_HALF = 7.0
KS_T = (236.8, -154.0)               # Kopo Sayati midline at the T (stub_start)
LINK_XY = (214.0, -183.0)            # westbound link leaves Kopo Sayati here (OSM w570831182)
# Paved gore where the U-turn leaves the exit road (traced on the Esri tiles, SV uturn_from_exit): a striped band along the
# exit road edge (bars square to it) and the hatched triangle down to the westbound kerb. (quad, stripe direction, gap m)
GORE = [([(116.4, -61.4), (132.0, -65.1), (122.0, -67.8), (116.4, -65.5)], (0.546, 0.837), 1.2),
        ([(116.4, -65.5), (122.0, -67.8), (121.0, -84.4), (108.4, -72.2)], (0.9, 0.43), 1.6)]
TKI_S = 1580.0                       # widths.json: Taman Kopo Indah from here on
MAIN_HW = ("primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link")
UTURN_WAY = "166752488"              # OSM U-turn loop beside the dual road
WB_END_S = 250.0                     # westbound carriageway starts here (widths.json s)
KERB_H, KERB_W, VERGE = 0.15, 0.2, 3.0
BARRIER = [(-0.23, 0.0), (0.23, 0.0), (0.21, 0.24), (0.13, 0.32), (0.13, 0.72), (0.09, 0.8), (-0.09, 0.8), (-0.13, 0.72),
           (-0.13, 0.32), (-0.21, 0.24)]
MAT = {}


def mat(n):
    if n not in MAT:
        MAT[n] = build_material(n, CAT[n], TEX)
    return MAT[n]


class Geo:
    def __init__(self, slots):
        self.slots, self.v, self.f, self.uv, self.mi = slots, [], [], [], []

    def quad(self, slot, a, b, c, d, uvs=None):
        i = len(self.v)
        self.v += [a, b, c, d]
        self.uv += uvs or self._uv((a, b, c, d))
        self.f.append((i, i + 1, i + 2, i + 3))
        self.mi.append(self.slots.index(slot))

    def tri(self, slot, a, b, c, uvs=None):
        i = len(self.v)
        self.v += [a, b, c]
        self.uv += uvs or self._uv((a, b, c))
        self.f.append((i, i + 1, i + 2))
        self.mi.append(self.slots.index(slot))

    @staticmethod
    def _uv(P):
        """Default UVs: planar xy for flat faces, (along the face, z) for steep ones (walls, piers, abutments)."""
        e1 = [P[1][k] - P[0][k] for k in range(3)]
        e2 = [P[-1][k] - P[0][k] for k in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        L = math.sqrt(sum(v * v for v in n)) or 1.0
        if len(P[0]) < 3 or abs(n[2]) / L > 0.5:
            return [(p[0], p[1]) for p in P]
        h = math.hypot(n[0], n[1]) or 1.0
        tx, ty = -n[1] / h, n[0] / h                                # horizontal direction in the face
        return [(p[0] * tx + p[1] * ty, p[2]) for p in P]

    def obj(self, name, props=None):
        if not self.f:
            return None
        me = create_shared_mesh(name + "_MESH", {"verts": self.v, "faces": self.f, "uvs": self.uv, "material_indices": self.mi},
                                [mat(s) for s in self.slots])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        for k, v in (props or {}).items():
            o[k] = v
        return o


# ----------------------------------------------------------------------------- route + sections
def load_route():
    R = json.load(open(os.path.join(ROOT, "data", "widths", "route.json")))
    pl = R["polyline"]
    pl = APPROACH_PL[::-1] + [tuple(p) for p in pl[1:]]             # drive in along the curved exit link (user 2026-12-16)
    pl = fix_junction(pl)
    pts, acc = [], 0.0                                              # resample every STEP m
    for a, b in zip(pl, pl[1:]):
        L = math.dist(a, b)
        t = 0.0
        while t < L:
            pts.append((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L))
            t += STEP
        acc += L
    pts.append(tuple(pl[-1]))
    for _ in range(3):                                              # smooth OSM kinks (keep the ends)
        pts = [pts[0]] + [((pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4, (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4)
                          for i in range(1, len(pts) - 1)] + [pts[-1]]
    return pts


def fix_junction(pl):
    """Kopo Sayati T: drop the OSM island zig-zag, move the southbound one-way line to the road midline and round the
    right turn with JUNC_R (the old polyline folded the road mesh here, user 2026-12-16)."""
    near = [k for k, p in enumerate(pl) if math.dist(p, JUNC) < 14.0]
    k0, k1 = near[0] - 1, near[-1] + 1
    kj = min(range(k1, len(pl)), key=lambda k: math.dist(pl[k], KS_JOIN))
    out = list(pl)
    for k in range(k1, kj):                                         # shift right of travel, fading out at KS_JOIN
        d = (pl[k + 1][0] - pl[k][0], pl[k + 1][1] - pl[k][1])
        L = math.hypot(*d)
        f = KS_MID * min(1.0, math.dist(pl[k], KS_JOIN) / 15.0)
        out[k] = (pl[k][0] + d[1] / L * f, pl[k][1] - d[0] / L * f)
    unit = lambda a, b: ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
    d1, d2 = unit(out[k0 - 1], out[k0]), unit(out[k1], out[k1 + 1])
    a, b = out[k0], out[k1]                                         # corner = intersection of the two legs
    den = d1[0] * d2[1] - d1[1] * d2[0]
    u = ((b[0] - a[0]) * d2[1] - (b[1] - a[1]) * d2[0]) / den
    X = (a[0] + d1[0] * u, a[1] + d1[1] * u)
    th = math.acos(max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1])))
    T = JUNC_R * math.tan(th / 2)
    S = (X[0] - d1[0] * T, X[1] - d1[1] * T)
    cc = (S[0] + d1[1] * JUNC_R, S[1] - d1[0] * JUNC_R)              # centre on the right (right turn)
    a0 = math.atan2(S[1] - cc[1], S[0] - cc[0])
    n = max(2, int(JUNC_R * th / STEP))
    arc = [(cc[0] + JUNC_R * math.cos(a0 - th * j / n), cc[1] + JUNC_R * math.sin(a0 - th * j / n)) for j in range(n + 1)]
    E = arc[-1]
    rest = [p for p in out[k1:] if (p[0] - E[0]) * d2[0] + (p[1] - E[1]) * d2[1] > 1.0]   # points past the arc end
    return out[:k0 + 1] + arc + rest


def section_at(s, segs, blend=25.0):
    """(cw, median, sidewalk, dual) at s; linear blend over `blend` m around segment changes."""
    def raw(seg):
        cw = seg["carriageway_m"]
        dual = isinstance(cw, list)
        m = seg["median_m"] if dual else 0.0
        pr = seg.get("median_profile")                              # [[s, m], ...]: island / median width along s
        if dual and pr:
            s_ = min(max(s, pr[0][0]), pr[-1][0])
            k = next(j for j in range(len(pr) - 1) if pr[j][0] <= s_ <= pr[j + 1][0])
            (s0, m0), (s1, m1) = pr[k], pr[k + 1]
            m = m0 + (m1 - m0) * (s_ - s0) / ((s1 - s0) or 1.0)
        return (cw[0] if dual else cw / 2.0, m, seg["sidewalk_m"][0], dual)
    for i, seg in enumerate(segs):
        if seg["s"][0] <= s < seg["s"][1] or i == len(segs) - 1:
            a = raw(seg)
            if i + 1 < len(segs) and s > seg["s"][1] - blend and raw(segs[i + 1])[3] == a[3]:
                b = raw(segs[i + 1])
                t = (s - (seg["s"][1] - blend)) / blend * 0.5
                return tuple(a[k] + (b[k] - a[k]) * t for k in range(3)) + (a[3],)
            if i > 0 and s < seg["s"][0] + blend and raw(segs[i - 1])[3] == a[3]:
                b = raw(segs[i - 1])
                t = 0.5 - (s - seg["s"][0]) / blend * 0.5
                return tuple(a[k] + (b[k] - a[k]) * t for k in range(3)) + (a[3],)
            return a


def build_road(pts, segs):
    n = len(pts)
    norm, s_of = [], []
    acc = 0.0
    for i in range(n):
        a, b = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        norm.append((dy / L, -dx / L))                              # right of travel
        if i:
            acc += math.dist(pts[i - 1], pts[i])
        s_of.append(acc)
    import toll_gate as tg
    ig = min(range(n), key=lambda i: math.dist(pts[i], GATE_XY))
    sg_ = s_of[ig]

    s_dual = next(sg["s"][0] for sg in segs if sg["s"][0] > 0 and isinstance(sg["carriageway_m"], list))
    r_dual = s_dual + APPROACH - sg_                                # downstream taper ends where the dual road starts
    half_dual = section_at(s_dual, segs)[0] / 2                     # its exit carriageway, centred on the OSM line

    def sec(s):
        base = section_at(s - APPROACH, segs)
        r = s - sg_
        plaza = (tg.HALF, 0.0, 1.5, False)
        if GATE_PLAZA[0] <= r <= GATE_PLAZA[1]:
            return plaza
        if r > GATE_PLAZA[1]:
            t_, half_b = (r - GATE_PLAZA[1]) / (r_dual - GATE_PLAZA[1]), half_dual
        else:
            t_, half_b = (GATE_PLAZA[0] - r) / GATE_TAPER, base[0]
        if t_ >= 1.0:
            return base
        return (plaza[0] + (half_b - plaza[0]) * t_, 0.0, base[2], False)
    secs = [sec(s) for s in s_of]
    # centreline: the OSM line of a dual road is the left (travel-side) carriageway; the road centre sits to its right
    cen = [(p[0] + nv[0] * ((cw + m) / 2 if d else 0.0), p[1] + nv[1] * ((cw + m) / 2 if d else 0.0))
           for p, nv, (cw, m, sw, d) in zip(pts, norm, secs)]
    from road_net import Net
    net, mark = Net(), Geo(["road_paint_white"])

    def P(i, off, z):
        return (cen[i][0] + norm[i][0] * off, cen[i][1] + norm[i][1] * off, z)

    # offsets are pairs (at i, at i + 1) so edges follow width changes (no staircase in the tapers)
    def strip(g, slot, i, o0, o1, z0, z1, uv=True):
        o0, o1 = np.broadcast_to(o0, 2), np.broadcast_to(o1, 2)
        if np.all(abs(o1 - o0) < 0.02):
            return
        a, b, c, d = P(i, o0[0], z0), P(i, o1[0], z1), P(i + 1, o1[1], z1), P(i + 1, o0[1], z0)
        if o1[0] < o0[0]:
            a, b, c, d = b, a, d, c
            o0, o1 = o1, o0
        g.quad(slot, a, d, c, b, [(o0[0], s_of[i]), (o0[1], s_of[i + 1]), (o1[1], s_of[i + 1]), (o1[0], s_of[i])] if uv else None)

    def band(cls, i, o0, o1):                                       # network band (road id 0) between offsets o0, o1
        o0, o1 = np.broadcast_to(o0, 2), np.broadcast_to(o1, 2)
        if np.all(abs(o1 - o0) < 0.02):
            return
        net.quad(cls, 0, P(i, o0[0], 0)[:2], P(i + 1, o0[1], 0)[:2], P(i + 1, o1[1], 0)[:2], P(i, o1[0], 0)[:2])
    i_seam, i_w = seam(secs, ig), junction_idx(cen, s_of)
    for i in range(n - 1):
        cw, m, sw, d = secs[i]
        # entry seam (dual starts) / westbound start (dual ends): cen shifts, left edge stays put, right side: entry / link
        jump = secs[i + 1][3] != d and (i == i_seam - 1 or i == i_w - 1)
        j = i if secs[i + 1][3] != d and not jump else i + 1        # other dual switches: keep i's section (as before)
        cw2, m2, sw2 = (np.array([secs[i][k], secs[j][k]]) for k in range(3))
        h = m2 / 2
        e = h + cw2                                                 # carriageway outer edge (offset)
        for sg in ((-1,) if jump else (-1, 1)):
            sep = sg > 0 and i < i_seam                             # right of the exit link: separator, entry link beyond
            band("concrete" if -110 < s_of[i] - sg_ < 185 else "asphalt", i, sg * h, sg * e)   # rigid pavement to ~x 185 (SV dual_*)
            band("kerb", i, sg * e, sg * (e + KERB_W))
            if not sep:
                band("walk", i, sg * (e + KERB_W), sg * (e + KERB_W + sw2))
                band("verge", i, sg * (e + KERB_W + sw2), sg * (e + KERB_W + sw2 + VERGE))
            # markings: solid edge line 0.3 m inside the kerb, dashed lane lines (clipped at junction mouths later)
            strip(mark, "road_paint_white", i, sg * (e - 0.45), sg * (e - 0.3), 0.012, 0.012, uv=False)
            if m > 0.4 and abs(s_of[i] - sg_) > 80:
                strip(mark, "road_paint_white", i, sg * (h + 0.3), sg * (h + 0.45), 0.012, 0.012, uv=False)
                if (s_of[i] % 8.0) < 3.0:
                    strip(mark, "road_paint_white", i, sg * (h + cw2 / 2 - 0.06), sg * (h + cw2 / 2 + 0.06), 0.012, 0.012, uv=False)
        sw_ = s_of[i] - APPROACH
        if jump and i == i_seam - 1:                                # seam step: right half of the exit road -> its new edge
            band("concrete", i, (0.0, -h[1]), (cw, -h[1]))
            band("kerb", i, (cw, -h[1]), (cw + KERB_W, -h[1]))
        if m > 0.4:                                                 # grass island / median (the OSM U-turn loop crosses it)
            band("median", i, -h, h)
        elif (s_of[i] % 8.0) < 3.0 and abs(s_of[i] - sg_) > 80 and not jump:   # undivided: dashed centre + lane lines
            for o in ((0.0,) if cw < 5.5 else (0.0, -cw2 / 2, cw2 / 2)):
                strip(mark, "road_paint_white", i, o - 0.06, o + 0.06, 0.012, 0.012, uv=False)
    for poly, dv, gap in GORE:                                      # paved gore at the U-turn: white outline + stripes
        net.quad("concrete", 0, *poly)
        cx, cy = sum(p[0] for p in poly) / 4, sum(p[1] for p in poly) / 4
        for p0, p1 in zip(poly, poly[1:] + poly[:1]):
            if {p0, p1} == {GORE[0][0][3], GORE[0][0][2]}:          # shared edge between the two parts
                continue
            L = math.dist(p0, p1)
            n_ = ((p1[1] - p0[1]) / L, -(p1[0] - p0[0]) / L)
            if n_[0] * (cx - p0[0]) + n_[1] * (cy - p0[1]) < 0:
                n_ = (-n_[0], -n_[1])
            q = [(p0[0] + n_[0] * o, p0[1] + n_[1] * o, 0.012) for o in (0.1, 0.25)]
            q += [(p1[0] + n_[0] * o, p1[1] + n_[1] * o, 0.012) for o in (0.25, 0.1)]
            mark.quad("road_paint_white", *ccw(q))
        L = math.hypot(*dv)
        u, w = (dv[0] / L, dv[1] / L), (-dv[1] / L, dv[0] / L)
        pr = [p[0] * w[0] + p[1] * w[1] for p in poly]
        for o in np.arange(min(pr) + gap / 2, max(pr), gap):        # stripe = line u at offset o, clipped to the convex quad
            ts = []
            for p0, p1 in zip(poly, poly[1:] + poly[:1]):
                d0, d1 = p0[0] * w[0] + p0[1] * w[1] - o, p1[0] * w[0] + p1[1] * w[1] - o
                if (d0 < 0) != (d1 < 0):
                    f = d0 / (d0 - d1)
                    x_, y_ = p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f
                    ts.append(x_ * u[0] + y_ * u[1])
            if len(ts) < 2 or max(ts) - min(ts) < 0.8:
                continue
            t0, t1 = min(ts) + 0.3, max(ts) - 0.3
            P_ = lambda t, e: (u[0] * t + w[0] * (o + e), u[1] * t + w[1] * (o + e), 0.012)
            mark.quad("road_paint_white", *ccw([P_(t0, -0.25), P_(t1, -0.25), P_(t1, 0.25), P_(t0, 0.25)]))
    return cen, norm, s_of, secs, net, mark, ig


def stub_line():
    """Kopo Sayati north midline: from 10 m inside the turn (KS_T = SV junction_right_miko moved 3.5 m to the centre, so
    the outer corner is the open mouth it is in real life) to Cibolerang."""
    L = math.dist(KS_T, STUB[0])
    return [(KS_T[0] - (STUB[0][0] - KS_T[0]) * 10.0 / L, KS_T[1] - (STUB[0][1] - KS_T[1]) * 10.0 / L), KS_T] + STUB


def junction_idx(cen, s_of):
    """First route sample of the single road after the dual (the westbound carriageway starts there)."""
    return next(i for i in range(len(s_of)) if s_of[i] - APPROACH >= WB_END_S)


def ccw(q):
    a = sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(q, q[1:] + q[:1]))
    return q if a > 0 else q[::-1]


def seam(secs, ig):
    """First sample after GT Kopo 1 where the road is dual: there the entry link joins the westbound carriageway."""
    return next(i for i in range(ig, len(secs)) if secs[i][3])


def build_approach_fence(cen, norm, s_of, secs, ig):
    """Exit link up to 22 m before GT Kopo 1, along the curved road edges (a / c / d.jpg): right = yellow-black chevron
    jersey + grey panel fence with blue posts and a corrugated roof leaning out (it screens the entry carriageway);
    left = white panel wall."""
    g = Geo(["toll_jersey_chevron", "steel_painted_grey", "sign_blue", "zinc_corrugated", "plaster_white_aged"])
    s_end, i_seam = s_of[ig] - 22.0, seam(secs, ig)             # fence up to the booths (p06), jersey on to the seam (p04 / p05)

    def P(i, off, z):
        return (cen[i][0] + norm[i][0] * off, cen[i][1] + norm[i][1] * off, z)

    def edge(i):                                                    # back of the exit kerb at sample i
        cw, m, sw, d = secs[i]
        return m / 2 + cw + KERB_W

    def wall(i, o0, o1, z0, z1, sl, side=1):                        # thin box between samples i, i + 1, offsets from the edge
        L = s_of[i + 1] - s_of[i]
        e0, e1 = side * edge(i), side * edge(i + 1)
        for o, f in ((o0, -1), (o1, 1)):
            q = [P(i, e0 + o, z0), P(i + 1, e1 + o, z0), P(i + 1, e1 + o, z1), P(i, e0 + o, z1)]
            g.quad(sl, *(q if f > 0 else [q[1], q[0], q[3], q[2]]), [(0, z0), (L, z0), (L, z1), (0, z1)])   # t x z = +n
        g.quad(sl, P(i, e0 + o0, z1), P(i, e0 + o1, z1), P(i + 1, e1 + o1, z1), P(i + 1, e1 + o0, z1))      # up
    for i in range(i_seam - 3):
        e, e1 = edge(i), edge(i + 1)
        if s_of[i] > s_of[i_seam] - 28.0:                           # the grass island takes over (westbound split)
            break
        wall(i, 0.0, 0.6, 0.0, 0.9, "toll_jersey_chevron")
        if s_of[i] > s_of[ig]:
            continue
        wall(i, 0.6, 0.65, 0.9, 2.8, "steel_painted_grey")
        g.quad("zinc_corrugated", P(i, e + 0.7, 3.2), P(i + 1, e1 + 0.7, 3.2), P(i + 1, e1 + 2.2, 3.7), P(i, e + 2.2, 3.7),
               [(0, 0), (s_of[i + 1] - s_of[i], 0), (s_of[i + 1] - s_of[i], 1.6), (0, 1.6)])
        if i % 2 == 0:                                             # blue post (12 x 12 cm) every 4 m
            t = (-norm[i][1], norm[i][0])
            c = P(i, e + 0.62, 0.0)
            q = [(c[0] + norm[i][0] * a + t[0] * b, c[1] + norm[i][1] * a + t[1] * b) for a, b in
                 ((-0.06, -0.06), (0.06, -0.06), (0.06, 0.06), (-0.06, 0.06))]
            for k in range(4):
                g.quad("sign_blue", (*q[k], 0.9), (*q[(k + 1) % 4], 0.9), (*q[(k + 1) % 4], 3.25), (*q[k], 3.25))
        if s_of[i] < s_end:
            wall(i, -0.2, 0.0, 0.0, 2.2, "plaster_white_aged", side=-1)
    return g


def build_entry(net, cen, norm, s_of, secs, ig):
    """Entry link Jl. Kopo Sayati -> GT Kopo 2 -> Tol Padaleunyi (westbound, against the route) right of the exit road,
    beyond the separator (SV 2026 data/streetview/gt2 p04-p13, satellite data/widths/gt_plaza_sat.png): 2 lanes, concrete
    from ~50 m before GT Kopo 2, widening to its 3-lane plaza; at the seam it is the westbound half of the dual road.
    Offsets are from the OSM line (= cen where the road is single). Surface: network road id 1.
    -> markings Geo, GT2 frame (c, t), end mouth, corridor."""
    import toll_gate as tg
    i_seam = seam(secs, ig)
    i2 = min(range(i_seam), key=lambda i: math.dist(cen[i], GT2_XY))
    cw_s, m_s = secs[i_seam][0], secs[i_seam][1]
    sh = (cw_s + m_s) / 2                                         # dual road centre right of the OSM line
    o_in_s = sh + m_s / 2                                         # westbound carriageway edges at the seam
    W2P = 2 * tg.half(tg.GT2)

    def base(i):
        return (cen[i][0] - norm[i][0] * (sh if i >= i_seam else 0.0), cen[i][1] - norm[i][1] * (sh if i >= i_seam else 0.0))

    def offs(i):
        r = s_of[i2] - s_of[i]                                      # along the entry, from the GT2 booth line
        f = 0.0 if -30 <= r <= 20 else min(1.0, ((-30 - r) if r < -30 else (r - 20)) / 30.0)
        w_, o = W2P + (ENTRY_W - W2P) * f, secs[i][0] + KERB_W + 0.6
        k = min(1.0, (s_of[i_seam] - s_of[i]) / 45.0)                # blend into the westbound carriageway (smooth, Esri split)
        k = k * k * (3 - 2 * k)
        o = o_in_s + (o - o_in_s) * k
        w_ = cw_s + (w_ - cw_s) * k
        return o, o + w_, r
    mark = Geo(["road_paint_white"])
    O_ = [offs(i) for i in range(i_seam + 1)]

    def P(i, o, z):
        b_ = base(i)
        return (b_[0] + norm[i][0] * o, b_[1] + norm[i][1] * o, z)

    def strip(g, sl, i, k0, k1, z0, z1, uv=True):                    # k = (offset at i, offset at i + 1)
        g.quad(sl, P(i, k0[0], z0), P(i + 1, k0[1], z0), P(i + 1, k1[1], z1), P(i, k1[0], z1),
               [(k0[0], s_of[i]), (k0[1], s_of[i + 1]), (k1[1], s_of[i + 1]), (k1[0], s_of[i])] if uv else None)
    def band(cls, i, k0, k1):
        net.quad(cls, 1, P(i, k0[0], 0)[:2], P(i + 1, k0[1], 0)[:2], P(i + 1, k1[1], 0)[:2], P(i, k1[0], 0)[:2])
    for i in range(i_seam):
        (a0, b0, r), (a1, b1, _) = O_[i], O_[i + 1]
        band("concrete", i, (a0, a1), (b0, b1))                     # rigid pavement all along (SV dual_right, p04-p09)
        ek = lambda k: secs[k][0] / 2 if secs[k][3] else secs[k][0] + KERB_W
        e0, e1 = ek(i), ek(i + 1)                                   # exit carriageway kerb back (dual: its inner edge)
        if min(a0 - e0, a1 - e1) > 0.8:                              # westbound split: grass island between the two (Esri)
            band("median", i, (e0, e1), (a0 - KERB_W, a1 - KERB_W))
            band("kerb", i, (a0 - KERB_W, a1 - KERB_W), (a0, a1))
        band("kerb", i, (b0, b1), (b0 + KERB_W, b1 + KERB_W))
        band("verge", i, (b0 + KERB_W, b1 + KERB_W), (b0 + KERB_W + VERGE, b1 + KERB_W + VERGE))
        if not -20 <= r <= 14:                                      # edge lines (the gate draws its own lane lines)
            strip(mark, "road_paint_white", i, (a0 + 0.3, a1 + 0.3), (a0 + 0.45, a1 + 0.45), 0.012, 0.012, uv=False)
            strip(mark, "road_paint_white", i, (b0 - 0.45, b1 - 0.45), (b0 - 0.3, b1 - 0.3), 0.012, 0.012, uv=False)
        if abs(r) > 60 and (s_of[i] % 8.0) < 3.0 and i < i_seam - 15:
            c0, c1 = (a0 + b0) / 2, (a1 + b1) / 2
            strip(mark, "road_paint_white", i, (c0 - 0.06, c1 - 0.06), (c0 + 0.06, c1 + 0.06), 0.012, 0.012, uv=False)
    o2 = (O_[i2][0] + O_[i2][1]) / 2
    c2 = P(i2, o2, 0.0)[:2]
    L = math.dist(cen[i2 - 2], cen[i2 + 2])
    t2 = ((cen[i2 - 2][0] - cen[i2 + 2][0]) / L, (cen[i2 - 2][1] - cen[i2 + 2][1]) / L)   # entry travel = against the route
    dv = (cen[3][0] - cen[1][0], cen[3][1] - cen[1][1])
    Ld = math.hypot(*dv)
    mouth = {"c": P(1, (O_[1][0] + O_[1][1]) / 2, 0.0)[:2], "dir": (dv[0] / Ld, dv[1] / Ld), "w": O_[1][1] - O_[1][0] + 2 * KERB_W,
             "name": "entry link end"}
    corridor = [(P(i, (a + b) / 2, 0.0)[:2], (b - a) / 2 + 3.0) for i, (a, b, r) in enumerate(O_)]
    return mark, (c2, t2), mouth, corridor


def build_junction(net, cen, norm, s_of, secs):
    """Kopo Sayati T (SV 2026-11 data/streetview/junction, Esri junction_sat.png), as network roads:
    - id 2: north branch to Cibolerang, 14 m with kerbs + walks from inside the turn; orange water-barrier row on its centre
      line in front of the showroom (junction_showroom.jpg), closed at its end;
    - id 3: link from Kopo Sayati (northbound half) to the westbound carriageway (OSM w570831182). The island inside the
      turn is what the overlay leaves between it and the route.
    -> markings Geo, mouths, corridor [(xy, r)]."""
    mark = Geo(["road_paint_white"])
    near = [k for k in range(len(cen)) if math.dist(cen[k], KS_T) < 80]
    inside = lambda q: min(math.dist(q, cen[k]) - (secs[k][1] / 2 + secs[k][0]) for k in near)   # < 0: on the route
    pts, nv = net.road(2, stub_line(), STUB_HALF)
    P = lambda k, o: (pts[k][0] + nv[k][0] * o, pts[k][1] + nv[k][1] * o, 0.014)
    for k in range(len(pts) - 1):
        if (k % 4) < 2:                                             # dashed lane lines (2 + 2 lanes)
            for o in (-STUB_HALF / 2, STUB_HALF / 2):
                mark.quad("road_paint_white", P(k, o + 0.06), P(k + 1, o + 0.06), P(k + 1, o - 0.06), P(k, o - 0.06))
    ke = len(pts) - 2
    tl = (pts[ke + 1][0] - pts[ke][0], pts[ke + 1][1] - pts[ke][1])
    L = math.hypot(*tl)
    mouths = [{"c": pts[ke], "dir": (-tl[0] / L, -tl[1] / L), "w": 2 * (STUB_HALF + 1.7), "name": "Kopo Sayati north (Cibolerang)"}]
    k0 = next(k for k in range(len(pts)) if inside(pts[k]) > 3.0)  # orange water barriers on the centre line, 3..33 m out
    kb = min(len(pts) - 1, k0 + 7)
    mouths.append({"c": pts[kb], "dir": nv[kb], "w": 30.0, "name": "orange barrier row", "slot": "cone_orange"})
    corridor = [(p, STUB_HALF + 4.0) for p in pts]
    # link: quadratic curve from the northbound half of Kopo Sayati to the westbound carriageway, 6 m on into both
    i_w = junction_idx(cen, s_of)
    i_l = min(range(len(cen)), key=lambda i: math.dist(cen[i], LINK_XY))
    R = lambda i, o: (cen[i][0] + norm[i][0] * o, cen[i][1] + norm[i][1] * o)
    cwd, md = secs[i_w - 1][0], secs[i_w - 1][1]
    W1, K = R(i_w - 1, md / 2 + cwd / 2), R(i_l, secs[i_l][0] / 2)
    tw = (cen[i_w - 3][0] - cen[i_w - 1][0], cen[i_w - 3][1] - cen[i_w - 1][1])       # westbound travel (against the route)
    tk = (cen[i_l + 1][0] - cen[i_l - 1][0], cen[i_l + 1][1] - cen[i_l - 1][1])       # down Kopo Sayati (route travel)
    Lw, Lk = math.hypot(*tw), math.hypot(*tk)
    tw, tk = (tw[0] / Lw, tw[1] / Lw), (tk[0] / Lk, tk[1] / Lk)
    den = tw[0] * tk[1] - tw[1] * tk[0]
    u = ((K[0] - W1[0]) * tk[1] - (K[1] - W1[1]) * tk[0]) / den if abs(den) > 1e-6 else 1.0   # corner of the two lines
    Qc = (W1[0] + tw[0] * u, W1[1] + tw[1] * u) if -40.0 < u < 0.0 else ((W1[0] + K[0]) / 2, (W1[1] + K[1]) / 2)
    curve = [((1 - t) ** 2 * K[0] + 2 * t * (1 - t) * Qc[0] + t * t * W1[0], (1 - t) ** 2 * K[1] + 2 * t * (1 - t) * Qc[1] + t * t * W1[1])
             for t in (j / 16 for j in range(17))]
    link = [(K[0] + tk[0] * 6, K[1] + tk[1] * 6)] + curve + [(W1[0] + tw[0] * 6, W1[1] + tw[1] * 6)]
    lp, _ = net.road(3, link, 3.5)
    corridor += [(p, 7.5) for p in lp]
    return mark, mouths, corridor


# ----------------------------------------------------------------------------- side-road closures
def side_mouths(cen, secs, s_of):
    """OSM roads (tertiary..residential) that meet the route: open for 25 m past the walk (network road, user 2026-12-16),
    then a barrier line across. -> [{c, dir, w, name, pl}] (pl: midline from just inside the route carriageway edge)"""
    from road_net import resample
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nodes = {nd.get("id"): ((float(nd.get("lon")) - O[1]) * 110574 * C, (float(nd.get("lat")) - O[0]) * 110574)
             for nd in r.findall("node")}
    route_names = ("Jalan Akses Tol Kopo", "Jalan Kopo Sayati", "Jalan Taman Kopo Indah 1", "Jalan Taman Kopo Indah 2",
                   "Jalan Taman Kopo Indah 3", "Simpang Susun Kopo")
    W = {"primary": 12.0, "secondary": 9.0, "tertiary": 7.0, "unclassified": 6.0, "residential": 5.0, "living_street": 4.0}
    grid = {}
    for i, p in enumerate(cen[::3]):
        grid.setdefault((int(p[0] // 30), int(p[1] // 30)), []).append(i * 3)

    def nearest(q):
        best = (1e9, 0)
        gx, gy = int(q[0] // 30), int(q[1] // 30)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in grid.get((gx + dx, gy + dy), []):
                    best = min(best, (math.dist(q, cen[i]), i))
        return best
    out = []
    for w in r.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        hw = t.get("highway")
        if hw not in W and hw not in ("primary_link", "secondary_link", "tertiary_link"):   # route names too: branches (Kopo Sayati north) get closed; ways along the route never leave the reach
            continue
        if t.get("area") == "yes":
            continue
        ll = [nodes[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nodes]
        for end in (ll, ll[::-1]):                                  # walk in from the end touching the route
            if len(end) < 2:
                continue
            d0, i0 = nearest(end[0])
            cw, m, sw, dual = secs[i0]
            reach = m / 2 + cw + KERB_W + sw
            if d0 > reach + 1.0:
                continue
            if s_of[i0] - APPROACH > TKI_S and hw not in MAIN_HW:   # TKI: main roads only, no komplek streets (user)
                break
            acc, cut = 0.0, [end[0]]                                 # the first reach + 40 m is enough
            for a, b in zip(end, end[1:]):
                cut.append(b)
                acc += math.dist(a, b)
                if acc > reach + 40.0:
                    break
            dense = resample([p for k, p in enumerate(cut) if k == 0 or math.dist(p, cut[k - 1]) > 0.05], 0.5)
            ks = next((k for k, q in enumerate(dense) if nearest(q)[0] >= m / 2 + cw - 1.0), None)   # just inside the edge
            kr = next((k for k in range(ks or 0, len(dense)) if nearest(dense[k])[0] > reach + 2.0), None) if ks is not None else None
            if kr is not None and kr > 0:
                ke = min(len(dense) - 1, kr + 50)                   # closure 25 m past the walk
                q, a = dense[ke], dense[ke - 1]
                L = math.dist(a, q) or 1.0
                pl = dense[ks:ke:4]
                out.append({"c": q, "dir": ((q[0] - a[0]) / L, (q[1] - a[1]) / L), "w": W.get(hw.replace("_link", ""), 7.0),
                            "name": t.get("name", hw), "pl": pl + [q] if pl and math.dist(pl[-1], q) > 0.3 else pl[:-1] + [q]})
            break
    return out


def build_barriers(mouths):
    g, wall = Geo(["cone_orange", "barrier_paint_white"]), Geo(["collision_invisible"])
    for mo in mouths:
        ux, uy = -mo["dir"][1], mo["dir"][0]                         # across the side road
        half = mo["w"] / 2 + 0.6
        n = max(2, int(2 * half / 1.2))
        for k in range(n):
            f = -half + (k + 0.5) * 2 * half / n
            c = (mo["c"][0] + ux * f, mo["c"][1] + uy * f)
            P = lambda s, w, h: (c[0] + ux * s + mo["dir"][0] * w, c[1] + uy * s + mo["dir"][1] * w, h)
            sl = mo.get("slot") or ("cone_orange" if k % 2 == 0 else "barrier_paint_white")
            for (w0, h0), (w1, h1) in zip(BARRIER, BARRIER[1:] + BARRIER[:1]):
                h0, h1 = h0 + mo.get("z", 0.0), h1 + mo.get("z", 0.0)
                g.quad(sl, P(-0.58, w1, h1), P(0.58, w1, h1), P(0.58, w0, h0), P(-0.58, w0, h0))
        a = (mo["c"][0] - ux * half, mo["c"][1] - uy * half)
        b = (mo["c"][0] + ux * half, mo["c"][1] + uy * half)
        z = mo.get("z", 0.0)
        wall.quad("collision_invisible", (*a, z - 1.0), (*b, z - 1.0), (*b, z + 3.0), (*a, z + 3.0))
        wall.quad("collision_invisible", (*a, z + 3.0), (*b, z + 3.0), (*b, z - 1.0), (*a, z - 1.0))
    return g, wall


def build_toll(cen, norm, secs):
    """Toll plaza at the route start: canopy over the plaza + booth islands across it (OSM: Gerbang Tol Kopo)."""
    g = Geo(["concrete", "barrier_paint_white", "cone_orange", "window_glass"])
    i = 6                                                           # 12 m into the route
    c, nv = cen[i], norm[i]
    tv = (-nv[1], nv[0])                                            # along the road (towards the gate behind us)
    cw, m, sw, d = secs[i]
    half = m / 2 + cw
    P = lambda a, s, z: (c[0] + nv[0] * a + tv[0] * s, c[1] + nv[1] * a + tv[1] * s, z)

    def box(a0, a1, s0, s1, z0, z1, sl):
        A = [P(a0, s0, 0), P(a1, s0, 0), P(a1, s1, 0), P(a0, s1, 0)]
        lift = lambda q, z: (q[0], q[1], z)
        top = [lift(q, z1) for q in A]
        bot = [lift(q, z0) for q in A]
        g.quad(sl, *top)
        for k in range(4):
            g.quad(sl, bot[k], bot[(k + 1) % 4], top[(k + 1) % 4], top[k])
    for k in range(1, 6):                                           # booth islands
        a = -half + k * 2 * half / 6
        box(a - 0.6, a + 0.6, -6, 6, 0.0, 0.25, "barrier_paint_white")
        box(a - 0.5, a + 0.5, -1.2, 1.2, 0.25, 2.6, "window_glass")
        box(a - 0.55, a + 0.55, -1.25, 1.25, 2.6, 2.8, "concrete")
        box(a - 0.15, a + 0.15, -6.0, -5.4, 0.25, 1.0, "cone_orange")
    for a in (-half - 0.5, half + 0.5):                              # canopy columns
        box(a - 0.4, a + 0.4, -0.4, 0.4, 0.0, 6.0, "concrete")
    box(-half - 1.0, half + 1.0, -7.0, 7.0, 6.0, 6.8, "concrete")
    return g


# ----------------------------------------------------------------------------- buildings (stage 1: GT Kopo -> Miko Mall)
WALLS = ["plaster_white_aged", "plaster_cream_aged", "plaster_stained_white", "plaster_yellow_aged", "plaster_grey",
         "plaster_old_white", "concrete_stained", "plaster_pink_aged"]
TALL = {"Miko Mall": 21.0}


def build_buildings(cen, s_of, secs, corridor=(), s_max=800.0 + APPROACH, depth=45.0, skip_ids=()):   # GT Kopo -> past the Whoosh viaduct (user)
    """OSM footprints within `depth` m of the route between s 0 and s_max, both sides: extruded, flat roof, a shop band
    (rolling shutters) on the walls facing the road. Heights 2-3 storeys (seeded), named landmarks from TALL.
    ponytail: massing only - per-building detail (Street View 2024) comes in phase 3."""
    import random
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nodes = {nd.get("id"): ((float(nd.get("lon")) - O[1]) * 110574 * C, (float(nd.get("lat")) - O[0]) * 110574)
             for nd in r.findall("node")}
    k_max = next(i for i, s_ in enumerate(s_of) if s_ >= s_max)
    span = cen[:k_max + 1]
    from frontage import SIGNS as FR_SIGNS
    slots = WALLS + ["roof_flat", "shutter_braga_grey", "concrete", "shop_glass_lit", "glass_curtain_blue"] + FR_SIGNS
    g = Geo(slots)
    n, polys = 0, []
    g.polys = polys                                                 # footprints: frontage.py keeps its ruko off them
    for w in r.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        if "building" not in t or w.get("id") in skip_ids:
            continue
        ring = [nodes[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nodes]
        if len(ring) < 4:
            continue
        ring = ring[:-1] if ring[0] == ring[-1] else ring
        d, i = min((math.dist(p, q), j) for p in ring for j, q in enumerate(span[::3]))   # nearest corner (Miko Mall sits back)
        i *= 3
        if d > depth:
            continue
        cw, m, sw, dual = secs[i]
        reach = m / 2 + cw + KERB_W + sw
        if any(math.dist(q, cen[min(range(len(span)), key=lambda j: math.dist(q, span[j]))]) < reach for q in ring):
            continue                                                # footprint on the carriageway / walk (OSM offset)
        if any(math.dist(q, c) < h for q in ring for c, h in corridor):
            continue                                                # on the entry link
        rnd = random.Random(int(w.get("id")))
        name = t.get("name", "")
        polys.append(ring)
        H = TALL.get(name) or float(t.get("height", 0) or 0) or 3.6 * (int(t.get("building:levels", 0) or 0) or rnd.choice((2, 2, 3)))
        wall = rnd.choice(WALLS)
        area = 0.0
        for a, b in zip(ring, ring[1:] + ring[:1]):
            area += a[0] * b[1] - b[0] * a[1]
        if area < 0:
            ring = ring[::-1]
        for a, b in zip(ring, ring[1:] + ring[:1]):                 # walls (outward), shop band toward the road
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            ex, ey = b[0] - a[0], b[1] - a[1]
            L = math.hypot(ex, ey) or 1.0
            nx, ny = ey / L, -ex / L
            q = cen[min(range(len(span)), key=lambda j: math.dist((mx, my), span[j]))]
            facing = (q[0] - mx) * nx + (q[1] - my) * ny > 0.5 * math.dist((mx, my), q)
            z_split = 3.4 if facing and H > 4 else 0.0
            if name == "Miko Mall":                                 # SV s610_ahead: glass ground floor, grey panels, glass bands
                g.quad("shop_glass_lit", (*a, 0.0), (*b, 0.0), (*b, 5.0), (*a, 5.0), [(0, 0), (L, 0), (L, 5), (0, 5)])
                for z in (5.0, 9.5, 14.0):
                    g.quad("plaster_grey", (*a, z), (*b, z), (*b, z + 3.0), (*a, z + 3.0), [(0, z), (L, z), (L, z + 3), (0, z + 3)])
                    g.quad("glass_curtain_blue", (*a, z + 3.0), (*b, z + 3.0), (*b, z + 4.5), (*a, z + 4.5),
                           [(0, z + 3), (L, z + 3), (L, z + 4.5), (0, z + 4.5)])
                g.quad("plaster_grey", (*a, 18.5), (*b, 18.5), (*b, H), (*a, H), [(0, 18.5), (L, 18.5), (L, H), (0, H)])
                continue
            if z_split and rnd.random() < 0.75:                      # signboard proud of the shop band (SV sayati)
                ox, oy = nx * 0.35, ny * 0.35
                zt = z_split + rnd.choice((1.0, 1.4, 2.0))
                g.quad(rnd.choice(FR_SIGNS), (a[0] + ox, a[1] + oy, z_split), (b[0] + ox, b[1] + oy, z_split),
                       (b[0] + ox, b[1] + oy, zt), (a[0] + ox, a[1] + oy, zt), [(0, 0), (L, 0), (L, zt - z_split), (0, zt - z_split)])
            if z_split:
                g.quad("shutter_braga_grey", (*a, 0.0), (*b, 0.0), (*b, z_split), (*a, z_split),
                       [(0, 0), (L, 0), (L, z_split), (0, z_split)])
                g.quad("concrete", (*a, z_split), (*b, z_split), (b[0] + nx * 0.4, b[1] + ny * 0.4, z_split + 0.25),
                       (a[0] + nx * 0.4, a[1] + ny * 0.4, z_split + 0.25))     # small canopy lip
            g.quad(wall, (*a, z_split), (*b, z_split), (*b, H), (*a, H), [(0, z_split), (L, z_split), (L, H), (0, H)])
        i0 = len(g.v)                                               # flat roof (fan; footprints are near-convex)
        g.v += [(p[0], p[1], H) for p in ring]
        g.uv += [(p[0], p[1]) for p in ring]
        g.f.append(tuple(range(i0, i0 + len(ring))))
        g.mi.append(slots.index("roof_flat"))
        n += 1
    print("BUILDINGS", n)
    return g


def txt3d(txt, size, depth, font):
    """3D text -> (verts, faces): x centred, y up, z = depth (+-depth/2)."""
    cu = bpy.data.curves.new("T", "FONT")
    cu.body, cu.size, cu.extrude = txt, size, depth / 2
    if font and os.path.isfile(font):
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    ob = bpy.data.objects.new("T", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v, f = [tuple(x.co) for x in me.vertices], [tuple(p.vertices) for p in me.polygons]
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    mx = (min(x[0] for x in v) + max(x[0] for x in v)) / 2 if v else 0.0
    return [(x[0] - mx, x[1], x[2]) for x in v], f


def build_gate(c, t, cfg):
    import toll_gate as tg
    g = Geo(tg.SLOTS)

    def letters(text, p0, facing, size, depth, slot):
        v, f = txt3d(text, size, depth, "C:/Windows/Fonts/arialbd.ttf")
        rx, ry = -facing[1], facing[0]                              # viewer's right when facing `facing`
        i0 = len(g.v)
        g.v += [(p0[0] + rx * x + facing[0] * (z + depth / 2), p0[1] + ry * x + facing[1] * (z + depth / 2), p0[2] + y) for x, y, z in v]
        g.uv += [(x, y) for x, y, z in v]
        for fc in f:
            g.f.append(tuple(i0 + k for k in fc))
            g.mi.append(g.slots.index(slot))
        return (max(x for x, y, z in v) - min(x for x, y, z in v)) / 2 if v else None
    tg.build(g, c, t, letters, cfg)
    return g


# ----------------------------------------------------------------------------- AC bits
def spawns(cen, s_of, ig):
    def at(k):
        a, b = cen[k], cen[k + 1]
        return a, (b[0] - a[0], b[1] - a[1])
    out = []
    for j, k in enumerate(range(ig - 52, ig - 22, 5)):              # 45..105 m before the gate (drive through it)
        p, dv = at(k)
        L = math.hypot(*dv)
        nx, ny = dv[1] / L, -dv[0] / L
        q = (p[0] + nx * (2.0 if j % 2 else -2.0), p[1] + ny * (2.0 if j % 2 else -2.0))
        for nm in (f"AC_PIT_{j}", f"AC_START_{j}"):
            out.append((nm, q, dv))
    p, dv = at(ig - 60)
    out.append(("AC_HOTLAP_START_0", p, dv))
    for nm, q, dv in out:
        e = bpy.data.objects.new(nm, None)
        bpy.context.scene.collection.objects.link(e)
        e.location = (q[0], q[1], 0.3)
        e.rotation_euler = (0.0, 0.0, math.atan2(dv[0], -dv[1]))      # local -Y = forward
    return len(out)


def export(objs, cen, gate):
    import export_ksedit as ks                                     # shared FBX / persistence helpers
    out = os.path.join(ROOT, "output", "ac_export_kopo")
    tex = os.path.join(out, "texture")
    os.makedirs(tex, exist_ok=True)
    keep = []
    for o in objs:
        me = o.data = o.data.copy()
        ks.compact_slots(me)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
        uv = me.uv_layers.active.data
        for poly in me.polygons:
            mt = me.materials[poly.material_index]
            su, sv = 1.0 / float(mt.get("uv_tile_u_m", 1.0) or 1.0), 1.0 / float(mt.get("uv_tile_v_m", 1.0) or 1.0)
            for li in poly.loop_indices:
                u_, v_ = uv[li].uv
                uv[li].uv = (u_ * su, v_ * sv)
        if o.name.startswith(("1WALL",)):
            o["ac_invisible"] = True
        keep += ks.split_mesh_object(o) if len(me.loops) > ks.MAX_CORNERS else [o]
    for mt in {s.material for o in keep for s in o.material_slots if s.material}:
        b = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        if not b.inputs["Base Color"].is_linked:
            r, g_, bl, _ = b.inputs["Base Color"].default_value
            f = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
            p = os.path.join(tex, f"{mt.name}_solid.png")
            write_png(p, [[[f(r), f(g_), f(bl), 0.0 if "invisible" in mt.name else 1.0]] * 4] * 4)
            tn = mt.node_tree.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(p, check_existing=True)
            mt.node_tree.links.new(tn.outputs["Color"], b.inputs["Base Color"])
    for img in bpy.data.images:
        src = bpy.path.abspath(img.filepath) if img.filepath else ""
        if src and os.path.isfile(src):
            dst = os.path.join(tex, os.path.basename(src))
            if os.path.abspath(src) != os.path.abspath(dst):
                shutil.copyfile(src, dst)
            img.filepath = dst
    fbx = os.path.join(out, "kopo_area.fbx")
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=False, object_types={"MESH", "EMPTY"}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
                             bake_space_transform=True, mesh_smooth_type="FACE", use_tspace=True, path_mode="RELATIVE",
                             embed_textures=False, add_leaf_bones=False)
    ks.write_persistence(fbx + ".ini", fbx, keep, CAT)
    print("EXPORT", fbx, round(os.path.getsize(fbx) / 1e6, 1), "MB", len(keep), "objects")
    # track folder (KN5 saved by the user from ksEditor)
    trk = os.path.join(ROOT, "output", "ac_track", "kopo_area")
    for d in ("data", "ui"):
        os.makedirs(os.path.join(trk, d), exist_ok=True)
    shutil.copyfile(os.path.join(BAM, "output", "ac_track", "bandung_asia_afrika", "data", "surfaces.ini"),
                    os.path.join(trk, "data", "surfaces.ini"))
    xs, ys = [p[0] for p in cen], [p[1] for p in cen]
    x0, x1, y0, y1 = min(xs) - 20, max(xs) + 20, min(ys) - 20, max(ys) + 20
    sc = 0.25                                                        # px per m
    W_, H_ = int((x1 - x0) * sc), int((y1 - y0) * sc)
    img = np.zeros((H_, W_, 4))
    for p in cen:
        u, v = int((p[0] - x0) * sc), int((y1 - p[1]) * sc)
        img[max(0, v - 2):v + 3, max(0, u - 2):u + 3] = (1, 1, 1, 1)
    write_png(os.path.join(trk, "map.png"), img)
    open(os.path.join(trk, "data", "map.ini"), "w").write(
        f"[PARAMETERS]\nWIDTH={W_}\nHEIGHT={H_}\nX_OFFSET={-x0:.3f}\nZ_OFFSET={y1:.3f}\nMARGIN=0\nSCALE_FACTOR={1 / sc:g}\nDRAWING_SIZE=10\n")
    json.dump({"name": "Bandung - Kopo Area", "description": "Gerbang Tol Kopo - Jl. Kopo Sayati - Taman Kopo Indah 1/2/3 - RS Maranatha. "
               "Phase 1: roads only. OpenStreetMap + Esri imagery widths.", "tags": ["city", "street", "Indonesia", "Bandung", "point to point"],
               "country": "Indonesia", "city": "Bandung", "length": f"{round(len(cen) * STEP)}m", "pitboxes": "6",
               "run": "point to point", "author": "Bandung AC map project", "version": "0.1", "year": 2026},
              open(os.path.join(trk, "ui", "ui_track.json"), "w"), indent=1)
    write_ext_config(trk, gate)
    print("TRACK folder", trk)


def write_ext_config(trk, gate):
    """CSP extension/ext_config.ini: night emissives + lights of both gates (toll_gate.NIGHT_EMISSIVE / lights()).
    gate = [(c, t, cfg name)]. AC coordinates = (Blender x, Blender z, -Blender y)."""
    import toll_gate as tg
    out = ["[ABOUT]", "AUTHOR = Bandung AC map project", "VERSION = 0.2", "",
           "[INCLUDE]", "INCLUDE = common/conditions.ini, common/materials_track.ini", "",
           "[BASIC]", "IGNORE_OTHER_CONFIGS = 1", "",
           "[MISCELLANEOUS]", "USE_DISTANT_EMISSIVES_GLOW = 1", "",
           "[LIGHTING]", "LIT_MULT = 0.8", "CAR_LIGHTS_LIT_MULT = 1.0", "SPECULAR_MULT = 1.0", ""]
    for k, (mn, (col, val)) in enumerate(tg.NIGHT_EMISSIVE.items()):
        out += [f"[MATERIAL_ADJUSTMENT_{k}]", "ACTIVE = 1", "VISIBILITY_LEVEL = 8", f"MATERIALS = MAT_{mn}",
                "KEY_0 = ksEmissive", f"VALUE_0 = {col[0]}, {col[1]}, {col[2]}, {val}", "VALUE_0_OFF = 0, 0, 0",
                "CONDITION = NIGHT_SMOOTH", ""]
    lights = [((cx, cy), t, L) for (cx, cy), t, k in gate for L in tg.lights(getattr(tg, k))]
    for k, ((cx, cy), t, L) in enumerate(lights):
        n = (t[1], -t[0])
        a, s, z = L["p"]
        x, y = cx + n[0] * a + t[0] * s, cy + n[1] * a + t[1] * s
        out += [f"[LIGHT_{k}]", f"POSITION = {x:.3f}, {z:.3f}, {-y:.3f}", "COLOR = " + ", ".join(f"{c:g}" for c in L["color"]),
                f"RANGE = {L['range']:g}", "RANGE_GRADIENT_OFFSET = 0.2", "DIFFUSE_CONCENTRATION = 0.85", "SPECULAR_MULT = 1.0",
                f"SPOT = {L['spot']}", "SPOT_SHARPNESS = 0.3", "DIRECTION = 0, -1, 0", "FADE_AT = 300", "FADE_SMOOTH = 80",
                f"SHADOWS = {1 if L['range'] > 15 else 0}", "CONDITION = NIGHT_SMOOTH", ""]
    os.makedirs(os.path.join(trk, "extension"), exist_ok=True)
    open(os.path.join(trk, "extension", "ext_config.ini"), "w", newline="\r\n").write("\n".join(out))
    print("EXT_CONFIG", len(tg.NIGHT_EMISSIVE), "emissive materials,", len(lights), "lights")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    segs = json.load(open(os.path.join(ROOT, "data", "widths", "widths.json")))["segments"]
    pts = load_route()
    cen, norm, s_of, secs, net, mark, ig = build_road(pts, segs)
    objs = []
    xs, ys = [p[0] for p in cen], [p[1] for p in cen]
    gnd = Geo(["ground_dirt_grass"])                                 # flat ground under everything
    x0, x1, y0, y1 = min(min(xs), -1300) - 150, max(max(xs), 3310) + 150, min(ys) - 150, max(ys) + 150   # + toll to Moh Toha
    gnd.quad("ground_dirt_grass", (x0, y0, -0.02), (x1, y0, -0.02), (x1, y1, -0.02), (x0, y1, -0.02))
    objs.append(gnd.obj("1GRASS_KOPO_GROUND"))
    mouths = side_mouths(cen, secs, s_of)
    for k0, k1 in ((1, 3), (len(cen) - 2, len(cen) - 4)):          # close both route ends
        dv = (cen[k1][0] - cen[k0][0], cen[k1][1] - cen[k0][1])
        L = math.hypot(*dv)
        cw, m, sw, d = secs[k0]
        mouths.append({"c": cen[k0], "dir": (dv[0] / L, dv[1] / L), "w": 2 * (m / 2 + cw + KERB_W + sw), "name": "route end"})
    e_mark, (c2, t2), e_mouth, corridor = build_entry(net, cen, norm, s_of, secs, ig)
    mouths = [mo for mo in mouths if mo["c"] != cen[1]]             # route start + entry link end: the toll goes on
    j_mark, j_mouths, j_corr = build_junction(net, cen, norm, s_of, secs)
    start = lambda mo: mo.get("pl", [mo["c"]])[0]
    mouths = [mo for mo in mouths if math.dist(start(mo), JUNC) > 30 and math.dist(start(mo), LINK_XY) > 15
              and min(math.dist(start(mo), c) for c, r in j_corr) > 12
              and all(math.dist(mo["c"], c) > r for c, r in j_corr)] + j_mouths   # branches modelled now
    corridor += j_corr
    # U-turn loop (OSM w166752488, motorway_link, 1 lane, one-way) beside the dual road, both ends tied to the route
    r_ = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nd = {n_.get("id"): ((float(n_.get("lon")) - O[1]) * 110574 * C, (float(n_.get("lat")) - O[0]) * 110574) for n_ in r_.findall("node")}
    way = next(w for w in r_.findall("way") if w.get("id") == UTURN_WAY)
    loop = [nd[x.get("ref")] for x in way.findall("nd")]
    net.road(4, loop, 2.75, walk=0.0, verge=0.0)                    # both ends lie on the carriageway centres (OSM)
    corridor += [(p, 6.0) for p in loop]
    # roundabouts on the route (OSM junction=roundabout, split into several ways): full 2-lane ring (circle fitted to the
    # OSM nodes) around a raised grass island; the arc pieces no longer get closed as side roads
    arcs = {}
    for w in r_.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        if t.get("junction") == "roundabout" and t.get("highway") in ("primary", "secondary", "tertiary"):
            arcs.setdefault(t.get("name"), []).extend(nd[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nd)
    for k, ll in enumerate(arcs.values()):
        A = np.array([[x, y, 1.0] for x, y in ll])
        (a1, a2, a3), *_ = np.linalg.lstsq(A, np.array([x * x + y * y for x, y in ll]), rcond=None)
        cx, cy = a1 / 2, a2 / 2
        R = math.sqrt(a3 + cx * cx + cy * cy)
        if min(math.dist((cx, cy), p) for p in cen) > R + 20.0:
            continue
        ang = np.radians(np.arange(0.0, 380.0, 5.0))                # 20 deg overlap closes the ring
        Pr = lambda a, r: (cx + r * math.cos(a), cy + r * math.sin(a))
        net.road(100 + k, [Pr(a, R) for a in ang], 3.5)
        ri = R - 3.5
        for a0, a1_ in zip(ang, ang[1:]):
            for r0, r1 in ((0.05, ri / 2), (ri / 2, ri)):
                net.quad("island", 100 + k, Pr(a0, r0), Pr(a1_, r0), Pr(a1_, r1), Pr(a0, r1))
        mouths = [mo for mo in mouths if math.dist(start(mo), (cx, cy)) > R + 12 and math.dist(mo["c"], (cx, cy)) > R + 12]
        corridor.append(((cx, cy), R + 6.0))
        print("ROUNDABOUT", round(cx), round(cy), "R", round(R, 1))
    for k, mo in enumerate(mouths):                                 # side roads: 25 m of street, then the barrier
        if len(mo.get("pl", ())) >= 2:
            net.road(10 + k, mo["pl"], mo["w"] / 2, walk=1.0, verge=2.0)
            corridor += [(p, mo["w"] / 2 + 3.0) for p in mo["pl"]]
            mo["w"] += 2 * (KERB_W + 1.0)
    import structures as st
    import toll_road as trd
    import toll_gate as tg
    snd, sways = st.osm([os.path.join(ROOT, "data", "osm", f) for f in ("kopo.osm", "mohtoha.osm")], O, C)
    toll = trd.Toll(snd, sways, net, Geo, [tg.half(tg.GTM_IN), tg.half(tg.GTM_OUT)])   # Tol Padaleunyi -> GTO Moh Toha
    mouths += toll.mouths
    corridor += [(p, max(-r["L"][i], r["R"][i]) + 3.0) for r in toll.roads for i, p in enumerate(r["pts"]) if i % 3 == 0]
    from road_net import Surface
    i_seam_ = seam(secs, ig)
    s_t = s_of[min(range(len(cen)), key=lambda i: math.dist(cen[i], KS_T))] + 10.0

    kz = [i for i in range(len(cen)) if s_of[ig] + 50.0 <= s_of[i] <= s_t - 10.0]
    kx = [cen[i][0] for i in kz]
    ky = [cen[i][1] for i in kz]
    kb = (min(kx) - 25, max(kx) + 25, min(ky) - 25, max(ky) + 25)

    def kslot(A, B):                                                # yellow-black kerb: median, islands, U-turn (SV junction)
        m_ = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        if not (kb[0] < m_[0] < kb[1] and kb[2] < m_[1] < kb[3]):
            return None
        i = min(kz, key=lambda k: math.dist(m_, cen[k]))
        if not s_of[ig] + 60.0 <= s_of[i] <= s_t - 20.0:
            return None
        d = (m_[0] - cen[i][0]) * norm[i][0] + (m_[1] - cen[i][1]) * norm[i][1]
        cw, m, sw, du = secs[i]
        return "toll_island_kerb" if (du and abs(d) < m / 2 + 1.0) or (not du and i < i_seam_ and d > cw - 0.5) or \
            (du and d < 0 and cen[i][0] < 140.0) else None                  # + exit road outer kerb at the stone wall (SV akses/085)
    surf = Surface(net, Geo, KERB_H, zf=toll.zf, seam=toll.seam, zv=toll.zv, kslot=kslot)
    surf_up = Surface(toll.up, Geo, KERB_H, zf=toll.zf, seam=toll.seam)
    objs += [surf_up.road.obj("1ROAD_TOLL_BRIDGE"), surf_up.wall.obj("1WALL_TOLL_BRIDGE"),
             toll.marks(surf, surf_up).obj("MARKINGS_TOLL"), toll.extras(surf, cen).obj("TOLL_STRUCTURES")]
    objs += [surf.road.obj("1ROAD_KOPO"), surf.kerb.obj("1KERB_KOPO"), surf.walk.obj("1SIDEWALK_KOPO"),
             surf.grass.obj("1GRASS_KOPO_VERGE"), surf.wall.obj("1WALL_KOPO"),
             surf.clip_marks(mark, 0).obj("MARKINGS_KOPO"), surf.clip_marks(e_mark, 1).obj("MARKINGS_KOPO_ENTRY"),
             surf.clip_marks(j_mark, 2).obj("MARKINGS_KOPO_JUNCTION")]
    bar, barw = build_barriers(mouths)
    L = math.dist(cen[ig - 2], cen[ig + 2])
    t_gate = ((cen[ig + 2][0] - cen[ig - 2][0]) / L, (cen[ig + 2][1] - cen[ig - 2][1]) / L)
    gates = [(cen[ig], t_gate, "GT1"), (c2, t2, "GT2")] + [(c, t, ("GTM_IN", "GTM_OUT")[b]) for b, c, t in toll.gates()]
    objs += [bar.obj("BARRIERS_KOPO"), barw.obj("1WALL_BARRIERS_KOPO")]
    for c, t, k in gates:                                           # gate frame + config for preview_kopo.py / ext_config
        objs.append(build_gate(c, t, getattr(tg, k)).obj({"GT1": "GT_KOPO_1", "GT2": "GT_KOPO_2"}.get(k, "GT_MOHTOHA_" + k[4:]), {"gate_c": list(c), "gate_t": list(t), "gate_cfg": k}))
    objs.append(build_approach_fence(cen, norm, s_of, secs, ig).obj("GT_KOPO_APPROACH_FENCE"))
    import akses                                                    # GT Kopo -> T: OSM footprints as they are, roofs from imagery
    reach = lambda i: secs[i][1] / 2 + secs[i][0] + KERB_W + secs[i][2]
    s_fr = s_t + 60.0                                                # SV akses/499, 526, 565, 699: real shops just past the T
    ak = akses.build(Geo, cen, s_of, s_of[ig] - 150.0, s_fr, corridor, reach,
                     edge=lambda i: secs[i][1] / 2 + secs[i][0] if secs[i][3] else secs[i][0])
    objs.append(ak.obj("BUILDINGS_AKSES_TOL_KOPO"))
    bld = build_buildings(cen, s_of, secs, corridor, skip_ids=ak.ids)
    bld.polys += ak.polys
    objs.append(bld.obj("BUILDINGS_KOPO_GT_WHOOSH"))
    import frontage as fr                                           # ruko rows, poles + cables, PJU, trees (SV sayati)
    objs.append(fr.build(Geo, cen, norm, s_of, secs, KERB_W, s_fr, 840.0 + APPROACH, corridor, bld.polys,
                         skip=[(700.0 + APPROACH, 800.0 + APPROACH)]).obj("FRONTAGE_KOPO"))   # viaduct + toll bridges
    via, _ = st.build_viaduct(Geo, snd, sways, [(cen, 9.0)] + [(r["pts"], max(-min(r["L"]), max(r["R"]))) for r in toll.roads])   # Whoosh (SV 2026-11)
    objs.append(via.obj("WHOOSH_VIADUCT"))
    objs = [o for o in objs if o]
    n_sp = spawns(cen, s_of, ig)
    print("BUILD route", round(s_of[-1]), "m, side roads closed", len(mouths), "spawns", n_sp,
          "tris", sum(len(o.data.polygons) for o in objs))
    for mo in mouths:
        print("  closed", mo["name"], [round(v) for v in mo["c"]])
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "output", "kopo_area.blend"))
    if "--export" in sys.argv:
        export(objs, cen, gates)


main()
