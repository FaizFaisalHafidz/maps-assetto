"""
jalan.py: street furniture and road dressing for Jl. Diponegoro (R4, 2026-10-09), built in world coordinates on top of
the blockout roads (scanned by ray casts, so everything follows the real kerb lines and the slope):
  lamps       modern octagonal grey poles with an LED arm every ~32 m, staggered both sides; classic white double-globe
              lamps along the Gedung Sate / Gasibu frontage
  utility     concrete utility poles on the south walk with sagging cable bundles (the Bandung look), cross-road drops
  signs       no-parking plates, blue pedestrian-crossing plates by the zebras
  markings    dashed lane lines, solid edge lines, zebra crossings
  halte       small bus shelters / stop poles at the OSM bus stops
  barriers    red / white water-barrier rows closing every side street ~12 m in
  houses      generic upgrade of the remaining OSM boxes near the route (window grid, plinth, hip roof)
Positions follow the Street View 2024 survey (R2 report section 8); spacings ESTIMATED.
"""
import math

from braga_geo import cylinder
from braga_row_buildings import Fac, hip_roof

ROUTE = [(-380, 175), (-301, 122), (-195, 125), (0, 128), (72, 138), (300, 146), (550, 150), (860, 155), (960, 157)]


def road_y(x):
    for (a, ya), (b, yb) in zip(ROUTE, ROUTE[1:]):
        if a <= x <= b:
            return ya + (yb - ya) * (x - a) / (b - a)
    return ROUTE[0][1] if x < ROUTE[0][0] else ROUTE[-1][1]


def scan(cast, x, y0, y1, step=0.25):
    """[(y, cls, z)] along a north-south line; cls R road, S sidewalk / kerb, M median, T terrain, - nothing."""
    out, y = [], y0
    while y <= y1:
        nm, z = cast(x, y)
        cls = ("R" if nm.startswith("ROAD") else "S" if nm.startswith(("SIDEWALK", "CURB")) else
               "M" if nm.startswith("MEDIAN") else "T" if nm.startswith("TERRAIN") else "-")
        out.append((y, cls, z))
        y += step
    return out


def runs(line, cls):
    rr, cur = [], None
    for y, c, z in line:
        if c == cls:
            if cur is None:
                cur = [y, y, z]
            cur[1] = y
        elif cur is not None:
            rr.append(tuple(cur))
            cur = None
    if cur is not None:
        rr.append(tuple(cur))
    return rr


def profile(cast, x):
    """Main-road cross section at x: road runs near the route line, outer kerbs, sidewalk presence, z."""
    ry = road_y(x)
    line = scan(cast, x, ry - 24.0, ry + 24.0)
    rr = [r for r in runs(line, "R") if abs((r[0] + r[1]) / 2 - ry) < 14.0 and r[1] - r[0] > 3.0]
    if not rr:
        return None
    s_k, n_k = min(r[0] for r in rr), max(r[1] for r in rr)
    cls_at = lambda yy: next((c for y, c, z in line if abs(y - yy) < 0.13), "-")
    return {"x": x, "runs": rr, "south": s_k, "north": n_k, "z": rr[0][2],
            "walk_s": cls_at(s_k - 1.5) == "S", "walk_n": cls_at(n_k + 1.5) == "S",
            "z_s": next((z for y, c, z in line if abs(y - (s_k - 1.0)) < 0.13), rr[0][2]),
            "z_n": next((z for y, c, z in line if abs(y - (n_k + 1.0)) < 0.13), rr[-1][2])}


# ------------------------------------------------------------------------------------------------- props
def lamp_modern(F, x, y, z, side, h=9.0):
    """Octagonal grey pole, single curved arm over the road (side = +1 arm points north), LED head."""
    cylinder(F.g, x, y, z - 0.3, z + h, 0.11, 8, F.S("metal_box_grey"), r_top=0.07)
    F.bx(x - 0.2, x + 0.2, y - 0.2, y + 0.2, z - 0.3, z + 0.5, "concrete_stained")
    for k in range(6):
        t0, t1 = k / 6, (k + 1) / 6
        ya, yb = y + side * 1.8 * t0, y + side * 1.8 * t1
        za, zb = z + h + 0.35 * math.sin(t0 * math.pi * 0.6), z + h + 0.35 * math.sin(t1 * math.pi * 0.6)
        F.bx(x - 0.04, x + 0.04, min(ya, yb), max(ya, yb), min(za, zb) - 0.04, max(za, zb) + 0.04, "metal_box_grey")
    hy = y + side * 1.9
    F.bx(x - 0.18, x + 0.18, hy - 0.35, hy + 0.35, z + h + 0.15, z + h + 0.32, "metal_box_grey")
    F.bx(x - 0.15, x + 0.15, hy - 0.3, hy + 0.3, z + h + 0.12, z + h + 0.15, "lamp_glass")


def lamp_classic(F, x, y, z, h=4.2):
    """White classic pole with two globes on a cross arm (Gedung Sate / Gasibu frontage)."""
    F.bx(x - 0.22, x + 0.22, y - 0.22, y + 0.22, z - 0.3, z + 0.6, "plaster_white_aged")
    cylinder(F.g, x, y, z + 0.6, z + h, 0.08, 10, F.S("plaster_white_aged"), r_top=0.06)
    F.bx(x - 0.75, x + 0.75, y - 0.04, y + 0.04, z + h - 0.1, z + h, "plaster_white_aged")
    for sx in (-0.7, 0.7):
        F.bx(x + sx - 0.2, x + sx + 0.2, y - 0.2, y + 0.2, z + h, z + h + 0.42, "lamp_glass")


def utility_pole(F, x, y, z, h=9.0):
    cylinder(F.g, x, y, z - 0.3, z + h, 0.17, 8, F.S("concrete_pole"), r_top=0.11)
    for k, zz in enumerate((h - 0.6, h - 1.4)):
        F.bx(x - 0.06, x + 0.06, y - 0.7, y + 0.7, z + zz - 0.05, z + zz + 0.05, "utility_pole_rust")
    F.bx(x - 0.25, x + 0.25, y - 0.15, y + 0.15, z + h - 3.2, z + h - 2.6, "metal_box_grey")      # junction box
    for k in range(5):                                                                        # coiled spare cable
        F.bx(x - 0.3 + 0.02 * k, x + 0.3 - 0.02 * k, y + 0.18, y + 0.24, z + h - 2.4 + 0.06 * k, z + h - 2.36 + 0.06 * k, "cable_black")


def cable(F, a, b, sag=0.6, n=8, r=0.025, slot="cable_black"):
    """Sagging cable from world point a to b, n straight pieces (thin square tubes)."""
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t))
           for t in (k / n for k in range(n + 1))]
    for p, q in zip(pts, pts[1:]):
        d = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1.0
        hx, hy = -d[1] / L * r, d[0] / L * r                                                  # horizontal offset
        for (ox, oy, oz) in ((hx, hy, 0.0), (-hx, -hy, 0.0), (0.0, 0.0, r), (0.0, 0.0, -r)):
            pass
        quad = [(p[0] + hx, p[1] + hy, p[2]), (q[0] + hx, q[1] + hy, q[2]), (q[0] - hx, q[1] - hy, q[2]), (p[0] - hx, p[1] - hy, p[2])]
        quad2 = [(p[0], p[1], p[2] + r), (q[0], q[1], q[2] + r), (q[0], q[1], q[2] - r), (p[0], p[1], p[2] - r)]
        for qd in (quad, quad2):
            b0 = len(F.g["verts"])
            F.g["verts"] += qd
            F.g["uvs"] += [(0, 0), (1, 0), (1, 1), (0, 1)]
            F.g["faces"] += [(b0, b0 + 1, b0 + 2, b0 + 3), (b0 + 3, b0 + 2, b0 + 1, b0)]
            F.g["material_indices"] += [F.S(slot)] * 2


def round_plate(F, x, y, z, nx, kind="no_parking", r=0.3):
    """Round traffic plate on a post, plate facing (nx, 0). kind: no_parking (blue + red ring + slash), crossing (blue square)."""
    cylinder(F.g, x, y, z - 0.3, z + 2.6, 0.035, 6, F.S("metal_box_grey"))
    px = x + nx * 0.05
    if kind == "crossing":
        F.bx(px - 0.01, px + 0.01, y - 0.3, y + 0.3, z + 2.0, z + 2.6, "sign_blue")
        F.bx(px + nx * 0.012 - 0.005, px + nx * 0.012 + 0.005, y - 0.2, y + 0.2, z + 2.05, z + 2.12, "plaster_white_aged")
        F.bx(px + nx * 0.012 - 0.005, px + nx * 0.012 + 0.005, y - 0.06, y + 0.06, z + 2.12, z + 2.48, "plaster_white_aged")
        return
    zc = z + 2.3
    for k in range(8):                                                                       # disc = 8 slices
        a = math.pi / 2 * (k + 0.5) / 8
        w, h = r * math.cos(a), r * math.sin(a)
        F.bx(px - 0.01, px + 0.01, y - w, y + w, zc - h, zc + h, "sign_red")
        F.bx(px + nx * 0.012 - 0.005, px + nx * 0.012 + 0.005, y - w * 0.78, y + w * 0.78, zc - h * 0.78, zc + h * 0.78, "sign_blue")
    for k in range(6):                                                                       # red slash
        t = (k + 0.5) / 6 - 0.5
        F.bx(px + nx * 0.02 - 0.005, px + nx * 0.02 + 0.005, y + t * 0.42 - 0.05, y + t * 0.42 + 0.05, zc - t * 0.42 - 0.05,
             zc - t * 0.42 + 0.05, "sign_red")


def halte(F, x, y, z, face):
    """Small bus stop: blue 'BUS' plate on a pole + 3 m shelter (4 posts, flat roof, bench). face = +1 road is north."""
    cylinder(F.g, x - 2.2, y, z - 0.3, z + 2.8, 0.04, 6, F.S("metal_box_grey"))
    F.bx(x - 2.22, x - 2.18, y - 0.3, y + 0.3, z + 2.2, z + 2.8, "sign_blue")
    for sx in (-1.4, 1.4):
        for sy in (0.0, -1.2):
            F.bx(x + sx - 0.04, x + sx + 0.04, y - face * sy - 0.04, y - face * sy + 0.04, z, z + 2.4, "metal_box_grey")
    F.bx(x - 1.6, x + 1.6, y - face * 1.4 - 0.1 if face > 0 else y - 0.1, y + 0.1 if face > 0 else y + 1.4 + 0.1, z + 2.4, z + 2.5,
         "rri_blue")
    F.bx(x - 1.3, x + 1.3, y - face * 1.0 - 0.2, y - face * 1.0 + 0.2, z + 0.42, z + 0.47, "metal_box_grey")


def water_barrier(F, x, y, z, ang, slot):
    """1.2 m water-filled barrier rotated by ang (radians, long axis)."""
    c, s = math.cos(ang), math.sin(ang)
    xf = lambda p: (x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c, z + p[2])
    from braga_geo import box
    box(F.g, -0.6, 0.6, -0.25, 0.25, 0.0, 0.55, F.S(slot), xf=xf)
    box(F.g, -0.55, 0.55, -0.15, 0.15, 0.55, 0.8, F.S(slot), xf=xf)


def marking_quad(F, x0, y0, x1, y1, w, z, slot="road_paint_white"):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    b0 = len(F.g["verts"])
    F.g["verts"] += [(x0 + nx, y0 + ny, z), (x1 + nx, y1 + ny, z), (x1 - nx, y1 - ny, z), (x0 - nx, y0 - ny, z)]
    F.g["uvs"] += [(0, 0), (1, 0), (1, 1), (0, 1)]
    F.g["faces"].append((b0 + 3, b0 + 2, b0 + 1, b0))
    F.g["material_indices"].append(F.S(slot))


# ------------------------------------------------------------------------------------------------- houses
def generic_house(F, ring, h, seed):
    """Replace an OSM box: oriented rectangle of the footprint, white / cream plaster walls with a window grid, dark
    plinth, hip roof (red or brown tiles)."""
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    best = None
    for i in range(len(ring)):                                                               # min-area rect over edge directions
        a, b = ring[i], ring[(i + 1) % len(ring)]
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        c, s = math.cos(ang), math.sin(ang)
        us = [(p[0] - cx) * c + (p[1] - cy) * s for p in ring]
        vs = [-(p[0] - cx) * s + (p[1] - cy) * c for p in ring]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]:
            best = (area, ang, min(us), max(us), min(vs), max(vs))
    _, ang, u0, u1, v0, v1 = best
    c, s = math.cos(ang), math.sin(ang)
    W, D = u1 - u0, v1 - v0
    if W < 3.0 or D < 3.0:
        return
    A = (cx + c * u0 - s * v1, cy + s * u0 + c * v1)                                          # front edge = +v side
    corners = [(cx + c * uu - s * vv, cy + s * uu + c * vv) for uu in (u0, u1) for vv in (v0, v1)] + [A]
    gzs = [F.gz_at(p) for p in corners]
    Fh = Fac(A, (-s, c), max(gzs), g=F.g, slots=F.slots, name=f"H{seed}", lit_pct=30)
    Fh.base_drop = min(gzs) - max(gzs) - 0.4
    wall = ("plaster_white_aged", "plaster_cream_aged", "plaster_stained_white", "plaster_yellow_aged")[seed % 4]
    roof = ("roof_tile_red", "roof_tile_sate", "roof_dark_grey")[seed % 3]
    levels = max(1, int(round(h / 3.5)))
    H = levels * 3.4 + 0.4
    Fh.bx(0.0, W, -D, -0.3, -0.8, H, wall)
    Fh.bx(-0.05, W + 0.05, -0.3, 0.06, -0.8, 0.6, "plinth_black")
    nb = max(1, int(W / 3.2))
    ops = []
    for k in range(nb):
        cu = W * (k + 0.5) / nb
        for lv in range(levels):
            ops.append((cu - 0.65, cu + 0.65, 1.0 + lv * 3.4, 2.6 + lv * 3.4))
    Fh.skin(0.0, W, 0.6, H, ops, wall)
    for (a_, b_, z0, z1) in ops:
        Fh.window(a_, b_, z0, z1, "window_frame_dark_wood" if seed % 2 else "window_frame_white", cols=2, rows=1, key="H", fw=0.06)
    hip_roof(Fh, -0.7, W + 0.7, -D - 0.7, 0.7, H, min(3.5, 0.35 * min(W, D) + 1.0), roof)
