"""
suni_frontages.py: street fronts of the 2026-10-07 Suniaraja / Perintis round (user photos 47-63,
data/references/photos/suniaraja/user_*). Same facade frame as braga_row_buildings.Fac: u along the frontage, d > 0
toward the street (d = 0 = back of the sidewalk), z up from the sidewalk ground. Pure geometry (no bpy); CSP trees and
3D letters are returned through F.trees / F.letters and placed by the build. Sizes ESTIMATED from the photos.
"""
import math

from braga_geo import cylinder, ellipsoid
from braga_row_buildings import hip_roof, props_item


def mall_gate(F, s):
    """Braga Citywalk back entrance from Jl. Suniaraja (user photos 47-49): driveway between Indomaret and the velg shops,
    curved steel canopy over the barrier lane, white boundary wall with a banner, palms on a planting strip, the
    'meet at braga' banner tower (tenant panels, braga logo on top), rusty empty billboard, Bild + PINTU signs."""
    L, dep = s["length"], s.get("depth", 18.0)
    F.bx(0.0, L, -dep, 0.0, -0.5, 0.17, "asphalt")
    F.bx(0.6, L - 0.6, -0.9, -0.5, 0.17, 0.185, "metal_dark")                 # trench drain grating
    F.bx(0.0, 0.25, -dep, -1.0, 0.0, 0.32, "curb_painted")
    c0, c1 = 1.5, L - 6.0                                                    # curved canopy over the barrier lane
    cd0, cd1 = -5.0, -11.0
    for uu in (c0 + 0.2, c1 - 0.2):
        for dd in (cd0 - 0.3, cd1 + 0.3):
            F.bx(uu - 0.08, uu + 0.08, dd - 0.08, dd + 0.08, 0.17, 3.75, "metal_box_grey")
        F.bx(uu - 0.1, uu + 0.1, cd1, cd0, 3.55, 3.75, "metal_box_grey")
    n = 10
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        za, zb = 3.75 + 0.75 * math.sin(math.pi * t0), 3.75 + 0.75 * math.sin(math.pi * t1)
        F.quad((c0 - 0.3, cd0 + (cd1 - cd0) * t0, za), (c1 + 0.3, cd0 + (cd1 - cd0) * t0, za), (c1 + 0.3, cd0 + (cd1 - cd0) * t1, zb),
               (c0 - 0.3, cd0 + (cd1 - cd0) * t1, zb), (0, 0, 1), "zinc_corrugated", both=True)
    um = (c0 + c1) / 2                                                       # ticket post + barrier arm
    F.bx(um - 0.08, um + 0.08, -8.1, -7.9, 0.17, 1.1, "plaster_white_aged")
    F.bx(um - 0.2, um + 0.2, -8.2, -7.8, 1.1, 1.45, "sign_blue")
    F.bx(um, c1 - 0.5, -8.04, -7.96, 1.0, 1.06, "barrier_paint_red")
    F.bx(0.0, L, -dep, -dep + 0.3, 0.17, 3.0, "plaster_white_aged")           # boundary wall + banner board
    F.bx(L * 0.55 - 1.3, L * 0.55 + 1.3, -dep + 0.3, -dep + 0.4, 0.6, 3.6, "metal_box_grey")
    F.sign(L * 0.55, 2.1, 2.4, 2.8, "braga_spbu_poster_red", d=-dep + 0.41)
    F.bx(L - 2.6, L, -dep + 0.3, -0.4, 0.0, 0.5, "plaster_white_aged")       # planting strip (right) + palms
    F.bx(L - 2.45, L - 0.15, -dep + 0.45, -0.55, 0.5, 0.52, "soil_mulch")
    dd = -1.5
    while dd > -dep + 1.5:
        F.shrubs.append((F.xf((L - 1.3 + F.rnd.uniform(-0.4, 0.4), dd, 0.5)), F.rnd.uniform(0.45, 0.75)))
        dd -= 1.4
    F.trees += [(F.xf((L - 1.3, -6.0, 0.5)), "palm", 10.0), (F.xf((L - 1.3, -11.5, 0.5)), "palm", 8.5)]
    F.trees += [(F.xf((1.6, -dep - 2.5, 0.2)), "shade_spreading", 15.0), (F.xf((L * 0.5, -dep - 4.0, 0.2)), "shade_round", 13.0)]   # big trees by Bild
    # banner tower (user 2026-10-07): at the front of the lot by the kerb, square to the street, facing the drivers
    # coming from Braga (s["face_xy"] = a point up the street, e.g. the Braga x Suniaraja junction)
    fx_ = s.get("face_xy")
    sg_ = 1 if fx_ and (fx_[0] - F.A[0]) * F.U[0] + (fx_[1] - F.A[1]) * F.U[1] > 0 else -1
    tu = L - 0.6 if sg_ > 0 else 0.6                                           # on the far side, face looks back up the street
    d0, d1 = 1.6, -4.4
    for dd in (d0, d1):
        F.bx(tu - sg_ * 0.3, tu - sg_ * 0.05, dd - 0.12, dd + 0.12, 0.0, 7.5, "metal_dark")
        F.bx(tu - sg_ * 0.45, tu + sg_ * 0.1, dd - 0.25, dd + 0.25, 0.0, 0.3, "concrete")
    F.bx(tu - sg_ * 0.2, tu - sg_ * 0.02, d1 - 0.05, d0 + 0.05, 1.15, 7.25, "metal_dark")
    F.side_sign(tu + sg_ * 0.005, d1, d0, 1.2, 7.2, "meet_braga_tower", sg_)
    if F.uplights_on:                                                          # two spots below the tower face
        for dd in (d1 + 1.5, d0 - 1.5):
            for zz in (2.6, 5.6):
                F.lights.append(F.xf((tu + sg_ * 1.6, dd, zz)))
    for k in range(5):
        F.bx(tu - sg_ * 0.02, tu + sg_ * 0.05, d1 + k * 1.5 - 0.03, d1 + k * 1.5 + 0.03, 1.2, 7.2, "metal_dark")
        F.bx(tu - sg_ * 0.02, tu + sg_ * 0.05, d1, d0, 1.2 + k * 1.5 - 0.03, 1.2 + k * 1.5 + 0.03, "metal_dark")
    F.bx(tu - sg_ * 0.2, tu - sg_ * 0.02, d0 - 0.9, d0 - 0.05, 7.25, 8.9, "paint_orange")   # flame mark + braga letters on top
    fU = (F.U[0] * sg_, F.U[1] * sg_)
    F.letters.append(("braga", F.xf((tu, (d0 + d1) / 2 - 0.4, 7.45)), fU, 1.3, 0.15, "plaster_white_aged", "C:/Windows/Fonts/georgiab.ttf"))
    for pr in s.get("props", []):
        props_item(F, pr)
    return 8.9


def citywalk_gate(F, s):
    """Braga Citywalk entrance from Jl. Braga (user photo 63): checkered walkway between brick planters and palms, rope
    stanchions, tall white tower with a 3-storey portal and screen, white wing with balconies + steel pylon of stacked
    tenant signs (right), low red-roof building with gym banners (left)."""
    L, dep = s["length"], s.get("depth", 30.0)
    wc, ww = s.get("walk_u", L * 0.45), s.get("walk_w", 7.0)
    a0, a1 = wc - ww / 2, wc + ww / 2
    td1 = -dep + 9.0
    F.bx(a0, a1, td1, 0.0, -0.4, 0.16, "granite_dark")                         # checkered walkway
    t, i, dd = 0.9, 0, 0.0
    while dd > td1 + 0.05:
        j, uu = 0, a0
        while uu < a1 - 0.05:
            if (i + j) % 2 == 0:
                ub = min(a1, uu + t)
                F.quad((uu, dd - t, 0.165), (ub, dd - t, 0.165), (ub, dd, 0.165), (uu, dd, 0.165), (0, 0, 1), "stone_blocks_light")
            uu += t
            j += 1
        dd -= t
        i += 1
    H = s.get("tower_h", 34.0)                                               # tower
    F.bx(wc - 5.0, wc + 5.0, -dep, td1, -0.6, H, "plaster_white_aged")
    F.bx(wc - 3.2, wc + 3.2, td1, td1 + 0.02, 0.16, 11.6, "cafe_interior_dark")
    F.bx(wc - 3.2, wc + 3.2, td1 + 0.02, td1 + 3.0, 11.4, 11.6, "plaster_white_aged")
    F.sign(wc, 6.5, 3.4, 1.9, "braga_mld_screen", d=td1 + 0.03)
    F.bx(wc - 3.0, wc + 3.0, td1 + 0.02, td1 + 0.06, 0.16, 3.0, "glass_clear")
    for uu in (wc - 4.3, wc + 3.3):                                          # portal piers
        F.bx(uu, uu + 1.0, td1, td1 + 0.8, 0.16, 16.5, "plaster_white_aged")
    F.bx(wc - 4.3, wc + 4.3, td1, td1 + 0.8, 11.6, 12.8, "plaster_white_aged")
    z = 13.6
    while z < H - 3.0:                                                       # upper windows with mullions
        for k in range(3):
            u0 = wc - 3.0 + k * 2.05
            F.window(u0, u0 + 1.7, z, z + 2.0, "metal_dark", cols=2, rows=2, d=td1 + 0.06, t=0.06, key=f"T{k}{z:.0f}", sill=None)
        z += 3.2
    F.bx(wc - 3.6, wc + 3.6, -dep + 1.5, td1 - 1.5, H, H + 4.0, "plaster_white_aged")    # stepped crown
    F.bx(wc - 1.6, wc + 1.6, -dep + 3.0, td1 - 3.0, H + 4.0, H + 8.0, "plaster_white_aged")
    for k in range(4):
        F.bx(wc - 1.5 + k * 0.95, wc - 1.2 + k * 0.95, td1 - 3.02, td1 - 2.98, H + 4.6, H + 7.4, "cafe_interior_dark")
    for uu in (a0 - 0.9, a1 + 0.1):                                          # brick planters along the walk
        F.bx(uu, uu + 0.8, td1 + 1.0, -0.8, 0.16, 0.85, "plinth_brick")
        d_ = -1.4
        while d_ > td1 + 1.6:
            F.shrubs.append((F.xf((uu + 0.4, d_, 0.85)), F.rnd.uniform(0.4, 0.6)))
            d_ -= 1.2
    F.trees += [(F.xf((a0 - 0.5, -3.0, 0.85)), "palm", 11.0), (F.xf((a0 - 0.5, -10.0, 0.85)), "palm", 9.5)]
    for k in range(7):                                                       # rope stanchions down the middle
        d_ = -2.0 - k * 2.0
        cylinder(F.g, wc, d_, 0.16, 1.05, 0.03, 8, F.S("train_stainless"), xf=F.xf)
        if k < 6:
            F.bx(wc - 0.015, wc + 0.015, d_ - 2.0, d_, 0.9, 0.93, "barrier_paint_red")
    R0 = a1 + 1.0
    if R0 < L - 2.0:                                                         # white wing (right) + sign pylon
        F.bx(R0, L, -16.0, -1.5, -0.6, 11.5, "plaster_white_aged")
        for zf in (0.16, 4.2, 7.8):
            F.window(R0 + 0.6, L - 0.4, zf + 0.9, zf + 3.0, "metal_dark", cols=3, d=-1.5, t=0.2, key=f"W{zf:.0f}", sill=None)
        for zf in (4.2, 7.8):
            F.bx(R0 + 0.3, L, -1.5, -0.4, zf - 0.15, zf, "plaster_white_aged")
            F.railing(R0 + 0.3, L, zf, 1.0, -0.45, "metal_dark", 0.12)
        pu = R0 + 0.6
        for dd_ in (-0.6, -1.4):
            F.bx(pu - 0.06, pu + 0.06, dd_ - 0.06, dd_ + 0.06, 0.16, 9.0, "metal_dark")
        for k, slot in enumerate(("sign_board_yellow", "sign_blue", "paint_yellow", "metal_dark", "sign_board_yellow")):
            zc = 3.0 + k * 1.25
            F.bx(pu - 0.08, pu + 0.08, -1.6, -0.4, zc - 0.55, zc + 0.55, slot)
            F.bx(pu - 0.12, pu + 0.12, -1.65, -0.35, zc + 0.55, zc + 0.6, "metal_dark")
    L1 = a0 - 1.2
    if L1 > 2.0:                                                             # low red-roof building + gym banners (left)
        F.bx(0.0, L1, -16.0, -2.0, -0.6, 4.2, "plaster_white_aged")
        F.window(0.4, L1 - 0.4, 0.9, 3.1, "window_frame_dark_wood", cols=max(2, int(L1 / 1.2)), d=-2.0, t=0.2, key="LB", sill=None)
        hip_roof(F, -0.3, L1 + 0.3, -16.4, -1.4, 4.2, 2.0, "roof_tile_red")
        for k in range(3):
            uu = 0.8 + k * (L1 - 1.6) / 2
            props_item(F, {"type": "pole_sign", "u": uu, "d": -0.9, "w": 0.8, "h": 2.2, "z": 2.6, "posts": 1,
                           "mat": ("braga_spbu_poster_red", "braga_spbu_poster_yellow", "braga_ck_poster_red")[k]})
    return H + 8.0


def kai_front(F, s):
    """Kantor Pusat PT KAI (Persero), Jl. Perintis Kemerdekaan 1 - street front only (user photo 61): open dark forecourt
    with orange / white bollards and red rope, white gate pillars + white steel gate, granite / railing boundary wall,
    hedge, guard post, flags, Dutch office house (white, brown hipped roof) behind, colonial block on the left, curved
    stone corner wall with stone balls on the right."""
    L = s["length"]
    gd = -s.get("gate_d", 16.0)
    gc = s.get("gate_u", L * 0.45)
    F.bx(0.0, L, gd, 0.0, -0.5, 0.14, "asphalt")
    u = 1.0
    while u < L - 7.0:                                                       # bollards + rope
        F.bx(u - 0.1, u + 0.1, -0.8, -0.6, 0.0, 0.14, "concrete")
        for k in range(4):
            F.bx(u - 0.06, u + 0.06, -0.76, -0.64, 0.14 + k * 0.2, 0.14 + (k + 1) * 0.2, "paint_orange" if k % 2 == 0 else "plaster_white_aged")
        if u + 2.2 < L - 7.0:
            F.bx(u, u + 2.2, -0.71, -0.69, 0.7, 0.73, "barrier_paint_red")
        u += 2.2
    for uu in (gc - 4.3, gc + 4.3):                                          # gate pillars
        F.bx(uu - 0.45, uu + 0.45, gd - 0.45, gd + 0.45, 0.14, 5.2, "plaster_white_aged")
        F.bx(uu - 0.55, uu + 0.55, gd - 0.55, gd + 0.55, 5.2, 5.45, "plaster_white_aged")
        F.bx(uu - 0.15, uu + 0.15, gd - 0.15, gd + 0.15, 5.45, 5.75, "spbu_led_white")
    F.bx(gc - 3.85, gc + 3.85, gd - 0.1, gd + 0.1, 0.14, 0.3, "metal_dark")
    F.railing(gc - 3.85, gc + 3.85, 0.3, 1.6, gd, "plaster_white_aged", 0.12)
    for a, b in ((0.3, gc - 4.75), (gc + 4.75, L - 7.0)):                   # granite base + white railing
        F.bx(a, b, gd - 0.2, gd + 0.2, 0.14, 0.75, "granite_dark")
        F.railing(a, b, 0.75, 1.2, gd, "plaster_white_aged", 0.15)
    for uu in (gc - 6.2, gc + 5.4):                                          # name plaques on the wall
        F.bx(uu, uu + 1.4, gd + 0.2, gd + 0.25, 0.85, 1.95, "granite_dark")
    F.bx(0.3, gc - 6.5, gd + 0.4, gd + 1.6, 0.14, 1.6, "hedge_leaves")       # clipped hedge in front of the left wall
    F.bx(0.3, gc - 6.5, gd + 1.6, gd + 1.8, 0.14, 0.3, "curb_painted")
    gp = gc + 6.2                                                            # guard post (red / white band)
    F.bx(gp, gp + 4.0, gd - 4.5, gd - 0.6, 0.14, 2.9, "plaster_white_aged")
    F.window(gp + 0.4, gp + 3.6, 1.0, 2.3, "metal_dark", cols=3, d=gd - 0.6 + 0.06, t=0.05, key="GP", sill=None)
    F.bx(gp - 0.3, gp + 4.3, gd - 4.8, gd - 0.2, 2.9, 3.15, "barrier_paint_red")
    F.bx(gp - 0.3, gp + 4.3, gd - 4.8, gd - 0.2, 3.15, 3.35, "plaster_white_aged")
    for uu in (gc - 5.6, gc + 5.6):                                          # flagpoles (merah putih)
        cylinder(F.g, uu, gd + 1.0, 0.14, 9.0, 0.05, 8, F.S("train_stainless"), xf=F.xf)
        F.quad((uu + 0.05, gd + 1.0, 8.2), (uu + 1.5, gd + 1.0, 8.15), (uu + 1.5, gd + 1.0, 8.7), (uu + 0.05, gd + 1.0, 8.8), (0, 1, 0), "flag_red", both=True)
        F.quad((uu + 0.05, gd + 1.0, 7.6), (uu + 1.5, gd + 1.0, 7.6), (uu + 1.5, gd + 1.0, 8.15), (uu + 0.05, gd + 1.0, 8.2), (0, 1, 0), "flag_white", both=True)
    hd0, hd1 = gd - 24.0, gd - 9.0                                           # Dutch office house
    F.bx(gc - 9.0, gc + 9.0, hd0, hd1, -0.6, 4.6, "plaster_white_aged")
    F.bx(gc - 9.1, gc + 9.1, hd1 - 0.1, hd1 + 0.05, -0.3, 0.5, "granite_dark")
    for k in range(-3, 4):
        if k == 0:
            continue
        uc = gc + k * 2.4
        F.window(uc - 0.55, uc + 0.55, 1.0, 3.5, "window_frame_dark_wood", cols=2, rows=2, d=hd1 + 0.06, t=0.05, key=f"KH{k}", sill="plaster_white_aged")
    F.bx(gc - 1.0, gc + 1.0, hd1 + 0.01, hd1 + 0.04, 0.14, 2.8, "window_frame_dark_wood")
    hip_roof(F, gc - 9.7, gc + 9.7, hd0 - 0.7, hd1 + 0.7, 4.6, 3.6, "tin_roof_brown")
    F.bx(gc - 3.2, gc + 3.2, hd1, hd1 + 3.0, 0.14, 0.5, "stone_trim")         # porch + its roof
    for uu in (gc - 2.9, gc - 1.2, gc + 1.2, gc + 2.9):
        F.bx(uu - 0.15, uu + 0.15, hd1 + 2.55, hd1 + 2.85, 0.5, 3.5, "plaster_white_aged")
    hip_roof(F, gc - 3.6, gc + 3.6, hd1 - 0.2, hd1 + 3.4, 3.5, 1.1, "tin_roof_brown")
    F.sign(gc, 3.25, 5.6, 0.48, "kai_name_board", d=hd1 + 3.41)
    if gc - 9.0 > 3.0:                                                       # colonial block on the left
        F.bx(0.5, gc - 9.0, gd - 30.0, gd - 13.0, -0.6, 10.5, "plaster_white_aged")
        for zf in (0.9, 4.5, 8.0):
            F.window(1.2, gc - 9.8, zf, zf + 1.9, "window_frame_white", cols=max(2, int((gc - 11) / 1.3)), d=gd - 13.0 + 0.06, t=0.05,
                     key=f"KC{zf:.0f}", sill="plaster_white_aged")
        hip_roof(F, 0.1, gc - 8.6, gd - 30.4, gd - 12.6, 10.5, 3.0, "tin_roof_brown")
    bu0 = gc + 11.0                                                          # low red / white office (right) with name board
    if bu0 < L - 10.0:
        F.bx(bu0, L - 8.0, gd - 10.0, gd - 2.0, -0.6, 3.4, "plaster_white_aged")
        F.bx(bu0 - 0.2, L - 7.8, gd - 2.0, gd - 1.2, 3.0, 3.4, "barrier_paint_red")
        F.sign((bu0 + L - 8.0) / 2, 2.6, min(6.0, L - 8.0 - bu0 - 0.4), 0.5, "kai_name_board", d=gd - 1.99)
    n, cx, cr = 10, L - 0.5, 6.0                                             # curved stone corner wall + stone balls
    for k in range(n):
        a0_, a1_ = math.pi / 2 * k / n, math.pi / 2 * (k + 1) / n
        p0 = (cx - cr * math.cos(a0_), -0.9 - cr * math.sin(a0_))
        p1 = (cx - cr * math.cos(a1_), -0.9 - cr * math.sin(a1_))
        F.quad((p0[0], p0[1], -0.3), (p1[0], p1[1], -0.3), (p1[0], p1[1], 1.1), (p0[0], p0[1], 1.1), (-0.5, 1, 0), "stone_batukali", both=True)
        F.quad((p0[0], p0[1], 1.1), (p1[0], p1[1], 1.1), (p1[0] + 0.3, p1[1] - 0.3, 1.1), (p0[0] + 0.3, p0[1] - 0.3, 1.1), (0, 0, 1), "stone_trim", both=True)
    for uu in (L - 8.0, L - 9.6):
        ellipsoid(F.g, F.xf((uu, -0.9, 0.5)), 0.38, 0.38, 6, 12, F.S("stone_blocks_light"))
    F.trees += [(F.xf((gc + 12.0, gd - 6.0, 0.14)), "shade_spreading", 17.0), (F.xf((L - 3.0, gd - 12.0, 0.14)), "shade_round", 19.0),
                (F.xf((2.5, gd - 5.0, 0.14)), "shade_round", 12.0)]
    return 10.5


def bni_front(F, s):
    """BNI Perintis Kemerdekaan front (user photos 59 / 60): raised lobby terrace clad in stone, steps under the red joglo
    canopy, planting beds with tropical plants and a gold chain fence, benches + granite planter cubes and royal palms on
    the sidewalk, globe lamps; corner plaza (red pavers, black steps between white planter walls, videotron on a pole);
    black batu-kali wall with a yellow pipe rail toward the Viaduk."""
    L, P = s["length"], s.get("plaza_depth", 12.0)

    def uw(xy):                                                              # world point -> u along this frontage
        return (xy[0] - F.A[0]) * F.U[0] + (xy[1] - F.A[1]) * F.U[1]
    jc = uw(s["joglo_xy"]) if s.get("joglo_xy") else s.get("joglo_u", L * 0.5)
    sw = s.get("steps_w", 7.0)
    if s.get("corner_xy"):
        c_ = s["corner_xy"]
        s = dict(s, corner={"u": sorted((uw(c_[0]), uw(c_[1]))), "screen_u": uw(c_[2]) if len(c_) > 2 else None})
    if s.get("stone_wall_xy"):
        s = dict(s, stone_wall=[sorted((uw(a_), uw(b_))) for a_, b_ in s["stone_wall_xy"]])
    hz, ns = 0.8, 5
    td = -P + 5.0                                                            # terrace front edge
    th_ = s.get("terrace_half", L)
    t0, t1 = s.get("terrace_u", [max(1.0, jc - th_), min(L - 1.0, jc + th_)])
    F.bx(0.0, L, -P - 0.5, 0.0, -0.5, 0.17, "stone_blocks_light")
    F.bx(t0, t1, -P - 0.5, td, 0.17, 0.17 + hz, "granite_dark")
    F.bx(t0, t1, -P - 0.5, td, 0.17 + hz, 0.19 + hz, "stone_blocks_light")
    for k in range(ns):                                                      # steps (lowest toward the street)
        zt = 0.17 + hz * (ns - k) / ns
        F.bx(jc - sw / 2, jc + sw / 2, td + k * 0.35, td + (k + 1) * 0.35, 0.17, zt, "granite_dark")
        F.bx(jc - sw / 2, jc + sw / 2, td + (k + 1) * 0.35 - 0.04, td + (k + 1) * 0.35, zt - 0.01, zt + 0.005, "stone_blocks_light")
    for a, b in ((t0, jc - sw / 2 - 0.3), (jc + sw / 2 + 0.3, t1)):
        if b - a < 1.0:
            continue
        F.bx(a, b, td, td + 0.4, 0.17, hz + 0.75, "stone_blocks_light")        # stone parapet
        F.bx(a, b, td + 0.4, td + 2.6, 0.17, 0.45, "soil_mulch")              # planting bed
        F.bx(a + 0.1, b - 0.1, td + 0.5, td + 1.3, 0.45, 0.95, "hedge_leaves")     # low clipped hedge in the bed
        F.bx(a, b, td + 2.6, td + 2.8, 0.17, 0.5, "granite_dark")
        u = a + 0.4
        while u < b - 0.3:                                                   # dense bed: two staggered rows
            for row_, dd_ in enumerate((td + 0.95, td + 1.95)):
                F.shrubs.append((F.xf((u + row_ * 0.3, dd_ + F.rnd.uniform(-0.15, 0.15), 0.45)), F.rnd.uniform(0.7, 1.0)))
            u += 0.6
        u = a + 0.2
        while u < b:                                                         # gold chain fence on short posts
            F.bx(u - 0.03, u + 0.03, td + 2.97, td + 3.03, 0.17, 0.7, "gold")
            if u + 2.0 < b:
                F.bx(u, u + 2.0, td + 2.99, td + 3.01, 0.55, 0.58, "gold")
            u += 2.0
    jd0, jd1 = td - 5.0, td - 0.2                                            # joglo canopy over the top of the steps
    for uu in (jc - 3.0, jc + 3.0):
        for dd in (jd0 + 0.4, jd1 - 0.4):
            F.bx(uu - 0.18, uu + 0.18, dd - 0.18, dd + 0.18, 0.19 + hz, hz + 3.6, "wood_slats")
            F.bx(uu - 0.3, uu + 0.3, dd - 0.3, dd + 0.3, 0.19 + hz, hz + 0.6, "stone_blocks_light")
    F.bx(jc - 3.3, jc + 3.3, jd0, jd1, hz + 3.6, hz + 3.9, "wood_slats")
    hip_roof(F, jc - 4.0, jc + 4.0, jd0 - 0.6, jd1 + 0.6, hz + 3.9, 1.3, "plaster_terracotta")
    F.bx(jc - 2.2, jc + 2.2, jd0 + 0.9, jd1 - 0.9, hz + 4.6, hz + 5.2, "wood_slats")
    hip_roof(F, jc - 2.6, jc + 2.6, jd0 + 0.5, jd1 - 0.5, hz + 5.2, 1.7, "plaster_terracotta")
    for uu in (jc - sw / 2 - 0.6, jc + sw / 2 + 0.6, t0 + 1.0, t1 - 1.0):    # globe lamps
        F.bx(uu - 0.05, uu + 0.05, td + 0.15, td + 0.25, hz + 0.75, hz + 1.7, "metal_dark")
        ellipsoid(F.g, F.xf((uu, td + 0.2, hz + 1.9)), 0.2, 0.2, 5, 10, F.S("spbu_led_white"))
    u, k = 1.5, 0                                                            # sidewalk: benches + planter cubes, palms
    while u < L - 2.6:
        if k % 2 == 0:
            F.bx(u, u + 2.4, 0.4, 1.0, 0.0, 0.42, "concrete_stained")
            F.bx(u + 0.05, u + 2.35, 0.42, 0.98, 0.42, 0.5, "cafe_wood_top")
        else:
            F.bx(u + 0.7, u + 1.7, 0.3, 1.1, 0.0, 0.8, "granite_dark")
            F.shrubs.append((F.xf((u + 1.2, 0.7, 0.8)), 0.6))
        u += 3.0
        k += 1
    u = 3.0
    while u < L - 1.0:
        F.trees.append((F.xf((u, 2.0, 0.0)), "palm", 15.0))
        u += 6.0
    cn = s.get("corner")                                                     # corner plaza toward the Viaduk
    if cn:
        ca, cb = cn["u"]
        F.bx(ca, cb, -P, 0.0, -0.5, 0.18, "plaster_terracotta")
        for k in range(ns):
            F.bx(ca + 2.2, cb - 2.2, -P + 1.0 + k * 0.35, -P + 1.0 + (k + 1) * 0.35, 0.18, 0.18 + hz * (ns - k) / ns, "granite_dark")
        for a, b in ((ca + 0.3, ca + 2.0), (cb - 2.0, cb - 0.3)):
            F.bx(a, b, -P + 0.5, -1.0, 0.18, 1.0, "plaster_white_aged")
            dd = -1.5
            while dd > -P + 1.0:
                F.shrubs.append((F.xf(((a + b) / 2, dd, 1.0)), 0.55))
                dd -= 1.1
        if cn.get("screen_u") is not None:
            su = cn["screen_u"]
            cylinder(F.g, su, -1.5, 0.18, 6.2, 0.22, 12, F.S("metal_box_grey"), xf=F.xf)
            F.bx(su - 2.6, su + 2.6, -1.7, -1.3, 6.2, 9.2, "metal_dark")
            F.sign(su, 7.7, 5.0, 2.8, "braga_mld_screen", d=-1.29)
    for (a, b) in s.get("stone_wall", []):                                   # black batu-kali wall + yellow pipe rail
        F.bx(a, b, -0.3, 0.3, -0.4, 1.0, "stone_batukali")
        u = a + 0.1
        while u < b:
            F.bx(u - 0.04, u + 0.04, -0.04, 0.04, 1.0, 2.0, "crossing_paint_yellow")
            u += 1.6
        F.bx(a, b, -0.05, 0.05, 1.92, 2.02, "crossing_paint_yellow")
    return hz + 7.0
