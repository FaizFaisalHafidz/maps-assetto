"""
asset_rail_crossing.py: LOD0 detail geometry for JPL 162 (R4, bandung_braga_crossing).

Every builder returns (geometry, slot names) in LOCAL coordinates of the object it belongs to:
  crossing post   origin = post base on the sidewalk, +Y = north (approaching traffic), +X = east
  barrier boom    origin = mechanical hinge, arm along +Z (raised rest pose), local +X = swing direction
  warning light   origin = lamp centre, lens facing +Y
Track parts (rails, sleepers) and utility cables are built in world coordinates.

References: Street View 2024-05 / 2026 close-ups (R2 section F). Sizes are PROVISIONAL (proportions from
the panoramas), see data/braga_crossing/blockout_params.json.
"""

import math

from braga_geo import new_geo, box, cylinder, add, rot_x, rot_y, shift, chain_xf, disc, sweep_path, extend, photo_quad
from mesh_primitives import tube


def _slots(names):
    return {n: i for i, n in enumerate(names)}, list(names)


# ----------------------------------------------------------------------------- crossing post


def crossing_post_geo(p):
    """Yellow post with black bands, base flange + bolts, light bracket, brick plinth ringed by bollards."""
    M, slots = _slots(["crossing_paint_yellow", "crossing_paint_black", "plinth_brick", "concrete", "mechanism_grey"])
    g = new_geo()
    h, d = p["POLE_HEIGHT"], p["POLE_DIAMETER"]
    pl = p["PLINTH"]
    z0 = pl[2]
    box(g, -pl[0] / 2, pl[0] / 2, -pl[1] / 2, pl[1] / 2, -0.02, pl[2] - 0.03, M["plinth_brick"])
    box(g, -pl[0] / 2 - 0.02, pl[0] / 2 + 0.02, -pl[1] / 2 - 0.02, pl[1] / 2 + 0.02, pl[2] - 0.03, pl[2],
        M["concrete"])                                                                      # concrete cap
    cylinder(g, 0, 0, z0, z0 + 0.02, 0.2, 16, M["mechanism_grey"])                          # base flange
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        cylinder(g, 0.15 * math.cos(a), 0.15 * math.sin(a), z0 + 0.02, z0 + 0.06, 0.018, 6, M["mechanism_grey"])
    cylinder(g, 0, 0, z0 + 0.02, h, d / 2, 16, M["crossing_paint_yellow"])
    for k in range(6):                                                                      # black bands (lower post)
        zb = z0 + 0.25 + k * 0.32
        cylinder(g, 0, 0, zb, zb + 0.16, d / 2 + 0.004, 16, M["crossing_paint_black"])
    cylinder(g, 0, 0, h, h + 0.03, d / 2 + 0.01, 16, M["crossing_paint_black"])             # top cap
    lz = p["LIGHT_Z"]                                                                       # light bracket
    box(g, -p["LIGHT_SPACING"] / 2 - 0.05, p["LIGHT_SPACING"] / 2 + 0.05, 0.02, 0.1, lz - 0.04, lz + 0.04,
        M["crossing_paint_black"])
    bol = p["PLINTH_BOLLARDS"]
    for k in range(bol["count"]):
        a = 2 * math.pi * k / bol["count"]
        bx, by = 0.95 * pl[0] / 2 * math.cos(a), 0.95 * pl[1] / 2 * math.sin(a)
        zt = pl[2] + bol["height"]
        cylinder(g, bx, by, pl[2], zt, bol["diameter"] / 2, 10, M["crossing_paint_yellow"])
        for j in range(3):
            zb = pl[2] + 0.12 + j * 0.25
            cylinder(g, bx, by, zb, zb + 0.12, bol["diameter"] / 2 + 0.003, 10, M["crossing_paint_black"])
        cylinder(g, bx, by, zt, zt + 0.02, bol["diameter"] / 2 + 0.01, 10, M["crossing_paint_black"])
    return g, slots


def crossbuck_geo(p):
    """Double X (two tracks): yellow boards with a red rim, on a small mounting plate."""
    M, slots = _slots(["crossing_paint_yellow", "barrier_paint_red", "mechanism_grey"])
    g = new_geo()
    L, w = p["CROSSBUCK_ARM"]
    for zc in p["CROSSBUCK_Z"]:
        for a in (math.radians(35), math.radians(-35)):
            box(g, -L / 2, L / 2, 0.10, 0.13, -w / 2, w / 2, M["crossing_paint_yellow"], xf=chain_xf(rot_y(a), shift(0, 0, zc)))
            box(g, -L / 2 - 0.025, L / 2 + 0.025, 0.085, 0.10, -w / 2 - 0.025, w / 2 + 0.025, M["barrier_paint_red"],
                xf=chain_xf(rot_y(a), shift(0, 0, zc)))
        box(g, -0.08, 0.08, 0.06, 0.085, zc - 0.08, zc + 0.08, M["mechanism_grey"])
    return g, slots


def warning_light_geo(p):
    """Round black backplate, red lens, half-round hood. Origin = lamp centre, facing +Y."""
    M, slots = _slots(["crossing_paint_black", "signal_lens_red", "mechanism_grey"])
    g = new_geo()
    r = p["LIGHT_DIAMETER"] / 2
    disc(g, (0, 0.0, 0), r + 0.1, 24, "y", M["crossing_paint_black"], thickness=0.03)       # backplate
    cylinder(g, 0, 0, 0, 0.1, r + 0.02, 20, M["crossing_paint_black"], xf=rot_x(-math.pi / 2))  # lamp body
    disc(g, (0, 0.102, 0), r, 20, "y", M["signal_lens_red"])                                 # lens
    hood = new_geo()                                                                        # visor: upper half tube
    seg = 10
    verts, faces = [], []
    for i in range(seg + 1):
        a = math.pi * i / seg
        for y in (0.1, 0.32):
            verts.append(((r + 0.04) * math.cos(a), y, (r + 0.04) * math.sin(a)))
    for i in range(seg):
        faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    add(hood, verts, faces, M["crossing_paint_black"])
    extend(g, hood)
    return g, slots


def speaker_geo(p):
    """Electronic horn speaker (no bell): flared horn facing +Y on a bracket."""
    M, slots = _slots(["speaker_white", "mechanism_grey"])
    g = new_geo()
    cylinder(g, 0, 0, -0.05, 0.12, 0.06, 14, M["speaker_white"], xf=rot_x(-math.pi / 2))
    cylinder(g, 0, 0, 0.12, 0.38, 0.06, 18, M["speaker_white"], xf=rot_x(-math.pi / 2), r_top=0.17)
    box(g, -0.03, 0.03, -0.12, 0.0, -0.12, -0.04, M["mechanism_grey"])
    return g, slots


def mechanism_geo(p):
    """Barrier drive cabinet (grey) with door seam and hinge shaft housing."""
    M, slots = _slots(["mechanism_grey", "crossing_paint_black"])
    g = new_geo()
    a, b, c = p["MECHANISM_BOX"]
    z0 = p["PLINTH"][2]
    box(g, -a / 2, a / 2, -b / 2, b / 2, z0, z0 + c, M["mechanism_grey"])
    box(g, -a / 2 - 0.02, a / 2 + 0.02, -b / 2 - 0.02, b / 2 + 0.02, z0 + c, z0 + c + 0.03, M["mechanism_grey"])
    box(g, -a / 2 + 0.04, a / 2 - 0.04, b / 2, b / 2 + 0.006, z0 + 0.08, z0 + c - 0.08, M["crossing_paint_black"])
    box(g, -a / 2 + 0.06, a / 2 - 0.06, b / 2 + 0.006, b / 2 + 0.01, z0 + 0.1, z0 + c - 0.1, M["mechanism_grey"])
    return g, slots


def barrier_geo(p):
    """Boom: origin = hinge, raised along +Z. Tapered square tube in red / white bands, tip cap,
    counterweight arm + weight on the opposite side of the hinge."""
    M, slots = _slots(["barrier_paint_red", "barrier_paint_white", "mechanism_grey", "crossing_paint_black"])
    g = new_geo()
    L, sec = p["BARRIER_LENGTH"], p["BARRIER_SECTION"]
    band = p.get("BARRIER_BAND_M", 0.5)
    tip = sec * 0.6
    z, k = 0.0, 0
    while z < L - 1e-6:
        z1 = min(L, z + band)
        s0 = sec + (tip - sec) * z / L
        s1 = sec + (tip - sec) * z1 / L
        verts = [(-s0 / 2, -s0 / 2, z), (s0 / 2, -s0 / 2, z), (s0 / 2, s0 / 2, z), (-s0 / 2, s0 / 2, z),
                 (-s1 / 2, -s1 / 2, z1), (s1 / 2, -s1 / 2, z1), (s1 / 2, s1 / 2, z1), (-s1 / 2, s1 / 2, z1)]
        add(g, verts, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], M["barrier_paint_red"] if k % 2 == 0
            else M["barrier_paint_white"])
        z, k = z1, k + 1
    box(g, -tip / 2 - 0.01, tip / 2 + 0.01, -tip / 2 - 0.01, tip / 2 + 0.01, L, L + 0.04, M["crossing_paint_black"])
    box(g, -sec / 2 - 0.03, sec / 2 + 0.03, -sec / 2 - 0.03, sec / 2 + 0.03, -0.12, 0.12, M["mechanism_grey"])  # clamp
    box(g, -0.03, 0.03, -0.03, 0.03, -0.75, -0.1, M["mechanism_grey"])                                          # arm
    box(g, -0.09, 0.09, -0.11, 0.11, -0.95, -0.7, M["crossing_paint_black"])                                    # weight
    return g, slots


def stop_sign_geo(p):
    """R6: faces are photo textures (user SV 2024): STOP (octagon alpha) + 'Tengok Kiri Tengok Kanan' plate.
    Place with uv='keep' (UV 0..1 on the faces)."""
    M, slots = _slots(["braga_stop_sign", "braga_tengok_plate", "mechanism_grey"])
    g = new_geo()
    st = p["STOP_SIGN"]
    r = st["diameter"] / 2
    cylinder(g, 0, 0, 0, st["z_center"] + 0.1, 0.03, 10, M["mechanism_grey"])
    disc(g, (0, 0.04, st["z_center"]), r * 0.97, 8, "y", M["mechanism_grey"], thickness=0.01)       # back plate
    photo_quad(g, (0, 0.047, st["z_center"]), (-1, 0, 0), (0, 0, 1), 2 * r, 2 * r, M["braga_stop_sign"])
    box(g, -0.22, 0.22, 0.03, 0.045, st["z_center"] - r - 0.3, st["z_center"] - r - 0.08, M["mechanism_grey"])
    photo_quad(g, (0, 0.047, st["z_center"] - r - 0.19), (-1, 0, 0), (0, 0, 1), 0.44, 0.22, M["braga_tengok_plate"])
    return g, slots


def warning_board_geo(p):
    M, slots = _slots(["braga_warning_board", "sign_blue", "mechanism_grey", "barrier_paint_white"])
    g = new_geo()
    wb = p["WARNING_BOARD"]
    w, h, zb = wb["width"], wb["height"], wb["z_bottom"]
    for px in (-w / 2 + 0.25, w / 2 - 0.25):
        cylinder(g, px, -0.02, 0, zb + h, 0.04, 10, M["mechanism_grey"])
    box(g, -w / 2 - 0.03, w / 2 + 0.03, 0.02, 0.05, zb - 0.03, zb + h + 0.03, M["mechanism_grey"])          # frame
    box(g, -w / 2, w / 2, 0.045, 0.05, zb, zb + h, M["mechanism_grey"])
    photo_quad(g, (0, 0.056, zb + h / 2), (-1, 0, 0), (0, 0, 1), w, h, M["braga_warning_board"])        # R6: photo face (SV 2024)
    return g, slots


# ----------------------------------------------------------------------------- track


R54 = [(-0.035, 0.0), (0.035, 0.0), (0.037, -0.012), (0.035, -0.049), (0.008, -0.06), (0.008, -0.135), (0.07, -0.147),
       (0.07, -0.159), (-0.07, -0.159), (-0.07, -0.147), (-0.008, -0.135), (-0.008, -0.06), (-0.035, -0.049),
       (-0.037, -0.012)]


def rails_geo(rail_paths, z_top):
    """Both rails of one track: R54-like profile swept along each rail centreline.
    Head top + head sides polished steel, web / foot rusty."""
    M, slots = _slots(["rail_head_steel", "rail_rust"])
    g = new_geo()
    mats = [M["rail_head_steel"], M["rail_head_steel"], M["rail_rust"]] + [M["rail_rust"]] * 10 + [M["rail_head_steel"]]
    for path in rail_paths:
        sweep_path(g, path, R54, mats, z0=z_top, closed=True)
    return g, slots


def sleepers_geo(stations, z_rail_top, gauge, size, rail_h):
    """Concrete sleepers with rail pads and four spring clips each. stations: [(x, y, angle_rad)]."""
    M, slots = _slots(["sleeper_concrete", "rail_rust", "train_rubber"])
    g = new_geo()
    sl, sw, sh = size
    zt = z_rail_top - rail_h
    off = gauge / 2 + 0.035
    for x, y, a in stations:
        c, s = math.cos(a), math.sin(a)
        xf = lambda q, x=x, y=y, c=c, s=s: (x + q[0] * c - q[1] * s, y + q[0] * s + q[1] * c, q[2])
        box(g, -sw / 2, sw / 2, -sl / 2, sl / 2, zt - sh, zt, M["sleeper_concrete"], xf=xf)
        for side in (1, -1):
            yr = side * off
            box(g, -0.09, 0.09, yr - 0.08, yr + 0.08, zt, zt + 0.006, M["train_rubber"], xf=xf)      # rail pad
            for clip in (1, -1):
                yc = yr + clip * 0.1
                box(g, -0.035, 0.035, yc - 0.03, yc + 0.03, zt, zt + 0.045, M["rail_rust"], xf=xf)  # clip
    return g, slots


# ----------------------------------------------------------------------------- utility


def utility_pole_geo(height, arm_yaw=0.0):
    """Old steel utility pole: tapered tube, two cross-arms with porcelain insulators, base collar."""
    M, slots = _slots(["utility_pole_rust", "speaker_white", "crossing_paint_black"])
    g = new_geo()
    cylinder(g, 0, 0, -0.3, height, 0.14, 12, M["utility_pole_rust"], r_top=0.09)
    cylinder(g, 0, 0, -0.05, 0.35, 0.18, 12, M["utility_pole_rust"])
    c, s = math.cos(arm_yaw), math.sin(arm_yaw)
    rz = lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c, q[2])
    for za, half in ((height - 0.35, 0.9), (height - 1.4, 0.65)):
        box(g, -half, half, -0.04, 0.04, za - 0.05, za + 0.05, M["utility_pole_rust"], xf=rz)
        for k in (-1, 0, 1):
            cylinder(g, 0, 0, 0, 0.14, 0.035, 8, M["speaker_white"],
                     xf=lambda q, k=k, za=za, half=half: rz((q[0] + k * half * 0.85, q[1], q[2] + za + 0.05)))
    for k in range(3):                                                                      # cable clamps / tags
        zc = 2.6 + k * 1.7
        cylinder(g, 0, 0, zc, zc + 0.08, 0.135, 12, M["crossing_paint_black"])
    return g, slots


def cables_geo(spans, radius=0.012, samples=14):
    """Sagging overhead cables. spans: [((x0, y0, z0), (x1, y1, z1), sag_m), ...] world coordinates."""
    M, slots = _slots(["cable_black"])
    g = new_geo()
    for a, b, sag in spans:
        pts = []
        for i in range(samples + 1):
            t = i / samples
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                        a[2] + (b[2] - a[2]) * t - 4 * sag * t * (1 - t)))
        extend(g, tube(pts, radius, 4, 0), M["cable_black"])
    return g, slots


# ----------------------------------------------------------------------------- R6 utility network (messy Braga wiring)


def utility_pole_variant(kind, height):
    """Pole variants for the Braga tangle (user 2026-10-03: 'kabel semrawut, tiang listrik lengkap dengan karat').
    kind: 'steel' (old rusty steel, 2 cross-arms), 'concrete' (spun concrete, rust-streaked, telecom clamps),
    'transformer' (steel + pole-mounted transformer, fuse arms), 'telecom' (thin steel, stacked clamps + splice boxes).
    Common hardware: rusty bands / clamps, junction boxes, rust collar. Local +Y = across the road."""
    names = ["utility_pole_rust", "concrete_pole", "utility_rust_heavy", "metal_box_grey", "speaker_white", "cable_black"]
    M, slots = _slots(names)
    g = new_geo()
    if kind == "concrete":
        cylinder(g, 0, 0, -0.3, height, 0.17, 12, M["concrete_pole"], r_top=0.11)
        for z in (2.4, 4.9, height - 0.8):                                       # rusty steel bands + brackets
            cylinder(g, 0, 0, z, z + 0.07, 0.172 - 0.006 * z, 12, M["utility_rust_heavy"])
        box(g, -0.7, 0.7, -0.05, 0.05, height - 0.6, height - 0.5, M["utility_rust_heavy"])
    elif kind == "telecom":
        cylinder(g, 0, 0, -0.3, height - 1.2, 0.09, 10, M["utility_pole_rust"], r_top=0.065)
        for k in range(9):                                                       # stacked cable clamps
            z = 3.0 + k * 0.42
            cylinder(g, 0, 0, z, z + 0.05, 0.1, 10, M["cable_black"])
    else:
        cylinder(g, 0, 0, -0.3, height, 0.14, 12, M["utility_pole_rust"], r_top=0.09)
        cylinder(g, 0, 0, -0.05, 0.4, 0.19, 12, M["utility_rust_heavy"])           # corroded base collar
        for za, half in ((height - 0.35, 0.9), (height - 1.4, 0.65)):
            box(g, -0.04, 0.04, -half, half, za - 0.05, za + 0.05, M["utility_rust_heavy"])
            for k in (-1, 0, 1):
                cylinder(g, 0, k * half * 0.85, za + 0.05, za + 0.2, 0.035, 8, M["speaker_white"])
        for k in range(4):
            zc = 2.6 + k * 1.3
            cylinder(g, 0, 0, zc, zc + 0.08, 0.145, 12, M["cable_black"])
    if kind == "transformer":                                                   # pole-mounted transformer, rusty
        z0 = height - 3.3
        box(g, 0.18, 0.78, -0.32, 0.32, z0, z0 + 0.95, M["utility_rust_heavy"])
        for k in range(5):                                                       # cooling fins
            y = -0.28 + k * 0.14
            box(g, 0.78, 0.86, y - 0.02, y + 0.02, z0 + 0.1, z0 + 0.8, M["utility_rust_heavy"])
        for k in (-1, 0, 1):
            cylinder(g, 0.48, k * 0.18, z0 + 0.95, z0 + 1.2, 0.04, 8, M["speaker_white"])
        box(g, 0.05, 0.2, -0.36, 0.36, z0 + 0.25, z0 + 0.35, M["utility_rust_heavy"])
        box(g, 0.05, 0.2, -0.36, 0.36, z0 + 0.65, z0 + 0.75, M["utility_rust_heavy"])
    zb = 3.2 if kind != "telecom" else 2.4                                    # junction / splice boxes
    box(g, 0.12, 0.42, -0.16, 0.16, zb, zb + 0.5, M["metal_box_grey"])
    if kind in ("concrete", "telecom"):
        box(g, -0.4, -0.12, -0.13, 0.13, zb + 1.1, zb + 1.45, M["metal_box_grey"])
    return g, slots


def cable_bundle_geo(wires):
    """wires: list of dicts {pts: [(x, y, z), ...], r: radius, slot: 'cable_black' | 'cable_grey' | 'cable_old'}.
    Thin wires get 3-sided tubes (triangle budget)."""
    M, slots = _slots(["cable_black", "cable_grey", "cable_old"])
    g = new_geo()
    for w in wires:
        extend(g, tube(w["pts"], w["r"], 3 if w["r"] < 0.012 else 4, 0), M[w["slot"]])
    return g, slots


def catenary(a, b, sag, samples=10, wobble=(0.0, 0.0)):
    """Points of a sagging wire from a to b; wobble = small sideways drift (x, y) at mid-span."""
    pts = []
    for i in range(samples + 1):
        t = i / samples
        k = 4 * t * (1 - t)
        pts.append((a[0] + (b[0] - a[0]) * t + wobble[0] * k, a[1] + (b[1] - a[1]) * t + wobble[1] * k,
                    a[2] + (b[2] - a[2]) * t - sag * k))
    return pts
