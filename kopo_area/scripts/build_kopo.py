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
APPROACH = 120.0                     # m of toll road before the route start (OSM node at the gate)
GATE_XY = (31.0, -4.5)               # Gerbang Tol Kopo 1 booth line (OSM toll_booth nodes, local m)
GATE_PLAZA = (-75.0, 45.0)           # plaza (full 27.8 m width) relative to the gate along the route
GATE_TAPER = 40.0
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
        self.uv += uvs or [(a[0], a[1]), (b[0], b[1]), (c[0], c[1]), (d[0], d[1])]
        self.f.append((i, i + 1, i + 2, i + 3))
        self.mi.append(self.slots.index(slot))

    def tri(self, slot, a, b, c, uvs=None):
        i = len(self.v)
        self.v += [a, b, c]
        self.uv += uvs or [(a[0], a[1]), (b[0], b[1]), (c[0], c[1])]
        self.f.append((i, i + 1, i + 2))
        self.mi.append(self.slots.index(slot))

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
    pts, acc = [], 0.0                                              # resample every STEP m
    for a, b in zip(pl, pl[1:]):
        L = math.dist(a, b)
        t = 0.0
        while t < L:
            pts.append((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L))
            t += STEP
        acc += L
    pts.append(tuple(pl[-1]))
    d0 = (pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])            # straight approach from the toll road (user 2026-10-20:
    L0 = math.hypot(*d0)                                           # drive through Gerbang Tol Kopo 1)
    pts = [(pts[0][0] - d0[0] / L0 * k * STEP, pts[0][1] - d0[1] / L0 * k * STEP) for k in range(int(APPROACH / STEP), 0, -1)] + pts
    for _ in range(3):                                              # smooth OSM kinks (keep the ends)
        pts = [pts[0]] + [((pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4, (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4)
                          for i in range(1, len(pts) - 1)] + [pts[-1]]
    return pts


def section_at(s, segs, blend=25.0):
    """(cw, median, sidewalk, dual) at s; linear blend over `blend` m around segment changes."""
    def raw(seg):
        cw = seg["carriageway_m"]
        dual = isinstance(cw, list)
        return (cw[0] if dual else cw / 2.0, seg["median_m"] if dual else 0.0, seg["sidewalk_m"][0], dual)
    for i, seg in enumerate(segs):
        if seg["s"][0] <= s < seg["s"][1] or i == len(segs) - 1:
            a = raw(seg)
            if i + 1 < len(segs) and s > seg["s"][1] - blend:
                b = raw(segs[i + 1])
                t = (s - (seg["s"][1] - blend)) / blend * 0.5
                return tuple(a[k] + (b[k] - a[k]) * t for k in range(3)) + (a[3],)
            if i > 0 and s < seg["s"][0] + blend:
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

    def sec(s):
        base = section_at(s - APPROACH, segs)
        r = s - sg_
        plaza = (tg.HALF, 0.0, 1.5, False)
        if GATE_PLAZA[0] <= r <= GATE_PLAZA[1]:
            return plaza
        t_ = (GATE_PLAZA[0] - r) / GATE_TAPER if r < GATE_PLAZA[0] else (r - GATE_PLAZA[1]) / GATE_TAPER
        if t_ >= 1.0:
            return base
        half_b = base[0] + base[1] / 2 if base[3] else base[0]       # blend the outer edge, drop the median
        return (plaza[0] + (half_b - plaza[0]) * t_, 0.0, base[2], False)
    secs = [sec(s) for s in s_of]
    # centreline: the OSM line of a dual road is the left (travel-side) carriageway; the road centre sits to its right
    cen = [(p[0] + nv[0] * ((cw + m) / 2 if d else 0.0), p[1] + nv[1] * ((cw + m) / 2 if d else 0.0))
           for p, nv, (cw, m, sw, d) in zip(pts, norm, secs)]
    road, kerb, walk, grass, mark, wall = (Geo(["asphalt", "concrete"]), Geo(["curb_painted"]), Geo(["sidewalk_andesite"]),
                                           Geo(["ground_dirt_grass"]), Geo(["road_paint_white"]), Geo(["collision_invisible"]))

    def P(i, off, z):
        return (cen[i][0] + norm[i][0] * off, cen[i][1] + norm[i][1] * off, z)

    def strip(g, slot, i, o0, o1, z0, z1, uv=True):
        if abs(o1 - o0) < 0.02:
            return
        a, b, c, d = P(i, o0, z0), P(i, o1, z1), P(i + 1, o1, z1), P(i + 1, o0, z0)
        if o1 < o0:
            a, b, c, d = b, a, d, c
        g.quad(slot, a, d, c, b, [(o0, s_of[i]), (o0, s_of[i + 1]), (o1, s_of[i + 1]), (o1, s_of[i])] if uv else None)

    def vert(g, slot, i, o, z0, z1, side):                         # vertical face (kerb fronts), facing `side`
        a, b, c, d = P(i, o, z0), P(i + 1, o, z0), P(i + 1, o, z1), P(i, o, z1)
        if side > 0:
            a, b, c, d = b, a, d, c
        g.quad(slot, a, b, c, d, [(s_of[i], z0), (s_of[i + 1], z0), (s_of[i + 1], z1), (s_of[i], z1)])
    for i in range(n - 1):
        cw, m, sw, d = secs[i]
        h = m / 2
        e = h + cw                                                  # carriageway outer edge (offset)
        for sg in (-1, 1):
            strip(road, "concrete" if abs(s_of[i] - sg_) < 110 else "asphalt", i, sg * h, sg * e, 0.0, 0.0)
            vert(kerb, "curb_painted", i, sg * e, 0.0, KERB_H, -sg)
            strip(kerb, "curb_painted", i, sg * e, sg * (e + KERB_W), KERB_H, KERB_H)
            strip(walk, "sidewalk_andesite", i, sg * (e + KERB_W), sg * (e + KERB_W + sw), KERB_H, KERB_H)
            strip(grass, "ground_dirt_grass", i, sg * (e + KERB_W + sw), sg * (e + KERB_W + sw + VERGE), KERB_H, 0.0)
            wo = sg * (e + KERB_W + sw + 0.4)
            wall.quad("collision_invisible", P(i, wo, -1.0), P(i + 1, wo, -1.0), P(i + 1, wo, 3.0), P(i, wo, 3.0))
            wall.quad("collision_invisible", P(i, wo, 3.0), P(i + 1, wo, 3.0), P(i + 1, wo, -1.0), P(i, wo, -1.0))
            # markings: solid edge line 0.3 m inside the kerb, dashed lane lines
            strip(mark, "road_paint_white", i, sg * (e - 0.45), sg * (e - 0.3), 0.012, 0.012, uv=False)
            if m > 0.4 and abs(s_of[i] - sg_) > 80:
                strip(mark, "road_paint_white", i, sg * (h + 0.3), sg * (h + 0.45), 0.012, 0.012, uv=False)
                dash = (s_of[i] % 8.0) < 3.0
                if dash:
                    strip(mark, "road_paint_white", i, sg * (h + cw / 2 - 0.06), sg * (h + cw / 2 + 0.06), 0.012, 0.012, uv=False)
        if m > 0.4:                                                 # raised median: kerbs + grass top
            vert(kerb, "curb_painted", i, -h, 0.0, KERB_H, 1)
            vert(kerb, "curb_painted", i, h, 0.0, KERB_H, -1)
            strip(grass, "ground_dirt_grass", i, -h, h, KERB_H, KERB_H)
        elif (s_of[i] % 8.0) < 3.0 and abs(s_of[i] - sg_) > 80:    # undivided: dashed centre + lane lines
            for o in ((0.0,) if cw < 5.5 else (0.0, -cw / 2, cw / 2)):
                strip(mark, "road_paint_white", i, o - 0.06, o + 0.06, 0.012, 0.012, uv=False)
    return cen, norm, s_of, secs, road, kerb, walk, grass, mark, wall, ig


# ----------------------------------------------------------------------------- side-road closures
def side_mouths(cen, secs):
    """OSM roads (tertiary..residential) that meet the route: a barrier line across each, at the walk edge."""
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
            for a, b in zip(end, end[1:]):                          # first point 2 m past the walk
                if nearest(b)[0] > reach + 2.0:
                    L = math.dist(a, b) or 1.0
                    tdir = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                    q = a
                    while nearest(q)[0] < reach + 2.0 and math.dist(q, a) < L:
                        q = (q[0] + tdir[0] * 0.5, q[1] + tdir[1] * 0.5)
                    out.append({"c": q, "dir": tdir, "w": W.get(hw.replace("_link", ""), 7.0), "name": t.get("name", hw)})
                    break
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
            sl = "cone_orange" if k % 2 == 0 else "barrier_paint_white"
            for (w0, h0), (w1, h1) in zip(BARRIER, BARRIER[1:] + BARRIER[:1]):
                g.quad(sl, P(-0.58, w1, h1), P(0.58, w1, h1), P(0.58, w0, h0), P(-0.58, w0, h0))
        a = (mo["c"][0] - ux * half, mo["c"][1] - uy * half)
        b = (mo["c"][0] + ux * half, mo["c"][1] + uy * half)
        wall.quad("collision_invisible", (*a, -1.0), (*b, -1.0), (*b, 3.0), (*a, 3.0))
        wall.quad("collision_invisible", (*a, 3.0), (*b, 3.0), (*b, -1.0), (*a, -1.0))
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
TALL = {"Miko Mall": 18.0}


def build_buildings(cen, s_of, secs, s_max=560.0 + APPROACH, depth=45.0):
    """OSM footprints within `depth` m of the route between s 0 and s_max, both sides: extruded, flat roof, a shop band
    (rolling shutters) on the walls facing the road. Heights 2-3 storeys (seeded), named landmarks from TALL.
    ponytail: massing only - per-building detail (Street View 2024) comes in phase 3."""
    import random
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nodes = {nd.get("id"): ((float(nd.get("lon")) - O[1]) * 110574 * C, (float(nd.get("lat")) - O[0]) * 110574)
             for nd in r.findall("node")}
    k_max = next(i for i, s_ in enumerate(s_of) if s_ >= s_max)
    span = cen[:k_max + 1]
    slots = WALLS + ["roof_flat", "shutter_braga_grey", "concrete"]
    g = Geo(slots)
    n = 0
    for w in r.findall("way"):
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        if "building" not in t:
            continue
        ring = [nodes[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nodes]
        if len(ring) < 4:
            continue
        ring = ring[:-1] if ring[0] == ring[-1] else ring
        cx, cy = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        d, i = min((math.dist((cx, cy), q), j) for j, q in enumerate(span))
        if d > depth:
            continue
        cw, m, sw, dual = secs[i]
        reach = m / 2 + cw + KERB_W + sw
        if any(math.dist(q, cen[min(range(len(span)), key=lambda j: math.dist(q, span[j]))]) < reach for q in ring):
            continue                                                # footprint on the carriageway / walk (OSM offset)
        rnd = random.Random(int(w.get("id")))
        name = t.get("name", "")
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


def build_gate(cen, ig):
    import toll_gate as tg
    g = Geo(tg.SLOTS)
    a, b = cen[ig - 2], cen[ig + 2]
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)

    def letters(text, p0, facing, size, depth, slot):
        v, f = txt3d(text, size, depth, "C:/Windows/Fonts/arialbd.ttf")
        rx, ry = -facing[1], facing[0]                              # viewer's right when facing `facing`
        i0 = len(g.v)
        g.v += [(p0[0] + rx * x + facing[0] * (z + depth / 2), p0[1] + ry * x + facing[1] * (z + depth / 2), p0[2] + y) for x, y, z in v]
        g.uv += [(x, y) for x, y, z in v]
        for fc in f:
            g.f.append(tuple(i0 + k for k in fc))
            g.mi.append(g.slots.index(slot))
    tg.build(g, cen[ig], t, letters)
    return g, t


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


def export(objs, cen):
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
    print("TRACK folder", trk)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    segs = json.load(open(os.path.join(ROOT, "data", "widths", "widths.json")))["segments"]
    pts = load_route()
    cen, norm, s_of, secs, road, kerb, walk, grass, mark, wall, ig = build_road(pts, segs)
    objs = [road.obj("1ROAD_KOPO"), kerb.obj("1KERB_KOPO"), walk.obj("1SIDEWALK_KOPO"), grass.obj("1GRASS_KOPO_VERGE"),
            mark.obj("MARKINGS_KOPO"), wall.obj("1WALL_KOPO")]
    xs, ys = [p[0] for p in cen], [p[1] for p in cen]
    gnd = Geo(["ground_dirt_grass"])                                 # flat ground under everything
    x0, x1, y0, y1 = min(xs) - 150, max(xs) + 150, min(ys) - 150, max(ys) + 150
    gnd.quad("ground_dirt_grass", (x0, y0, -0.02), (x1, y0, -0.02), (x1, y1, -0.02), (x0, y1, -0.02))
    objs.append(gnd.obj("1GRASS_KOPO_GROUND"))
    mouths = side_mouths(cen, secs)
    for k0, k1 in ((1, 3), (len(cen) - 2, len(cen) - 4)):          # close both route ends
        dv = (cen[k1][0] - cen[k0][0], cen[k1][1] - cen[k0][1])
        L = math.hypot(*dv)
        cw, m, sw, d = secs[k0]
        mouths.append({"c": cen[k0], "dir": (dv[0] / L, dv[1] / L), "w": 2 * (m / 2 + cw + KERB_W + sw), "name": "route end"})
    bar, barw = build_barriers(mouths)
    objs += [bar.obj("BARRIERS_KOPO"), barw.obj("1WALL_BARRIERS_KOPO"), build_gate(cen, ig)[0].obj("GT_KOPO_1")]
    objs.append(build_buildings(cen, s_of, secs).obj("BUILDINGS_KOPO_GT_MIKO"))
    objs = [o for o in objs if o]
    n_sp = spawns(cen, s_of, ig)
    print("BUILD route", round(s_of[-1]), "m, side roads closed", len(mouths), "spawns", n_sp,
          "tris", sum(len(o.data.polygons) for o in objs))
    for mo in mouths:
        print("  closed", mo["name"], [round(v) for v in mo["c"]])
    os.makedirs(os.path.join(ROOT, "output"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "output", "kopo_area.blend"))
    if "--export" in sys.argv:
        export(objs, cen)


main()
