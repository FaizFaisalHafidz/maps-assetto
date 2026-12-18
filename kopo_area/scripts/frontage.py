"""Street frontage along Kopo (user 2026-12-17 "lanjut ruko, miko, tiang dan pohon"), from SV 2026-11
data/streetview/sayati: 1-3 storey ruko rows with shutters / shop glass and big colour signboards over a parking forecourt,
low concrete walls (graffiti) and fences in the gaps, concrete power poles both sides every ~40 m with a dense cable
bundle and cross-road spans, PJU lamp arms, trees in the gaps.
ponytail: seeded procedural (no per-shop modelling); poles / trees have no collision (they stand behind the kerb)."""
import json
import math
import os
import random

SIGNS = ["sign_red", "sign_blue", "sign_green", "sign_board_yellow", "bs_alfamart", "bs_indomaret", "awning_maroon",
         "sv_banner_bakmi", "sv_banner_soto", "sv_banner_ayam", "sv_sign_nusantara", "sv_banner_taurus"]
WALLS = ["plaster_white_aged", "plaster_cream_aged", "plaster_stained_white", "plaster_yellow_aged", "plaster_grey",
         "plaster_old_white", "plaster_pink_aged", "plaster_lightblue_aged"]
BOARDS = ["braga_f3x_billboard", "braga_aston_billboard", "tira_snow_billboard", "poster_ocbc"]
# Real brand signs at their SV spot (2026-11, data/streetview/sayati): texture, view, photo px x0 x1, y top bottom,
# kind (facade = on a shop front / OSM footprint, pole = free-standing facing the camera), extra offset beyond the walk,
# side override (+1 right of travel). pole_z: offset field = board bottom height, depth taken from the photo row. Placed by casting the photo ray back into the model (cam 2.5 m, pitch 0, fov 90).
BRANDS = [("kopo_mowilex", "s340_ahead", 795, 916, 211, 272, "facade", 4.0, 0),
          ("kopo_avitex", "s340_ahead", 913, 1023, 249, 336, "facade", 4.0, 0),
          ("kopo_bquik", "s340_ahead", 208, 282, 241, 298, "facade", 4.0, 0),
          ("bs_alfamart", "s520_back", 190, 275, 170, 222, "pole", 1.5, 0),
          ("kopo_biznet", "s580_ahead", 432, 636, 137, 248, "pole_z", 8.0, -1),   # ray ~ along the road: place by height
          ("kopo_panin_atm", "s580_ahead", 733, 773, 211, 247, "pole", 0.8, 0),
          ("kopo_sedaap_banner", "s580_ahead", 753, 936, 257, 309, "pole", 2.0, 0),
          ("kopo_bebek_om_aris", "s610_ahead", 12, 146, 48, 180, "pole", 0.8, 0),
          ("kopo_aiko", "s610_ahead", 304, 387, 158, 219, "pole", 2.0, 0),
          ("logo_starbucks", "s610_ahead", 226, 270, 207, 251, "facade", 4.0, 0),
          ("kopo_mcd", "s610_ahead", 655, 705, 172, 232, "pole", 1.5, 0)]
VIEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "streetview", "sayati", "views.json")
SLOTS = WALLS + SIGNS + BOARDS + [b[0] for b in BRANDS] + ["shutter_braga_grey", "shop_glass_lit", "window_glass", "roof_flat", "tin_roof_brown", "concrete",
                         "concrete_wall_rough", "graffiti_tags", "iron_fence", "concrete_pole", "metal_dark", "cable_black",
                         "metal_lamp_paint", "lamp_glass", "bark", "tree_leaves", "tree_leaves_dark"]


def inside(p, poly):
    c = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) * (bx - ax) / (by - ay):
            c = not c
    return c


def wall(g, sl, a, b, z0, z1, out, uv01=False):
    """Vertical quad a-b from z0 to z1 facing the direction `out` (UV: metres along, z; or 0..1 over the panel)."""
    if (b[1] - a[1]) * out[0] - (b[0] - a[0]) * out[1] < 0:
        a, b = b, a
    L = math.dist(a, b)
    g.quad(sl, (*a, z0), (*b, z0), (*b, z1), (*a, z1),
           [(0, 0), (1, 0), (1, 1), (0, 1)] if uv01 else [(0, z0), (L, z0), (L, z1), (0, z1)])


def box(g, sl, c, t, n, w, d, z0, z1, top=None):
    """Box centred on c, w along t, d along n."""
    P = lambda u, v: (c[0] + t[0] * u + n[0] * v, c[1] + t[1] * u + n[1] * v)
    q = [P(-w / 2, -d / 2), P(w / 2, -d / 2), P(w / 2, d / 2), P(-w / 2, d / 2)]
    for k in range(4):
        a, b = q[k], q[(k + 1) % 4]
        m = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1])
        wall(g, sl, a, b, z0, z1, m)
    g.quad(top or sl, *[(*p, z1) for p in q])


def tree(g, c, rnd, big=False):
    h, r = (rnd.uniform(4.5, 7.0), rnd.uniform(3.2, 4.8)) if big else (rnd.uniform(3.0, 4.5), rnd.uniform(2.2, 3.6))
    box(g, "bark", c, (1, 0), (0, 1), 0.35, 0.35, 0.0, h + 0.5)
    sl = rnd.choice(("tree_leaves", "tree_leaves_dark"))
    zc = h + r * 0.7
    V = [(0, 0, 1), (0, 0, -1)] + [(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
                                   for e in (0.45, -0.45) for a in [k * math.pi / 3 + (0.5 if e < 0 else 0) for k in range(6)]]
    P = [(c[0] + x * r * rnd.uniform(0.85, 1.1), c[1] + y * r * rnd.uniform(0.85, 1.1), zc + z * r * 0.75) for x, y, z in V]
    up, lo = P[2:8], P[8:14]
    for k in range(6):                                              # top cap, band, bottom cap (outward)
        g.tri(sl, P[0], up[k], up[(k + 1) % 6])
        g.quad(sl, up[(k + 1) % 6], up[k], lo[k], lo[(k + 1) % 6])
        g.tri(sl, P[1], lo[(k + 1) % 6], lo[k])


def _hit(o, d, segs):
    """Nearest t > 0 where ray o + t d crosses one of the segments."""
    best = None
    for a, b in segs:
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-9:
            continue
        t = ((a[0] - o[0]) * ey - (a[1] - o[1]) * ex) / den
        u = ((a[0] - o[0]) * d[1] - (a[1] - o[1]) * d[0]) / den
        if t > 0.5 and 0 <= u <= 1 and (best is None or t < best):
            best = t
    return best


def brands(g, cen, norm, reach, polys):
    """BRANDS boards; returns the footprints of the shop blocks made behind facade boards (ruko keep out)."""
    V = json.load(open(VIEWS))
    made = []
    for sl, vk, x0, x1, yt, yb, kind, off, side in BRANDS:
        cam, yaw = V[vk]["pano_xy"], V[vk]["yaw"]
        ray = lambda px: (math.sin(math.radians(yaw) + math.atan((px - 512) / 512)),
                          math.cos(math.radians(yaw) + math.atan((px - 512) / 512)))
        fwd = ray(512)
        rc = ray((x0 + x1) / 2)
        i = min(range(len(cen)), key=lambda k: math.dist(cen[k], cam))
        sg = side or (1 if rc[0] * norm[i][0] + rc[1] * norm[i][1] > 0 else -1)
        line = [(cen[k][0] + norm[k][0] * sg * (reach(k) + off), cen[k][1] + norm[k][1] * sg * (reach(k) + off))
                for k in range(len(cen))]
        segs = list(zip(line, line[1:]))
        if kind == "facade":                                        # on an OSM footprint (Miko) if the ray meets one first
            osm = [e for P in polys for e in zip(P, P[1:] + P[:1])]
            tl, to = _hit(cam, rc, segs), _hit(cam, rc, osm)
            if to and (tl is None or to < tl):
                segs = osm
        t = (_hit(cam, rc, segs) if kind != "pole_z" else
             (off - 2.5) * 512 / (320 - yb) / (rc[0] * fwd[0] + rc[1] * fwd[1]))
        if t is None:
            print("BRAND miss", sl)
            continue
        P = (cam[0] + rc[0] * t, cam[1] + rc[1] * t)
        dc = (P[0] - cam[0]) * fwd[0] + (P[1] - cam[1]) * fwd[1]    # camera depth -> heights from photo rows
        z0, z1 = 2.5 + dc * (320 - yb) / 512, 2.5 + dc * (320 - yt) / 512
        n = (norm[i][0] * sg, norm[i][1] * sg)
        if kind != "facade":
            r = (math.cos(math.radians(yaw)), -math.sin(math.radians(yaw)))   # board square to the camera
            w = dc * (x1 - x0) / 512
            a, b = (P[0] - r[0] * w / 2, P[1] - r[1] * w / 2), (P[0] + r[0] * w / 2, P[1] + r[1] * w / 2)
            g.quad(sl, (*a, z0), (*b, z0), (*b, z1), (*a, z1), [(0, 0), (1, 0), (1, 1), (0, 1)])
            a_, b_ = (a[0] + fwd[0] * 0.06, a[1] + fwd[1] * 0.06), (b[0] + fwd[0] * 0.06, b[1] + fwd[1] * 0.06)
            g.quad("metal_dark", (*b_, z0), (*a_, z0), (*a_, z1), (*b_, z1))   # back, not coplanar (z-fight)
            for q in ((a, b) if w > 4.0 else (P,)):
                box(g, "metal_dark", q, r, fwd, 0.3, 0.3, 0.0, z0)
        else:
            ta, tb = _hit(cam, ray(x0), segs), _hit(cam, ray(x1), segs)
            if ta is None or tb is None:
                print("BRAND miss edge", sl)
                continue
            a = (cam[0] + ray(x0)[0] * ta - n[0] * 0.15, cam[1] + ray(x0)[1] * ta - n[1] * 0.15)
            b = (cam[0] + ray(x1)[0] * tb - n[0] * 0.15, cam[1] + ray(x1)[1] * tb - n[1] * 0.15)
            wall(g, sl, a, b, z0, z1, (-n[0], -n[1]), uv01=True)
            if segs is not osm:                                     # shop block behind the board
                fa, fb = (a[0] + n[0] * 0.15, a[1] + n[1] * 0.15), (b[0] + n[0] * 0.15, b[1] + n[1] * 0.15)
                ba, bb = (fa[0] + n[0] * 12, fa[1] + n[1] * 12), (fb[0] + n[0] * 12, fb[1] + n[1] * 12)
                H = max(z1 + 0.8, 7.5)
                wall(g, "shop_glass_lit", fa, fb, 0.0, min(3.3, z0), (-n[0], -n[1]))
                if z0 > 3.3:
                    wall(g, "plaster_white_aged", fa, fb, 3.3, z0, (-n[0], -n[1]))
                wall(g, "plaster_white_aged", fa, fb, z1, H, (-n[0], -n[1]))
                for q0, q1, o in ((fa, ba, None), (fb, bb, None), (ba, bb, n)):
                    wall(g, "plaster_white_aged", q0, q1, 0.0, H, o or ((q0[0] - P[0]), (q0[1] - P[1])))
                g.quad("roof_flat", (*fa, H), (*fb, H), (*bb, H), (*ba, H))
                made.append([fa, fb, bb, ba])
            segs = None
        print("BRAND", sl, kind, "side", sg, "at", round(P[0], 1), round(P[1], 1), "z", round(z0, 1), round(z1, 1))
    return made


def build(Geo, cen, norm, s_of, secs, kerb_w, s0, s1, corridor, polys, skip=()):
    """Ruko / walls / trees both sides between route s0..s1 (s_of units), poles + cables + lamps along the walk."""
    g = Geo(SLOTS)
    polys = polys + brands(g, cen, norm, lambda i: secs[i][1] / 2 + secs[i][0] + kerb_w + secs[i][2], polys)
    n_unit = n_tree = n_pole = 0
    idx = lambda s: min(len(s_of) - 1, max(0, next((i for i, v in enumerate(s_of) if v >= s), len(s_of) - 1)))
    reach = lambda i: secs[i][1] / 2 + secs[i][0] + kerb_w + secs[i][2]
    blocked = lambda p: any(math.dist(p, c) < r for c, r in corridor) or any(inside(p, P) for P in polys)
    for sg in (1, -1):
        rnd = random.Random(7 if sg > 0 else 11)
        s = s0
        while s < s1:
            if any(a <= s <= b for a, b in skip):
                s += 2.0
                continue
            w = rnd.uniform(4.0, 6.5)
            i = idx(s + w / 2)
            t = (-norm[i][1], norm[i][0])                           # along travel
            n = (norm[i][0] * sg, norm[i][1] * sg)                  # away from the road
            fore = rnd.choice((2.0, 3.0, 4.5, 6.0))
            o = reach(i) + fore
            d = rnd.uniform(10.0, 14.0)
            c = (cen[i][0] + n[0] * (o + d / 2), cen[i][1] + n[1] * (o + d / 2))
            corners = [(c[0] + t[0] * u + n[0] * v, c[1] + t[1] * u + n[1] * v) for u in (-w / 2, w / 2) for v in (-d / 2, d / 2)]
            if any(blocked(p) for p in corners + [c]):
                s += 2.0
                continue
            road = (-n[0], -n[1])
            roll = rnd.random()
            if roll >= 0.2:                                         # paved forecourt / parking in front (SV s340, s520)
                q0 = [(cen[i][0] + n[0] * reach(i) + t[0] * u, cen[i][1] + n[1] * reach(i) + t[1] * u) for u in (-w / 2, w / 2)]
                q1 = [(p_[0] + n[0] * fore, p_[1] + n[1] * fore) for p_ in q0]
                g.quad("concrete", (*q0[0], 0.16), (*q0[1], 0.16), (*q1[1], 0.16), (*q1[0], 0.16))
                g.quad("concrete", (*q0[1], 0.16), (*q0[0], 0.16), (*q1[0], 0.16), (*q1[1], 0.16))
            if roll < 0.12:                                         # gap: low wall with tags, a tree behind it
                a = (cen[i][0] + n[0] * (reach(i) + 0.3) - t[0] * w / 2, cen[i][1] + n[1] * (reach(i) + 0.3) - t[1] * w / 2)
                b = (a[0] + t[0] * w, a[1] + t[1] * w)
                sl = rnd.choice(("graffiti_tags", "concrete_wall_rough", "iron_fence"))
                wall(g, sl, a, b, 0.0, 2.2, road)
                wall(g, "concrete_wall_rough", a, b, 0.0, 2.2, n)
                tree(g, (c[0] - n[0] * d / 3, c[1] - n[1] * d / 3), rnd)
                n_tree += 1
                s += w
                continue
            if roll < 0.2:                                          # open lot: a tree on the verge
                tree(g, (cen[i][0] + n[0] * (reach(i) + 2.0), cen[i][1] + n[1] * (reach(i) + 2.0)), rnd)
                n_tree += 1
                s += w
                continue
            floors = rnd.choice((1, 2, 2, 2, 3))
            H = 3.6 * floors + rnd.uniform(0.0, 0.8)
            wl = rnd.choice(WALLS)
            f0 = (c[0] - n[0] * d / 2, c[1] - n[1] * d / 2)          # front face centre
            fa = (f0[0] - t[0] * w / 2, f0[1] - t[1] * w / 2)
            fb = (f0[0] + t[0] * w / 2, f0[1] + t[1] * w / 2)
            wall(g, rnd.choice(("shutter_braga_grey", "shutter_braga_grey", "shop_glass_lit")), fa, fb, 0.0, 3.3, road)
            sign = rnd.random() < 0.75
            if sign:                                                # signboard proud of the facade, full unit width
                sa, sb = (fa[0] - n[0] * 0.35, fa[1] - n[1] * 0.35), (fb[0] - n[0] * 0.35, fb[1] - n[1] * 0.35)
                zt = 3.3 + rnd.choice((1.2, 1.6, 2.2)) if floors > 1 else 4.4
                wall(g, rnd.choice(SIGNS), sa, sb, 3.3, zt, road)
                g.quad("metal_dark", (*sa, zt), (*sb, zt), (*fb, zt), (*fa, zt))
            wall(g, wl, fa, fb, 3.3, H, road)
            for k in range(1, floors):                              # upper windows
                ws = (f0[0] - n[0] * 0.03 - t[0] * w * 0.3, f0[1] - n[1] * 0.03 - t[1] * w * 0.3)
                we = (f0[0] - n[0] * 0.03 + t[0] * w * 0.3, f0[1] - n[1] * 0.03 + t[1] * w * 0.3)
                if not sign or k > 1:
                    wall(g, "window_glass", ws, we, 3.6 * k + 0.9, 3.6 * k + 2.4, road)
            back = [(c[0] + n[0] * d / 2 + t[0] * u, c[1] + n[1] * d / 2 + t[1] * u) for u in (-w / 2, w / 2)]
            wall(g, wl, fa, back[0], 0.0, H, (-t[0], -t[1]))
            wall(g, wl, fb, back[1], 0.0, H, t)
            wall(g, wl, back[0], back[1], 0.0, H, n)
            g.quad(rnd.choice(("roof_flat", "tin_roof_brown")), (*fa, H), (*fb, H), (*back[1], H), (*back[0], H))
            g.quad("concrete", (*fa, 3.3), (*fb, 3.3), (fb[0] - n[0] * 1.2, fb[1] - n[1] * 1.2, 3.2),
                   (fa[0] - n[0] * 1.2, fa[1] - n[1] * 1.2, 3.2))  # canopy over the forecourt edge
            n_unit += 1
            s += w + (rnd.choice((0.0, 0.0, 0.0, 1.5)))
    # power poles both sides (~40 m), cable bundle pole to pole, a cross-road span every 3rd pole, PJU arm every 2nd
    for sg in (1, -1):
        rnd = random.Random(23 if sg > 0 else 29)
        prev, k = None, 0
        s = s0 + (0.0 if sg > 0 else 17.0)
        while s < s1:
            i = idx(s)
            if any(a <= s <= b for a, b in skip):
                s += 5.0
                prev = None
                continue
            n = (norm[i][0] * sg, norm[i][1] * sg)
            t = (-norm[i][1], norm[i][0])
            p = (cen[i][0] + n[0] * (reach(i) - 0.45), cen[i][1] + n[1] * (reach(i) - 0.45))
            box(g, "concrete_pole", p, t, n, 0.28, 0.28, 0.0, 9.5)
            box(g, "metal_dark", (p[0], p[1]), t, n, 0.12, 1.8, 8.6, 8.75)
            if k % 2 == 0:                                          # PJU arm over the carriageway
                a0 = (p[0] - n[0] * 0.1, p[1] - n[1] * 0.1)
                a1 = (p[0] - n[0] * 2.4, p[1] - n[1] * 2.4)
                g.quad("metal_lamp_paint", (*a0, 7.6), (*a1, 7.9), (*a1, 8.0), (*a0, 7.7))
                box(g, "metal_lamp_paint", a1, t, n, 0.35, 0.7, 7.75, 7.95)
                box(g, "lamp_glass", a1, t, n, 0.28, 0.6, 7.7, 7.76)
            tip = [(p[0] + n[0] * u, p[1] + n[1] * u) for u in (-0.8, -0.3, 0.3, 0.8)]
            if prev:
                for (a, b), z in zip(zip(prev, tip), (8.65, 8.65, 8.3, 8.3)):
                    cable(g, a, b, z, 0.45)
                for z in (7.2, 6.6, 6.2):                           # telecom bundle lower on the pole
                    cable(g, prev[1], tip[1], z, 0.3)
            if k % 3 == 1 and sg > 0:                               # span across the road
                q = (cen[i][0] - n[0] * (reach(i) - 0.45), cen[i][1] - n[1] * (reach(i) - 0.45))
                cable(g, p, q, 7.4, 0.8)
            prev, k = tip, k + 1
            n_pole += 1
            s += rnd.uniform(36.0, 44.0)
    # billboards on a single steel column behind the walk, every ~110 m alternating sides (SV s460, s580, s640)
    n_bb, s, sg = 0, s0 + 40.0, 1
    while s < s1:
        i = idx(s)
        p = (cen[i][0] + norm[i][0] * sg * (reach(i) + 2.5), cen[i][1] + norm[i][1] * sg * (reach(i) + 2.5))
        if not any(a <= s <= b for a, b in skip) and not any(inside(p, P) for P in polys):
            t = (-norm[i][1], norm[i][0])
            n = (norm[i][0] * sg, norm[i][1] * sg)
            box(g, "metal_dark", p, t, n, 0.6, 0.6, 0.0, 8.0)
            f = (-(t[0] + n[0]) / math.sqrt(2), -(t[1] + n[1]) / math.sqrt(2))   # face: toward the road and the traffic
            u = (-f[1] * 3.5, f[0] * 3.5)                           # right of a->b = f
            a, b = (p[0] - u[0], p[1] - u[1]), (p[0] + u[0], p[1] + u[1])
            sl = BOARDS[n_bb % len(BOARDS)]
            g.quad(sl, (*a, 8.0), (*b, 8.0), (*b, 11.5), (*a, 11.5), [(0, 0), (1, 0), (1, 1), (0, 1)])
            a, b = (a[0] - f[0] * 0.06, a[1] - f[1] * 0.06), (b[0] - f[0] * 0.06, b[1] - f[1] * 0.06)
            g.quad("metal_dark", (*b, 8.0), (*a, 8.0), (*a, 11.5), (*b, 11.5))
            n_bb += 1
        s, sg = s + 110.0, -sg
    print("FRONTAGE ruko", n_unit, "trees", n_tree, "poles", n_pole, "billboards", n_bb)
    return g


def cable(g, a, b, z, sag):
    """Sagging cable as 6 thin vertical ribbons (visible from the road and from below)."""
    pts = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, z - sag * 4 * f * (1 - f)) for f in [k / 6 for k in range(7)]]
    for p, q in zip(pts, pts[1:]):
        g.quad("cable_black", p, q, (q[0], q[1], q[2] + 0.03), (p[0], p[1], p[2] + 0.03))
        g.quad("cable_black", (p[0], p[1], p[2] + 0.03), (q[0], q[1], q[2] + 0.03), q, p)
