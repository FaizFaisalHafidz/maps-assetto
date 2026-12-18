"""GT Kopo -> Kopo Sayati T "depan showroom" (user 2026-12-17: "bangunan harus persis dengan yang di reallife ... kenapa
banyak benteng"): every OSM footprint around the access road as it is (kampung houses one by one, the warehouses), roof
class from the Esri imagery (data/akses/sat_analysis.json, scripts/akses_analysis.py): red clay tile / grey zinc-asbestos /
rusty tin as hipped roofs on the footprint, dark = flat concrete deck with a parapet; tree crowns where the imagery is
green. No random ruko, walls or shop bands here (frontage.py starts after the T).
ponytail: hip roof = each footprint corner joined to the long-axis ridge (fine for the near-rectangular footprints here,
odd for L-shapes); buildings without a SPEC get a random plaster; trees have no collision."""
import json
import math
import os
import random
import xml.etree.ElementTree as ET

from frontage import WALLS, inside, tree, wall

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOF = {"tile": "roof_tile_red", "rust": "tin_roof_brown", "metal": "zinc_corrugated", "dark": "roof_flat",
        "slate": "roof_grey_slate"}
# One by one from Street View 2026-09/11 (data/streetview/akses/<id>.jpg, scripts/akses_refs.py; user 2026-12-17 "bangunan
# apapun ... semirip mungkin satu persatu"): floors, wall, roof, balcony railing / shop front on the side facing the road.
SPEC = {
    "635508960": dict(floors=2, wall="brick_red_old", roof="tile"),                       # bare brick kampung
    "635508964": dict(floors=2, wall="plaster_white_aged", roof="tile"),                  # white, tall narrow windows
    "635508962": dict(floors=2, wall="plaster_pink_aged", roof="tile", balcony=True),     # pink, balcony railing
    "635508968": dict(floors=1, wall="plaster_stained_white", roof="metal"),              # shed behind the panel wall
    "635508436": dict(floors=1, wall="plaster_white_aged", roof="tile"),
    "635508439": dict(floors=1, wall="plaster_white_aged", roof="metal"),
    "635508447": dict(floors=2, wall="plaster_lightblue_aged", roof="metal", balcony=True),   # light blue kos block
    "635508448": dict(floors=2, wall="plaster_lightblue_aged", roof="metal", balcony=True),
    "635508467": dict(floors=1, wall="plaster_white_aged", roof="tile"),
    "635508488": dict(floors=2, wall="plaster_stained_white", roof="tile"),
    "635508500": dict(floors=1, wall="plaster_cream_aged", roof="tile", shop=True),        # warung row behind the barriers
    "635508496": dict(floors=1, wall="plaster_stained_white", roof="tile", shop=True),
    "635508503": dict(floors=1, wall="plaster_lightblue_aged", roof="metal", shop=True),
    "635508516": dict(floors=1, wall="plaster_stained_white", roof="metal", shop=True),
    "635508499": dict(floors=1, wall="plaster_stained_white", roof="metal", shop=True),   # shacks, blue doors
    "635508526": dict(floors=1, wall="plaster_pink_aged", roof="slate", shop=True),        # pink cafe
    "635508565": dict(floors=1, wall="plaster_yellow_aged", roof="slate", shop=True),      # ochre travel office
    "635507085": dict(floors=1, wall="plaster_cream_aged", roof="metal"),                 # guard post, asbestos hip
    "635507086": dict(floors=1, wall="plaster_grey", roof="metal"),                       # warehouse
    "635507076": dict(floors=1, wall="plaster_grey", roof="metal", h=5.5),               # warehouse behind the stone wall
    "635507092": dict(floors=1, wall="brick_dull", roof="none", h=3.0),                   # roofless brick wall
    "633131699": dict(floors=2, wall="plaster_stained_white", roof="metal"),
    "633131720": dict(floors=3, wall="plaster_dark_grey", roof="dark"),                   # dark grey block
}
# Road side (SV akses/635507085, 076; 635508488, 496-516): stone-clad wall + blue steel fence behind the exit road kerb at
# the warehouse compound; orange water barriers with black chevrons along the westbound kerb. (kind, side, x from, x to)
STREET = [("stone_blue", -1, 96.0, 140.0), ("water_barrier", 1, 125.0, 205.0)]
# Grey precast panel wall (SV akses/635508960-968, 436) along the entry road (OSM w852252737, westbound) on its far side,
# ~9 m from the carriageway centre behind the grass verge. Trees along the westbound kerb x 125-205 were cut (SV 2026-11).
PRECAST = [(85.0, -64.2), (28.2, -28.3)]          # ends where the bank starts (SV 439: slope, no wall)
# Kampung bank (SV akses/635508439, 447, 448): grass slope 4.5 m wide from the westbound kerb up to a plateau 1.8 m above
# the road; houses and trees on it sit at that level. (x from, x to, height, plateau depth)
BANK = (100.0, 136.0, 1.8, 55.0)                  # dual road only (edge() is the westbound kerb there)
CUT = (125.0, 205.0, 30.0)
SLOTS = WALLS + list(ROOF.values()) + ["bark", "tree_leaves", "tree_leaves_dark", "glass_curtain_blue", "metal_dark",
                                        "shop_glass_lit", "window_glass", "window_frame_white", "window_frame_dark_wood",
                                        "shutter_braga_grey", "roof_grey_slate", "plaster_lightblue_aged",
                                        "brick_red_old", "brick_dull", "plaster_pink_aged", "plaster_yellow_aged",
                                        "plaster_dark_grey", "plaster_stained_tan", "facade_plaster", "iron_fence",
                                        "sign_blue", "stone_rough", "paint_orange", "toll_jersey_chevron",
                                        "steel_painted_grey", "concrete_wall_rough", "turf_green", "ground_dirt_grass"]
# Not in OSM, traced on the Esri tiles + SV 2026-11 junction_showroom / junction_right_miko: the showroom hall with the white
# barrel roof east of the T, and the dark glass / louvre block at its south end. OSM fragments under them are dropped.
CUSTOM_DROP = {"633131654", "633131667"}
SHOWROOM = ((252.6, -170.7), (275.8, -142.3), 10.0)                 # ridge line ends, width (Alpha Padel courts)
GLASS = [(242.1, -174.1), (249.4, -171.0), (253.6, -182.5), (246.3, -185.2)]


def obb(ring):
    """Min-area rectangle over the edge directions -> centre, long axis unit, half long, half short."""
    best = None
    for a, b in zip(ring, ring[1:] + ring[:1]):
        L = math.dist(a, b)
        if L < 0.5:
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        pu = [p[0] * u[0] + p[1] * u[1] for p in ring]
        pv = [-p[0] * u[1] + p[1] * u[0] for p in ring]
        A = (max(pu) - min(pu)) * (max(pv) - min(pv))
        if best is None or A < best[0]:
            best = (A, u, pu, pv)
    _, u, pu, pv = best
    cu, cv = (max(pu) + min(pu)) / 2, (max(pv) + min(pv)) / 2
    hu, hv = (max(pu) - min(pu)) / 2, (max(pv) - min(pv)) / 2
    c = (cu * u[0] - cv * u[1], cu * u[1] + cv * u[0])
    return (c, u, hu, hv) if hu >= hv else (c, (-u[1], u[0]), hv, hu)


def opening(g, sl, a, b, u0, u1, z0, z1, d):
    """Panel on wall a-b (outward = right of a->b) from u0 to u1 m along it, d m proud of the wall."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (t[1], -t[0])
    p0 = (a[0] + t[0] * u0 + n[0] * d, a[1] + t[1] * u0 + n[1] * d)
    p1 = (a[0] + t[0] * u1 + n[0] * d, a[1] + t[1] * u1 + n[1] * d)
    wall(g, sl, p0, p1, z0, z1, n)


def openings(g, ring, floors, H, big, rnd, front=None, shop=False):
    """Windows (white frame + dark glass) every ~3 m per floor, one wooden door on the front wall (facing the road, else
    the longest); warehouses: a high window band and a grey rolling door. Shop: no ground windows on the front."""
    edges = list(zip(ring, ring[1:] + ring[:1]))
    j_door = front if front is not None else max(range(len(edges)), key=lambda j: math.dist(*edges[j]))
    for j, (a, b) in enumerate(edges):
        L = math.dist(a, b)
        if big:
            if j == j_door and L > 6.0:
                opening(g, "shutter_braga_grey", a, b, L / 2 - 2.0, L / 2 + 2.0, 0.0, 4.0, 0.03)
            for u in [x + 2.0 for x in range(0, int(L - 4.0), 6)]:
                opening(g, "window_glass", a, b, u, u + 2.0, 4.6, 5.4, 0.03)
            continue
        if L < 2.4:
            continue
        slots_ = [u for u in [1.0 + 3.0 * k for k in range(int((L - 1.0) // 3.0))] if u + 1.2 <= L - 0.6] or [L / 2 - 0.6]
        for f in range(floors):
            z = 3.2 * f
            if f == 0 and shop and j == j_door:
                continue
            for k, u in enumerate(slots_):
                if f == 0 and j == j_door and k == 0:
                    opening(g, "window_frame_dark_wood", a, b, u, u + 0.9, z, z + 2.1, 0.03)
                    continue
                if rnd.random() < 0.25:
                    continue
                opening(g, "window_frame_white", a, b, u - 0.08, u + 1.28, z + 0.92, z + 2.28, 0.02)
                opening(g, "window_glass", a, b, u, u + 1.2, z + 1.0, z + 2.2, 0.04)


def front_edge(ring, road):
    """Index of the edge (CCW ring, outward = right) facing the point `road` best, among edges >= 2 m."""
    best, jb = -2.0, None
    for j, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        L = math.dist(a, b)
        if L < 2.0:
            continue
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        d = math.dist(m, road) or 1.0
        c = ((b[1] - a[1]) * (road[0] - m[0]) + (a[0] - b[0]) * (road[1] - m[1])) / L / d
        if c > best:
            best, jb = c, j
    return jb


def shop_front(g, a, b, rnd):
    """Ground floor on wall a-b: grey rolling shutters / lit glass 2.5 m bays, zinc awning 1.8 m out, sign board."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (t[1], -t[0])
    for k in range(max(1, int(L // 2.6))):
        u0 = 0.3 + k * 2.6
        if u0 + 2.3 > L - 0.2:
            break
        opening(g, rnd.choice(("shutter_braga_grey", "shop_glass_lit", "shop_glass_lit")), a, b, u0, u0 + 2.3, 0.0, 2.6, 0.03)
    P = lambda u, o, z: (a[0] + t[0] * u + n[0] * o, a[1] + t[1] * u + n[1] * o, z)
    g.quad("zinc_corrugated", P(0, 0.05, 3.0), P(0, 1.8, 2.7), P(L, 1.8, 2.7), P(L, 0.05, 3.0))
    g.quad("zinc_corrugated", P(L, 0.05, 2.95), P(L, 1.8, 2.65), P(0, 1.8, 2.65), P(0, 0.05, 2.95))
    opening(g, rnd.choice(("sign_blue", "paint_orange", "plaster_white_aged")), a, b, 0.2, min(L - 0.2, 4.0), 3.05, 3.7, 0.06)


def balcony(g, a, b, z):
    """Upper-floor balcony on wall a-b: 1.1 m slab, iron railing 1 m (both faces)."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (t[1], -t[0])
    P = lambda u, o: (a[0] + t[0] * u + n[0] * o, a[1] + t[1] * u + n[1] * o)
    p0, p1, q0, q1 = P(0.2, 0.0), P(L - 0.2, 0.0), P(0.2, 1.1), P(L - 0.2, 1.1)
    g.quad("plaster_grey", (*q0, z), (*q1, z), (*p1, z), (*p0, z))                       # top (up)
    g.quad("plaster_grey", (*p0, z - 0.15), (*p1, z - 0.15), (*q1, z - 0.15), (*q0, z - 0.15))   # soffit (down)
    wall(g, "plaster_grey", q0, q1, z - 0.15, z, n)
    wall(g, "iron_fence", q0, q1, z, z + 1.0, n)
    wall(g, "iron_fence", q1, q0, z, z + 1.0, (-n[0], -n[1]))


def house(g, ring, roof, rnd, levels=0, spec=None, road=None):
    spec = spec or {}
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2
    if area < 0:
        ring, area = ring[::-1], -area                              # CCW: outward = right of each edge
    roof = spec.get("roof", roof)
    big = area > 350.0                                              # warehouse
    floors = spec.get("floors") or levels or (1 if big else rnd.choice((1, 1, 2) if roof != "dark" else (1, 2, 2)))
    H = spec.get("h") or (6.5 if big and not levels and "floors" not in spec else 3.2 * floors + rnd.uniform(0.0, 0.4))
    sl = spec.get("wall") or (rnd.choice(("plaster_white_aged", "plaster_grey", "plaster_stained_white")) if big
                              else rnd.choice(WALLS))
    for a, b in zip(ring, ring[1:] + ring[:1]):
        wall(g, sl, a, b, 0.0, H, (b[1] - a[1], a[0] - b[0]))
    fr = front_edge(ring, road) if road else None
    if roof == "none":                                              # bare wall shell, both faces
        for a, b in zip(ring, ring[1:] + ring[:1]):
            wall(g, sl, b, a, 0.0, H, (a[1] - b[1], b[0] - a[0]))
        return H
    openings(g, ring, floors, H, big, rnd, fr, spec.get("shop", False))
    if fr is not None:
        a, b = ring[fr], ring[(fr + 1) % len(ring)]
        if spec.get("shop"):
            shop_front(g, a, b, rnd)
        if spec.get("balcony") and floors > 1:
            balcony(g, a, b, 3.2)
    if roof == "dark":                                              # flat deck + 0.6 m parapet
        i0 = len(g.v)
        g.v += [(p[0], p[1], H) for p in ring]
        g.uv += [(p[0], p[1]) for p in ring]
        g.f.append(tuple(range(i0, i0 + len(ring))))
        g.mi.append(g.slots.index(ROOF[roof]))
        for a, b in zip(ring, ring[1:] + ring[:1]):
            wall(g, sl, a, b, H, H + 0.6, (b[1] - a[1], a[0] - b[0]))
        return H + 0.6
    c, u, hl, hs = obb(ring)
    rise = min(3.5, hs * (0.6 if roof == "tile" else 0.3))
    k = max(0.0, hl - hs)
    R = []
    for p in ring:
        t = max(-k, min(k, (p[0] - c[0]) * u[0] + (p[1] - c[1]) * u[1]))
        R.append((c[0] + u[0] * t, c[1] + u[1] * t))
    for j in range(len(ring)):
        a, b, ra, rb = ring[j], ring[(j + 1) % len(ring)], R[j], R[(j + 1) % len(ring)]
        if math.dist(ra, rb) < 0.05:
            g.tri(ROOF[roof], (*a, H), (*b, H), (*ra, H + rise))
        else:
            g.quad(ROOF[roof], (*a, H), (*b, H), (*rb, H + rise), (*ra, H + rise))
    return H + rise


def face(g, sl, pts, inner):
    """Quad / tri facing away from the point `inner`."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts[:3]
    nx, ny, nz = ((by - ay) * (cz - az) - (bz - az) * (cy - ay), (bz - az) * (cx - ax) - (bx - ax) * (cz - az),
                  (bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
    m = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
    if nx * (m[0] - inner[0]) + ny * (m[1] - inner[1]) + nz * (m[2] - inner[2]) < 0:
        pts = pts[::-1]
    (g.quad if len(pts) == 4 else g.tri)(sl, *pts)


def showroom(g):
    a, b, w = SHOWROOM
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (u[1], -u[0])
    H, R = 7.0, 5.0
    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    q = [(a[0] + n[0] * w / 2, a[1] + n[1] * w / 2), (b[0] + n[0] * w / 2, b[1] + n[1] * w / 2),
         (b[0] - n[0] * w / 2, b[1] - n[1] * w / 2), (a[0] - n[0] * w / 2, a[1] - n[1] * w / 2)]
    for k in range(4):                                              # SV akses/showroom: tan render, ribbon windows, white pilasters
        p0, p1 = q[k], q[(k + 1) % 4]
        out = ((p0[0] + p1[0]) / 2 - c[0], (p0[1] + p1[1]) / 2 - c[1])
        L_ = math.dist(p0, p1)
        wall(g, "plaster_stained_tan", p0, p1, 0.0, H, out)
        e0, e1 = (p1[0] - p0[0]) / L_, (p1[1] - p0[1]) / L_
        sg = 1 if (e1 * out[0] - e0 * out[1]) > 0 else -1          # wall(a, b) faces right of a->b when sg > 0
        a_, b_ = (p0, p1) if sg > 0 else (p1, p0)
        for u0 in [x * 4.6 + 0.8 for x in range(int((L_ - 1.0) // 4.6))]:
            opening(g, "window_glass", a_, b_, u0, u0 + 3.4, 4.3, 5.1, 0.03)
            opening(g, "window_frame_dark_wood", a_, b_, u0 - 0.05, u0 + 3.45, 4.25, 5.15, 0.02)
        for u0 in [x * 9.2 + 0.2 for x in range(int(L_ // 9.2) + 1)]:
            if u0 + 0.5 < L_:
                opening(g, "plaster_white_aged", a_, b_, u0, u0 + 0.5, 0.0, H, 0.12)
    N = 10                                                          # barrel vault over the long axis + gable fans
    P = lambda e, t: (e[0] - n[0] * math.cos(t) * w / 2, e[1] - n[1] * math.cos(t) * w / 2, H + R * math.sin(t))
    inner = (c[0], c[1], H)
    for j in range(N):
        t0, t1 = math.pi * j / N, math.pi * (j + 1) / N
        face(g, "facade_plaster", [P(a, t0), P(b, t0), P(b, t1), P(a, t1)], inner)   # white membrane
        for e in (a, b):
            face(g, "facade_plaster", [(e[0], e[1], H), P(e, t0), P(e, t1)], inner)
    f0 = (a[0] - n[0] * 13.0, a[1] - n[1] * 13.0)                     # parking fence on the road side: plinth + grey bars
    f1 = (b[0] - n[0] * 13.0, b[1] - n[1] * 13.0)
    for p0, p1, o in ((f0, f1, (-n[0], -n[1])), (f1, f0, n)):
        wall(g, "concrete_wall_rough", p0, p1, 0.0, 0.6, o)
        wall(g, "iron_fence", p0, p1, 0.6, 1.8, o)
    w0, w1 = (a[0] - n[0] * w / 2, a[1] - n[1] * w / 2), (b[0] - n[0] * w / 2, b[1] - n[1] * w / 2)
    face(g, "plaster_grey", [(*f0, 0.03), (*f1, 0.03), (*w1, 0.03), (*w0, 0.03)], (c[0], c[1], -1.0))   # paved parking
    return q


def glass_block(g):
    ring = GLASS
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring = ring[::-1]
    for a, b in zip(ring, ring[1:] + ring[:1]):
        out = (b[1] - a[1], a[0] - b[0])
        wall(g, "shop_glass_lit", a, b, 0.0, 3.5, out)             # SV akses/glass: dark vertical louvres over glass, 3 floors
        wall(g, "plaster_white_aged", a, b, 3.5, 4.1, out)
        wall(g, "window_frame_dark_wood", a, b, 4.1, 11.4, out)
        wall(g, "plaster_white_aged", a, b, 11.4, 12.2, out)
    i0 = len(g.v)
    g.v += [(p[0], p[1], 12.2) for p in ring]
    g.uv += [(p[0], p[1]) for p in ring]
    g.f.append(tuple(range(i0, i0 + len(ring))))
    g.mi.append(g.slots.index("roof_flat"))
    return ring


def street(g, cen, s_of, s_lo, s_hi, reach, edge):
    """STREET items along the route (side -1 = left / exit road, +1 = right / westbound), interpolated every 1.25 m."""
    n_ = len(cen)
    for kind, side, x0, x1 in STREET:
        ii = [i for i in range(n_ - 1) if s_lo <= s_of[i] <= s_hi and x0 <= cen[i][0] <= x1]
        if not ii:
            continue
        sa, sb = s_of[ii[0]], s_of[ii[-1]]
        k, s = ii[0], sa
        while s < sb:
            while s_of[k + 1] < s:
                k += 1
            f = (s - s_of[k]) / ((s_of[k + 1] - s_of[k]) or 1.0)
            dx, dy = cen[k + 1][0] - cen[k][0], cen[k + 1][1] - cen[k][1]
            L = math.hypot(dx, dy) or 1.0
            t, n = (dx / L, dy / L), (dy / L * side, -dx / L * side)          # n: away from the road centre
            c = (cen[k][0] + dx * f, cen[k][1] + dy * f)
            if kind == "stone_blue":
                o = reach(k) + 0.15
                P = lambda u, e: (c[0] + n[0] * (o + e) + t[0] * u, c[1] + n[1] * (o + e) + t[1] * u)
                a, b = P(-0.65, 0), P(0.65, 0)
                wall(g, "stone_rough", a, b, 0.0, 1.3, (-n[0], -n[1]))
                g.quad("concrete_wall_rough", (*a, 1.3), (*b, 1.3), (*P(0.65, 0.3), 1.3), (*P(-0.65, 0.3), 1.3))
                wall(g, "iron_fence", a, b, 1.3, 2.6, (-n[0], -n[1]))
                wall(g, "iron_fence", b, a, 1.3, 2.6, n)
                if int(s / 1.25) % 2 == 0:                                   # blue post every 2.5 m
                    wall(g, "sign_blue", P(-0.05, -0.02), P(0.05, -0.02), 1.3, 2.7, (-n[0], -n[1]))
                s += 1.25
            else:                                                            # water barrier 1.2 x 0.5 x 0.8, 1.35 m pitch
                o = edge(k) - 0.45
                P = lambda u, e: (c[0] + n[0] * (o + e) + t[0] * u, c[1] + n[1] * (o + e) + t[1] * u)
                fa, fb, ba, bb = P(-0.6, -0.25), P(0.6, -0.25), P(-0.6, 0.25), P(0.6, 0.25)
                wall(g, "toll_jersey_chevron", fa, fb, 0.0, 0.8, (-n[0], -n[1]), uv01=True)
                wall(g, "paint_orange", bb, ba, 0.0, 0.8, n)
                wall(g, "paint_orange", ba, fa, 0.0, 0.8, (-t[0], -t[1]))
                wall(g, "paint_orange", fb, bb, 0.0, 0.8, t)
                face(g, "paint_orange", [(*fa, 0.8), (*fb, 0.8), (*bb, 0.8), (*ba, 0.8)], (c[0], c[1], 0.0))
                s += 1.35


def precast(g):
    """Panel wall 2.0 m: 0.15 m panels between posts every 2.4 m, both faces, along PRECAST offset 9 m to its left."""
    for a, b in zip(PRECAST, PRECAST[1:]):
        L = math.dist(a, b)
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-t[1], t[0])                                                    # left of travel
        P = lambda u, e: (a[0] + t[0] * u + n[0] * (9.0 + e), a[1] + t[1] * u + n[1] * (9.0 + e))
        for k in range(int(L / 2.4)):
            u0, u1 = k * 2.4, (k + 1) * 2.4
            wall(g, "plaster_cream_aged", P(u0, 0), P(u1, 0), 0.0, 2.0, (-n[0], -n[1]))
            wall(g, "plaster_cream_aged", P(u1, 0.15), P(u0, 0.15), 0.0, 2.0, n)
            wall(g, "plaster_white_aged", P(u0 - 0.1, -0.06), P(u0 + 0.1, -0.06), 0.0, 2.1, (-n[0], -n[1]))   # post face


def bank(g, cen, s_of, s_lo, s_hi, edge):
    """BANK slope + plateau right of the route; -> z(p): plateau height for points on it, else 0."""
    x0, x1, H, D = BANK
    ii = [i for i in range(len(cen) - 1) if s_lo <= s_of[i] <= s_hi and x0 <= cen[i][0] <= x1]
    nv = {}
    for i in ii + [ii[-1] + 1]:
        a, b = cen[max(i - 1, 0)], cen[min(i + 1, len(cen) - 1)]
        L = math.dist(a, b) or 1.0
        nv[i] = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)              # right of travel
    o0 = lambda i: edge(i) + 0.2 + 0.4
    P = lambda i, o, z: (cen[i][0] + nv[i][0] * o, cen[i][1] + nv[i][1] * o, z)
    for i in ii:
        j = i + 1
        for (oa, za), (ob, zb), sl in (((0.0, 0.12), (4.5, H), "turf_green"), ((4.5, H), (D, H), "ground_dirt_grass"),
                                         ((D, H), (D + 6.0, -0.02), "ground_dirt_grass")):
            face(g, sl, [P(i, o0(i) + oa, za), P(j, o0(j) + oa, za), P(j, o0(j) + ob, zb), P(i, o0(i) + ob, zb)],
                 (cen[i][0], cen[i][1], -50.0))
    for i, sg in ((ii[0], -1), (ii[-1] + 1, 1)):                    # end faces
        t = (-nv[i][1] * sg, nv[i][0] * sg)
        for (oa, za), (ob, zb) in (((0.0, 0.12), (4.5, H)), ((4.5, H), (D, H)), ((D, H), (D + 6.0, -0.02))):
            q = [P(i, o0(i) + oa, -0.02), P(i, o0(i) + ob, -0.02), P(i, o0(i) + ob, zb), P(i, o0(i) + oa, za)]
            m = (q[0][0] - t[0], q[0][1] - t[1], 0.0)
            face(g, "ground_dirt_grass", q, m)
    near = lambda p: min(ii, key=lambda i: math.dist(p, cen[i]))

    def z(p):
        i = near(p)
        d = (p[0] - cen[i][0]) * nv[i][0] + (p[1] - cen[i][1]) * nv[i][1]
        inside_x = x0 + 1.0 < cen[i][0] < x1 - 1.0
        return H if inside_x and o0(i) + 4.5 <= d <= o0(i) + D else 0.0
    return z


def lift(g, v0, dz):
    if dz:
        g.v[v0:] = [(x, y, z_ + dz) for x, y, z_ in g.v[v0:]]


def build(Geo, cen, s_of, s_lo, s_hi, corridor, reach, depth=130.0, edge=None):
    """Buildings + trees whose nearest route sample lies in s_lo..s_hi (within `depth` m). Returns geo with .ids (OSM
    ways done here: build_buildings skips them) and .polys."""
    A = json.load(open(os.path.join(ROOT, "data", "akses", "sat_analysis.json")))
    O = (-6.9556, 107.5800)
    C = math.cos(math.radians(O[0]))
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nd = {n.get("id"): ((float(n.get("lon")) - O[1]) * 110574 * C, (float(n.get("lat")) - O[0]) * 110574) for n in r.findall("node")}
    near = lambda p: min(range(0, len(cen), 2), key=lambda i: math.dist(p, cen[i]))
    ours = lambda p, i: s_lo <= s_of[i] <= s_hi and math.dist(p, cen[i]) < depth
    g = Geo(SLOTS)
    g.ids, g.polys = set(CUSTOM_DROP), [showroom(g), glass_block(g)]
    zb = bank(g, cen, s_of, s_lo, s_hi, edge) if edge else (lambda p: 0.0)
    for w in r.findall("way"):
        b = A["buildings"].get(w.get("id"))
        if not b or w.get("id") in CUSTOM_DROP:
            continue
        t = {x.get("k"): x.get("v") for x in w.findall("tag")}
        ring = [nd[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nd]
        ring = ring[:-1] if ring[0] == ring[-1] else ring
        cx, cy = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        i = near((cx, cy))
        if not ours((cx, cy), i):
            continue
        if any(math.dist(q, c_) < h for q in ring for c_, h in corridor) or \
                any(math.dist(q, cen[near(q)]) < reach(near(q)) for q in ring):
            continue                                                # footprint on a carriageway (OSM offset)
        g.ids.add(w.get("id"))
        g.polys.append(ring)
        v0 = len(g.v)
        house(g, ring, b["roof"], random.Random(int(w.get("id"))), int(float(t.get("building:levels", 0) or 0)),
              SPEC.get(w.get("id")), cen[near((cx, cy))])
        lift(g, v0, zb((cx, cy)))
    rnd, n_t = random.Random(41), 0
    for x, y in A["trees"]:
        i = near((x, y))
        if CUT[0] <= cen[i][0] <= CUT[1] and math.dist((x, y), cen[i]) < reach(i) + CUT[2] and \
                (cen[min(i + 1, len(cen) - 1)][1] - cen[i][1]) * (x - cen[i][0]) - (cen[min(i + 1, len(cen) - 1)][0] - cen[i][0]) * (y - cen[i][1]) > 0:
            continue                                                # right of the route (westbound side): cut
        if not ours((x, y), i) or math.dist((x, y), cen[i]) < reach(i) + 1.0 or \
                any(math.dist((x, y), c_) < h for c_, h in corridor) or any(inside((x, y), P) for P in g.polys):
            continue
        v0 = len(g.v)
        tree(g, (x, y), rnd, big=True)
        lift(g, v0, zb((x, y)))
        n_t += 1
    if edge:
        street(g, cen, s_of, s_lo, s_hi, reach, edge)
        precast(g)
    print("AKSES buildings", len(g.ids), "trees", n_t)
    return g
