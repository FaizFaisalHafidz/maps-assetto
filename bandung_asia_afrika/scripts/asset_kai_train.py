"""
asset_kai_train.py: LOD0 detail geometry of the KA 10 Argo Wilis hero train (R4, bandung_braga_crossing).

Vehicle local frame: origin on the rail top at the vehicle centre, +X = forward (direction of travel),
+Y = left, +Z = up, metres. Bogies are separate objects (pivot = bogie centre on the rail top),
so they can turn / be animated later; wheels are part of the bogie mesh.

References (see data/railway/R1, R2 reports):
  EXECUTIVE  INKA Stainless Steel New Generation K1 (INKA spec 20.92 x 2.99 x 3.815 m, bogie centres 14.0 m;
             livery: plain stainless + magenta band, Commons KA 10 2026-01-18 / K1 0 24 16 2024)
  PANORAMIC  KAI rebuilt panoramic coach (20.92 x 2.99 x 3.81 m; navy, white roof band, gold line, 6 big
             windows per side, glazed roof strip; Commons 2025-05-31)
  POWER_CAR  2018-generation stainless power / baggage car (orange door + stripe, two louvre panels;
             Commons C61329ArgoWilis.jpg 2026-08-31). Size REFERENCE_REQUIRED (K1 size assumed).
  CC206      GE CM20EMP, 15.849 x 2.743 x 3.695 m (secondary), short-hood-forward cab, Co-Co bogies;
             livery white / red front / orange + blue side band (Commons 2026).
Details not visible in the references (exact window count, roof equipment layout, underframe boxes)
are PROVISIONAL and listed in R4_detail_report.md.
"""

import math

from braga_geo import new_geo, box, cylinder, sweep_x, add, rot_x, rot_y, shift, chain_xf, disc, photo_quad, prism, quad_facing, signed_area

GAUGE = 1.067
COACH_BODY_L = 20.0          # body length (20.92 m over couplers)
COACH_W = 2.99
BOGIE_CENTRES = 14.0         # INKA spec


def _slots(names):
    return {n: i for i, n in enumerate(names)}, list(names)


def _cyl_y(g, x, y, z, r, w, seg, mat):
    """Cylinder with its axis along Y (wheels, axles), centred at (x, y, z)."""
    cylinder(g, 0, 0, -w / 2, w / 2, r, seg, mat, xf=chain_xf(rot_x(-math.pi / 2), shift(x, y, z)))


def _cyl_x(g, x, y, z, r, w, seg, mat):
    cylinder(g, 0, 0, -w / 2, w / 2, r, seg, mat, xf=chain_xf(rot_y(math.pi / 2), shift(x, y, z)))


def _side_panel(g, x0, x1, z0, z1, mat, hw, proud=0.006, depth=0.02):
    """Thin plate on both body sides (y = +/- hw), standing proud of the skin."""
    for s in (1, -1):
        ya, yb = (hw - depth, hw + proud) if s > 0 else (-hw - proud, -hw + depth)
        box(g, x0, x1, ya, yb, z0, z1, mat)


def _decal(g, xc, zc, w, h, mat, hw, proud=0.012):
    """Livery decal (UV 0..1) on both body sides, text reading left-to-right from outside on each side
    (2026-10-11 user: 'kereta apinya kasih liveri')."""
    for s in (1, -1):
        y = s * (hw + proud)
        # viewer outside the +y side sees -x to the right; outside the -y side sees +x to the right
        x_l, x_r = (xc + w / 2, xc - w / 2) if s > 0 else (xc - w / 2, xc + w / 2)
        v = [(x_l, y, zc - h / 2), (x_r, y, zc - h / 2), (x_r, y, zc + h / 2), (x_l, y, zc + h / 2)]
        add(g, v, [(0, 1, 2, 3)], mat)                                  # outward on both sides (x_l / x_r swap)
        g["uvs"][-4:] = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def _coach_profile(hw, roof):
    """Closed (y, z) body cross-section with a rounded roof; returns points and per-segment roles."""
    pts = [(hw, 0.98), (hw, 3.18), (hw - 0.065, 3.40), (hw - 0.215, 3.52), (0.9, 3.60), (0.0, roof),
           (-0.9, 3.60), (-(hw - 0.215), 3.52), (-(hw - 0.065), 3.40), (-hw, 3.18), (-hw, 0.98)]
    roles = ["side", "shoulder", "roof", "roof", "roof", "roof", "roof", "roof", "shoulder", "side", "bottom"]
    return pts, roles


def _coach_shell(g, M, body, shoulder, roof_mat, bottom):
    hw = COACH_W / 2
    pts, roles = _coach_profile(hw, 3.635)
    mats = [{"side": body, "shoulder": shoulder, "roof": roof_mat, "bottom": bottom}[r] for r in roles]
    sweep_x(g, pts, -COACH_BODY_L / 2, COACH_BODY_L / 2, mats)
    return hw


def _coach_ends(g, M, end_mat):
    """Gangway bellows, end frames and couplers at both ends."""
    L2 = COACH_BODY_L / 2
    for s in (1, -1):
        x_in, x_out = (L2, L2 + 0.38) if s > 0 else (-L2 - 0.38, -L2)
        box(g, x_in, x_out, -0.62, 0.62, 1.12, 3.22, M["train_rubber"])                    # bellows core
        for k in range(5):                                                                 # corrugation ridges
            xc = (x_in + x_out) / 2 + (k - 2) * 0.07 * s
            box(g, xc - 0.015, xc + 0.015, -0.68, 0.68, 1.08, 3.26, M["train_rubber"])
        xa, xb = (L2, L2 + 0.46) if s > 0 else (-L2 - 0.46, -L2)
        box(g, xa, xb, -0.13, 0.13, 0.72, 0.93, M["bogie_steel"])                           # coupler
        xa, xb = (L2 - 0.02, L2 + 0.04) if s > 0 else (-L2 - 0.04, -L2 + 0.02)
        box(g, xa, xb, -0.78, 0.78, 1.0, 3.3, end_mat)                                     # end frame


def _underframe(g, M, boxes):
    for x0, x1, h in boxes:
        box(g, x0, x1, -1.12, 1.12, 0.96 - h, 0.96, M["train_underbody"])
    for s in (1, -1):                                                                      # side sill
        box(g, -COACH_BODY_L / 2 + 0.6, COACH_BODY_L / 2 - 0.6, s * 1.28 - 0.06, s * 1.28 + 0.06, 0.82, 0.98,
            M["train_underbody"])


def _door(g, M, xc, panel_mat, hw, window=True, width=0.92):
    _side_panel(g, xc - width / 2, xc + width / 2, 1.02, 3.05, panel_mat, hw, proud=0.008)
    _side_panel(g, xc - width / 2 - 0.03, xc + width / 2 + 0.03, 1.0, 3.08, M["train_rubber"], hw, proud=0.004)
    if window:
        _side_panel(g, xc - 0.22, xc + 0.22, 2.1, 2.85, M["train_window_glass"], hw, proud=0.011)
    for s in (1, -1):                                                                      # grab handles
        for dx in (-width / 2 - 0.12, width / 2 + 0.12):
            cylinder(g, xc + dx, s * (hw + 0.07), 1.35, 2.55, 0.017, 6, M["train_stainless"] if "train_stainless" in M
                     else M["train_rubber"])
    box(g, xc - width / 2, xc + width / 2, -hw - 0.05, hw + 0.05, 0.62, 0.70, M["train_underbody"])  # step


# ----------------------------------------------------------------------------- coaches


def executive_geo(livery="livery_k1_wave"):
    """INKA SS New Generation K1 (also used for the EXECUTIVE_04 slot that may be the M1 dining car).
    livery: photo wrap of the whole side (user refs 2026-10-11: stainless pink wave / KAI Jumbo / Natal 2025)."""
    M, slots = _slots(["train_stainless", "train_roof_dirty", "train_underbody", "train_window_glass", "train_rubber",
                       "train_paint_magenta", "bogie_steel", livery])
    g = new_geo()
    hw = _coach_shell(g, M, M["train_stainless"], M["train_stainless"], M["train_roof_dirty"], M["train_underbody"])
    # window band: continuous dark glazing with thin pillars, 12 windows (count PROVISIONAL)
    x_end = 7.75
    _side_panel(g, -x_end, x_end, 1.93, 2.82, M["train_window_glass"], hw, proud=0.007)
    pitch = 2 * x_end / 12
    for k in range(13):
        x = -x_end + k * pitch
        _side_panel(g, x - 0.035, x + 0.035, 1.93, 2.82, M["train_rubber"], hw, proud=0.01)
    _side_panel(g, -x_end - 0.1, x_end + 0.1, 2.88, 2.95, M["train_paint_magenta"], hw)    # thin line above
    _side_panel(g, -x_end - 0.1, x_end + 0.1, 1.74, 1.88, M["train_paint_magenta"], hw)    # band below
    for xc in (8.85, -8.85):
        _door(g, M, xc, M["train_paint_magenta"], hw)
    _decal(g, 0.0, 2.2, 20.0, 2.5, M[livery], hw, proud=0.022)                             # full-side photo wrap (2026-10-11)
    for xc in (-5.2, 5.2):                                                                 # roof AC units
        box(g, xc - 1.2, xc + 1.2, -0.85, 0.85, 3.56, 3.815, M["train_roof_dirty"])
        for k in range(6):
            box(g, xc - 1.0 + k * 0.4, xc - 0.85 + k * 0.4, -0.86, 0.86, 3.6, 3.79, M["train_rubber"])
    _underframe(g, M, [(-5.4, -2.6, 0.5), (-2.2, 0.6, 0.42), (1.0, 3.8, 0.5), (4.2, 5.2, 0.35)])
    _coach_ends(g, M, M["train_stainless"])
    return g, slots


def panoramic_geo():
    M, slots = _slots(["train_paint_navy", "train_paint_white", "train_underbody", "train_window_glass", "train_rubber",
                       "train_paint_gold", "train_roof_dirty", "bogie_steel", "livery_kai_logo", "livery_panoramic"])
    g = new_geo()
    hw = _coach_shell(g, M, M["train_paint_navy"], M["train_paint_white"], M["train_paint_white"], M["train_underbody"])
    _decal(g, 0.0, 1.3, 2.2, 0.34, M["livery_panoramic"], hw)                             # livery (2026-10-11)
    _decal(g, 8.0, 1.3, 0.8, 0.4, M["livery_kai_logo"], hw)
    centres = [-6.875, -4.125, -1.375, 1.375, 4.125, 6.875]                                # 6 large windows
    for xc in centres:
        _side_panel(g, xc - 1.25, xc + 1.25, 1.68, 3.09, M["train_rubber"], hw, proud=0.006)
        _side_panel(g, xc - 1.18, xc + 1.18, 1.73, 3.04, M["train_window_glass"], hw, proud=0.01)
    _side_panel(g, -9.6, 9.6, 1.56, 1.62, M["train_paint_gold"], hw)
    _side_panel(g, -9.6, 9.6, 3.12, 3.18, M["train_paint_white"], hw)
    box(g, -7.6, 7.6, -0.72, 0.72, 3.585, 3.655, M["train_window_glass"])                  # glazed roof strip
    for k in range(9):
        x = -7.6 + k * 1.9
        box(g, x - 0.04, x + 0.04, -0.76, 0.76, 3.58, 3.665, M["train_rubber"])
    for xc in (8.85, -8.85):
        _door(g, M, xc, M["train_paint_navy"], hw)
        box(g, xc - 0.8, xc + 0.8, -0.8, 0.8, 3.52, 3.81, M["train_roof_dirty"])           # roof units over the ends
    _underframe(g, M, [(-5.2, -2.2, 0.48), (-1.6, 1.6, 0.4), (2.2, 5.2, 0.48)])
    _coach_ends(g, M, M["train_paint_navy"])
    return g, slots


def power_car_geo():
    M, slots = _slots(["train_stainless", "train_roof_dirty", "train_underbody", "train_window_glass", "train_rubber",
                       "loco_paint_orange", "loco_louver", "bogie_steel", "livery_kai_logo", "livery_power_number"])
    g = new_geo()
    hw = _coach_shell(g, M, M["train_stainless"], M["train_stainless"], M["train_roof_dirty"], M["train_underbody"])
    _decal(g, -4.5, 1.9, 1.0, 0.5, M["livery_kai_logo"], hw)                              # livery (2026-10-11)
    _decal(g, -7.8, 1.5, 1.2, 0.2, M["livery_power_number"], hw)
    _side_panel(g, -9.7, 9.7, 1.16, 1.28, M["loco_paint_orange"], hw)                       # orange lower stripe
    _door(g, M, 8.45, M["loco_paint_orange"], hw, window=True)
    _side_panel(g, 6.35, 6.85, 2.3, 2.9, M["train_window_glass"], hw, proud=0.01)           # small window
    for xc in (2.6, 4.2):                                                                  # two louvre panels
        _side_panel(g, xc - 0.58, xc + 0.58, 1.35, 2.98, M["loco_louver"], hw, proud=0.008)
        for k in range(14):
            z = 1.42 + k * 0.111
            _side_panel(g, xc - 0.55, xc + 0.55, z, z + 0.035, M["train_rubber"], hw, proud=0.016)
    _side_panel(g, -1.9, -1.3, 2.3, 2.9, M["train_window_glass"], hw, proud=0.01)
    for xc in (-3.0, -6.0):                                                                # generator exhaust / radiator
        box(g, xc - 0.9, xc + 0.9, -0.7, 0.7, 3.55, 3.8, M["loco_louver"])
    _underframe(g, M, [(-5.6, -0.4, 0.62), (0.2, 3.6, 0.5)])                               # fuel tank, equipment
    _coach_ends(g, M, M["train_stainless"])
    return g, slots


# ----------------------------------------------------------------------------- CC206


def _loft(g, bot, z0, top, z1, mat):
    """Closed ring of side quads between two XY polygons (same vertex count) at z0 / z1, plus a top cap."""
    if signed_area(bot) < 0:
        bot, top = bot[::-1], top[::-1]
    n = len(bot)
    v = [(x, y, z0) for x, y in bot] + [(x, y, z1) for x, y in top]
    add(g, v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n, 2 * n))], mat)


def _side_poly(g, pts, y, mat):
    """Flat polygon [(x, z), ...] on both body sides at |y|, facing outward (paint shapes: swoosh, wedges)."""
    for s in (1, -1):
        v = [(x, s * y, z) for x, z in pts]
        add(g, v if s < 0 else v[::-1], [tuple(range(len(v)))], mat)


def _side_decal(g, xc, zc, w, h, mat, y):
    """Livery decal on both sides, reading left-to-right from outside (photo_quad faces right x up)."""
    photo_quad(g, (xc, y, zc), (-1, 0, 0), (0, 0, 1), w, h, mat)
    photo_quad(g, (xc, -y, zc), (1, 0, 0), (0, 0, 1), w, h, mat)


def _window(g, xa, xb, y, za, zb, s, M):
    """Glazed side window with a black rubber surround, on the y = s * |y| side wall."""
    yo = s * y
    box(g, xa - 0.05, xb + 0.05, min(yo, yo + s * 0.008), max(yo, yo + s * 0.008), za - 0.05, zb + 0.05,
        M["train_rubber"])
    box(g, xa, xb, min(yo, yo + s * 0.014), max(yo, yo + s * 0.014), za, zb, M["train_window_glass"])


def cc206_geo():
    """GE CM20EMP CC 206 13 21 (Dipo Induk PWT), standard white / orange livery (user 2026-10-15: livery standar
    putih oranye). Refs: Commons C61321PWTArgoDwipangga.jpg, ArgoDwipangga1321.jpg (13 21), C61360BD.jpg (side),
    2061360BD.jpg (nose); official logo File:Logo PT Kereta Api Indonesia (Persero) 2020.svg
    (data/references/photos/train_livery/cc206/).
    Full-width front cab with protruding nose, narrow long hood (orange lower half, white upper, white swoosh + navy
    wedge at the rear), small rear cab, red pilots, black lamp strip with 2 headlights + 8 marker lamps."""
    M, slots = _slots(["train_paint_white", "loco_paint_red", "loco_paint_orange", "loco_paint_blue",
                       "train_window_glass", "train_lamp_lens", "signal_lens_red", "signal_lens_green", "loco_louver",
                       "train_underbody", "bogie_steel", "train_rubber", "livery_kai_logo", "livery_cc206_number",
                       "livery_cc206_depo"])
    g = new_geo()
    W2, HW = 2.743 / 2, 1.10                     # cab half width, long hood half width
    XF, XC, XR = 7.55, 4.45, -5.9                # nose face, cab rear / hood start, hood end / rear cab start
    XB = -7.5                                    # rear cab face
    white, red, orange, navy = M["train_paint_white"], M["loco_paint_red"], M["loco_paint_orange"], M["loco_paint_blue"]
    rub, glass, lens = M["train_rubber"], M["train_window_glass"], M["train_lamp_lens"]
    # frame (black, walkway top 1.30), pilots, couplers, lamp strips, corner steps
    box(g, XB - 0.05, XF - 0.1, -W2, W2, 1.05, 1.30, rub)
    for s in (1, -1):
        x0 = XF - 0.6 if s > 0 else XB - 0.12
        x1 = XF + 0.07 if s > 0 else XB + 0.55
        box(g, x0, x1, -1.3, 1.3, 0.75, 1.30, red)                                          # pilot
        box(g, x0 + (0.15 if s > 0 else 0), x1 - (0 if s > 0 else 0.15), -1.0, 1.0, 0.42, 0.75, red)
        xc = x1 + 0.12 if s > 0 else x0 - 0.12
        box(g, min(xc, xc - s * 0.25), max(xc, xc - s * 0.25), -0.14, 0.14, 0.72, 0.98, M["bogie_steel"])
        box(g, x0, x1, -W2, W2, 1.30, 1.52, rub)                                            # lamp strip
        xa = XF - 1.05 if s > 0 else XB + 0.45
        for ys in (-1.0, 1.0):
            box(g, xa, xa + 0.5, ys * W2 - (0.17 if ys > 0 else 0), ys * W2 + (0 if ys > 0 else 0.17), 0.5, 1.05, rub)
    # front lamps: 2 big headlights + 8 markers (photo: clear / green / red alternating)
    xl = XF + 0.075
    for y in (-1.0, 1.0):
        disc(g, (xl, y, 1.41), 0.1, 14, "x", lens, thickness=0.04)
    for k in range(8):
        y = -0.66 + k * (1.32 / 7)
        disc(g, (xl, y, 1.41), 0.045, 10, "x", [lens, M["signal_lens_green"], M["signal_lens_red"]][k % 3])
    for y in (-0.8, 0.8):                                                                   # rear markers (face -x)
        disc(g, (XB - 0.14, y, 1.41), 0.06, 10, "x", M["signal_lens_red"], thickness=0.03)
    # front cab (user 2026-10-15 'bagian jendela ada lekukan, jadi miring'): vertical lower cab / nose up to the
    # windscreen sill, then the windscreen section rakes back 0.5 m with the upper sides leaning in and chamfered
    # front corners (CM20EMP cab, refs 2061360BD.jpg / C61321PWTArgoDwipangga.jpg)
    ZB, ZT, RAKE = 2.74, 3.66, 0.5
    xs, xt, HT = XF - 0.05, XF - 0.05 - RAKE, 1.12                 # sill front, roof front, roof half width
    prism(g, [(XC, -W2), (XF - 0.12, -W2), (XF, -W2 + 0.15), (XF, W2 - 0.15), (XF - 0.12, W2), (XC, W2)], 1.52, ZB, white)
    bot = [(XC, -W2), (xs - 0.25, -W2), (xs, -W2 + 0.25), (xs, W2 - 0.25), (xs - 0.25, W2), (XC, W2)]
    top = [(XC, -HT), (xt - 0.3, -HT), (xt, -HT + 0.3), (xt, HT - 0.3), (xt - 0.3, HT), (XC, HT)]
    _loft(g, bot, ZB, top, ZT, white)

    def front(y, z, off=0.0):                                       # point on the raked windscreen face
        t = (z - ZB) / (ZT - ZB)
        return (xs - RAKE * t + off, y, z)

    def side(x, z, sgn, off=0.0):                                   # point on the inward-leaning cab side
        t = (z - ZB) / (ZT - ZB)
        return (x, sgn * (W2 - (W2 - HT) * t + off), z)

    hf = lambda z: (W2 - 0.25) + ((HT - 0.3) - (W2 - 0.25)) * (z - ZB) / (ZT - ZB)
    for sg in (1, -1):                                              # windscreens (trapezoids follow the corners)
        for (z0, z1, d, off, m) in ((2.81, 3.52, 0.0, 0.006, rub), (2.86, 3.47, 0.05, 0.012, glass)):
            y_in, y_out0, y_out1 = 0.07 + d, hf(z0) - 0.05 - d, hf(z1) - 0.05 - d
            q = [front(sg * y_in, z0, off), front(sg * y_out0, z0, off), front(sg * y_out1, z1, off),
                 front(sg * y_in, z1, off)]
            quad_facing(g, *q, (1.0, 0.0, RAKE / (ZT - ZB)), m)
    for sg in (1, -1):                                              # cab side windows on the leaning side
        for xa, xb in ((XC + 0.55, XC + 0.95), (XC + 1.0, XC + 1.4)):
            for (dz, dx, off, m) in ((0.0, 0.0, 0.006, rub), (0.05, 0.05, 0.012, glass)):
                q = [side(xa - 0.05 + dx, 2.86 + dz, sg, off), side(xb + 0.05 - dx, 2.86 + dz, sg, off),
                     side(xb + 0.05 - dx, 3.45 - dz, sg, off), side(xa - 0.05 + dx, 3.45 - dz, sg, off)]
                quad_facing(g, *q, (0.0, sg, 0.25), m)
    # roof: headlight pod at the roof front edge, ditch lights, horns, grille
    box(g, xt - 0.32, xt + 0.02, -0.36, 0.36, ZT - 0.04, ZT + 0.22, M["loco_louver"])
    for y in (-0.16, 0.16):
        disc(g, (xt + 0.025, y, ZT + 0.09), 0.085, 12, "x", lens)
    for y in (-0.86, 0.86):
        box(g, xt - 0.25, xt - 0.1, y - 0.04, y + 0.04, ZT - 0.06, ZT + 0.06, M["loco_louver"])
        disc(g, (xt - 0.03, y, ZT + 0.16), 0.17, 16, "x", lens, thickness=0.09)
    box(g, XC + 0.4, xt - 0.45, -0.75, 0.75, ZT, ZT + 0.05, M["loco_louver"])
    for y in (0.22, 0.38):
        _cyl_x(g, XC + 0.7, y, ZT + 0.12, 0.05, 0.38, 8, M["loco_louver"])
    # livery on the cab sides and nose
    _side_decal(g, XC + 0.98, 2.6, 0.95, 0.17, M["livery_cc206_number"], W2 + 0.012)
    _side_decal(g, XC + 1.0, 2.15, 1.3, 0.55, M["livery_kai_logo"], W2 + 0.012)
    _side_decal(g, XC + 0.95, 1.77, 0.85, 0.11, M["livery_cc206_depo"], W2 + 0.012)
    photo_quad(g, (XF + 0.012, 0.0, 2.2), (0, 1, 0), (0, 0, 1), 1.15, 0.485, M["livery_kai_logo"])
    for y0 in (-0.62, 0.0):                                                                 # nose access door seams
        box(g, XF, XF + 0.006, y0, y0 + 0.62, 1.88, 1.9, rub)
    # long hood: white, orange lower half, panel seams, louvres, intake grille, grab handles
    sweep_x(g, [(-HW, 1.30), (HW, 1.30), (HW, 3.38), (0.92, 3.54), (-0.92, 3.54), (-HW, 3.38)], XR, XC, white)
    _side_panel(g, XR, XC, 1.30, 2.36, orange, HW, proud=0.005)
    yo = HW + 0.007
    for s in (1, -1):
        for x in [XR + 0.45 + k * 0.92 for k in range(11)]:                                 # door seams
            box(g, x, x + 0.012, min(s * yo, s * (yo + 0.004)), max(s * yo, s * (yo + 0.004)), 1.4, 3.3, rub)
        box(g, XC - 0.75, XC - 0.1, min(s * HW, s * (HW + 0.01)), max(s * HW, s * (HW + 0.01)), 2.5, 3.3,
            M["loco_louver"])                                                               # intake mesh
        for x0, x1 in ((XC - 1.8, XC - 1.45), (XC - 1.35, XC - 1.0), (-0.9, -0.55), (-4.6, -4.25), (-4.15, -3.8)):
            for k in range(16):                                                             # louvre slats
                z = 1.5 + k * 0.105
                box(g, x0, x1, min(s * yo, s * (yo + 0.012)), max(s * yo, s * (yo + 0.012)), z, z + 0.035, rub)
        for x in (XC - 0.15, XC - 0.95, XR + 0.3):
            for dx in (0.0, 0.16):
                cylinder(g, x - dx, s * (HW + 0.07), 1.42, 2.55, 0.016, 6, white)
            box(g, x - 0.16, x, min(s * HW, s * (HW + 0.08)), max(s * HW, s * (HW + 0.08)), 2.53, 2.57, white)
    # rear swoosh: navy wedge along the bottom, white streaks through the orange (photo C61360BD.jpg)
    _side_poly(g, [(XR, 1.30), (-2.6, 1.30), (XR, 1.72)], HW + 0.009, navy)
    _side_poly(g, [(XR, 1.86), (-3.1, 2.12), (-3.2, 2.2), (XR, 1.98)], HW + 0.009, white)
    _side_poly(g, [(XR, 2.04), (-3.6, 2.3), (XR, 2.12)], HW + 0.009, white)
    # radiator housing + fans, exhaust
    box(g, -5.6, -2.6, -0.95, 0.95, 3.54, 3.66, M["loco_louver"])
    for xc in (-4.9, -3.4):
        disc(g, (xc, 0.0, 3.665), 0.55, 18, "z", rub)
    box(g, -1.4, -1.0, -0.2, 0.2, 3.54, 3.66, rub)
    # rear cab (narrow), windows, small logo + number
    sweep_x(g, [(-0.95, 1.30), (0.95, 1.30), (0.95, 3.25), (0.8, 3.4), (-0.8, 3.4), (-0.95, 3.25)], XB, XR, white)
    for y0, y1 in ((0.15, 0.75), (-0.75, -0.15)):
        box(g, XB - 0.008, XB + 0.01, y0 - 0.04, y1 + 0.04, 2.56, 3.19, rub)
        box(g, XB - 0.014, XB + 0.01, y0, y1, 2.6, 3.15, glass)
    for s in (1, -1):
        _window(g, XB + 0.35, XB + 0.85, 0.95, 2.55, 3.1, s, M)
    _side_decal(g, XB + 0.8, 2.08, 0.75, 0.32, M["livery_kai_logo"], 0.962)
    _side_decal(g, XB + 0.8, 2.42, 0.55, 0.1, M["livery_cc206_number"], 0.962)
    # underframe: fuel tank, air reservoirs
    box(g, -3.2, 2.0, -1.1, 1.1, 0.45, 1.05, M["train_underbody"])
    for s in (1, -1):
        _cyl_x(g, -0.6, s * 0.95, 0.38, 0.17, 3.6, 10, M["train_underbody"])
    return g, slots


# ----------------------------------------------------------------------------- bogies


def _wheelset(g, M, x, r, seg=18):
    for s in (1, -1):
        y = s * (GAUGE / 2 + 0.064)
        _cyl_y(g, x, y, r, r, 0.135, seg, M["wheel_steel"])                                 # tread
        _cyl_y(g, x, y - s * 0.07, r, r * 0.72, 0.02, seg, M["bogie_steel"])                 # web (inner face)
    _cyl_y(g, x, 0.0, r, 0.085, 1.5, 10, M["bogie_steel"])                                  # axle


def coach_bogie_geo():
    """TB1014 (K10) coach bogie envelope: side frames, coil springs, air springs, brake discs."""
    M, slots = _slots(["bogie_steel", "wheel_steel", "train_rubber"])
    g = new_geo()
    r = 0.43                                                                               # wheel radius PROVISIONAL
    for x in (-1.2, 1.2):
        _wheelset(g, M, x, r)
        for s in (1, -1):
            _cyl_y(g, x, s * 0.26, r, 0.31, 0.04, 14, M["bogie_steel"])                     # brake discs
            box(g, x - 0.2, x + 0.2, s * 0.92 - 0.12, s * 0.92 + 0.12, 0.3, 0.56, M["bogie_steel"])  # axle box
            cylinder(g, x, s * 0.92, 0.56, 0.74, 0.11, 10, M["bogie_steel"])                # primary springs
    for s in (1, -1):
        box(g, -1.55, 1.55, s * 0.92 - 0.11, s * 0.92 + 0.11, 0.62, 0.86, M["bogie_steel"])  # side frame
        cylinder(g, 0.0, s * 0.98, 0.86, 1.02, 0.26, 14, M["train_rubber"])                 # air spring
    box(g, -0.32, 0.32, -1.05, 1.05, 0.6, 0.84, M["bogie_steel"])                          # transom / bolster
    return g, slots


def loco_bogie_geo():
    """Co-Co bogie (CC206): three axles, heavy side frames, traction motor blocks."""
    M, slots = _slots(["bogie_steel", "wheel_steel", "train_rubber"])
    g = new_geo()
    r = 0.457
    for x in (-1.85, 0.0, 1.85):
        _wheelset(g, M, x, r)
        box(g, x - 0.45, x + 0.45, -0.45, 0.45, 0.25, 0.75, M["bogie_steel"])              # traction motor
        for s in (1, -1):
            box(g, x - 0.22, x + 0.22, s * 0.95 - 0.13, s * 0.95 + 0.13, 0.32, 0.6, M["bogie_steel"])
            cylinder(g, x - 0.3, s * 0.95, 0.6, 0.85, 0.1, 8, M["bogie_steel"])
            cylinder(g, x + 0.3, s * 0.95, 0.6, 0.85, 0.1, 8, M["bogie_steel"])
    for s in (1, -1):
        box(g, -2.45, 2.45, s * 0.95 - 0.13, s * 0.95 + 0.13, 0.6, 1.0, M["bogie_steel"])
        box(g, -2.3, -1.9, s * 1.1 - 0.12, s * 1.1 + 0.12, 0.7, 1.0, M["bogie_steel"])      # sand box
    return g, slots


VEHICLES = {
    "EXECUTIVE": {"geo": executive_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2,
                  "liveries": ["livery_k1_wave", "livery_k1_jumbo", "livery_k1_natal"]},
    "PANORAMIC": {"geo": panoramic_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2},
    "POWER_CAR": {"geo": power_car_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2},
    "CC206": {"geo": cc206_geo, "bogie": "LOCO", "bogie_x": 4.8},
}
BOGIES = {"COACH": coach_bogie_geo, "LOCO": loco_bogie_geo}
