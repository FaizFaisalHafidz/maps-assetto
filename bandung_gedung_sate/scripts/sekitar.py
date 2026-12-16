"""
sekitar.py: landmarks around Gedung Sate on Jl. Diponegoro (R4, 2026-10-09):
  museum_geologi   Museum Geologi / Badan Geologi (1928, Art Deco), north side x 258..372, front wall y 182.5
  museum_pos       Museum Pos Indonesia / Kantor Pusat Pos, south side x 52..99, front wall y 110.5
  kios_pos_polisi  police post kiosk at the Sentot Alibasyah corner (blue / white stripes, smartfren + ATEJA boards)
  gasibu_edge      Lapangan Gasibu frontage: dark stone wall with planted panels, portrait frames, the Sundanese
                   'Gasibu' sign, stairs to the upper plaza, white column monuments, tree rings in the plaza
Positions: Esri ortho z19 (crops in data/references/ortho/crops/n_*.png, +-1 m) and the blockout sidewalk edges.
Facade details: Street View 2024 (data/references/sv_survey, scratchpad crops). Heights ESTIMATED (+-15 %).
"""
import math

from braga_geo import cylinder
from braga_row_buildings import Fac, hip_roof, tri, arch_ring
from gedung_sate import side, casement, rafter_eave, grime, gaps

WALL = "sate_wall_white"
PLINTH = "stone_batukali"
WOOD = "sate_window_wood"


def colonial_facade(F, u0, u1, z0, ev, bay, rows, d=0.0, plinth_h=0.8, vents=True):
    """Plain colonial / Art Deco facade run: plinth, rows of teak 6-pane windows [(sill, top), ...], floor bands,
    a band of small square vents under the eave, grime."""
    n = max(1, round((u1 - u0) / bay))
    w = (u1 - u0) / n
    ops = []
    for k in range(n):
        c = u0 + w * (k + 0.5)
        for (zs, zt) in rows:
            ops.append((c - 0.7, c + 0.7, zs, zt))
    F.skin(u0, u1, z0, ev, ops, WALL, d=d)
    for (a, b, zs, zt) in ops:
        casement(F, a, b, zs, zt, d - 0.25, cols=2)
        F.bx(a - 0.1, b + 0.1, d, d + 0.1, zs - 0.1, zs, WALL)
        grime(F, a - 0.05, b + 0.05, max(z0 + plinth_h, zs - 0.9), zs - 0.1, d + 0.1, "streaks")
    F.bx(u0, u1, d - 0.05, d + 0.12, z0, plinth_h, PLINTH)
    for (zs, zt) in rows[1:]:
        F.bx(u0, u1, d, d + 0.15, zs - 0.75, zs - 0.6, WALL)                               # floor band
    if vents:
        for k in range(int((u1 - u0) / 1.1)):
            uu = u0 + 0.55 + k * 1.1
            F.bx(uu - 0.12, uu + 0.12, d - 0.05, d + 0.005, ev - 0.65, ev - 0.4, "cafe_interior_dark")
    holes = [(a - 0.2, b + 0.2) for (a, b, zs, zt) in ops if zs < 2.5]
    for a, b in gaps(u0, u1, holes):
        grime(F, a, b, plinth_h, plinth_h + F.rnd.uniform(0.4, 0.8), d + 0.01, "base_damp")
    grime(F, u0, u1, ev - 1.0, ev, d + 0.01, "soot")


def fence(F, u0, u1, d, gates=(), pier=3.2, wall_h=0.75, top=1.9, wave=False, skip=()):
    """Low white wall + black iron bars between white capped piers (optionally a scalloped wall top like Museum Pos);
    skip = [(a, b)] u-ranges left open (e.g. a sign board standing in the fence line)."""
    u = u0
    while u < u1 + 0.01:
        if any(a - 0.3 < u < b + 0.3 for a, b in skip):
            u += pier
            continue
        F.bx(u - 0.31, u + 0.31, d - 0.31, d + 0.31, -0.4, 0.25, PLINTH)                    # pier: stone base,
        F.bx(u - 0.25, u + 0.25, d - 0.25, d + 0.25, 0.25, top - 0.1, WALL)                 # shaft, recessed panel,
        F.bx(u - 0.18, u + 0.18, d - 0.27, d + 0.27, 0.6, top - 0.45, WALL)
        F.bx(u - 0.29, u + 0.29, d - 0.29, d + 0.29, top - 0.1, top, WALL)                  # two-step cornice,
        F.bx(u - 0.34, u + 0.34, d - 0.34, d + 0.34, top, top + 0.08, WALL)
        for j_ in range(4):                                                                  # stepped pyramid cap
            r_ = 0.28 - j_ * 0.065
            F.bx(u - r_, u + r_, d - r_, d + r_, top + 0.08 + j_ * 0.07, top + 0.15 + j_ * 0.07, WALL)
        if getattr(F, "grime_g", None) is not None:
            prev_ = F._follow
            F._follow = F.zf is not None
            for sd_ in (-1, 1):
                grime(F, u - 0.31, u + 0.31, 0.2, 0.9, d + sd_ * 0.32, "base_damp") if sd_ > 0 else None
            F._follow = prev_
        nxt = min(u + pier, u1)
        if nxt - u > 0.6 and not any(u - 0.1 < g[0] < nxt + 0.1 for g in gates):
            if wave:                                                                       # scalloped wall
                m = 6
                for j in range(m):
                    a, b = u + 0.25 + (nxt - u - 0.5) * j / m, u + 0.25 + (nxt - u - 0.5) * (j + 1) / m
                    h = wall_h + 0.35 * math.sin(math.pi * (j + 0.5) / m)
                    F.bx(a, b, d - 0.12, d + 0.12, -0.4, h, WALL)
            else:
                F.bx(u + 0.25, nxt - 0.25, d - 0.12, d + 0.12, -0.4, wall_h, WALL)
                F.bx(u + 0.25, nxt - 0.25, d - 0.15, d + 0.15, wall_h, wall_h + 0.06, WALL)    # coping
            F.railing(u + 0.25, nxt - 0.25, wall_h, top - wall_h - 0.1, d, "iron_fence", 0.12)
            if getattr(F, "grime_g", None) is not None:                                      # damp + moss at the foot
                prev_ = F._follow
                F._follow = F.zf is not None
                grime(F, u + 0.25, nxt - 0.25, -0.05, min(wall_h, 0.6), d + 0.13, "base_damp")
                F._follow = prev_
        u += pier
    for gu, gw in gates:
        F.railing(gu - gw / 2, gu + gw / 2, 0.0, 1.8, d, "iron_fence", 0.14)


# ------------------------------------------------------------------------------------------------- Museum Geologi
def museum_geologi(F, s):
    """Frame: A = east end of the front wall, N = south (to the road), u runs west. s: dict(length, depth, fence_d, ...)."""
    L, dep, ev = s["length"], s.get("depth", 20.0), 9.2
    c0, c1 = L / 2 - 11.0, L / 2 + 11.0                                                      # projecting centre
    F.bx(0, L, -dep, -0.4, -0.6, ev, WALL)
    F.bx(0, L, -dep - 70.0, -dep, -0.6, ev - 0.4, WALL)                                     # rear courtyard blocks (plain)
    hip_roof(F, -1.0, L + 1.0, -dep - 1.0, 1.0, ev, 4.2, "geologi_roof_shingle")
    hip_roof(F, -1.0, L + 1.0, -dep - 70.0, -dep + 1.0, ev - 0.4, 4.0, "geologi_roof_shingle")
    rows = [(1.2, 3.4), (5.4, 7.5)]
    for a, b in ((0.0, c0), (c1, L)):
        colonial_facade(F, a, b, -0.6, ev, 3.4, rows)
    # centre: steps forward 2 m, taller attic band with the letters, entrance with teak doors
    F.bx(c0, c1, -0.4, 1.6, -0.6, ev + 1.2, WALL)
    hip_roof(F, c0 - 1.0, c1 + 1.0, -dep, 2.6, ev + 1.2, 4.6, "geologi_roof_shingle")
    Fc = side(F, c0, 2.0, (0, 1), "_centre")
    Fc.grime_g = F.grime_g
    colonial_facade(Fc, 0.0, c1 - c0, -0.6, ev + 1.2, 3.6, [(1.2, 3.4), (6.6, 8.6)])
    mid = (c1 - c0) / 2
    Fc.bx(mid - 2.2, mid + 2.2, -0.2, 0.05, 0.15, 3.6, WOOD)                              # double teak door + transom
    Fc.bx(mid - 2.5, mid + 2.5, 0.0, 0.3, 3.6, 3.9, WALL)
    for k in range(5):
        Fc.bx(mid - 4.0 - k * 0.3, mid + 4.0 + k * 0.3, 0.0, 0.4 + k * 0.38, -0.6, 0.15 - k * 0.15, "granite_dark")
    Fc.bx(-0.2, c1 - c0 + 0.2, 0.0, 0.3, 4.6, 5.9, WALL)                                   # letter band
    # Art Deco entrance: thin flat concrete canopy on two square posts, vertical fins between the upper windows
    Fc.bx(mid - 3.4, mid + 3.4, 0.0, 2.6, 3.95, 4.15, WALL)
    Fc.bx(mid - 3.45, mid + 3.45, 2.5, 2.65, 3.85, 4.2, WALL)
    for su in (-3.0, 3.0):
        Fc.bx(mid + su - 0.14, mid + su + 0.14, 2.2, 2.48, 0.15, 3.95, WALL)
    Fc.int_lights.append(Fc.xf((mid, 1.3, 3.8)))
    n_up = max(1, round((c1 - c0) / 3.6))
    for k in range(n_up + 1):
        uk = (c1 - c0) * k / n_up
        Fc.bx(uk - 0.12, uk + 0.12, 0.0, 0.35, 6.0, ev + 1.2, WALL)
    Fc.bx(-0.2, c1 - c0 + 0.2, 0.0, 0.4, ev + 0.8, ev + 1.2, WALL)                        # stepped parapet line
    Fc.bx(mid - 3.0, mid + 3.0, 0.0, 0.4, ev + 1.2, ev + 1.7, WALL)
    for txt, off in (("MUSEUM", 3.1), ("GEOLOGI", -3.25)):            # u runs west: viewer's left = +u
        Fc.letters.append((txt, Fc.xf((mid + off, 0.32, 4.85)), Fc.N, 0.78, 0.08, "train_paint_navy", "C:/Windows/Fonts/arialbd.ttf"))
    for k in range(16):                                                                   # compass-rose emblem between
        a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        Fc.quad((mid + 0.42 * math.cos(a0), 0.33, 5.24 + 0.42 * math.sin(a0)), (mid + 0.42 * math.cos(a1), 0.33, 5.24 + 0.42 * math.sin(a1)),
                (mid + 0.32 * math.cos(a1), 0.33, 5.24 + 0.32 * math.sin(a1)), (mid + 0.32 * math.cos(a0), 0.33, 5.24 + 0.32 * math.sin(a0)),
                (0, 1, 0), "train_paint_navy")
    Fc.bx(mid - 0.05, mid + 0.05, 0.3, 0.36, 4.7, 5.78, "train_paint_navy")
    Fc.bx(mid - 0.55, mid + 0.55, 0.3, 0.36, 5.19, 5.29, "train_paint_navy")
    Fc.int_lights.append(Fc.xf((mid, 1.5, 3.8)))
    F.letters += Fc.letters
    for k in range(3):
        F.lights.append(F.xf((c0 + 4.0 + k * 7.0, 6.0, 0.3)))
    # front garden: oval drive, lawn, fan palms along the fence, fence with the Badan Geologi sign
    fd = s["fence_d"]
    F.bx(-2.0, L + 2.0, 0.0, fd, -0.4, 0.02, "turf_green")
    F.bx(c0 - 2.0, c1 + 2.0, 0.0, 6.0, 0.02, 0.05, "sidewalk_andesite")
    for k in range(24):                                                                     # oval drive ring
        a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
        cu, cd, ru, rd = L / 2, fd * 0.55, 18.0, fd * 0.32
        for (ra, rb) in ((1.0, 1.25),):
            pts = [(cu + ru * r * math.cos(a), cd + rd * r * math.sin(a)) for r, a in ((ra, a0), (ra, a1), (rb, a1), (rb, a0))]
            F.quad((pts[0][0], pts[0][1], 0.05), (pts[1][0], pts[1][1], 0.05), (pts[2][0], pts[2][1], 0.05),
                   (pts[3][0], pts[3][1], 0.05), (0, 0, 1), "asphalt", both=True)
    gate_u = L / 2
    bu = gate_u + 12.0
    fence(F, -2.0, L + 2.0, fd, gates=[(gate_u, 7.0), (gate_u - 30.0, 5.0)], skip=[(bu - 4.8, bu + 4.8)])
    for k in range(int(L / 6.5)):                                                            # fan palm row behind the fence
        F.trees.append((F.xf((3.0 + k * 6.5, fd - 2.5, 0.0)), "palm", 9.0 + (k % 3)))
    # Badan Geologi board on the fence: black panel, gold emblem, three lines of raised white letters
    F.bx(bu - 4.6, bu + 4.6, fd - 0.2, fd + 0.15, -0.4, 2.7, "granite_dark")
    F.bx(bu - 4.75, bu + 4.75, fd - 0.25, fd + 0.2, 2.7, 2.85, WALL)
    for (txt, z, sz) in (("KEMENTERIAN ENERGI DAN SUMBER DAYA MINERAL", 1.55, 0.3), ("BADAN GEOLOGI", 0.95, 0.42),
                         ("JL. DIPONEGORO 57 BANDUNG", 0.55, 0.26)):
        F.letters.append((txt, F.xf((bu, fd + 0.17, z)), F.N, sz, 0.03, "plaster_white_aged", "C:/Windows/Fonts/arialbd.ttf"))
    F.sign(bu, 2.25, 0.74, 0.7, "logo_esdm", d=fd + 0.21)                                  # ESDM emblem (Wikimedia SVG)
    F.lights.append(F.xf((bu, fd + 1.5, 0.2)))
    return ev + 4.6


# ------------------------------------------------------------------------------------------------- Museum Pos
def museum_pos(F, s):
    """Frame: A = west end of the front wall, N = north (road), u east. Ring of wings around a courtyard."""
    L, ev = s["length"], 9.6
    F.bx(0, L, -12.0, -0.4, -0.6, ev, WALL)
    F.bx(0, 10.0, -67.0, -12.0, -0.6, ev, WALL)
    F.bx(L - 10.0, L, -67.0, -12.0, -0.6, ev, WALL)
    F.bx(0, L, -67.0, -55.0, -0.6, ev, WALL)
    hip_roof(F, -1.2, L + 1.2, -13.2, 1.2, ev, 4.4, "roof_tile_sate")
    hip_roof(F, -1.2, 11.2, -68.2, -10.8, ev, 4.4, "roof_tile_sate")
    hip_roof(F, L - 11.2, L + 1.2, -68.2, -10.8, ev, 4.4, "roof_tile_sate")
    hip_roof(F, -1.2, L + 1.2, -68.2, -53.8, ev, 4.4, "roof_tile_sate")
    rows = [(1.0, 3.5), (5.6, 8.0)]
    colonial_facade(F, 0.0, L, -0.6, ev, 3.6, rows, vents=False)
    rafter_eave(F, 0.0, L, 0.0, 1.2, ev, tiles=False, spacing=0.7)
    # entrance porch with a small gable roof
    pc = L / 2
    F.bx(pc - 3.0, pc + 3.0, 0.0, 3.0, -0.6, 0.15, "granite_dark")
    for su in (-1, 1):
        F.bx(pc + su * 2.6 - 0.3, pc + su * 2.6 + 0.3, 2.4, 3.0, 0.15, 4.0, WALL)
    F.bx(pc - 3.0, pc + 3.0, 0.0, 3.2, 4.0, 4.5, WALL)
    hip_roof(F, pc - 3.5, pc + 3.5, -0.2, 3.8, 4.5, 1.4, "roof_tile_red")
    F.bx(pc - 1.2, pc + 1.2, -0.3, -0.25, 0.15, 3.2, WOOD)
    F.int_lights.append(F.xf((pc, 1.8, 3.6)))
    for Fs in (side(F, 0.0, -67.0, (-1, 0), "_W"), side(F, L, 0.0, (1, 0), "_E")):
        Fs.grime_g = F.grime_g
        colonial_facade(Fs, 0.5, 66.5, -0.6, ev, 3.6, rows, vents=False)
    fd = s["fence_d"]
    F.bx(-6.0, L + 20.0, 0.0, fd, -0.4, 0.02, "turf_green")
    F.bx(pc - 3.0, pc + 3.0, 3.0, fd, 0.02, 0.05, "asphalt")
    fence(F, -6.0, L + 20.0, fd, gates=[(pc, 6.0)], wave=True)
    F.trees.append((F.xf((L * 0.3, fd * 0.5, 0.0)), "shade_spreading", 16.0))
    F.trees.append((F.xf((L * 0.75, fd * 0.6, 0.0)), "shade_round", 14.0))
    return ev + 4.4


# ------------------------------------------------------------------------------------------------- police kiosk
def kios_pos_polisi(F, s):
    """6.0 x 3.4 m kiosk on the sidewalk corner, frame A = west-north corner, N = north. Blue / white diagonal stripes on
    the lower walls, grilled windows, white fascia carrying the smartfren / ATEJA boards, low hip roof."""
    L, D, H = 6.0, 3.4, 3.0
    F.bx(0, L, -D, 0, 0.0, H, WALL)
    for Fs, w in ((F, L), (side(F, L, 0.0, (1, 0), "_E"), D), (side(F, 0.0, -D, (-1, 0), "_W"), D)):
        Fs.bx(0.0, w, 0.0, 0.03, 0.0, 1.1, "kios_stripe_blue")
        Fs.bx(0.0, w, 0.0, 0.05, 2.2, 2.75, WALL)
    for k in range(2):
        u0 = 0.4 + k * 2.8
        F.bx(u0, u0 + 2.3, -0.05, 0.0, 1.15, 2.1, "cafe_interior_dark")
        F.railing(u0, u0 + 2.3, 1.15, 0.95, 0.04, "metal_dark", 0.1)
    F.sign(L / 2, 2.47, L - 0.2, 0.52, "kios_smartfren", d=0.06)
    Fw = side(F, 0.0, -D, (-1, 0), "_Wsign")
    Fw.sign(D / 2, 2.47, D - 0.2, 0.52, "kios_ateja", d=0.06)
    hip_roof(F, -0.4, L + 0.4, -D - 0.4, 0.4, H, 0.9, "roof_tile_sate")
    F.int_lights.append(F.xf((L / 2, -D / 2, 2.6)))
    return H + 0.9


def sundanese_word(F, uc, d, z, glyphs, size, depth, slot, font):
    """Aksara Sunda without a shaping engine (Blender text does not position combining marks): every base letter is
    its own 3D text, laid out with its measured width; a vowel mark (panghulu above, panyuku below) is a separate
    text centred on its base letter. glyphs = [(base, mark or None)], written left to right as seen from the road."""
    import build_braga_crossing as bbc
    widths = []
    for b, _ in glyphs:
        tv, _ = bbc.txt3d(b, size, depth, font)
        widths.append((max(v[0] for v in tv) - min(v[0] for v in tv)) if tv else size * 0.6)
    gap = size * 0.08
    total = sum(widths) + gap * (len(widths) - 1)
    x = -total / 2                                                                         # viewer's left -> right = -u
    for (b, mk), w in zip(glyphs, widths):
        cu = uc - (x + w / 2)
        F.letters.append((b, F.xf((cu, d, z)), F.N, size, depth, slot, font))
        if mk:
            F.letters.append((mk, F.xf((cu, d, z)), F.N, size, depth, slot, font))
        x += w + gap


# ------------------------------------------------------------------------------------------------- Gasibu frontage
def gasibu_edge(F, s):
    """Frame: A = west end at the plaza back line, N = south (road), u runs east... here N = (0, -1) so u runs west;
    the build passes A = east end. Wall height 2.6 m; upper plaza behind it."""
    L, H = s["length"], 2.6
    F.bx(-14.0, L + 14.0, 0.0, s["plaza_d"], -0.4, 0.03, "sidewalk_andesite")              # lower plaza
    F.bx(0.0, L, -14.0, -0.3, -0.4, H, "gasibu_wall_stone")                                  # upper terrace body
    F.bx(0.0, L, -14.0, -0.3, H, H + 0.03, "sidewalk_andesite")
    n = int(L / 3.2)
    w = L / n
    for k in range(n):                                                                       # stone panels / planted panels
        a, b = k * w + 0.08, (k + 1) * w - 0.08
        F.bx(a, b, -0.3, 0.0, 0.0, H - 0.25, "hedge_core" if k % 3 == 1 else "granite_dark")
        F.bx(a - 0.08, a + 0.08, -0.3, 0.06, 0.0, H, "granite_dark")
    F.bx(-0.1, L + 0.1, -0.3, 0.12, H - 0.25, H, "granite_dark")                            # coping
    F.bx(0.0, L, -1.2, -0.3, H, H + 0.85, "hedge_core")                                       # clipped hedge on top
    for k in range(int(L / 1.2)):
        F.shrubs.append((F.xf((0.6 + k * 1.2, -2.0, H + 0.9)), 0.55))
    # Sundanese 'Gasibu' sign (red raised letters on a dark panel) and the portrait frames
    su = s.get("sign_u", 8.0)
    F.bx(su - 3.0, su + 3.0, 0.0, 0.08, 0.2, H - 0.3, "granite_dark")
    sundanese_word(F, su, 0.1, 0.95, [("\u1b8c", None), ("\u1b9e", "\u1ba4"), ("\u1b98", "\u1ba5")], 1.25, 0.08, "sign_red",
                   s.get("font_sundanese"))
    F.lights.append(F.xf((su, 1.2, 0.15)))
    for k in range(4):                                                                       # portrait frames (no faces)
        pu = su + 4.8 + k * 1.6
        F.bx(pu - 0.6, pu + 0.6, 0.0, 0.1, 0.4, 2.0, "gold")
        F.bx(pu - 0.5, pu + 0.5, 0.1, 0.12, 0.5, 1.9, "plaster_cream_aged")
        F.bx(pu - 0.4, pu + 0.4, 0.12, 0.13, 0.9, 1.75, "plaster_dark_grey")
    # stairs at both ends, white column monuments on the upper plaza, tree rings in the lower plaza
    for (a, b) in ((-14.0, 0.0), (L, L + 14.0)):
        for k in range(7):
            F.bx(a, b, -0.3 - k * 0.55, 0.9 - k * 0.55, -0.4, (k + 1) * H / 7, "granite_dark")
    for k, cu in enumerate((L * 0.15, L * 0.45, L * 0.7)):
        F.bx(cu - 0.45, cu + 0.45, -9.0 - 0.45, -9.0 + 0.45, H, H + 6.0 + k, "plaster_white_aged")
    for k, tu in enumerate(s.get("tree_rings", [])):
        for j in range(16):
            a0, a1 = 2 * math.pi * j / 16, 2 * math.pi * (j + 1) / 16
            F.quad((tu + 1.6 * math.cos(a0), 4.0 + 1.6 * math.sin(a0), 0.0), (tu + 1.6 * math.cos(a1), 4.0 + 1.6 * math.sin(a1), 0.0),
                   (tu + 1.6 * math.cos(a1), 4.0 + 1.6 * math.sin(a1), 0.5), (tu + 1.6 * math.cos(a0), 4.0 + 1.6 * math.sin(a0), 0.5),
                   (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0), "stone_rough")
        F.bx(tu - 1.5, tu + 1.5, 2.5, 5.5, 0.45, 0.5, "ground_dirt_grass")
        F.trees.append((F.xf((tu, 4.0, 0.5)), "shade_spreading", 18.0))
    return H + 6.0


# ------------------------------------------------------------------------------------------------- median segment
def mcd_diponegoro(F, s):
    """McDonalds Diponegoro (south side): old two-storey colonial house, white with a dark-grey tiled lean-to band over
    the ground floor and a hip roof, parking forecourt, low wall + railing to the walk, arches pylon, orange vendor
    tents. Frame: A = west end of the house front, N = north (road), u east."""
    L, ev = s["length"], 7.2
    F.bx(0, L, -30.0, -0.4, -0.6, ev, WALL)
    hip_roof(F, -1.0, L + 1.0, -31.0, 1.0, ev, 3.6, "roof_dark_grey")
    colonial_facade(F, 0.0, L, -0.6, 3.1, 3.2, [(0.9, 2.6)], vents=False)
    F.bx(-0.6, L + 0.6, -0.4, 1.6, 3.1, 3.25, WALL)                                         # lean-to roof over the ground floor
    F.quad((-0.6, 0.0, 4.1), (-0.6, 1.6, 3.25), (L + 0.6, 1.6, 3.25), (L + 0.6, 0.0, 4.1), (0, 1, 1.8), "roof_dark_grey")
    Fu = side(F, 0.0, 0.0, (0, 1), "_up")
    Fu.grime_g = F.grime_g
    colonial_facade(Fu, 0.0, L, 4.1, ev, 3.2, [(4.6, 6.3)], plinth_h=4.2, vents=False)
    F.bx(L * 0.5 - 2.0, L * 0.5 + 2.0, -0.45, -0.3, 0.0, 2.6, "glass_clear")                # glass entrance
    F.int_lights.append(F.xf((L * 0.5, -2.0, 2.6)))
    fd = s["fence_d"]
    F.bx(-5.0, L + 15.0, 0.0, fd, -0.4, 0.04, "asphalt")
    for k in range(int((L + 20.0) / 2.5)):                                                  # painted parking kerb
        F.bx(-5.0 + k * 2.5, -5.0 + k * 2.5 + 2.5, 1.8, 2.0, 0.04, 0.18, "crossing_paint_black" if k % 2 else "tactile_yellow")
    F.bx(-5.0, L * 0.4, fd - 0.15, fd + 0.15, -0.4, 0.8, "concrete_stained")                # low wall + railing
    F.railing(-5.0, L * 0.4, 0.8, 0.5, fd, "metal_dark", 0.14)
    pu = L + 6.0                                                                            # pylon by the entrance
    F.bx(pu - 0.3, pu + 0.3, fd - 2.3, fd - 1.7, -0.4, 6.5, "metal_dark")
    F.bx(pu - 0.9, pu + 0.9, fd - 2.25, fd - 1.75, 6.5, 8.3, "sign_red")
    F.sign(pu, 7.4, 1.6, 1.6, "logo_mcd_arches", d=fd - 1.74)
    F.lights.append(F.xf((pu, fd - 0.8, 6.3)))
    for tu, td in ((L + 3.0, fd - 5.0), (L + 8.5, fd - 5.5), (L + 13.0, fd - 4.5)):          # vendor tents (pyramid roofs)
        for su, sd in ((-1.3, -1.3), (1.3, -1.3), (1.3, 1.3), (-1.3, 1.3)):
            F.bx(tu + su - 0.03, tu + su + 0.03, td + sd - 0.03, td + sd + 0.03, 0.0, 2.3, "metal_box_grey")
        cs = [(-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)]
        for i in range(4):
            a, b = cs[i], cs[(i + 1) % 4]
            tri(F, (tu + a[0], td + a[1], 2.3), (tu + b[0], td + b[1], 2.3), (tu, td, 3.0), "tent_orange")
    for k in range(3):
        F.trees.append((F.xf((-3.0 + k * 13.0, fd - 1.0, 0.0)), "shade_spreading", 15.0))
    return ev + 3.6


def kas_negara(F, s):
    """Kantor Kas Negara (north side, set back behind a big lawn): white two-storey block with a hip roof, flagpole,
    white-pier iron fence on a hedge line to the walk, lawn trees. Frame: A = east end of the fence, N = south, u west."""
    import gedung_sate as gs
    L = s["length"]
    hb0, hb1 = s["house_d"]
    F.bx(-1.0, L + 1.0, -hb1 - 10.0, 0.0, -0.4, 0.02, "turf_green")
    Fh = side(F, 8.0, -hb0, (0, 1), "_house")
    Fh.grime_g = F.grime_g
    Fh.bx(0.0, L - 16.0, -(hb1 - hb0), -0.4, -0.6, 8.4, WALL)
    hip_roof(Fh, -1.0, L - 15.0, -(hb1 - hb0) - 1.0, 1.0, 8.4, 3.8, "roof_tile_sate")
    colonial_facade(Fh, 0.0, L - 16.0, -0.6, 8.4, 3.6, [(1.0, 3.2), (5.0, 7.2)])
    fence(F, 0.0, L, 0.0, gates=[(L * 0.5, 6.0)], pier=3.4, wall_h=0.45, top=1.9)
    for k in range(int(L / 1.3)):
        F.shrubs.append((F.xf((0.6 + k * 1.3, -0.9, 0.35)), 0.5))
    F.trees += [(F.xf((u, -6.0, 0.0)), "shade_round", 13.0) for u in (6.0, 22.0, 41.0, 63.0, 82.0, L - 8.0)]
    gs.flagpole(F, L * 0.5 + 6.0, -hb0 + 6.0, 12.0)
    for k in range(4):
        F.lights.append(F.xf((14.0 + k * (L - 28.0) / 3, -hb0 + 3.0, 0.3)))
    return 12.2


def rri_bandung(F, s):
    """RRI Bandung (north side): front block clad in beige ashlar with the blue RRI panel and a blue fascia, white side
    wing with blue-framed windows, stone-pier fence with a brown palisade, guard post, lattice transmitter mast behind.
    Frame: A = east end of the front wall, N = south, u west."""
    L = s["length"]
    F.bx(0, 18.0, -20.0, -0.4, -0.6, 11.0, "rri_stone_clad")                                # clad tower block
    F.bx(-0.3, 18.3, -20.3, 0.3, 11.0, 11.6, "rri_blue")                                    # blue fascia
    F.sign(9.0, 8.6, 2.6, 1.95, "logo_rri", d=0.02)
    F.bx(18.0, L, -16.0, -0.4, -0.6, 8.0, WALL)                                              # white wing
    F.bx(17.7, L + 0.3, -16.3, 0.4, 8.0, 8.5, "rri_blue")
    hip_roof(F, 17.4, L + 0.6, -16.6, 0.6, 8.5, 1.6, "rri_blue")
    n = int((L - 20.0) / 2.4)
    for k in range(n):
        u0 = 19.5 + k * 2.4
        for (z0, z1) in ((1.2, 2.8), (4.6, 6.4)):
            F.bx(u0, u0 + 1.6, -0.4, -0.3, z0, z1, "window_glass")
            F.bx(u0 - 0.12, u0 + 1.72, -0.3, 0.12, z0 - 0.12, z0, "rri_blue")
            F.bx(u0 - 0.12, u0 + 1.72, -0.3, 0.12, z1, z1 + 0.12, "rri_blue")
            F.bx(u0 - 0.12, u0, -0.3, 0.12, z0, z1, "rri_blue")
            F.bx(u0 + 1.6, u0 + 1.72, -0.3, 0.12, z0, z1, "rri_blue")
    F.bx(18.5, 26.0, -0.4, 2.8, 3.2, 3.45, "rri_blue")                                       # entrance canopy
    F.int_lights.append(F.xf((22.0, 1.5, 3.0)))
    fd = s["fence_d"]
    F.bx(-4.0, L + 4.0, 0.0, fd, -0.4, 0.04, "asphalt")
    F.bx(-4.0, L + 4.0, 0.2, 3.0, 0.04, 0.3, "hedge_core")
    u = -4.0
    while u < L + 4.0:                                                                       # stone piers + brown palisade
        F.bx(u - 0.4, u + 0.4, fd - 0.4, fd + 0.4, -0.4, 1.8, "rri_stone_clad")
        F.bx(u - 0.48, u + 0.48, fd - 0.48, fd + 0.48, 1.8, 1.95, "plaster_white_aged")
        nxt = u + 3.6
        if not (8.0 < u < 16.0):
            F.bx(u + 0.4, nxt - 0.4, fd - 0.12, fd + 0.12, -0.4, 0.5, "rri_stone_clad")
            F.railing(u + 0.4, nxt - 0.4, 0.5, 1.1, fd, "vendor_cart_wood", 0.1)
        u = nxt
    F.bx(17.0, 19.4, fd - 3.0, fd - 0.6, 0.0, 2.6, WALL)                                      # guard post
    hip_roof(F, 16.8, 19.6, fd - 3.2, fd - 0.4, 2.6, 0.6, "rri_blue")
    mast_u, mast_d = s.get("mast", (30.0, -40.0))                                             # lattice mast, red / white bands
    mh = s.get("mast_h", 60.0)
    for k in range(int(mh / 6.0)):
        z0, z1 = k * 6.0, (k + 1) * 6.0
        w0 = 1.2 - 0.6 * (z0 / mh)
        slot = "barrier_paint_red" if k % 2 == 0 else "plaster_white_aged"
        for su in (-1, 1):
            for sd in (-1, 1):
                F.bx(mast_u + su * w0 - 0.06, mast_u + su * w0 + 0.06, mast_d + sd * w0 - 0.06, mast_d + sd * w0 + 0.06, z0, z1, slot)
        for sd in (-1, 1):
            F.bx(mast_u - w0, mast_u + w0, mast_d + sd * w0 - 0.04, mast_d + sd * w0 + 0.04, z1 - 0.08, z1, slot)
            F.bx(mast_u + sd * w0 - 0.04, mast_u + sd * w0 + 0.04, mast_d - w0, mast_d + w0, z1 - 0.08, z1, slot)
    F.lights.append(F.xf((mast_u, mast_d, mh + 0.5)))
    return mh


def median_palms(F, s):
    """Fan palms + grass strip in the median between the two carriageways (frame: world, A = (0, 0), N = (0, 1)).
    s['line'] = [(x, y), ...] median centre line; spacing in metres."""
    line, sp = s["line"], s.get("spacing", 9.0)
    acc = 0.0
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        t = (sp - acc) % sp
        while t < L:
            f = t / L
            F.trees.append(((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, s["z"](x0 + (x1 - x0) * f)), "palm", 8.0 + (int(t) % 3)))
            t += sp
        acc = (acc + L) % sp
    return 0.0


# ------------------------------------------------------------------------------------------------- south row x 300..630
def fo_cargo(F, s):
    """Factory Outlet Cargo: modern grey / white block with a thick red frame band around the upper floor, red canopy
    over the shop front, motorbike parking. Frame: A = west end of the front, N = north (road), u east."""
    L, H = s["length"], 10.5
    F.bx(0, L, -40.0, -0.3, -0.6, H, "plaster_grey")
    F.bx(0, L, -40.0, -0.3, H, H + 0.05, "roof_flat")
    F.bx(-0.3, L + 0.3, -0.3, 0.6, 3.6, 4.1, "barrier_paint_red")                           # red frame band
    F.bx(-0.3, 0.4, -0.3, 0.6, 4.1, H, "barrier_paint_red")
    F.bx(L - 0.4, L + 0.3, -0.3, 0.6, 4.1, H, "barrier_paint_red")
    F.bx(-0.3, L + 0.3, -0.3, 0.6, H - 0.5, H, "barrier_paint_red")
    F.bx(L * 0.35, L * 0.65, -0.3, 0.3, 4.1, H - 0.5, "plaster_dark_grey")                  # dark centre panel
    for k in range(int(L / 4.0)):
        u0 = 1.2 + k * 4.0
        if L * 0.35 - 1 < u0 < L * 0.65:
            continue
        F.bx(u0, u0 + 2.6, -0.32, -0.3, 5.2, 8.6, "window_glass")
        F.bx(u0 - 0.08, u0 + 2.68, -0.3, -0.22, 5.12, 5.2, "metal_dark")
    F.bx(1.0, L - 1.0, -0.32, -0.3, 0.2, 3.3, "glass_clear")                                 # shop glass
    F.bx(1.0, L - 1.0, -3.0, -2.9, 0.2, 3.3, "cafe_interior_wall")
    F.bx(-0.3, L * 0.45, -0.3, 2.4, 3.3, 3.5, "barrier_paint_red")                          # red canopy
    for k in range(4):
        F.int_lights.append(F.xf((3.0 + k * (L - 6.0) / 3, -1.5, 3.0)))
    F.bx(-0.5, L + 0.5, 0.0, s["fence_d"], -0.4, 0.04, "sidewalk_andesite")                  # forecourt paving
    F.lights.append(F.xf((L / 2, 1.5, 3.6)))
    return H


def ptun_bandung(F, s):
    """Pengadilan Tata Usaha Negara Bandung (Jl. Diponegoro 34): two-storey salmon-pink block with white pilasters and
    window surrounds, a tall white four-column portico with a pediment band, tiled hip roof; beige sign wall at the walk
    with a gold emblem and raised gold letters. Frame: A = west end of the front, N = north, u east."""
    L, H = s["length"], 8.0
    F.bx(0, L, -18.0, -0.3, -0.6, H, "plaster_terracotta")
    hip_roof(F, -1.0, L + 1.0, -19.0, 1.0, H, 3.4, "roof_tile_red")
    n = int(L / 3.4)
    for k in range(n):
        c = (k + 0.5) * L / n
        if abs(c - L / 2) < 4.0:
            continue
        for (z0, z1) in ((1.0, 3.0), (4.6, 6.8)):
            F.bx(c - 0.75, c + 0.75, -0.32, -0.3, z0, z1, "window_glass")
            F.bx(c - 0.95, c + 0.95, -0.3, -0.18, z0 - 0.2, z1 + 0.2, WALL)
            F.bx(c - 0.75, c + 0.75, -0.3, -0.17, z0, z1, "window_glass")
            F.bx(c - 0.04, c + 0.04, -0.17, -0.12, z0, z1, WOOD)
        F.bx(c - L / n / 2 + 0.05, c - L / n / 2 + 0.35, -0.3, -0.1, -0.6, H, WALL)       # pilasters
    F.bx(-0.1, L + 0.1, -0.3, 0.05, H - 0.6, H, WALL)
    pc = L / 2                                                                               # portico
    F.bx(pc - 4.6, pc + 4.6, -0.3, 3.6, -0.6, 0.3, "granite_dark")
    for su in (-3.6, -1.2, 1.2, 3.6):
        cylinder(F.g, pc + su, 2.8, 0.3, H - 0.2, 0.38, 14, F.S(WALL), xf=F.xf, r_top=0.33)
    F.bx(pc - 4.5, pc + 4.5, -0.3, 3.5, H - 0.2, H + 1.2, WALL)
    F.letters.append(("PENGADILAN TATA USAHA NEGARA BANDUNG", F.xf((pc, 3.52, H + 0.25)), F.N, 0.28, 0.03, "lettering_dark",
                      "C:/Windows/Fonts/arialbd.ttf"))
    hip_roof(F, pc - 5.0, pc + 5.0, -0.3, 4.0, H + 1.2, 1.8, "roof_tile_red")
    F.bx(pc - 1.4, pc + 1.4, -0.32, -0.28, 0.3, 3.4, WOOD)
    F.int_lights.append(F.xf((pc, 2.0, H - 0.6)))
    fd = s["fence_d"]                                                                        # sign wall + fence
    F.bx(-1.0, L + 1.0, 0.0, fd, -0.4, 0.04, "asphalt")
    F.bx(pc - 7.5, pc + 7.5, fd - 0.3, fd + 0.3, -0.4, 2.3, "stone_beige_clad")
    F.bx(pc - 7.7, pc + 7.7, fd - 0.4, fd + 0.4, 2.3, 2.5, "plaster_dark_grey")
    for su in (-7.5, 7.5):
        F.bx(pc + su - 0.6, pc + su + 0.6, fd - 0.45, fd + 0.45, -0.4, 2.6, "stone_beige_clad")
    for k in range(8):
        a = math.pi / 2 * (k + 0.5) / 8
        F.bx(pc - 0.35 * math.cos(a), pc + 0.35 * math.cos(a), fd + 0.3, fd + 0.34, 1.75 - 0.35 * math.sin(a), 1.75 + 0.35 * math.sin(a), "gold")
    for (txt, z, sz) in (("PENGADILAN TATA USAHA NEGARA BANDUNG", 1.05, 0.26), ("JALAN DIPONEGORO NO 34", 0.7, 0.2), ("BANDUNG", 0.42, 0.2)):
        F.letters.append((txt, F.xf((pc, fd + 0.31, z)), F.N, sz, 0.03, "gold", "C:/Windows/Fonts/arialbd.ttf"))
    fence(F, -1.0, pc - 8.3, fd, pier=3.2)
    fence(F, pc + 8.3, L + 1.0, fd, pier=3.2)
    F.lights.append(F.xf((pc, fd + 1.4, 0.2)))
    return H + 3.4


def office_blue(F, s):
    """Modern 5-storey office (x ~600, south side): white frame floors, a blue curtain-wall bay, grey centre stack,
    blue steel sliding gate on the walk, white guard box with a corrugated roof. Frame: A = west end, N = north, u east."""
    L, H = s["length"], 18.5
    F.bx(0, L, -25.0, -0.3, -0.6, H, "plaster_white_aged")
    F.bx(0, L, -25.0, -0.3, H, H + 0.05, "roof_flat")
    F.bx(L * 0.45, L * 0.8, -0.3, 0.2, 10.5, H, "glass_curtain_blue")
    F.bx(L * 0.45, L * 0.62, -0.3, 0.25, 0.0, 10.5, "plaster_dark_grey")
    for f in range(5):
        z = 0.5 + f * 3.6
        F.bx(-0.1, L + 0.1, -0.3, 0.3, z + 3.0, z + 3.25, "plaster_white_aged")
        for k in range(3):
            u0 = 1.2 + k * 3.4
            if u0 + 2.4 < L * 0.45:
                F.bx(u0, u0 + 2.4, -0.32, -0.3, z + 0.9, z + 2.6, "window_glass")
    fd = s["fence_d"]
    F.bx(-1.0, L + 1.0, 0.0, fd, -0.4, 0.04, "asphalt")
    F.bx(L * 0.2, L * 0.55, fd - 0.08, fd + 0.08, 0.0, 2.2, "rri_blue")
    F.railing(L * 0.2, L * 0.55, 0.15, 2.0, fd + 0.1, "rri_blue", 0.12)
    F.bx(L * 0.6, L * 0.6 + 2.6, fd - 2.0, fd - 0.2, 0.0, 2.4, "plaster_white_aged")
    F.quad((L * 0.6 - 0.2, fd - 2.2, 2.6), (L * 0.6 + 2.8, fd - 2.2, 2.6), (L * 0.6 + 2.8, fd, 2.4), (L * 0.6 - 0.2, fd, 2.4), (0, 0.2, 1), "zinc_corrugated", both=True)
    fence(F, -1.0, L * 0.2, fd, pier=3.0)
    for k in range(3):
        F.int_lights.append(F.xf((2.0 + k * 3.4, -2.0, 4.0 + k * 3.6)))
    return H


def hedge_front(F, s):
    """Clipped hedge + iron fence along a frontage (SMA / garden plots). Frame: A = west end at the fence, N = north."""
    L = s["length"]
    fence(F, 0.0, L, 0.0, pier=3.0, wall_h=0.4, top=1.7)
    F.bx(0.0, L, -1.6, -0.3, 0.0, 1.2, "hedge_core")
    for k in range(int(L / 1.1)):
        F.shrubs.append((F.xf((0.5 + k * 1.1, -0.9, 1.1)), 0.55))
    for u in range(4, int(L), 9):
        F.trees.append((F.xf((u, -4.0, 0.0)), "palm" if u % 2 else "shade_round", 9.0))
    return 1.9


def median_grass(F, s):
    """Grass + low shrubs over the median strip (between the two carriageways' inner kerbs), world frame.
    s: north / south carriageway centre-line functions, half width, x range, ground(x, y)."""
    nl, sl, hw, gr = s["north"], s["south"], s["half_w"], s["ground"]
    x = s["x0"]
    while x < s["x1"]:
        x1 = min(x + 6.0, s["x1"])
        ya0, yb0 = sl(x) + hw + 0.2, nl(x) - hw - 0.2
        ya1, yb1 = sl(x1) + hw + 0.2, nl(x1) - hw - 0.2
        if yb0 - ya0 > 0.3:
            z0, z1 = gr(x, (ya0 + yb0) / 2) + 0.03, gr(x1, (ya1 + yb1) / 2) + 0.03
            F.g["verts"] += [(x, ya0, z0), (x1, ya1, z1), (x1, yb1, z1), (x, yb0, z0)]
            F.g["uvs"] += [(x / 2, ya0 / 2), (x1 / 2, ya1 / 2), (x1 / 2, yb1 / 2), (x / 2, yb0 / 2)]
            b = len(F.g["verts"]) - 4
            F.g["faces"].append((b, b + 1, b + 2, b + 3))
            F.g["material_indices"].append(F.S("turf_green"))
            if int(x) % 12 < 6:
                F.shrubs.append(((x + 3.0, (ya0 + yb0) / 2, z0 + 0.25), 0.45))
        x = x1
    return 0.0


# ------------------------------------------------------------------------------------------------- Pusdai (finish)
def arcade_facade(F, u0, u1, s, d=0.0):
    """Two-storey cream arcade (Pusdai): tall round arches on piers on the ground floor (open gallery behind), a row of
    smaller arched windows above, plain parapet band. Street View 2024 (zYrcPgKc2GowOTn2VOCBwg, TWhqmfuCIgc7NoeOHgl7BA)."""
    gf, H, bay = s.get("gf", 5.6), s.get("height", 10.5), s.get("bay", 6.0)
    n = max(1, round((u1 - u0) / bay))
    w = (u1 - u0) / n
    wall = "plaster_cream_aged"
    F.bx(u0, u1, d - 4.0, d - 3.7, 0.0, gf, wall)                                          # gallery back wall
    F.bx(u0, u1, d - 4.0, d, -0.05, 0.02, "floor_tiles_cream")
    for k in range(n + 1):
        uk = u0 + w * k
        F.bx(uk - 0.55, uk + 0.55, d - 0.6, d, -0.4, gf, wall)
    for k in range(n):
        c = u0 + w * (k + 0.5)
        r = w / 2 - 0.55
        arch_ring(F, c, gf - r - 0.4, r, r + 0.5, d - 0.6, d, wall, n=14)
        F.bx(c - w / 2 + 0.55, c + w / 2 - 0.55, d - 0.6, d, gf - 0.4, gf, wall)
        F.bx(c - 1.0, c + 1.0, d - 3.75, d - 3.7, 0.2, 2.8, WOOD)                           # doors at the back of the gallery
        F.int_lights.append(F.xf((c, d - 2.0, gf - 0.8)))
    F.bx(u0 - 0.1, u1 + 0.1, d - 0.6, d + 0.15, gf, gf + 0.3, wall)                         # floor band
    ops = []
    for k in range(n):
        c = u0 + w * (k + 0.5)
        for su in (-1.2, 1.2):
            ops.append((c + su - 0.55, c + su + 0.55, gf + 1.0, H - 2.0))
    F.skin(u0, u1, gf + 0.3, H, ops, wall, d=d - 0.3)
    F.bx(u0, u1, d - 8.0, d - 0.6, gf + 0.3, H, wall)
    for a, b, z0, z1 in ops:
        casement(F, a, b, z0, z1 - 0.55, d - 0.55, cols=2)
        arch_ring(F, (a + b) / 2, z1 - 0.55, 0.55, 0.7, d - 0.55, d - 0.25, wall, n=10)
    F.bx(u0 - 0.15, u1 + 0.15, d - 0.6, d + 0.1, H - 0.5, H, wall)                          # parapet band
    grime(F, u0, u1, H - 1.4, H - 0.5, d - 0.29, "streaks")
    grime(F, u0, u1, 0.0, 0.7, d + 0.01, "base_damp")


def pusdai(F, s):
    """Masjid Pusdai Jawa Barat (Slamet Wirasonjaya, 1992-1997): square complex rotated ~27 deg to the street, cream
    two-storey arcades around it, stacked dark limasan (hip) roofs - a big three-tier roof over the prayer hall in the
    centre and smaller hip roofs over the corner blocks - and one slender minaret.
    Frame: A = south corner, N = outward of the south-west facade, u runs north-west along it. s: length (SW side),
    depth (SE side). Sizes from the Esri ortho (p_pusdai crop, +-1 m); heights ESTIMATED."""
    L, D, H = s["length"], s["depth"], 10.5
    wall, roof = "plaster_cream_aged", "roof_grey_slate"
    F.bx(0.0, L, -D, -8.0, -0.6, H, wall)                                                   # core block
    arcade_facade(F, 0.0, L, {"height": H})
    Fse = side(F, 0.0, -D, (-1, 0), "_SE")                                                 # south-east facade
    Fse.grime_g = F.grime_g
    arcade_facade(Fse, 0.0, D, {"height": H})
    for (a0, a1, b0, b1) in ((-1.0, L * 0.38, -D * 0.38, 1.0), (L * 0.62, L + 1.0, -D * 0.38, 1.0),
                             (-1.0, L * 0.38, -D - 1.0, -D * 0.62), (L * 0.62, L + 1.0, -D - 1.0, -D * 0.62)):
        hip_roof(F, a0, a1, b0, b1, H, 4.2, roof)                                         # corner block roofs
    for (a0, a1, b0, b1) in ((L * 0.38, L * 0.62, -D * 0.25, 1.0), (L * 0.38, L * 0.62, -D - 1.0, -D * 0.75),
                             (-1.0, L * 0.25, -D * 0.62, -D * 0.38), (L * 0.75, L + 1.0, -D * 0.62, -D * 0.38)):
        hip_roof(F, a0, a1, b0, b1, H, 3.0, roof)
    cu, cd = L / 2, -D / 2                                                                 # prayer hall: three-tier limasan
    for k, (w, z0, rise) in enumerate(((D * 0.55, H, 3.4), (D * 0.36, H + 4.6, 3.0), (D * 0.2, H + 8.6, 3.2))):
        F.bx(cu - w / 2 + 1.0, cu + w / 2 - 1.0, cd - w / 2 + 1.0, cd + w / 2 - 1.0, z0 - 1.2 if k else H - 0.6, z0, wall)
        hip_roof(F, cu - w / 2, cu + w / 2, cd - w / 2, cd + w / 2, z0, rise, roof)
    F.bx(cu - 0.15, cu + 0.15, cd - 0.15, cd + 0.15, H + 8.6 + 3.2 - 0.3, H + 8.6 + 3.2 + 1.6, "gold")      # mustaka
    mu, md = s.get("minaret", (L * 0.08, 3.5))                                              # minaret
    mh = s.get("minaret_h", 32.0)
    F.bx(mu - 1.6, mu + 1.6, md - 1.6, md + 1.6, -0.6, mh * 0.55, wall)
    for k in range(5):
        F.bx(mu - 1.75, mu + 1.75, md - 1.75, md + 1.75, 2.5 + k * 3.5, 2.75 + k * 3.5, wall)
    F.bx(mu - 2.3, mu + 2.3, md - 2.3, md + 2.3, mh * 0.55, mh * 0.55 + 0.3, wall)          # balcony
    F.railing(mu - 2.2, mu + 2.2, mh * 0.55 + 0.3, 1.0, md + 2.2, wall, 0.18)
    F.bx(mu - 1.1, mu + 1.1, md - 1.1, md + 1.1, mh * 0.55 + 0.3, mh * 0.8, wall)
    for k in range(4):
        F.bx(mu - 1.15, mu + 1.15, md + 1.05, md + 1.15, mh * 0.6 + k * 1.6, mh * 0.6 + k * 1.6 + 1.0, "cafe_interior_dark")
    hip_roof(F, mu - 1.6, mu + 1.6, md - 1.6, md + 1.6, mh * 0.8, mh * 0.2 - 1.2, roof)
    F.bx(mu - 0.08, mu + 0.08, md - 0.08, md + 0.08, mh - 1.2, mh, "gold")
    F.lights.append(F.xf((mu, md + 3.0, 0.3)))
    for k in range(6):
        F.lights.append(F.xf((4.0 + k * (L - 8.0) / 5, 3.5, 0.3)))
    return mh


def pusdai_frontage(F, s):
    """Pusdai street frontage on Jl. Diponegoro: grey wall with capped pillars and grey bars, trees inside, and the
    weekend Persib / clothing stalls on the walk (hanging racks of shirts, tarp on the ground, umbrella).
    Frame: A = west end at the fence line, N = south (road), u runs east... N = (0, -1) means u runs west, so the build
    passes A = east end."""
    L = s["length"]
    gate = s.get("gate_u")                                                                 # open gate (drivable entrance)
    u = 0.0
    while u <= L:
        if gate and gate[0] - 0.5 < u < gate[1] + 0.5:
            u += 3.6
            continue
        F.bx(u - 0.35, u + 0.35, -0.35, 0.35, -0.4, 2.2, "plaster_grey")
        F.bx(u - 0.45, u + 0.45, -0.45, 0.45, 2.2, 2.35, "plaster_dark_grey")
        F.bx(u - 0.25, u + 0.25, -0.25, 0.25, 2.35, 2.75, "plaster_dark_grey")
        nxt = min(u + 3.6, L)
        if nxt - u > 0.8:
            F.bx(u + 0.35, nxt - 0.35, -0.15, 0.15, -0.4, 0.9, "stone_batukali")
            F.railing(u + 0.35, nxt - 0.35, 0.9, 1.1, 0.0, "plaster_grey", 0.12)
        u += 3.6
    for k in range(int(L / 9.0)):
        tu = 4.5 + k * 9.0
        if gate and gate[0] - 2.0 < tu < gate[1] + 2.0:
            continue
        F.trees.append((F.xf((tu, -6.0, 0.0)), "shade_spreading" if k % 2 else "shade_round", 15.0))
    for k, ru in enumerate(s.get("stalls", [])):                                           # clothing stalls on the walk
        for su in (-1.6, 1.6):
            F.bx(ru + su - 0.03, ru + su + 0.03, 1.2 - 0.03, 1.2 + 0.03, 0.0, 2.0, "metal_dark")
        F.bx(ru - 1.6, ru + 1.6, 1.17, 1.23, 1.95, 2.0, "metal_dark")
        for j in range(9):
            cu = ru - 1.4 + j * 0.35
            F.quad((cu - 0.17, 1.2, 1.15), (cu + 0.17, 1.2, 1.15), (cu + 0.17, 1.2, 1.9), (cu - 0.17, 1.2, 1.9), (0, 1, 0),
                   ("rri_blue", "sate_cloth_white", "barrier_paint_red", "rri_blue", "plaster_dark_grey")[(j + k) % 5], both=True)
        F.bx(ru - 1.5, ru + 1.5, 1.8, 3.2, 0.0, 0.03, "tarp_blue")
        if k % 2 == 0:
            cylinder(F.g, ru + 2.2, 2.5, 0.0, 2.2, 0.025, 6, F.S("metal_dark"), xf=F.xf)
            for j in range(8):
                a0, a1 = 2 * math.pi * j / 8, 2 * math.pi * (j + 1) / 8
                tri(F, (ru + 2.2 + 1.1 * math.cos(a0), 2.5 + 1.1 * math.sin(a0), 2.0), (ru + 2.2 + 1.1 * math.cos(a1), 2.5 + 1.1 * math.sin(a1), 2.0),
                    (ru + 2.2, 2.5, 2.4), "tent_orange" if j % 2 else "rri_blue")
    return 2.75


def dinkes_front(F, s):
    """Dinas Kesehatan Kota Bandung frontage (south side opposite Pusdai): white posts with mint-green caps, black
    spear-top iron fence, clipped hedge on the walk side, PDAM warning board on a white post, trees behind.
    Frame: A = west end at the fence line, N = north (road), u east."""
    L = s["length"]
    u = 0.0
    while u <= L:
        F.bx(u - 0.3, u + 0.3, -0.3, 0.3, -0.4, 1.7, "plaster_white_aged")
        F.bx(u - 0.42, u + 0.42, -0.42, 0.42, 1.7, 2.0, "plaster_green_light")
        nxt = min(u + 3.0, L)
        if nxt - u > 0.7:
            F.bx(u + 0.3, nxt - 0.3, -0.1, 0.1, -0.4, 0.4, "plaster_white_aged")
            F.railing(u + 0.3, nxt - 0.3, 0.4, 1.1, 0.0, "iron_fence", 0.12)
        u += 3.0
    F.bx(0.0, L, 0.4, 1.4, 0.0, 0.9, "hedge_core")
    for k in range(int(L / 1.2)):
        F.shrubs.append((F.xf((0.6 + k * 1.2, 0.9, 0.9)), 0.5))
    bu = s.get("board_u", L * 0.4)
    F.bx(bu - 0.06, bu + 0.06, 1.6, 1.72, 0.0, 2.6, "plaster_white_aged")
    F.bx(bu - 1.1, bu + 1.1, 1.72, 1.78, 2.0, 3.3, "plaster_white_aged")
    F.letters.append(("PERINGATAN", F.xf((bu, 1.79, 2.85)), F.N, 0.16, 0.01, "rri_blue", "C:/Windows/Fonts/arialbd.ttf"))
    F.letters.append(("JALUR PIPA AIR PERUMDA TIRTAWENING", F.xf((bu, 1.79, 2.45)), F.N, 0.085, 0.01, "rri_blue",
                      "C:/Windows/Fonts/arialbd.ttf"))
    for k in range(int(L / 8.0)):
        F.trees.append((F.xf((4.0 + k * 8.0, -5.0, 0.0)), "shade_round" if k % 2 else "shade_spreading", 15.0))
    return 2.0


def alfamart_supratman(F, s):
    """Alfamart Jl. Supratman (corner with Jl. Diponegoro, past the Pusdai finish): two-storey grey-white ruko block,
    upper floor with ribbon windows and small office boards, red / yellow Alfamart fascia band with the logo, glass shop
    front with the sales floor behind (mart_interior), motorbike + car parking up to the street (drivable lot).
    Street View 2024 wS56lNrSCtn_36BIPsdHVw. Frame: A = south end of the front, N = west (Jl. Supratman), u north."""
    import braga_row_buildings as brb
    L, H, gf, dep = s["length"], 8.4, 3.8, s.get("depth", 20.0)
    F.bx(0.0, L, -dep, -0.3, gf - 0.1, H, "plaster_grey")
    F.bx(0.0, L, -dep, -0.3, H, H + 0.05, "roof_flat")
    F.bx(0.0, L, -dep, -dep + 0.3, -0.6, gf, "plaster_grey")
    for uu in (0.0, L - 0.3):
        F.bx(uu, uu + 0.3, -dep, -0.3, -0.6, gf, "plaster_grey")
    for k in range(4):                                                                       # ground floor piers
        uu = k * L / 3
        F.bx(uu - 0.25, uu + 0.25, -0.35, 0.0, -0.6, gf, "plaster_white_aged")
    brb.mart_interior(F, 0.4, L * 0.62, 9.0, gf - 0.5, brand="alfamart", door="right")
    F.window(0.4, L * 0.62, 0.12, gf - 0.6, "metal_dark", cols=5, rows=1, key="AF", sill=None, glass="glass_clear", fw=0.06,
             lit=False)
    F.shutter(L * 0.66, L - 0.4, 0.12, gf - 0.6, "shutter_braga_grey", rust=0.2)
    for k in range(int(L / 1.4)):                                                            # red / yellow fascia band
        a, b = k * L / int(L / 1.4), (k + 1) * L / int(L / 1.4)
        F.bx(a + 0.02, b - 0.02, 0.0, 0.45, gf - 0.55, gf + 0.05, "sign_red")
        F.bx(a + 0.02, b - 0.02, 0.0, 0.47, gf - 0.62, gf - 0.55, "paint_yellow")
    F.sign(L * 0.25, gf - 0.25, 2.2, 0.55, "logo_alfamart", d=0.48)
    F.bx(-0.2, L + 0.2, -0.3, 1.6, gf + 0.05, gf + 0.2, "plaster_white_aged")                 # canopy slab
    F.int_lights.append(F.xf((L * 0.3, 1.0, gf - 0.3)))
    for k in range(int(L / 3.2)):                                                            # upper ribbon windows
        u0 = 0.6 + k * 3.2
        F.bx(u0, u0 + 2.6, -0.32, -0.3, gf + 1.2, H - 1.4, "window_glass")
        F.bx(u0 - 0.06, u0 + 2.66, -0.3, -0.24, gf + 1.14, gf + 1.2, "metal_dark")
    F.bx(L * 0.1, L * 0.38, 0.0, 0.08, H - 1.2, H - 0.3, "sign_board_yellow")                  # office boards (no text)
    F.bx(L * 0.55, L * 0.75, 0.0, 0.08, gf + 0.4, gf + 1.0, "plaster_white_aged")
    F.bx(-0.1, L + 0.1, -0.3, 0.12, H - 0.25, H, "plaster_white_aged")
    for su in (-0.3, 0.3):                                                                   # water tanks on the roof
        F.bx(L * 0.5 + su * 3 - 0.5, L * 0.5 + su * 3 + 0.5, -4.0, -3.0, H, H + 1.1, "paint_orange")
    lot = s["lot_d"]                                                                         # lot to the street (visual)
    F.bx(-1.0, L + 1.0, 0.0, lot, -0.4, 0.03, "sidewalk_andesite")
    for k in range(5):                                                                       # painted bays
        F.bx(1.0 + k * 2.6, 1.08 + k * 2.6, 2.0, lot - 1.0, 0.03, 0.035, "road_paint_white")
    pu = L + 0.6                                                                             # red / yellow pylon
    F.bx(pu - 0.2, pu + 0.2, lot - 1.5, lot - 1.1, 0.0, 6.0, "paint_yellow")
    F.bx(pu - 0.45, pu + 0.45, lot - 1.55, lot - 1.05, 6.0, 7.6, "sign_red")
    F.sign(pu, 6.8, 0.8, 0.8, "logo_alfamart", d=lot - 1.04)
    F.lights.append(F.xf((L * 0.3, 2.5, 0.3)))
    return H + 1.1
