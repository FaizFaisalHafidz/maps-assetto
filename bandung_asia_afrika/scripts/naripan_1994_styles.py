"""
naripan_1994_styles.py: hero-detail buildings on Jl. Naripan around 1994 Coffee (x 540..645), user 2026-12-17:
"harus dibikin detail banget bangunan bangunannya" + reference renders (thick walls, steel bracket canopies, roster,
louvres, framed glass, lit interiors).

Positions: Street View 2024/2026 thumbnails (data/references/sv_1994e, 1024x576, hfov 90, cam 2.5 m). The pano
positions sit ~2.5 m south of the model road (kerbs in the renders vs the photos), so every measured point is
shifted +2.5 m north. Sizes ESTIMATED from the photos.

Same frame as braga_row_buildings.Fac: u along the facade (viewer's left = +u), d toward the street, z up.
Lots come from scripts/tools/naripan_1994_lots.py (lot2: d = 0 on the measured property / facade line,
s["walk_d"] = distance from that line to the back of the public walk at each end).
"""
import math

from braga_row_buildings import Fac, hip_roof, tri, louvre_window
from braga_geo import add, quad_facing, cylinder, photo_quad


# ------------------------------------------------------------------------------------------------ helpers
def sub(F, u0, d0):
    """Child frame sharing F's mesh / lists, origin moved to (u0, d0)."""
    A = F.xf((u0, d0, 0.0))[:2]
    C = Fac(A, F.N, F.gz, g=F.g, slots=F.slots, name=F.name, lit_pct=F.lit_pct)
    for k in ("shrubs", "trees", "letters", "lights", "int_lights", "street_req"):
        setattr(C, k, getattr(F, k))
    C.uplights_on = F.uplights_on
    if not hasattr(F, "grime_boxes"):
        F.grime_boxes = []
    C.grime_boxes = F.grime_boxes
    if not hasattr(F, "own"):
        F.own = []
    C.own = F.own
    return C


def own(F, tag, props=None):
    """Separate object in F's frame with its own mesh + slots (door leaves the CSP script swings, invisible walk
    floors). The build places each as <lot>_<tag> (walk floors: 1SIDEWALK_<lot>_<tag>, invisible)."""
    if not hasattr(F, "own"):
        F.own = []
    X = Fac(F.A, F.N, F.gz, name=F.name + tag, lit_pct=F.lit_pct)
    F.own.append((tag, X, props or {}))
    return X


def mart_door(F, uc, d, z0, z1, store, till):
    """Double glass swing door (two 0.9 m leaves, hinges on the outer jambs, opening inward) as own objects
    <lot>_DOOR0 / _DOOR1. scripts/lua/naripan_stores.lua swings them when the camera comes within ~2 m and plays the
    door chime + the cashier's greeting at `till` (u, d, z) (user 2026-12-17: walking camera into the shop)."""
    for k, (uh, uf) in enumerate(((uc - 0.9, uc), (uc + 0.9, uc))):
        X = own(F, f"DOOR{k}", {"door_hinge": list(F.xf((uh, d - 0.01, z0))), "door_free": list(F.xf((uf, d - 0.01, z0))),
                                "door_in": [-F.N[0], -F.N[1]], "door_store": store, "door_till": list(F.xf(till))})
        a, b = sorted((uh, uf))
        a, b = a + 0.005, b - 0.005
        X.bx(a + 0.05, b - 0.05, d - 0.025, d - 0.005, z0 + 0.15, z1 - 0.08, "glass_clear")
        for p_, q_, r_, t_ in ((a, a + 0.05, z0, z1), (b - 0.05, b, z0, z1), (a, b, z1 - 0.08, z1), (a, b, z0, z0 + 0.15)):
            X.bx(p_, q_, d - 0.04, d + 0.01, r_, t_, "aluminium_frame")
        ue = uf - 0.1 if uf > uh else uf + 0.1                                   # pull handles both faces
        for dd in (0.06, -0.09):
            X.bx(ue - 0.015, ue + 0.015, d + dd - 0.015, d + dd + 0.015, z0 + 0.8, z0 + 1.5, "metal_box_grey")
            for zz in (0.85, 1.45):
                X.bx(ue - 0.01, ue + 0.01, min(d, d + dd), max(d, d + dd) - 0.02, z0 + zz - 0.01, z0 + zz + 0.01, "metal_box_grey")
        X.sign((a + b) / 2, z0 + 1.15, 0.3, 0.1, "n94_door_sticker", d=d + 0.012)   # TARIK / DORONG sticker


MART_PAL = {   # per brand (user 2026-12-17: "interior dan aksen alfa dan indomaret harusnya beda warna"; Alfamart photo:
    # red gondolas, red shelf lips with yellow price tags, red upper walls, red + yellow band on the glass)
    "alfamart": {"frame": "sign_red", "lip": "sign_red", "tag": "paint_yellow", "cap": "sign_red", "head": "sign_red",
                 "wall": "sign_red", "band": "paint_yellow",
                 "glass": [("sign_red", 0.95, 1.2), ("paint_yellow", 1.2, 1.27)]},
    "indomaret": {"frame": "speaker_white", "lip": "sign_blue", "tag": "sign_board_yellow", "cap": "sign_blue",
                  "head": "sign_blue", "wall": "sign_blue", "band": "sign_red",
                  "glass": [("sign_blue", 0.95, 1.13), ("sign_red", 1.13, 1.19), ("sign_board_yellow", 1.19, 1.25)]},
}
LEVELS = (0.15, 0.5, 0.85, 1.2, 1.55)                                            # shelf tops above the floor


def shelf_side(G, u0, u1, d_back, z0, pal, depth=0.4, top=1.85):
    """One-sided shelving in frame G (products face +d, back panel at d_back): base, shelves with brand lips and
    yellow price tags, packs from the n94g_products atlas, header strip. Used for wall racks and gondola faces."""
    G.bx(u0, u1, d_back, d_back + depth, z0, z0 + 0.1, "metal_dark")
    G.bx(u0, u1, d_back, d_back + 0.03, z0, z0 + top, pal["frame"])
    for zz in LEVELS:
        G.bx(u0, u1, d_back, d_back + depth, z0 + zz - 0.025, z0 + zz, "metal_box_grey")
        G.bx(u0, u1, d_back + depth, d_back + depth + 0.012, z0 + zz - 0.06, z0 + zz, pal["lip"])
        u = u0 + 0.05
        while u < u1 - 0.12:                                                       # price tags
            G.bx(u, u + 0.05, d_back + depth + 0.012, d_back + depth + 0.016, z0 + zz - 0.055, z0 + zz - 0.02, pal["tag"])
            u += G.rnd.choice((0.25, 0.3, 0.4))
        u = u0 + 0.02
        while u < u1 - 0.1:
            w = G.rnd.choice((0.07, 0.09, 0.12, 0.15))
            G.product(u, min(u1 - 0.02, u + w - 0.008), d_back + depth - 0.02, d_back + 0.06, z0 + zz,
                      z0 + zz + G.rnd.uniform(0.15, 0.3) * (0.8 if zz > 1.5 else 1.0), 1, slot="n94g_products")
            u += w
    G.bx(u0, u1, d_back, d_back + 0.05, z0 + top, z0 + top + 0.22, pal["head"])
    for ue in (u0, u1 - 0.03):
        G.bx(ue, ue + 0.03, d_back, d_back + depth, z0, z0 + top, pal["frame"])


def turned(F, u, d, inward):
    """Frame on a side wall of F's room: origin at (u, d), +d = into the room along +U (inward=1) or -U (-1)."""
    N = (F.U[0] * inward, F.U[1] * inward)
    C = Fac(F.xf((u, d, 0.0))[:2], N, F.gz, g=F.g, slots=F.slots, name=F.name + f"W{inward}", lit_pct=F.lit_pct)
    return C


def chiller(F, a, d_back, z0, slot, pal, doors=2):
    """Upright glass-door cooler (2 doors): lit contents photo, frames, handles, side LEDs, brand light-box top."""
    w = 0.8
    b = a + doors * w
    F.bx(a, b, d_back, d_back + 0.75, z0, z0 + 0.12, "metal_dark")
    F.bx(a, b, d_back, d_back + 0.75, z0 + 2.05, z0 + 2.15, "metal_box_grey")
    F.bx(a - 0.02, b + 0.02, d_back + 0.45, d_back + 0.78, z0 + 2.15, z0 + 2.45, pal["head"])     # light box
    F.bx(a + 0.1, b - 0.1, d_back + 0.78, d_back + 0.785, z0 + 2.2, z0 + 2.4, "spbu_led_white")
    for k in range(doors + 1):
        uu = a + k * w
        F.bx(uu - 0.025, uu + 0.025, d_back, d_back + 0.75, z0, z0 + 2.15, "metal_box_grey")
    for k in range(doors):
        ua = a + k * w
        F.sign(ua + w / 2, z0 + 1.08, w - 0.06, 1.9, slot, d=d_back + 0.45)
        F.bx(ua + 0.03, ua + w - 0.03, d_back + 0.72, d_back + 0.74, z0 + 0.12, z0 + 2.05, "glass_clear")
        F.bx(ua + w - 0.1, ua + w - 0.08, d_back + 0.74, d_back + 0.79, z0 + 0.8, z0 + 1.6, "aluminium_frame")
        F.bx(ua + 0.05, ua + 0.08, d_back + 0.62, d_back + 0.68, z0 + 0.15, z0 + 2.0, "spbu_led_white")
    return b


def ice_chest(F, a, d0, d1, z0, c):
    """Open-top ice-cream chest with a sliding glass lid; contents = n94g_icecream (top view)."""
    b = a + 1.25
    for p_, q_, r_, t_ in ((a, b, d0, d0 + 0.06), (a, b, d1 - 0.06, d1), (a, a + 0.06, d0, d1), (b - 0.06, b, d0, d1)):
        F.bx(p_, q_, r_, t_, z0, z0 + 0.82, "paint_white_iron")
    F.bx(a, b, d0, d1, z0, z0 + 0.66, "paint_white_iron")
    F.bx(a + 0.1, b - 0.1, d0 - 0.01, d0, z0 + 0.2, z0 + 0.7, c)
    F.bx(a, b, d0 - 0.01, d1 + 0.01, z0, z0 + 0.08, "metal_dark")
    F.bx(a + 0.05, b - 0.05, d0 + 0.05, d1 - 0.05, z0 + 0.84, z0 + 0.86, "glass_clear")
    for su in (a, b - 0.04):
        F.bx(su, su + 0.04, d0, d1, z0 + 0.82, z0 + 0.88, "aluminium_frame")
    photo_quad(F.g, F.xf(((a + b) / 2, (d0 + d1) / 2, z0 + 0.76)), (-F.U[0], -F.U[1], 0.0), (-F.N[0], -F.N[1], 0.0),
               b - a - 0.12, d1 - d0 - 0.12, F.S("n94g_icecream"))
    return b


def n94_mart(F, o0, o1, back, top, brand, z0, ud):
    """Walk-in minimarket behind the glass front (glass at d = -0.3, door centred at ud on the +u side), after the
    user's Alfamart photo (2026-12-17): white ceramic floor, T-bar ceiling + LED panels, brand-coloured gondolas and
    full wall racks (red + yellow tags at Alfamart, white / blue at Indomaret), coloured upper walls with promo boxes,
    3 drinks coolers + 1 frozen-food (nugget / sosis) cooler on the back wall, 2 ice-cream chests behind the glass,
    glossy till with POS, candy racks, a whole wall of small cigarette packs (real brands) behind the cashier,
    split ACs, CCTV, mirror, baskets, staff door, coloured band on the glass. Textures n94g_* (Gemini)."""
    pal = MART_PAL[brand]
    # ---- shell
    F.bx(o0, o1, -back, -0.3, z0 - 0.04, z0, "wall_tiles_white")
    for k in range(1, int((back - 0.3) / 0.6)):
        F.bx(o0, o1, -0.3 - 0.6 * k - 0.004, -0.3 - 0.6 * k + 0.004, z0, z0 + 0.002, "granite_dark")
    F.bx(o0, o1, -back, -back + 0.1, z0, top, "plaster_white_aged")
    for uw in (o0 - 0.1, o1):
        F.bx(uw, uw + 0.1, -back, -0.3, z0, top, "plaster_white_aged")
    F.bx(o0, o1, -back, -0.3, top - 0.05, top, "plaster_white_aged")
    for k in range(1, int((back - 0.3) / 0.6)):
        d_ = -0.3 - 0.6 * k
        F.bx(o0, o1, d_ - 0.012, d_ + 0.012, top - 0.07, top - 0.05, "aluminium_frame")
    u = o0 + 0.6
    while u < o1 - 0.1:
        F.bx(u - 0.012, u + 0.012, -back, -0.3, top - 0.07, top - 0.05, "aluminium_frame")
        u += 0.6
    for d_ in [-1.5 - 2.4 * k for k in range(int((back - 1.5) / 2.4) + 1)]:
        u = o0 + 1.2
        while u < o1 - 0.6:
            F.bx(u - 0.29, u + 0.29, d_ - 0.29, d_ + 0.29, top - 0.075, top - 0.065, "spbu_led_white")
            F.int_lights.append(F.xf((u, d_, top - 0.3)))
            u += 2.4
    # coloured upper walls (above the racks) with promo light boxes
    zw = z0 + 2.15
    F.bx(o0, o1, -back + 0.1, -back + 0.12, zw + 0.35, top - 0.1, pal["wall"])
    for uw in (o0, o1 - 0.02):
        F.bx(uw, uw + 0.02, -back, -1.0, zw, top - 0.1, pal["wall"])
    for dc in (-2.6, -5.4):                                                       # promo boxes on the side walls
        if dc > -back + 1.5:
            W = turned(F, o0 + 0.03, dc, 1)
            W.bx(-0.55, 0.55, 0.0, 0.08, zw + 0.08, zw + 0.58, "speaker_white")
            W.sign(0.0, zw + 0.33, 1.0, 0.44, "n94g_promo_hemat", d=0.085)
    F.bx(o0, o1, -back + 0.1, -back + 0.12, z0, z0 + 0.1, "granite_dark")
    # ---- back wall: frozen food + 3 drinks coolers, wall rack for the rest
    a = o0 + 0.5
    n = max(4, int((o1 - 0.45 - a) // 0.83))                                        # doors that fit on the back wall
    fz = 2 if n >= 8 else 1                                                       # nugget / sosis freezer
    per = [(n - fz) // 3 + (k < (n - fz) % 3) for k in range(3)]                  # 3 drinks coolers
    for slot, nd in [("n94g_drinks", k) for k in per if k] + [("n94g_frozen", fz)]:
        a = chiller(F, a, -back + 0.1, z0, slot, pal, doors=min(nd, 3)) + 0.06
    if o1 - 0.45 - a > 0.8:
        shelf_side(F, a, o1 - 0.45, -back + 0.1, z0, pal)
    # ---- side-wall racks (full height, products into the room)
    dl0, dl1 = -1.6, -back + 0.95                                                  # o0 wall: behind the ice chests
    W = turned(F, o0, dl0, 1)                                                      # u_W runs toward -d
    shelf_side(W, 0.0, dl0 - dl1, 0.0, z0, pal)
    dr0, dr1 = -back + 0.95, -3.7                                                  # o1 wall: behind the till zone
    W = turned(F, o1, dr0, -1)                                                     # u_W runs toward +d
    shelf_side(W, 0.0, dr1 - dr0, 0.0, z0, pal)
    # ---- till: glossy counter, POS, candy racks, cigarette wall, cashier
    ca, cb = ud - 2.9, ud - 1.1
    F.bx(ca, cb, -2.5, -1.95, z0, z0 + 0.95, "plaster_white_aged")
    F.bx(ca, cb, -1.96, -1.93, z0 + 0.08, z0 + 0.9, pal["cap"])
    F.bx(ca, cb, -1.97, -1.92, z0, z0 + 0.08, "granite_dark")
    F.bx(ca - 0.05, cb + 0.05, -2.58, -1.86, z0 + 0.95, z0 + 1.0, "granite_dark")
    for uc in (ud - 1.6, ud - 2.45):
        F.bx(uc - 0.04, uc + 0.04, -2.32, -2.26, z0 + 1.0, z0 + 1.25, "metal_dark")
        F.bx(uc - 0.2, uc + 0.2, -2.33, -2.29, z0 + 1.22, z0 + 1.52, "metal_dark")
        F.bx(uc - 0.18, uc + 0.18, -2.35, -2.33, z0 + 1.24, z0 + 1.5, "glass_curtain_blue")
        F.bx(uc - 0.12, uc + 0.12, -2.29, -2.27, z0 + 1.3, z0 + 1.44, "metal_dark")
        F.bx(uc - 0.1, uc + 0.1, -2.27, -2.265, z0 + 1.32, z0 + 1.42, "led_display_amber")
        F.bx(uc - 0.22, uc + 0.22, -2.55, -2.4, z0 + 1.0, z0 + 1.02, "metal_dark")
        F.bx(uc - 0.22, uc + 0.22, -2.56, -2.1, z0 + 0.78, z0 + 0.92, "metal_dark")
        F.bx(uc + 0.25, uc + 0.33, -2.2, -2.12, z0 + 1.0, z0 + 1.12, "metal_dark")
        F.bx(uc + 0.26, uc + 0.32, -2.19, -2.13, z0 + 1.12, z0 + 1.15, "barrier_paint_red")
        F.bx(uc - 0.36, uc - 0.27, -2.15, -2.0, z0 + 1.0, z0 + 1.05, "metal_box_grey")
        F.bx(uc + 0.4, uc + 0.55, -2.5, -2.36, z0 + 1.0, z0 + 1.1, "speaker_white")
    F.bx(ca + 0.05, ca + 0.95, -1.98, -1.94, z0 + 1.0, z0 + 1.42, pal["frame"])      # candy rack on the counter
    F.sign(ca + 0.5, z0 + 1.21, 0.86, 0.4, "n94g_candy", d=-1.935)
    for k in range(2):                                                            # impulse racks in front of the till
        u0_ = ca + 0.15 + k * 0.85
        F.bx(u0_, u0_ + 0.75, -1.9, -1.55, z0, z0 + 0.06, pal["frame"])
        F.bx(u0_, u0_ + 0.75, -1.9, -1.88, z0, z0 + 1.0, pal["frame"])
        for ue in (u0_, u0_ + 0.72):
            F.bx(ue, ue + 0.03, -1.9, -1.55, z0, z0 + 1.0, pal["frame"])
        F.sign(u0_ + 0.375, z0 + 0.5, 0.7, 0.86, "n94g_candy", d=-1.87)
        F.bx(u0_, u0_ + 0.75, -1.57, -1.55, z0 + 0.94, z0 + 1.0, pal["tag"])            # price strip
    # cigarette wall behind the cashier: small packs (3 x 4 tiles of the rack photo), shelf lips, red / blue top panel
    F.bx(ca - 0.1, cb + 0.1, -3.5, -3.38, z0, top, "plaster_white_aged")
    F.bx(ca, cb, -3.38, -3.32, z0 + 0.9, z0 + 2.4, pal["frame"])
    tw = (cb - ca) / 3
    for r in range(4):
        zc = z0 + 1.1 + r * 0.36
        for c_ in range(3):
            F.sign(ca + tw * (c_ + 0.5), zc, tw - 0.01, 0.34, "n94g_cigarettes", d=-3.315)
        F.bx(ca, cb, -3.32, -3.2, zc - 0.19, zc - 0.17, "glass_clear")                 # acrylic shelf
        F.bx(ca, cb, -3.2, -3.19, zc - 0.21, zc - 0.16, pal["lip"])
    F.bx(ca, cb, -3.38, -3.3, z0 + 2.4, top - 0.1, pal["wall"])
    F.sign((ca + cb) / 2, z0 + 2.75, 1.2, 0.5, "n94g_promo_hemat", d=-3.295)
    F.bx(ca, cb, -3.38, -3.0, z0, z0 + 0.85, "plaster_white_aged")                 # back counter
    F.bx(ca, cb, -3.0, -2.98, z0 + 0.1, z0 + 0.8, pal["cap"])
    cashier(F, ud - 1.6, -2.95, z0, f"n94g_cashier_{brand}")
    # ---- two ice-cream chests behind the glass
    b = ice_chest(F, o0 + 0.25, -1.35, -0.6, z0, pal["cap"])
    ice_chest(F, b + 0.12, -1.35, -0.6, z0, pal["cap"])
    # ---- gondolas (double-sided, parallel to the glass)
    gu0 = o0 + 1.35
    for dc in [d_ for d_ in (-4.9, -6.9, -8.9) if d_ > -back + 1.9]:                 # rows start behind the till partition
        u0g, u1g = gu0, o1 - 1.35
        shelf_side(F, u0g, u1g, dc, z0, pal, depth=0.42)                           # front face (+d)
        R = Fac(F.xf((u1g, dc, 0.0))[:2], (-F.N[0], -F.N[1]), F.gz, g=F.g, slots=F.slots, name=F.name + f"G{dc}", lit_pct=F.lit_pct)
        shelf_side(R, 0.0, u1g - u0g, 0.0, z0, pal, depth=0.42)                     # back face (-d)
        uc = (u0g + u1g) / 2
        F.bx(uc - 0.01, uc + 0.01, dc - 0.01, dc + 0.01, top - 0.5, top, "metal_dark")
        F.bx(uc - 0.45, uc + 0.45, dc - 0.02, dc + 0.02, top - 0.78, top - 0.5, pal["head"])
    # ---- split ACs (o1 wall, above the racks), CCTV, mirror, posters, baskets, staff door
    for dA in (-4.6, -7.4):
        if dA < -back + 1.0:
            continue
        F.bx(o1 - 0.24, o1 - 0.02, dA - 0.45, dA + 0.45, top - 0.6, top - 0.3, "paint_white_iron")
        F.bx(o1 - 0.245, o1 - 0.235, dA - 0.4, dA + 0.4, top - 0.58, top - 0.54, "metal_dark")
        F.bx(o1 - 0.245, o1 - 0.24, dA + 0.3, dA + 0.36, top - 0.4, top - 0.38, "spbu_led_white")
        F.bx(o1 - 0.08, o1 - 0.02, dA + 0.38, dA + 0.44, top - 0.3, top, "paint_white_iron")
    P = F.xf((o1 - 0.6, -1.0, top - 0.12))
    cylinder(F.g, P[0], P[1], P[2], P[2] + 0.12, 0.08, 8, F.S("metal_dark"))
    for uc in (o0 + 2.2, ca - 1.0):
        F.bx(uc - 0.01, uc + 0.01, -1.2, -1.18, top - 0.5, top, "metal_dark")
        F.sign(uc, top - 0.85, 0.5, 0.7, "n94g_promo_hemat", d=-1.18)
    for k in range(5):
        F.bx(o1 - 0.45, o1 - 0.1, -1.7, -1.4, z0 + k * 0.05, z0 + 0.22 + k * 0.05, pal["cap"])


def mart_glass_band(F, spans, z0, brand):
    """Coloured stripe band on the shop glass (Alfamart red + yellow, Indomaret blue / red / yellow)."""
    for u0, u1 in spans:
        for slot, za, zb in MART_PAL[brand]["glass"]:
            F.bx(u0, u1, -0.275, -0.268, z0 + za, z0 + zb, slot)


def walk_floor(F, u0, u1, d_back, d_front, z):
    """Invisible physics floor (1SIDEWALK) over a raised shop floor + terrace, with a ramp over the entrance steps
    down to the apron: a walking camera keeps eye height inside instead of sinking to the ground."""
    X = own(F, "WALK", {"walk": True})
    X.quad((u0, d_back, z), (u1, d_back, z), (u1, d_front, z), (u0, d_front, z), (0, 0, 1), "COLLISION_PLACEHOLDER")
    X.quad((u0, d_front, z), (u1, d_front, z), (u1, d_front + 0.7, 0.02), (u0, d_front + 0.7, 0.02), (0, 0, 1), "COLLISION_PLACEHOLDER")


def cashier(F, u, d, z0, slot):
    """Cashier photo cut-out (alpha) standing behind the till, facing the door; only when its texture exists."""
    import os
    if os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures", slot + "_albedo.png")):
        F.sign(u, z0 + 0.83, 0.57, 1.66, slot, d=d)


def beam(F, p, q, w, h, slot):
    """Square beam from p to q (u, d, z), w wide (horizontal), h tall: brackets, struts, rafters, trusses."""
    P, Q = F.xf(p), F.xf(q)
    ax = [Q[i] - P[i] for i in range(3)]
    L = math.sqrt(sum(a * a for a in ax)) or 1e-6
    ax = [a / L for a in ax]
    up = (0.0, 0.0, 1.0) if abs(ax[2]) < 0.95 else (F.U[0], F.U[1], 0.0)
    s = [ax[1] * up[2] - ax[2] * up[1], ax[2] * up[0] - ax[0] * up[2], ax[0] * up[1] - ax[1] * up[0]]
    ls = math.sqrt(sum(a * a for a in s))
    s = [a / ls for a in s]
    t = [s[1] * ax[2] - s[2] * ax[1], s[2] * ax[0] - s[0] * ax[2], s[0] * ax[1] - s[1] * ax[0]]

    def c(B, a, b):
        return tuple(B[i] + s[i] * a * w / 2 + t[i] * b * h / 2 for i in range(3))
    k = F.S(slot)
    for (a0, b0), (a1, b1), nrm in (((-1, -1), (1, -1), [-x for x in t]), ((1, -1), (1, 1), s),
                                    ((1, 1), (-1, 1), t), ((-1, 1), (-1, -1), [-x for x in s])):
        quad_facing(F.g, c(P, a0, b0), c(Q, a0, b0), c(Q, a1, b1), c(P, a1, b1), nrm, k)
    for B, sg in ((P, -1), (Q, 1)):
        quad_facing(F.g, c(B, -1, -1), c(B, 1, -1), c(B, 1, 1), c(B, -1, 1), [sg * x for x in ax], k)


def plinth(F, u0, u1, h=0.6, out=0.07, slot="concrete_stained"):
    F.bx(u0, u1, -0.05, out, -0.4, h, slot)


def cornice(F, u0, u1, z, out=0.28, h=0.4, slot="plaster_white_aged"):
    """Parapet cap / drip moulding: two stepped bands."""
    F.bx(u0 - out, u1 + out, -0.3, out, z, z + h * 0.55, slot)
    F.bx(u0 - out * 0.5, u1 + out * 0.5, -0.3, out * 0.5, z + h * 0.55, z + h, slot)


def bracket_canopy(F, u0, u1, z, depth, slot="concrete", step=2.6, steel="cafe_steel_black", fascia="plaster_white_aged"):
    """Flat cantilever canopy with angled steel brackets (reference: IMX HUB render)."""
    F.bx(u0, u1, 0.0, depth, z, z + 0.14, slot)
    F.bx(u0, u1, depth - 0.06, depth, z - 0.12, z + 0.2, fascia)               # fascia lip
    F.bx(u0, u1, depth - 0.14, depth - 0.06, z + 0.14, z + 0.2, "metal_dark")   # gutter
    n = max(1, round((u1 - u0) / step))
    for k in range(n + 1):
        u = u0 + 0.15 + (u1 - u0 - 0.3) * k / n
        beam(F, (u, 0.0, z - 0.85), (u, depth * 0.8, z - 0.02), 0.07, 0.09, steel)      # strut
        beam(F, (u, 0.0, z - 0.04), (u, depth - 0.08, z - 0.04), 0.07, 0.08, steel)    # top arm
        F.bx(u - 0.09, u + 0.09, -0.02, 0.02, z - 0.95, z + 0.02, steel)               # wall plate


def picket_fence(F, u0, u1, h=1.45, d=0.0, slot="cafe_steel_black", step=0.11, post=2.4, post_slot=None):
    F.bx(u0, u1, d - 0.12, d + 0.12, -0.3, 0.18, "concrete_stained")                # kerb plinth
    for zz in (0.35, h - 0.25):
        F.bx(u0, u1, d - 0.03, d + 0.01, zz, zz + 0.06, slot)
    u = u0 + 0.05
    while u < u1:
        F.bx(u - 0.025, u + 0.025, d - 0.015, d + 0.015, 0.18, h - (0.06 if int((u - u0) / step) % 2 else 0.0), slot)
        u += step
    u = u0
    while u <= u1 + 1e-6:
        F.bx(u - 0.06, u + 0.06, d - 0.06, d + 0.06, 0.0, h + 0.05, post_slot or slot)
        u += post


def bar_fence(F, u0, u1, h=1.5, d=0.0, wall=0.45, slot="steel_painted_grey", post=2.2, post_slot="plaster_white_aged"):
    """Low plastered wall + vertical steel bars, square plastered posts with caps."""
    F.bx(u0, u1, d - 0.1, d + 0.1, -0.3, wall, post_slot)
    F.bx(u0, u1, d - 0.12, d + 0.12, wall, wall + 0.05, post_slot)
    F.railing(u0 + 0.15, u1 - 0.15, wall + 0.05, h - wall - 0.05, d, slot, 0.14)
    u = u0
    while u <= u1 + 1e-6:
        F.bx(u - 0.16, u + 0.16, d - 0.16, d + 0.16, -0.3, h + 0.1, post_slot)
        F.bx(u - 0.2, u + 0.2, d - 0.2, d + 0.2, h + 0.1, h + 0.18, post_slot)
        u += post


def apron(F, s, u0, u1, d0=0.0, slot="driveway_pavers", z=0.0):
    """Paved front area from d0 out to the back of the public walk (s['walk_d'] at u = 0 / u = L)."""
    L = s["length"]
    wa, wb = s.get("walk_d", [0.0, 0.0])
    w = lambda u: wa + (wb - wa) * u / L + 0.15
    if w(u0) <= d0 and w(u1) <= d0:
        return
    F.quad((u0, d0, z), (u1, d0, z), (u1, max(d0, w(u1)), z), (u0, max(d0, w(u0)), z), (0, 0, 1), slot)
    F.quad((u0, max(d0, w(u0)), z), (u1, max(d0, w(u1)), z), (u1, max(d0, w(u1)), z - 0.4),
           (u0, max(d0, w(u0)), z - 0.4), (0, 1, 0), slot)
    if min(w(u0), w(u1)) - d0 > 1.4:
        drain_covers(F, u0, u1, w)


def mass(F, u0, u1, dback, dfront, z0, z1, slot, cuts=(), art=True):
    """Building mass with hollow shop pockets cuts = [(cu0, cu1, cz0, cz1)] (sorted along u) reaching CUT_D back from
    dfront, so the glass shows the interior() instead of the mass face. art: articulate() the front (no plain boxes:
    user 2026-12-17 'jangan hanya kotak kotak aja')."""
    if art and z0 <= 0.0:
        articulate(F, u0, u1, dback, dfront + 0.3, z1, slot, cuts)
    ring = [F.xf((u, d, 0.0))[:2] for u, d in ((u0, dfront), (u1, dfront), (u1, dback), (u0, dback))]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring = ring[::-1]
    if not hasattr(F, "grime_boxes"):
        F.grime_boxes = []
    if z0 <= 0.0:
        F.grime_boxes.append((ring, z1))                                  # build_braga_crossing adds weathering decals
    if not cuts:
        F.bx(u0, u1, dback, dfront, z0, z1, slot)
        return
    df = dfront - CUT_D
    F.bx(u0, u1, dback, df, z0, z1, slot)
    u = u0
    for cu0, cu1, cz0, cz1 in cuts:
        if cu0 > u:
            F.bx(u, cu0, df, dfront, z0, z1, slot)
        F.bx(cu0, cu1, df, dfront, z0, cz0, slot)
        F.bx(cu0, cu1, df, dfront, cz1, z1, slot)
        u = cu1
    if u < u1:
        F.bx(u, u1, df, dfront, z0, z1, slot)


CUT_D = 11.5


# ------------------------------------------------------------------------------------------------ articulation (no plain boxes)
def articulate(F, u0, u1, dback, df, H, slot, cuts=()):
    """Corner pilasters wrapping both corners (base, shaft, stepped capital), a moulded plinth broken by the openings,
    a two-step string course over the shop floor, ring-beam coping with a drip at the top, a downpipe + shoe on one
    corner and roof clutter (toren on a steel stand, vent stack) on tall blocks."""
    pw, po = 0.34, 0.12
    for a, b in ((u0 - 0.04, u0 + pw), (u1 - pw, u1 + 0.04)):
        F.bx(a, b, max(dback, df - 1.2), df + po, -0.4, H - 0.3, slot)                   # shaft (wraps the corner)
        F.bx(a - 0.05, b + 0.05, df - 0.05, df + po + 0.05, -0.4, 0.55, "plaster_grey")     # base
        F.bx(a - 0.04, b + 0.04, df - 0.04, df + po + 0.04, H - 0.55, H - 0.42, slot)       # capital, 2 steps
        F.bx(a - 0.08, b + 0.08, df - 0.08, df + po + 0.08, H - 0.42, H - 0.3, slot)
    us, last = [], u0 + pw                                                          # plinth between the openings
    for cu0, cu1, cz0, cz1 in sorted(cuts):
        if cz0 < 0.3:
            if cu0 - 0.05 > last:
                us.append((last, cu0 - 0.05))
            last = max(last, cu1 + 0.05)
    if u1 - pw > last:
        us.append((last, u1 - pw))
    for a, b in us:
        F.bx(a, b, df - 0.05, df + 0.06, -0.4, 0.5, "plaster_grey")
        F.bx(a, b, df - 0.05, df + 0.09, 0.5, 0.56, "plaster_grey")                        # plinth cap
    zc = max([c[3] for c in cuts] + [3.3]) + 0.08                                   # string course over the shop floor
    if H - zc > 2.4:
        F.bx(u0 + pw, u1 - pw, df - 0.05, df + 0.1, zc, zc + 0.14, slot)
        F.bx(u0 + pw, u1 - pw, df - 0.05, df + 0.15, zc + 0.14, zc + 0.2, slot)
    F.bx(u0 - 0.12, u1 + 0.12, dback - 0.12, df + 0.16, H - 0.18, H, slot)          # ring beam / coping
    F.bx(u0 - 0.16, u1 + 0.16, df + 0.12, df + 0.2, H - 0.24, H - 0.18, slot)         # drip
    downpipe(F, u1 - pw - 0.12, H - 0.2, d=df + 0.08)
    F.bx(u1 - pw - 0.32, u1 - pw + 0.08, df + 0.02, df + 0.42, -0.02, 0.06, "concrete_stained")   # splash block
    if H >= 6.0:                                                                    # roof clutter
        tu, td = u0 + 1.4, dback + 2.2
        for a in (-0.45, 0.45):
            for b in (-0.45, 0.45):
                F.bx(tu + a - 0.03, tu + a + 0.03, td + b - 0.03, td + b + 0.03, H, H + 1.3, "metal_dark")
        F.bx(tu - 0.6, tu + 0.6, td - 0.6, td + 0.6, H + 1.3, H + 1.38, "metal_dark")
        P = F.xf((tu, td, H + 1.38))
        cylinder(F.g, P[0], P[1], P[2], P[2] + 1.1, 0.55, mat=F.S("paint_orange"))         # toren
        cylinder(F.g, P[0], P[1], P[2] + 1.1, P[2] + 1.22, 0.2, mat=F.S("paint_orange"))
        Q = F.xf((u1 - 1.2, dback + 1.0, H))
        cylinder(F.g, Q[0], Q[1], Q[2], Q[2] + 1.2, 0.05, mat=F.S("steel_painted_grey"))   # vent stack
        cylinder(F.g, Q[0], Q[1], Q[2] + 1.2, Q[2] + 1.3, 0.1, mat=F.S("steel_painted_grey"))


def roof(F, u0, u1, d0, d1, z, h, slot, ov=0.7):
    """hip_roof + front eave detail: painted fascia (listplang), half-round gutter with end caps, exposed rafter tails,
    two downpipes with swan-neck elbows to the wall."""
    hip_roof(F, u0, u1, d0, d1, z, h, slot)
    F.bx(u0, u1, d1 - 0.03, d1 + 0.03, z - 0.3, z + 0.02, "plaster_white_aged")         # listplang
    F.bx(u0, u1, d1 + 0.03, d1 + 0.17, z - 0.3, z - 0.27, "steel_painted_grey")           # gutter: bottom, lip, back
    F.bx(u0, u1, d1 + 0.15, d1 + 0.18, z - 0.3, z - 0.12, "steel_painted_grey")
    for u in (u0, u1 - 0.02):
        F.bx(u, u + 0.02, d1 + 0.03, d1 + 0.18, z - 0.3, z - 0.12, "steel_painted_grey")
    k, u = 0, u0 + 0.3
    while u < u1 - 0.3:                                                                # rafter tails under the overhang
        F.bx(u - 0.03, u + 0.03, d1 - ov, d1 - 0.04, z - 0.2, z - 0.06, "wood_slats")
        u += 0.6
    for u in (u0 + ov + 0.3, u1 - ov - 0.3):
        beam(F, (u, d1 + 0.1, z - 0.3), (u, d1 - ov + 0.12, z - 0.7), 0.08, 0.08, "steel_painted_grey")
        F.bx(u - 0.045, u + 0.045, d1 - ov + 0.06, d1 - ov + 0.16, 0.0, z - 0.68, "steel_painted_grey")


def steps(F, u0, u1, d0, z_top, run=0.3):
    """Entrance stair from a raised floor (top at z_top, edge at d0) down to the apron: treads with a nosing."""
    n = max(1, round(z_top / 0.17))
    rise = z_top / n
    for k in range(n):
        zt = z_top - k * rise
        F.bx(u0, u1, d0, d0 + (k + 1) * run, -0.3, zt - rise, "concrete")
        F.bx(u0, u1, d0 + k * run, d0 + (k + 1) * run + 0.02, zt - rise, zt, "granite_dark")
        F.bx(u0, u1, d0 + (k + 1) * run - 0.03, d0 + (k + 1) * run + 0.02, zt - 0.03, zt, "metal_dark")   # nosing strip


def drain_covers(F, u0, u1, d_fn):
    """Covered roadside drain (selokan) along the walk edge: precast slabs with joints, a steel grate every fourth,
    raised concrete lips. d_fn(u) = outer edge of the apron."""
    u, k = u0, 0
    while u < u1 - 0.2:
        b = min(u + 0.98, u1)
        dd = d_fn((u + b) / 2)
        F.bx(u, b, dd - 0.62, dd - 0.02, -0.2, 0.05, "steel_grating" if k % 4 == 3 else "concrete_stained")
        if k % 4 == 3:
            F.bx(u, b, dd - 0.6, dd - 0.04, -0.55, -0.5, "cafe_interior_dark")          # dark water under the grate
        u += 1.0
        k += 1
    F.bx(u0, u1, d_fn(u0) - 0.74, d_fn(u0) - 0.62, -0.3, 0.08, "concrete")


def banner(F, uc, zc, w, h, slot, d, tie=0.35, posts=False):
    """Vinyl banner (spanduk): print on a quad, rope ties from the four corner grommets out to nails / posts,
    optional bamboo posts at both ends (warung style)."""
    F.sign(uc, zc, w, h, slot, d=d)
    for su in (-1, 1):
        ue = uc + su * w / 2
        for sz in (-1, 1):
            ze = zc + sz * h / 2
            beam(F, (ue, d - 0.005, ze), (ue + su * tie, d - 0.02, ze + sz * 0.08), 0.012, 0.012, "metal_dark")
        if posts:
            F.bx(ue + su * tie - 0.045, ue + su * tie + 0.045, d - 0.07, d + 0.02, -0.3, zc + h / 2 + 0.3, "wood_slats")


def plang(F, uc, z0, w, h, slot, d, pole_h=None, poles=2):
    """Sign board on rusty square poles: printed face, steel angle frame on the back, cross brace."""
    pz = pole_h or z0 + h
    F.bx(uc - w / 2, uc + w / 2, d - 0.04, d, z0, z0 + h, "metal_box_grey")
    F.sign(uc, z0 + h / 2, w, h, slot, d=d + 0.003)
    for a, b, c, e in ((uc - w / 2, uc + w / 2, z0, z0 + 0.04), (uc - w / 2, uc + w / 2, z0 + h - 0.04, z0 + h),
                       (uc - w / 2, uc - w / 2 + 0.04, z0, z0 + h), (uc + w / 2 - 0.04, uc + w / 2, z0, z0 + h)):
        F.bx(a, b, d - 0.07, d - 0.04, c, e, "utility_rust_heavy")
    us = [uc] if poles == 1 else [uc - w * 0.35, uc + w * 0.35]
    for u in us:
        F.bx(u - 0.04, u + 0.04, d - 0.15, d - 0.07, -0.3, pz, "utility_rust_heavy")
    if poles == 2:
        beam(F, (us[0], d - 0.11, z0 + 0.1), (us[1], d - 0.11, z0 + h - 0.1), 0.03, 0.03, "utility_rust_heavy")



def interior(F, u0, u1, d_glass, depth, z0, z1, wall="cafe_interior_wall", floor="floor_tiles_cream", lamps=2):
    """Lit room behind glass: floor, back + side walls, ceiling, tube lamps (CSP points in F.int_lights)."""
    db = d_glass - depth
    F.bx(u0, u1, db, d_glass, z0 - 0.05, z0, floor)
    F.quad((u0, db, z0), (u1, db, z0), (u1, db, z1), (u0, db, z1), (0, 1, 0), wall)
    F.quad((u0, db, z0), (u0, d_glass, z0), (u0, d_glass, z1), (u0, db, z1), (1, 0, 0), wall)
    F.quad((u1, db, z0), (u1, d_glass, z0), (u1, d_glass, z1), (u1, db, z1), (-1, 0, 0), wall)
    F.quad((u0, db, z1), (u1, db, z1), (u1, d_glass, z1), (u0, d_glass, z1), (0, 0, -1), "plaster_white_aged")
    for k in range(lamps):
        uc = u0 + (u1 - u0) * (k + 0.5) / lamps
        F.bx(uc - 0.6, uc + 0.6, db + depth / 2 - 0.05, db + depth / 2 + 0.05, z1 - 0.06, z1, "spbu_led_white")
        F.int_lights.append(F.xf((uc, db + depth / 2, z1 - 0.3)))


def glass_wall(F, u0, u1, z0, z1, d=0.0, cols=3, rows=1, frame="aluminium_frame", glass="window_glass", fw=0.07, transom=None):
    F.bx(u0, u1, d - 0.03, d - 0.01, z0, z1, glass)
    for a, b, c, e in ((u0, u1, z0, z0 + fw), (u0, u1, z1 - fw, z1), (u0, u0 + fw, z0, z1), (u1 - fw, u1, z0, z1)):
        F.bx(a, b, d - 0.06, d + 0.03, c, e, frame)
    for k in range(1, cols):
        um = u0 + (u1 - u0) * k / cols
        F.bx(um - fw / 2, um + fw / 2, d - 0.06, d + 0.03, z0, z1, frame)
    for zh in list(transom or []) + [z0 + (z1 - z0) * k / rows for k in range(1, rows)]:
        F.bx(u0, u1, d - 0.06, d + 0.03, zh - fw / 2, zh + fw / 2, frame)


def gable_roof_d(F, u0, u1, d0, d1, z, rise, slot="roof_tile_red", ov=0.55, front_wall="plaster_white_aged", vents=0):
    """Gable roof with the ridge running along d (gable end faces the street at d0 > d1): tiles on top, plastered
    soffit, barge boards, ridge cap, gable triangle walls at both ends (+ vent slots)."""
    um, hw = (u0 + u1) / 2, (u1 - u0) / 2
    sl = rise / hw
    zt = z + rise
    for ue, sg in ((u0 - ov, -1), (u1 + ov, 1)):
        ze = z - ov * sl
        F.quad((ue, d0 + ov, ze), (um, d0 + ov, zt), (um, d1 - ov, zt), (ue, d1 - ov, ze), (sg * sl, 0, 1), slot)
        F.quad((ue, d0 + ov, ze - 0.12), (um, d0 + ov, zt - 0.12), (um, d1 - ov, zt - 0.12), (ue, d1 - ov, ze - 0.12),
               (0, 0, -1), "plaster_white_aged")
        F.bx(min(ue, ue - sg * 0.04), max(ue, ue - sg * 0.04), d1 - ov, d0 + ov, ze - 0.25, ze + 0.02, "wood_slats")   # fascia
        for dd in (d0 + ov, d1 - ov):                                                       # barge boards
            beam(F, (ue, dd, ze - 0.06), (um, dd, zt - 0.06), 0.05, 0.24, "plaster_white_aged")
    beam(F, (um, d0 + ov + 0.05, zt + 0.04), (um, d1 - ov - 0.05, zt + 0.04), 0.3, 0.14, slot)          # ridge cap
    for dd in (d0, d1):
        tri(F, (u0, dd, z), (u1, dd, z), (um, dd, zt), front_wall)
    for k in range(vents):                                                                  # vent slots in the gable
        uc = um + (k - (vents - 1) / 2) * 0.32
        F.bx(uc - 0.07, uc + 0.07, d0 - 0.05, d0 + 0.01, zt - 1.3, zt - 0.6, "cafe_interior_dark")
        F.bx(uc - 0.11, uc + 0.11, d0, d0 + 0.05, zt - 1.36, zt - 1.3, "plaster_white_aged")


def win(F, u0, u1, z0, z1, *a, surround="plaster_white_aged", **k):
    """F.window + raised plaster surround (head with drip, jambs) and a thick sill: reads at driving distance."""
    F.window(u0, u1, z0, z1, *a, **k)
    d = k.get("d", 0.0)
    F.bx(u0 - 0.14, u0, d, d + 0.05, z0 - 0.1, z1, surround)
    F.bx(u1, u1 + 0.14, d, d + 0.05, z0 - 0.1, z1, surround)
    F.bx(u0 - 0.2, u1 + 0.2, d, d + 0.1, z1, z1 + 0.16, surround)
    F.bx(u0 - 0.24, u1 + 0.24, d, d + 0.14, z1 + 0.16, z1 + 0.22, surround)
    F.bx(u0 - 0.18, u1 + 0.18, d - 0.02, d + 0.12, z0 - 0.12, z0, surround)


def ac_drain(F, u, z, d=0.0):
    F.ac_unit(u, z, d)


def downpipe(F, u, z_top, d=0.06):
    F.bx(u - 0.045, u + 0.045, d - 0.045, d + 0.045, 0.0, z_top, "steel_painted_grey")
    F.bx(u - 0.09, u + 0.09, d - 0.1, d + 0.1, z_top - 0.08, z_top, "steel_painted_grey")


# ------------------------------------------------------------------------------------------------ north side
def n94_gable_house(F, s):
    """White colonial house east of 1994 Coffee (SV 010_x576 0 deg): front gable with three vent slots, two tall
    dark-framed windows + door, flat concrete hood on steel brackets, zinc carport against the cafe wall, black
    picket fence with a sliding gate and white plastered pillars, slatted roof deck behind (vertical white slats)."""
    L = s["length"]
    sb, dep, H, rise = s.get("house_setback", 5.5), 15.0, 4.2, 2.4
    h0, h1 = s.get("house_u", [1.0, L - 1.0])
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")                         # yard
    g0, g1 = s.get("gate", [L - 4.6, L - 0.3])
    picket_fence(F, 0.25, g0 - 0.25, post=2.4, post_slot="cafe_steel_black")
    for u in (0.0, g0 - 0.25):
        F.bx(u - 0.22, u + 0.22, -0.22, 0.22, -0.3, 1.75, "plaster_white_aged")
        F.bx(u - 0.27, u + 0.27, -0.27, 0.27, 1.75, 1.85, "plaster_white_aged")
        F.bx(u - 0.12, u + 0.12, 0.2, 0.23, 1.1, 1.35, "metal_box_grey")             # house number tile / bell
    G = sub(F, g0, 0.25)                                                            # sliding gate (half open)
    picket_fence(G, 0.0, g1 - g0 - 1.2, h=1.5, step=0.1, post=9.0)
    F.bx(g0 - 0.2, g1, 0.02, 0.08, -0.02, 0.02, "metal_dark")                       # gate rail
    Hh = sub(F, h0, -sb)
    W = h1 - h0
    mass(Hh, 0.0, W, -dep, -0.3, -0.5, H, "plaster_white_aged")
    wo = [(1.1, 2.1, 0.9, 3.0), (W - 2.1, W - 1.1, 0.9, 3.0), (W / 2 - 0.55, W / 2 + 0.55, 0.0, 2.6)]
    Hh.skin(0.0, W, 0.0, H, wo, "plaster_white_aged")
    for a, b, c, e in wo[:2]:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=3, key="GH", fw=0.06, sill="plaster_white_aged")
        Hh.bx(a - 0.12, b + 0.12, -0.02, 0.06, e, e + 0.12, "plaster_white_aged")      # lintel
        for zz in (c + 0.4, c + 1.0, c + 1.6):                                       # iron grille bars
            Hh.bx(a + 0.05, b - 0.05, 0.02, 0.04, zz, zz + 0.03, "cafe_steel_black")
    a, b, c, e = wo[2]
    Hh.bx(a, b, -0.22, -0.18, c, e, "window_frame_dark_wood")                       # panel door
    for zz in (0.4, 1.3, 2.0):
        Hh.bx(a + 0.08, b - 0.08, -0.18, -0.16, zz, zz + 0.5, "vendor_cart_wood")
    Hh.bx(a - 0.4, b + 0.4, 0.0, 0.9, -0.4, 0.15, "granite_dark")                    # step
    plinth(Hh, 0.0, W, 0.55, slot="plaster_grey")
    bracket_canopy(Hh, 0.4, W - 0.4, 3.15, 0.85, step=2.2, fascia="plaster_white_aged")
    gable_roof_d(Hh, 0.0, W, 0.0, -dep, H, rise, "roof_tile_red", vents=3)
    Hh.bx(W + 0.4, W + 0.48, -1.5, 0.0, 0.0, H, "steel_painted_grey")                 # gutter downpipe corner
    downpipe(Hh, -0.2, H - 0.1, d=-0.4)
    Hh.ac_unit(W - 0.7, 2.4, d=0.0)
    # zinc carport between the cafe wall and the house (west side, viewer's left = +u past the house)
    C = sub(F, h1, -sb + 0.3)
    cw = s.get("carport_w", 3.2)
    C.quad((0.0, 0.0, 3.05), (cw, 0.0, 2.95), (cw, sb - 0.6, 2.75), (0.0, sb - 0.6, 2.85), (0, 0.3, 1), "zinc_corrugated", both=True)
    for u in (0.2, cw - 0.2):
        C.bx(u - 0.05, u + 0.05, sb - 0.7, sb - 0.6, 0.0, 2.8, "cafe_steel_black")
    beam(C, (0.0, sb - 0.65, 2.8), (cw, sb - 0.65, 2.72), 0.06, 0.12, "cafe_steel_black")
    # slatted roof deck behind the gable (vertical white slats over a parapet)
    D = sub(F, h1 - 3.6, -sb - dep + 1.0)
    D.bx(0.0, 3.4, -4.0, 0.0, H + 1.0, H + 1.15, "concrete")
    u = 0.05
    while u < 3.4:
        D.bx(u, u + 0.05, -0.05, 0.05, H + 1.15, H + 2.6, "paint_white_iron")
        u += 0.16
    D.bx(0.0, 3.4, -0.06, 0.06, H + 2.6, H + 2.7, "paint_white_iron")
    F.trees.append((F.xf((L * 0.35, -1.5, 0.0)), "shade_round", 6.0))
    return H + rise


def n94_grey_shed(F, s):
    """Old warehouse west of Alfamart (SV 011_x606 0 deg): street-facing zinc gable, grey board walls, white low wall
    with a striped red/white boom post, rusty side canopy on poles."""
    L = s["length"]
    sb, dep, H, rise = s.get("house_setback", 6.0), 12.0, 3.2, 2.1
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.02, "concrete_stained")
    F.bx(0.3, L - 2.6, -0.12, 0.12, -0.3, 1.0, "plaster_white_aged")               # white low wall
    F.bx(0.3, L - 2.6, -0.15, 0.15, 1.0, 1.06, "plaster_white_aged")
    for k in range(6):                                                              # red / white striped boom post
        F.bx(L - 1.9, L - 1.75, -0.08, 0.08, k * 0.45, (k + 1) * 0.45, "barrier_paint_red" if k % 2 else "barrier_paint_white")
    Hh = sub(F, 0.6, -sb)
    W = L - 1.2
    mass(Hh, 0.0, W, -dep, -0.2, -0.5, H, "steel_painted_grey")
    Hh.skin(0.0, W, 0.0, H, [(1.0, W - 1.0, 0.0, 2.6)], "plaster_grey", t=0.2)
    Hh.shutter(1.0, W - 1.0, 0.0, 2.6, "shutter_grey", t=0.2, rust=0.6)
    Hh.bx(0.0, W, -0.05, 0.02, H - 0.25, H, "utility_rust_heavy")
    gable_roof_d(Hh, 0.0, W, 0.0, -dep, H, rise, "zinc_corrugated", ov=0.35, front_wall="zinc_corrugated")
    Hh.bx(W / 2 - 1.0, W / 2 + 1.0, 0.01, 0.06, H + 0.4, H + 1.2, "steel_grating")   # vent screen in the gable
    awn = sub(F, L - 0.6, -sb + 0.2)                                                 # lean-to canopy on poles (east)
    awn.quad((0.0, 0.0, 3.0), (2.2, 0.0, 3.0), (2.2, sb - 1.0, 2.6), (0.0, sb - 1.0, 2.6), (0, 0.3, 1), "zinc_corrugated", both=True)
    for u in (0.1, 2.1):
        awn.bx(u - 0.04, u + 0.04, sb - 1.1, sb - 1.0, 0.0, 2.6, "utility_rust_heavy")
    F.bx(L - 2.4, L - 1.4, -2.0, -1.0, 0.0, 1.5, "barrier_paint_red")                # red wooden cabinet (photo)
    return H + rise


def n94_alfamart(F, s):
    """Low Alfamart (SV 011_x606 0 deg): single storey set back behind its car park, zinc canopy, red / yellow fascia
    band with the logo box, posters on the glass, galon stack, logo pylon at the walk (yellow pole)."""
    L = s["length"]
    sb, dep, H = s.get("house_setback", 9.0), 14.0, 5.2
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    for k in range(3):                                                              # painted bays
        u = 1.2 + k * 2.6
        F.bx(u, u + 0.1, -sb + 0.5, -sb + 5.0, 0.03, 0.035, "road_paint_white")
    e = s.get("east_trim", 1.6)                                                  # 15 m set-back drifts east into Kalam Hidup
    Ls = L - e
    S = sub(F, e, -sb)
    mass(S, 0.0, Ls, -dep, -0.3, -0.5, H, "plaster_stained_white", [(0.5, Ls - 0.5, 0.35, 3.3)])
    S.bx(0.0, Ls, -dep, 0.9, -0.4, 0.35, "wall_tiles_white")                         # terrace (white ceramic)
    S.bx(0.0, Ls, 0.8, 0.9, -0.4, 0.35, "granite_dark")
    steps(S, 0.5, Ls - 0.5, 0.9, 0.35)
    ops = [(0.5, Ls - 0.5, 0.35, 3.1)]
    S.skin(0.0, Ls, 0.0, H, ops, "plaster_stained_white")
    ud = Ls - 1.9                                                                    # door (mart_interior door="right")
    glass_wall(S, 0.5, ud - 0.95, 0.35, 3.1, d=-0.3, cols=3, transom=[2.6], frame="metal_box_grey", glass="glass_clear")
    glass_wall(S, ud + 0.95, Ls - 0.5, 0.35, 3.1, d=-0.3, cols=1, transom=[2.6], frame="metal_box_grey", glass="glass_clear")
    glass_wall(S, ud - 0.95, ud + 0.95, 2.6, 3.1, d=-0.3, cols=1, frame="metal_box_grey", glass="glass_clear")
    for u in (ud - 0.95, ud + 0.95):                                                # door jambs
        S.bx(u - 0.04, u + 0.04, -0.36, -0.24, 0.35, 2.6, "metal_box_grey")
    n94_mart(S, 0.5, Ls - 0.5, 9.0, 3.3, "alfamart", 0.35, ud)
    mart_glass_band(S, [(0.5, ud - 0.95), (ud + 0.95, Ls - 0.5)], 0.35, "alfamart")
    mart_door(S, ud, -0.3, 0.35, 2.6, "alfamart", (ud - 1.6, -2.2, 1.45))
    walk_floor(S, 0.5, Ls - 0.5, -8.9, 0.9, 0.35)
    S.bx(0.4, Ls - 0.4, 0.0, 1.8, 3.1, 3.25, "zinc_corrugated")                       # canopy
    S.bx(0.4, Ls - 0.4, 1.74, 1.8, 2.95, 3.25, "metal_box_grey")
    for u in (0.5, Ls - 0.5):
        S.bx(u - 0.05, u + 0.05, 1.6, 1.7, 0.35, 3.1, "metal_box_grey")
    S.bx(0.2, Ls - 0.2, -0.05, 0.3, 3.35, 4.35, "sign_red")                           # fascia red / yellow
    S.bx(0.2, Ls - 0.2, -0.05, 0.31, 4.35, 4.6, "paint_yellow")
    S.bx(0.2, Ls - 0.2, -0.05, 0.3, 4.6, 4.75, "sign_blue")
    S.sign(Ls / 2, 3.85, 2.4, 0.75, "logo_alfamart", d=0.33)
    for k, u in enumerate((1.6, 3.2, Ls - 3.6)):                                       # posters taped on the glass
        S.sign(u, 1.7, 0.75, 1.03, ("n94g_promo_hemat", "braga_ck_banner_cola", "n94g_promo_hemat")[k], d=-0.27)
    for k in range(3):                                                              # galon stack (terrace)
        for j in range(2):
            S.bx(0.7 + j * 0.34, 1.0 + j * 0.34, 0.3, 0.6, 0.35 + k * 0.48, 0.8 + k * 0.48, "glass_curtain_blue")
    cornice(S, 0.0, Ls, H, out=0.1)
    S.ac_unit(1.0, 4.85, d=-dep + 0.3)
    S.ac_unit(2.2, 4.85, d=-dep + 0.3)                                              # condensers of the two split ACs
    # pylon at the walk: yellow pole, logo box, small round sign + ATM plate
    pu, pd = s.get("pylon_u", 1.2), s.get("pylon_d", 1.4)
    F.bx(pu - 0.12, pu + 0.12, pd - 0.12, pd + 0.12, -0.3, 7.2, "paint_yellow")
    F.bx(pu - 1.6, pu + 1.6, pd - 0.18, pd + 0.18, 7.2, 8.9, "plaster_white_aged")
    F.sign(pu, 8.05, 3.0, 1.5, "logo_alfamart", d=pd + 0.19)
    F.bx(pu - 0.35, pu + 0.35, pd - 0.08, pd + 0.08, 5.0, 5.7, "metal_dark")
    F.bx(pu - 0.42, pu + 0.42, pd - 0.08, pd + 0.08, 4.0, 4.8, "sign_blue")
    return H


def n94_kalam_hidup(F, s):
    """Kalam Hidup publisher / Christian bookshop (Jl. Naripan 67, SV 011_x606 + 012_x626 0 deg).
    West unit: tall white box front with a red outline, blue pilaster, grey steel double door, KH name board.
    East unit: big parapet with KH letters in a red / blue frame, blue-edged zinc carport on posts over the front
    yard, PENERBIT TOKO BUKU ROHANI board. Low wall + grey steel bars on the property line, standee MASUK at the
    drive, P MOBIL plate."""
    L = s["length"]
    wu = s.get("west_w", 6.5)                                                       # west unit width (u from L - wu .. L)
    sbw, sbe = s.get("setback_w", 10.0), s.get("setback_e", 8.5)
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(L - wu - 0.2, L, -sbw, 0.0, -0.4, 0.02, "concrete_stained")              # driveway (west)
    F.bx(0.0, L - wu - 0.2, -sbe, 0.0, -0.4, 0.04, "driveway_pavers")             # yard (east)
    bar_fence(F, 0.0, L - wu - 0.6, post=2.3)
    # west unit
    Wd = sub(F, L - wu, -sbw)
    Wh = 8.4
    mass(Wd, 0.0, wu, -14.0, -0.3, -0.5, Wh, "plaster_stained_white", [(1.4, 4.6, 0.0, 3.5)])
    door = (1.4, 4.6, 0.0, 3.5)
    Wd.skin(0.0, wu, 0.0, Wh, [door], "plaster_stained_white")
    for k, (a, b) in enumerate(((1.4, 3.0), (3.0, 4.6))):                          # steel double door, one leaf open
        if k == 0:
            Wd.bx(a, b, -0.22, -0.18, 0.0, 3.5, "steel_painted_grey")
            for zz in (0.9, 1.8, 2.7):
                Wd.bx(a + 0.08, b - 0.08, -0.18, -0.16, zz, zz + 0.05, "metal_dark")
        else:
            beam(Wd, (b, -0.25, 0.02), (b - 0.2, 1.3, 0.02), 0.04, 0.04, "metal_dark")
            Wd.quad((b, -0.25, 0.0), (b - 0.2, 1.3, 0.0), (b - 0.2, 1.3, 3.5), (b, -0.25, 3.5), (1, 0, 0), "steel_painted_grey", both=True)
    interior(Wd, 1.4, 4.6, -0.3, 8.0, 0.0, 3.5, wall="concrete_wall_rough", floor="concrete", lamps=1)
    Wd.sign(3.0, 4.75, 3.4, 0.95, "n94_kalam_hidup", d=0.06)
    Wd.bx(1.25, 4.75, -0.02, 0.05, 4.2, 4.27, "metal_dark")
    for (a, b, c, e) in ((0.0, wu, Wh - 0.25, Wh), (0.0, 0.25, 3.8, Wh), (wu - 0.25, wu, 3.8, Wh), (0.0, wu, 3.8, 4.05)):
        Wd.bx(a, b, 0.0, 0.08, c, e, "sign_red")                                      # red outline
    Wd.bx(wu - 0.6, wu - 0.25, 0.0, 0.1, 0.0, Wh, "sign_blue")                         # blue pilaster
    plinth(Wd, 0.0, wu, 0.45, slot="plaster_grey")
    Wd.bx(0.0, wu, -14.0, 0.0, Wh, Wh + 0.12, "plaster_white_aged")
    Wd.ac_unit(0.8, 3.6)
    Wd.bx(5.2, 5.6, 0.0, 0.18, 1.2, 1.7, "metal_box_grey")                            # PLN meter box
    # east unit
    Ed = sub(F, 0.3, -sbe)
    ew = L - wu - 0.5
    Eh = 7.6
    mass(Ed, 0.0, ew, -14.0, -0.3, -0.5, Eh, "plaster_stained_white", [(1.0, ew - 1.0, 0.0, 3.4)])
    wo = [(1.0, ew * 0.45, 0.5, 3.0), (ew * 0.5, ew - 1.0, 0.0, 3.0)]
    Ed.skin(0.0, ew, 0.0, Eh, wo, "plaster_stained_white")
    glass_wall(Ed, *wo[0], d=-0.3, cols=3, transom=[2.3], frame="aluminium_frame", glass="glass_clear")
    glass_wall(Ed, *wo[1], d=-0.3, cols=4, transom=[2.3], frame="aluminium_frame", glass="glass_clear")
    interior(Ed, 1.0, ew - 1.0, -0.35, 9.0, 0.0, 3.4, lamps=3)
    for k in range(int((ew - 2.4) / 1.1)):                                           # bookshelves
        u = 1.3 + k * 1.1
        Ed.bx(u, u + 0.8, -8.8, -8.3, 0.0, 2.2, "products_shelf")
    Ed.bx(0.0, ew, 0.0, 0.1, 3.9, 4.25, "sign_red")                                   # red band
    for a, b in ((0.3, 0.7), (ew - 0.7, ew - 0.3)):                                   # blue parapet frame
        Ed.bx(a, b, 0.0, 0.12, 4.25, Eh, "sign_blue")
    Ed.bx(0.3, ew - 0.3, 0.0, 0.12, Eh - 0.3, Eh, "sign_red")
    F.letters.append(("KH", Ed.xf((ew - 2.6, 0.14, 5.0)), F.N, 1.6, 0.12, "sign_red", None))
    Ed.bx(0.0, ew, -14.0, 0.0, Eh, Eh + 0.12, "plaster_white_aged")
    # carport: blue-edged zinc roof on posts over the yard
    cz = 3.25
    Ed.quad((0.0, 0.0, cz + 0.25), (ew, 0.0, cz + 0.25), (ew, sbe - 0.8, cz), (0.0, sbe - 0.8, cz), (0, 0.2, 1), "zinc_corrugated", both=True)
    Ed.bx(0.0, ew, sbe - 0.85, sbe - 0.75, cz - 0.3, cz + 0.05, "sign_blue")
    for u in (0.2, ew / 2, ew - 0.2):
        Ed.bx(u - 0.06, u + 0.06, sbe - 0.9, sbe - 0.78, 0.0, cz, "steel_painted_grey")
    Ed.sign(ew / 2, cz - 0.6, 3.2, 1.2, "n94_penerbit", d=sbe - 0.74)
    Ed.ac_unit(1.4, 4.6)
    # standee + P MOBIL plate at the drive
    F.bx(L - wu - 0.4, L - wu + 0.4, 0.2, 0.3, 0.0, 0.08, "metal_box_grey")
    F.quad((L - wu - 0.35, 0.28, 0.1), (L - wu + 0.35, 0.28, 0.1), (L - wu + 0.35, 0.28, 1.9), (L - wu - 0.35, 0.28, 1.9), (0, 1, 0), "plaster_white_aged")
    F.bx(L - wu - 0.4, L - wu - 0.35, 0.18, 0.3, 0.0, 1.9, "sign_red")
    F.bx(1.0, 1.06, 0.2, 0.26, 0.0, 2.6, "steel_painted_grey")
    F.bx(0.75, 1.3, 0.26, 0.28, 2.0, 2.6, "sign_blue")
    return max(Wh, Eh)


def n94_house69(F, s):
    """Jl. Naripan 69 (SV 012_x626 0 deg): big Dutch-era house, steep dark tile hip roof, white walls, flat porch hood,
    black iron fence with brick-red pillars and a sliding gate, grey garage door on the west."""
    L = s["length"]
    sb, dep, H = s.get("house_setback", 6.0), 13.0, 3.9
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    F.bx(0.0, L, -0.1, 0.1, -0.3, 0.3, "plaster_grey")
    F.railing(0.25, L - 0.25, 0.3, 1.3, 0.0, "cafe_steel_black", 0.13)
    for u in (0.0, L * 0.45, L):
        F.bx(u - 0.22, u + 0.22, -0.22, 0.22, -0.3, 1.9, "brick_red_old")
        F.bx(u - 0.28, u + 0.28, -0.28, 0.28, 1.9, 2.05, "plaster_grey")
    Hh = sub(F, 0.8, -sb)
    W = L - 1.6
    mass(Hh, 0.0, W, -dep, -0.3, -0.5, H, "plaster_white_aged")
    wo = [(0.8, 3.4, 0.0, 2.6)] + [(u, u + 1.1, 0.8, 2.9) for u in (4.6, 6.4, 8.2) if u + 1.1 < W - 0.5]
    Hh.skin(0.0, W, 0.0, H, wo, "plaster_white_aged")
    Hh.shutter(*wo[0], "shutter_grey", rust=0.3)
    for a, b, c, e in wo[1:]:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="H69", sill="plaster_white_aged")
    plinth(Hh, 0.0, W, 0.6, slot="plaster_grey")
    bracket_canopy(Hh, 4.2, W - 0.3, 3.05, 1.6, step=2.4, steel="plaster_white_aged")
    roof(Hh, -0.7, W + 0.7, -dep - 0.7, 0.7, H, 4.2, "roof_dark_grey")
    Hh.bx(W - 2.0, W - 1.4, -6.0, -5.4, H + 2.0, H + 3.4, "plaster_grey")                # chimney stub
    Hh.ac_unit(W - 0.6, 2.6)
    return H + 4.2


# ------------------------------------------------------------------------------------------------ south side
def s94_citra_griya(F, s):
    """Citra Griya + Indomaret (Jl. Naripan 40, SV 009_x556 180 deg). Four floors: double-height shop floor with the
    Indomaret front (wood-clad piers, red/blue/yellow fascia, canopy slab carrying the Indomaret band), teal frame
    grid with dark glass above (east), CITRA GRIYA name band, white panel with the CG diamond logo (west) over a
    mirror-glass curtain wall. ACs on the east ledge, terrace step, ATM / parcel plates."""
    L = s["length"]
    H = 15.6
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    for k in range(4):                                                              # yellow bay lines on the apron
        F.bx(1.0 + k * 2.5, 1.08 + k * 2.5, 2.0, 7.0, 0.03, 0.035, "paint_yellow")
    mass(F, -0.2, L, -16.0, -0.3, -0.5, H, "plaster_white_aged", [tuple(s.get("indo_u", [1.0, 9.6])) + (0.4, 3.8)], art=False)
    ie = s.get("indo_u", [1.0, 9.6])                                                 # Indomaret span (u, from west)
    F.bx(ie[0] - 0.4, ie[1] + 0.4, -0.3, 1.0, -0.4, 0.4, "wall_tiles_white")        # terrace (white ceramic)
    F.bx(ie[0] - 0.4, ie[1] + 0.4, 0.95, 1.0, -0.4, 0.4, "granite_dark")
    steps(F, ie[0] - 0.4, ie[1] + 0.4, 1.0, 0.4)
    F.skin(0.0, L, 0.0, 5.0, [(ie[0], ie[1], 0.4, 3.6), (ie[1] + 1.2, L - 0.6, 0.6, 2.4)], "plaster_white_aged")
    ud = ie[1] - 1.4                                                                # door (mart_interior door="right")
    glass_wall(F, ie[0], ud - 0.95, 0.4, 3.6, d=-0.3, cols=4, transom=[3.0], frame="metal_box_grey", glass="glass_clear")
    glass_wall(F, ud + 0.95, ie[1], 0.4, 3.6, d=-0.3, cols=1, transom=[3.0], frame="metal_box_grey", glass="glass_clear")
    glass_wall(F, ud - 0.95, ud + 0.95, 2.65, 3.6, d=-0.3, cols=1, transom=[3.0], frame="metal_box_grey", glass="glass_clear")
    for u in (ud - 0.95, ud + 0.95):
        F.bx(u - 0.04, u + 0.04, -0.36, -0.24, 0.4, 2.65, "metal_box_grey")
    n94_mart(F, ie[0], ie[1], 10.0, 3.8, "indomaret", 0.4, ud)
    mart_glass_band(F, [(ie[0], ud - 0.95), (ud + 0.95, ie[1])], 0.4, "indomaret")
    mart_door(F, ud, -0.3, 0.4, 2.65, "indomaret", (ud - 1.6, -2.2, 1.5))
    walk_floor(F, ie[0] - 0.4, ie[1] + 0.4, -9.9, 1.0, 0.4)
    for u in (ie[0] - 0.4, ie[1]):                                                   # wood-clad piers
        F.bx(u, u + 0.4, -0.3, 0.12, 0.4, 4.4, "window_frame_dark_wood")
    F.bx(ie[0], ie[1], -0.05, 0.12, 3.6, 3.9, "sign_red")
    F.bx(ie[0], ie[1], -0.05, 0.12, 3.9, 4.15, "sign_blue")
    F.bx(ie[0], ie[1], -0.05, 0.12, 4.15, 4.35, "sign_board_yellow")
    bracket_canopy(F, ie[0] - 0.4, L - 0.2, 4.45, 1.5, step=2.6)
    F.bx(ie[0] - 0.4, ie[1] + 0.4, 1.35, 1.55, 4.6, 5.75, "plaster_white_aged")       # Indomaret band on the canopy
    F.sign((ie[0] + ie[1]) / 2, 5.17, 3.4, 1.0, "logo_indomaret", d=1.56)
    F.bx(ie[0] - 0.4, ie[1] + 0.4, 1.35, 1.55, 5.75, 5.85, "sign_red")
    for k in range(3):                                                              # galon racks on the terrace
        for j in range(3):
            F.bx(ie[0] + 1.3 + j * 0.34, ie[0] + 1.6 + j * 0.34, 0.2, 0.5, 0.4 + k * 0.46, 0.84 + k * 0.46, "glass_curtain_blue")
    F.bx(ie[0] + 0.3, ie[0] + 1.0, 0.25, 0.65, 0.4, 2.1, "sign_blue")                  # ATM booth front
    F.sign(ie[0] + 0.65, 1.8, 0.6, 0.35, "logo_bri", d=0.66)
    a, b, c, e = ie[1] + 1.2, L - 0.6, 0.6, 2.4                                      # east: barred window + ACs
    win(F, a, b, c, e, "aluminium_frame", cols=3, key="CGE", sill="plaster_white_aged")
    for k in range(int((b - a) / 0.15)):
        F.bx(a + 0.08 + k * 0.15, a + 0.1 + k * 0.15, 0.02, 0.04, c, e, "cafe_steel_black")
    for u in (a + 0.6, a + 1.6):
        F.ac_unit(u, 3.4)
    # upper floors
    E0 = ie[1] + 0.4                                                                # east grid section
    for fl in range(3):
        z0 = 5.9 + fl * 3.2
        F.bx(0.0, L, -0.3, 0.05, z0 - 0.15, z0 + 0.2, "plaster_white_aged")          # slab edge
        glass_wall(F, E0 + 0.4, L - 0.4, z0 + 0.6, z0 + 2.9, d=-0.25, cols=2, frame="metal_dark", glass="window_stained_dark")
        if fl < 2:
            glass_wall(F, 0.4, E0 - 0.4, z0 + 0.2, z0 + 3.0, d=-0.35, cols=4, frame="aluminium_frame", glass="glass_curtain_blue")
    for u in (E0, L - 0.25, (E0 + L) / 2):                                          # teal fins
        F.bx(u - 0.18, u + 0.18, -0.3, 0.45, 5.8, H - 0.3, "paint_teal")
    F.bx(E0 - 0.18, L, -0.3, 0.45, H - 0.6, H - 0.3, "paint_teal")
    F.bx(E0 - 3.6, E0 - 0.2, 0.0, 0.1, 11.6, 12.3, "plaster_white_aged")             # name band
    F.sign(E0 - 1.9, 11.95, 3.3, 0.5, "n94_citra_griya", d=0.11)
    F.bx(0.0, E0 - 3.8, -0.3, 0.06, 12.2, H, "plaster_white_aged")                   # logo panel
    F.sign((E0 - 3.8) / 2, 13.8, 2.6, 2.0, "n94_cg_logo", d=0.07)
    cornice(F, 0.0, L, H, out=0.12)
    for u in (0.3, L - 0.3):
        downpipe(F, u, H)
    F.bx(1.0, 2.6, -4.0, -2.6, H, H + 1.4, "paint_orange")                            # water tank
    return H + 1.4


def s94_glass_dark(F, s):
    """Dark mirror-glass block (SV 009_x556 180 deg): two grey roller shutters, white cantilever slab, two floors of
    dark curtain wall, set-back glass balcony floor, low steel gate on the property line."""
    L = s["length"]
    H = 12.6
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    mass(F, 0.0, L, -15.0, -0.3, -0.5, H, "plaster_dark_grey", art=False)
    sh = [(0.6, L / 2 - 0.25, 0.0, 3.0), (L / 2 + 0.25, L - 0.6, 0.0, 3.0)]
    F.skin(0.0, L, 0.0, 3.6, sh, "plaster_white_aged")
    for o in sh:
        F.shutter(*o, "shutter_grey", rust=0.2)
    F.bx(0.0, L, -0.3, 0.6, 3.4, 3.65, "plaster_white_aged")
    glass_wall(F, 0.2, L - 0.2, 3.65, 8.0, d=0.35, cols=6, rows=2, frame="metal_dark", glass="window_stained_dark", fw=0.09)
    F.bx(0.2, L - 0.2, -0.3, 0.35, 3.65, 8.0, "cafe_interior_dark")
    F.bx(-0.3, L + 0.3, -0.3, 1.3, 8.0, 8.35, "plaster_white_aged")                   # cantilever slab
    glass_wall(F, 0.5, L - 0.5, 8.35, 11.8, d=-1.2, cols=5, frame="metal_dark", glass="glass_curtain_blue")
    F.bx(0.0, L, 0.9, 1.0, 8.35, 9.4, "glass_clear")                                  # balcony glass
    F.bx(0.0, L, 0.88, 1.02, 9.4, 9.46, "aluminium_frame")
    F.bx(-0.1, L + 0.1, -1.4, 0.4, 11.8, 12.6, "plaster_white_aged")
    F.bx(-0.3, 0.0, -0.3, 0.5, 0.0, 12.6, "plaster_white_aged")                       # white side frame
    G = sub(F, 1.2, 4.0)                                                            # low steel gate
    G.railing(0.0, 3.0, 0.0, 1.2, 0.0, "steel_painted_grey", 0.12)
    return H


def s94_dunia(F, s):
    """Dunia Garment Accessories (SV 009 / 010 180 deg): white three-storey with orange slab edges, cream canopy
    over a dark glass shop front, DUNIA fascia letters, ribbon window, timber fin at the east edge, blue pole banner."""
    L = s["length"]
    H = 11.2
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    mass(F, 0.0, L, -16.0, -0.3, -0.5, H, "plaster_white_aged", [(0.4, L - 0.6, 0.0, 3.2)])
    F.skin(0.0, L, 0.0, H, [(0.4, L - 0.6, 0.0, 3.0), (0.8, L - 0.8, 4.6, 6.4), (0.8, L - 0.8, 7.8, 9.6)], "plaster_white_aged")
    glass_wall(F, 0.4, L - 0.6, 0.0, 3.0, d=-0.3, cols=6, transom=[2.4], frame="metal_dark", glass="glass_clear")
    interior(F, 0.4, L - 0.6, -0.35, 11.0, 0.0, 3.2, lamps=4)
    for k in range(int((L - 2.0) / 1.4)):                                            # racks of rolls / boxes
        u = 0.9 + k * 1.4
        F.bx(u, u + 1.0, -9.5, -8.6, 0.0, 2.4, "products_shelf")
    for z0, z1 in ((4.6, 6.4), (7.8, 9.6)):
        win(F, 0.8, L - 0.8, z0, z1, "metal_dark", cols=6, key="DUN", fw=0.07, sill="paint_orange")
        louvre_window(F, 0.8, 2.2, z0, z1, 0.0, "metal_dark", "wood_slats", 0.14)
    bracket_canopy(F, 0.0, L, 3.35, 1.4, step=3.0, fascia="plaster_cream_aged")
    F.bx(0.3, L - 0.3, -0.05, 0.06, 3.5, 4.25, "plaster_cream_aged")
    F.sign(L * 0.45, 3.87, 5.2, 0.97, "n94_dunia_fascia", d=0.07)
    for zz in (4.3, 7.4, 10.7):                                                     # orange slab edges
        F.bx(-0.1, L + 0.1, -0.3, 0.25, zz, zz + 0.3, "paint_orange")
    cornice(F, 0.0, L, H, out=0.12)
    F.bx(L - 0.55, L - 0.05, -0.3, 0.4, 0.0, H, "window_frame_dark_wood")              # timber fin (east)
    F.bx(L - 0.9, L - 0.7, 0.1, 0.18, 3.0, 3.35, "sign_blue")                          # house number 36
    pu = s.get("banner_u", 1.0)                                                       # blue pole banner at the walk
    wd = s.get("walk_d", [6.0, 6.0])[0] - 0.4
    F.bx(pu - 0.05, pu + 0.05, wd - 0.05, wd + 0.05, -0.3, 3.4, "steel_painted_grey")
    F.bx(pu + 0.85, pu + 0.95, wd - 0.05, wd + 0.05, -0.3, 3.4, "steel_painted_grey")
    F.sign(pu + 0.45, 2.65, 1.3, 1.3, "n94_dunia_blue", d=wd + 0.06)
    for u in (1.0, 3.5):
        F.ac_unit(u, 6.8)
    return H


def s94_grey_shutter(F, s):
    """Narrow grey two-storey between Dunia and Classic (SV 010_x576 180 deg): closed shutters, yellow-orange trim."""
    L = s["length"]
    H = 8.0
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    mass(F, 0.0, L, -14.0, -0.3, -0.5, H, "plaster_grey")
    o = [(0.4, L - 0.4, 0.0, 3.0), (0.6, L - 0.6, 4.4, 6.4)]
    F.skin(0.0, L, 0.0, H, o, "plaster_grey")
    F.shutter(*o[0], "shutter_grey", rust=0.5)
    win(F, *o[1], "window_frame_dark_wood", cols=3, key="GS", sill="plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.3, 0.2, 3.5, 3.75, "paint_yellow")
    F.bx(-0.05, L + 0.05, -0.3, 0.2, H - 0.3, H, "paint_orange")
    return H


def s94_classic(F, s):
    """Classic Gift & Florist (SV 010_x576 180 deg): two-storey house-shop with a dark slate hip roof, brown stone
    pillars, upper balcony carrying the Classic board, timber-framed shop windows, porch tiles, pole sign + money
    changer board at the walk."""
    L = s["length"]
    H, rise = 7.2, 2.6
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    mass(F, 0.0, L, -14.0, -0.3, -0.5, H, "plaster_white_aged", [(4.2, L - 0.6, 0.3, 3.0)])
    ops = [(0.6, 3.4, 0.0, 2.9), (4.2, L - 0.6, 0.3, 2.9), (0.9, 3.0, 4.1, 6.0), (4.6, L - 1.0, 4.1, 6.0)]
    F.skin(0.0, L, 0.0, H, ops, "plaster_white_aged")
    F.shutter(*ops[0], "shutter_brown", rust=0.2)
    glass_wall(F, *ops[1], d=-0.3, cols=4, transom=[2.3], frame="window_frame_dark_wood", glass="glass_clear")
    interior(F, ops[1][0], ops[1][1], -0.35, 8.0, 0.3, 3.0, lamps=2)
    for k in range(int((ops[1][1] - ops[1][0]) / 1.2)):                              # clothes / gift displays
        u = ops[1][0] + 0.3 + k * 1.2
        F.bx(u, u + 0.5, -2.0, -1.6, 0.3, 1.9, "products_shelf")
    for a, b, c, e in ops[2:]:
        win(F, a, b, c, e, "window_frame_dark_wood", cols=3, rows=2, key="CL", sill="plaster_white_aged")
    for u in (3.6, L - 0.45):                                                       # stone pillars
        F.bx(u - 0.25, u + 0.25, -0.3, 0.35, 0.0, 3.5, "granite_brown")
    F.bx(0.0, L, -0.3, 1.4, 3.5, 3.75, "concrete")                                   # balcony slab
    F.bx(0.0, L, 1.3, 1.4, 3.75, 4.6, "cafe_interior_dark")                          # balcony parapet (dark board)
    F.sign(L * 0.55, 4.18, 3.2, 1.3, "n94_classic_balcony", d=1.41)
    F.railing(0.0, L * 0.3, 3.75, 1.0, 1.35, "cafe_steel_black", 0.12)
    F.bx(-0.2, L + 0.2, 1.0, 1.4, 0.0, 0.1, "floor_tiles_cream")
    roof(F, -0.6, L + 0.6, -14.6, 0.6, H, rise, "roof_grey_slate")
    wd = s.get("walk_d", [5.0, 5.0])[1] - 0.6                                         # pole sign + money changer board
    pu = L + 1.0
    F.bx(pu - 0.08, pu + 0.08, wd - 0.08, wd + 0.08, -0.3, 4.4, "barrier_paint_red")
    F.sign(pu, 3.65, 1.7, 0.75, "n94_classic_pole", d=wd + 0.1)
    F.bx(pu - 0.9, pu + 0.9, wd - 0.04, wd + 0.06, 3.25, 4.05, "plaster_white_aged")
    for u in (pu - 0.6, pu + 0.6):
        F.bx(u - 0.04, u + 0.04, wd + 0.4, wd + 0.48, -0.3, 2.8, "sign_green")
    F.sign(pu, 2.1, 1.5, 1.0, "n94_money_changer", d=wd + 0.5)
    return H + rise


def s94_money_changer(F, s):
    """Grey two-storey east of Classic (SV 010_x576 180 deg): concrete-grey walls, white upper box, balcony rail,
    brown door under a zinc awning, white banner."""
    L = s["length"]
    H = 7.6
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    mass(F, 0.0, L, -13.0, -0.3, -0.5, H, "plaster_grey")
    ops = [(0.8, 2.2, 0.0, 2.4), (3.0, L - 0.8, 0.8, 2.4)]
    F.skin(0.0, L, 0.0, 3.6, ops, "plaster_grey")
    F.bx(0.8, 2.2, -0.22, -0.18, 0.0, 2.4, "vendor_cart_wood")
    win(F, *ops[1], "aluminium_frame", cols=3, key="MC", sill="plaster_grey")
    zinc = sub(F, 0.0, 0.0)
    zinc.quad((0.0, 0.0, 3.0), (L, 0.0, 3.0), (L, 1.5, 2.7), (0.0, 1.5, 2.7), (0, 0.3, 1), "zinc_corrugated", both=True)
    F.bx(0.0, L, -0.3, 1.2, 3.6, 3.8, "concrete")
    F.railing(0.0, L, 3.8, 1.0, 1.1, "steel_painted_grey", 0.14)
    F.bx(0.3, L - 0.3, -1.5, -0.3, 3.8, H, "plaster_white_aged")
    win(F, 1.0, L - 1.0, 4.6, 6.6, "aluminium_frame", cols=3, d=-1.5, key="MC2")
    F.sign(L * 0.6, 1.5, 1.6, 0.9, "sv_banner_bakmi", d=0.05)
    return H


def s94_houses_e(F, s):
    """Old tile-roof houses east of the money changer (SV 011 / 012_x6x 180 deg): Garden City shop house with a white
    picket fence, porch hood, green board; neighbour house with a red pole sign and a cart."""
    L = s["length"]
    H, rise = 3.8, 3.4
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    sb = s.get("house_setback", 5.0)
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    picket_fence(F, 0.3, L * 0.45, h=1.3, slot="paint_white_iron", step=0.12, post=2.0, post_slot="plaster_white_aged")
    Hh = sub(F, 0.4, -sb)
    W = L - 0.8
    mass(Hh, 0.0, W, -12.0, -0.3, -0.5, H, "plaster_white_aged")
    wo = [(u, u + 1.3, 0.6, 2.8) for u in (0.8, 3.0, 5.4)] + [(u, u + 2.2, 0.0, 2.8) for u in (8.0, 11.4) if u + 2.2 < W - 0.4]
    Hh.skin(0.0, W, 0.0, H, wo, "plaster_white_aged")
    for k, (a, b, c, e) in enumerate(wo):
        if e - c > 2.6 and c == 0.0:
            glass_wall(Hh, a, b, c, e, d=-0.3, cols=3, frame="window_frame_dark_wood", glass="glass_clear")
        else:
            win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="HE", sill="plaster_white_aged")
    plinth(Hh, 0.0, W, 0.5, slot="plaster_grey")
    bracket_canopy(Hh, 0.3, W * 0.55, 3.0, 1.4, step=2.4, steel="plaster_white_aged")
    if s.get("garden", True):
        Hh.bx(1.6, 4.9, 1.35, 1.45, 3.1, 3.8, "sign_green")
        Hh.sign(3.25, 3.45, 3.2, 0.66, "n94_garden_city", d=1.46)
    roof(Hh, -0.7, W + 0.7, -12.7, 0.7, H, rise, "roof_tile_red")
    wd = s.get("walk_d", [5.0, 5.0])[0] - 0.4
    F.bx(-0.6, -0.45, wd - 0.08, wd + 0.08, -0.3, 4.2, "barrier_paint_red")           # red pole sign
    F.bx(-1.3, 0.25, wd - 0.05, wd + 0.05, 3.2, 4.2, "sign_red")
    return H + rise


def n94_raised_house(F, s):
    """Old house on a raised lot behind the Basecamp warungs (SV 009_x556 0 deg): concrete retaining wall, grass bank
    with hedge, dark tile hip roof."""
    L = s["length"]
    zr, sb = s.get("raise_", 1.9), s.get("house_setback", 9.0)
    F.bx(0.0, L, -0.35, 0.0, -0.4, zr, "concrete_moldy")                              # retaining wall
    F.bx(0.0, L, -0.4, 0.05, zr, zr + 0.12, "concrete_stained")
    F.bx(0.0, L, -sb, -0.35, -0.4, zr, "ground_dirt_grass")
    for k in range(int(L / 1.6)):
        F.shrubs.append((F.xf((0.8 + k * 1.6, -1.2, zr)), 0.8))
    Hh = sub(F, 1.0, -sb)
    W = L - 2.0
    mass(Hh, 0.0, W, -11.0, -0.3, zr - 0.5, zr + 3.4, "plaster_old_white")
    wo = [(u, u + 1.2, zr + 0.9, zr + 2.7) for u in (1.0, 3.4, 5.8, 8.2, 10.6) if u + 1.2 < W - 0.6]
    Hh.skin(0.0, W, zr, zr + 3.4, wo, "plaster_old_white")
    for a, b, c, e in wo:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="RH", sill="plaster_old_white")
    roof(Hh, -0.8, W + 0.8, -11.8, 0.8, zr + 3.4, 3.6, "roof_dark_grey")
    return zr + 7.0


# ------------------------------------------------------------------------------------------------ west block (x 379..520)
def n94_biotest(F, s):
    """Biotest clinical lab (Jl. Naripan, SV 015_x387 + 017_x407 0 deg): white two-storey block far behind its car park,
    full-width ribbon glazing upstairs under a thin roof slab with a deep soffit, glazed ground floor behind square white
    piers, entrance canopy, Biotest letters on the cream upper wall (east). The green fence + gates: NRP_BIOTEST_FENCE."""
    L = s["length"]
    sb, H = s.get("house_setback", 16.0), 9.2
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    for k in range(int((L - 2.0) / 2.6)):                                           # painted bays in front of the piers
        u = 1.0 + k * 2.6
        F.bx(u, u + 0.1, -sb + 0.6, -sb + 5.4, 0.03, 0.035, "road_paint_white")
    B = sub(F, 0.0, -sb)
    mass(B, 0.0, L, -18.0, -0.3, -0.5, H, "plaster_white_aged", [(0.8, L - 0.8, 0.0, 3.6)])
    glass_wall(B, 0.8, L - 0.8, 0.0, 3.6, d=-1.6, cols=int(L / 2.6), transom=[2.8], frame="aluminium_frame", glass="glass_clear")
    interior(B, 0.8, L - 0.8, -1.65, 8.0, 0.0, 3.6, lamps=5)
    for k in range(int(L / 5.2) + 1):                                               # square piers
        u = min(0.2 + k * 5.2, L - 0.6)
        B.bx(u, u + 0.4, -1.6, 0.0, 0.0, 3.6, "plaster_white_aged")
    B.bx(0.0, L, -1.6, 0.1, 3.6, 4.1, "plaster_white_aged")                          # first-floor slab edge
    glass_wall(B, 0.3, L - 0.3, 4.3, 7.5, d=0.0, cols=int(L / 1.6), frame="aluminium_frame", glass="glass_curtain_blue")
    B.bx(0.0, L, -1.0, 0.15, 7.6, 7.95, "plaster_white_aged")                          # roof slab
    B.bx(-0.3, L + 0.3, -1.4, 1.2, 7.95, 8.15, "plaster_white_aged")
    e0 = L - 13.0                                                                   # cream sign wall (east end)
    B.bx(e0, L, -0.3, 0.35, 4.1, H, "plaster_cream_aged")
    B.sign(e0 + 6.5, 6.0, 7.2, 2.7, "n94_biotest", d=0.36)
    bracket_canopy(B, L / 2 - 3.0, L / 2 + 3.0, 3.0, 3.2, step=2.0, steel="metal_box_grey")
    B.ac_unit(2.0, 8.4, d=-2.0)
    B.ac_unit(4.0, 8.4, d=-2.0)
    pu = L - 2.2                                                                    # pole sign at the walk (east)
    F.bx(pu - 0.08, pu + 0.08, 0.6, 0.76, -0.3, 4.4, "steel_painted_grey")
    F.bx(pu - 1.3, pu + 1.3, 0.5, 0.86, 2.6, 4.2, "plaster_white_aged")
    F.sign(pu, 3.4, 2.4, 1.0, "n94_biotest", d=0.87)
    return H


def n94_frigia(F, s):
    """PT Frigia AC (Denso authorized workshop, SV 019_x427 0 deg). West: tall single-storey workshop with a DENSO board
    on the front parapet, blue band, brick-and-poster lower wall, blue steel posts; east: two-storey house-office
    with a rusty zinc awning, blue / red bands, wood and glass doors. Blue-and-white low wall with a gate on the line."""
    L = s["length"]
    ww, sb = s.get("west_w", 8.0), s.get("house_setback", 4.5)
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "concrete_stained")
    for u0, u1 in ((0.3, L - ww - 3.2), (L - ww + 2.0, L - 0.3)):                    # blue-and-white low wall
        F.bx(u0, u1, -0.12, 0.12, -0.3, 1.1, "plaster_white_aged")
        k, u = 0, u0
        while u < u1:
            F.bx(u, min(u + 0.6, u1), 0.12, 0.14, 0.2, 0.95, "sign_blue" if k % 2 else "plaster_white_aged")
            u += 0.6; k += 1
        F.bx(u0 - 0.05, u1 + 0.05, -0.15, 0.15, 1.1, 1.18, "sign_blue")
    F.railing(L - ww - 3.0, L - ww + 1.8, 0.0, 1.6, 0.0, "sign_blue", 0.14)            # blue gate
    W = sub(F, L - ww, -sb)                                                        # west workshop
    mass(W, 0.0, ww, -14.0, -0.3, -0.5, 6.6, "plaster_white_aged", [(0.4, ww - 0.4, 0.0, 3.3)])
    W.bx(0.4, ww * 0.55, -0.32, -0.2, 0.0, 3.3, "brick_red_old")                      # brick + poster lower wall
    W.sign(ww * 0.3, 2.3, 2.1, 1.38, "n94g_service_ac", d=-0.19)
    W.shutter(ww * 0.55, ww - 0.4, 0.0, 3.0, "shutter_grey", rust=0.4)
    interior(W, ww * 0.55, ww - 0.4, -0.35, 8.0, 0.0, 3.3, wall="concrete_wall_rough", floor="concrete", lamps=1)
    W.bx(0.0, ww, -0.3, 0.12, 3.3, 3.62, "sign_blue")
    W.bx(0.0, ww, -0.3, 0.1, 3.62, 3.72, "sign_red")
    for u in (0.4, ww * 0.55, ww - 0.4):
        W.bx(u - 0.08, u + 0.08, 0.0, 0.16, 0.0, 3.3, "sign_blue")
    W.sign(ww * 0.25, 1.6, ww * 0.38, 0.6, "n94_frigia_ac", d=0.02)
    W.sign(ww * 0.75, 4.25, ww * 0.42, 0.28, "n94_frigia_aircon", d=0.02)
    W.sign(ww * 0.42, 5.55, ww * 0.6, 1.15, "n94_denso", d=0.02)
    W.bx(0.0, ww, -14.0, 0.0, 6.6, 6.75, "plaster_white_aged")
    E = sub(F, 0.3, -sb)                                                           # east house-office
    ew = L - ww - 0.3
    mass(E, 0.0, ew, -13.0, -0.3, -0.5, 7.2, "plaster_white_aged")
    ops = [(0.8, 2.4, 0.0, 2.6), (3.2, ew - 0.8, 0.5, 2.6), (0.8, ew - 0.8, 4.0, 6.0)]
    E.skin(0.0, ew, 0.0, 7.2, ops, "plaster_white_aged")
    E.bx(0.8, 2.4, -0.22, -0.18, 0.0, 2.6, "vendor_cart_wood")
    glass_wall(E, *ops[1], d=-0.3, cols=4, frame="window_frame_dark_wood", glass="glass_clear")
    interior(E, *ops[1][:2], -0.35, 6.0, 0.5, 2.6, lamps=2)
    win(E, *ops[2], "aluminium_frame", cols=6, key="FR", sill="plaster_white_aged")
    E.bx(0.0, ew, -0.3, 0.1, 2.8, 3.05, "sign_blue")
    E.bx(0.0, ew, -0.3, 0.1, 3.4, 3.5, "sign_red")
    E.quad((0.0, 0.0, 3.6), (ew, 0.0, 3.6), (ew, 1.7, 3.15), (0.0, 1.7, 3.15), (0, 0.3, 1), "utility_rust_heavy", both=True)
    for u in (0.3, ew / 2, ew - 0.3):
        beam(E, (u, 0.0, 2.7), (u, 1.6, 3.15), 0.05, 0.06, "metal_dark")
    E.bx(0.0, ew, -0.3, 0.1, 6.9, 7.2, "sign_blue")
    cornice(E, 0.0, ew, 7.2, out=0.15, h=0.25)
    E.ac_unit(ew - 1.0, 6.5)
    return 7.2


def n94_kopi_klepon(F, s):
    """Kopi Klepon (SV 021_x447 + 000_x457 0 deg): old Dutch house turned cafe, two dark tile hip roofs side by side,
    white walls with louvre vents, the brown Kopi Klepon band over the terrace, black picket fence on a natural-stone
    base along the walk, gravel / paver yard."""
    L = s["length"]
    sb, H = s.get("house_setback", 7.0), 3.6
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    F.bx(0.3, L - 4.0, -0.15, 0.15, -0.3, 0.55, "stone_batukali")
    picket_fence(F, 0.3, L - 4.0, h=1.6, d=0.0, step=0.16, post=2.8)
    G = sub(F, L - 4.0, 0.3)
    picket_fence(G, 0.0, 3.2, h=1.6, step=0.16, post=9.0)
    Hh = sub(F, 0.5, -sb)
    W = L - 1.0
    g0, g1 = 1.6, W * 0.6                                                           # terrace + glass (east half, photo)
    mass(Hh, 0.0, W, -13.0, -0.3, -0.5, H, "plaster_white_aged", [(g0, g1, 0.0, 2.6)])
    wo = [(u, u + 1.2, 0.6, 2.5) for u in (g1 + 0.9, g1 + 2.6, g1 + 4.3) if u + 1.2 < W - 0.4] + [(g0, g1, 0.0, 2.6)]
    Hh.skin(0.0, W, 0.0, H, wo, "plaster_white_aged")
    for a, b, c, e in wo[:-1]:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="KK", sill="plaster_white_aged")
        louvre_window(Hh, a, b, e + 0.3, e + 0.65, 0.0, "plaster_white_aged", "plaster_white_aged", 0.1)
    glass_wall(Hh, *wo[-1], d=-0.3, cols=5, frame="window_frame_dark_wood", glass="glass_clear")
    interior(Hh, g0, g1, -0.35, 8.0, 0.0, 2.6, wall="cafe_interior_wall", floor="floor_tiles_cream", lamps=2)
    Hh.bx(g0 - 0.6, g1 + 0.6, 0.0, 2.2, 2.7, 2.85, "concrete")                     # terrace roof
    for u in (g0 - 0.4, (g0 + g1) / 2, g1 + 0.4):
        Hh.bx(u - 0.08, u + 0.08, 2.0, 2.16, 0.0, 2.7, "window_frame_dark_wood")
    Hh.bx(g0 - 0.6, g1 + 0.6, 2.16, 2.22, 2.85, 3.6, "cafe_interior_dark")
    Hh.sign((g0 + g1) / 2, 3.22, g1 - g0 + 1.0, 0.74, "n94_kopi_klepon", d=2.23)
    plinth(Hh, 0.0, W, 0.5, slot="plaster_grey")
    roof(Hh, -0.7, W * 0.5 + 0.3, -13.7, 0.6, H, 3.6, "roof_dark_grey")
    roof(Hh, W * 0.42, W + 0.7, -12.0, 0.9, H, 3.9, "roof_dark_grey")
    for k in range(int(L / 4)):
        F.shrubs.append((F.xf((1.5 + k * 4.0, -0.9, 0.0)), 0.7))
    return H + 3.9


def n94_n49(F, s):
    """N49 (Jl. Naripan 49, SV 001_x477 0 deg): narrow four-storey tower, dark grey fibre-cement cladding with a
    full-height glass strip, a big gold panel (N49 letters + Garasi Autoworks), recessed dark ground floor, steel
    balcony slot on the east, black sliding gate, concrete forecourt with a tree."""
    L = s["length"]
    sb, H = s.get("house_setback", 6.0), 14.0
    apron(F, s, 0.0, L, 0.0, "concrete")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "concrete")
    T = sub(F, 0.0, -sb)
    mass(T, 0.0, L, -16.0, -0.3, -0.5, H, "plaster_dark_grey", [(0.5, L - 0.5, 0.0, 3.4)], art=False)
    glass_wall(T, 0.5, L - 0.5, 0.0, 3.4, d=-2.0, cols=4, frame="metal_dark", glass="glass_clear")
    interior(T, 0.5, L - 0.5, -2.05, 8.0, 0.0, 3.4, wall="concrete_wall_rough", floor="concrete", lamps=2)
    T.bx(0.5, L - 0.5, -2.0, -0.3, 3.35, 3.4, "plaster_dark_grey")
    gu0, gu1 = s.get("gold_u", [L * 0.25, L * 0.62])
    T.bx(gu0, gu1, -0.3, 0.25, 3.4, 11.4, "plaster_cream_aged")
    T.sign((gu0 + gu1) / 2, 7.4, gu1 - gu0, 8.0, "n94_n49_panel", d=0.26)
    glass_wall(T, 0.5, gu0 - 0.3, 3.6, H - 0.4, d=-0.6, cols=1, rows=3, frame="metal_dark", glass="glass_curtain_blue")   # balcony slot (east)
    for z in (4.6, 8.2, 11.8):
        T.railing(0.5, gu0 - 0.3, z, 1.1, 0.15, "metal_dark", 0.1)
    glass_wall(T, gu1 + 0.3, L - 0.6, 3.6, H - 0.4, d=0.0, cols=1, rows=3, frame="metal_dark", glass="window_stained_dark")
    for z in (3.4, 7.0, 10.6):
        T.bx(0.0, L, -0.3, 0.05, z - 0.1, z + 0.1, "plaster_dark_grey")
    T.bx(0.0, L, -16.0, 0.1, H, H + 0.25, "plaster_dark_grey")
    T.bx(L - 1.1, L - 0.7, 0.0, 0.1, 2.6, 3.0, "sign_blue")                          # number plate 49
    F.railing(L - 0.4, L + 4.0, 0.0, 2.2, 0.2, "cafe_steel_black", 0.1)               # black sliding gate (east)
    F.trees.append((F.xf((L * 0.45, -1.4, 0.0)), "shade_round", 7.0))
    return H


def n94_workshop(F, s):
    """Red cigarette kiosk + Workspace 53 (SV 002_x497 0 deg): low white house with a big grey tile hip roof, the
    WORKSPACE 53 board on the eave, a black steel portal frame over the drive with a white gate, kiosk at the walk."""
    L = s["length"]
    sb, H = s.get("house_setback", 6.5), 3.3
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "concrete_stained")
    K = sub(F, L - 4.2, 0.4)                                                       # red kiosk
    K.bx(0.0, 3.8, -1.4, 0.0, 0.0, 2.2, "sign_red")
    K.bx(0.2, 3.6, -0.02, 0.02, 0.9, 2.0, "products_shelf")
    K.quad((-0.2, -1.6, 2.6), (4.0, -1.6, 2.6), (4.0, 0.9, 2.2), (-0.2, 0.9, 2.2), (0, 0.3, 1), "sign_red", both=True)
    banner(K, 1.9, 1.55, 3.3, 0.93, "n94g_rokok_kopi", d=0.03, tie=0.2)
    Hh = sub(F, 0.4, -sb)
    W = L - 5.0
    mass(Hh, 0.0, W, -12.0, -0.3, -0.5, H, "plaster_white_aged", [(1.2, W - 1.0, 0.0, 2.6)])
    glass_wall(Hh, 1.2, W - 1.0, 0.0, 2.6, d=-0.3, cols=3, frame="window_frame_dark_wood", glass="glass_clear")
    interior(Hh, 1.2, W - 1.0, -0.35, 7.0, 0.0, 2.6, lamps=2)
    Hh.bx(-0.5, W + 0.5, 0.0, 1.6, 2.9, 3.05, "concrete")
    Hh.sign(W / 2, 3.3, 4.2, 0.6, "n94_workspace53", d=1.61)
    Hh.bx(W / 2 - 2.2, W / 2 + 2.2, 1.5, 1.6, 3.0, 3.6, "plaster_white_aged")
    roof(Hh, -0.8, W + 0.8, -12.8, 0.8, H, 3.8, "roof_dark_grey")
    for u in (0.3, W - 0.3):                                                        # steel portal over the drive
        F.bx(u - 0.07, u + 0.07, -0.07, 0.07, 0.0, 4.2, "cafe_steel_black")
    beam(F, (0.3, 0.0, 4.2), (W - 0.3, 0.0, 4.2), 0.1, 0.14, "cafe_steel_black")
    beam(F, (0.3, 0.0, 3.0), (W * 0.45, 0.0, 4.2), 0.06, 0.06, "cafe_steel_black")
    G = sub(F, 0.4, 0.3)
    picket_fence(G, 0.0, 3.4, h=1.6, slot="paint_white_iron", step=0.12, post=9.0, post_slot="plaster_white_aged")
    return H + 3.8


def s94_dietgo(F, s):
    """dietGO / ex Pantai Klateng block (SV 001_x477 180 deg): four storeys, white concrete frame grid (deep square bays,
    aluminium windows set back), white side wing with stacked balconies, green fascia band over a dark shop floor,
    JATINANGOR green kiosk front (east), round blade sign on a pole."""
    L = s["length"]
    sb, H = s.get("house_setback", 5.0), 13.4
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    B = sub(F, 0.0, -sb)
    gw = L * 0.72                                                                   # grid section (west), wing east
    mass(B, 0.0, L, -16.0, -0.3, -0.5, H, "plaster_white_aged", [(0.4, gw - 0.3, 0.0, 3.4), (gw + 0.5, L - 0.4, 0.0, 3.0)], art=False)
    glass_wall(B, 0.4, gw - 0.3, 0.0, 3.4, d=-0.3, cols=5, frame="metal_dark", glass="glass_clear")
    interior(B, 0.4, gw - 0.3, -0.35, 9.0, 0.0, 3.4, lamps=3)
    glass_wall(B, gw + 0.5, L - 0.4, 0.0, 3.0, d=-0.3, cols=2, frame="paint_green_aged", glass="glass_clear")
    interior(B, gw + 0.5, L - 0.4, -0.35, 6.0, 0.0, 3.0, lamps=1)
    B.bx(0.0, gw, -0.3, 0.2, 3.4, 4.1, "paint_green_aged")
    B.bx(gw + 0.3, L, -0.3, 0.2, 3.0, 3.6, "paint_green_aged")
    nc, nr = 6, 3
    for r in range(nr):                                                            # recessed windows in the grid
        z0 = 4.4 + r * 3.0
        for c in range(nc):
            a = 0.3 + c * (gw - 0.3) / nc
            b = a + (gw - 0.3) / nc
            B.bx(a + 0.12, b - 0.12, -0.95, -0.9, z0 + 0.15, z0 + 2.75, "glass_curtain_blue")
            B.bx(a + 0.12, b - 0.12, -0.9, -0.85, z0 + 1.35, z0 + 1.42, "aluminium_frame")
            B.bx(a + 0.12, b - 0.12, -0.3, 0.0, z0, z0 + 0.15, "plaster_white_aged")
    for c in range(nc + 1):                                                        # deep frame grid
        u = 0.3 + c * (gw - 0.3) / nc
        B.bx(u - 0.12, u + 0.12, -0.9, 0.35, 4.1, H - 0.3, "plaster_white_aged")
    for r in range(nr + 1):
        z = 4.25 + r * 3.0
        B.bx(0.18, gw + 0.12, -0.9, 0.35, z, z + 0.18, "plaster_white_aged")
    B.bx(-0.1, gw + 0.2, -0.9, 0.45, H - 0.4, H, "plaster_white_aged")
    for r in range(nr):                                                            # wing: stacked louvres + balconies
        z0 = 4.4 + r * 3.0
        louvre_window(B, gw + 0.6, L - 0.6, z0 + 0.4, z0 + 2.6, 0.0, "aluminium_frame", "aluminium_frame", 0.12)
        B.bx(gw + 0.3, L - 0.2, 0.0, 0.9, z0 - 0.15, z0, "concrete")
    B.bx(gw + 0.6, L - 0.6, -0.02, 0.06, 3.7, 4.2, "sign_green")
    B.ac_unit(2.0, 7.2)
    B.ac_unit(gw - 1.0, 10.2)
    pu = 0.8                                                                        # round blade sign at the walk (west)
    wd = s.get("walk_d", [5.0, 5.0])[0] - 0.5
    F.bx(pu - 0.08, pu + 0.08, wd - 0.08, wd + 0.08, -0.3, 5.4, "steel_painted_grey")
    F.bx(pu - 0.9, pu + 0.9, wd - 0.1, wd + 0.1, 3.6, 5.2, "plaster_white_aged")
    F.sign(pu, 4.4, 1.6, 1.0, "n94_dietgo", d=wd + 0.11)
    return H


def s94_graffiti_house(F, s):
    """Old shop-house with a long concrete canopy, tagged walls, brown timber lattice screen and a tile hip roof behind
    (SV 003_x516 180 deg); steel fence with a gate on the property line, rubbish cart on the apron."""
    L = s["length"]
    sb, H = s.get("house_setback", 4.0), 3.4
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "concrete_stained")
    F.railing(0.3, L - 0.3, 0.0, 1.7, 0.0, "steel_painted_grey", 0.13)
    for u in (0.3, L / 2, L - 0.3):
        F.bx(u - 0.06, u + 0.06, -0.06, 0.06, 0.0, 1.8, "steel_painted_grey")
    Hh = sub(F, 0.4, -sb)
    W = L - 0.8
    mass(Hh, 0.0, W, -12.0, -0.3, -0.5, H, "plaster_grey")
    Hh.bx(0.3, W * 0.65, -0.32, -0.28, 0.2, 2.8, "graffiti_tags")
    Hh.bx(W * 0.65, W - 0.4, -0.06, 0.04, 0.0, 2.9, "roster_tile")                    # brown lattice screen
    Hh.bx(W * 0.65, W - 0.4, -0.3, -0.25, 0.0, 2.9, "cafe_interior_dark")
    Hh.bx(-0.4, W + 0.4, -0.3, 1.8, 2.9, 3.15, "concrete_moldy")                        # canopy slab
    Hh.bx(-0.4, W + 0.4, 1.7, 1.8, 3.15, 3.5, "concrete_moldy")
    Hh.grime_streaks(-0.4, W + 0.4, 2.9, 3.5, 10, "concrete_stained", d=1.81)
    roof(Hh, -0.6, W + 0.6, -12.6, 0.6, H + 0.3, 3.6, "roof_tile_red")
    cart = sub(F, 3.0, -1.5)
    cart.bx(0.0, 2.0, -1.0, 0.0, 0.4, 1.3, "sign_blue")
    for u in (0.3, 1.7):
        cart.bx(u - 0.03, u + 0.03, -1.1, 0.1, 0.0, 0.4, "metal_dark")
    return H + 3.9


def n94_barber_stb(F, s):
    """Barbershop house + neighbour selling set-top boxes (SV 003_x516 0 deg): two old tile-roof houses, white picket
    fence (barber, east) and brown picket fence with the JUAL STB banner (west), barber pole + board on a post,
    shop window with a lit interior, wooden door."""
    L = s["length"]
    sb, H = s.get("house_setback", 4.0), 3.5
    bw = L - s.get("barber_w", 10.0)                                                # barber house: u bw .. L (west, photo left)
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    picket_fence(F, bw + 3.2, L - 0.3, h=1.25, slot="paint_white_iron", step=0.12, post=2.0, post_slot="plaster_white_aged")
    picket_fence(F, 0.3, bw - 0.3, h=1.4, slot="window_frame_dark_wood", step=0.14, post=2.2, post_slot="brick_red_old")
    banner(F, bw * 0.5, 1.0, 2.6, 0.86, "n94g_jual_stb", d=0.06, tie=0.3)
    for k, (u0, u1, roofmat) in enumerate(((bw + 0.4, L - 0.4, "roof_tile_red"), (0.4, bw - 0.4, "roof_dark_grey"))):
        Hh = sub(F, u0, -sb)
        W = u1 - u0
        if k == 0:
            mass(Hh, 0.0, W, -11.0, -0.3, -0.5, H, "plaster_white_aged", [(0.8, 4.2, 0.0, 2.6)])
            glass_wall(Hh, 0.8, 4.2, 0.0, 2.6, d=-0.3, cols=2, frame="aluminium_frame", glass="glass_clear")
            interior(Hh, 0.8, 4.2, -0.35, 5.0, 0.0, 2.6, wall="cafe_interior_wall", lamps=1)
            Hh.bx(1.2, 1.9, -3.0, -2.4, 0.0, 1.0, "cafe_interior_dark")                    # barber chair
            Hh.bx(0.9, 4.1, -5.3, -5.25, 0.9, 2.0, "glass_curtain_blue")                   # mirror wall
            wo = [(W - 2.6, W - 1.4, 0.9, 2.5)]
            Hh.skin(0.0, W, 0.0, H, wo + [(0.8, 4.2, 0.0, 2.6)], "plaster_white_aged")
            plang(Hh, 2.5, 2.75, 2.2, 1.08, "n94g_barbershop", d=0.2, pole_h=3.4)
            P = Hh.xf((4.6, 0.25, 1.2))                                                     # barber pole
            cylinder(F.g, P[0], P[1], P[2], P[2] + 1.0, 0.09, mat=F.S("barrier_paint_red"))
            cylinder(F.g, P[0], P[1], P[2] + 0.35, P[2] + 0.65, 0.092, mat=F.S("sign_blue"))
        else:
            mass(Hh, 0.0, W, -11.0, -0.3, -0.5, H, "plaster_old_white")
            wo = [(1.0, 2.2, 0.9, 2.5), (W - 2.2, W - 1.0, 0.9, 2.5)]
            Hh.skin(0.0, W, 0.0, H, wo + [(W / 2 - 0.5, W / 2 + 0.5, 0.0, 2.3)], "plaster_old_white")
            Hh.bx(W / 2 - 0.5, W / 2 + 0.5, -0.22, -0.18, 0.0, 2.3, "vendor_cart_wood")
        for a, b, c, e in wo:
            win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key=f"BS{k}", sill="plaster_white_aged")
        roof(Hh, -0.7, W + 0.7, -11.7, 0.7, H, 3.5, roofmat)
    return H + 3.5


# ------------------------------------------------------------------------- east extension to Jl. Embong (2026-12-17)
# user 2026-12-17: "sampe simpang jalan embong aja deh ... jangan kosong ... view ke arah perempatan jalan sunda tetep
# harus terlihat". Street View Oct 2026, data/references/sv_1994f (1024x576, hfov 90). Sizes ESTIMATED.

def pkl_cart(F, u, d, tarp=True, k=0, lean=None):
    """Street-food push cart (PKL, braga_geo.gerobak_pkl: glass-case cart of SV 003_x691 180 deg) under a sagging blue
    tarp (braga_geo.tarp_sag) on two front poles, stools beside it; customer side faces the walk (+d).
    lean = wall top z: the tarp is tied to the wall top and slopes down over the cart (SV 003_x691 90 / 180 deg).
    A bare bulb under the tarp lights the cart at night (user 2026-12-17: carts read as black boxes)."""
    from braga_geo import gerobak_pkl, tarp_sag
    gerobak_pkl(F.g, lambda q: F.xf((u - q[0], d - q[1], q[2])),                     # 180 deg: local -y faces the walk
                {"frame": F.S(("awning_maroon", "plaster_lightblue_aged", "paint_green_aged")[k % 3]),
                 "panel": F.S(("paint_white_iron", "plaster_lightblue_aged", "paint_mint")[k % 3]),
                 "wood": F.S("vendor_cart_wood"), "glass": F.S("glass_clear"), "alu": F.S("metal_box_grey"),
                 "tyre": F.S("train_rubber"), "steel": F.S("metal_box_grey"), "lpg": F.S("paint_green_aged"),
                 "roof": F.S("zinc_corrugated"),
                 "goods": [F.S(n_) for n_ in ("sign_red", "paint_yellow", "paint_orange", "cafe_wood_top")],
                 "sticker": F.S("pkl_sticker_%d" % (k % 3 + 1))},                   # Gemini menu stickers (2026-12-18)
                roof=not tarp, seed=k + 17)
    zf = 1.95                                                                        # tarp front edge (pole tops)
    if tarp:
        yb, zb_ = (0.0, lean) if lean else (d - 0.95, 2.3)
        tarp_sag(F.g, lambda q: F.xf(q), u - 1.3, u + 1.3, yb, d + 0.9, zb_, zf, F.S("tarp_blue"), seed=k)
        for uu in (u - 1.2, u + 1.2):                                               # front poles (+ back poles if free)
            F.bx(uu - 0.018, uu + 0.018, d + 0.86, d + 0.9, 0.0, zf, "metal_dark")
            if not lean:
                F.bx(uu - 0.018, uu + 0.018, d - 0.97, d - 0.93, 0.0, zb_, "metal_dark")
        F.bx(u - 0.005, u + 0.005, d - 0.005, d + 0.005, 1.72, zf - 0.05, "metal_dark")   # bulb cord + bare bulb
        F.bx(u - 0.035, u + 0.035, d - 0.035, d + 0.035, 1.64, 1.72, "lamp_glass")
        F.int_lights.append(F.xf((u, d, 1.6)))
    from braga_geo import stool_plastic, bucket_plastic
    stool_plastic(F.g, lambda q: F.xf((u + 1.3 + q[0], d - 0.05 + q[1], q[2])), F.S(("sign_red", "sign_blue", "sign_green")[k % 3]))
    stool_plastic(F.g, lambda q: F.xf((u - 1.35 + q[0], d + 0.3 + q[1], q[2])), F.S("sign_green"))
    bucket_plastic(F.g, lambda q: F.xf((u - 0.4 + q[0], d + 0.55 + q[1], q[2])), F.S("paint_orange"))


def n94_rental_garage(F, s):
    """Carport shop west of the grey villa (SV 001_x657 0 deg): flat roof on steel posts with a grey panel fascia,
    DISEWA banner, black side fence + sliding gate, old red-tile house behind (u = 0 at the east end)."""
    L = s["length"]
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.0, L, -6.0, 0.0, -0.4, 0.03, "concrete_stained")
    for u in (0.3, L - 0.3):
        F.bx(u - 0.06, u + 0.06, -0.06, 0.06, 0.0, 3.0, "metal_dark")
    F.bx(0.0, L, -6.0, 0.2, 3.0, 3.15, "concrete")
    F.bx(0.0, L, -0.05, 0.25, 3.15, 4.3, "plaster_grey")                                # grey panel fascia
    for k in range(int(L / 1.2)):
        F.bx(0.3 + k * 1.2, 0.33 + k * 1.2, 0.25, 0.27, 3.2, 4.25, "metal_box_grey")
    banner(F, L * 0.45, 2.55, 2.3, 0.5, "n94_disewa", d=0.08, tie=0.15)
    F.railing(0.0, 1.4, 0.0, 1.5, 0.0, "cafe_steel_black", 0.12)
    Hh = sub(F, -0.5, -6.0)
    mass(Hh, 0.0, L + 1.0, -10.0, -0.3, -0.5, 3.6, "plaster_white_aged")
    Hh.skin(0.0, L + 1.0, 0.0, 3.6, [(1.2, 3.2, 0.0, 2.4)], "plaster_white_aged")
    Hh.shutter(1.2, 3.2, 0.0, 2.4, "shutter_grey", rust=0.4)
    roof(Hh, -0.6, L + 1.6, -10.6, 0.6, 3.6, 3.0, "roof_tile_red")
    F.ac_unit(L - 1.0, 2.4, d=-6.3)
    return 6.6


def n94_grey_villa(F, s):
    """Grey two-storey modern villa (SV 001_x657 0 deg): pale grey walls with dark grey bands, brown-framed windows in
    dark surrounds, recessed garage shutter, porch pillars, flat roof with a parapet; black bar fence on a low grey
    wall with square pillars on the property line."""
    L = s["length"]
    sb, H = s.get("house_setback", 4.5), 7.6
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    bar_fence(F, 0.0, L, h=1.7, slot="cafe_steel_black", post=3.0, post_slot="plaster_grey")
    Hh = sub(F, 0.3, -sb)
    W = L - 0.6
    mass(Hh, 0.0, W, -12.0, -0.3, -0.5, H, "plaster_grey")
    gar = (W - 4.6, W - 1.0, 0.0, 2.7)
    ops = [gar, (1.0, 3.0, 0.0, 2.6), (4.0, 6.4, 0.7, 2.6), (1.0, 2.0, 4.1, 6.3), (3.2, 4.2, 4.1, 6.3),
           (5.4, 6.4, 4.1, 6.3), (W - 4.2, W - 3.2, 4.1, 6.3), (W - 2.2, W - 1.2, 4.1, 6.3)]
    Hh.skin(0.0, W, 0.0, H, ops, "plaster_grey")
    Hh.shutter(*gar, "shutter_grey", rust=0.1)
    glass_wall(Hh, *ops[1], d=-0.3, cols=2, frame="window_frame_dark_wood", glass="window_stained_dark")
    for a, b, c, e in ops[2:]:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=1, rows=2, key="GV", sill="plaster_dark_grey",
            surround="plaster_dark_grey")
    for zz in (3.3, H - 0.4):                                                       # dark grey bands
        Hh.bx(-0.1, W + 0.1, -0.3, 0.15, zz, zz + 0.4, "plaster_dark_grey")
    for u in (0.6, 7.2):                                                            # porch pillars + slab
        Hh.bx(u - 0.2, u + 0.2, 1.4, 1.8, 0.0, 3.3, "plaster_white_aged")
    Hh.bx(0.2, 7.6, -0.3, 2.0, 3.3, 3.55, "plaster_white_aged")
    Hh.bx(-0.2, W + 0.2, -12.2, 0.25, H, H + 0.15, "plaster_dark_grey")
    Hh.bx(0.0, W, -0.3, -0.1, H + 0.15, H + 0.9, "plaster_grey")                    # parapet
    Hh.bx(W - 1.0, W - 0.2, -1.0, -0.2, H + 0.15, H + 1.4, "plaster_dark_grey")      # stair box
    for u in (2.6, 4.8):
        Hh.ac_unit(u, 3.9)
    downpipe(Hh, 0.2, H)
    return H + 1.4


def n94_brown_house(F, s):
    """Low modern house (SV 002_x676 0 deg): dark brown tile hip roof, white walls with dark timber window frames,
    horizontal timber slat fence on a stone-faced planter wall with shrubs, carport under a black metal roof, satellite
    dish and a steel water-tank tower."""
    L = s["length"]
    sb, H, rise = s.get("house_setback", 5.0), 3.6, 2.4
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "driveway_pavers")
    gu = s.get("gate_u", [L - 5.0, L - 1.0])
    for a, b in ((0.0, gu[0]), (gu[1], L)):                                       # stone planter + slat fence
        F.bx(a, b, -0.5, 0.0, 0.0, 0.6, "stone_batukali")
        F.bx(a + 0.05, b - 0.05, -0.45, -0.05, 0.6, 0.75, "hedge_leaves")
        for k in range(9):
            F.bx(a, b, -0.06, 0.0, 0.85 + k * 0.17, 0.97 + k * 0.17, "wood_slats")
        for u in (a, b - 0.12):
            F.bx(u, u + 0.12, -0.12, 0.0, 0.0, 2.4, "metal_dark")
    F.railing(gu[0], gu[1], 0.0, 1.6, 0.0, "cafe_steel_black", 0.1)                  # sliding gate
    Hh = sub(F, 0.5, -sb)
    W = L - 6.5
    mass(Hh, 0.0, W, -12.0, -0.3, -0.5, H, "plaster_white_aged")
    ops = [(0.8, 2.2, 0.8, 2.6), (3.0, 5.6, 0.0, 2.6), (6.4, 7.8, 0.8, 2.6)]
    ops = [o for o in ops if o[1] < W - 0.4]
    Hh.skin(0.0, W, 0.0, H, ops, "plaster_white_aged")
    for a, b, c, e in ops:
        if c == 0.0:
            glass_wall(Hh, a, b, c, e, d=-0.3, cols=3, frame="window_frame_dark_wood", glass="window_stained_dark")
        else:
            win(Hh, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="BH", sill="stone_batukali")
    plinth(Hh, 0.0, W, 0.5, slot="stone_batukali")
    roof(Hh, -0.7, W + 0.7, -12.7, 0.7, H, rise, "roof_dark_grey")
    C = sub(F, W + 0.6, -sb)                                                        # carport (black metal roof)
    for u in (0.2, L - W - 1.4):
        C.bx(u - 0.06, u + 0.06, -0.06, 0.06, 0.0, 2.9, "metal_dark")
    C.quad((0.0, -9.0, 3.4), (L - W - 1.2, -9.0, 3.4), (L - W - 1.2, 0.4, 2.9), (0.0, 0.4, 2.9), (0, 0.3, 1),
           "roof_dark_grey", both=True)
    C.bx(0.0, L - W - 1.2, -9.0, -0.2, -0.4, 0.03, "concrete_stained")
    P = Hh.xf((W - 1.5, -9.0, H + 0.5))                                             # satellite dish on a mast
    cylinder(F.g, P[0], P[1], P[2], P[2] + 2.0, 0.03, 6, F.S("metal_dark"))
    Hh.bx(W - 1.9, W - 1.1, -8.95, -8.85, H + 2.0, H + 2.8, "paint_white_iron")
    T = Hh.xf((W - 3.0, -10.5, 0.0))                                                # water-tank tower
    for du, dd in ((-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)):
        Hh.bx(W - 3.0 + du - 0.04, W - 3.0 + du + 0.04, -10.5 + dd - 0.04, -10.5 + dd + 0.04, 0.0, H + 3.0, "metal_dark")
    cylinder(F.g, T[0], T[1], F.gz + H + 3.0, F.gz + H + 4.2, 0.6, 12, F.S("glass_curtain_blue"))
    return H + 4.2


def n94_palm_house(F, s):
    """White house at the lane corner (SV 004_x696 0 deg): dark metal gable roof with deep eaves, white walls, wide
    timber windows, white low wall with a hedge, two palms and a shade tree in the front yard."""
    L = s["length"]
    sb, H, rise = s.get("house_setback", 6.0), 3.5, 2.2
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.03, "ground_dirt_grass")
    F.bx(L - 4.5, L - 0.5, -sb, 0.0, -0.4, 0.04, "driveway_pavers")
    F.bx(0.0, L - 4.5, -0.3, 0.0, 0.0, 0.9, "plaster_white_aged")
    F.bx(0.05, L - 4.55, -0.9, -0.3, 0.0, 1.5, "hedge_leaves")
    F.railing(L - 4.5, L - 0.5, 0.0, 1.5, 0.0, "cafe_steel_black", 0.1)
    Hh = sub(F, 0.5, -sb)
    W = L - 1.0
    mass(Hh, 0.0, W, -11.0, -0.3, -0.5, H, "plaster_white_aged")
    ops = [(1.0, 3.6, 0.7, 2.6), (4.6, 6.2, 0.0, 2.5), (7.2, 9.8, 0.7, 2.6)]
    ops = [o for o in ops if o[1] < W - 0.4]
    Hh.skin(0.0, W, 0.0, H, ops, "plaster_white_aged")
    for a, b, c, e in ops:
        win(Hh, a, b, c, e, "window_frame_dark_wood", cols=3 if b - a > 2 else 1, rows=2 if c > 0 else 1, key="PH",
            sill="plaster_white_aged")
    gable_roof_d(Hh, -0.9, W + 0.9, 1.0, -11.6, H, rise, slot="roof_dark_grey", ov=0.9, front_wall="plaster_white_aged")
    for u, preset, h in ((1.2, "palm", 8.5), (3.4, "palm", 7.5), (L - 6.0, "shade_round", 7.0)):
        F.trees.append((F.xf((u, -sb * 0.5, 0.0)), preset, h))
    return H + rise


def n94_corner_block(F, s):
    """Four-storey modern block east of the lane (SV 004_x696 0 deg): white walls, black steel window frames in
    floor-high bands, dark slab edges, open parking ground floor with a roller door, rooftop railing (u = L at the
    lane)."""
    L = s["length"]
    H = 14.0
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    mass(F, 0.0, L, -14.0, -0.3, -0.5, H, "plaster_white_aged", [(0.5, L - 4.0, 0.0, 3.2)], art=False)
    F.skin(0.0, L, 0.0, 3.6, [(0.5, L - 4.0, 0.0, 3.2), (L - 3.4, L - 0.6, 0.0, 2.9)], "plaster_white_aged")
    F.shutter(L - 3.4, L - 0.6, 0.0, 2.9, "shutter_grey", rust=0.1)
    F.bx(0.5, L - 4.0, -6.0, -0.3, -0.4, 0.02, "concrete_stained")
    F.bx(0.5, L - 4.0, -6.0, -5.9, 0.0, 3.2, "plaster_grey")
    for fl in range(3):
        z0 = 3.6 + fl * 3.3
        F.bx(-0.1, L + 0.1, -0.3, 0.25, z0 - 0.2, z0 + 0.1, "metal_dark")
        glass_wall(F, 0.4, L - 0.4, z0 + 0.4, z0 + 3.0, d=-0.1, cols=max(3, int(L / 1.6)), frame="metal_dark",
                   glass="window_stained_dark", fw=0.06)
        F.bx(0.4, L - 0.4, -0.4, -0.1, z0 + 0.1, z0 + 3.1, "cafe_interior_dark")
    F.bx(-0.1, L + 0.1, -0.3, 0.25, H - 0.3, H, "metal_dark")
    F.railing(0.0, L, H, 1.1, 0.0, "cafe_steel_black", 0.12)
    for u in (1.2, 3.0, L - 2.0):
        F.ac_unit(u, 6.7, d=0.25)
    F.bx(L - 0.3, L + 0.1, -14.0, 0.25, 0.0, H, "plaster_grey")                       # lane-side return
    return H + 1.1


# ---- south side (u = 0 at the west end)
def s94_jne(F, s):
    """JNE Naripan (SV 001_x657 180 deg): white two-storey, grey roller shutter + red-framed glass door, upper floor
    with a balcony rail and the blue JNE NARIPAN band, JNE light box on a pole; east: grey steel gate and fence in
    front of an old white house with a balustrade parapet. Motorbike parking on the apron."""
    L = s["length"]
    wj = s.get("jne_w", 8.5)
    apron(F, s, 0.0, L, 0.0, "driveway_pavers")
    H = 7.4
    mass(F, 0.0, wj, -13.0, -0.3, -0.5, H, "plaster_white_aged")
    ops = [(0.6, 3.4, 0.0, 2.8), (4.0, 5.4, 0.0, 2.6), (6.0, wj - 0.6, 0.0, 2.8), (1.0, wj - 1.0, 4.2, 6.2)]
    F.skin(0.0, wj, 0.0, H, ops, "plaster_white_aged")
    F.shutter(*ops[0], "shutter_grey", rust=0.3)
    glass_wall(F, *ops[1], d=-0.3, cols=1, frame="barrier_paint_red", glass="glass_clear")
    F.shutter(*ops[2], "shutter_grey", rust=0.2)
    interior(F, 4.0, 5.4, -0.35, 6.0, 0.0, 2.8, lamps=1)
    win(F, *ops[3], "aluminium_frame", cols=4, key="JNE", sill="plaster_white_aged")
    F.bx(-0.1, wj + 0.1, -0.3, 1.2, 3.2, 3.45, "concrete")                           # balcony slab
    F.railing(0.0, wj, 3.45, 1.0, 1.1, "paint_white_iron", 0.12)
    F.bx(0.4, 4.6, 1.15, 1.22, 3.5, 4.3, "sign_blue")
    F.sign(2.5, 3.9, 4.0, 0.75, "n94_jne_band", d=1.23)
    pu, wd = wj + 0.6, s.get("walk_d", [5.0, 5.0])[0] - 0.8                          # JNE light box on a pole
    F.bx(pu - 0.06, pu + 0.06, wd - 0.06, wd + 0.06, -0.3, 2.6, "metal_dark")
    F.bx(pu - 0.45, pu + 0.45, wd - 0.12, wd + 0.12, 2.6, 4.2, "plaster_white_aged")
    F.sign(pu, 3.4, 0.86, 1.5, "n94_jne_box", d=wd + 0.13)
    cornice(F, 0.0, wj, H, out=0.12)
    for k in range(9):                                                              # parked motorbikes (low boxes)
        u = 0.6 + k * 0.85
        F.bx(u, u + 0.35, 1.8, 3.6, 0.0, 0.95, ("metal_dark", "sign_red", "paint_white_iron")[k % 3])
    G = sub(F, wj, 0.0)                                                             # gate + fence + old house
    W = L - wj
    G.bx(0.0, W, -0.3, 0.0, 0.0, 0.5, "plaster_grey")
    G.railing(0.0, W * 0.45, 0.5, 1.6, -0.15, "steel_painted_grey", 0.09)
    G.bx(W * 0.45, W * 0.45 + 3.6, -0.2, -0.1, 0.0, 2.3, "steel_painted_grey")       # solid sliding gate
    G.railing(W * 0.45 + 3.6, W, 0.5, 1.6, -0.15, "steel_painted_grey", 0.09)
    O = sub(G, 0.4, -6.0)
    mass(O, 0.0, W - 0.8, -12.0, -0.3, -0.5, 7.0, "plaster_white_aged")
    oo = [(0.8, 2.0, 0.8, 2.8), (2.8, 4.0, 0.0, 2.8), (4.8, 6.0, 0.8, 2.8), (0.8, 2.0, 4.0, 6.0), (2.8, 4.0, 4.0, 6.0),
          (4.8, 6.0, 4.0, 6.0)]
    oo = [o for o in oo if o[1] < W - 1.2]
    O.skin(0.0, W - 0.8, 0.0, 7.0, oo, "plaster_white_aged")
    for a, b, c, e in oo:
        win(O, a, b, c, e, "window_frame_dark_wood", cols=2, rows=2, key="JO", sill="plaster_white_aged")
    O.bx(-0.1, W - 0.7, -0.3, 0.2, 7.0, 7.25, "plaster_white_aged")
    for k in range(int((W - 0.8) / 0.32)):                                          # balustrade parapet
        O.bx(0.1 + k * 0.32, 0.22 + k * 0.32, -0.25, -0.13, 7.25, 7.9, "plaster_white_aged")
    O.bx(-0.1, W - 0.7, -0.3, 0.0, 7.9, 8.05, "plaster_white_aged")
    F.trees.append((F.xf((wj + 2.5, s.get("walk_d", [5.0, 5.0])[1] - 1.2, 0.0)), "shade_spreading", 10.0))
    return 8.0


def s94_shops_e(F, s):
    """Old shop-houses west of Madame (SV 002_x676 180 deg): three two-storey units with grey shutters, a long concrete
    canopy, balcony windows above; at the east end a narrow four-storey with a red balcony panel and a zinc-awning
    kiosk (u = 0 at the west end)."""
    L = s["length"]
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    wn = 4.2                                                                       # narrow tower (east)
    H = 7.6
    mass(F, 0.0, L - wn, -13.0, -0.3, -0.5, H, "plaster_cream_aged")
    n = max(2, int((L - wn) / 4.0))
    w = (L - wn) / n
    ops = []
    for k in range(n):
        u0 = k * w
        ops += [(u0 + 0.4, u0 + w - 0.4, 0.0, 2.9), (u0 + 0.7, u0 + w - 0.7, 4.3, 6.3)]
    F.skin(0.0, L - wn, 0.0, H, ops, "plaster_cream_aged")
    for k, (a, b, c, e) in enumerate(ops):
        if c == 0.0:
            F.shutter(a, b, c, e, "shutter_grey", rust=0.5 if k % 4 else 0.2)
        else:
            win(F, a, b, c, e, "window_frame_dark_wood", cols=3, rows=2, key="SE", sill="plaster_cream_aged")
    F.bx(0.0, L - wn, -0.3, 1.6, 3.3, 3.5, "concrete_stained")                     # long canopy
    F.bx(0.0, L - wn, 1.5, 1.6, 3.0, 3.5, "concrete_stained")
    cornice(F, 0.0, L - wn, H, out=0.15)
    for k in range(n):
        F.ac_unit(k * w + w / 2, 6.6)
    T = sub(F, L - wn, 0.0)
    Ht = 14.0
    mass(T, 0.0, wn, -12.0, -0.3, -0.5, Ht, "plaster_white_aged", [(0.3, wn - 0.3, 0.0, 3.0)], art=False)
    T.skin(0.0, wn, 0.0, Ht, [(0.3, wn - 0.3, 0.0, 3.0)] + [(0.5, wn - 0.5, z, z + 2.0) for z in (4.3, 7.5, 10.7)],
           "plaster_white_aged")
    interior(T, 0.3, wn - 0.3, -0.35, 5.0, 0.0, 3.0, lamps=1)
    for k in range(3):
        T.bx(0.5, wn - 0.5, -2.5, -2.2, 0.0, 2.0, "products_shelf")
    for z in (4.3, 7.5, 10.7):
        win(T, 0.5, wn - 0.5, z, z + 2.0, "aluminium_frame", cols=2, key="SET", sill="plaster_white_aged")
    T.bx(0.2, wn - 0.2, 0.0, 0.9, 6.5, 7.3, "barrier_paint_red")                     # red balcony panel
    T.bx(0.2, wn - 0.2, 0.0, 0.9, 6.4, 6.5, "concrete")
    T.quad((-0.3, 0.0, 3.4), (wn + 0.3, 0.0, 3.4), (wn + 0.3, 2.2, 3.0), (-0.3, 2.2, 3.0), (0, 0.3, 1),
           "zinc_corrugated", both=True)
    T.bx(0.3, wn - 0.3, 2.15, 2.22, 2.55, 3.0, "sign_board_yellow")
    cornice(T, 0.0, wn, Ht, out=0.1)
    return Ht


def s94_madame(F, s):
    """Klinik Pratama Madame (SV 002_x676 180 deg + the user's screenshot of Jl. Naripan 62): five storeys, cream walls,
    big white billboard on the upper facade, black MADAME BEAUTY CLINIC band over a glass clinic front, round glass
    corner tower at the Embong corner (u = L) with cream floor rings and a fan-shaped steel crown; dental-practice
    board, parking apron with a P sign."""
    L = s["length"]
    H = 16.5
    R = s.get("tower_r", 2.4)
    apron(F, s, 0.0, L + 2.0, 0.0, "driveway_pavers")
    W = L - R
    mass(F, 0.0, W, -14.0, -0.3, -0.5, H, "plaster_cream_aged", [(0.5, W - 0.3, 0.0, 3.4)], art=False)
    ups = [(0.6, 3.6, z, z + 2.2) for z in (4.6, 7.8, 11.0)]
    F.skin(0.0, W, 0.0, H, [(0.5, W - 0.3, 0.0, 3.4)] + ups, "plaster_cream_aged")
    glass_wall(F, 0.5, W - 0.3, 0.0, 3.4, d=-0.3, cols=4, transom=[2.6], frame="metal_dark", glass="glass_clear")
    interior(F, 0.5, W - 0.3, -0.35, 9.0, 0.0, 3.4, wall="plaster_white_aged", floor="wall_tiles_white", lamps=3)
    for a, b, c, e in ups:
        win(F, a, b, c, e, "aluminium_frame", cols=2, key="MD", sill="plaster_cream_aged")
    F.bx(0.0, W, -0.3, 0.6, 3.4, 4.4, "metal_dark")                                  # black fascia band
    F.sign(W * 0.55, 3.9, min(5.2, W - 0.6), 0.95, "n94_madame_fascia", d=0.61)
    bw = min(5.4, W - 4.2)                                                         # billboard
    F.bx(W - bw - 0.3, W - 0.1, 0.0, 0.35, 4.6, 12.6, "metal_box_grey")
    F.sign(W - bw / 2 - 0.2, 8.6, bw, 7.8, "n94_madame_board", d=0.36)
    F.bx(0.4, 3.0, -0.3, 0.15, 3.55, 4.2, "plaster_white_aged")                       # dental practice board
    F.sign(1.7, 3.87, 2.4, 0.5, "n94_dokter_gigi", d=0.16)
    for zz in (7.2, 10.4, 13.6):
        F.bx(-0.1, W, -0.3, 0.4, zz, zz + 0.25, "plaster_cream_aged")
    cornice(F, 0.0, W, H, out=0.12)
    C = F.xf((W, -R + 0.2, 0.0))                                                   # round glass corner tower
    gz = F.gz
    cylinder(F.g, C[0], C[1], gz + 0.0, gz + 3.4, R - 0.15, 20, F.S("glass_clear"))
    cylinder(F.g, C[0], C[1], gz + 3.4, gz + H, R - 0.1, 20, F.S("glass_curtain_blue"))
    for zz in [3.3] + [4.4 + 3.2 * k for k in range(4)]:
        cylinder(F.g, C[0], C[1], gz + zz, gz + zz + 0.4, R + 0.08, 20, F.S("plaster_cream_aged"))
    cylinder(F.g, C[0], C[1], gz + H, gz + H + 0.3, R + 0.15, 20, F.S("plaster_cream_aged"))
    for k in range(16):                                                             # mullions
        a = math.pi * k / 8
        q = (C[0] + math.cos(a) * R, C[1] + math.sin(a) * R)
        cylinder(F.g, q[0], q[1], gz + 0.0, gz + H, 0.05, 4, F.S("metal_dark"))
    for k in range(10):                                                             # fan crown (steel ribs)
        a = math.pi * k / 9 - math.pi / 2 + math.atan2(F.N[1], F.N[0])               # fan opens to the street
        dx, dy = math.cos(a), math.sin(a)
        p = (C[0] + dx * 0.3, C[1] + dy * 0.3, gz + H + 0.3)
        q = (C[0] + dx * (R + 0.9), C[1] + dy * (R + 0.9), gz + H + 2.6)
        from braga_geo import box as _box
        _box(F.g, -0.03, 0.03, -0.03, 0.03, 0.0, math.dist(p, q), F.S("metal_dark"),
             xf=lambda v, p=p, q=q: _along(p, q, v))
    pu, wd = L + 1.2, s.get("walk_d", [5.0, 5.0])[1] - 1.0                          # P sign
    F.bx(pu - 0.04, pu + 0.04, wd - 0.04, wd + 0.04, -0.3, 2.2, "steel_painted_grey")
    F.bx(pu - 0.25, pu + 0.25, wd + 0.04, wd + 0.07, 1.7, 2.2, "sign_blue")
    return H + 2.6


def _along(p, q, v):
    """Local box vertex v (x, y across, z along) mapped onto the segment p -> q (beam helper for the crown)."""
    L = math.dist(p, q)
    t = [(q[i] - p[i]) / L for i in range(3)]
    a = (-t[1], t[0], 0.0)
    na = math.hypot(a[0], a[1]) or 1.0
    a = (a[0] / na, a[1] / na, 0.0)
    b = (t[1] * a[2] - t[2] * a[1], t[2] * a[0] - t[0] * a[2], t[0] * a[1] - t[1] * a[0])
    return tuple(p[i] + a[i] * v[0] + b[i] * v[1] + t[i] * v[2] for i in range(3))


def s94_green_wall(F, s):
    """Walled compound on the Embong SE corner (SV 003_x691 90 deg + 004_x696 180 deg): lime-yellow plastered wall
    with vertical slit vents and a dark green base, rounded at the Embong corner (u = 0), a yellow two-storey building
    behind it, PKL carts with blue tarps along the walk."""
    L = s["length"]
    Hw = 2.7
    apron(F, s, 0.0, L, 0.0, "concrete_stained")
    F.bx(0.6, L, -0.3, 0.0, 0.0, 0.8, "plaster_green_aged")
    F.bx(0.6, L, -0.3, 0.0, 0.8, Hw, "plaster_lime_aged")
    F.bx(0.55, L + 0.05, -0.35, 0.05, Hw, Hw + 0.12, "plaster_lime_aged")
    for k in range(int((L - 1.5) / 1.1)):                                           # slit openings (SV: see-through,
        u = 1.4 + k * 1.1                                                           # grey yard behind), plastered reveals
        F.bx(u, u + 0.12, -0.25, 0.012, 1.0, 1.85, "concrete_stained")
        F.bx(u - 0.03, u + 0.15, 0.0, 0.03, 0.97, 1.0, "plaster_lime_aged")
    F.bx(0.55, L + 0.05, -0.3, 0.09, 1.88, 2.0, "plaster_lime_aged")                # projecting band over the slits
    F.bx(0.55, L + 0.05, -0.3, 0.06, 0.78, 0.84, "plaster_green_aged")              # base cap
    C = F.xf((0.6, -0.9, 0.0))                                                      # rounded corner pier
    cylinder(F.g, C[0], C[1], F.gz, F.gz + 0.8, 0.9, 14, F.S("plaster_green_aged"))
    cylinder(F.g, C[0], C[1], F.gz + 0.8, F.gz + Hw + 0.12, 0.9, 14, F.S("plaster_lime_aged"))
    Sd = sub(F, 0.0, 0.0)                                                          # Embong side wall (runs back)
    Sd.bx(-0.3, 0.0, -s.get("side_d", 14.0), -0.9, 0.0, 0.8, "plaster_green_aged")
    Sd.bx(-0.3, 0.0, -s.get("side_d", 14.0), -0.9, 0.8, Hw, "plaster_lime_aged")
    B = sub(F, 2.0, -5.0)                                                           # building behind the wall
    Wb = L - 4.0
    mass(B, 0.0, Wb, -12.0, -0.3, -0.5, 7.2, "plaster_yellow_aged")
    bo = [(1.0 + k * 2.4, 2.4 + k * 2.4, 4.2, 6.2) for k in range(int((Wb - 1.5) / 2.4))]
    B.skin(0.0, Wb, 0.0, 7.2, bo, "plaster_yellow_aged")
    for a, b, c, e in bo:
        win(B, a, b, c, e, "window_frame_dark_wood", cols=2, key="GW", sill="plaster_white_aged")
    roof(B, -0.6, Wb + 0.6, -12.6, 0.6, 7.2, 2.2, "roof_tile_red")
    wd = s.get("walk_d", [5.0, 5.0])
    for k, u in enumerate([x for x in (2.4, 5.6, 9.0, 13.5, 17.0) if x < L - 1.5]):  # PKL carts on the walk
        pkl_cart(F, u, 0.75, tarp=True, k=k, lean=Hw - 0.1)                          # against the wall, tarp tied to its top
    F.trees.append((F.xf((L - 3.0, min(wd) - 1.0, 0.0)), "shade_spreading", 9.0))
    return 9.4
