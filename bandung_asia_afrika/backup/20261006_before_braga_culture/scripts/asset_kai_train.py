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

from braga_geo import new_geo, box, cylinder, sweep_x, add, rot_x, rot_y, shift, chain_xf, disc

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


def executive_geo():
    """INKA SS New Generation K1 (also used for the EXECUTIVE_04 slot that may be the M1 dining car)."""
    M, slots = _slots(["train_stainless", "train_roof_dirty", "train_underbody", "train_window_glass", "train_rubber",
                       "train_paint_magenta", "bogie_steel"])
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
    for xc in (-5.2, 5.2):                                                                 # roof AC units
        box(g, xc - 1.2, xc + 1.2, -0.85, 0.85, 3.56, 3.815, M["train_roof_dirty"])
        for k in range(6):
            box(g, xc - 1.0 + k * 0.4, xc - 0.85 + k * 0.4, -0.86, 0.86, 3.6, 3.79, M["train_rubber"])
    _underframe(g, M, [(-5.4, -2.6, 0.5), (-2.2, 0.6, 0.42), (1.0, 3.8, 0.5), (4.2, 5.2, 0.35)])
    _coach_ends(g, M, M["train_stainless"])
    return g, slots


def panoramic_geo():
    M, slots = _slots(["train_paint_navy", "train_paint_white", "train_underbody", "train_window_glass", "train_rubber",
                       "train_paint_gold", "train_roof_dirty", "bogie_steel"])
    g = new_geo()
    hw = _coach_shell(g, M, M["train_paint_navy"], M["train_paint_white"], M["train_paint_white"], M["train_underbody"])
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
                       "loco_paint_orange", "loco_louver", "bogie_steel"])
    g = new_geo()
    hw = _coach_shell(g, M, M["train_stainless"], M["train_stainless"], M["train_roof_dirty"], M["train_underbody"])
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


def cc206_geo():
    M, slots = _slots(["train_paint_white", "loco_paint_red", "loco_paint_orange", "loco_paint_blue",
                       "train_window_glass", "train_lamp_lens", "signal_lens_red", "loco_louver", "train_underbody",
                       "bogie_steel", "train_rubber"])
    g = new_geo()
    Lb2 = 7.6
    W2 = 2.743 / 2
    white = M["train_paint_white"]
    box(g, -Lb2, Lb2, -W2, W2, 1.05, 1.30, M["train_underbody"])                          # deck / frame
    for s in (1, -1):                                                                     # pilots (red), couplers
        xa, xb = (Lb2 - 0.3, Lb2 + 0.15) if s > 0 else (-Lb2 - 0.15, -Lb2 + 0.3)
        box(g, xa, xb, -1.32, 1.32, 0.52, 1.30, M["loco_paint_red"])
        xa, xb = (Lb2 + 0.15, Lb2 + 0.42) if s > 0 else (-Lb2 - 0.42, -Lb2 - 0.15)
        box(g, xa, xb, -0.13, 0.13, 0.74, 0.95, M["bogie_steel"])
    # short hood (nose), cab, long hood
    box(g, 6.05, 7.45, -1.2, 1.2, 1.30, 2.55, white)
    box(g, 7.45, 7.47, -1.2, 1.2, 1.30, 1.62, M["loco_paint_red"])                         # red lower front panel
    box(g, 3.85, 6.05, -W2, W2, 1.30, 3.55, white)
    box(g, 3.9, 6.0, -W2 + 0.12, W2 - 0.12, 3.55, 3.695, white)                            # cab roof cap
    for y0, y1 in ((0.12, 1.15), (-1.15, -0.12)):                                          # cab front windows
        box(g, 6.05, 6.07, y0, y1, 2.72, 3.36, M["train_window_glass"])
    for s in (1, -1):                                                                     # cab side windows
        ya, yb = (W2 - 0.01, W2 + 0.006) if s > 0 else (-W2 - 0.006, -W2 + 0.01)
        box(g, 4.1, 5.05, ya, yb, 2.55, 3.3, M["train_window_glass"])
        box(g, 5.2, 5.9, ya, yb, 2.55, 3.3, M["train_window_glass"])
    box(g, -7.45, 3.85, -1.12, 1.12, 1.30, 3.42, white)                                    # long hood
    box(g, -7.45, -4.4, -1.12, 1.12, 3.42, 3.5, white)                                     # radiator roof section
    for xc in (-6.6, -5.3):                                                               # radiator fans
        disc(g, (xc, 0.0, 3.505), 0.5, 16, "z", M["loco_louver"])
    box(g, -3.2, -2.8, -0.18, 0.18, 3.42, 3.62, M["loco_louver"])                          # exhaust stack
    for s in (1, -1):
        ya, yb = (1.12 - 0.01, 1.12 + 0.006) if s > 0 else (-1.12 - 0.006, -1.12 + 0.01)
        box(g, -7.45, 3.85, ya, yb, 1.42, 2.40, M["loco_paint_orange"])                    # orange side band
        add(g, [(2.2, s * 1.127, 1.42), (3.85, s * 1.127, 1.42), (3.85, s * 1.127, 2.4), (3.15, s * 1.127, 2.4)],
            [(0, 3, 2, 1) if s > 0 else (0, 1, 2, 3)], M["loco_paint_blue"])              # blue diagonal
        yl = s * 1.128
        for x0, x1, z0, z1 in ((-7.2, -4.6, 2.5, 3.3), (-1.6, 0.9, 2.55, 3.3)):           # louvre panels
            box(g, x0, x1, min(yl, yl - s * 0.01), max(yl, yl - s * 0.01), z0, z1, M["loco_louver"])
            for k in range(int((z1 - z0) / 0.1)):
                z = z0 + 0.04 + k * 0.1
                box(g, x0 + 0.03, x1 - 0.03, min(yl, yl + s * 0.012), max(yl, yl + s * 0.012), z, z + 0.03,
                    M["train_rubber"])
        for x in [-7.3 + k * 1.5 for k in range(8)] + [3.8]:                               # handrail stanchions
            cylinder(g, x, s * 1.33, 1.30, 2.25, 0.015, 5, white)
        _cyl_x(g, (-7.3 + 3.8) / 2, s * 1.33, 2.25, 0.022, 11.1, 6, white)                  # handrail
    # lamps: cab-top headlight pair + outer round lamps, lower headlights + marker row on the nose
    box(g, 6.05, 6.22, -0.36, 0.36, 3.42, 3.64, M["train_rubber"])
    for y in (-0.16, 0.16):
        disc(g, (6.225, y, 3.53), 0.085, 12, "x", M["train_lamp_lens"])
    for y in (-1.0, 1.0):
        disc(g, (6.07, y, 3.47), 0.12, 14, "x", M["train_lamp_lens"], thickness=0.06)
    for y in (-0.95, 0.95):
        disc(g, (7.475, y, 1.47), 0.09, 12, "x", M["train_lamp_lens"])
    for k in range(8):
        y = -0.6 + k * (1.2 / 7)
        disc(g, (7.475, y, 1.47), 0.04, 8, "x", M["signal_lens_red"] if k % 3 == 1 else M["train_lamp_lens"])
    for y in (-0.9, 0.9):                                                                  # rear (long hood end) lamps
        disc(g, (-7.47, y, 3.1), 0.08, 10, "x", M["signal_lens_red"])
    # fuel tank, air reservoirs
    box(g, -3.3, 1.6, -1.1, 1.1, 0.42, 1.05, M["train_underbody"])
    for s in (1, -1):
        _cyl_x(g, -0.85, s * 0.95, 0.38, 0.17, 3.6, 10, M["train_underbody"])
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
    "EXECUTIVE": {"geo": executive_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2},
    "PANORAMIC": {"geo": panoramic_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2},
    "POWER_CAR": {"geo": power_car_geo, "bogie": "COACH", "bogie_x": BOGIE_CENTRES / 2},
    "CC206": {"geo": cc206_geo, "bogie": "LOCO", "bogie_x": 4.8},
}
BOGIES = {"COACH": coach_bogie_geo, "LOCO": loco_bogie_geo}
