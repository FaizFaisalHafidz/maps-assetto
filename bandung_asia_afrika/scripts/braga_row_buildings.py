"""
braga_row_buildings.py: modelled Jl. Braga buildings (user 2026-10-06: 'se detail mungkin kayak Tamblong, bukan tempelan,
lusuh, atap bolong'). Signs / banners stay photo quads; everything else is geometry: wall skins with real window
openings (reveals), frames, mullions, rolling shutters, canopies, broken eaves with holes and hanging boards, AC units,
railings, pipes, rust.

Pure geometry (no bpy). Every building is drawn in a facade frame:
    u = along the facade (viewer's left -> right is -u), d = outward toward the street (d < 0 = into the building),
    z = up from the ground at the facade.
Data: data/braga_crossing/braga_row.json (positions / sizes read off the user's Street View screenshots 2024).
"""
import math
import random
import zlib

from braga_geo import new_geo, add, box, quad_facing, photo_quad, frustum, signed_area


class Fac:
    """Facade frame: A = start point (x, y), N = outward unit normal; U = N rotated -90 deg (right-handed u, d, z)."""

    def __init__(self, A, N, gz, g=None, slots=None, name="", lit_pct=25):
        L = math.hypot(*N)
        self.N = (N[0] / L, N[1] / L)
        self.U = (self.N[1], -self.N[0])
        self.A, self.gz, self.name, self.lit_pct = A, gz, name, lit_pct
        self.g = g if g is not None else new_geo()
        self.slots = slots if slots is not None else []
        self.rnd = random.Random(zlib.crc32(name.encode()))
        self.shrubs = []                                   # [(world xyz, radius)]: 3D shrubs placed by the build (vegetation_generator)
        self.trees = []                                    # [(world xyz, preset, height)]: CSP tree empties placed by the build
        self.letters = []                                  # [(text, world xyz, facing xy, size, depth, material, font)]: 3D letters
        self.lights = []                                   # [world xyz]: CSP spot lights shining up at the signs (night)
        self.int_lights = []                               # [world xyz]: CSP point lights inside shops (night)
        self.uplights_on = False                           # set by the build for brand rows (Suniaraja, user 2026-10-07)
        self.street_req = []                               # [(kind 'lamp' | 'tree', facade xy, N, opts)]: placed on the
                                                           # sidewalk at the kerb by the build (2026-10-16, Street View spots)

    def uplight(self, u, d, z_sign_bottom):
        """Spot light below a sign, aimed up at it (placed only when uplights_on)."""
        if self.uplights_on:
            self.lights.append(self.xf((u, d + 0.9, max(0.6, z_sign_bottom - 0.4))))

    def S(self, slot):
        if slot not in self.slots:
            self.slots.append(slot)
        return self.slots.index(slot)

    def xf(self, q):
        return (self.A[0] + self.U[0] * q[0] + self.N[0] * q[1], self.A[1] + self.U[1] * q[0] + self.N[1] * q[1], self.gz + q[2])

    def vec(self, v):
        return (self.U[0] * v[0] + self.N[0] * v[1], self.U[1] * v[0] + self.N[1] * v[1], v[2])

    def bx(self, u0, u1, d0, d1, z0, z1, slot):
        box(self.g, min(u0, u1), max(u0, u1), min(d0, d1), max(d0, d1), min(z0, z1), max(z0, z1), self.S(slot), xf=self.xf)

    def quad(self, a, b, c, d, expect, slot, both=False):
        quad_facing(self.g, self.xf(a), self.xf(b), self.xf(c), self.xf(d), self.vec(expect), self.S(slot))
        if both:
            quad_facing(self.g, self.xf(a), self.xf(b), self.xf(c), self.xf(d), self.vec((-expect[0], -expect[1], -expect[2])), self.S(slot))

    def sign(self, uc, zc, w, h, slot, d=0.03):
        """Photo quad (UV 0..1) facing the street; viewer's right = -U."""
        photo_quad(self.g, self.xf((uc, d, zc)), (-self.U[0], -self.U[1], 0.0), (0.0, 0.0, 1.0), w, h, self.S(slot))

    def lit(self, key):
        return (zlib.crc32(f"{self.name}{key}".encode()) % 100) < self.lit_pct

    # ---- wall skin with openings: front faces + reveals (the body wall stands at d = -t) ----
    def skin(self, u0, u1, z0, z1, openings, slot, t=0.3, d=0.0):
        us = sorted({u0, u1} | {min(max(o[k], u0), u1) for o in openings for k in (0, 1)})
        zs = sorted({z0, z1} | {min(max(o[k], z0), z1) for o in openings for k in (2, 3)})

        def hole(uc, zc):
            return any(o[0] < uc < o[1] and o[2] < zc < o[3] for o in openings)
        for i in range(len(us) - 1):
            for j in range(len(zs) - 1):
                ua, ub, za, zb = us[i], us[i + 1], zs[j], zs[j + 1]
                if ub - ua < 1e-4 or zb - za < 1e-4:
                    continue
                uc, zc = (ua + ub) / 2, (za + zb) / 2
                if hole(uc, zc):
                    continue
                self.quad((ua, d, za), (ub, d, za), (ub, d, zb), (ua, d, zb), (0, 1, 0), slot)
                e = 1e-3
                if hole(ua - e, zc):
                    self.quad((ua, d - t, za), (ua, d, za), (ua, d, zb), (ua, d - t, zb), (-1, 0, 0), slot)
                if hole(ub + e, zc):
                    self.quad((ub, d - t, za), (ub, d, za), (ub, d, zb), (ub, d - t, zb), (1, 0, 0), slot)
                if hole(uc, za - e):
                    self.quad((ua, d - t, za), (ub, d - t, za), (ub, d, za), (ua, d, za), (0, 0, -1), slot)
                if hole(uc, zb + e):
                    self.quad((ua, d - t, zb), (ub, d - t, zb), (ub, d, zb), (ua, d, zb), (0, 0, 1), slot)

    # ---- window in an opening (glass at the back of the reveal) ----
    def window(self, u0, u1, z0, z1, frame="window_frame_white", cols=2, rows=1, t=0.3, d=0.0, key="", broken=0.0,
               sill="concrete", transom=None, glass="window_glass", fw=0.06, lit=True):
        db = d - t
        dark = self.rnd.random() < broken
        if dark:                                                       # broken / missing glass: dark room behind
            self.bx(u0, u1, db - 1.2, db - 1.18, z0, z1, "cafe_interior_dark")
            self.bx(u0, u1, db - 1.2, db, z0 - 0.01, z0, "cafe_interior_dark")
        else:
            self.bx(u0, u1, db, db + 0.02, z0, z1, "window_lit_warm" if lit and self.lit(f"{key}{u0:.1f}{z0:.1f}") else glass)
        f0, f1 = db + 0.02, db + 0.08
        for a, b, c, e in ((u0, u1, z0, z0 + fw), (u0, u1, z1 - fw, z1), (u0, u0 + fw, z0, z1), (u1 - fw, u1, z0, z1)):
            self.bx(a, b, f0, f1, c, e, frame)
        for k in range(1, cols):
            um = u0 + (u1 - u0) * k / cols
            self.bx(um - fw / 2, um + fw / 2, f0, f1, z0, z1, frame)
        hs = list(transom or []) + [z0 + (z1 - z0) * k / rows for k in range(1, rows)]
        for zh in hs:
            self.bx(u0, u1, f0, f1, zh - fw / 2, zh + fw / 2, frame)
        if dark and self.rnd.random() < 0.6:                            # a sash pushed open (frame only, no glass)
            ua, ub, za, zb = u0 + 0.1, u0 + (u1 - u0) * 0.45, z0 + 0.2, z1 - 0.3
            for a_, b_, c_, e_ in ((ua, ub, za, za + fw), (ua, ub, zb - fw, zb), (ua, ua + fw, za, zb), (ub - fw, ub, za, zb)):
                self.bx(a_, b_, f1 + 0.15, f1 + 0.19, c_, e_, frame)
        if sill:
            self.bx(u0 - 0.06, u1 + 0.06, d - 0.02, d + 0.07, z0 - 0.07, z0, sill)

    def shutter(self, u0, u1, z0, z1, slot="shutter_metal", t=0.3, d=0.0, rust=0.0):
        """Rolling shutter in an opening: ribbed curtain, housing box, guide rails, bottom bar."""
        ds = d - t * 0.5
        self.bx(u0, u1, ds - 0.02, ds, z0, z1, slot)                       # curtain (ribs, rust, tags: roller_shutter texture)
        self.bx(u0, u1, ds - 0.3, ds + 0.06, z1, z1 + 0.42, "metal_box_grey")   # roller drum housing
        self.bx(u0, u1, ds, ds + 0.05, z0, z0 + 0.08, "metal_dark")
        for uu in (u0, u1 - 0.06):
            self.bx(uu, uu + 0.06, ds - 0.02, ds + 0.06, z0, z1, "metal_dark")
        if rust > 0 and self.rnd.random() < rust:                       # rust bloom near the bottom
            self.bx(u0 + 0.2, u0 + (u1 - u0) * self.rnd.uniform(0.3, 0.9), ds + 0.013, ds + 0.016, z0 + 0.1,
                    z0 + self.rnd.uniform(0.4, 1.0), "utility_rust_heavy")

    def ac_unit(self, uc, z, d=0.0):
        self.bx(uc - 0.4, uc + 0.4, d, d + 0.3, z, z + 0.55, "speaker_white")
        self.bx(uc - 0.3, uc + 0.12, d + 0.3, d + 0.31, z + 0.08, z + 0.47, "metal_dark")
        for su in (-0.32, 0.32):
            self.bx(uc + su - 0.02, uc + su + 0.02, d - 0.02, d + 0.35, z - 0.08, z, "metal_dark")
        self.bx(uc + 0.3, uc + 0.33, d + 0.05, d + 0.08, z - 1.6, z, "cable_black")   # drain hose

    def railing(self, u0, u1, z, h, d, slot="iron_fence", gap=0.12):
        # bars >= 3 cm (in-game 2026-10-10: 2.4 cm bars vanished at distance / mip), rails 6 cm
        gap = max(gap, 0.14)
        self.bx(u0, u1, d - 0.035, d + 0.035, z + h - 0.06, z + h, slot)
        self.bx(u0, u1, d - 0.03, d + 0.03, z + 0.08, z + 0.14, slot)
        u = u0
        while u <= u1 + 1e-6:
            self.bx(u - 0.018, u + 0.018, d - 0.018, d + 0.018, z, z + h, slot)
            u += gap

    def pipe(self, u, z0, z1, d=0.08, slot="concrete_stained"):
        self.bx(u - 0.05, u + 0.05, d - 0.05, d + 0.05, z0, z1, slot)

    def broken_eave(self, u0, u1, z, depth, fascia_h, slot, soffit, hole_pct=0.2, hang=4, fascia_gap=0.15):
        """Cantilevered eave: roof slab, fascia boards (some missing), soffit panels with holes showing the dark
        cavity + timber rafters, a few soffit boards hanging down (user: 'atap bolong')."""
        self.bx(u0, u1, 0.0, depth, z + 0.25, z + 0.4, "roof_flat")                     # slab / top
        self.bx(u0, u1, 0.0, depth - 0.05, z + 0.2, z + 0.22, "cafe_interior_dark")     # dark cavity seen through holes
        r = 0.6
        u = u0
        while u < u1 - 0.05:                                                            # rafters
            self.bx(u, u + 0.07, 0.0, depth - 0.06, z + 0.05, z + 0.2, "wood_slats")
            u += r
        pw, pd = 1.2, depth / 2
        u = u0
        while u < u1 - 1e-3:
            ub = min(u1, u + pw)
            for k in range(2):
                da, db = k * pd, (k + 1) * pd - 0.06
                roll = self.rnd.random()
                if roll < hole_pct:
                    if roll < hole_pct * 0.35 and hang > 0:                              # hanging board
                        hang -= 1
                        drop = self.rnd.uniform(0.4, 1.1)
                        self.quad((u, da, z), (ub, da, z), (ub, db, z - drop), (u, db, z - drop), (0, 0, -1), soffit, both=True)
                    continue
                self.bx(u, ub - 0.01, da, db, z, z + 0.03, soffit)
            u = ub
        u = u0
        while u < u1 - 1e-3:                                                            # fascia boards
            ub = min(u1, u + 2.4)
            if self.rnd.random() > fascia_gap:
                tilt = self.rnd.random() < 0.15
                if tilt:
                    self.quad((u, depth, z + 0.4), (ub, depth, z + 0.4), (ub, depth + 0.25, z + 0.4 - fascia_h * 1.1),
                              (u, depth + 0.05, z + 0.4 - fascia_h), (0, 1, 0), slot, both=True)
                else:
                    self.bx(u, ub - 0.02, depth - 0.06, depth, z + 0.4 - fascia_h, z + 0.45, slot)
            u = ub

    def product(self, u0, u1, d0, d1, z0, z1, face_sd, slot="products_shelf"):
        """Product pack on a shelf: the whole box samples one random cell of the products atlas (no real brands)."""
        self.bx(u0, u1, d0, d1, z0, z1, slot)
        gx, gy = 8, 4
        cx, cy = self.rnd.randrange(gx), self.rnd.randrange(gy)
        pat = ((0, 0), (1, 0), (1, 0), (0, 0), (0, 1), (1, 1), (1, 1), (0, 1))  # box() vertex order: y0 / y1 faces get the label
        g = self.g
        n = len(g["uvs"])
        for i, (a, b) in zip(range(n - 8, n), pat):
            g["uvs"][i] = ((cx + 0.05 + 0.9 * a) / gx, (cy + 0.05 + 0.9 * b) / gy)

    def balconette(self, u0, u1, z0, h, out):
        """Curved wrought-iron window guard: bottom rail, bowed top rail, bars (black)."""
        n = 9
        pts = []
        for k in range(n + 1):
            t = k / n
            pts.append((u0 + (u1 - u0) * t, out * math.sin(math.pi * t) ** 0.5))
        for (ua, da), (ub, db) in zip(pts, pts[1:]):
            self.quad((ua, da, z0 + h - 0.04), (ub, db, z0 + h - 0.04), (ub, db, z0 + h), (ua, da, z0 + h), (0, 1, 0), "metal_dark", both=True)
            self.quad((ua, da, z0), (ub, db, z0), (ub, db, z0 + 0.05), (ua, da, z0 + 0.05), (0, 1, 0), "metal_dark", both=True)
        for (ua, da) in pts:
            self.bx(ua - 0.012, ua + 0.012, da - 0.012, da + 0.012, z0, z0 + h, "metal_dark")
            self.bx(ua - 0.012, ua + 0.012, da - 0.012, da + 0.012, z0 + h * 0.45, z0 + h * 0.5, "metal_dark")

    def side_sign(self, u, d0, d1, z0, z1, slot, sgn):
        """Photo quad perpendicular to the facade at u (blade sign), facing sgn * U."""
        n = (self.U[0] * sgn, self.U[1] * sgn)
        right = (-n[1], n[0], 0.0)
        c = self.xf((u, (d0 + d1) / 2, (z0 + z1) / 2))
        photo_quad(self.g, c, right, (0.0, 0.0, 1.0), abs(d1 - d0), z1 - z0, self.S(slot))

    def grime_streaks(self, u0, u1, z0, z1, n, slot="concrete_stained", d=0.004):
        for _ in range(n):
            uc = self.rnd.uniform(u0, u1)
            w = self.rnd.uniform(0.15, 0.6)
            top = self.rnd.uniform(z0 + (z1 - z0) * 0.4, z1)
            self.quad((uc - w / 2, d, top - self.rnd.uniform(0.8, 3.0)), (uc + w / 2, d, top - self.rnd.uniform(0.8, 3.0)),
                      (uc + w / 2, d, top), (uc - w / 2, d, top), (0, 1, 0), slot)


def body(F, L, depth, H, slot, t=0.3, roof="roof_flat"):
    """Main mass behind the facade skin (the skin stands at d 0, the body face at d -t)."""
    F.bx(0.0, L, -depth, -t, -0.6, H, slot)
    F.bx(0.0, L, -depth, -t, H, H + 0.02, roof)


# ----------------------------------------------------------------------------- buildings
def yellow_derelict(F, s):
    """Gedung kuning (east row, next to CCB): 3 storeys, yellow walls, white pilasters, cream rolling shutters under a
    green canopy, two tall red-framed stair windows, big green eave that is falling apart (sv2024_yellow_derelict_*)."""
    L, H, dep = s["length"], s["height"], s["depth"]
    nb = s["bays"]
    bw = L / nb
    body(F, L, dep, H, "plaster_yellow_aged")
    gf = 3.55
    ops = []
    for b in range(nb):                                                     # ground floor bays
        ops.append((b * bw + 0.25, (b + 1) * bw - 0.25, 0.12, gf - 0.25))
    F.skin(0.0, L, -0.3, gf, ops, "plaster_white_aged")
    for b in range(nb):
        u0, u1 = b * bw + 0.25, (b + 1) * bw - 0.25
        if b == 0:                                                          # stair gate (iron bars) at the north end
            F.bx(u0, u1, -0.6, -0.58, 0.12, gf - 0.25, "cafe_interior_dark")
            F.railing(u0, u1, 0.12, gf - 0.45, -0.12, "iron_fence", 0.11)
        else:
            F.shutter(u0, u1, 0.12, gf - 0.25, "shutter_braga_cream", rust=0.5)
    F.bx(-0.05, L + 0.05, -0.3, 0.02, -0.6, 0.12, "plinth_black")
    # green canopy (concrete slab, worn, a few holes)
    F.bx(-0.1, L + 0.1, 0.0, 1.35, gf - 0.05, gf + 0.12, "paint_green_aged")
    F.bx(-0.1, L + 0.1, 1.25, 1.4, gf - 0.3, gf + 0.45, "paint_green_aged")
    for b in range(nb):
        if F.rnd.random() < 0.35:
            uc = b * bw + F.rnd.uniform(0.6, bw - 0.6)
            F.bx(uc - 0.3, uc + 0.3, 0.3, 0.9, gf - 0.06, gf - 0.04, "cafe_interior_dark")   # stained patch / hole underside
    # upper floors: pilasters, windows, two tall red stair windows
    tall = set(s["tall_red_bays"])
    ops = []
    win = []
    for b in range(nb):
        u0, u1 = b * bw + 0.45, (b + 1) * bw - 0.45
        if b in tall:
            ops.append((u0 + 0.15, u1 - 0.15, gf + 0.9, H - 1.3))
            win.append(("tall", u0 + 0.15, u1 - 0.15, gf + 0.9, H - 1.3))
        else:
            for k, z0 in enumerate((gf + 1.25, gf + 4.35)):
                if z0 + 1.6 < H - 0.6:
                    ops.append((u0, u1, z0, z0 + 1.6))
                    win.append(("std", u0, u1, z0, z0 + 1.6))
    F.skin(0.0, L, gf + 0.45, H, ops, "plaster_yellow_aged")
    F.skin(0.0, L, gf + 0.12, gf + 0.45, [], "paint_green_aged")
    for kind, u0, u1, z0, z1 in win:
        if kind == "tall":
            F.window(u0, u1, z0, z1, "barrier_paint_red", cols=2, rows=5, key="T", fw=0.07)
            for k in range(1, 5):                                           # white spandrel panels at each landing
                zz = z0 + (z1 - z0) * k / 5
                F.bx(u0 + 0.08, u1 - 0.08, -0.24, -0.22, zz - 0.35, zz - 0.05, "plaster_white_aged")
        else:
            F.window(u0, u1, z0, z1, "window_frame_dark_wood", cols=3, rows=1, transom=[z0 + 1.1], key="W", broken=0.12)
    for b in range(nb + 1):                                                 # white pilasters (proud of the wall)
        uc = min(max(b * bw, 0.2), L - 0.2)
        F.bx(uc - 0.2, uc + 0.2, 0.0, 0.12, gf + 0.45, H - 0.2, "plaster_white_aged")
    for b in s.get("ac_bays", []):
        F.ac_unit(b * bw + bw / 2, gf + 3.4, 0.0)
    F.pipe(L - 0.35, gf + 0.2, H, 0.18, "utility_rust_heavy")
    pass  # F.grime_streaks(0.0, L, gf, H, 26)
    # falling-apart eave (green fascia, holes, hanging boards)
    F.broken_eave(-0.4, L + 0.4, H, s["eave_depth"], 0.55, "paint_green_aged", "plaster_green_aged", hole_pct=0.24, hang=6)
    return H


def ccb(F, s):
    """China Construction Bank (white, blue vertical stripes, deep window boxes, glass ground floor, CCB band)."""
    L, H, dep = s["length"], s["height"], s["depth"]
    body(F, L, dep, H, "plaster_white_aged")
    gf = 3.3
    F.skin(0.0, L, 0.0, gf, [(0.5, L - 0.5, 0.1, 2.9)], "plaster_white_aged")
    F.window(0.5, L - 0.5, 0.1, 2.9, "metal_dark", cols=4, rows=1, transom=[2.3], key="G", sill=None, glass="shop_glass_lit")
    for uc in (0.25, L * 0.42, L - 0.25):                                 # blue pillar bases + white columns
        F.bx(uc - 0.25, uc + 0.25, 0.0, 0.35, 0.0, 1.0, "sign_blue")
        F.bx(uc - 0.22, uc + 0.22, 0.0, 0.32, 1.0, gf, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, 0.0, 0.7, gf - 0.05, gf + 0.75, "plaster_white_aged")          # sign band box
    F.bx(-0.05, L * 0.12, 0.7, 0.72, gf, gf + 0.7, "sign_blue")
    F.sign(L * 0.56, gf + 0.35, L * 0.86, 0.62, "braga_ccb_band", d=0.71)
    # upper: egg-crate window boxes (left) + tall blue-framed windows (right)
    split = L * 0.58
    ops = []
    for z0 in (gf + 1.0, gf + 4.0):
        for k in range(3):
            u0 = 0.45 + k * (split - 0.6) / 3
            ops.append((u0 + 0.12, u0 + (split - 0.6) / 3 - 0.12, z0, z0 + 2.0))
    ops.append((split + 0.25, L - 0.4, gf + 1.0, H - 1.6))
    F.skin(0.0, L, gf + 0.75, H, ops, "plaster_white_aged")
    for (u0, u1, z0, z1) in ops[:-1]:
        F.window(u0, u1, z0, z1, "metal_dark", cols=1, rows=2, key="E", glass="glass_curtain_blue")
        F.bx(u0 - 0.12, u1 + 0.12, 0.0, 0.45, z0 - 0.15, z0, "plaster_white_aged")       # box frame (deep)
        F.bx(u0 - 0.12, u1 + 0.12, 0.0, 0.45, z1, z1 + 0.15, "plaster_white_aged")
        F.bx(u0 - 0.12, u0, 0.0, 0.45, z0 - 0.15, z1 + 0.15, "plaster_white_aged")
        F.bx(u1, u1 + 0.12, 0.0, 0.45, z0 - 0.15, z1 + 0.15, "plaster_white_aged")
    u0, u1, z0, z1 = ops[-1]
    F.window(u0, u1, z0, z1, "sign_blue", cols=2, rows=4, key="R", glass="glass_curtain_blue", fw=0.07)
    for uc in (0.12, split, L - 0.12):                                    # blue vertical stripes
        F.bx(uc - 0.07, uc + 0.07, 0.0, 0.1, gf + 0.75, H + 0.4, "sign_blue")
    F.bx(-0.05, L + 0.05, -0.3, 0.08, H, H + 0.45, "plaster_white_aged")                 # parapet + top box
    F.bx(L * 0.3, L * 0.9, -4.0, -1.0, H, H + 2.4, "plaster_stained_white")
    for k in range(3):
        F.window(L * 0.62 + k * 0.7, L * 0.62 + k * 0.7 + 0.45, H + 1.2, H + 1.75, "sign_blue", cols=1, d=-1.0, t=0.05, key="S")
    pass  # F.grime_streaks(0.0, L, gf, H, 10)
    return H


def venetian(F, s):
    """Venetian Gryphon (karaoke / hotel): podium with a dark drive-in, striped columns, sign band, then a deep
    concrete egg-crate grid over 7 floors, side wings with balusters."""
    L, H, dep = s["length"], s["height"], s["depth"]
    gf = 4.2
    drive = (L * 0.5 - 2.2, L * 0.5 + 2.2)
    F.bx(0.0, L, -dep, -1.0, gf, H, "plaster_stained_white")              # body behind the deep grid (glass at d -0.9)
    F.bx(0.0, L, -dep, -1.0, H, H + 0.02, "roof_flat")
    for ua, ub in ((0.0, drive[0]), (drive[1], L)):                       # podium mass, open over the drive-in
        F.bx(ua, ub, -dep, -0.3, -0.6, gf, "plaster_stained_white")
    F.bx(drive[0], drive[1], -dep, -8.0, -0.6, gf, "plaster_stained_white")
    F.bx(drive[0], drive[1], -8.0, -0.3, 3.6, gf, "plaster_stained_white")
    F.bx(0.0, L, -1.0, -0.3, gf, gf + 3.4, "plaster_stained_white")
    F.skin(0.0, L, 0.0, gf, [(0.6, drive[0] - 0.4, 0.1, 3.4), drive + (0.0, 3.6), (drive[1] + 0.4, L - 0.6, 0.1, 3.4)], "granite_brown")
    F.bx(drive[0], drive[1], -8.0, -7.9, 0.0, 3.6, "cafe_interior_dark")
    F.bx(drive[0], drive[1], -8.0, 0.0, 3.55, 3.6, "concrete_stained")
    F.window(0.6, drive[0] - 0.4, 0.1, 3.4, "metal_dark", cols=3, key="P", sill=None, glass="window_glass")
    F.window(drive[1] + 0.4, L - 0.6, 0.1, 3.4, "metal_dark", cols=3, key="P2", sill=None, glass="window_glass")
    for uc in (drive[0] - 0.2, drive[1] + 0.2):                          # yellow / black striped column bases
        for k in range(6):
            F.bx(uc - 0.24, uc + 0.24, 0.0, 0.3, k * 0.25, (k + 1) * 0.25, "crossing_paint_yellow" if k % 2 else "crossing_paint_black")
    F.bx(-0.1, L + 0.1, -0.3, 0.9, gf - 0.2, gf + 0.15, "concrete")
    F.skin(0.0, L, gf + 0.15, gf + 3.4, [], "plaster_white_aged")         # podium band with the sign
    F.sign(L * 0.5, gf + 1.75, min(9.5, L * 0.62), 2.3, "braga_venetian_sign", d=0.3)
    F.bx(L * 0.5 - 4.9, L * 0.5 + 4.9, 0.0, 0.28, gf + 0.55, gf + 2.95, "plaster_dark_grey")
    F.sign(L * 0.5 + 6.3, 2.2, 0.62, 2.1, "braga_venetian_karaoke", d=0.95)
    F.bx(L * 0.5 + 5.95, L * 0.5 + 6.65, 0.75, 0.9, 1.1, 3.3, "metal_dark")
    # egg-crate grid
    z0g = gf + 3.4
    cols, rows = s["grid_cols"], s["grid_rows"]
    wl, wr = 1.6, L - 1.6
    cw, rh = (wr - wl) / cols, (H - 1.4 - z0g) / rows
    ops = [(wl, wr, z0g, H - 1.4)]
    F.skin(0.0, L, z0g, H, ops, "plaster_stained_white", t=0.9)
    for c in range(cols):
        for r in range(rows):
            u0, u1 = wl + c * cw + 0.08, wl + (c + 1) * cw - 0.08
            z0, z1 = z0g + r * rh + 0.12, z0g + (r + 1) * rh - 0.08
            F.window(u0 + 0.05, u1 - 0.05, z0 + 0.6, z1 - 0.05, "metal_dark", cols=2, t=0.9, d=0.0, key=f"g{c}{r}", sill=None)
            F.bx(u0, u1, -0.9, 0.0, z0, z0 + 0.55, "plaster_stained_white")            # spandrel
            if F.rnd.random() < 0.18:
                F.ac_unit((u0 + u1) / 2, z0 + 0.6, -0.85)
    for c in range(cols + 1):                                             # fins + slabs (deep grid)
        uc = wl + c * cw
        F.bx(uc - 0.09, uc + 0.09, -0.9, 0.0, z0g, H - 1.4, "concrete_stained")
    for r in range(rows + 1):
        zc = z0g + r * rh
        F.bx(wl, wr, -0.9, 0.0, zc - 0.06, zc + 0.08, "concrete_stained")
    for sd, (ua, ub) in ((0, (0.0, wl)), (1, (wr, L))):                   # side wings: stepped, balusters
        F.bx(ua, ub, -0.3, 0.35, z0g, z0g + 0.2, "plaster_white_aged")
        F.railing(ua + 0.1, ub - 0.1, z0g + 0.2, 0.9, 0.25, "plaster_white_aged", 0.18)
        F.bx(ua, ub, -0.3, 0.2, z0g + 3.0, z0g + 3.3, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.4, 0.1, H - 1.4, H, "plaster_stained_white")
    F.bx(L * 0.25, L * 0.75, -10.0, -4.0, H, H + 3.0, "concrete_stained")                # rooftop plant room
    pass  # F.grime_streaks(0.0, L, z0g, H, 30)
    return H + 3.0


def momoyo(F, s):
    """Momoyo shophouse: red rolling shutter + black door, red sign box, white upper floor with blue french windows
    and an iron balcony rail, small top windows."""
    L, H, dep = s["length"], s["height"], s["depth"]
    body(F, L, dep, H, "plaster_white_aged")
    gf = 3.3
    F.skin(0.0, L, 0.0, gf, [(0.2, L * 0.72, 0.05, 2.95), (L * 0.72 + 0.2, L - 0.2, 0.05, 2.6)], "plaster_dark_grey")
    F.shutter(0.2, L * 0.72, 0.05, 2.95, "shutter_braga_red")
    F.bx(L * 0.72 + 0.2, L - 0.2, -0.3, -0.28, 0.05, 2.6, "metal_dark")
    F.bx(-0.05, L + 0.05, 0.0, 0.55, gf - 0.35, gf + 0.75, "barrier_paint_red")
    F.sign(L * 0.5, gf + 0.2, L - 0.4, 0.95, "braga_momoyo_sign", d=0.56)
    w3 = (L - 1.0) / 3                                                          # three tall blue-framed windows (sv2024_momoyo_front2)
    ops = [(0.5 + k * w3 + 0.18, 0.5 + (k + 1) * w3 - 0.18, gf + 1.1, H - 1.0) for k in range(3)]
    F.skin(0.0, L, gf + 0.75, H, ops, "plaster_white_aged")
    for (u0, u1, z0, z1) in ops:
        F.window(u0, u1, z0, z1, "sign_blue", cols=2, rows=1, transom=[z1 - 0.7], key="M", sill=None, fw=0.08)
        F.bx(u0 - 0.1, u1 + 0.1, 0.0, 0.08, z1, z1 + 0.12, "sign_blue")
    F.bx(0.1, L - 0.1, 0.0, 0.75, gf + 0.75, gf + 0.95, "concrete")                     # balcony slab
    F.railing(0.15, L - 0.15, gf + 0.95, 1.05, 0.68, "plaster_white_aged", 0.13)      # white baluster rail
    F.bx(0.15, L - 0.15, 0.62, 0.74, gf + 1.9, gf + 2.02, "plaster_white_aged")
    F.bx(L / 2 - 0.22, L / 2 + 0.22, 0.0, 0.28, gf + 1.6, gf + 3.0, "barrier_paint_red")  # red vertical banner box
    F.bx(-0.05, L + 0.05, -0.3, 0.12, H - 0.4, H + 0.2, "plaster_white_aged")             # parapet
    F.quad((-0.1, -0.2, H + 0.2), (L + 0.1, -0.2, H + 0.2), (L + 0.1, 0.8, H - 0.35), (-0.1, 0.8, H - 0.35), (0, 0.5, 1),
           "roof_grey_slate", both=True)                                              # little sloped eave roof
    return H


def circlek(F, s):
    """Circle K / Korner (round 2, sv2024_circlek_front3): recessed glass front behind a terrace with red tables and
    cube stools; real interior seen through clear glass (tiled floor, LED ceiling, product gondolas, lit fridges, till);
    red fascia with an orange stripe + CIRCLE K panel; beige slatted band; upper floor of tall dark-wood windows with
    curved iron balconettes and white pilasters; corner pier with round vents, KORNER blade sign + vertical K box."""
    L, H, dep = s["length"], s["height"], s["depth"]
    gf = 3.25                                                                 # fascia bottom
    rec = 1.9                                                                 # glass line recess (terrace)
    g0, g1 = s["glass_u"]                                                     # glazed span
    F.bx(0.0, L, -dep, -9.4, -0.6, gf, "plaster_white_aged")                 # back mass
    F.bx(0.0, L, -dep, -0.3, gf + 0.9, H, "plaster_cream_aged")              # upper floor mass
    F.bx(0.0, L, -rec, 0.0, -0.05, 0.03, "floor_tiles_cream")                 # terrace
    F.bx(g0, g1, -9.4, -rec, -0.05, 0.02, "floor_tiles_cream")                # shop floor
    F.bx(0.0, L, -rec, 0.0, gf - 0.05, gf, "plaster_white_aged")              # terrace soffit
    F.bx(g0, g1, -9.4, -rec, gf - 0.1, gf - 0.05, "plaster_white_aged")       # shop ceiling + LED panels
    for k in range(int((g1 - g0) / 2.4)):
        uc = g0 + 1.2 + k * 2.4
        for dc in (-3.5, -6.5):
            F.bx(uc - 0.55, uc + 0.55, dc - 0.3, dc + 0.3, gf - 0.12, gf - 0.1, "spbu_led_white")
    F.bx(g0, g1, -9.4, -9.3, 0.0, gf, "plaster_white_aged")
    F.bx(g0 - 0.2, g0, -9.4, -rec, 0.0, gf, "plaster_white_aged")
    F.bx(g1, g1 + 0.2, -9.4, -rec, 0.0, gf, "plaster_white_aged")
    F.bx(g0, g1, -rec - 0.02, -rec, 0.25, gf - 0.3, "glass_clear")            # clear glass, mullions, kick plate
    nb = int(round((g1 - g0) / 2.6))
    for k in range(nb + 1):
        uc = g0 + (g1 - g0) * k / nb
        F.bx(uc - 0.04, uc + 0.04, -rec - 0.05, -rec + 0.03, 0.0, gf - 0.1, "metal_box_grey")
    F.bx(g0, g1, -rec - 0.05, -rec + 0.03, 0.0, 0.25, "barrier_paint_red")
    F.bx(g0, g1, -rec - 0.05, -rec + 0.03, gf - 0.3, gf - 0.1, "metal_box_grey")
    F.bx(g0, g1, -rec - 0.05, -rec + 0.03, 2.25, 2.3, "metal_box_grey")
    for dc in (-4.2, -6.4):                                                   # two rows of gondolas with products
        for u0 in (g0 + 1.0, g0 + (g1 - g0) / 2 + 0.6):
            u1 = u0 + (g1 - g0) / 2 - 1.8
            F.bx(u0, u1, dc - 0.45, dc + 0.45, 0.0, 0.12, "metal_dark")
            F.bx(u0, u1, dc - 0.05, dc + 0.05, 0.12, 1.65, "metal_box_grey")
            for zz in (0.15, 0.55, 0.95, 1.35):
                F.bx(u0, u1, dc - 0.42, dc + 0.42, zz - 0.03, zz, "metal_box_grey")
                for sd in (1, -1):
                    u = u0 + 0.02
                    while u < u1 - 0.12:
                        w = F.rnd.choice((0.09, 0.12, 0.16, 0.2))
                        F.product(u, min(u1, u + w - 0.01), dc + sd * 0.4, dc + sd * 0.08, zz, zz + F.rnd.uniform(0.18, 0.33), sd)
                        u += w
    for k in range(int((g1 - g0 - 1.0) / 0.8)):                               # glass-door fridges on the back wall
        u0 = g0 + 0.5 + k * 0.8
        F.bx(u0, u0 + 0.78, -9.3, -8.6, 0.0, 2.1, "metal_box_grey")
        for zz in (0.55, 0.95, 1.35, 1.75):
            u = u0 + 0.06
            while u < u0 + 0.7:
                F.product(u, u + 0.07, -8.62, -8.9, zz - 0.32, zz - 0.06, 1)
                u += 0.085
        F.bx(u0 + 0.05, u0 + 0.73, -8.6, -8.58, 0.15, 1.95, "glass_clear")
        F.bx(u0 + 0.05, u0 + 0.73, -8.62, -8.6, 1.98, 2.06, "spbu_led_white")
    tu = g1 - 2.8                                                               # till counter by the north door
    F.bx(tu - 1.6, tu + 1.0, -3.2, -2.5, 0.0, 1.0, "plaster_white_aged")
    F.bx(tu - 1.6, tu + 1.0, -2.52, -2.48, 0.05, 0.95, "barrier_paint_red")
    F.bx(tu - 1.65, tu + 1.05, -3.25, -2.45, 1.0, 1.05, "wood_slats")
    F.bx(tu - 0.4, tu, -3.1, -2.8, 1.05, 1.35, "metal_dark")
    F.bx(tu - 1.6, tu + 1.0, -3.6, -3.4, 1.0, 2.2, "metal_box_grey")
    for zz in (1.15, 1.5, 1.85):
        u = tu - 1.55
        while u < tu + 0.9:
            F.product(u, u + 0.06, -3.42, -3.5, zz, zz + 0.2, 1)
            u += 0.07
    # terrace front (user photo sv2024_circlek_front_interior, 2026-10-06): long bar counter on the street edge - grey
    # panels, wood top, 'FRESH COLA SENSATION' banner - with stools on the terrace side
    c0, c1 = g0 + 0.2, g1 - 0.2
    F.bx(c0, c1, -0.42, -0.12, 0.0, 0.98, "metal_box_grey")
    F.bx(c0 - 0.05, c1 + 0.05, -0.62, -0.08, 0.98, 1.04, "wood_slats")
    for k in range(int((c1 - c0) / 1.6) + 1):                                 # panel joints
        uj = c0 + k * (c1 - c0) / int((c1 - c0) / 1.6)
        F.bx(uj - 0.015, uj + 0.015, -0.12, -0.1, 0.02, 0.96, "metal_dark")
    F.sign((g0 + g1) / 2, 0.5, 3.4, 0.92, "braga_ck_banner_cola", d=-0.095)
    u = c0 + 0.5
    while u < c1 - 0.3:                                                        # round stools behind the counter
        F.bx(u - 0.03, u + 0.03, -0.93, -0.87, 0.0, 0.7, "metal_dark")
        F.bx(u - 0.18, u + 0.18, -1.08, -0.72, 0.7, 0.76, "barrier_paint_red")
        u += 1.25
    # posters on stands behind the glass, red 'CONVENIENCE STORE' band on the shelf headers
    for uc, slot in ((g1 - 1.1, "braga_ck_poster_red"), (g1 - 1.9, "braga_ck_poster_asik"), (g0 + 3.2, "braga_ck_poster_la"),
                     (g0 + 0.9, "braga_ck_poster_red")):
        F.bx(uc - 0.32, uc + 0.32, -rec - 0.28, -rec - 0.25, 0.85, 1.9, "metal_dark")
        F.sign(uc, 1.37, 0.6, 0.98, slot, d=-rec - 0.245)
    k = 0
    while g0 + 0.4 + (k + 1) * 3.6 < g1:
        F.sign(g0 + 0.4 + (k + 0.5) * 3.6, 2.0, 3.5, 0.33, "braga_ck_conv_band", d=-3.6)
        k += 1
    mu = s["machine_u"]
    F.bx(mu - 0.3, mu + 0.3, -1.6, -1.1, 0.0, 1.5, "barrier_paint_red")
    F.bx(mu - 0.22, mu + 0.22, -1.1, -1.08, 0.9, 1.3, "metal_dark")
    pu = s["poster_u"]
    F.bx(pu - 0.3, pu + 0.3, -1.76, -1.73, 0.1, 1.6, "metal_dark")
    F.sign(pu, 0.85, 0.56, 1.42, "braga_ck_poster", d=-1.72)
    m0, m1 = s["mural_u"]                                                     # mural wall, corner shutter, piers
    F.bx(m0, m1, -rec - 0.3, -rec, 0.0, gf, "plaster_white_aged")
    F.sign((m0 + m1) / 2, 1.55, m1 - m0 - 0.1, 2.9, "braga_ck_mural", d=-rec + 0.01)
    F.bx(0.3, m0 - 0.45, -rec - 0.3, -rec - 0.25, 0.0, gf, "cafe_interior_dark")
    F.shutter(0.3, m0 - 0.45, 0.0, gf - 0.2, "shutter_braga_grey", t=0.3, d=-rec + 0.05)
    for uc in s["piers_u"]:
        F.bx(uc - 0.22, uc + 0.22, -rec - 0.2, 0.0, 0.0, gf, "barrier_paint_red")
    F.bx(L - 2.6, L - 0.1, -rec - 0.3, -rec, 0.0, gf, "plaster_white_aged")
    F.ac_unit(L - 1.4, 2.0, -rec)
    F.bx(-0.1, L + 0.1, -0.2, 0.25, gf, gf + 0.9, "barrier_paint_red")       # fascia, orange stripe, joints, logo panel
    F.bx(-0.1, L + 0.1, 0.25, 0.27, gf + 0.06, gf + 0.14, "paint_orange")
    for uc in s["band_joints_u"]:
        F.bx(uc - 0.04, uc + 0.04, 0.25, 0.28, gf, gf + 0.9, "metal_box_grey")
    F.sign(s["logo_u"], gf + 0.5, 3.0, 0.78, "braga_ck_band", d=0.275)
    F.bx(0.0, L, -0.3, 0.12, gf + 0.9, gf + 1.75, "wood_slats")             # slatted band
    z0w, z1w = gf + 1.95, gf + 4.35
    ops = []
    nw = s["upper_windows"]
    for k in range(nw):
        uc = s["upper_u"][0] + (s["upper_u"][1] - s["upper_u"][0]) * (k + 0.5) / nw
        ops.append((uc - 0.85, uc + 0.85, z0w, z1w))
    vents = [(0.25, 1.15, gf + 2.2 + k * 1.0, gf + 2.95 + k * 1.0) for k in range(2)]
    F.skin(0.0, L, gf + 1.75, H, ops + vents, "plaster_cream_aged")
    for (u0, u1, z0, z1) in ops:
        F.window(u0, u1, z0, z1, "window_frame_dark_wood", cols=2, rows=1, transom=[z1 - 0.55], key="C", fw=0.08, sill="plaster_white_aged")
        F.balconette(u0 - 0.1, u1 + 0.1, z0 - 0.05, 0.95, 0.35)
    for (u0, u1, z0, z1) in vents:
        F.bx(u0, u1, -0.62, -0.6, z0, z1, "cafe_interior_dark")
    for k in range(nw + 1):
        uc = s["upper_u"][0] + (s["upper_u"][1] - s["upper_u"][0]) * k / nw
        F.bx(uc - 0.18, uc + 0.18, 0.0, 0.1, gf + 1.75, H - 0.4, "plaster_white_aged")
    F.bx(-0.1, L + 0.1, -0.3, 0.45, H - 0.4, H - 0.15, "plaster_white_aged")             # cornice + parapet
    F.bx(-0.1, L + 0.1, -0.3, 0.3, H - 0.15, H + 0.5, "plaster_cream_aged")
    F.bx(-0.1, 1.3, -0.3, 0.3, gf + 1.75, H + 0.5, "plaster_cream_aged")                 # corner pier
    F.bx(0.2, 0.28, 0.3, 1.3, gf + 1.6, gf + 2.4, "metal_dark")                          # KORNER blade sign (faces south)
    F.side_sign(0.19, 0.35, 1.28, gf + 1.62, gf + 2.38, "braga_ck_korner", -1)
    F.bx(0.15, 0.33, 0.3, 1.1, gf + 3.3, gf + 4.32, "plaster_white_aged")                # K box (user logo, both faces)
    F.side_sign(0.14, 0.32, 1.08, gf + 3.35, gf + 4.27, "braga_ck_ksign", -1)
    F.side_sign(0.34, 0.32, 1.08, gf + 3.35, gf + 4.27, "braga_ck_ksign", 1)
    F.ac_unit(s["upper_u"][0] - 0.6, gf + 2.6, 0.0)
    return H


def heritage(F, s):
    """Heritage / Shooters arcade (west row): upper floor carried on square pillars over a deep arcade; granite
    pillar bases, dark recessed shopfronts, entrance stairs; upper ribbon windows with a purple / orange tile band,
    art-deco fins on the parapet, slanted HERITAGE sign."""
    L, H, dep = s["length"], s["height"], s["depth"]
    ad = s["arcade_depth"]
    gf = 4.3
    F.bx(0.0, L, -dep, -ad - 0.3, -0.6, gf, "plaster_stained_white")      # ground floor mass behind the arcade
    F.bx(0.0, L, -dep, 0.3, gf, H, "plaster_stained_white")               # upper floor (skin stands at d 0.6)
    F.bx(0.0, L, -dep, 0.3, H, H + 0.02, "roof_flat")
    F.bx(0.0, L, -ad - 0.3, -ad, 0.0, gf, "cafe_interior_dark")                         # recessed shopfront wall
    for k, (u0, u1) in enumerate(s["shops"]):
        kind = s["shop_kinds"][k % len(s["shop_kinds"])]
        if kind == "door":
            F.bx(u0, u1, -ad, -ad + 0.08, 0.6, 3.0, "window_frame_dark_wood")
            for st in range(5):                                                         # entrance stairs
                F.bx(u0 - 0.6, u1 + 0.6, -ad + 0.4 * (4 - st), -ad + 0.4 * (5 - st), 0.0, 0.15 * (st + 1), "granite_dark")
        elif kind == "shutter":
            F.bx(u0, u1, -ad, -ad + 0.05, 0.0, 3.2, "shutter_braga_grey")
            F.bx(u0, u1, -ad, -ad + 0.32, 3.2, 3.6, "metal_box_grey")
        else:
            F.bx(u0, u1, -ad, -ad + 0.04, 0.2, 3.1, "window_lit_warm" if F.lit(f"s{k}") else "window_glass")
            F.bx(u0, u1, -ad, -ad + 0.1, 3.1, 3.3, "metal_dark")
    F.bx(0.0, L, -ad - 0.3, 0.4, -0.3, 0.02, "sidewalk_braga_striped")                 # arcade floor
    F.bx(0.0, L, -ad, 0.2, gf - 0.15, gf, "plaster_white_aged")                          # arcade ceiling
    for uc in s["pillars"]:
        F.bx(uc - 0.42, uc + 0.42, -0.15, 0.55, 0.0, 1.6, "granite_dark")
        F.bx(uc - 0.38, uc + 0.38, -0.1, 0.5, 1.6, gf, "plaster_dark_grey")
    # upper floor: ribbon windows + tile band, recessed panels
    ops = []
    for k, (u0, u1) in enumerate(s["upper_windows"]):
        ops.append((u0, u1, gf + 1.3, gf + 2.6))
    F.skin(0.0, L, gf, H, ops, "plaster_stained_white", d=0.6)
    for (u0, u1, z0, z1) in ops:
        F.window(u0, u1, z0, z1, "window_frame_white", cols=max(2, int((u1 - u0) / 0.9)), key="H", d=0.6, broken=0.05)
        F.bx(u0, u1, 0.38, 0.42, gf + 0.5, gf + 1.15, "frieze_meander")                  # tile band
    F.bx(-0.05, L + 0.05, 0.3, 0.75, gf, gf + 0.45, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, 0.3, 0.85, gf + 2.75, gf + 3.0, "plaster_white_aged")         # hood band
    for uc in s["fins"]:                                                              # art-deco fins
        F.bx(uc - 0.18, uc + 0.18, 0.6, 1.0, gf + 0.3, H + 0.8, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, 0.0, 0.7, H - 0.1, H + 0.35, "plaster_white_aged")
    for ue in (0.0, L):                                                               # end caps of the projecting floor
        F.bx(ue - 0.03, ue + 0.03, -0.3, 0.6, gf, H, "plaster_stained_white")
    hu = s["heritage_sign_u"]                                                         # slanted HERITAGE board
    F.quad((hu - 2.4, 0.8, gf + 1.3), (hu + 2.4, 1.6, gf + 1.3), (hu + 2.4, 1.6, gf + 2.9), (hu - 2.4, 0.8, gf + 2.9), (0, 1, 0),
           "plaster_white_aged", both=True)
    r = F.vec((-4.8, -0.8, 0.0))
    Lr = math.hypot(r[0], r[1])
    r = (r[0] / Lr, r[1] / Lr, 0.0)
    n = (r[1], -r[0])
    c = F.xf((hu, 1.2, gf + 2.1))
    photo_quad(F.g, (c[0] + n[0] * 0.03, c[1] + n[1] * 0.03, c[2]), r, (0.0, 0.0, 1.0), Lr * 0.97, 1.5, F.S("braga_heritage_sign"))
    pass  # F.grime_streaks(0.0, L, gf, H, 18, d=0.605)
    return H


def indische(F, path, s, gz):
    """Indische Cafe corner: 2 storeys round the NE corner, awning, first-floor windows, black name band, red tile
    hip roof. path: facade polyline (x, y) running so that the street is on the left... built per segment."""
    H = s["height"]
    out = []
    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        Lseg = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / Lseg, (b[1] - a[1]) / Lseg
        N = (-uy, ux) if s["street_left"] else (uy, -ux)
        G = Fac(a, N, gz, g=F.g, slots=F.slots, name=F.name + str(i), lit_pct=F.lit_pct)
        if G.U[0] * ux + G.U[1] * uy < 0:                                   # keep u running a -> b
            G = Fac(b, N, gz, g=F.g, slots=F.slots, name=F.name + str(i), lit_pct=F.lit_pct)
        L = Lseg
        G.bx(0.0, L, -0.3, 0.0, -0.4, 0.15, "plinth_black")
        n = max(1, int(L / 3.2))
        bw = L / n
        ops = [(k * bw + 0.3, (k + 1) * bw - 0.3, 0.15, 3.0) for k in range(n)]
        ups = [(k * bw + 0.5, (k + 1) * bw - 0.5, 4.3, 5.9) for k in range(n)]
        G.skin(0.0, L, 0.15, H, ops + ups, "plaster_white_aged")
        for k, (u0, u1, z0, z1) in enumerate(ops):
            G.window(u0, u1, z0, z1, "metal_dark", cols=2, transom=[2.4], key=f"I{k}", sill=None, glass="shop_glass_lit")
        for (u0, u1, z0, z1) in ups:
            G.window(u0, u1, z0, z1, "window_frame_dark_wood", cols=2, transom=[5.4], key="Iu", broken=0.04)
        G.quad((0.0, 0.0, 3.4), (L, 0.0, 3.4), (L, 1.6, 2.7), (0.0, 1.6, 2.7), (0, 0.4, 1), "flag_red", both=True)   # awning
        G.bx(-0.02, L + 0.02, 0.0, 0.25, H - 1.2, H - 0.1, "crossing_paint_black")
        if i == 0:                                                      # name band on the junction (north) face
            G.sign(L / 2, H - 0.65, min(11.0, L - 1.0), 0.9, "braga_indische_letters", d=0.26)
        out.append((G, L))
    return out


class PathFac:
    """Facade along a smooth polyline (curved corners): s = arc length, d = outward (street side, left of travel),
    z = up. Bands are swept per segment, so round corners stay round (user: 'radius sempurna')."""

    def __init__(self, pts, gz, g=None, slots=None, name="", lit_pct=25):
        self.p = [tuple(q) for q in pts]
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + math.dist(a, b))
        self.L = self.s[-1]
        self.gz, self.name, self.lit_pct = gz, name, lit_pct
        self.g = g if g is not None else new_geo()
        self.slots = slots if slots is not None else []
        self.rnd = random.Random(zlib.crc32(name.encode()))

    def S(self, slot):
        if slot not in self.slots:
            self.slots.append(slot)
        return self.slots.index(slot)

    def frame(self, s):
        """(point, unit tangent, unit outward normal) at arc length s; normals averaged at vertices."""
        s = min(max(s, 0.0), self.L)
        i = max(0, min(len(self.p) - 2, next((k for k in range(len(self.s) - 1) if self.s[k + 1] >= s), len(self.p) - 2)))
        a, b = self.p[i], self.p[i + 1]
        t = (s - self.s[i]) / max(self.s[i + 1] - self.s[i], 1e-9)
        q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

        def seg_n(k):
            a_, b_ = self.p[k], self.p[k + 1]
            L_ = math.dist(a_, b_) or 1.0
            return (-(b_[1] - a_[1]) / L_, (b_[0] - a_[0]) / L_)
        n0 = seg_n(i)
        nA = seg_n(i - 1) if i > 0 else n0
        nB = seg_n(i + 1) if i < len(self.p) - 2 else n0
        na = ((n0[0] + nA[0]) / 2, (n0[1] + nA[1]) / 2)
        nb = ((n0[0] + nB[0]) / 2, (n0[1] + nB[1]) / 2)
        n = (na[0] + (nb[0] - na[0]) * t, na[1] + (nb[1] - na[1]) * t)
        Ln = math.hypot(*n) or 1.0
        n = (n[0] / Ln, n[1] / Ln)
        return q, (n[1], -n[0]), n

    def xf(self, s, d, z):
        q, _, n = self.frame(s)
        return (q[0] + n[0] * d, q[1] + n[1] * d, self.gz + z)

    def stations(self, s0, s1, step=0.5):
        out = [s0]
        for sv in self.s:
            if s0 < sv < s1:
                out.append(sv)
        k = s0 + step
        while k < s1:
            out.append(k)
            k += step
        out.append(s1)
        return sorted(set(round(v, 4) for v in out))

    def band(self, s0, s1, d0, d1, z0, z1, slot, faces="otbi"):
        """Swept box between s0..s1: o = outer face (d1), i = inner (d0), t = top, b = bottom."""
        st = self.stations(s0, s1)
        m = self.S(slot)
        for a, b in zip(st, st[1:]):
            _, _, na = self.frame(a)
            nm = self.frame((a + b) / 2)[2]
            if "o" in faces:
                quad_facing(self.g, self.xf(a, d1, z0), self.xf(b, d1, z0), self.xf(b, d1, z1), self.xf(a, d1, z1), (nm[0], nm[1], 0), m)
            if "i" in faces:
                quad_facing(self.g, self.xf(a, d0, z0), self.xf(b, d0, z0), self.xf(b, d0, z1), self.xf(a, d0, z1), (-nm[0], -nm[1], 0), m)
            if "t" in faces:
                quad_facing(self.g, self.xf(a, d0, z1), self.xf(b, d0, z1), self.xf(b, d1, z1), self.xf(a, d1, z1), (0, 0, 1), m)
            if "b" in faces:
                quad_facing(self.g, self.xf(a, d0, z0), self.xf(b, d0, z0), self.xf(b, d1, z0), self.xf(a, d1, z0), (0, 0, -1), m)

    def post(self, s, d0, d1, w, z0, z1, slot):
        """Small upright box centred on s (mullion / column), oriented with the local frame."""
        q, t, n = self.frame(s)
        pts = [(q[0] + t[0] * a + n[0] * b, q[1] + t[1] * a + n[1] * b) for a, b in ((-w / 2, d0), (w / 2, d0), (w / 2, d1), (-w / 2, d1))]
        from braga_geo import prism as _prism
        _prism(self.g, pts if signed_area(pts) > 0 else pts[::-1], self.gz + z0, self.gz + z1, self.S(slot))

    def sloped(self, s0, s1, d0, z0, d1, z1, slot, both=True):
        """Sloped sheet (awning) from (d0, z0) to (d1, z1) along s0..s1."""
        st = self.stations(s0, s1)
        m = self.S(slot)
        for a, b in zip(st, st[1:]):
            for up in ((0, 0, 1), (0, 0, -1)) if both else ((0, 0, 1),):
                quad_facing(self.g, self.xf(a, d0, z0), self.xf(b, d0, z0), self.xf(b, d1, z1), self.xf(a, d1, z1), up, m)

    def lit(self, key):
        return (zlib.crc32(f"{self.name}{key}".encode()) % 100) < self.lit_pct


def indische2(P, s):
    """Indische Cafe (round 2, sv2024_indische_wide + sv2026_indische_front): curved corner building. Shops with red
    shutters / glass behind a maroon curved awning; white panelled band; curved ribbon window; big black curved fascia
    (3D letters added by the build); flat roof with a hipped tile roof set back."""
    L = P.L
    H = s["height"]
    P.band(0.0, L, -6.0, -0.3, -0.5, H + 0.2, "plaster_white_aged", faces="o")          # wall behind the skin (outer)
    bays = s["bays"]
    for k, (s0, s1, kind) in enumerate(bays):
        P.post(s0, -0.35, 0.05, 0.36, 0.0, 3.2, "plaster_white_aged")
        if kind == "shutter":
            P.band(s0 + 0.18, s1 - 0.18, -0.32, -0.25, 0.05, 3.0, "shutter_braga_red", faces="o")
        elif kind == "glass":
            P.band(s0 + 0.18, s1 - 0.18, -0.32, -0.3, 0.3, 3.0, "window_lit_warm" if P.lit(f"g{k}") else "shop_glass_lit", faces="o")
            P.band(s0 + 0.18, s1 - 0.18, -0.32, -0.12, 0.0, 0.3, "window_frame_dark_wood")
        else:                                                                    # open warung counter
            P.band(s0 + 0.18, s1 - 0.18, -2.5, -2.4, 0.0, 3.0, "cafe_interior_dark", faces="o")
            P.band(s0 + 0.18, s1 - 0.18, -0.6, -0.2, 0.0, 1.0, "wood_slats")
    P.post(bays[-1][1], -0.35, 0.05, 0.36, 0.0, 3.2, "plaster_white_aged")
    P.band(0.0, L, -0.3, 0.1, 3.0, 3.35, "plaster_white_aged")                               # beam above the shops
    P.sloped(0.0, L, 0.05, 3.25, 1.45, 2.75, "flag_red")                                     # maroon awning
    P.band(0.0, L, 1.42, 1.48, 2.5, 2.75, "flag_red")                                         # valance
    P.band(0.0, L, -0.3, 0.05, 3.35, 4.15, "plaster_white_aged")
    n = int(L / 1.2)
    for k in range(n):                                                                        # panelled white band
        s0 = k * L / n
        P.band(s0 + 0.04, s0 + L / n - 0.04, 0.05, 0.09, 4.2, 5.05, "plaster_stained_white")
    P.band(0.0, L, -0.3, 0.12, 5.05, 5.2, "plaster_white_aged")
    P.band(0.0, L, -0.3, -0.28, 5.2, 6.45, "window_glass", faces="o")                        # ribbon window
    k = 0.0
    while k <= L:
        P.post(k, -0.3, -0.2, 0.07, 5.2, 6.45, "metal_dark")
        k += 1.05
    P.band(0.0, L, -0.3, 0.05, 6.45, 6.55, "metal_dark")
    P.band(0.0, L, -0.3, 0.75, 6.55, 6.62, "plaster_white_aged", faces="b")                   # fascia soffit
    P.band(0.0, L, 0.6, 0.75, 6.55, H, "crossing_paint_black")                                # black fascia
    P.band(0.0, L, -0.3, 0.75, H, H + 0.08, "metal_dark", faces="t")
    return H


def green_shop(F, s):
    """Green 2-storey shophouse south of Indische on Braga (sv2024_indische_wide): orange side band, green walls,
    yellow-framed windows under small hoods, AC unit, yellow canopy beam on a white column, shop below."""
    L, H, dep = s["length"], s["height"], s["depth"]
    body(F, L, dep, H, "plaster_green_light")
    gf = 3.2
    F.skin(0.0, L, 0.0, gf, [(0.3, L - 0.6, 0.0, 2.9)], "plaster_green_light")
    F.bx(0.3, L - 0.6, -2.6, -2.5, 0.0, 2.9, "cafe_interior_dark")
    F.bx(0.3, L - 0.6, -2.6, -0.3, 2.85, 2.9, "plaster_white_aged")
    F.bx(0.6, 2.8, -1.2, -0.6, 0.0, 1.0, "wood_slats")                                    # food counter
    F.bx(L - 0.6, L - 0.2, 0.0, 0.4, 0.0, gf, "plaster_white_aged")                       # white column
    F.bx(-0.1, L + 0.1, 0.0, 1.1, gf - 0.1, gf + 0.45, "paint_yellow")                    # yellow canopy beam
    F.sign(L * 0.45, gf + 0.18, 2.2, 0.38, "sign_green", d=1.11)
    ops = [(0.9, 0.9 + 1.5, gf + 1.0, gf + 2.4), (L - 2.6, L - 1.1, gf + 1.0, gf + 2.4)]
    F.skin(0.0, L, gf + 0.45, H, ops, "plaster_green_light")
    for (u0, u1, z0, z1) in ops:
        F.window(u0, u1, z0, z1, "paint_yellow", cols=1, rows=1, key="G", fw=0.12)
        F.bx(u0 - 0.15, u1 + 0.15, 0.0, 0.25, z1 + 0.05, z1 + 0.25, "paint_yellow")       # hood
        for k in range(6):                                                                 # louvres
            zz = z0 + 0.15 + k * (z1 - z0 - 0.3) / 5
            F.bx(u0 + 0.12, u1 - 0.12, -0.22, -0.18, zz, zz + 0.04, "metal_dark")
    F.ac_unit(L / 2, gf + 1.2, 0.0)
    F.bx(-0.1, 0.45, -0.3, 0.2, gf + 0.45, H + 0.3, "paint_orange")                       # orange side band
    F.bx(-0.1, L + 0.1, -0.3, 0.2, H, H + 0.3, "paint_orange")
    return H


def low_white(F, s):
    """Low white building with a green fence / gate (west of Indische, sv2026_indische_front left edge)."""
    L, H, dep = s["length"], s["height"], s["depth"]
    body(F, L, dep, H, "plaster_white_aged")
    F.skin(0.0, L, 0.0, H, [(1.0, L * 0.5, 0.6, 2.6), (L * 0.5 + 0.8, L - 1.0, 0.6, 2.6)], "plaster_white_aged")
    F.window(1.0, L * 0.5, 0.6, 2.6, "metal_dark", cols=3, key="W")
    F.window(L * 0.5 + 0.8, L - 1.0, 0.6, 2.6, "metal_dark", cols=3, key="W2")
    F.bx(-0.1, L + 0.1, 0.0, 1.6, 0.0, 0.05, "concrete")
    F.bx(-0.05, L + 0.05, 1.55, 1.65, 0.0, 1.8, "paint_green_aged")                        # green sheet fence
    F.bx(-0.1, L + 0.1, -0.3, 0.4, H, H + 0.3, "plaster_white_aged")
    return H


def brick_bar(F, s):
    """Dark brick bar front ('i am beer'): brick wall up to a stepped crown, blue square columns at the ground floor,
    dark glazing, warm lit sign strip."""
    L, H, dep = s["length"], s["height"], s["depth"]
    body(F, L, dep, H, "plinth_brick")
    F.skin(0.0, L, 0.0, H, [(0.5, L - 0.5, 0.1, 3.0), (0.9, L - 0.9, 4.2, 6.0)], "plinth_brick")
    F.window(0.5, L - 0.5, 0.1, 3.0, "metal_dark", cols=3, key="B", sill=None, glass="shop_glass_lit")
    F.window(0.9, L - 0.9, 4.2, 6.0, "metal_dark", cols=2, key="Bu")
    for uc in (0.25, L - 0.25):
        F.bx(uc - 0.25, uc + 0.25, 0.0, 0.5, 0.0, 3.3, "sign_blue")
    F.bx(-0.05, L + 0.05, 0.0, 0.9, 3.2, 3.55, "sign_blue")
    F.bx(0.6, L - 0.6, 0.9, 0.95, 3.25, 3.5, "lantern_glass_warm")
    F.bx(-0.05, L + 0.05, -0.3, 0.15, H, H + 0.25, "plinth_brick")
    F.bx(L * 0.3, L * 0.7, -0.3, 0.15, H + 0.25, H + 0.8, "plinth_brick")
    return H


# ---------------------------------------------------------------------------------------------- Braga south (2026-10-06)
# Street View 2024 survey: data/references/photos/braga_south/ (reference only). Data: braga_row.json, style 'shoprow'.

def awning(F, u0, u1, z, depth, drop, slot, valance=0.25):
    """Fabric awning: sloped cloth from the wall out to `depth`, a hanging valance, thin steel arms (both faces)."""
    F.quad((u0, 0.0, z), (u1, 0.0, z), (u1, depth, z - drop), (u0, depth, z - drop), (0, 0.3, 1), slot, both=True)
    F.quad((u0, depth, z - drop), (u1, depth, z - drop), (u1, depth, z - drop - valance), (u0, depth, z - drop - valance),
           (0, 1, 0), slot, both=True)
    for uu in (u0 + 0.1, u1 - 0.1):
        F.bx(uu - 0.015, uu + 0.015, 0.0, depth, z - drop - 0.02, z - drop + 0.01, "metal_dark")


def tri(F, a, b, c, slot):
    """Double-sided triangle in facade coordinates (u, d, z)."""
    pa, pb, pc = F.xf(a), F.xf(b), F.xf(c)
    add(F.g, [pa, pb, pc], [(0, 1, 2)], F.S(slot))
    low = [(q[0], q[1], q[2] - 0.008) for q in (pa, pb, pc)]                     # underside: own vertices, no shared normals
    add(F.g, low, [(0, 2, 1)], F.S(slot))


def umbrella(F, uc, dc, r=1.25, h=2.4, slot="umbrella_red", n=12):
    """Round market umbrella with a scalloped edge, pole and base (Braga Permai terrace)."""
    F.bx(uc - 0.025, uc + 0.025, dc - 0.025, dc + 0.025, 0.0, h + 0.45, "metal_dark")
    F.bx(uc - 0.22, uc + 0.22, dc - 0.22, dc + 0.22, 0.0, 0.08, "concrete")
    pts = [(uc + r * math.cos(2 * math.pi * k / n), dc + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    top = (uc, dc, h + 0.45)
    for k in range(n):
        a, b = pts[k], pts[(k + 1) % n]
        tri(F, (a[0], a[1], h), (b[0], b[1], h), top, slot)
        for s_ in range(3):                                                       # scallops: 3 small drops per panel
            t0, t1 = s_ / 3, (s_ + 1) / 3
            p0 = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
            p1 = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
            pm = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
            tri(F, (p0[0], p0[1], h), (p1[0], p1[1], h), (pm[0], pm[1], h - 0.16), slot)


def paintings(F, u0, u1, n_rows=2):
    """Framed canvases for sale leaning on / hung along the shop front (Jl. Braga street painters), atlas braga_paintings."""
    for row in range(n_rows):
        u = u0 + F.rnd.uniform(0.0, 0.3)
        zb = 0.05 + row * 0.95
        while u < u1 - 0.4:
            w = F.rnd.choice((0.45, 0.6, 0.8, 1.0))
            h = F.rnd.choice((0.45, 0.6, 0.8))
            if u + w > u1:
                break
            d0 = 0.08 + (0.22 if row == 0 else 0.0)
            tilt = 0.0                                                                          # flat on the frame (tilted canvases sank into it)
            F.bx(u, u + w, d0 - 0.03, d0, zb, zb + h, "vendor_cart_wood")                   # frame / stretcher
            n0 = len(F.g["verts"])
            F.quad((u + 0.03, d0 + 0.002, zb + 0.03), (u + w - 0.03, d0 + 0.002, zb + 0.03),
                   (u + w - 0.03, d0 + 0.002 - tilt, zb + h - 0.03), (u + 0.03, d0 + 0.002 - tilt, zb + h - 0.03), (0, 1, 0), "braga_paintings")
            cx, cy = F.rnd.randrange(4), F.rnd.randrange(4)
            vs = F.g["verts"][n0:]
            us = [F.U[0] * (v[0] - F.A[0]) + F.U[1] * (v[1] - F.A[1]) for v in vs]
            zs = [v[2] for v in vs]
            F.g["uvs"][n0:] = [((cx + 0.04 + 0.92 * (uu - min(us)) / max(1e-6, max(us) - min(us))) / 4,
                                (cy + 0.04 + 0.92 * (zz - min(zs)) / max(1e-6, max(zs) - min(zs))) / 4) for uu, zz in zip(us, zs)]
            u += w + F.rnd.uniform(0.04, 0.2)


def shoprow(F, s):
    """Generic Braga shophouse block, driven by data: ground-floor units (rolling shutter, glass shop, wooden doors,
    open cafe, iron gate, hoarding) with fascia signs and awnings; upper floors with window rhythms (framed windows,
    ribbon glazing, glass block), pilasters, cornice, parapet. One lot = one call; heights / bays ESTIMATED from SV 2024."""
    L, H, dep = s["length"], s["height"], s.get("depth", 14.0)
    gf = s.get("gf", 3.6)
    wall, gwall = s.get("wall", "plaster_white_aged"), s.get("ground_wall", s.get("wall", "plaster_white_aged"))
    par = s.get("parapet", 0.9)
    # hollow ground floor (2026-10-07): a solid body put its front face right behind the shop glass, so no interior
    # could be seen (user: Indomaret / Alfamart 'kayak Circle K, dalemnya kelihatan'). Ground floor = back + side walls +
    # slab; the upper floors stay one solid mass.
    F.bx(0.0, L, -dep, -0.3, gf - 0.1, H, wall)
    F.bx(0.0, L, -dep, -0.3, H, H + 0.02, "roof_flat")
    F.bx(0.0, L, -dep, -dep + 0.3, -0.6, gf, wall)
    F.bx(0.0, 0.25, -dep, -0.3, -0.6, gf, wall)
    F.bx(L - 0.25, L, -dep, -0.3, -0.6, gf, wall)
    F.bx(0.0, L, -dep, -0.3, -0.6, 0.0, "concrete")
    F.bx(-0.05, L + 0.05, -0.3, 0.03, -1.5, 0.12, s.get("plinth", "plinth_black"))
    F.bx(-0.05, L + 0.05, 0.03, 0.55, -1.5, -0.02, "concrete")                     # front step (valley slope)
    if s.get("front_pad"):                                                  # paved strip up to the kerb (no grass gap)
        F.bx(-0.05, L + 0.05, 0.0, s["front_pad"], -0.6, 0.15, s.get("pad_slot", "sidewalk_braga_striped"))
    if s.get("arcade"):                                                     # five-foot way: slab over the walk on square columns
        ad = s["arcade"]
        gf_a = s.get("gf", 3.6)
        F.bx(-0.05, L + 0.05, 0.0, ad, gf_a - 0.15, gf_a + 0.3, s.get("wall", "plaster_white_aged"))
        n_c = max(1, int(L / 3.6))
        for k in range(n_c + 1):
            uc = min(max(k * L / n_c, 0.2), L - 0.2)
            F.bx(uc - 0.2, uc + 0.2, ad - 0.42, ad - 0.02, 0.15, gf_a - 0.15, s.get("wall", "plaster_white_aged"))
            F.bx(uc - 0.22, uc + 0.22, ad - 0.44, ad, 0.15, 1.1, s.get("col_base", "plaster_dark_grey"))
    units = s.get("units", [{"w": L, "kind": "shutter"}])
    tot = sum(u_["w"] for u_ in units)
    u, spans = 0.0, []
    for un in units:                                                            # widths are scaled to the lot length
        w = un["w"] * L / tot
        spans.append((u, u + w, un))
        u += w
    pier = s.get("pier", 0.3)
    opened = [(u0 + pier / 2, u1 - pier / 2, 0.12, gf - un.get("lintel", 0.55), u0, u1, un) for u0, u1, un in spans
              if un["kind"] not in ("none", "hoarding")]
    F.skin(0.0, L, -0.3, gf, [o[:4] for o in opened], gwall)
    for o0, o1, z0, z1, u0, u1, un in opened:
        k = un["kind"]
        if k == "shutter":
            F.shutter(o0, o1, z0, z1, un.get("slot", "shutter_braga_grey"), rust=un.get("rust", 0.3))
            if un.get("tags"):
                F.bx(o0 + 0.2, o1 - 0.2, -0.163, -0.16, z0 + 0.4, z1 - 0.6, "graffiti_tags")
        elif k in ("glass", "open"):
            back = un.get("back", 6.0)
            F.bx(o0, o1, -back, -back + 0.1, z0, z1 + 0.4, un.get("interior", "cafe_interior_wall"))
            F.bx(o0, o1, -back, -0.3, z0 - 0.04, z0, un.get("floor", "floor_tiles_cream"))
            F.bx(o0, o1, -back, -0.3, z1 + 0.35, z1 + 0.4, "plaster_white_aged")
            for uw in (o0 - 0.1, o1):                                           # side walls of the room (hollow body)
                F.bx(uw, uw + 0.1, -back, -0.3, z0 - 0.04, z1 + 0.4, un.get("interior", "cafe_interior_wall"))
            F.bx(o0 + 0.3, o1 - 0.3, -back + 0.1, -back + 0.6, z0, z0 + 1.6,
                 un.get("fit", "products_shelf") if un.get("shelves", True) else "cafe_wood_top")
            for kk in range(int((o1 - o0) / 2.2)):                              # ceiling lights
                uu = o0 + 1.1 + kk * 2.2
                F.bx(uu - 0.3, uu + 0.3, -back / 2 - 0.3, -back / 2 + 0.3, z1 + 0.33, z1 + 0.35, "spbu_led_white")
            if un.get("lit", True):                                             # night: CSP point light in the shop
                F.int_lights.append(F.xf(((o0 + o1) / 2, -back / 2, z1 + 0.1)))
            if k == "glass":
                F.window(o0, o1, z0, z1, un.get("frame", "metal_dark"), cols=max(1, int((o1 - o0) / 1.6)), rows=1,
                         transom=[z1 - 0.5], key=f"G{u0:.0f}", sill=None, glass="glass_clear", fw=0.06, lit=False)
            else:                                                               # open front: counter
                F.bx(o0 + 0.4, o1 - 0.4, -1.4, -1.0, z0, z0 + 1.0, un.get("counter", "cafe_wood_top"))
        elif k == "doors":                                                      # tall timber doors
            n = un.get("leaves", 2)
            F.bx(o0, o1, -0.62, -0.6, z0, z1, "cafe_interior_dark")
            for kk in range(n):
                a_, b_ = o0 + (o1 - o0) * kk / n, o0 + (o1 - o0) * (kk + 1) / n
                F.bx(a_ + 0.02, b_ - 0.02, -0.2, -0.14, z0, z1, un.get("slot", "shutter_brown"))
                F.bx(a_ + 0.12, b_ - 0.12, -0.14, -0.12, z0 + 0.3, z1 - 0.4, "vendor_cart_wood")
        elif k == "mart":                                                       # Indomaret / Alfamart behind clear glass
            mart_interior(F, o0, o1, un.get("back", 10.0), z1 + 0.4, un.get("brand", "indomaret"), un.get("door", "right"))
            F.window(o0, o1, z0, z1, un.get("frame", "metal_box_grey"), cols=max(2, int((o1 - o0) / 1.3)), rows=1,
                     transom=[z1 - 0.45], key=f"M{u0:.0f}", sill=None, glass="glass_clear", fw=0.06, lit=False)
            ud = o1 - 1.4 if un.get("door", "right") == "right" else o0 + 1.4
            for uu in (ud - 0.12, ud + 0.12):                                   # glass door push bars + PUSH / PULL stickers
                F.bx(uu - 0.02, uu + 0.02, -0.26, -0.2, 0.95, 1.25, "train_stainless")
            F.bx(o0, o1, -0.31, -0.3, 0.12, 0.45, un.get("kick", "metal_box_grey"))
            for kk in range(un.get("posters", 2)):                              # small promo posters high on the glass
                uc = o0 + 0.6 + kk * (o1 - o0 - 1.2) / max(1, un.get("posters", 2) - 1)
                if abs(uc - ud) > 0.9:
                    F.sign(uc, z1 - 0.75, 0.45, 0.6, F.rnd.choice(("braga_ck_poster_red", "braga_ck_poster_asik")), d=-0.33)
            if un.get("terrace"):                                               # stacked water galons / boxes in front
                for (tu, kind) in un["terrace"]:
                    if kind == "galon":
                        for ii in range(3):
                            for jj in range(2):
                                from braga_geo import cylinder
                                cylinder(F.g, u0 + tu + ii * 0.3, 0.5 + jj * 0.3, 0.12, 0.6, 0.13, 10, F.S("glass_clear"), xf=F.xf)
                    else:
                        for ii in range(4):
                            for jj in range(F.rnd.randint(2, 4)):
                                F.bx(u0 + tu + ii * 0.42, u0 + tu + ii * 0.42 + 0.4, 0.3, 0.6, 0.12 + jj * 0.3, 0.12 + jj * 0.3 + 0.29, "paint_yellow")
        elif k == "velg":                                                       # open wheel shop with interior
            velg_shop_interior(F, o0, o1, un.get("back", 8.0), z1 + 0.4)
        elif k == "gate":                                                       # folding iron gate over a dark shop
            F.bx(o0, o1, -1.2, -1.18, z0, z1, "cafe_interior_dark")
            F.railing(o0, o1, z0, z1 - z0, -0.15, "metal_dark", 0.09)
    for u0, u1, un in spans:
        if un["kind"] == "hoarding":                                            # printed construction hoarding
            F.bx(u0, u1, 0.0, 0.05, 0.0, gf - 0.2, "cafe_fabric_black")
            F.bx(u0, u1, -0.3, 0.0, 0.0, gf, gwall)
        if un.get("paintings"):
            paintings(F, u0 + 0.2, u1 - 0.2, un["paintings"])
        if un.get("racks"):                                                     # orange rim racks on the sidewalk
            velg_rack(F, u0 + 0.3, min(u1 - 0.3, u0 + 0.3 + un["racks"]), un.get("rack_d", 0.9))
        for (tu, td, tn) in un.get("tyres", []):
            tyre_stack(F, u0 + tu, td, tn)
        sg = un.get("sign")
        if sg:
            zc = sg.get("z", gf - un.get("lintel", 0.55) / 2)
            out = sg.get("out", 0.25) if sg.get("box") else 0.04
            if sg.get("box"):
                F.bx((u0 + u1) / 2 - sg["w"] / 2 - 0.05, (u0 + u1) / 2 + sg["w"] / 2 + 0.05, 0.0, out,
                     zc - sg["h"] / 2 - 0.05, zc + sg["h"] / 2 + 0.05, sg["box"])
            F.sign((u0 + u1) / 2, zc, sg["w"], sg["h"], sg["mat"], d=out + 0.01)
            F.uplight((u0 + u1) / 2, out, zc - sg["h"] / 2)
        aw = un.get("awning")
        if aw:
            if aw["kind"] == "fabric":
                awning(F, u0, u1, gf + aw.get("z", 0.25), aw.get("depth", 1.6), aw.get("drop", 0.6), aw.get("slot", "awning_maroon"))
            elif aw["kind"] == "slab":
                F.bx(u0 - 0.05, u1 + 0.05, 0.0, aw.get("depth", 1.2), gf - 0.05, gf + 0.12, aw.get("slot", "concrete_stained"))
            elif aw["kind"] == "metal":                                         # corrugated metal hood
                F.quad((u0, 0.0, gf + 0.9), (u1, 0.0, gf + 0.9), (u1, aw.get("depth", 1.2), gf + 0.2), (u0, aw.get("depth", 1.2), gf + 0.2),
                       (0, 0.5, 1), aw.get("slot", "zinc_corrugated"), both=True)
    F.bx(-0.05, L + 0.05, -0.3, 0.06, gf - 0.12, gf + 0.05, s.get("band", "concrete_stained"))   # floor band
    up = s.get("upper", {"kind": "windows", "n": max(1, int(L / 2.8))})
    floors = s.get("floors", 2) - 1
    fh = (H - gf - par) / max(1, floors)
    wins = []
    for f in range(floors):
        zb = gf + f * fh
        kind = up.get("kind", "windows")
        if kind == "windows":
            n = up["n"]
            bw = (L - 0.6) / n
            for kk in range(n):
                wins.append((0.3 + kk * bw + up.get("gap", 0.35), 0.3 + (kk + 1) * bw - up.get("gap", 0.35),
                             zb + up.get("sill", 0.95), zb + fh - up.get("head", 0.45)))
        elif kind in ("ribbon", "glassblock"):
            wins.append((up.get("u0", 0.4), L - up.get("u1", 0.4), zb + up.get("sill", 0.9), zb + fh - up.get("head", 0.5)))
        elif kind == "none":
            pass
    F.skin(0.0, L, gf + 0.05, H, wins, wall)
    for (a_, b_, z0, z1) in wins:
        if up.get("kind") == "glassblock":
            F.bx(a_, b_, -0.22, -0.18, z0, z1, "glass_block")
            for kk in range(1, int((b_ - a_) / 0.2)):
                F.bx(a_ + kk * 0.2 - 0.01, a_ + kk * 0.2 + 0.01, -0.18, -0.16, z0, z1, "concrete")
            for kk in range(1, int((z1 - z0) / 0.2)):
                F.bx(a_, b_, -0.18, -0.16, z0 + kk * 0.2 - 0.01, z0 + kk * 0.2 + 0.01, "concrete")
        else:
            F.window(a_, b_, z0, z1, up.get("frame", "window_frame_white"), cols=up.get("cols", 2), rows=up.get("rows", 1),
                     transom=[z1 - up["transom"]] if up.get("transom") else None, key="U", fw=up.get("fw", 0.07),
                     glass=up.get("glass", "window_glass"), broken=up.get("broken", 0.05))
        if up.get("balconette"):
            F.balconette(a_ - 0.08, b_ + 0.08, z0 - 0.05, 0.9, 0.3)
        if up.get("rail"):
            F.railing(a_, b_, z0 - 0.05, 0.95, 0.12, "metal_dark", 0.11)
    for uc in s.get("pilasters", []):
        F.bx(uc - 0.18, uc + 0.18, 0.0, 0.12, 0.0 if s.get("full_pilasters") else gf + 0.05, H - 0.3, s.get("pil_slot", "plaster_white_aged"))
    if s.get("cornice", True):
        F.bx(-0.08, L + 0.08, -0.3, 0.35, H - par, H - par + 0.2, s.get("cornice_slot", "plaster_white_aged"))
    F.bx(-0.05, L + 0.05, -0.3, 0.1, H - par + 0.2, H, s.get("parapet_slot", wall))
    for uc in s.get("ac", []):
        F.ac_unit(uc, gf + 1.2, 0.0)
    if s.get("pipe"):
        F.pipe(L - 0.3, 0.0, H, 0.12, "utility_rust_heavy")
    for slot, z0, z1 in s.get("stripes", []):                                   # brand colour bands (Indomaret)
        F.bx(-0.05, L + 0.05, 0.0, 0.14, z0, z1, slot)
    for (u0, u1, z0, z1, slot) in s.get("louvers", []):                         # horizontal slat screens (Alfamart front)
        F.bx(u0, u1, 0.02, 0.06, z0, z1, "cafe_interior_dark")
        z = z0
        while z < z1 - 0.03:
            F.bx(u0, u1, 0.06, 0.16, z, z + 0.035, slot)
            z += 0.09
    for (u0, u1, z0, z1, a, b) in s.get("fascia_segments", []):                  # Alfamart red / yellow segmented fascia
        n = max(1, int((u1 - u0) / 1.45))
        for kk in range(n):
            ua, ub = u0 + (u1 - u0) * kk / n + 0.03, u0 + (u1 - u0) * (kk + 1) / n - 0.03
            zm = z0 + (z1 - z0) * 0.3
            F.quad((ua, 0.35, z0), (ub, 0.35, z0), (ub, 0.4, zm), (ua, 0.4, zm), (0, 1, 0), b)
            F.quad((ua, 0.4, zm), (ub, 0.4, zm), (ub, 0.2, z1), (ua, 0.2, z1), (0, 1, 0.5), a)
            F.bx(ua - 0.03, ua, 0.0, 0.4, z0, z1, "metal_box_grey")
        F.bx(u0, u1, 0.0, 0.2, z0 - 0.05, z0, "metal_box_grey")
    for pr in s.get("props", []):                                               # street-front props (frame: u, d > 0 = street)
        props_item(F, pr)
    for sg in s.get("signs", []):                                               # free signs: u, z, w, h, material, out
        if sg.get("box"):
            F.bx(sg["u"] - sg["w"] / 2 - 0.05, sg["u"] + sg["w"] / 2 + 0.05, 0.0, sg.get("out", 0.2),
                 sg["z"] - sg["h"] / 2 - 0.05, sg["z"] + sg["h"] / 2 + 0.05, sg["box"])
        F.sign(sg["u"], sg["z"], sg["w"], sg["h"], sg["mat"], d=sg.get("out", 0.2) + 0.01)
        F.uplight(sg["u"], sg.get("out", 0.2), sg["z"] - sg["h"] / 2)
    shop_letters(F, s)                                                          # raised 3D shop letters
    if s.get("balustrade"):                                                     # white balustrade on the parapet
        F.railing(0.1, L - 0.1, H, 0.75, 0.0, "plaster_white_aged", 0.22)
        for uc in [0.15 + k * (L - 0.3) / 4 for k in range(5)]:
            F.bx(uc - 0.15, uc + 0.15, -0.15, 0.15, H, H + 1.0, "plaster_white_aged")
    if s.get("planters_top"):                                                   # planter boxes with greenery on the edge
        u = 0.2
        while u < L - 1.0:
            F.bx(u, u + 1.0, 0.0, 0.5, gf + 0.05, gf + 0.45, "planter_black")
            F.shrubs.append((F.xf((u + 0.5, 0.25, gf + 0.45)), F.rnd.uniform(0.35, 0.5)))
            u += 1.1
    if s.get("awning_box"):                                                     # black fabric box awnings on upper windows
        for (a_, b_, z0, z1) in wins:
            awning(F, a_ - 0.05, b_ + 0.05, z1 + 0.15, 0.6, 0.45, "cafe_fabric_black", valance=0.15)
    return H


def braga_permai(F, s):
    """Braga Permai (sv2024_y392_east): building set back behind a terrace - black steel pergola, planters,
    red scalloped umbrellas, bench, menu board; upper floor glazed under a brown overhanging roof."""
    L, H, dep = s["length"], s["height"], s.get("depth", 16.0)
    gf = 3.6
    body(F, L, dep, H, "plaster_white_aged")
    F.skin(0.0, L, -0.3, gf, [(0.6, L - 3.2, 0.1, gf - 0.4)], "plaster_dark_grey")
    F.window(0.6, L - 3.2, 0.1, gf - 0.4, "cafe_steel_black", cols=6, rows=1, transom=[gf - 1.1], key="P", sill=None,
             glass="glass_clear", fw=0.06)
    F.bx(0.6, L - 3.2, -7.0, -6.9, 0.1, gf, "cafe_interior_wall")
    F.bx(0.6, L - 3.2, -7.0, -0.3, 0.06, 0.1, "floor_tiles_cream")
    for kk in range(int((L - 3.8) / 1.6)):
        uu = 1.4 + kk * 1.6
        F.bx(uu - 0.4, uu + 0.4, -4.0, -3.2, 0.0, 0.75, "cafe_wood_top")                  # tables inside
    F.bx(L - 3.0, L, -0.3, 0.05, 0.0, gf + 2.4, "plaster_terracotta")                      # terracotta side wall
    T = s.get("terrace", 4.3)                                                              # terrace towards the street
    F.bx(0.0, L, 0.0, T, -0.05, 0.06, "floor_tiles_cream")
    for dd in (0.05, T - 0.08):                                                            # open pergola: beams only
        F.bx(0.0, L - 3.0, dd - 0.06, dd + 0.06, gf - 0.15, gf, "cafe_steel_black")
    uu = 0.0
    while uu <= L - 3.0:
        F.bx(uu - 0.04, uu + 0.04, 0.0, T, gf - 0.12, gf - 0.02, "cafe_steel_black")
        uu += 1.2
    for uu in [0.15 + k * (L - 3.3) / 4 for k in range(5)]:
        F.bx(uu - 0.06, uu + 0.06, T - 0.12, T, 0.0, gf, "cafe_steel_black")
    for uu0 in [0.3 + k * (L - 3.6) / 4 for k in range(4)]:                               # planter boxes on the edge
        F.bx(uu0, uu0 + (L - 3.6) / 4 - 0.4, T - 0.9, T - 0.1, 0.0, 0.7, "planter_black")
        F.bx(uu0 + 0.05, uu0 + (L - 3.6) / 4 - 0.45, T - 0.85, T - 0.15, 0.7, 0.72, "soil_mulch")
        u_ = uu0 + 0.35
        while u_ < uu0 + (L - 3.6) / 4 - 0.5:                                              # 3D shrubs (placed by the build)
            F.shrubs.append((F.xf((u_, T - 0.5, 0.7)), F.rnd.uniform(0.45, 0.6)))
            u_ += 0.7
    for uc in s.get("umbrellas_u", [2.0, 5.0, 9.5]):
        umbrella(F, uc, T * 0.45, r=1.35, h=2.35)
    F.bx(L * 0.5 - 0.8, L * 0.5 + 0.8, T - 1.5, T - 1.1, 0.0, 0.45, "cafe_wood_top")       # bench
    F.bx(L - 2.6, L - 2.0, T - 1.6, T - 1.0, 0.0, 1.5, "planter_black")                    # menu blackboard
    F.bx(L - 2.58, L - 2.02, T - 1.0, T - 0.98, 0.5, 1.4, "metal_dark")
    F.skin(0.0, L, gf + 0.14, H, [(0.8, L - 0.8, gf + 1.0, H - 1.2)], "plaster_white_aged")
    F.window(0.8, L - 0.8, gf + 1.0, H - 1.2, "metal_dark", cols=8, key="PU", glass="window_glass", fw=0.05)
    F.quad((-0.3, -1.0, H + 0.6), (L + 0.3, -1.0, H + 0.6), (L + 0.3, 1.4, H - 0.4), (-0.3, 1.4, H - 0.4), (0, 0.6, 1),
           "tin_roof_brown", both=True)
    F.bx(-0.3, L + 0.3, 1.3, 1.45, H - 0.75, H - 0.35, "wood_slats")
    return H + 0.6


# ---------------------------------------------------------------------------------------------- Suniaraja velg shops (2026-10-06)
# Jl. Suniaraja wheel / tyre shops (user screenshot 40 '39 Jl. Suniaraja', sv2024_x-135_south_abah_velg_glass_block,
# sv2024_x-68_south_djs_wheels_susu_murni): open fronts, orange steel racks of rims on the sidewalk, tyre stacks.

def rim(F, uc, dc, zc, r=0.3, w=0.2, slot="train_stainless", spokes=5, seg=14):
    """Alloy rim standing upright facing the street (axis along d): barrel, face disc, spokes, hub."""
    d0, d1 = dc - w / 2, dc + w / 2
    pts = [(uc + r * math.cos(2 * math.pi * k / seg), zc + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    for k in range(seg):                                                   # barrel (outer + lip)
        a, b = pts[k], pts[(k + 1) % seg]
        F.quad((a[0], d0, a[1]), (b[0], d0, b[1]), (b[0], d1, b[1]), (a[0], d1, a[1]), (a[0] - uc, 0, a[1] - zc), slot)
    lip = [(uc + (r - 0.035) * math.cos(2 * math.pi * k / seg), zc + (r - 0.035) * math.sin(2 * math.pi * k / seg)) for k in range(seg)]
    for k in range(seg):                                                   # front lip ring
        a, b, c, e = pts[k], pts[(k + 1) % seg], lip[(k + 1) % seg], lip[k]
        F.quad((a[0], d1, a[1]), (b[0], d1, b[1]), (c[0], d1, c[1]), (e[0], d1, e[1]), (0, 1, 0), slot)
    F.quad((uc - r * 0.9, d0 + 0.02, zc - r * 0.9), (uc + r * 0.9, d0 + 0.02, zc - r * 0.9), (uc + r * 0.9, d0 + 0.02, zc + r * 0.9),
           (uc - r * 0.9, d0 + 0.02, zc + r * 0.9), (0, 1, 0), "metal_dark")       # dark inner barrel
    for k in range(spokes):                                                # spokes + hub
        a = 2 * math.pi * k / spokes + F.rnd.uniform(-0.1, 0.1)
        c, s = math.cos(a), math.sin(a)
        p0, p1 = (uc + c * 0.07, zc + s * 0.07), (uc + c * (r - 0.04), zc + s * (r - 0.04))
        nx, nz = -s * 0.03, c * 0.03
        F.quad((p0[0] - nx, d1 - 0.02, p0[1] - nz), (p1[0] - nx, d1 - 0.05, p1[1] - nz), (p1[0] + nx, d1 - 0.05, p1[1] + nz),
               (p0[0] + nx, d1 - 0.02, p0[1] + nz), (0, 1, 0), slot)
    F.bx(uc - 0.06, uc + 0.06, d1 - 0.04, d1 - 0.01, zc - 0.06, zc + 0.06, slot)


def tyre_stack(F, uc, dc, n, r=0.32, w=0.21):
    from braga_geo import cylinder
    for k in range(n):
        p = F.xf((uc + F.rnd.uniform(-0.03, 0.03), dc + F.rnd.uniform(-0.03, 0.03), 0.0))
        cylinder(F.g, p[0], p[1], F.gz + k * (w + 0.005), F.gz + k * (w + 0.005) + w, r, 14, F.S("train_rubber"))
        cylinder(F.g, p[0], p[1], F.gz + k * (w + 0.005) + w, F.gz + k * (w + 0.005) + w + 0.004, r * 0.55, 10, F.S("metal_dark"))


def velg_rack(F, u0, u1, dc, levels=4, slot="paint_orange"):
    """Orange steel display rack with rims on every level (sidewalk display in front of the shops)."""
    for uu in (u0, u1):
        F.bx(uu - 0.03, uu + 0.03, dc - 0.25, dc - 0.19, 0.0, levels * 0.62 + 0.1, slot)
        F.bx(uu - 0.03, uu + 0.03, dc + 0.19, dc + 0.25, 0.0, levels * 0.62 + 0.1, slot)
    for lv in range(levels):
        z = 0.1 + lv * 0.62
        F.bx(u0, u1, dc - 0.25, dc + 0.25, z - 0.03, z, slot)
        u = u0 + 0.35
        while u < u1 - 0.3:
            rim(F, u, dc, z + 0.3, r=F.rnd.choice((0.27, 0.29, 0.31)), slot=F.rnd.choice(("train_stainless", "train_stainless", "metal_dark", "gold")))
            u += 0.62


def velg_shop_interior(F, u0, u1, back, gf):
    """Inside an open wheel shop: walls hung with rims, tyre stacks, a counter with a computer, fluorescent tubes."""
    F.bx(u0, u1, -back, -back + 0.1, 0.0, gf - 0.3, "concrete_stained")
    F.bx(u0, u1, -back, -0.3, -0.04, 0.0, "concrete")
    F.bx(u0, u1, -back, -0.3, gf - 0.35, gf - 0.3, "plaster_white_aged")
    for row in range(3):                                                   # rims on the back wall
        u = u0 + 0.5
        while u < u1 - 0.4:
            rim(F, u, -back + 0.25, 0.6 + row * 0.75, r=0.28, slot=F.rnd.choice(("train_stainless", "metal_dark", "gold")))
            u += 0.7
    for k in range(int((u1 - u0) / 1.4)):
        tyre_stack(F, u0 + 0.7 + k * 1.4, -back * 0.55, F.rnd.randint(3, 7))
    F.bx(u1 - 2.2, u1 - 0.4, -2.2, -1.6, 0.0, 1.0, "cafe_wood_top")         # counter + monitor
    F.bx(u1 - 1.5, u1 - 1.0, -2.0, -1.95, 1.0, 1.35, "metal_dark")
    for k in range(max(1, int((u1 - u0) / 2.5))):
        uu = u0 + 1.2 + k * 2.5
        F.bx(uu - 0.6, uu + 0.6, -back / 2 - 0.05, -back / 2 + 0.05, gf - 0.42, gf - 0.36, "spbu_led_white")


# ---------------------------------------------------------------------------------- 2026-10-07 Suniaraja / Perintis round
# User photos 47-63 (data/references/photos/suniaraja/user_*): minimarkets like Circle K (interior seen through glass),
# Braga Citywalk entrances (Suniaraja driveway + Braga walkway), Kantor Pusat KAI front, BNI front plaza, rusty billboard.

def mart_interior(F, o0, o1, back, top, brand="indomaret", door="right"):
    """Indomaret / Alfamart sales floor behind clear glass: white tiles, LED tube rows, gondolas running into the depth
    (aisles seen from the street) with brand end caps, lit chillers along the back wall, till + cigarette rack by the door."""
    cols = {"indomaret": ("sign_red", "sign_blue", "sign_board_yellow"), "alfamart": ("sign_red", "paint_yellow", "sign_blue"),
            "jumuso": ("paint_mint", "plaster_white_aged", "paint_mint"),
            "circlek": ("sign_red", "paint_orange", "sign_red")}[brand]
    z0 = 0.12
    F.bx(o0, o1, -back, -0.3, z0 - 0.04, z0, "floor_tiles_cream")
    F.bx(o0, o1, -back, -back + 0.1, z0, top, "plaster_white_aged")
    for uw in (o0 - 0.1, o1):
        F.bx(uw, uw + 0.1, -back, -0.3, z0, top, "plaster_white_aged")
    for fu in (0.25, 0.75):                                                  # shop lights (CSP, night): products readable
        for fd in (0.3, 0.7):
            F.int_lights.append(F.xf((o0 + (o1 - o0) * fu, -back * fd, top - 0.4)))
    F.bx(o0, o1, -back, -0.3, top - 0.05, top, "plaster_white_aged")
    d = -1.4
    while d > -back + 1.0:                                                   # LED tube rows
        u = o0 + 0.9
        while u < o1 - 0.8:
            F.bx(u - 0.6, u + 0.6, d - 0.04, d + 0.04, top - 0.09, top - 0.05, "spbu_led_white")
            u += 1.8
        d -= 2.0
    u = o0 + 0.25
    while u < o1 - 0.9:                                                      # chillers (glass doors, lit, drinks)
        F.bx(u, u + 0.85, -back + 0.1, -back + 0.8, z0, z0 + 2.05, "metal_box_grey")
        for zz in (0.55, 0.95, 1.35, 1.75):
            uu = u + 0.07
            while uu < u + 0.75:
                F.product(uu, uu + 0.07, -back + 0.78, -back + 0.5, z0 + zz - 0.36, z0 + zz - 0.08, 1)
                uu += 0.09
        F.bx(u + 0.05, u + 0.8, -back + 0.8, -back + 0.82, z0 + 0.15, z0 + 1.95, "glass_clear")
        F.bx(u + 0.05, u + 0.8, -back + 0.78, -back + 0.8, z0 + 1.97, z0 + 2.05, "spbu_led_white")
        u += 0.88
    F.bx(o0, o1, -back + 0.1, -back + 0.9, z0 + 2.05, z0 + 2.4, cols[0])        # brand band over the chillers
    sg = 1 if door == "right" else -1
    ud = o1 - 1.4 if door == "right" else o0 + 1.4
    ca, cb = sorted((ud - sg * 1.1, ud - sg * 2.9))                            # till counter beside the door
    F.bx(ca, cb, -2.5, -1.9, z0, z0 + 1.0, "plaster_white_aged")
    F.bx(ca, cb, -1.92, -1.88, z0 + 0.1, z0 + 0.9, cols[1])
    F.bx(ca - 0.05, cb + 0.05, -2.55, -1.85, z0 + 1.0, z0 + 1.05, "cafe_wood_top")
    for uc in (ca + 0.5, cb - 0.6):                                          # two tills (screen + scanner)
        F.bx(uc - 0.2, uc + 0.2, -2.3, -2.25, z0 + 1.05, z0 + 1.4, "metal_dark")
    F.bx(ca, cb, -3.5, -3.2, z0 + 0.8, z0 + 1.9, "metal_box_grey")            # cigarette rack behind the cashier (wall-hung)
    for zz in (0.9, 1.25, 1.6, 1.95):
        u = ca + 0.05
        while u < cb - 0.08:
            F.product(u, u + 0.06, -3.22, -3.3, z0 + zz - 0.3, z0 + zz - 0.1, 1)
            u += 0.07
    for k in range(3):                                                       # impulse racks in front of the counter
        F.bx(ca + 0.3 + k * 0.8, ca + 0.9 + k * 0.8, -1.85, -1.6, z0, z0 + 0.8, "metal_box_grey")
        F.product(ca + 0.32 + k * 0.8, ca + 0.88 + k * 0.8, -1.62, -1.8, z0 + 0.5, z0 + 0.75, 1)
    gu0, gu1 = o0 + 0.6, o1 - 0.6                                            # gondolas parallel to the glass (Circle K
    if door == "right":                                                      # layout): products face the street
        gu1 = min(gu1, ca - 0.8)
    else:
        gu0 = max(gu0, cb + 0.8)
    rows_d = [d_ for d_ in (-4.4, -6.6, -8.8) if d_ > -back + 1.6]
    for dc in rows_d:
        u0g, u1g = (gu0, gu1) if dc > -5.0 else (o0 + 0.6, o1 - 0.6)       # first row stops at the till
        if u1g - u0g < 1.5:
            continue
        F.bx(u0g, u1g, dc - 0.45, dc + 0.45, z0, z0 + 0.12, "metal_dark")
        F.bx(u0g, u1g, dc - 0.05, dc + 0.05, z0 + 0.12, z0 + 1.65, "metal_box_grey")
        for zz in (0.15, 0.55, 0.95, 1.35):
            F.bx(u0g, u1g, dc - 0.42, dc + 0.42, z0 + zz - 0.03, z0 + zz, "metal_box_grey")
            for sd in (1, -1):
                u = u0g + 0.02
                while u < u1g - 0.12:
                    w = F.rnd.choice((0.09, 0.12, 0.16, 0.2))
                    F.product(u, min(u1g, u + w - 0.01), dc + sd * 0.4, dc + sd * 0.08, z0 + zz, z0 + zz + F.rnd.uniform(0.18, 0.33), sd)
                    u += w
        F.bx(u0g, u1g, dc - 0.03, dc + 0.03, z0 + 1.65, z0 + 1.9, cols[0])         # shelf header strip
        for ue in (u0g - 0.03, u1g):                                         # brand end caps
            F.bx(ue, ue + 0.03, dc - 0.45, dc + 0.45, z0, z0 + 1.65, cols[1])
    return top


def props_item(F, pr):
    """Street-front props in the facade frame (d > 0 = toward the street)."""
    from braga_geo import cylinder
    t, u, d = pr["type"], pr["u"], pr.get("d", 0.8)
    if t == "bollard":
        F.bx(u - 0.05, u + 0.05, d - 0.05, d + 0.05, 0.0, pr.get("h", 0.9), pr.get("slot", "sign_blue"))
        if pr.get("plate"):
            F.bx(u - 0.25, u + 0.25, d - 0.02, d + 0.02, pr.get("h", 0.9) - 0.35, pr.get("h", 0.9) - 0.1, pr.get("slot", "sign_blue"))
    elif t == "pole_sign":                                                   # sign board on 1 / 2 posts
        w, h, z = pr["w"], pr["h"], pr["z"]
        for uu in ((u,) if pr.get("posts", 2) == 1 else (u - w / 2 + 0.1, u + w / 2 - 0.1)):
            cylinder(F.g, uu, d - 0.06, 0.0, z + h / 2, 0.04, 8, F.S("metal_box_grey"), xf=F.xf)
        F.bx(u - w / 2 - 0.03, u + w / 2 + 0.03, d - 0.04, d, z - h / 2 - 0.03, z + h / 2 + 0.03, pr.get("box", "metal_box_grey"))
        F.sign(u, z, w, h, pr["mat"], d=d + 0.005)
    elif t == "planter_rw":                                                  # red / white striped planter with a shrub
        for k in range(4):
            F.bx(u - 0.6, u + 0.6, d - 0.5, d + 0.5, k * 0.18, (k + 1) * 0.18, "barrier_paint_red" if k % 2 else "plaster_white_aged")
        F.shrubs.append((F.xf((u, d, 0.72)), 0.8))
    elif t == "billboard_rusty":
        billboard_rusty(F, u, d, pr.get("top", 13.0), pr.get("w", 8.0), pr.get("h", 4.0))
    elif t == "pylon":                                                       # brand box sign on a steel pole (both faces)
        w, h, z = pr["w"], pr["h"], pr["z"]
        cylinder(F.g, u, d, 0.0, z, 0.12, 10, F.S("metal_box_grey"), xf=F.xf)
        F.bx(u - w / 2, u + w / 2, d - 0.2, d + 0.2, z, z + h, pr.get("box", "barrier_paint_red"))
        F.sign(u, z + h / 2, w - 0.15, h - 0.15, pr["mat"], d=d + 0.205)
        F.uplight(u, d + 0.2, z)
        if pr.get("round"):                                                  # round sub sign under the box (bean! spot)
            F.bx(u - 0.5, u + 0.5, d - 0.08, d + 0.08, z - 1.1, z - 0.1, "metal_dark")
    elif t == "flag_banner":                                                 # feather flag on a pole
        cylinder(F.g, u, d, 0.0, 3.4, 0.025, 6, F.S("metal_box_grey"), xf=F.xf)
        F.quad((u + 0.03, d, 0.9), (u + 0.75, d, 1.1), (u + 0.75, d, 3.2), (u + 0.03, d, 3.4), (0, 1, 0), pr.get("slot", "sign_red"), both=True)
    elif t == "cones":
        for k in range(pr.get("n", 3)):
            cylinder(F.g, u + k * 0.8, d, 0.0, 0.7, 0.16, 10, F.S("paint_orange"), xf=F.xf, r_top=0.02)


def billboard_rusty(F, u, d, top, w, h):
    """Big empty billboard on one steel column (user photos 47 / 49): rusty frame + bare lattice, torn white trims, catwalk."""
    from braga_geo import cylinder
    z0 = top - h
    cylinder(F.g, u, d, -0.3, z0 - 0.2, 0.32, 12, F.S("utility_rust_heavy"), xf=F.xf)
    F.bx(u - 0.6, u + 0.6, d - 0.6, d + 0.6, z0 - 0.4, z0 - 0.2, "utility_rust_heavy")
    for a, b, c, e in ((u - w / 2, u + w / 2, z0, z0 + 0.2), (u - w / 2, u + w / 2, top - 0.2, top),
                       (u - w / 2, u - w / 2 + 0.2, z0, top), (u + w / 2 - 0.2, u + w / 2, z0, top)):
        F.bx(a, b, d - 0.15, d + 0.15, c, e, "utility_rust_heavy")
    uu = u - w / 2 + 0.8
    while uu < u + w / 2 - 0.3:
        F.bx(uu - 0.03, uu + 0.03, d - 0.08, d + 0.08, z0, top, "utility_rust_heavy")
        uu += 0.8
    zz = z0 + 0.8
    while zz < top - 0.3:
        F.bx(u - w / 2, u + w / 2, d - 0.05, d + 0.05, zz - 0.03, zz + 0.03, "utility_rust_heavy")
        zz += 0.8
    for k in range(5):                                                       # torn trims / leftover panel strips
        a = u - w / 2 + F.rnd.uniform(0.2, w - 1.5)
        F.bx(a, a + F.rnd.uniform(0.6, 1.4), d + 0.16, d + 0.2, top - 0.35, top - 0.2, "plaster_stained_white")
    F.bx(u - w / 2, u + w / 2, d + 0.16, d + 0.2, z0, z0 + 0.15, "plaster_stained_white")
    F.bx(u - w / 2, u + w / 2, d + 0.2, d + 0.9, z0 - 0.12, z0, "metal_dark")       # catwalk + rail
    F.railing(u - w / 2, u + w / 2, z0, 0.9, d + 0.88, "utility_rust_heavy", 0.5)
    for k in range(4):                                                       # dead spot lamps
        a = u - w / 2 + (k + 0.5) * w / 4
        F.bx(a - 0.03, a + 0.03, d + 0.2, d + 1.3, z0 - 0.05, z0, "metal_dark")
        F.bx(a - 0.15, a + 0.15, d + 1.2, d + 1.45, z0 - 0.1, z0 + 0.12, "metal_dark")


def hip_roof(F, u0, u1, d0, d1, z, h, slot):
    """Hipped roof over the rectangle (u0..u1, d0..d1) at eave height z, ridge along the longer side."""
    w, dd = u1 - u0, d1 - d0
    if w >= dd:
        r = dd / 2
        a, b = (u0 + r, (d0 + d1) / 2, z + h), (u1 - r, (d0 + d1) / 2, z + h)
        F.quad((u0, d1, z), (u1, d1, z), b, a, (0, 1, 1), slot)
        F.quad((u1, d0, z), (u0, d0, z), a, b, (0, -1, 1), slot)
        tri(F, (u0, d0, z), (u0, d1, z), a, slot)
        tri(F, (u1, d1, z), (u1, d0, z), b, slot)
    else:
        r = w / 2
        a, b = ((u0 + u1) / 2, d0 + r, z + h), ((u0 + u1) / 2, d1 - r, z + h)
        F.quad((u1, d0, z), (u1, d1, z), b, a, (1, 0, 1), slot)
        F.quad((u0, d1, z), (u0, d0, z), a, b, (-1, 0, 1), slot)
        tri(F, (u0, d0, z), (u1, d0, z), a, slot)
        tri(F, (u1, d1, z), (u0, d1, z), b, slot)
    F.bx(u0, u1, d0, d1, z - 0.12, z, "wood_slats")                           # eave fascia / soffit


# ---------------------------------------------------------------------------------- 2026-10-07 Braga detail round 1
# User photos data/references/photos/braga/user_circlek_antara_corner_a/b.webp, user_tiramisusu_a/b.webp.

def path_sign(P, s, d, zc, w, h, slot):
    """Photo quad on a PathFac facade at arc length s (faces the street, viewer's right = -tangent)."""
    q, t, n = P.frame(s)
    photo_quad(P.g, (q[0] + n[0] * d, q[1] + n[1] * d, P.gz + zc), (-t[0], -t[1], 0.0), (0.0, 0.0, 1.0), w, h, P.S(slot))


def antara(P, s):
    """Gedung ANTARA / Circle K (Jl. Braga x Naripan): 1930s art-deco corner block on a quarter-round corner. Ground floor
    glazed shop bays between white piers (Circle K + KORNER), red canopy slab wrapping the corner, big CIRCLE K letters
    (added by the build) in front of a window band, ANTARA sign, recessed ribbon windows with white mullions in a grey
    frame, a band of small vents and the thin flat roof slab overhanging all round."""
    L, H = P.L, s.get("height", 10.6)
    gf = 3.5
    P.band(0.0, L, -s.get("depth", 9.0), -0.3, -0.5, H - 0.3, "plaster_white_aged", faces="ot")
    P.band(0.0, L, -0.3, 0.06, -0.4, 0.45, "plaster_grey")                                 # grey plinth
    piers = s.get("piers") or [k * L / max(1, int(L / 2.8)) for k in range(int(L / 2.8) + 1)]
    door_s = s.get("door_s", L * 0.55)
    for k, (a, b) in enumerate(zip(piers, piers[1:])):
        P.post(a, -0.35, 0.1, 0.5, 0.0, gf, "plaster_stained_white")
        if a < door_s < b:                                                                  # glass door, Circle K box over it
            P.band(a + 0.25, b - 0.25, -0.33, -0.31, 0.45, gf - 0.1, "shop_glass_lit", faces="o")
            P.band(door_s - 0.75, door_s + 0.75, -0.3, -0.27, 0.0, 2.35, "cafe_interior_dark", faces="o")
            P.band(door_s - 0.8, door_s + 0.8, -0.3, -0.22, 2.35, 2.45, "metal_dark")
            P.band(door_s - 0.9, door_s + 0.9, -0.3, 0.08, 2.55, 3.05, "barrier_paint_red")
            path_sign(P, door_s, 0.085, 2.8, 1.7, 0.42, "braga_ck_band")
        else:
            P.band(a + 0.25, b - 0.25, -0.33, -0.31, 0.45, gf - 0.1, "window_lit_warm" if P.lit(f"g{k}") else "shop_glass_lit", faces="o")
        P.band(a + 0.25, b - 0.25, -0.31, -0.26, gf - 0.65, gf - 0.58, "metal_dark")         # transom bar
    P.post(piers[-1], -0.35, 0.1, 0.5, 0.0, gf, "plaster_stained_white")
    ks = s.get("korner_s", 1.2)                                                             # KORNER round sign on a bracket
    P.post(ks, 0.1, 0.9, 0.05, 2.55, 2.6, "metal_dark")
    path_sign(P, ks, 0.95, 2.1, 0.9, 0.9, "braga_ck_korner")
    for k, (ps, slot) in enumerate(s.get("posters", [])):                                  # poster stands on the walk
        P.post(ps, 0.55, 0.62, 0.06, 0.0, 1.95, "metal_dark")
        path_sign(P, ps, 0.63, 1.1, 0.62, 1.55, slot)
    P.band(0.0, L, -0.3, 1.75, gf, gf + 0.3, "barrier_paint_red")                           # red canopy round the corner
    P.band(0.0, L, 1.66, 1.76, gf - 0.08, gf + 0.36, "barrier_paint_red")
    P.band(0.0, L, -0.3, -0.27, gf + 0.45, gf + 1.45, "window_glass", faces="o")           # window band behind the letters
    k = 0.6
    while k < L:
        P.post(k, -0.3, -0.2, 0.1, gf + 0.45, gf + 1.45, "plaster_white_aged")
        k += 1.4
    P.band(0.0, L, -0.3, 0.1, gf + 1.45, gf + 1.6, "plaster_white_aged")
    path_sign(P, s.get("antara_s", L * 0.5), 0.02, gf + 2.35, 3.6, 0.9, "antara_sign")
    P.band(0.0, L, -0.3, 0.3, gf + 3.0, gf + 3.15, "plaster_white_aged")                     # sill ledge
    P.band(0.0, L, -0.3, 0.14, gf + 3.15, gf + 3.3, "plaster_grey")                          # grey window frame
    P.band(0.0, L, -0.3, 0.14, gf + 4.75, gf + 4.9, "plaster_grey")
    P.band(0.0, L, -0.3, -0.26, gf + 3.3, gf + 4.75, "window_glass", faces="o")             # recessed ribbon windows
    k = 0.3
    while k < L:
        P.post(k, -0.3, -0.12, 0.16, gf + 3.3, gf + 4.75, "plaster_white_aged")
        k += 1.25
    P.band(0.0, L, -0.3, 0.06, gf + 4.9, H - 0.3, "plaster_white_aged", faces="o")
    k, n_ = 0.4, 0                                                                          # vent band (groups of 7)
    while k < L - 0.3:
        if n_ % 8 != 7:
            P.post(k, -0.29, 0.07, 0.3, gf + 5.35, gf + 5.62, "cafe_interior_dark")
            P.post(k, 0.06, 0.08, 0.3, gf + 5.47, gf + 5.5, "plaster_white_aged")
        k += 0.48
        n_ += 1
    P.band(0.0, L, -0.3, 1.95, H - 0.3, H, "plaster_white_aged")                             # thin roof slab, big overhang
    return H


def tiramisusu(F, s):
    """Tiramisusu by Chocomory (Jl. Braga): teal 3-storey front with black slat screens left / right, a projecting light
    box with bulbs in the middle, the big Tiramisusu banner over a deep entrance (steps up, layered yellow ceiling with
    bulbs, lit shop), round brand signs, a rusty fire-escape ladder, heritage lamp post with flower baskets, bench."""
    from braga_geo import cylinder
    L, H, dep = s["length"], s.get("height", 12.0), s.get("depth", 16.0)
    T = "paint_teal"
    e0, e1 = L * 0.26, L * 0.67                                                              # entrance bay (u 0 = viewer's right)
    F.bx(0.0, e0, -dep, -0.3, -0.6, H, T)                                                   # mass with an open entrance recess
    F.bx(e1, L, -dep, -0.3, -0.6, H, T)
    F.bx(e0, e1, -dep, -3.4, -0.6, H, T)
    F.bx(e0, e1, -3.4, -0.3, 3.6, H, T)
    F.bx(0.0, L, -dep, -0.3, H, H + 0.02, "roof_flat")
    F.bx(e0, e1, -3.4, 0.0, -0.6, 0.0, "plaster_grey")                                      # recess floor + stone side walls
    for uw in (e0, e1 - 0.12):
        F.bx(uw, uw + 0.12, -3.4, -0.3, 0.0, 3.6, "stone_blocks_light")
    for k in range(3):                                                                      # steps up into the shop
        F.bx(e0 + 0.6, e1 - 0.6, -1.0 - k * 0.35, -0.29 - (0 if k == 0 else k * 0.35 - 0.35), 0.0, 0.17 * (k + 1), "granite_dark")
    F.bx(e0 + 0.3, e1 - 0.3, -3.4, -3.35, 0.5, 3.0, "shop_glass_lit")
    F.bx(e0 + 1.2, e1 - 1.2, -3.36, -3.3, 0.5, 2.6, "products_shelf")
    for k in range(4):                                                                      # layered yellow ceiling + bulbs
        zz = 3.0 + k * 0.14
        F.bx(e0 + 0.1 + k * 0.12, e1 - 0.1 - k * 0.12, -3.0 + k * 0.6, 0.15, zz, zz + 0.1, "paint_yellow")
        u = e0 + 0.4 + k * 0.12
        while u < e1 - 0.4:
            F.bx(u - 0.03, u + 0.03, 0.1 - 0.05, 0.1, zz - 0.05, zz, "spbu_led_white")
            u += 0.35
    for uc in (0.25, e0 - 0.2, e1 + 0.2, L - 0.25):                                         # teal columns with capitals
        F.bx(uc - 0.25, uc + 0.25, -0.3, 0.25, 0.0, H, T)
        F.bx(uc - 0.32, uc + 0.32, -0.3, 0.32, 3.55, 3.75, T)
    F.bx(-0.05, L + 0.05, -0.3, 0.35, 3.6, 4.1, T)                                          # floor beam
    F.bx(-0.05, L + 0.05, -0.3, 0.4, H - 0.4, H, T)                                         # top cornice
    for (u0, u1) in ((0.5, e0 - 0.45), (e1 + 0.45, L - 0.5)):                               # black slat screens
        F.bx(u0, u1, -0.3, -0.2, 0.0 if u0 > L / 2 else 3.6, H - 0.4, "cafe_interior_dark")
        u = u0
        while u < u1:
            F.bx(u, u + 0.05, -0.2, -0.05, 0.0 if u0 > L / 2 else 3.6, H - 0.4, "metal_dark")
            u += 0.14
        for zz in (4.1, 7.6, 10.8):
            F.bx(u0, u1, -0.2, 0.05, zz, zz + 0.12, T)
    F.bx(e0 + 0.6, e1 - 0.6, -0.3, 1.2, 7.3, 9.9, T)                                         # projecting light box
    u = e0 + 0.9
    while u < e1 - 0.8:
        for zz in (7.6, 8.1, 8.6, 9.1, 9.6):
            F.bx(u - 0.05, u + 0.05, 1.2, 1.26, zz - 0.05, zz + 0.05, "spbu_led_white")
        u += 0.42
    F.bx(e0 + 0.2, e1 - 0.2, -0.3, 0.9, 6.95, 7.3, T)
    F.sign((e0 + e1) / 2, 5.4, (e1 - e0) + 1.6, 2.7, "tiramisusu_banner", d=0.5)             # big banner
    F.bx((e0 + e1) / 2 - (e1 - e0) / 2 - 0.85, (e0 + e1) / 2 + (e1 - e0) / 2 + 0.85, 0.35, 0.49, 4.0, 6.8, "metal_dark")
    F.bx(e0 + 0.5, e1 - 0.5, -0.3, 1.0, 3.75, 4.05, T)                                       # tab under the banner
    F.sign((e0 + e1) / 2, 10.9, 3.2, 1.4, "tiramisusu_round_snow", d=0.45)                   # roof sign
    F.bx((e0 + e1) / 2 - 1.7, (e0 + e1) / 2 + 1.7, 0.3, 0.44, 10.1, 11.7, T)
    sx_ = (e1 + L) / 2                                                                      # wide screen on the viewer's left
    F.sign(sx_, 2.3, 1.9, 1.9, "tiramisusu_round_snow", d=0.06)                              # round signs on the screens
    F.sign(sx_ - 0.3, 1.1, 1.6, 0.8, "tiramisusu_round_cold", d=0.06)
    F.sign(sx_, 5.6, 1.7, 1.7, "tiramisusu_cookie", d=0.06)
    F.sign(sx_ - 0.2, 8.9, 1.5, 1.5, "tiramisusu_cookie", d=0.06)
    F.bx(0.8, e0 - 0.9, -0.32, -0.28, 0.0, 2.4, "sign_green")                                # green side door
    for k in range(2):                                                                      # rusty fire-escape ladder
        uo = L - 0.2 - k * 0.5
        F.quad((uo, 0.35, 3.8), (uo - 0.06, 0.35, 3.8), (uo - 2.86, 0.35, H), (uo - 2.8, 0.35, H), (0, 1, 0), "utility_rust_heavy", both=True)
    for k in range(int((H - 3.8) / 0.32)):
        t_ = k / ((H - 3.8) / 0.32)
        uu = L - 0.68 - 2.8 * t_
        F.bx(uu, uu + 0.5, 0.33, 0.37, 3.8 + (H - 3.8) * t_, 3.8 + (H - 3.8) * t_ + 0.03, "utility_rust_heavy")
    lu = s.get("lamp_u", e1 + 0.9)                                                           # heritage lamp + flower baskets
    cylinder(F.g, lu, 1.6, 0.0, 4.4, 0.07, 10, F.S("metal_dark"), xf=F.xf)
    for sd in (-1, 1):
        F.bx(lu + sd * 0.05, lu + sd * 0.75, 1.57, 1.63, 3.7, 3.75, "metal_dark")
        F.bx(lu + sd * 0.75 - 0.15, lu + sd * 0.75 + 0.15, 1.45, 1.75, 3.2, 3.65, "lamp_glass")
        F.bx(lu + sd * 0.75 - 0.17, lu + sd * 0.75 + 0.17, 1.43, 1.77, 3.65, 3.72, "metal_dark")
        F.bx(lu + sd * 0.55 - 0.25, lu + sd * 0.55 + 0.25, 1.45, 1.75, 2.0, 2.2, "plaster_white_aged")   # flower basket
        F.shrubs.append((F.xf((lu + sd * 0.55, 1.6, 2.2)), 0.3))
    F.bx(L - 2.4, L - 0.8, 0.6, 1.0, 0.0, 0.42, "concrete_stained")                           # bench
    F.bx(L - 2.4, L - 0.8, 0.62, 0.98, 0.42, 0.48, "cafe_wood_top")
    return H


# ---------------------------------------------------------------------------------- 2026-10-07 Braga detail round 2
# User photos data/references/photos/braga/user_jumuso.webp, user_nongkopi_dimsum.webp, user_tahilalats.webp.

def heritage_lamp(F, u, d=None, flowers=True):
    """Braga street lamp at facade position u (Street View 2024): the build puts the real lamp model
    (asset_lamp_asia_afrika.build_lamp_braga) on the sidewalk 0.7 m behind the kerb, so lamps line up like the street."""
    F.street_req.append(("lamp", F.xf((u, 0.0, 0.0))[:2], F.N, {}))

def hollow_shell(F, L, dep, gf, H, wall, roof="roof_flat"):
    """Upper floors solid, ground floor open behind the facade (back + side walls + slab) so shop interiors show."""
    F.bx(0.0, L, -dep, -0.3, gf - 0.1, H, wall)
    F.bx(0.0, L, -dep, -0.3, H, H + 0.02, roof)
    F.bx(0.0, L, -dep, -dep + 0.3, -0.6, gf, wall)
    F.bx(0.0, 0.25, -dep, -0.3, -0.6, gf, wall)
    F.bx(L - 0.25, L, -dep, -0.3, -0.6, gf, wall)
    F.bx(0.0, L, -dep, -0.3, -0.6, 0.0, "concrete")


def arch_ring(F, uc, zc, r0, r1, d0, d1, slot, n=14, glass=None):
    """Semicircular arch frame in the facade plane (front face at d1, outer edge face), optional glass fan at d0."""
    def p(r, a):
        return (uc + r * math.cos(a), zc + r * math.sin(a))
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        (ua, za), (ub, zb), (uc2, zc2), (ud, zd) = p(r0, a0), p(r0, a1), p(r1, a1), p(r1, a0)
        F.quad((ua, d1, za), (ub, d1, zb), (uc2, d1, zc2), (ud, d1, zd), (0, 1, 0), slot)
        am = (a0 + a1) / 2
        F.quad((ud, d0, zd), (uc2, d0, zc2), (uc2, d1, zc2), (ud, d1, zd), (math.cos(am), 0, math.sin(am)), slot)
        F.quad((ua, d0, za), (ub, d0, zb), (ub, d1, zb), (ua, d1, za), (-math.cos(am), 0, -math.sin(am)), slot)
        if glass:
            tri(F, (uc, d0, zc), (ua, d0, za), (ub, d0, zb), glass)


def jumuso(F, s):
    """JUMUSO (Jl. Braga): mint art-deco shop front. Four mint piers, two big shop windows + glass door with the bright
    interior behind, deep floor ledge, three tall multi-pane windows above, JUMUSO letters (build) on the centre
    ledge, stepped mint cornice, round logo sign, heritage lamp with flowers, bench."""
    L, H, dep = s["length"], s.get("height", 11.0), s.get("depth", 16.0)
    M, gf = "paint_mint", 4.2
    c0, c1 = L * 0.37, L * 0.63
    hollow_shell(F, L, dep, gf, H, M)
    mart_interior(F, 0.5, L - 0.5, 10.0, gf - 0.3, brand="jumuso", door="left")
    for a, b in ((0.55, c0 - 0.35), (c1 + 0.35, L - 0.55)):                                 # shop windows
        F.window(a, b, 0.25, gf - 0.55, M, cols=2, rows=1, transom=[gf - 1.2], d=0.0, t=0.28, key=f"J{a:.0f}", sill=None,
                 glass="glass_clear", fw=0.09)
        F.bx(a, b, -0.3, 0.05, 0.0, 0.25, M)
    F.window(c0 + 0.05, c1 - 0.05, 0.05, 2.7, M, cols=2, rows=1, transom=[2.15], d=0.0, t=0.28, key="JD", sill=None, glass="glass_clear", fw=0.09)
    F.bx(c0 + 0.05, c1 - 0.05, -0.29, -0.27, 2.7, gf - 0.55, M)
    for uc in (0.25, c0 - 0.15, c1 + 0.15, L - 0.25):                                       # mint piers + capitals
        F.bx(uc - 0.3, uc + 0.3, -0.3, 0.28, 0.0, H - 1.0, M)
        F.bx(uc - 0.36, uc + 0.36, -0.3, 0.34, gf - 0.5, gf - 0.35, M)
    F.bx(-0.05, L + 0.05, -0.3, 0.5, gf - 0.35, gf + 0.2, M)                                 # floor ledge
    F.bx(c0 - 0.25, c1 + 0.25, -0.3, 0.95, gf + 0.2, gf + 0.75, M)                           # centre box (JUMUSO ledge)
    F.letters.append(("JUMUSO", F.xf((L / 2, 0.97, gf + 0.8)), F.N, 0.75, 0.12, "plaster_white_aged", "C:/Windows/Fonts/arialbd.ttf"))
    wz0, wz1 = gf + 0.55, H - 2.1
    for a, b in ((0.6, c0 - 0.5), (c0 + 0.1, c1 - 0.1), (c1 + 0.5, L - 0.6)):                # tall multi-pane windows
        F.window(a, b, wz0, wz1, "window_frame_white", cols=max(3, int((b - a) / 0.42)), rows=5, d=0.0, t=0.26,
                 key=f"JU{a:.0f}", sill=M, glass="window_glass", fw=0.05)
        F.bx(a - 0.15, b + 0.15, -0.3, 0.45, wz1, wz1 + 0.25, M)                             # hood
    F.bx(-0.1, L + 0.1, -0.3, 0.55, H - 1.6, H - 1.3, M)                                     # stepped cornice
    F.bx(-0.15, L + 0.15, -0.3, 0.75, H - 0.8, H - 0.5, M)
    F.bx(-0.05, L + 0.05, -0.3, 0.2, H - 0.5, H, M)
    F.bx(-0.05, L + 0.05, -0.3, 0.35, H - 1.3, H - 0.8, M)
    F.sign(L - 0.25, 3.3, 0.9, 0.9, "jumuso_round", d=0.3)                                    # round logo, viewer's left pier
    heritage_lamp(F, L * 0.6, 1.7)
    F.bx(1.0, 2.6, 0.6, 1.0, 0.0, 0.42, "metal_dark")                                        # bench (iron frame, wood seat)
    F.bx(1.0, 2.6, 0.62, 0.98, 0.42, 0.48, "cafe_wood_top")
    F.bx(1.0, 2.6, 0.95, 1.0, 0.48, 0.9, "cafe_wood_top")
    return H


def nongkopi(F, s):
    """Nongkopi Chawabee / Thai Chicken Rice & Dimsum (Jl. Braga 31-33): old weathered white 2-storey. Open dining room
    behind wooden slat screens, long magenta banner fascia, recessed dark ribbon window under a hood, exhaust fan box,
    AC units, pipes, stepped parapet on the right, menu easel, black planter, street tree, heritage lamp."""
    L, H, dep = s["length"], s.get("height", 8.2), s.get("depth", 16.0)
    W, gf = "plaster_stained_white", 3.4
    hollow_shell(F, L, dep, gf, H, W)
    back = 7.0
    F.bx(0.3, L - 0.3, -back, -back + 0.1, 0.0, gf - 0.3, "cafe_interior_wall")             # dining room
    F.bx(0.3, L - 0.3, -back, -0.3, -0.04, 0.0, "floor_tiles_cream")
    F.bx(0.3, L - 0.3, -back, -0.3, gf - 0.35, gf - 0.3, "plaster_white_aged")
    for k in range(int((L - 1.0) / 2.2)):
        uu = 1.0 + k * 2.2
        F.bx(uu - 0.4, uu + 0.4, -back / 2 - 0.05, -back / 2 + 0.05, gf - 0.42, gf - 0.36, "spbu_led_white")
        F.bx(uu - 0.5, uu + 0.5, -3.6, -2.8, 0.72, 0.76, "plaster_white_aged")              # table + stools
        F.bx(uu - 0.04, uu + 0.04, -3.24, -3.16, 0.0, 0.72, "metal_dark")
        for sd in (-1, 1):
            F.bx(uu - 0.15, uu + 0.15, -3.2 + sd * 0.7 - 0.15, -3.2 + sd * 0.7 + 0.15, 0.45, 0.5, "metal_dark")
    F.bx(L * 0.55, L - 0.6, -back + 0.2, -back + 0.9, 0.0, 1.05, "cafe_wood_top")           # kitchen counter
    F.bx(L * 0.55, L - 0.6, -back + 0.15, -back + 0.25, 1.4, 2.1, "products_shelf")
    for a, b in ((0.0, 0.8), (L * 0.5 - 0.35, L * 0.5 + 0.35), (L - 0.9, L)):                 # wooden slat screens / piers
        F.bx(a, b, -0.3, -0.05, 0.0, gf - 0.3, "wood_slats")
        u = a + 0.03
        while u < b:
            F.bx(u, u + 0.03, -0.05, 0.0, 0.0, gf - 0.3, "vendor_cart_wood")
            u += 0.09
    F.bx(-0.05, L + 0.05, -0.3, 0.25, gf - 0.35, gf + 0.85, "metal_box_grey")                 # banner box
    F.sign(L / 2, gf + 0.25, L + 0.05, 1.15, "nongkopi_banner", d=0.26)
    F.window(1.5, L - 2.9, gf + 1.3, gf + 2.6, "metal_dark", cols=4, d=0.0, t=0.25, key="NK", sill=W, glass="cafe_interior_dark")
    F.bx(1.2, L - 2.6, -0.3, 0.6, gf + 2.65, gf + 2.8, W)                                    # hood over the windows
    F.bx(0.8, 1.9, 0.0, 0.45, gf + 1.0, gf + 2.1, "metal_box_grey")                          # exhaust fan box
    from braga_geo import cylinder
    cylinder(F.g, 1.35, 0.47, 0, 0, 0.4, 16, F.S("cafe_interior_dark"),
             xf=lambda p: F.xf((p[0], 0.46, gf + 1.55 + (p[1] - 0.47))))
    F.ac_unit(L - 3.6, gf + 1.0, 0.0)
    F.ac_unit(L - 2.5, gf + 1.0, 0.0)
    F.pipe(0.5, 0.0, H, 0.12, "concrete_stained")
    F.bx(L - 2.4, L, -dep, -0.3, H, H + 1.7, W)                                              # stepped parapet right
    F.bx(-0.05, L - 2.4, -0.3, 0.2, H - 0.3, H, W)
    F.bx(L * 0.82 - 0.35, L * 0.82 + 0.35, 1.0, 1.05, 0.3, 1.25, "metal_dark")               # menu easel
    F.sign(L * 0.82, 0.85, 0.6, 0.85, "braga_spbu_poster_yellow", d=1.06)
    F.bx(L - 0.9, L - 0.1, 0.5, 1.3, 0.0, 0.8, "planter_black")
    F.shrubs.append((F.xf((L - 0.5, 0.9, 0.8)), 0.6))
    F.trees.append((F.xf((L * 0.38, 2.0, 0.0)), "shade_round", 6.5))
    heritage_lamp(F, L * 0.72, 1.9)
    return H + 1.7


def tahilalats(F, s):
    """Toko Tahilalats (Jl. Braga 37): beige clad 2-storey with a deep canopy slab on white round columns and a raised
    curved sign panel, glass shop with the white line mural, centre arched window flanked by windows and four silver
    columns above, raised arched parapet, soft-serve kiosk on the walk, heritage lamp."""
    from braga_geo import cylinder
    L, H, dep = s["length"], s.get("height", 9.6), s.get("depth", 16.0)
    B, gf = "stone_beige_clad", 3.6
    hollow_shell(F, L, dep, gf, H, B)
    back = 9.0                                                                              # shop / cafe inside
    F.bx(0.9, L - 0.9, -back, -back + 0.1, 0.0, gf - 0.2, "cafe_interior_wall")
    F.bx(0.9, L - 0.9, -back, -0.3, -0.04, 0.0, "floor_tiles_cream")
    F.bx(0.9, L - 0.9, -back, -0.3, gf - 0.25, gf - 0.2, "plaster_white_aged")
    for k in range(int((L - 2.0) / 2.0)):
        uu = 1.8 + k * 2.0
        F.bx(uu - 0.35, uu + 0.35, -back / 2 - 0.3, -back / 2 + 0.3, gf - 0.27, gf - 0.25, "spbu_led_white")
        F.bx(uu - 0.4, uu + 0.4, -4.4, -3.8, 0.72, 0.76, "cafe_wood_top")
    F.bx(L * 0.3, L * 0.7, -back + 0.2, -back + 0.9, 0.0, 1.05, "plaster_white_aged")         # counter + red menu band
    F.bx(L * 0.3, L * 0.7, -back + 0.15, -back + 0.2, 2.0, 2.4, "barrier_paint_red")
    for a, b in ((0.0, 0.9), (L - 0.9, L)):                                                  # clad end piers
        F.bx(a, b, -0.3, 0.45, 0.0, H, B)
    F.bx(0.9, L * 0.38, -0.32, -0.3, 0.2, gf - 0.3, "glass_clear")                           # left glass
    F.bx(L * 0.6, L - 0.9, -0.32, -0.3, 0.2, gf - 0.3, "glass_clear")                        # right glass + mural
    F.sign((L * 0.6 + L - 0.9) / 2, 1.6, L * 0.4 - 1.1, 2.6, "tahilalats_mural", d=-0.33)
    F.bx(L * 0.38, L * 0.6, -0.31, -0.29, 0.0, 2.6, "cafe_interior_dark")                    # door opening
    for uu in (0.9, L * 0.38, L * 0.6, L - 0.9):
        F.bx(uu - 0.05, uu + 0.05, -0.34, -0.26, 0.0, gf - 0.3, "metal_box_grey")
    F.bx(0.9, L - 0.9, -0.34, -0.26, gf - 0.35, gf - 0.25, "metal_box_grey")
    F.bx(0.3, L - 0.3, 0.0, 0.6, -0.3, 0.12, "granite_dark")                                 # front step
    F.bx(0.3, L - 0.3, -0.3, 1.7, gf, gf + 0.7, B)                                            # deep canopy slab
    k = 1.2
    while k < L - 1.0:
        F.bx(k - 0.15, k + 0.15, 0.8, 1.1, gf - 0.03, gf, "spbu_led_white")
        k += 1.6
    F.bx(L / 2 - 2.5, L / 2 + 2.5, 1.45, 1.8, gf + 0.05, gf + 1.0, B)                         # raised sign panel
    F.sign(L / 2, gf + 0.52, 3.6, 0.9, "tahilalats_sign", d=1.81)
    for uu in (0.6, L - 0.6):                                                                 # white round columns
        cylinder(F.g, uu, 1.3, 0.12, gf, 0.22, 14, F.S("plaster_white_aged"), xf=F.xf)
    z0w = gf + 1.0
    for a, b in ((L * 0.26, L * 0.37), (L * 0.63, L * 0.74)):                                 # side windows
        F.window(a, b, z0w, H - 1.6, "metal_dark", cols=2, rows=2, d=0.0, t=0.28, key=f"T{a:.0f}", sill=B, glass="window_glass")
    ac0, ac1 = L * 0.41, L * 0.59                                                            # centre arched window
    rr = (ac1 - ac0) / 2
    F.window(ac0, ac1, z0w, H - 1.6, "metal_dark", cols=3, rows=2, d=0.0, t=0.28, key="TA", sill=B, glass="window_glass")
    arch_ring(F, (ac0 + ac1) / 2, H - 1.6, rr - 0.05, rr + 0.25, -0.28, 0.25, B, glass="window_glass")
    for uu in (L * 0.235, L * 0.39, L * 0.61, L * 0.765):                                     # silver columns
        cylinder(F.g, uu, 0.25, gf + 0.75, H - 0.7, 0.16, 14, F.S("train_stainless"), xf=F.xf)
    F.bx(-0.05, L + 0.05, -0.3, 0.3, H - 0.6, H, B)                                           # parapet + arched crown
    F.bx(L * 0.4 - 0.3, L * 0.6 + 0.3, -0.3, 0.3, H, H + 0.6, B)
    arch_ring(F, L / 2, H + 0.6, rr * 0.7, rr * 0.7 + 0.35, -0.3, 0.3, B)
    F.bx(L - 2.3, L - 1.0, 0.5, 1.2, 0.0, 1.9, "plaster_white_aged")                          # soft-serve kiosk (viewer's left)
    F.sign(L - 1.65, 0.95, 1.2, 1.75, "tahilalats_kiosk", d=1.21)
    F.bx(L - 2.35, L - 0.95, 0.45, 1.25, 1.9, 2.0, "sign_blue")
    heritage_lamp(F, 0.5, 1.9)
    return H + 0.6


# ---------------------------------------------------------------------------------- 2026-10-07 Braga detail round 3
# User photos data/references/photos/braga/user_mardika, user_terima_kost, user_suis_butcher, user_blue_neon_shop,
# user_goldbricks. Facade frame: u 0 = viewer's right (north end on the west row), d > 0 = street.

def fold_doors(F, u0, u1, z0, z1, slot="vendor_cart_wood", leaves=None):
    """Folding wooden shop doors (panel leaves with a frame and two rails)."""
    n = leaves or max(2, int((u1 - u0) / 0.6))
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
        F.bx(a + 0.01, b - 0.01, -0.22, -0.16, z0, z1, slot)
        F.bx(a + 0.08, b - 0.08, -0.16, -0.14, z0 + 0.25, z1 - 0.25, "shutter_brown")
    for zz in (z0 + 0.9, z1 - 0.6):
        F.bx(u0, u1, -0.15, -0.13, zz, zz + 0.05, "metal_dark")


def mardika(F, s):
    """Foodcourt Mardika (Jl. Braga): low art-deco block. Black flat canopy across the front, orange wooden folding
    shutters with street paintings stacked in front, centre FOODCOURT mardika box over wooden doors, cream upper wall
    with raised MARDIKA FOOD COURT panel, stepped black / cream deco stripes at the north corner."""
    L, H, dep = s["length"], s.get("height", 8.0), s.get("depth", 16.0)
    C, gf = "paint_cream_deco", 3.4
    body(F, L, dep, H, C)
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.15, "plinth_black")
    c0, c1 = L * 0.38, L * 0.62
    F.skin(0.0, L, -0.3, gf, [(0.6, c0 - 0.2, 0.15, gf - 0.25), (c0 + 0.1, c1 - 0.1, 0.15, gf - 0.25), (c1 + 0.2, L - 0.4, 0.15, gf - 0.25)],
           "plaster_dark_grey")
    for a, b in ((0.6, c0 - 0.2), (c1 + 0.2, L - 0.4)):
        F.shutter(a, b, 0.15, gf - 0.25, "shutter_brown", rust=0.3)
    fold_doors(F, c0 + 0.1, c1 - 0.1, 0.15, gf - 0.85, leaves=4)
    F.bx(c0 - 0.1, c1 + 0.1, -0.3, 0.25, gf - 0.85, gf - 0.15, "plaster_white_aged")         # FOODCOURT mardika box
    F.sign((c0 + c1) / 2, gf - 0.5, c1 - c0, 0.65, "mardika_box", d=0.26)
    paintings(F, c1 + 0.3, L - 0.5, 3)                                                       # painting stacks (both sides)
    paintings(F, 0.7, c0 - 0.3, 3)
    F.bx(-0.1, L + 0.1, 0.0, 2.3, gf + 0.05, gf + 0.3, "crossing_paint_black")                # black flat canopy
    for uu in (0.4, L / 2, L - 0.4):
        F.bx(uu - 0.04, uu + 0.04, 0.0, 2.2, gf - 0.25, gf + 0.05, "metal_dark")              # brackets
    F.bx(L * 0.3, L * 0.85, -0.3, 0.12, gf + 1.3, gf + 2.9, C)                                # raised name panel
    F.sign(L * 0.575, gf + 2.1, L * 0.5, 1.2, "mardika_top", d=0.13)
    for k in range(5):                                                                       # stepped deco stripes (north end)
        zz = gf + 0.6 + k * 0.75
        F.bx(0.0, 1.4 - k * 0.15, -0.3, 0.2 + k * 0.03, zz, zz + 0.3, "crossing_paint_black" if k % 2 == 0 else C)
    F.bx(0.0, 0.9, -0.3, 0.3, gf + 0.3, H + 1.0, C)                                           # corner tower
    F.bx(-0.05, L + 0.05, -0.3, 0.25, H - 0.35, H, C)
    F.ac_unit(L * 0.9, gf + 1.5, 0.0)
    F.bx(L - 1.6, L - 0.2, 0.9, 1.4, 0.0, 0.42, "metal_dark")                                # bench
    F.bx(L - 1.6, L - 0.2, 0.92, 1.38, 0.42, 0.48, "cafe_wood_top")
    F.trees.append((F.xf((L * 0.62, 2.0, 0.0)), "shade_spreading", 7.5))
    return H + 1.0


def kost_row(F, s):
    """'Terima kost' 2-storey (Jl. Braga): weathered white rendered front with peeling paint, upper floor of brown
    wood-framed windows (one sash open) under a deep slab, a thin overhanging roof slab on top; deep open ground floor.
    part 'paint' = paintings shop + green TERIMA KOST sign, part 'food' = sate warung with a banner, tables, stools."""
    L, H, dep = s["length"], s.get("height", 8.6), s.get("depth", 16.0)
    W, gf = "plaster_stained_white", 3.6
    hollow_shell(F, L, dep, gf, H, W)
    back = 8.0
    F.bx(0.3, L - 0.3, -back, -back + 0.1, 0.0, gf - 0.3, "cafe_interior_wall")
    F.bx(0.3, L - 0.3, -back, -0.3, -0.04, 0.0, "floor_tiles_cream")
    F.bx(0.3, L - 0.3, -back, -0.3, gf - 0.35, gf - 0.3, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.12, "concrete")
    for uu in (0.15, L - 0.15):
        F.bx(uu - 0.2, uu + 0.2, -0.3, 0.15, 0.0, gf, W)
    if s.get("part") == "food":
        F.bx(0.5, L - 0.5, -back + 0.2, -back + 0.9, 0.0, 1.0, "cafe_wood_top")
        F.bx(0.5, L - 0.5, -0.3, 0.1, gf - 0.85, gf - 0.15, "metal_box_grey")
        F.sign(L / 2, gf - 0.5, L - 0.8, 0.68, "sate_banner", d=0.11)
        for k in range(2):
            uu = 1.4 + k * 2.4
            F.bx(uu - 0.6, uu + 0.6, -2.6, -1.8, 0.72, 0.76, "plaster_white_aged")
            F.bx(uu - 0.04, uu + 0.04, -2.24, -2.16, 0.0, 0.72, "metal_dark")
            for sd in (-1, 1):
                F.bx(uu + sd * 0.4 - 0.15, uu + sd * 0.4 + 0.15, -1.6, -1.3, 0.0, 0.45, "paint_orange")
        F.bx(L - 1.6, L - 0.6, 0.2, 0.8, 0.0, 0.55, "barrier_paint_red")                     # coolers
        F.bx(L - 1.6, L - 0.6, 0.2, 0.8, 0.55, 0.6, "plaster_white_aged")
        F.trees.append((F.xf((L * 0.45, 1.8, 0.0)), "shade_spreading", 7.0))
    else:
        F.bx(0.5, L - 0.5, -back + 0.15, -back + 0.25, 0.3, gf - 0.5, "braga_paintings")
        paintings(F, 0.3, L - 1.0, 3)
        F.railing(L * 0.35, L * 0.75, 0.0, 1.4, -0.4, "plaster_white_aged", 0.1)              # small folding gate
        F.bx(L - 0.4, L - 0.32, 0.0, 0.5, 1.6, 2.4, "metal_dark")
        F.side_sign(L - 0.3, 0.05, 0.75, 1.8, 2.3, "terima_kost", -1)
        F.side_sign(L - 0.34, 0.05, 0.75, 1.8, 2.3, "terima_kost", 1)
    F.bx(-0.05, L + 0.05, -0.3, 0.9, gf, gf + 0.3, W)                                        # floor slab, cantilevered
    wins = [(0.5 + k * (L - 0.6) / 2, 0.5 + (k + 1) * (L - 0.6) / 2 - 0.25, gf + 1.0, gf + 2.4) for k in range(2)]
    F.skin(0.0, L, gf + 0.3, H, wins, W)
    for i, (a, b, z0, z1) in enumerate(wins):
        F.window(a, b, z0, z1, "window_frame_dark_wood", cols=2, rows=1, transom=[z1 - 0.45], key=f"K{i}", sill=W, broken=0.15)
    for k in range(6):                                                                       # peeling paint patches
        u = F.rnd.uniform(0.3, L - 1.0)
        z = F.rnd.uniform(gf + 0.4, H - 1.2)
        F.bx(u, u + F.rnd.uniform(0.2, 0.6), 0.0, 0.005, z, z + F.rnd.uniform(0.1, 0.3), "concrete_stained")
    F.bx(-0.05, L + 0.05, -0.3, 1.0, H - 1.3, H - 1.1, W)                                    # deep upper slab
    F.bx(-0.05, L + 0.05, -0.3, 0.05, H - 1.1, H - 0.4, W)
    F.bx(-0.1, L + 0.1, -0.5, 0.6, H - 0.4, H - 0.2, "plaster_dark_grey")                    # thin roof slab
    F.railing(0.0, L, gf + 0.4, 0.02, 0.06, "cable_black", 20.0)                              # cable run
    F.bx(0.0, L, 0.05, 0.08, gf + 0.55, gf + 0.58, "cable_black")
    return H


def suis_butcher(F, s):
    """Suis Butcher (Jl. Braga 43) + Cupola coffee shop door: tall plain white wall with tangled cables, glazed front
    with green turf terrace and bistro chairs, SUIS (red) BUTCHER (white) letters over the glass, grey tiled pier with
    a meter box and number plate, narrow red Cupola doorway at the north end."""
    from braga_geo import cylinder
    L, H, dep = s["length"], s.get("height", 10.0), s.get("depth", 16.0)
    W, gf = "plaster_stained_white", 3.4
    hollow_shell(F, L, dep, gf, H, W)
    g0, g1 = 2.2, L - 0.3                                                                   # glazed part (south of the pier)
    back = 9.0
    F.bx(g0, g1, -back, -back + 0.1, 0.0, gf - 0.2, "cafe_interior_dark")
    F.bx(g0, g1, -back, -0.3, -0.04, 0.0, "floor_tiles_cream")
    F.bx(g0, g1, -back, -0.3, gf - 0.25, gf - 0.2, "plaster_white_aged")
    F.bx(g0, g1, -back + 0.15, -back + 0.25, 1.0, 2.4, "braga_paintings")
    F.bx(g0 + 0.1, g1 - 0.1, -0.32, -0.3, 0.0, gf - 0.45, "glass_clear")
    k = g0
    while k <= g1:
        F.bx(k - 0.03, k + 0.03, -0.34, -0.26, 0.0, gf - 0.45, "metal_dark")
        k += 1.6
    F.bx(g0, g1, -0.34, -0.26, gf - 0.5, gf - 0.4, "metal_dark")
    F.bx(g0, g1, -0.3, 1.7, -0.02, 0.03, "turf_green")                                       # turf terrace
    for k in range(3):                                                                       # bistro tables + chairs
        uu = g0 + 1.0 + k * 1.9
        cylinder(F.g, uu, 0.9, 0.0, 0.72, 0.03, 8, F.S("metal_dark"), xf=F.xf)
        cylinder(F.g, uu, 0.9, 0.72, 0.75, 0.32, 14, F.S("cafe_wood_top"), xf=F.xf)
        F.bx(uu + 0.45, uu + 0.85, 0.7, 1.1, 0.0, 0.45, "vendor_cart_wood")
        F.bx(uu + 0.45, uu + 0.85, 1.05, 1.1, 0.45, 0.95, "vendor_cart_wood")
    F.bx(g1 - 0.6, g1 - 0.2, 1.0, 1.05, 0.2, 1.2, "barrier_paint_red")                        # A-board
    F.letters.append(("SUIS", F.xf(((g0 + g1) / 2 + 2.2, 0.1, gf - 0.1)), F.N, 0.55, 0.1, "barrier_paint_red", "C:/Windows/Fonts/ariblk.ttf"))
    F.letters.append(("B U T C H E R", F.xf(((g0 + g1) / 2 - 0.9, 0.1, gf - 0.05)), F.N, 0.4, 0.08, "plaster_white_aged",
                      "C:/Windows/Fonts/georgiab.ttf"))
    F.bx(1.0, g0, -0.3, 0.15, 0.0, gf, "stone_blocks_light")                                # tiled pier
    F.bx(1.25, 1.85, 0.15, 0.4, 1.3, 2.1, "plaster_white_aged")                              # meter box
    F.bx(1.4, 1.75, 0.15, 0.17, 2.6, 2.9, "sign_blue")                                       # number 43
    F.bx(0.15, 0.95, -0.3, -0.25, 0.0, 2.6, "cafe_interior_dark")                             # Cupola doorway (red frame)
    for a, b, z0, z1 in ((0.05, 0.15, 0.0, 2.7), (0.95, 1.05, 0.0, 2.7), (0.05, 1.05, 2.6, 2.75)):
        F.bx(a, b, -0.3, 0.05, z0, z1, "barrier_paint_red")
    F.sign(0.55, 3.05, 0.9, 0.42, "cupola_sign", d=0.02)
    for k in range(5):                                                                       # sagging cable bundle
        z = gf + 2.2 + k * 0.12
        F.quad((0.0, 0.25, z + 0.5), (L / 2, 0.3, z), (L / 2, 0.32, z + 0.02), (0.0, 0.27, z + 0.52), (0, 1, 0), "cable_black", both=True)
        F.quad((L / 2, 0.3, z), (L, 0.25, z + 0.7), (L, 0.27, z + 0.72), (L / 2, 0.32, z + 0.02), (0, 1, 0), "cable_black", both=True)
    F.shrubs += [(F.xf((0.6, 0.3, H - 1.0)), 0.7), (F.xf((0.7, 0.3, H - 3.0)), 0.55)]      # creeper on the north edge
    F.bx(-0.05, L + 0.05, -0.3, 0.1, H - 0.25, H, W)
    return H


def neon_shop(F, s):
    """Colonial 2-storey with blue / orange neon outlines (Jl. Braga): pilasters and window frames traced in neon,
    two shop bays with sloped awnings (lit names), low iron balustrades, ornamented wooden upper windows."""
    L, H, dep = s["length"], s.get("height", 8.4), s.get("depth", 16.0)
    W, gf = "plaster_white_aged", 3.6

    def neon(u0, u1, z0, z1, d=0.12, col="neon_blue"):                                      # tube outline of a rectangle
        for a, b, c, e in ((u0, u1, z0, z0 + 0.04), (u0, u1, z1 - 0.04, z1), (u0, u0 + 0.04, z0, z1), (u1 - 0.04, u1, z0, z1)):
            F.bx(a, b, d, d + 0.04, c, e, col)
    hollow_shell(F, L, dep, gf, H, W)
    bays = [(0.35, L / 2 - 0.35, "neon_awning_b"), (L / 2 + 0.35, L - 0.35, "neon_awning_a")]
    for i, (a, b, aw) in enumerate(bays):
        F.bx(a, b, -6.0, -5.9, 0.0, gf - 0.3, "cafe_interior_wall")
        F.bx(a, b, -6.0, -0.3, -0.04, 0.0, "floor_tiles_cream")
        F.bx(a, b, -6.0, -0.3, gf - 0.35, gf - 0.3, "plaster_white_aged")
        F.bx(a + 0.3, b - 0.3, -5.9, -5.4, 0.0, 1.8, "products_shelf")
        F.window(a + 0.1, b - 0.1, 0.9, gf - 0.5, "window_frame_white", cols=2, rows=1, transom=[gf - 1.0], d=0.0, t=0.3, key=f"N{i}",
                 sill=None, glass="glass_clear")
        F.bx(a, b, -0.3, 0.05, 0.0, 0.9, W)
        F.railing(a + 0.1, b - 0.1, 0.0, 0.85, 0.12, "plaster_white_aged", 0.1)              # low ornamental balustrade
        awning(F, a - 0.1, b + 0.1, gf - 0.05, 1.0, 0.45, "metal_box_grey", valance=0.3)
        F.sign((a + b) / 2, gf - 0.65, b - a, 0.28, aw, d=1.01)
        neon(a, b, 0.0, gf - 0.1, col="neon_orange", d=0.08)
    for uu in (0.15, L / 2, L - 0.15):                                                        # pilasters with neon lines
        F.bx(uu - 0.2, uu + 0.2, -0.3, 0.12, 0.0, H - 0.2, W)
        neon(uu - 0.18, uu + 0.18, 0.2, H - 0.4)
    F.bx(-0.05, L + 0.05, -0.3, 0.25, gf, gf + 0.35, W)
    neon(0.0, L, gf, gf + 0.35, d=0.25)
    wins = []
    for i in range(2):                                                                       # ornamented upper windows
        a = 0.6 + i * L / 2
        b = a + L / 2 - 0.9
        wins.append((a, b, gf + 0.9, H - 1.3))
    F.skin(0.0, L, gf + 0.35, H, wins, W)
    for i, (a, b, z0, z1) in enumerate(wins):
        F.window(a, b, z0, z1, "window_frame_dark_wood", cols=3, rows=1, transom=[z1 - 0.5], key=f"NU{i}", sill=W, glass="cafe_interior_dark")
        for k in range(3):                                                                   # carved diamond panels
            uc = a + (b - a) * (k + 0.5) / 3
            tri(F, (uc, -0.2, z0 + 0.4), (uc - 0.15, -0.2, (z0 + z1) / 2 - 0.2), (uc + 0.15, -0.2, (z0 + z1) / 2 - 0.2), "gold")
            tri(F, (uc, -0.2, z1 - 0.9), (uc - 0.15, -0.2, (z0 + z1) / 2 - 0.2), (uc + 0.15, -0.2, (z0 + z1) / 2 - 0.2), "gold")
        neon(a - 0.1, b + 0.1, z0 - 0.1, z1 + 0.1)
    F.bx(-0.1, L + 0.1, -0.3, 0.3, H - 0.6, H - 0.3, W)                                     # cornice with orange neon
    neon(0.0, L, H - 0.6, H - 0.3, d=0.3, col="neon_orange")
    F.bx(-0.05, L + 0.05, -0.3, 0.1, H - 0.3, H, W)
    F.bx(L - 0.8, L - 0.2, 0.2, 0.5, 0.9, 1.7, "plaster_white_aged")                          # meter box
    return H


def goldbricks(F, s):
    """Gold Bricks Grey (N.V. Hellemans, Jl. Braga): white painted brick ground floor with three black GOLD BRICKS GREY
    awnings over wooden doors, heritage plaque, wall lamp, bench; concrete slab; upper white render with two deep grey
    frames full of vertical fins over wooden windows. South end: narrow red-brick Populair / ramen bar passage."""
    L, H, dep = s["length"], s.get("height", 9.4), s.get("depth", 16.0)
    W, gf = "plaster_white_aged", 3.8
    pw = s.get("popolaire_w", 3.0)
    Lg = L - pw                                                                             # Gold Bricks part u 0..Lg
    body(F, L, dep, H, W)
    F.skin(0.0, Lg, -0.3, gf, [(0.5, 1.9, 0.3, 2.6), (Lg * 0.45, Lg * 0.45 + 1.4, 0.3, 2.6), (Lg - 1.9, Lg - 0.5, 0.3, 2.6)], "brick_white_painted")
    for a, b in ((0.5, 1.9), (Lg * 0.45, Lg * 0.45 + 1.4), (Lg - 1.9, Lg - 0.5)):
        F.bx(a, b, -0.33, -0.31, 0.3, 2.6, "cafe_interior_dark")
        for k in range(2):                                                                  # wooden double doors
            c, e = a + (b - a) * k / 2, a + (b - a) * (k + 1) / 2
            F.bx(c + 0.02, e - 0.02, -0.25, -0.18, 0.3, 2.6, "shutter_brown")
            for zz in (0.5, 1.5):
                F.bx(c + 0.1, e - 0.1, -0.18, -0.16, zz, zz + 0.8, "vendor_cart_wood")
        F.quad((a - 0.15, 0.0, 3.2), (b + 0.15, 0.0, 3.2), (b + 0.15, 0.9, 2.85), (a - 0.15, 0.9, 2.85), (0, 0.4, 1), "cafe_fabric_black", both=True)
        F.bx(a - 0.15, b + 0.15, 0.88, 0.92, 2.55, 2.85, "cafe_fabric_black")
        F.sign((a + b) / 2, 2.7, b - a + 0.25, 0.28, "goldbricks_awning", d=0.93)
    F.bx(0.0, Lg, -0.3, 0.05, -0.6, 0.3, "concrete")                                         # step
    F.bx(-0.05, Lg, 0.05, 0.45, -0.6, 0.15, "concrete")
    F.bx(Lg * 0.62, Lg * 0.62 + 1.0, 0.0, 0.04, 1.3, 2.0, "heritage_plaque")
    F.sign(Lg * 0.62 + 0.5, 1.65, 0.96, 0.66, "heritage_plaque", d=0.05)
    F.bx(Lg * 0.62 - 0.4, Lg * 0.62 - 0.3, 0.0, 0.25, 2.2, 2.6, "metal_dark")                 # wall lamp
    F.bx(Lg * 0.62 - 0.45, Lg * 0.62 - 0.25, 0.2, 0.4, 1.95, 2.25, "lamp_glass")
    F.pipe(Lg - 0.15, 0.0, H, 0.1, "plaster_white_aged")
    F.bx(Lg * 0.45 - 1.6, Lg * 0.45 - 0.2, 0.6, 1.0, 0.0, 0.42, "metal_dark")                 # bench
    F.bx(Lg * 0.45 - 1.6, Lg * 0.45 - 0.2, 0.62, 0.98, 0.42, 0.48, "cafe_wood_top")
    F.bx(-0.05, Lg + 0.05, -0.3, 1.2, gf, gf + 0.3, W)                                        # concrete slab
    F.skin(0.0, Lg, gf + 0.3, H, [], W)
    for (a, b, nf) in ((0.8, Lg * 0.38, 5), (Lg * 0.52, Lg - 0.7, 4)):                         # fin frames
        F.bx(a, b, -0.3, 0.5, gf + 0.55, gf + 0.7, "plaster_grey")
        F.bx(a, b, -0.3, 0.5, H - 1.0, H - 0.85, "plaster_grey")
        F.bx(a, a + 0.15, -0.3, 0.5, gf + 0.55, H - 0.85, "plaster_grey")
        F.bx(b - 0.15, b, -0.3, 0.5, gf + 0.55, H - 0.85, "plaster_grey")
        F.window(a + 0.2, b - 0.2, gf + 0.9, H - 1.9, "window_frame_dark_wood", cols=nf - 1, rows=1, d=0.0, t=0.28, key=f"GB{a:.0f}",
                 sill=None)
        F.bx(a + 0.2, b - 0.2, -0.29, -0.27, H - 1.9, H - 1.05, "plaster_grey")
        for k in range(1, nf):
            uc = a + (b - a) * k / nf
            F.bx(uc - 0.06, uc + 0.06, -0.3, 0.48, gf + 0.7, H - 1.0, "plaster_grey")
    F.bx(-0.05, Lg + 0.05, -0.3, 0.15, H - 0.2, H, W)
    # Populair / ramen bar: red brick, black awning, deep passage, red standing signs
    F.bx(Lg, Lg + 0.4, -0.3, 0.05, 0.0, H - 1.0, "plinth_brick")                              # brick around the doorway
    F.bx(L - 0.4, L, -0.3, 0.05, 0.0, H - 1.0, "plinth_brick")
    F.bx(Lg + 0.4, L - 0.4, -0.3, 0.05, 2.6, H - 1.0, "plinth_brick")
    F.bx(Lg + 0.4, L - 0.4, -0.32, -0.28, 0.0, 2.5, "cafe_interior_dark")
    for a, b, z0, z1 in ((Lg + 0.3, Lg + 0.4, 0.0, 2.6), (L - 0.4, L - 0.3, 0.0, 2.6), (Lg + 0.3, L - 0.3, 2.5, 2.6)):
        F.bx(a, b, -0.3, 0.06, z0, z1, "paint_green_aged")
    F.quad((Lg + 0.1, 0.0, 3.4), (L - 0.1, 0.0, 3.4), (L - 0.1, 0.8, 3.0), (Lg + 0.1, 0.8, 3.0), (0, 0.4, 1), "cafe_fabric_black", both=True)
    F.sign((Lg + L) / 2, 3.15, pw - 0.3, 0.3, "popolaire_awning", d=0.82)
    F.bx(L - 1.1, L - 0.4, 0.6, 0.65, 0.0, 1.4, "metal_dark")
    F.sign(L - 0.75, 0.75, 0.62, 1.25, "ramen_bar_sign", d=0.66)
    F.bx(Lg - 0.1, Lg + 0.4, 0.0, 0.5, 3.6, 6.5, "plaster_white_aged")                        # tall blade sign on the pier
    F.side_sign(Lg + 0.15, 0.05, 0.45, 3.8, 6.3, "bs_sambal", 1)
    F.bx(Lg, L, -0.3, 0.3, H - 1.0, H - 0.6, W)
    return H


# ---------------------------------------------------------------------------------- 2026-10-07 Braga detail round 4
# Street View survey (data/references/photos/braga_south/README.md, round 4). u 0 = viewer's right.

def fin_block(F, s):
    """White 3-storey with full-height vertical fins over the upper floors (Jl. Braga west, y ~272-285). part 'sambal' =
    Sambal Pecel Braga warung with a big picture banner; part 'green' = grey corrugated gate + green round sign."""
    L, H, dep = s["length"], s.get("height", 11.0), s.get("depth", 16.0)
    W, gf = "plaster_white_aged", 3.6
    hollow_shell(F, L, dep, gf, H, W)
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.12, "concrete")
    if s.get("part") == "sambal":
        back = 6.0
        F.bx(0.3, L - 0.3, -back, -back + 0.1, 0.0, gf - 0.3, "cafe_interior_wall")
        F.bx(0.3, L - 0.3, -back, -0.3, -0.04, 0.0, "floor_tiles_cream")
        F.bx(0.3, L - 0.3, -back, -0.3, gf - 0.35, gf - 0.3, "plaster_white_aged")
        F.bx(0.6, L - 0.6, -1.6, -0.9, 0.0, 1.0, "plaster_white_aged")                   # glass food cabinet
        F.bx(0.6, L - 0.6, -1.6, -0.9, 1.0, 1.6, "glass_clear")
        F.bx(0.4, L - 0.4, 0.75, 0.94, gf - 0.2, gf + 1.6, "metal_box_grey")             # picture banner (in front of the fins)
        F.sign(L / 2, gf + 0.7, L - 0.8, 1.75, "sambal_banner", d=0.95)
        for uu in (0.25, L - 0.25):
            F.bx(uu - 0.2, uu + 0.2, -0.3, 0.1, 0.0, gf, "concrete_stained")
    else:
        F.shutter(0.4, L - 0.4, 0.12, gf - 0.3, "shutter_braga_grey", rust=0.5)
        F.bx(0.2, 0.3, 0.0, 0.7, 2.6, 2.65, "metal_dark")
        F.side_sign(0.25, 0.05, 0.85, 2.3, 3.1, "green_braga_round", -1)
        F.side_sign(0.29, 0.05, 0.85, 2.3, 3.1, "green_braga_round", 1)
    F.bx(-0.05, L + 0.05, -0.3, 0.9, gf, gf + 0.3, W)                                     # slab
    F.skin(0.0, L, gf + 0.3, H, [(0.2, L - 0.2, gf + 0.6, H - 0.8)], W)
    F.bx(0.2, L - 0.2, -0.32, -0.3, gf + 0.6, H - 0.8, "cafe_interior_dark")
    k = 0.2
    while k <= L - 0.15:                                                                 # vertical fins
        F.bx(k - 0.06, k + 0.06, -0.3, 0.55, gf + 0.6, H - 0.4, W)
        k += 0.85
    F.bx(-0.05, L + 0.05, -0.3, 0.6, H - 0.5, H, W)
    return H


def deco_tower(F, s):
    """White 3-storey art-deco block with a round corner tower at its north end (Jl. Braga west): white sheet gate on the
    ground floor, curved tower windows, horizontal bands, heritage lamp, bench, planter."""
    from braga_geo import cylinder
    L, H, dep = s["length"], s.get("height", 11.5), s.get("depth", 16.0)
    W, gf = "plaster_white_aged", 3.6
    body(F, L, dep, H, W)
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.12, "concrete")
    F.skin(0.0, L, -0.3, gf, [(0.6, L - 0.6, 0.12, gf - 0.5)], W)
    F.bx(0.6, L - 0.6, -0.2, -0.16, 0.12, gf - 0.5, "zinc_corrugated")                     # white sheet gate
    F.bx(0.6, L - 0.6, -0.16, -0.14, 0.12, gf - 0.5, "plaster_white_aged")
    tr, tc = 1.9, 2.0                                                                    # round tower (north end, u small)
    n = 16
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        p0 = (tc + tr * math.cos(a0), tr * math.sin(a0) * 0.6)
        p1 = (tc + tr * math.cos(a1), tr * math.sin(a1) * 0.6)
        F.quad((p0[0], p0[1], gf + 0.3), (p1[0], p1[1], gf + 0.3), (p1[0], p1[1], H + 0.8), (p0[0], p0[1], H + 0.8),
               (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0), W)
        for z0, z1 in ((gf + 1.0, gf + 2.6), (gf + 4.0, gf + 5.6)):                      # curved window bands
            if 2 <= k <= n - 3:
                F.quad((p0[0], p0[1] + 0.01, z0), (p1[0], p1[1] + 0.01, z0), (p1[0], p1[1] + 0.01, z1), (p0[0], p0[1] + 0.01, z1),
                       (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0), "window_glass")
        for zb in (gf + 0.9, gf + 2.7, gf + 3.9, gf + 5.7, H + 0.6):                     # white band lips
            F.quad((p0[0], p0[1], zb), (p1[0], p1[1], zb), (tc + (tr + 0.12) * math.cos(a1), (tr + 0.12) * math.sin(a1) * 0.6, zb),
                   (tc + (tr + 0.12) * math.cos(a0), (tr + 0.12) * math.sin(a0) * 0.6, zb), (0, 0, 1), W, both=True)
    for k in range(1, 5):                                                                # tower mullions
        a = math.pi * (0.15 + 0.7 * k / 5)
        uu, dd = tc + tr * math.cos(a), tr * math.sin(a) * 0.6
        F.bx(uu - 0.04, uu + 0.04, dd - 0.04, dd + 0.06, gf + 1.0, gf + 5.6, "plaster_white_aged")
    F.bx(tc - tr, tc + tr, -0.3, 0.1, H + 0.6, H + 0.8, W)
    wins = [(tc + tr + 0.6, L - 0.6, gf + 1.0, gf + 2.6), (tc + tr + 0.6, L - 0.6, gf + 4.0, gf + 5.6)]
    F.skin(tc + tr, L, gf + 0.3, H, wins, W)
    for i, (a, b, z0, z1) in enumerate(wins):
        F.window(a, b, z0, z1, "window_frame_white", cols=3, rows=2, key=f"DT{i}", sill=W)
    for zb in (gf + 0.3, gf + 3.4, H - 0.4):
        F.bx(-0.05, L + 0.05, -0.3, 0.2, zb, zb + 0.15, W)
    heritage_lamp(F, L * 0.55, 1.7)
    F.bx(L - 2.2, L - 0.8, 0.6, 1.0, 0.0, 0.42, "metal_dark")
    F.bx(L - 2.2, L - 0.8, 0.62, 0.98, 0.42, 0.48, "cafe_wood_top")
    F.bx(L - 0.6, L + 0.4, 0.8, 1.6, 0.0, 0.7, "concrete_stained")
    F.shrubs.append((F.xf((L - 0.1, 1.2, 0.7)), 0.55))
    return H + 0.8


def concurrent(F, s):
    """'Concurrent' building (Jl. Braga west): white 2-storey colonial with three shallow bay windows of many small
    panes, cornice on brackets, a glazed balustrade band over a rounded grey band, grey closed ground floor, red
    vertical blade sign on a bracket, planter, street tree."""
    L, H, dep = s["length"], s.get("height", 9.4), s.get("depth", 16.0)
    W, gf = "plaster_white_aged", 3.4
    body(F, L, dep, H, W)
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.15, "plaster_dark_grey")
    F.bx(0.0, L, -0.3, 0.02, 0.15, gf - 0.2, "plaster_dark_grey")                          # closed grey ground floor
    for k in range(4):
        u = 0.4 + k * (L - 0.8) / 3
        F.bx(u - 0.02, u + 0.02, 0.02, 0.04, 0.15, gf - 0.3, "metal_dark")
    n = 8                                                                                # rounded grey band
    for k in range(n):
        a0, a1 = math.pi * k / n - math.pi / 2, math.pi * (k + 1) / n - math.pi / 2
        F.quad((0.0, 0.35 * math.cos(a0), gf + 0.25 * math.sin(a0)), (L, 0.35 * math.cos(a0), gf + 0.25 * math.sin(a0)),
               (L, 0.35 * math.cos(a1), gf + 0.25 * math.sin(a1)), (0.0, 0.35 * math.cos(a1), gf + 0.25 * math.sin(a1)),
               (0, math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)), "plaster_dark_grey")
    F.bx(0.0, L, -0.3, 0.3, gf + 0.25, gf + 0.35, "plaster_white_aged")
    F.bx(0.0, L, 0.2, 0.22, gf + 0.35, gf + 1.3, "glass_clear")                            # glazed balustrade
    k = 0.0
    while k <= L:
        F.bx(k - 0.03, k + 0.03, 0.18, 0.24, gf + 0.35, gf + 1.3, "metal_dark")
        k += 1.2
    F.bx(0.0, L, 0.17, 0.25, gf + 1.27, gf + 1.32, "metal_dark")
    nb = 3
    bw = (L - 1.2) / nb
    F.skin(0.0, L, gf + 0.35, H, [], W)
    for i in range(nb):                                                                  # shallow bay windows
        a, b = 0.6 + i * bw + 0.3, 0.6 + (i + 1) * bw - 0.3
        F.bx(a - 0.1, b + 0.1, 0.0, 0.45, gf + 1.6, gf + 1.75, W)
        F.bx(a - 0.1, b + 0.1, 0.0, 0.45, gf + 3.4, gf + 3.55, W)
        F.bx(a, b, 0.4, 0.42, gf + 1.75, gf + 3.4, "window_glass")
        for c in range(1, 5):
            uu = a + (b - a) * c / 5
            F.bx(uu - 0.025, uu + 0.025, 0.42, 0.45, gf + 1.75, gf + 3.4, "window_frame_white")
        F.bx(a, b, 0.42, 0.45, gf + 2.95, gf + 3.0, "window_frame_white")
        for uu in (a - 0.05, b + 0.05):
            F.bx(uu - 0.05, uu + 0.05, 0.0, 0.45, gf + 1.75, gf + 3.4, W)
    F.bx(-0.1, L + 0.1, -0.3, 0.7, H - 0.6, H - 0.4, W)                                     # cornice on brackets
    k = 0.3
    while k < L:
        F.bx(k - 0.05, k + 0.05, 0.0, 0.6, H - 0.85, H - 0.6, W)
        k += 0.9
    F.bx(-0.05, L + 0.05, -0.3, 0.2, H - 0.4, H, W)
    bu = s.get("blade_u", L * 0.3)                                                        # red blade sign
    F.bx(bu - 0.04, bu + 0.04, 0.0, 1.6, gf + 3.6, gf + 3.66, "metal_dark")
    F.bx(bu - 0.06, bu + 0.06, 0.4, 1.4, gf + 0.6, gf + 3.6, "barrier_paint_red")
    F.side_sign(bu - 0.065, 0.4, 1.4, gf + 0.7, gf + 3.5, "concurrent_blade", -1)
    F.side_sign(bu + 0.065, 0.4, 1.4, gf + 0.7, gf + 3.5, "concurrent_blade", 1)
    F.bx(0.8, 2.0, 0.6, 1.3, 0.0, 0.5, "planter_black")
    F.shrubs.append((F.xf((1.4, 0.95, 0.5)), 0.6))
    F.trees.append((F.xf((L * 0.65, 1.8, 0.0)), "tall_slender", 6.0))
    return H


def ayam_corner(F, s):
    """Grey-white 3-storey art-deco corner by the side alley (Jl. Braga east): chamfered corner at u 0, red canopies
    round both faces, Ayam Geprek Pangeran sign box + mural, El Coklat shop, dark big glazing on the 2nd floor,
    small windows above, stepped parapet, AC units."""
    L, H, dep = s["length"], s.get("height", 11.5), s.get("depth", 14.0)
    W, gf = "plaster_grey", 3.5
    ch = 2.5                                                                              # chamfer
    hollow_shell(F, L, dep, gf, H, W)
    F.bx(-0.05, L + 0.05, -0.3, 0.05, -0.6, 0.12, "concrete")
    a0 = 0.6
    F.bx(L * 0.45 + 0.4, L - 0.5, -6.0, -5.9, 0.0, gf - 0.3, "cafe_interior_wall")            # El Coklat shop room
    F.bx(L * 0.45 + 0.6, L - 0.7, -5.9, -5.4, 0.0, 1.8, "products_shelf")
    F.bx(L * 0.45 + 0.4, L - 0.5, -6.0, -0.3, gf - 0.45, gf - 0.4, "plaster_white_aged")
    F.skin(0.0, L, -0.3, gf, [(a0, L * 0.45, 0.12, gf - 0.4), (L * 0.45 + 0.4, L - 0.5, 0.12, gf - 0.4)], W)
    F.bx(a0, L * 0.45, -2.6, -2.5, 0.0, gf - 0.3, "cafe_interior_wall")                      # Ayam Geprek (open)
    F.bx(a0, L * 0.45, -2.6, -0.3, gf - 0.45, gf - 0.4, "plaster_white_aged")
    F.bx(a0 + 0.3, L * 0.45 - 0.3, -1.4, -0.9, 0.0, 1.05, "barrier_paint_red")
    F.sign((a0 + L * 0.45) / 2, 0.55, L * 0.45 - a0 - 0.2, 1.0, "ayam_mural", d=-0.88)
    F.window(L * 0.45 + 0.4, L - 0.5, 0.12, gf - 0.4, "metal_dark", cols=3, rows=1, transom=[gf - 1.0], key="EC", sill=None,
             glass="shop_glass_lit")                                                     # El Coklat
    F.sign((L * 0.45 + L) / 2, gf - 0.15, 2.4, 0.6, "el_coklat", d=0.02)
    F.bx(-0.1, L * 0.5, 0.0, 0.6, gf + 0.05, gf + 1.05, "barrier_paint_red")                 # Ayam Geprek box sign
    F.sign(L * 0.25, gf + 0.55, L * 0.5 - 0.2, 0.95, "ayam_geprek_sign", d=0.61)
    awning(F, L * 0.5, L + 0.05, gf + 0.4, 1.2, 0.45, "awning_maroon")
    F.skin(0.0, L, gf + 1.05, H, [(0.8, L - 0.8, gf + 1.6, gf + 3.6)], W)
    F.window(0.8, L - 0.8, gf + 1.6, gf + 3.6, "metal_dark", cols=4, rows=2, key="AG", sill=W, glass="window_glass")
    for k in range(4):                                                                   # small top windows
        a = 1.0 + k * (L - 2.0) / 4
        F.window(a + 0.2, a + (L - 2.0) / 4 - 0.2, H - 2.6, H - 1.5, "metal_dark", cols=2, key=f"AT{k}", sill=W)
    F.bx(-0.1, L + 0.1, -0.3, 0.3, gf + 3.9, gf + 4.1, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.3, 0.2, H - 0.5, H, "plaster_white_aged")
    F.bx(L * 0.3, L * 0.7, -0.3, 0.1, H, H + 0.9, "plaster_white_aged")                     # stepped parapet
    F.ac_unit(L - 1.2, gf + 4.4, 0.0)
    # chamfered corner face toward the alley (u < 0): 45 deg wall with its own red canopy and a dark glass bay
    F.quad((0.0, 0.0, -0.6), (-ch * 0.7, -ch * 0.7, -0.6), (-ch * 0.7, -ch * 0.7, H), (0.0, 0.0, H), (-1, 1, 0), W)
    F.quad((-0.15, -0.15, gf + 1.6), (-ch * 0.7 + 0.15, -ch * 0.7 + 0.15, gf + 1.6), (-ch * 0.7 + 0.15, -ch * 0.7 + 0.15, gf + 3.6),
           (-0.15, -0.15, gf + 3.6), (-1, 1, 0), "window_glass")
    F.quad((0.0, 0.0, gf + 0.2), (-ch * 0.7, -ch * 0.7, gf + 0.2), (-ch * 0.7 - 0.8, -ch * 0.7 + 0.8, gf - 0.2), (-0.8, 0.8, gf - 0.2),
           (-1, 1, 1), "awning_maroon", both=True)
    F.bx(-ch * 0.7 - 0.3, -ch * 0.7, -dep, -ch * 0.7, -0.6, H, W)                            # alley side wall
    return H + 0.9


# ---------------------------------------------------------------------------------- 2026-10-08 Asia Afrika detail stage 1
# Starbucks / Circle K corner (Jl. Asia Afrika x Jl. Braga, opposite Savoy Homann; OSM w185228018). Moved here from the AA
# landmark spec so it gets real shop interiors and CSP lights. References: Street View pano lmI9h4GA7x-8S78YOSx7ng (2024)
# yaw 0 / 60 / -35, night photos (Google image search 2026-10-08): white walls, black granite plinth, Starbucks windows
# with dark louvred transoms, black wall lanterns between the bays, thin canopy on wrought-iron scroll brackets, Greek-key
# frieze, white-framed Circle K glass doors with steps and a red projecting box sign, red tile hip roofs + white chimneys.

def _cafe_interior(F, o0, o1, back, top):
    """Starbucks seating behind the glass: wood floor, warm walls, tables with chairs, pendant lamps, back counter."""
    z0 = 0.35
    F.bx(o0, o1, -back, -0.3, z0 - 0.04, z0, "cafe_wood_top")
    F.bx(o0, o1, -back, -back + 0.1, z0, top, "plaster_cream_aged")
    for uw in (o0 - 0.1, o1):
        F.bx(uw, uw + 0.1, -back, -0.3, z0, top, "plaster_cream_aged")
    F.bx(o0, o1, -back, -0.3, top - 0.05, top, "cafe_interior_dark")
    F.bx(o0 + 0.4, o1 - 0.4, -back + 0.1, -back + 0.8, z0, z0 + 1.0, "cafe_interior_dark")       # counter + menu boards
    F.bx(o0 + 0.35, o1 - 0.35, -back + 0.05, -back + 0.85, z0 + 1.0, z0 + 1.06, "cafe_wood_top")
    F.bx(o0 + 0.6, o1 - 0.6, -back + 0.1, -back + 0.12, z0 + 1.7, z0 + 2.3, "metal_dark")
    u = o0 + 1.0
    while u < o1 - 0.8:                                                       # two-seat tables near the glass
        for dc in (-1.3, -3.4):
            F.bx(u - 0.35, u + 0.35, dc - 0.35, dc + 0.35, z0 + 0.72, z0 + 0.76, "cafe_wood_top")
            F.bx(u - 0.03, u + 0.03, dc - 0.03, dc + 0.03, z0, z0 + 0.72, "metal_dark")
            for sd in (-1, 1):
                F.bx(u + sd * 0.55 - 0.2, u + sd * 0.55 + 0.2, dc - 0.2, dc + 0.2, z0 + 0.42, z0 + 0.47, "cafe_wood_top")
                F.bx(u + sd * 0.72 - 0.03, u + sd * 0.72 + 0.03, dc - 0.2, dc + 0.2, z0 + 0.47, z0 + 0.95, "cafe_wood_top")
                F.bx(u + sd * 0.55 - 0.02, u + sd * 0.55 + 0.02, dc - 0.02, dc + 0.02, z0, z0 + 0.42, "metal_dark")
            F.bx(u - 0.01, u + 0.01, dc - 0.01, dc + 0.01, top - 0.9, top, "cable_black")      # pendant lamp
            F.bx(u - 0.14, u + 0.14, dc - 0.14, dc + 0.14, top - 1.1, top - 0.9, "lantern_glass_warm")
        u += 2.4
    for fu in (0.25, 0.75):
        F.int_lights.append(F.xf((o0 + (o1 - o0) * fu, -back * 0.45, top - 0.5)))


def aa_corner_front(F, fr, T):
    """One street face of the corner building. fr['bays'] = [[kind, width], ...] laid out from u = 0; widths are scaled
    to fill fr['L']. T = wall top (cornice) above F.gz. Kinds: pier, sbux (window + louvres), sbux_door, ck_glass,
    ck_door, blank. fr['interiors'] = [[kind, u0, u1, back]]; fr['signs'] / fr['props'] / fr['shell'] optional."""
    L = fr["L"]
    zt = T - 1.95                                                             # top of the openings (under the canopy)
    tot = sum(w for _, w in fr["bays"])
    bays, u = [], 0.0
    for kind, w in fr["bays"]:
        w_ = w * L / tot
        bays.append((kind, u, u + w_))
        u += w_
    ops, op_of = [], {}
    for i, (kind, a, b) in enumerate(bays):
        if kind in ("sbux", "ck_glass"):
            op_of[i] = (a + 0.1, b - 0.1, 0.9 if kind == "sbux" else 0.55, zt)
        elif kind in ("sbux_door", "ck_door"):
            op_of[i] = (a + 0.15, b - 0.15, 0.35, zt)
        if i in op_of:
            ops.append(op_of[i])
    F.skin(0.0, L, 0.0, T - 1.2, ops, "plaster_white_aged")
    for i, (kind, a, b) in enumerate(bays):                                   # plinth (black granite) between the openings
        o = op_of.get(i)
        if o is None:
            F.bx(a, b, 0.0, 0.06, -0.3, 0.9, "granite_dark")
            continue
        F.bx(a, o[0], 0.0, 0.06, -0.3, 0.9, "granite_dark")
        F.bx(o[1], b, 0.0, 0.06, -0.3, 0.9, "granite_dark")
        if o[2] > 0.5:
            F.bx(o[0], o[1], 0.0, 0.06, -0.3, o[2], "granite_dark")
    for i, (kind, a, b) in enumerate(bays):
        if kind == "pier":
            F.bx(a + 0.05, b - 0.05, 0.0, 0.1, 0.9, T - 1.2, "plaster_white_aged")         # pilaster
            if b - a > 0.45 and fr.get("lanterns", True):                      # black wall lantern (warm glass)
                uc = (a + b) / 2
                F.bx(uc - 0.03, uc + 0.03, 0.1, 0.32, 2.75, 2.8, "metal_dark")
                F.bx(uc - 0.12, uc + 0.12, 0.2, 0.44, 2.4, 2.78, "metal_dark")
                F.bx(uc - 0.1, uc + 0.1, 0.22, 0.42, 2.44, 2.74, "lantern_glass_warm")
                F.bx(uc - 0.14, uc + 0.14, 0.18, 0.46, 2.78, 2.84, "metal_dark")
                F.int_lights.append(F.xf((uc, 0.7, 2.5)))
            F.uplight((a + b) / 2, 0.0, 1.2)                                  # facade wash (night photos)
            continue
        o = op_of.get(i)
        if o is None:
            continue
        u0, u1, z0, z1 = o
        if kind == "sbux":                                                    # dark frame, clear glass, louvred transom
            F.bx(u0, u1, -0.22, -0.2, z0, z1 - 0.9, "glass_clear")
            for a_, b_, c_, e_ in ((u0, u1, z0, z0 + 0.08), (u0, u1, z1 - 0.95, z1 - 0.88), (u0, u0 + 0.08, z0, z1),
                                   (u1 - 0.08, u1, z0, z1), ((u0 + u1) / 2 - 0.04, (u0 + u1) / 2 + 0.04, z0, z1 - 0.9)):
                F.bx(a_, b_, -0.24, -0.14, c_, e_, "metal_dark")
            zz = z1 - 0.86
            while zz < z1 - 0.06:                                             # louvre blades
                F.bx(u0 + 0.08, u1 - 0.08, -0.22, -0.16, zz, zz + 0.05, "cafe_interior_dark")
                zz += 0.09
            F.bx(u0 - 0.05, u1 + 0.05, -0.02, 0.08, z0 - 0.06, z0, "granite_dark")     # sill
        elif kind == "ck_glass":                                              # white frame shop window, posters behind
            F.bx(u0, u1, -0.22, -0.2, z0, z1, "glass_clear")
            for a_, b_, c_, e_ in ((u0, u1, z0, z0 + 0.09), (u0, u1, z1 - 0.09, z1), (u0, u0 + 0.09, z0, z1),
                                   (u1 - 0.09, u1, z0, z1), (u0, u1, z1 - 0.75, z1 - 0.68)):
                F.bx(a_, b_, -0.24, -0.14, c_, e_, "window_frame_white")
            for k_, slot in enumerate(fr.get("posters", ["braga_ck_poster_red", "braga_ck_poster_asik"])):
                pu = u0 + 0.6 + k_ * 1.1
                if pu < u1 - 0.5:
                    F.sign(pu, z0 + 1.0, 0.75, 1.05, slot, d=-0.26)
        elif kind in ("ck_door", "sbux_door"):                                # glass double door, transom, two steps
            frame = "window_frame_white" if kind == "ck_door" else "metal_dark"
            F.bx(u0, u1, -0.22, -0.2, z0, z1, "glass_clear")
            um = (u0 + u1) / 2
            for a_, b_, c_, e_ in ((u0, u1, z1 - 0.7, z1 - 0.62), (u0, u0 + 0.1, z0, z1), (u1 - 0.1, u1, z0, z1),
                                   (um - 0.05, um + 0.05, z0, z1 - 0.62), (u0, u1, z1 - 0.08, z1), (u0, u1, z0, z0 + 0.12)):
                F.bx(a_, b_, -0.24, -0.14, c_, e_, frame)
            for sd in (-1, 1):                                                # push bars
                F.bx(um + sd * 0.12 - 0.02, um + sd * 0.12 + 0.02, -0.12, -0.08, 0.95, 1.55, "train_stainless")
            F.bx(u0 - 0.2, u1 + 0.2, 0.0, 0.7, -0.3, 0.12, "granite_dark")                # steps
            F.bx(u0 - 0.2, u1 + 0.2, 0.0, 0.35, 0.12, 0.35, "granite_dark")
    # canopy on wrought-iron brackets, with downlights (warm pools on the pavement at night)
    zc = T - 1.85
    F.bx(0.0, L, 0.0, 1.05, zc, zc + 0.1, "metal_dark")
    F.bx(0.0, L, 1.0, 1.06, zc - 0.08, zc + 0.12, "metal_dark")
    for kind, a, b in bays:
        uc = (a + b) / 2
        if kind == "pier":
            tri(F, (uc, 0.05, zc - 0.9), (uc, 0.05, zc - 0.02), (uc, 0.95, zc - 0.02), "iron_fence")   # scroll bracket plate
            F.bx(uc - 0.015, uc + 0.015, 0.05, 0.95, zc - 0.05, zc - 0.02, "iron_fence")
        else:
            F.bx(uc - 0.09, uc + 0.09, 0.45, 0.63, zc - 0.03, zc, "lantern_glass_warm")
            F.int_lights.append(F.xf((uc, 0.6, zc - 0.25)))
    # frieze with Greek key, cornice, parapet
    F.bx(0.0, L, 0.0, 0.1, T - 1.2, T - 0.4, "plaster_white_aged")
    u = 0.0
    while u < L - 0.3:
        w_ = min(1.2, L - u)
        F.sign(u + w_ / 2, T - 0.8, w_, 0.4, "frieze_meander", d=0.105)
        u += 1.2
    F.bx(-0.05, L + 0.05, -0.3, 0.32, T - 0.4, T - 0.22, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.3, 0.2, T - 0.22, T + 0.45, "plaster_white_aged")
    F.bx(-0.05, L + 0.05, -0.3, 0.26, T + 0.45, T + 0.55, "plaster_white_aged")
    for kind, u0_, u1_, back in fr.get("interiors", []):
        if kind == "cafe":
            _cafe_interior(F, u0_, u1_, back, zt + 0.2)
        else:
            mart_interior(F, u0_, u1_, back, zt + 0.2, brand="circlek", door=fr.get("door", "right"))
    for sg in fr.get("signs", []):
        if sg.get("blade"):                                                   # projecting box sign, both faces
            u_, z_, w_, h_ = sg["u"], sg["z"], sg["w"], sg["h"]
            F.bx(u_ - 0.08, u_ + 0.08, 0.1, w_ + 0.1, z_ - h_ / 2, z_ + h_ / 2, sg.get("box", "sign_red"))
            F.side_sign(u_ - 0.085, 0.12, w_ + 0.08, z_ - h_ / 2 + 0.03, z_ + h_ / 2 - 0.03, sg["mat"], -1)
            F.side_sign(u_ + 0.085, 0.12, w_ + 0.08, z_ - h_ / 2 + 0.03, z_ + h_ / 2 - 0.03, sg["mat"], 1)
            F.uplight(u_, w_ / 2, z_ - h_ / 2)
        else:
            F.sign(sg["u"], sg["z"], sg["w"], sg["h"], sg["mat"], d=sg.get("d", 0.11))
    for prop in fr.get("props", []):
        if prop[0] == "aframe":                                               # black A-frame menu board
            uc = prop[1]
            F.bx(uc - 0.3, uc + 0.3, 0.9, 0.94, 0.0, 1.0, "metal_dark")
            F.bx(uc - 0.3, uc + 0.3, 1.2, 1.24, 0.0, 1.0, "metal_dark")
    shell = fr.get("shell")                                                   # back / end walls + attic + hip roof
    if shell:
        dep, rise = shell["depth"], shell.get("rise", 3.0)
        F.bx(0.0, L, -dep - 0.3, -dep, -0.3, T + 0.45, "plaster_white_aged")
        for ue in shell.get("ends", []):
            F.bx(ue - 0.15, ue + 0.15, -dep, 0.0, -0.3, T + 0.45, "plaster_white_aged")
        F.bx(0.0, L, -dep, -0.3, zt + 0.2, T - 0.2, "plaster_white_aged")              # attic over the shop ceilings
        hip_roof(F, -0.3, L + 0.3, -dep - 0.4, 0.35, T + 0.45, rise, "roof_tile_red")
        for (cu, cd) in shell.get("chimneys", []):
            F.bx(cu - 0.35, cu + 0.35, cd - 0.35, cd + 0.35, T + 0.45, T + rise + 0.6, "plaster_white_aged")
            F.bx(cu - 0.45, cu + 0.45, cd - 0.45, cd + 0.45, T + rise + 0.6, T + rise + 0.75, "plaster_white_aged")


# ---------------------------------------------------------------------------------- 2026-10-08 Asia Afrika detail stage 3
# South side of Jl. Asia Afrika between De Vries and the alun-alun (Street View 2024 panos LLrxs-tv9Isnm8ObW9g4dw,
# 253WAPTEMA5NC6hDLxXsmQ, 8PPBxjQO7wCgV_Szv3wHfg, UlHIj41NjURUQmiRwl20Yw, KSJHq3spB3EVNuAErbRJfw, yaw 150-230).

def ocbc_plaza(F, s):
    """OCBC NISP Bandung: glass office tower set far back behind a lawn with clipped hedge beds, a red monument wall
    sign by the pavement, a tall red OCBC pylon at the east corner, paved drive, benches and stone spheres."""
    L = s["length"]
    tu0, tu1, td0, td1, th = s["tower"]
    F.bx(0.0, L, td1 - 4.0, 0.0, -0.6, 0.02, "concrete")                                 # forecourt slab
    F.bx(1.5, L - 7.0, -4.5, -1.0, 0.02, 0.06, "ground_dirt_grass")                       # lawn by the street
    F.bx(1.5, L - 7.0, td0 + 3.0, -6.5, 0.02, 0.06, "ground_dirt_grass")                  # lawn in front of the lobby
    for (u0, u1, d0, d1) in ((1.5, L - 7.0, -6.5, -4.5), (L - 7.0, L - 1.0, td0 + 2.0, -1.0)):   # drive + footpath
        F.bx(u0, u1, d0, d1, 0.02, 0.05, "sidewalk_braga_striped")
    for (u0, u1, d) in ((1.8, L - 7.3, -1.3), (1.8, L - 7.3, -4.2), (1.8, L - 7.3, -6.8)):   # clipped hedges (3D shrubs)
        u = u0
        while u < u1:
            if not (d > -2.0 and abs(u - s.get("monument_u", L * 0.45)) < 3.2):   # keep the monument sign clear
                F.shrubs.append((F.xf((u, d, 0.4)), 0.55))
            u += 0.9
    for uc in (4.0, 9.0, 14.0):                                                          # benches facing the street
        F.bx(uc - 0.8, uc + 0.8, -2.9, -2.5, 0.42, 0.47, "cafe_wood_top")
        for su in (-0.7, 0.7):
            F.bx(uc + su - 0.04, uc + su + 0.04, -2.85, -2.55, 0.0, 0.42, "metal_dark")
    mu = s.get("monument_u", L * 0.45)                                                   # red monument wall sign
    F.bx(mu - 2.6, mu + 2.6, -3.9, -3.3, -0.6, 2.0, "barrier_paint_red")              # 2026-10-09: was hidden by the hedge
    F.sign(mu, 1.35, 2.97, 1.1, "ocbc_monument", d=-3.29)          # logo aspect 2.7
    F.uplight(mu, -3.3, 0.1)
    pu = s.get("pylon_u", L - 2.0)                                                       # tall pylon
    F.bx(pu - 0.55, pu + 0.55, -1.4, -0.6, -0.6, 6.8, "barrier_paint_red")            # 2026-10-09: base sank on the slope
    F.sign(pu, 5.0, 0.95, 3.1, "ocbc_pylon", d=-0.59)              # logo aspect 0.31
    F.bx(pu - 0.6, pu + 0.6, -1.45, -0.55, 6.8, 6.95, "metal_dark")
    F.uplight(pu, -0.6, 0.2)
    # tower: grey stone side cores, blue glass curtain wall front, lobby glass, crown with the logo box
    F.bx(tu0, tu1, td1, td0, 0.0, th, "glass_curtain_blue")
    F.bx(tu0 - 1.2, tu0, td1, td0 + 0.4, 0.0, th + 0.6, "concrete")
    F.bx(tu1, tu1 + 1.2, td1, td0 + 0.4, 0.0, th + 0.6, "concrete")
    for k in range(1, int(th / 3.6) + 1):                                                # floor bands
        F.bx(tu0, tu1, td0, td0 + 0.12, k * 3.6 - 0.25, k * 3.6, "metal_box_grey")
    F.bx(tu0 - 1.2, tu1 + 1.2, td1, td0 + 0.5, th, th + 0.4, "concrete")
    F.bx(tu0, tu1, td0, td0 + 2.0, 3.8, 4.1, "concrete")                                 # lobby canopy
    F.bx(tu0 + 2.0, tu1 - 2.0, td0 + 0.05, td0 + 0.1, 0.0, 3.6, "glass_clear")
    F.sign((tu0 + tu1) / 2, 4.6, 2.46, 0.96, "logo_ocbc_box", d=td0 + 0.13)
    for fu in (0.3, 0.7):
        F.int_lights.append(F.xf((tu0 + (tu1 - tu0) * fu, td0 + 1.2, 3.5)))
    F.trees.append((F.xf((0.8, -2.0, 0.0)), "shade_spreading", 9.0))
    return th + 0.6


def pendopo_wall(F, s):
    """Pendopo Kota Bandung street wall: grey roster (breeze-block) panels between square piers with caps, two
    orange-framed gates with dark grilles, trees behind (Street View 2024 UlHIj41NjURUQmiRwl20Yw / KSJHq3spB3EVNuAErbRJfw)."""
    L, H = s["length"], s.get("height", 3.0)
    gates = s.get("gates", [])
    piers = [0.0]
    u = 0.0
    while u < L - 0.5:
        u = min(L, u + s.get("panel_m", 6.0))
        piers.append(u)
    F.bx(0.0, L, -0.35, 0.0, -0.6, 0.35, "concrete_wall_rough")                         # footing
    for a, b in zip(piers, piers[1:]):
        g = next((q for q in gates if a <= q[0] <= b), None)
        segs = [(a + 0.25, b - 0.25)] if g is None else [(a + 0.25, g[0] - g[1] / 2 - 0.2), (g[0] + g[1] / 2 + 0.2, b - 0.25)]
        for s0, s1 in segs:
            if s1 - s0 < 0.3:
                continue
            F.bx(s0, s1, -0.3, -0.05, 0.35, H - 0.2, "concrete_wall_rough")
            nu = max(1, round((s1 - s0) / 0.75))                            # texture = 3 x 2 real blocks of 0.25 m:
            nz = max(1, round((H - 0.55) / 0.5))                            # whole tiles only (no squeezed part tiles)
            tw, th = (s1 - s0) / nu, (H - 0.55) / nz
            for iu in range(nu):
                for iz in range(nz):
                    F.sign(s0 + (iu + 0.5) * tw, 0.35 + (iz + 0.5) * th, tw, th, "roster_tile", d=-0.04)
        if g is not None:                                                                # orange gate frame + grille
            gu, gw = g
            for su in (-1, 1):
                F.bx(gu + su * gw / 2 - 0.12, gu + su * gw / 2 + 0.12, -0.35, 0.05, 0.0, H + 0.2, "paint_orange")
            F.bx(gu - gw / 2, gu + gw / 2, -0.35, 0.05, H, H + 0.2, "paint_orange")
            F.bx(gu - gw / 2 + 0.1, gu + gw / 2 - 0.1, -0.2, -0.18, 0.05, H - 0.05, "cafe_interior_dark")
            F.railing(gu - gw / 2 + 0.12, gu + gw / 2 - 0.12, 0.05, H - 0.15, -0.15, "metal_dark", 0.12)
    for p in piers:                                                                      # piers with caps
        F.bx(p - 0.25, p + 0.25, -0.4, 0.05, 0.0, H + 0.1, "concrete_wall_rough")
        F.bx(p - 0.32, p + 0.32, -0.47, 0.12, H + 0.1, H + 0.25, "concrete")
    for k, tu in enumerate(s.get("trees_u", [])):
        F.trees.append((F.xf((tu, -3.0, 0.0)), "shade_spreading" if k % 2 else "shade_round", 9.0))
    return H + 0.3


def wall_plaque(F, s):
    """Photo plaque fixed on an existing wall of the AA map: A = point on the wall, N = wall normal (AA stage 3)."""
    F.bx(-s["w"] / 2 - 0.02, s["w"] / 2 + 0.02, 0.0, 0.025, s["z"] - s["h"] / 2 - 0.02, s["z"] + s["h"] / 2 + 0.02, "metal_dark")
    F.sign(0.0, s["z"], s["w"], s["h"], s["mat"], d=0.03)
    return s["z"] + s["h"]


# ---------------------------------------------------------------------------------- 2026-10-08 AA loop (Sukarno / ABC / Braga)
# Street View 2024 survey: Jl. Dr. Ir. Sukarno (Cikapundung Timur) 19-w914mSQaXan8gfbJDHw, FSRhC49TMWYnyMu_N_A88A,
# dMetertFs9bm3xY9efkfoA, hfZZGDaXdY2ztlQHGgb6Rw; Jl. ABC G2bUKgYVOVLrH0LvCwDTuA, ZjW5pIe__OAvCrgNLBym4A;
# Jl. Braga r0pdqNfdu4c8LiZvYj3ehA, ev2wqM92Wi-tOs3tG1hGmg, E9fKRSo63IKTjk3iR3WUbg.

def fenced_villa(F, s):
    """Colonial villa behind a front yard: white iron fence + gate on the street line (or teal frame fence with black /
    white mosaic panels), two-storey white house with tall windows, black-white mosaic plinth, red tile hip roof."""
    L, H, sb, dep = s["length"], s.get("height", 7.6), s.get("setback", 4.0), s.get("house_depth", 12.0)
    fence = s.get("fence", "iron_white")
    gates = s.get("gates", [])
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.02, s.get("yard", "sidewalk_braga_striped"))          # yard pavement
    u = 0.0
    posts = [k * 2.4 for k in range(int(L / 2.4) + 1)] + [L]
    for p in posts:
        F.bx(p - 0.15, p + 0.15, -0.15, 0.15, -0.3, 1.5, "paint_teal" if fence == "teal" else "plaster_white_aged")
    for a, b in zip(posts, posts[1:]):
        g = next((q for q in gates if a - 0.1 <= q[0] <= b + 0.1), None)
        if g is not None:                                                           # gate: taller frame, bars only
            F.railing(a + 0.15, b - 0.15, 0.05, 1.6, 0.0, "iron_fence" if fence != "teal" else "metal_dark", 0.12)
            continue
        if fence == "teal":                                                         # mosaic panel + low bars
            F.bx(a + 0.15, b - 0.15, -0.1, 0.04, 0.0, 0.9, "cafe_interior_dark")
            F.sign((a + b) / 2, 0.45, b - a - 0.3, 0.9, "mosaic_bw", d=0.05)          # photo panel
            F.bx(a + 0.15, b - 0.15, -0.12, 0.08, 0.9, 1.0, "paint_teal")
            F.railing(a + 0.15, b - 0.15, 1.0, 0.5, 0.0, "metal_dark", 0.12)
        else:
            F.bx(a + 0.15, b - 0.15, -0.1, 0.1, 0.0, 0.45, "plaster_white_aged")
            F.railing(a + 0.15, b - 0.15, 0.45, 1.0, 0.0, "iron_fence", 0.12)
    for (tu, preset) in s.get("trees", []):                                         # trees in square planters
        F.bx(tu - 0.8, tu + 0.8, 0.4, 2.0, -0.2, 0.45, "concrete")
        F.trees.append((F.xf((tu, 1.2, 0.45)), preset, 7.0))
    for bu in s.get("benches", []):
        F.bx(bu - 0.8, bu + 0.8, 1.0, 1.4, 0.42, 0.47, "cafe_wood_top")
        for su in (-0.7, 0.7):
            F.bx(bu + su - 0.04, bu + su + 0.04, 1.05, 1.35, 0.0, 0.42, "metal_dark")
    h0, h1 = s.get("house_u", [1.0, L - 1.0])                                       # the house
    d0, d1 = -sb, -sb - dep
    gf = s.get("gf", 3.8)
    nw = max(1, int((h1 - h0) / 2.6))
    ops = []
    for k in range(nw):
        uc = h0 + (h1 - h0) * (k + 0.5) / nw
        ops += [(uc - 0.7, uc + 0.7, 0.9, gf - 0.5), (uc - 0.7, uc + 0.7, gf + 0.8, H - 0.9)]
    Fh = Fac(F.xf((h0, d0, 0.0))[:2], F.N, F.gz, g=F.g, slots=F.slots, name=F.name + "_house", lit_pct=F.lit_pct)
    Fh.int_lights = F.int_lights
    ops_h = [(a - h0, b - h0, c, d) for a, b, c, d in ops]
    Fh.bx(0.0, h1 - h0, -dep, -0.3, -0.5, H, "plaster_white_aged")
    Fh.skin(0.0, h1 - h0, 0.0, H, ops_h, "plaster_white_aged")
    for a, b, c, d in ops_h:
        Fh.window(a, b, c, d, "window_frame_white", cols=2, rows=2, key="V", fw=0.07, sill="plaster_white_aged")
    Fh.bx(-0.05, h1 - h0 + 0.05, 0.0, 0.06, -0.5, 0.75, "cafe_interior_dark")            # mosaic plinth (photo panels)
    npl = max(1, round((h1 - h0) / 0.7))
    for k in range(npl):
        Fh.sign((k + 0.5) * (h1 - h0) / npl, 0.37, (h1 - h0) / npl, 0.76, "mosaic_bw", d=0.065)
    Fh.bx(-0.1, h1 - h0 + 0.1, -0.2, 0.25, gf, gf + 0.18, "plaster_white_aged")           # floor band
    hip_roof(Fh, -0.6, h1 - h0 + 0.6, -dep - 0.6, 0.6, H, s.get("roof_rise", 3.2), "roof_tile_red")
    F.uplight((h0 + h1) / 2, -sb + 0.5, 1.0)
    return H + s.get("roof_rise", 3.2)


def streamline_corner(F, s):
    """1950s streamline block: white bands, a rounded corner of radius r at the lot start (corner='start') or end, black
    granite base, rolling shutters under a cantilevered slab, upper strip windows, LED screen on the street face."""
    import math
    L, H, r = s["length"], s.get("height", 8.0), s.get("radius", 3.0)
    gf = s.get("gf", 3.6)
    start = s.get("corner", "end") == "start"
    a0, a1 = (r, L) if start else (0.0, L - r)                                         # straight span
    cu = r if start else L - r                                                          # corner centre (u, d = -r)
    F.bx(a0, a1, -12.0, -0.3, -0.6, H, "plaster_white_aged")
    F.bx(min(cu, L - r) if not start else 0.0, r if start else L, -12.0, -r, -0.6, H, "plaster_white_aged")
    angs = [math.pi / 2 * k / 8 for k in range(9)]
    pts = [(cu - r * math.sin(t), -r + r * math.cos(t)) if start else (cu + r * math.sin(t), -r + r * math.cos(t)) for t in angs]
    for (ua, da), (ub, db) in zip(pts, pts[1:]):                                         # rounded corner as facets
        n = ((ua + ub) / 2 - cu, (da + db) / 2 + r, 0)
        for z0, z1, slot in ((-0.6, 0.9, "granite_dark"), (0.9, gf, "shutter_braga_grey"), (gf, gf + 0.25, "plaster_white_aged"),
                             (gf + 0.25, H - 1.0, "window_glass"), (H - 1.0, H, "plaster_white_aged")):
            F.quad((ua, da, z0), (ub, db, z0), (ub, db, z1), (ua, da, z1), n, slot, both=True)
    F.bx(a0, a1, 0.0, 0.08, -0.6, 0.9, "granite_dark")
    nb = max(1, int((a1 - a0) / 3.2))
    for k in range(nb):
        F.shutter(a0 + k * (a1 - a0) / nb + 0.2, a0 + (k + 1) * (a1 - a0) / nb - 0.2, 0.9, gf - 0.1, "shutter_braga_grey", d=0.05, rust=0.2)
    F.bx(a0, a1, 0.0, 1.4, gf, gf + 0.25, "plaster_white_aged")                          # cantilevered slab
    F.bx(a0, a1, -0.3, -0.25, gf + 0.25, H - 1.0, "window_glass")
    for k in range(int((a1 - a0) / 1.2) + 1):
        F.bx(a0 + k * 1.2 - 0.04, a0 + k * 1.2 + 0.04, -0.25, -0.18, gf + 0.25, H - 1.0, "metal_dark")
    F.bx(a0, a1, -0.3, 0.05, H - 1.0, H, "plaster_white_aged")
    if s.get("screen"):                                                                  # LED screen on the street face
        su, sz, sw, sh = s["screen"]
        F.bx(su - sw / 2 - 0.1, su + sw / 2 + 0.1, 0.08, 0.35, sz - sh / 2 - 0.1, sz + sh / 2 + 0.1, "metal_dark")
        F.sign(su, sz, sw, sh, "braga_mld_screen2", d=0.36)
    shop_letters(F, s)
    return H


def majestic(F, s):
    """Gedung De Majestic (1925, C.P.W. Schoemaker, Art Deco cinema, now 'Bandung Story'), rebuilt from the frontal
    Commons photo 'Bandung - Majestic Cinema (2025) - img 01.jpg' (data/references/photos/braga_hd/majestic/, measured
    at ~100 px per metre on the facade plane, people / benches as scale) + img 02-06 for depth and the drum.
    User 2026-10-15: 'bangunan Braga harus semirip mungkin, siang dan malam'.
    Parts: cream two-storey wings with flat overhanging roof slab, central round drum tower with a flat front panel
    (Kala relief, piano-key sign, 'BANDUNG STORY' letters on the cap), stadium-plan marquee canopy with grey bands and
    'DE MAJESTIC' gold letters, recessed round lobby behind dark-grey pillars with carved capitals, scissor grille
    gates, wall sconces, soffit lamps, scalloped dark-green awnings; annex with white lattice gates on the north side."""
    import math
    uc = (s["entrance_u"][0] + s["entrance_u"][1]) / 2                 # facade centre (photo x 960)
    dep = s.get("depth", 28.0)
    PX = lambda x: uc + (960.0 - x) / 100.0                             # photo x -> u (viewer's right = -u)
    PZ = lambda y: (1205.0 - y) / 100.0                                 # photo y -> z (sidewalk at y 1205)
    cream, grey, green = "plaster_cream_aged", "plaster_dark_grey", "awning_majestic_green"

    def poly(pts, slot, both=True):
        v = [F.xf(p) for p in pts]
        add(F.g, v, [tuple(range(len(v)))], F.S(slot))
        if both:
            add(F.g, v[::-1], [tuple(range(len(v)))], F.S(slot))

    def arc(cu, cd, r, a0, a1, z0, z1, slot, n=24, top=False, inward=False):
        """Cylinder wall piece around (cu, cd), angles in degrees (90 = straight to the street)."""
        pts = [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cd + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
               for k in range(n + 1)]
        for (ua, da), (ub, db) in zip(pts, pts[1:]):
            mu, md = (ua + ub) / 2 - cu, (da + db) / 2 - cd
            F.quad((ua, da, z0), (ub, db, z0), (ub, db, z1), (ua, da, z1), (-mu, -md, 0) if inward else (mu, md, 0), slot)
        if top:
            poly([(p[0], p[1], z1) for p in pts] + [(cu, cd, z1)], slot, both=True)
        return pts

    def awning(o, t, n, w, z_top, proj, drop, slot=green):
        """Scalloped fabric awning: origin o (u, d) on the wall, t = unit along the wall, n = unit out of the wall."""
        P = lambda a, b, z: (o[0] + t[0] * a + n[0] * b, o[1] + t[1] * a + n[1] * b, z)
        z_bot = z_top - drop
        F.quad(P(-w / 2, 0, z_top), P(w / 2, 0, z_top), P(w / 2, proj, z_bot), P(-w / 2, proj, z_bot), (n[0], n[1], 1.0),
               slot, both=True)
        for sgn in (-1, 1):                                             # side cheeks
            poly([P(sgn * w / 2, 0, z_top), P(sgn * w / 2, proj, z_bot), P(sgn * w / 2, proj, z_bot - 0.18),
                  P(sgn * w / 2, 0, z_top - 0.25)], slot)
        k_n = max(4, int(w / 0.3))                                      # scalloped valance
        val = [P(-w / 2, proj, z_bot)]
        for k in range(k_n):
            a0, a1 = -w / 2 + w * k / k_n, -w / 2 + w * (k + 1) / k_n
            for j in range(1, 6):
                a = a0 + (a1 - a0) * j / 5
                val.append(P(a, proj, z_bot - 0.14 - 0.06 * math.sin(math.pi * j / 5)))
        val.append(P(w / 2, proj, z_bot))
        poly(val, slot)
        for k in range(1, 4):                                           # frame ribs under the fabric
            a = -w / 2 + w * k / 4
            F.quad(P(a - 0.01, 0.02, z_top - 0.02), P(a + 0.01, 0.02, z_top - 0.02), P(a + 0.01, proj - 0.02, z_bot - 0.03),
                   P(a - 0.01, proj - 0.02, z_bot - 0.03), (0, 0, -1), "metal_dark", both=True)

    # ---- main masses: wings (two storeys, flat roof), body behind, left stone wall, right annex
    u_w0, u_w1 = PX(1655), PX(265)                                      # wing wall ends (u_w0 < u_w1)
    z_slab, z_par = PZ(555), PZ(462)
    F.bx(u_w0, u_w1, -dep, -0.3, -0.6, z_par, cream)                    # body (walls set back 0.3 behind the skin)
    F.bx(u_w0, u_w1, -dep, -0.3, z_par, z_par + 0.02, "roof_flat")
    # ---- ground floor wings: dark plinth, windows, awnings
    for xa, xb, wz in ((380, 520, PZ(975)), (1420, 1535, PZ(1010))):
        ua, ub = PX(xb), PX(xa)
        F.window(ua, ub, PZ(1120), wz, "metal_dark", cols=2, rows=2, key="MGF", fw=0.07, sill="stone_trim",
                 glass="window_glass")
        awning((ua - 0.4 + (ub - ua + 0.8) / 2, 0.0), (1, 0), (0, 1), ub - ua + 0.8 + 0.2, PZ(912), 0.95, 0.55)
    ops = [(PX(520), PX(380), PZ(1120), PZ(975)), (PX(1535), PX(1420), PZ(1120), PZ(1010)),
           (PX(1330), PX(585), -0.6, PZ(870))]                          # + the lobby / canopy opening
    # ---- upper floor wings: leaded windows + awnings
    for xa, xb in ((385, 497), (1417, 1532)):
        ua, ub = PX(xb), PX(xa)
        F.window(ua, ub, PZ(722), PZ(630), "metal_dark", cols=3, rows=3, key="MUF", fw=0.05, sill="stone_trim",
                 glass="window_stained_dark", lit=True)
        awning(((ua + ub) / 2, 0.0), (1, 0), (0, 1), ub - ua + 1.3, PZ(585), 0.85, 0.5)
        ops.append((ua, ub, PZ(722), PZ(630)))
    F.skin(u_w0, u_w1, -0.6, z_slab, ops, cream)
    F.bx(u_w0, u_w1, 0.0, 0.08, -0.6, PZ(1155), grey)                  # dark plinth band
    F.bx(u_w0 - 0.05, u_w1 + 0.05, -0.3, 0.12, PZ(880), PZ(865), grey)  # dark string course at the canopy line
    # wing roof slab (wide flat overhang, dark edge line) + parapet behind
    F.bx(PX(1755), PX(175), -0.6, 0.85, z_slab - 0.05, z_slab + 0.22, cream)
    F.bx(PX(1755), PX(175), 0.85, 0.87, z_slab - 0.05, z_slab + 0.22, grey)
    F.bx(PX(1755), PX(175), -0.4, 0.86, z_slab - 0.11, z_slab - 0.05, grey)
    F.bx(PX(1665), PX(262), -0.5, -0.3, z_slab + 0.22, z_par, cream)
    F.bx(PX(1670), PX(257), -0.55, -0.2, z_par - 0.08, z_par, "stone_trim")
    # ---- central drum tower (round, front panel), cap with dark edge, 'BANDUNG STORY'
    R, dc = 3.6, -2.4                                                   # drum radius, centre (front at d = +1.2)
    z_cn = PZ(870) + 1.25                                               # drum rises from the canopy top
    arc(uc, dc, R, -5, 185, PZ(745), PZ(270), cream, n=36)                     # drum stands on the canopy top
    for zb in (PZ(450), PZ(300)):                                       # horizontal grooves on the drum
        arc(uc, dc, R + 0.025, 10, 170, zb, zb + 0.06, "stone_trim", n=30)
    arc(uc, dc, R + 0.6, -5, 185, PZ(270), PZ(200), cream, n=40, top=True)          # cap slab
    arc(uc, dc, R + 0.62, -5, 185, PZ(205), PZ(190), grey, n=40)                    # dark edge
    poly([(uc + (R + 0.6) * math.cos(math.radians(a)), dc + (R + 0.6) * math.sin(math.radians(a)), PZ(270))
          for a in range(-5, 186, 5)], cream)                                       # cap soffit
    arc(uc, dc, R - 0.3, -5, 185, PZ(200), PZ(188), cream, n=30, top=True)
    # front panel (flat, stepped pilaster edges, fluted strips), Kala relief, small carved tiles
    pu0, pu1, pd = PX(1170), PX(735), 1.45
    F.bx(pu0, pu1, dc + 1.0, pd, z_cn - 0.3, PZ(178), cream)
    for a, b in ((PX(1170), PX(1115)), (PX(790), PX(735))):
        F.bx(a, b, pd, pd + 0.08, z_cn - 0.3, PZ(290), cream)
    for x in (820, 845, 1075, 1100):
        F.bx(PX(x) - 0.03, PX(x) + 0.03, pd, pd + 0.035, z_cn - 0.3, PZ(440), cream)
    for k in range(5):                                                  # horizontal ribs beside the relief
        z = PZ(430) + k * 0.16
        for a, b in ((PX(1105), PX(1075)), (PX(845), PX(815))):
            F.bx(a, b, pd, pd + 0.05, z, z + 0.06, cream)
    F.sign(uc, (PZ(440) + PZ(275)) / 2, 2.62, PZ(275) - PZ(440) + 0.05, "majestic_kala_relief", d=pd + 0.02)
    for x in (855, 1035):
        F.sign(PX(x), PZ(492), 0.28, 0.4, "majestic_ornament_tile", d=pd + 0.02)
    # 'BANDUNG STORY' gold letters on stalks along the cap front, small spots at both ends
    for k in range(12):
        x = 740 + k * 38
        F.bx(PX(x) - 0.012, PX(x) + 0.012, R + dc + 0.35, R + dc + 0.37, PZ(188), PZ(160), "metal_dark")
    F.letters.append(("BANDUNG  STORY", F.xf((uc, R + dc + 0.4, PZ(160))), F.N, 0.24, 0.04, "gold",
                      "C:/Windows/Fonts/georgia.ttf"))
    for x in (705, 1190):
        F.bx(PX(x) - 0.05, PX(x) + 0.05, R + dc + 0.3, R + dc + 0.45, PZ(185), PZ(160), "metal_dark")
    F.bx(uc - 0.02, uc + 0.02, dc + 1.5, dc + 1.54, PZ(178), PZ(95), "metal_dark")   # antenna
    # drum flank windows (tall, narrow) + big curved awnings over them
    for sgn in (1, -1):
        a_deg = 90 + sgn * 40                                           # flank direction on the drum
        ca, sa = math.cos(math.radians(a_deg)), math.sin(math.radians(a_deg))
        o = (uc + (R + 0.02) * ca, dc + (R + 0.02) * sa)
        t = (-sa, ca)
        for off in (-0.55, 0.55):                                      # two narrow windows per flank
            P = lambda a, z, e=0.0: (o[0] + t[0] * (off + a) + ca * e, o[1] + t[1] * (off + a) + sa * e, z)
            F.quad(P(-0.2, PZ(680), 0.01), P(0.2, PZ(680), 0.01), P(0.2, PZ(545), 0.01), P(-0.2, PZ(545), 0.01),
                   (ca, sa, 0), "window_stained_dark")
            for (a, b, z0_, z1_) in ((-0.25, -0.2, PZ(680), PZ(545)), (0.2, 0.25, PZ(680), PZ(545)),
                                     (-0.25, 0.25, PZ(545) - 0.05, PZ(545)), (-0.25, 0.25, PZ(680), PZ(680) + 0.06)):
                F.quad(P(a, z0_, 0.03), P(b, z0_, 0.03), P(b, z1_, 0.03), P(a, z1_, 0.03), (ca, sa, 0), "window_frame_dark_wood")
        awning(o, t, (ca, sa), 2.3, PZ(392), 1.25, 0.95)
    # ---- piano-key sign on its black iron frame (keys measured on img 02, ~223 px/m)
    keys = [1.0, 0.96, 0.81, 1.05, 1.18, 1.37, 1.37, 1.18, 1.07, 0.83, 0.99, 1.07]
    kz, kd = PZ(612), pd + 0.35
    ku0, ku1 = PX(1062), PX(818)
    kw = (ku1 - ku0) / len(keys)
    F.bx(ku0 - 0.05, ku1 + 0.05, kd - 0.03, kd + 0.03, kz - 0.05, kz, "metal_dark")
    F.bx(ku0 - 0.05, ku1 + 0.05, kd - 0.03, kd + 0.03, PZ(668) - 0.05, PZ(668), "metal_dark")
    F.bx(uc - 0.06, uc + 0.06, pd, kd + 0.04, z_cn - 0.35, kz + 1.45, "metal_dark")          # central post
    for k, h in enumerate(keys):
        a = ku1 - (k + 1) * kw                                          # img 02 left-to-right = decreasing u
        F.bx(a + kw * 0.5 - 0.012, a + kw * 0.5 + 0.012, kd - 0.012, kd + 0.012, PZ(668), kz, "metal_dark")
        front = kd + (0.06 if k % 2 else 0.0)
        F.bx(a + 0.012, a + kw - 0.012, front, front + 0.06, kz + 0.02, kz + 0.02 + h * 0.55, "majestic_key_yellow")
        F.bx(a + kw * 0.22, a + kw - 0.02, front, front + 0.06, kz + 0.02 + h * 0.55, kz + 0.02 + h, "majestic_key_yellow")
    F.uplight(uc, kd + 0.3, kz)
    # ---- marquee canopy: stadium plan, grey bands, soffit lamps, 'DE MAJESTIC' on top
    cu0, cu1, cdp = PX(1535), PX(378), 2.6                              # canopy ends, projection
    cr = 1.35                                                           # corner radius of the rounded ends
    z_c0, z_c1 = PZ(870), PZ(745)
    plan = [(cu0, -0.1)] + [(cu0 + cr - cr * math.cos(math.radians(a)), cdp - cr + cr * math.sin(math.radians(a)))
                            for a in range(0, 91, 10)] + \
           [(cu1 - cr + cr * math.cos(math.radians(a)), cdp - cr + cr * math.sin(math.radians(a))) for a in range(90, -1, -10)] + \
           [(cu1, -0.1)]
    for (ua, da), (ub, db) in zip(plan, plan[1:]):
        mu, md = (ua + ub) / 2 - uc, (da + db) / 2
        for z0_, z1_, sl in ((z_c0, z_c0 + 0.15, grey), (z_c0 + 0.15, PZ(825), cream), (PZ(825), PZ(810), grey),
                             (PZ(810), z_c1 - 0.15, cream), (z_c1 - 0.15, z_c1, grey)):
            F.quad((ua, da, z0_), (ub, db, z0_), (ub, db, z1_), (ua, da, z1_), (mu, md, 0), sl)
    poly([(p[0], p[1], z_c1) for p in plan], cream)                     # canopy top
    poly([(p[0], p[1], z_c0) for p in plan], "plaster_white_aged")      # soffit
    for x in (515, 952, 1362):                                          # soffit lamps (amber glass boxes)
        u = PX(x)
        F.bx(u - 0.24, u + 0.24, 1.2, 1.55, z_c0 - 0.16, z_c0, "lantern_glass_warm")
        F.bx(u - 0.27, u + 0.27, 1.17, 1.58, z_c0 - 0.03, z_c0, "metal_dark")
        F.int_lights.append(F.xf((u, 1.4, z_c0 - 0.4)))
    F.letters.append(("DE MAJESTIC", F.xf((uc, cdp - 0.35, z_c1 + 0.05)), F.N, 0.5, 0.05, "gold",
                      "C:/Windows/Fonts/georgia.ttf"))
    for x in range(700, 1190, 55):                                      # letter stalks
        F.bx(PX(x) - 0.012, PX(x) + 0.012, cdp - 0.4, cdp - 0.37, z_c1, z_c1 + 0.12, "metal_dark")
    F.uplight(uc, cdp - 0.2, z_c1 + 0.1)
    # ---- recessed round lobby, pillars with carved capitals, grille gates, sconces
    lr, ld = 3.1, -0.6                                                  # lobby back wall: arc radius, centre
    arc(uc, ld, lr, 200, 340, -0.05, z_c0, "plaster_cream_aged", n=24, inward=True)
    arc(uc, ld - 0.02, lr - 0.03, 200, 340, -0.05, 1.1, "plaster_dark_grey", n=24, inward=True)   # dado
    poly([(uc + lr * math.cos(math.radians(a)), ld + lr * math.sin(math.radians(a)), 0.0) for a in range(200, 341, 10)] +
         [(PX(1330), 0.0, 0.0), (PX(585), 0.0, 0.0)], "floor_tiles_cream")
    F.bx(uc - 0.75, uc + 0.75, ld - lr + 0.02, ld - lr + 0.08, 0.0, 2.3, "window_frame_dark_wood")      # double door
    F.int_lights.append(F.xf((uc, -1.6, 2.6)))
    for xa, xb in ((585, 655), (715, 850), (1055, 1185), (1260, 1330)):
        ua, ub = PX(xb), PX(xa)
        F.bx(ua, ub, -0.25, 0.12, 0.0, PZ(988), grey)                   # dark grey pillar
        F.bx(ua - 0.03, ub + 0.03, -0.25, 0.15, 0.0, 0.25, "granite_dark")
        F.bx(ua - 0.04, ub + 0.04, -0.25, 0.14, PZ(988), PZ(930), cream)                      # capital block
        F.sign((ua + ub) / 2, (PZ(988) + PZ(930)) / 2, ub - ua + 0.06, PZ(930) - PZ(988), "majestic_capital", d=0.15)
        F.bx(ua, ub, -0.25, 0.12, PZ(930), z_c0, cream)
        sc_u = (ua + ub) / 2                                            # wall sconce (amber, metal cap)
        F.bx(sc_u - 0.07, sc_u + 0.07, 0.12, 0.24, PZ(1040), PZ(1000), "lantern_glass_warm")
        F.bx(sc_u - 0.09, sc_u + 0.09, 0.12, 0.26, PZ(1000), PZ(995), "metal_dark")
        F.int_lights.append(F.xf((sc_u, 0.5, PZ(1020))))
    for xa, xb in ((655, 715), (850, 1055), (1185, 1260)):              # scissor grille gates
        ua, ub = PX(xb), PX(xa)
        F.railing(ua, ub, 0.0, PZ(930), -0.15, "metal_dark", 0.16)
        n_ = max(2, int((ub - ua) / 0.32))
        for k in range(n_):                                             # diagonal lattice
            a, b = ua + (ub - ua) * k / n_, ua + (ub - ua) * (k + 1) / n_
            for z0_ in (0.3, 1.2, 2.1):
                F.quad((a, -0.13, z0_), (a + 0.03, -0.13, z0_), (b + 0.03, -0.13, z0_ + 0.45), (b, -0.13, z0_ + 0.45),
                       (0, 1, 0), "metal_dark", both=True)
                F.quad((b, -0.13, z0_), (b - 0.03, -0.13, z0_), (a - 0.03, -0.13, z0_ + 0.45), (a, -0.13, z0_ + 0.45),
                       (0, 1, 0), "metal_dark", both=True)
    # ---- north annex (u < wing): white wall, lattice gates, long green awning; south: dark stone wall
    an1 = u_w0
    if an1 > 0.5:
        F.bx(0.0, an1, -dep, -0.3, -0.6, PZ(685), "plaster_white_aged")
        F.skin(0.0, an1, -0.6, PZ(685), [(0.4, an1 - 0.4, 0.2, PZ(1000))], "plaster_white_aged")
        F.bx(0.4, an1 - 0.4, -0.35, -0.3, 0.0, PZ(1000), "cafe_interior_dark")
        F.railing(0.4, an1 - 0.4, 0.0, PZ(1000), -0.2, "paint_white_iron", 0.18)
        n_ = max(2, int((an1 - 0.8) / 0.9))
        for k in range(n_):                                             # diamond lattice (white)
            a, b = 0.4 + (an1 - 0.8) * k / n_, 0.4 + (an1 - 0.8) * (k + 1) / n_
            m_ = (a + b) / 2
            for p0, p1 in (((a, 1.0), (m_, 0.2)), ((m_, 0.2), (b, 1.0)), ((a, 1.0), (m_, 1.85)), ((m_, 1.85), (b, 1.0))):
                F.quad((p0[0], -0.18, p0[1]), (p0[0] + 0.04, -0.18, p0[1]), (p1[0] + 0.04, -0.18, p1[1]), (p1[0], -0.18, p1[1]),
                       (0, 1, 0), "paint_white_iron", both=True)
        awning((an1 / 2, 0.0), (1, 0), (0, 1), an1 - 0.2, PZ(915), 1.0, 0.6)
    L = s["length"]
    if L - u_w1 > 0.5:
        F.bx(u_w1, L, -dep, -0.3, -0.6, 6.0, "plaster_white_aged")
        F.bx(u_w1, L, -0.3, 0.0, -0.6, 2.5, "stone_batukali")
    F.uplight(PX(1600), 0.9, PZ(912))
    return PZ(178)


# ---------------------------------------------------------------------------------- 2026-10-08 Jl. Cikapundung Barat
# Street View 2024: 7j4vDzntVqjBZ99_uABixQ (AA corner), 3BlZ8cJtt6YojA3GV4dHqw, IlhmfsneVM6rf4vCK0yxgg, tlFP6XpJL6QKZZxZZD39nA,
# 0X4ia94Lu2sA4Asq0vGbHg, jvTemJ2KEVq6jxadXga9cw (ABC junction). Sizes ESTIMATED.

def shop_letters(F, s):
    """Raised 3D letters from data: [{text, u, z (bottom), size, slot, out, depth, font}]."""
    for lt in s.get("letters", []):
        F.letters.append((lt["text"], F.xf((lt["u"], lt.get("out", 0.05), lt["z"])), F.N, lt["size"], lt.get("depth", 0.1),
                          lt["slot"], lt.get("font", "C:/Windows/Fonts/arialbd.ttf")))


def abandoned_block(F, s):
    """Unfinished / abandoned concrete block: bare column grid and floor slabs, rounded balcony slabs at both ends,
    faded green fascia bands, a few dark infill walls, zinc hoarding along the walk."""
    import math
    L, H, dep = s["length"], s.get("height", 18.0), s.get("depth", 40.0)
    fh = s.get("floor_h", 3.6)
    nf = int(H / fh)
    F.bx(0.0, L, -dep, -dep + 0.3, -0.6, H, "concrete_stained")                          # back wall
    F.bx(0.0, L, -dep, -2.0, -0.6, 0.0, "concrete")                                      # ground slab
    for k in range(1, nf + 1):                                                           # floor slabs + green fascia
        z = k * fh
        F.bx(-0.3, L + 0.3, -dep, 0.6, z - 0.25, z, "concrete_stained")
        F.bx(-0.3, L + 0.3, 0.6, 0.68, z - 0.55, z, "plaster_green_aged" if k % 2 else "concrete_stained")
    nc = max(2, int(L / 6.0))
    for i in range(nc + 1):                                                              # column grid (3 rows deep)
        u = min(max(i * L / nc, 0.3), L - 0.3)
        for d in (-1.5, -dep / 2, -dep + 1.0):
            F.bx(u - 0.3, u + 0.3, d - 0.3, d + 0.3, -0.6, nf * fh, "concrete_stained")
    for i in range(nc):                                                                  # some infill walls (dark, stained)
        for k in range(nf):
            if (i * 7 + k * 3) % 5 == 0:
                F.bx(i * L / nc + 0.3, (i + 1) * L / nc - 0.3, -2.0, -1.8, k * fh, (k + 1) * fh - 0.25, "concrete_wall_rough")
    for uc, sg in ((0.0, -1.0), (L, 1.0)):                                               # rounded balcony slabs at the ends
        pts = [(uc + sg * 2.2 * math.sin(math.pi * j / 8), -1.2 + 1.8 * math.cos(math.pi * j / 8)) for j in range(9)]
        for k in range(1, nf + 1):
            z = k * fh
            for (ua, da), (ub, db) in zip(pts, pts[1:]):
                F.quad((ua, da, z - 0.9), (ub, db, z - 0.9), (ub, db, z), (ua, da, z), (ua + ub - 2 * uc, da + db + 2.4, 0),
                       "concrete_stained", both=True)
    if s.get("hoarding", True):                                                          # zinc hoarding on the walk edge
        F.bx(0.0, L, 0.7, 0.75, 0.0, 2.4, "zinc_corrugated")
    return H


def bjb_university(F, s):
    """Universitas bjb on Jl. Cikapundung Barat: white modernist block, black stone plinth, dark-wood framed windows
    between projecting slab bands, entrance canopy, clock tower at u = 0 (north end), raised navy letters."""
    L, H = s["length"], s.get("height", 13.0)
    gf, fh = s.get("gf", 3.8), s.get("floor_h", 3.2)
    tw = s.get("tower_w", 4.0)
    dep = s.get("depth", 16.0)
    F.bx(0.0, L, -dep, -0.3, -0.6, H, "plaster_white_aged")
    F.bx(0.0, L, -dep, -0.3, H, H + 0.02, "roof_flat")
    zs = [gf + k * fh for k in range(int((H - gf) / fh) + 1)]
    n = max(1, int((L - tw) / 3.3))
    bw = (L - tw - 0.5) / n
    ops = []
    for z0 in [1.0] + zs[:-1]:                                                           # window bays
        z1 = (gf - 0.4) if z0 == 1.0 else z0 + fh - 0.8
        for i in range(n):
            a = tw + 0.5 + i * bw
            ops.append((a + 0.35, a + bw - 0.35, z0 + (0.0 if z0 == 1.0 else 0.4), z1))
    F.skin(0.0, L, -0.6, H, ops, "plaster_white_aged")
    for a, b, z0, z1 in ops:
        F.window(a, b, z0, z1, "window_frame_dark_wood", cols=2, rows=1, key="U", fw=0.07, sill=None)
    F.bx(-0.05, L + 0.05, 0.0, 0.08, -0.6, 1.0, "plinth_black")                          # black stone plinth
    for z in zs[1:]:                                                                     # projecting slab bands
        F.bx(tw, L + 0.1, 0.0, 0.9, z - 0.2, z + 0.05, "plaster_white_aged")
    e0, e1 = s.get("entrance_u", [L / 2 - 1.5, L / 2 + 1.5])                             # entrance canopy + steps
    F.bx(e0 - 1.2, e1 + 1.2, 0.0, 1.8, gf - 0.5, gf - 0.25, "plaster_white_aged")
    F.bx(e0, e1, 0.0, 0.9, -0.6, 0.15, "granite_dark")
    F.int_lights.append(F.xf(((e0 + e1) / 2, 1.0, gf - 0.6)))
    F.bx(0.0, tw, -4.0, 0.4, -0.6, H + 4.0, "plaster_white_aged")                         # clock tower
    for k in range(4):
        F.bx(0.3, tw - 0.3, 0.4, 0.5, H + 0.6 + k * 0.7, H + 0.75 + k * 0.7, "plaster_white_aged")
    F.sign(tw / 2, H + 2.6, 1.3, 1.3, "braga_tugu_clock", d=0.52)
    F.bx(0.2, tw - 0.2, -3.8, 0.2, H + 4.0, H + 4.4, "plaster_white_aged")
    shop_letters(F, s)
    F.uplight(L / 2, 1.0, H - 1.2)
    return H + 4.4


def piloti_corner(F, s):
    """Small white corner block: open ground floor on a round pillar (kiosk underneath), solid upper floor, white
    railing around the roof terrace."""
    from braga_geo import cylinder
    L, H, dep, gf = s["length"], s.get("height", 7.0), s.get("depth", 10.0), s.get("gf", 3.4)
    F.bx(0.0, L, -dep, -dep + 0.3, -0.6, gf, "plaster_white_aged")
    F.bx(0.0, 0.3, -dep, -2.0, -0.6, gf, "plaster_white_aged")
    F.bx(0.0, L, -dep, -2.0, -0.6, 0.0, "concrete")
    F.bx(0.0, L, -dep, 0.0, gf, H - 1.0, "plaster_white_aged")
    F.bx(-0.1, L + 0.1, -dep, 0.15, gf - 0.3, gf, "plaster_white_aged")
    cylinder(F.g, L - 0.6, -0.6, -0.6, gf - 0.3, 0.32, 14, F.S("plaster_white_aged"), xf=F.xf)
    F.bx(0.0, L, -dep, 0.0, H - 1.05, H - 1.0, "roof_flat")
    F.railing(0.1, L - 0.1, H - 1.0, 1.0, 0.0, "plaster_white_aged", 0.15)
    F.int_lights.append(F.xf((L / 2, -2.0, gf - 0.4)))
    for pr in s.get("props", []):
        props_item(F, pr)
    for sg in s.get("signs", []):
        F.sign(sg["u"], sg["z"], sg["w"], sg["h"], sg["mat"], d=sg.get("out", 0.2))
    return H


def warung_row(F, s):
    """Food-court row under shade trees: steel posts, sagging blue tarp roof sloping to the street, stall counters,
    picture banners hung under the tarp edge. Parking stays open in front (d > 0)."""
    L, dep, h0, h1 = s["length"], s.get("depth", 4.0), s.get("eave", 2.5), s.get("ridge", 3.1)
    n = max(1, int(L / 3.0))
    for i in range(n + 1):
        u = i * L / n
        for d, h in ((0.0, h0), (-dep, h1)):
            F.bx(u - 0.04, u + 0.04, d - 0.04, d + 0.04, 0.0, h, "metal_dark")
    for i in range(n):                                                                   # tarp panels, slight sag
        a, b = i * L / n, (i + 1) * L / n
        m = (a + b) / 2
        for (ua, ub, sa, sb) in ((a, m, 0.0, 0.12), (m, b, 0.12, 0.0)):
            F.quad((ua, 0.3, h0 - sa), (ub, 0.3, h0 - sb), (ub, -dep - 0.2, h1 - sb), (ua, -dep - 0.2, h1 - sa), (0, 0.3, 1),
                   "tarp_blue", both=True)
        F.quad((a, 0.3, h0 - 0.45), (b, 0.3, h0 - 0.45), (b, 0.3, h0), (a, 0.3, h0), (0, 1, 0), "tarp_blue", both=True)   # valance
        F.bx(a + 0.1, b - 0.1, -dep, -dep + 0.15, 0.0, h1 - 0.1, "zinc_corrugated")       # back sheet
        from braga_geo import gerobak                                                    # phase D: real push cart per stall
        Lc = min(1.8, b - a - 0.6)
        gerobak(F.g, lambda q, m_=m: F.xf((m_ - q[0], -1.1 - q[1], q[2])),
                {"wood": F.S("vendor_cart_wood"), "paint": F.S(("plaster_white_aged", "paint_teal", "sign_green")[i % 3]),
                 "alu": F.S("metal_box_grey"), "glass": F.S("glass_clear"), "roof": F.S("zinc_corrugated"),
                 "tyre": F.S("train_rubber"), "steel": F.S("metal_dark")}, L=Lc, D=0.6, roof=False)
        F.bx(a + 0.2, a + 0.6, -dep + 0.3, -dep + 0.7, 0.0, 0.45, "sign_red")                 # plastic stools
        F.bx(b - 0.6, b - 0.2, -dep + 0.3, -dep + 0.7, 0.0, 0.45, "sign_blue")
        F.int_lights.append(F.xf(((a + b) / 2, -1.5, h0 - 0.2)))
    for sg in s.get("banners", []):                                                      # picture banners under the eave
        F.sign(sg["u"], sg.get("z", h0 - 0.6), sg["w"], sg["h"], sg["mat"], d=0.32)
    for tu, preset in s.get("trees", []):
        F.trees.append((F.xf((tu, -dep - 0.8, 0.0)), preset, 13.0))
    return h1


def kiosk_row(F, s):
    """Pasar loak Cikapundung (ABC bridge): row of blue steel kiosk carts with zinc roofs and open goods fronts
    behind the walk, an old two-storey house set back behind them, a rusty billboard and shade trees."""
    for k0, k1 in s.get("kiosks", []):
        n = max(1, int((k1 - k0) / 1.6))
        for i in range(n):
            a, b = k0 + (k1 - k0) * i / n + 0.05, k0 + (k1 - k0) * (i + 1) / n - 0.05
            F.bx(a, b, -1.0, -0.1, 0.0, 1.85, "tarp_blue" if i % 3 else "sign_blue")
            F.bx(a + 0.1, b - 0.1, -0.11, -0.09, 0.45, 1.55, "products_shelf")
            F.bx(a - 0.05, b + 0.05, -1.1, 0.35, 1.85, 1.95, "zinc_corrugated")
            F.bx(a, b, -0.1, 0.25, 0.75, 0.8, "vendor_cart_wood")                         # counter flap
        F.int_lights.append(F.xf(((k0 + k1) / 2, 0.2, 1.8)))
    if s.get("back_house"):                                                               # old house behind the kiosks
        u0, u1, H, sb = s["back_house"]
        F.bx(u0, u1, -sb - 9.0, -sb - 0.3, -0.6, H, "plaster_stained_white")
        F.bx(u0 - 0.2, u1 + 0.2, -sb - 9.2, -sb + 0.2, H, H + 0.25, "concrete_stained")
        nw = max(1, int((u1 - u0) / 3.0))
        ops = [((u0 + (u1 - u0) * (i + 0.5) / nw) - 0.7, (u0 + (u1 - u0) * (i + 0.5) / nw) + 0.7, z0, z1)
               for i in range(nw) for z0, z1 in ((1.0, 2.6), (4.0, 5.6))]
        F.skin(u0, u1, -0.6, H, ops, "plaster_stained_white", d=-sb)
        for a, b, z0, z1 in ops:
            F.window(a, b, z0, z1, "window_frame_dark_wood", cols=2, rows=1, key="P", fw=0.07, sill=None, d=-sb)
    if s.get("billboard"):
        u, d, top, w = s["billboard"][:4]
        billboard_rusty(F, u, -d, top, w, s["billboard"][4] if len(s["billboard"]) > 4 else 4.0)
    for tu, td, preset in s.get("trees", []):
        F.trees.append((F.xf((tu, td, 0.0)), preset, 14.0))
    return 7.0


def tree_grove(F, s):
    """Free-standing shade trees at world x / y (lot frame A = origin, N = +y, gz = 0)."""
    for x, y, preset in s["trees_xy"]:
        F.trees.append(((x, y, s.get("z", 2.7)), preset, 14.0))
    return 0.0


# ---------------------------------------------------------------------------------- 2026-10-10 Naripan 1994 detail pass
def a_frame_resto(F, s):
    """BARA-style restaurant: one big steep A-frame roof (black standing-seam) with a glazed gable over an open dining
    hall on black steel posts, red-brick feature wall at one end, white side wall, forecourt to the street."""
    L, H, sb = s["length"], s.get("height", 9.0), s.get("setback", 6.0)
    dep = s.get("depth", 20.0) - sb
    F.bx(0.0, L, -sb, 0.0, -0.4, 0.04, "sidewalk_andesite")                         # forecourt
    F.bx(0.0, L, -sb - dep, -sb, -0.4, 0.0, "concrete")                             # hall floor
    F.bx(0.0, L, -sb - dep, -sb - dep + 0.25, -0.4, 3.6, "plaster_white_aged")     # back wall
    F.bx(L - 3.0, L, -sb - dep, -sb, -0.4, 4.2, "brick_white_painted")              # brick feature wall (east end)
    F.bx(0.0, 0.25, -sb - dep, -sb, -0.4, 3.4, "plaster_white_aged")
    cu, half = L / 2, L / 2 + 0.6
    for d0, d1 in ((-sb, -sb - dep),):
        for sgn in (-1, 1):                                                           # roof planes (front gable faces street)
            F.quad((cu, d0 + 0.6, H), (cu, d1 - 0.6, H), (cu + sgn * half, d1 - 0.6, 0.9), (cu + sgn * half, d0 + 0.6, 0.9),
                   (sgn * 1.0, 0, 0.7), "metal_dark", both=True)
        k = 0
        z = 1.2
        while z < H - 0.6:                                                            # glazed front gable with mullions
            w = half * (H - z) / (H - 0.9)
            F.bx(cu - w, cu + w, d0 + 0.55, d0 + 0.6, z, z + 0.06, "metal_dark")
            z += 1.1
        for k in range(-3, 4):
            w = half * (1 - abs(k) / 3.5)
            F.bx(cu + k * half / 3.5 - 0.04, cu + k * half / 3.5 + 0.04, d0 + 0.55, d0 + 0.6, 0.9,
                 0.9 + (H - 0.9) * (1 - abs(k) / 3.5), "metal_dark")
        import braga_row_buildings as _b
        _b.tri(F, (cu - half + 0.4, d0 + 0.58, 1.1), (cu + half - 0.4, d0 + 0.58, 1.1), (cu, d0 + 0.58, H - 0.5), "window_glass")   # tinted: clear gable read as a hole
    for k in range(5):                                                                # steel posts
        uu = 1.0 + k * (L - 2.0) / 4
        F.bx(uu - 0.1, uu + 0.1, -sb - 0.3, -sb - 0.1, 0.0, 3.0, "metal_dark")
    for r in range(3):                                                                # dining tables
        for c in range(4):
            uu, dd = 3.0 + c * (L - 6.0) / 3, -sb - 3.0 - r * 4.0
            F.bx(uu - 0.6, uu + 0.6, dd - 0.4, dd + 0.4, 0.72, 0.76, "cafe_wood_top")
            F.bx(uu - 0.05, uu + 0.05, dd - 0.05, dd + 0.05, 0.0, 0.72, "metal_dark")
            F.int_lights.append(F.xf((uu, dd, 3.2)))
    import braga_row_buildings as _b
    _b.shop_letters(F, s)
    F.uplight(L / 2, 0.5, 5.8)
    return H


def lattice_block(F, s):
    """Two-storey block wrapped in a timber lattice screen on the upper floor, white rubble-stone ground floor."""
    L, H, dep = s["length"], s.get("height", 8.0), s.get("depth", 14.0)
    F.bx(0.0, L, -dep, -0.6, -0.4, H, "plaster_white_aged")
    F.bx(0.0, L, -0.6, 0.0, -0.4, 3.6, "stone_blocks_light")          # white rubble stone (SV 002_x497 180): batukali read black
    F.bx(0.0, L, -0.6, 0.0, 3.6, 3.8, "concrete")
    for k in range(int(L / 0.6) + 1):
        uu = k * L / int(L / 0.6)
        F.bx(uu - 0.04, uu + 0.04, 0.2, 0.3, 3.8, H - 0.2, "vendor_cart_wood")
    for z in [3.9 + j * 0.6 for j in range(int((H - 4.2) / 0.6) + 1)]:
        F.bx(0.0, L, 0.2, 0.3, z, z + 0.08, "vendor_cart_wood")
    F.bx(-0.2, L + 0.2, -dep, 0.5, H - 0.2, H, "concrete")
    for k in range(4):                                                                 # timber posts at ground floor
        F.bx(1.0 + k * (L - 2.0) / 3 - 0.12, 1.0 + k * (L - 2.0) / 3 + 0.12, 1.4, 1.64, -0.4, 3.8, "vendor_cart_wood")
    F.bx(0.0, L, 0.0, 1.8, 3.6, 3.8, "vendor_cart_wood")
    return H


def parking_deck(F, s):
    """Grey multi-storey car park (behind Kopi Klepon, Naripan): open floors on a column grid, solid parapet bands with
    a slot of light under each slab, stair core with a dark window strip at one end, plant room on the roof."""
    L, dep, n = s["length"], s.get("depth", 22.0), s.get("floors", 6)
    fh = s.get("floor_h", 3.0)
    H = n * fh
    for f in range(n + 1):                                                   # slabs + parapets
        z = f * fh
        F.bx(0.0, L, -dep, 0.0, z - 0.25, z, "concrete_stained")
        if f:
            F.bx(-0.05, L + 0.05, -0.15, 0.05, z, z + 1.05, "plaster_dark_grey")
            F.bx(-0.05, L + 0.05, -dep - 0.05, -dep + 0.15, z, z + 1.05, "plaster_dark_grey")
            F.bx(-0.05, 0.15, -dep, 0.0, z, z + 1.05, "plaster_dark_grey")
    k_u, k_d = max(2, int(L / 7.5)), max(2, int(dep / 7.5))
    for i in range(k_u + 1):                                                 # column grid
        for j in range(k_d + 1):
            uu, dd = i * L / k_u, -j * dep / k_d
            F.bx(uu - 0.3 if i else 0.0, uu + 0.3 if i < k_u else L, dd - 0.3 if j else -0.6, dd + 0.3 if j < k_d else -dep,
                 0.0, H, "concrete")
    F.bx(L - 4.5, L, -dep, -dep + 6.0, 0.0, H + 3.0, "plaster_dark_grey")    # stair / lift core
    for f in range(n):
        F.bx(L - 3.6, L - 0.9, -dep - 0.02, -dep + 0.01, f * fh + 1.0, f * fh + 2.4, "window_glass")
    F.bx(L * 0.3, L * 0.7, -dep * 0.7, -dep * 0.3, H, H + 2.6, "plaster_dark_grey")   # plant room
    for f in range(1, n + 1):                                                # parked-car blobs seen through the openings
        for c in range(int(L / 3.0) - 1):
            uu = 1.5 + c * 3.0
            if (c * 7 + f * 3) % 4:
                F.bx(uu, uu + 1.8, -4.8, -0.6, (f - 1) * fh, (f - 1) * fh + 1.45, ("metal_dark", "plaster_white_aged", "sign_red")[(c + f) % 3])
    return H


def gate_fence(F, s):
    """Steel bar fence on the walk line with open swing gates (Biotest green fence, SV 2024 x387 / x407).
    gates: [[u0, u1], ...] stay open (leaf swung inward), so the lot behind stays drivable."""
    L, h, slot = s["length"], s.get("fence_h", 2.2), s.get("fence_slot", "paint_green_aged")
    gates = s.get("gates", [])
    runs, u = [], 0.0
    for g0, g1 in sorted(gates):
        runs.append((u, g0))
        F.bx(g0 - 0.1, g0 + 0.1, -0.1, 0.1, -0.3, h + 0.2, slot)                 # gate posts
        F.bx(g1 - 0.1, g1 + 0.1, -0.1, 0.1, -0.3, h + 0.2, slot)
        for k in range(int((g1 - g0) / 2 / 0.12)):                               # open leaves along d (inward)
            dd = -0.2 - k * 0.12
            for uu in (g0 + 0.12, g1 - 0.12):
                F.bx(uu - 0.015, uu + 0.015, dd - 0.015, dd + 0.015, 0.05, h, slot)
        for uu in (g0 + 0.12, g1 - 0.12):
            F.bx(uu - 0.03, uu + 0.03, -0.2 - (g1 - g0) / 2, -0.15, h - 0.06, h, slot)
            F.bx(uu - 0.03, uu + 0.03, -0.2 - (g1 - g0) / 2, -0.15, 0.05, 0.11, slot)
        u = g1
    runs.append((u, L))
    for a, b in runs:
        if b - a < 0.3:
            continue
        n = max(1, int((b - a) / 2.5))
        for k in range(n + 1):
            uu = a + (b - a) * k / n
            F.bx(uu - 0.06, uu + 0.06, -0.06, 0.06, -0.3, h + 0.05, slot)
        F.bx(a, b, -0.12, 0.12, -0.3, 0.15, "concrete")                          # kerb plinth
        F.railing(a + 0.08, b - 0.08, 0.15, h - 0.15, 0.0, slot, 0.12)
    return h


def facade_extras(F, s, top_h):
    """Lived-in clutter for every Naripan lot (user 2026-10-10: 'karat, lusuh, AC ... sedetail mungkin'): split-AC outdoor
    units with pipes on upper floors, PLN meter box + cable drop by the door, rusty window grilles (teralis) on the
    ground-floor windows of houses, orange water tank + satellite dish + rusty zinc patch on the roof, rust run-off."""
    from braga_geo import ac_outdoor, cylinder as cyl
    L, rnd = s["length"], F.rnd
    floors = s.get("floors", 1)
    st = s.get("style")
    m_ac = {"casing": F.S("ac_unit_white"), "grille": F.S("ac_fan_grille"), "pipe": F.S("copper_insulated"), "bracket": F.S("utility_rust_heavy")}
    if floors >= 2 and st == "shoprow":
        for f in range(1, floors):
            for _ in range(rnd.randint(0, 2)):
                u0 = rnd.uniform(0.6, max(0.7, L - 1.5))
                z0 = 3.6 + f * (top_h - 3.6) / floors - 0.9
                ac_outdoor(F.g, lambda q, u0=u0, z0=z0: F.xf((u0 + q[0], q[1], z0 + q[2])), m_ac, pipe_up=0.9)
                F.bx(u0 + 0.1, u0 + 0.5, 0.0, 0.004, z0 - 1.6, z0 - 0.05, "grime_rust_streak")    # drip / rust stain
    # PLN meter box + cable drop at one end
    um = 0.4 if rnd.random() < 0.5 else L - 0.75
    F.bx(um, um + 0.35, 0.0, 0.18, 1.5, 2.0, "metal_box_grey")
    F.bx(um + 0.05, um + 0.3, 0.18, 0.19, 1.62, 1.85, "glass_clear")
    F.bx(um + 0.16, um + 0.19, 0.06, 0.1, 2.0, min(top_h, 4.2), "crossing_paint_black")
    if st == "fenced_villa":                                                     # rusty grille on the house windows
        sb, h = s.get("setback", 4.0), s.get("height", 4.4)
        hu0, hu1 = s.get("house_u", [1.0, L - 1.0])
        n = max(2, int((hu1 - hu0) / 3.0))
        for k in range(n):
            uc = hu0 + (hu1 - hu0) * (k + 0.5) / n
            F.railing(uc - 0.55, uc + 0.55, 0.95, 1.3, -sb + 0.12, "utility_rust_heavy", 0.14)
            F.bx(uc - 0.55, uc + 0.55, -sb + 0.09, -sb + 0.15, 1.6, 1.64, "utility_rust_heavy")
    # roof clutter (flat roofs only)
    if st in ("shoprow", "lattice_block", "parking_deck") and top_h > 4.0:
        dep = s.get("depth", 12.0)
        if rnd.random() < 0.7:                                                   # orange water tank on a steel stand
            tu, td = rnd.uniform(1.0, max(1.2, L - 2.0)), -rnd.uniform(3.0, max(3.1, dep - 3.0))
            for du in (-0.45, 0.45):
                for dd in (-0.45, 0.45):
                    F.bx(tu + du - 0.03, tu + du + 0.03, td + dd - 0.03, td + dd + 0.03, top_h, top_h + 1.0, "utility_rust_heavy")
            F.bx(tu - 0.55, tu + 0.55, td - 0.55, td + 0.55, top_h + 1.0, top_h + 1.05, "utility_rust_heavy")
            cyl(F.g, 0, 0, 0, 1.15, 0.55, 20, F.S("paint_orange"), xf=lambda q, tu=tu, td=td: F.xf((tu + q[0], td + q[1], top_h + 1.05 + q[2])))
            cyl(F.g, 0, 0, 1.15, 1.25, 0.2, 12, F.S("paint_orange"), xf=lambda q, tu=tu, td=td: F.xf((tu + q[0], td + q[1], top_h + 1.05 + q[2])))
        if rnd.random() < 0.5:                                                   # satellite dish (dish = flat cone)
            tu, td = rnd.uniform(0.8, max(0.9, L - 1.0)), -rnd.uniform(1.0, 2.5)
            F.bx(tu - 0.03, tu + 0.03, td - 0.03, td + 0.03, top_h, top_h + 1.2, "metal_dark")
            cyl(F.g, 0, 0, 0, 0.12, 0.55, 20, F.S("speaker_white"), r_top=0.05,
                xf=lambda q, tu=tu, td=td: F.xf((tu + q[0], td + 0.2 + q[2] * 0.6, top_h + 1.25 + q[1] * 0.8)))


# ---------------------------------------------------------------------------------- 2026-10-15 Braga full-model pass
# User: every Braga building modelled one by one, 'semirip mungkin', no pasted photos. Sizes are measured on a straight
# Street View projection (scripts/tools/sv_facade.py, data/references/photos/braga_culture_sv/measure/, 60 px per metre:
# u = L - x / 60, z = z_top - y / 60); the photo is a reference only, every part is geometry + PBR material.

def louvre_window(F, u0, u1, z0, z1, d, frame="aluminium_frame", slat="aluminium_frame", step=0.11):
    """Recessed window with fixed horizontal louvre blades (aluminium), dark room behind."""
    F.bx(u0, u1, d - 0.29, d - 0.28, z0, z1, "cafe_interior_dark")     # dark room just in front of the mass behind
    for a, b, c, e in ((u0, u1, z0, z0 + 0.05), (u0, u1, z1 - 0.05, z1), (u0, u0 + 0.05, z0, z1), (u1 - 0.05, u1, z0, z1)):
        F.bx(a, b, d - 0.2, d - 0.12, c, e, frame)
    z = z0 + 0.08
    while z < z1 - 0.1:
        F.quad((u0 + 0.05, d - 0.26, z), (u1 - 0.05, d - 0.26, z), (u1 - 0.05, d - 0.14, z + 0.07), (u0 + 0.05, d - 0.14, z + 0.07),
               (0, 1, 1), slat, both=True)
        z += step


def standee(F, u, d, w, h, slot, facing=0.0):
    """Standing roll-up banner on the walk: printed face + aluminium foot and back pole."""
    F.bx(u - w / 2 - 0.03, u + w / 2 + 0.03, d - 0.12, d + 0.12, 0.0, 0.08, "metal_box_grey")
    F.bx(u - 0.015, u + 0.015, d - 0.06, d - 0.03, 0.08, h, "metal_box_grey")
    F.sign(u, 0.08 + h / 2, w, h - 0.1, slot, d=d)


def rumah_hantu(F, s):
    """Jl. Braga 'Rumah Hantu Braga' / Cafe Horor block (east side, lot BS3_E_SEWA_PAINTINGS): a 4-storey 1970s balcony
    block (three bays split by full-height fins, deep balcony slabs with solid parapets, windows + aluminium louvres set
    back on the inner wall, tall attic band), a solid louvred stair tower on its south side carrying the RUMAH HANTU BRAGA
    light box and the white 'ghost' hanging from a window, a deep ground-floor canopy slab; under it the painting stall,
    the brick-pier Cafe Horor (red carpet, menu standees, JUICE BUAH banner) and the haunted-house entrance behind white
    diamond iron gates. North: the plain mouldy flank of the next block; south: the neighbour's balconies.
    Measured on Street View 2024-05 pano qj4nFF28bVuR3ZXVDzqPVg (straight projection, 60 px/m)."""
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 60.0, 3)                                 # projection pixel -> facade u
    Z = lambda y: round(16.5 - y / 60.0, 3)                              # projection pixel -> z
    W, T, G = "plaster_peeling_white", "concrete_moldy", "plaster_old_white"      # ambientCG scans (2026-10-16)
    b0, b1 = U(615), U(90)                                               # balcony block (u)
    t0, t1 = U(810), U(615)                                              # stair tower (u)
    floors = [3.0, 6.3, 9.55]                                            # structural floor levels (slab tops)
    z_roof, z_att = 12.05, Z(140)                                        # roof slab soffit, attic top
    # ---- body masses (walls 0.3 behind the balcony line) -------------------------------------------------------
    F.bx(0.0, L, -dep, -0.62, 2.7, z_att, G)                            # upper mass (ground floor stays open)
    F.bx(0.0, L, -dep, -6.02, -0.6, 2.7, G)                             # behind the brick back wall (no z-fight)
    F.bx(0.0, L, -dep, -0.62, z_att, z_att + 0.02, "roof_flat")
    for uw in (0.0, L - 0.2):                                            # ground-floor side walls
        F.bx(uw, uw + 0.2, -5.8, -0.3, -0.6, 2.7, G)
    F.bx(b1, L, -dep, 0.0, 2.7, Z(190), T)                               # north neighbour's flank (plain, mouldy)
    F.bx(b1 - 0.05, L, -0.05, 0.0, Z(190) - 0.25, Z(190), "concrete")     # its coping
    # ---- balcony block -----------------------------------------------------------------------------------------
    bays = [(U(277), U(100)), (U(430), U(265)), (U(600), U(445))]
    for f in floors:
        F.bx(b0, b1, -0.3, 1.0, f - 0.3, f, W)                           # floor slab
        F.bx(b0, b1, 0.86, 1.0, f, f + 1.05, W)                          # solid parapet
        F.bx(b0, b1, 0.82, 1.04, f + 1.05, f + 1.12, "concrete")          # parapet coping
        F.bx(b0, b1, 0.98, 1.0, f - 0.32, f - 0.3, "concrete_stained")    # drip line
    F.bx(b0, b1, -0.3, 1.0, z_roof, z_roof + 0.3, W)                     # roof slab
    F.bx(b0 - 0.05, b1 + 0.05, 0.7, 1.05, z_roof + 0.3, z_att, W)        # tall attic band
    F.bx(b0 - 0.08, b1 + 0.08, 0.66, 1.08, z_att - 0.1, z_att, "concrete")
    for xa, xb in ((90, 100), (265, 277), (430, 445), (600, 615)):       # full-height fins
        F.bx(U(xb), U(xa), -0.3, 1.02, 2.7, z_att, W)
    # windows per bay: wide glazed window + narrow louvre, split by a short pier (measured per bay)
    layout = [((U(262), U(185)), U(150), (U(145), U(105))),
              ((U(360), U(283)), U(385), (U(425), U(390))),
              ((U(595), U(510)), U(505), (U(500), U(455)))]
    ops = [(a, b, f + 0.85, f + 2.55) for (wa, wb), pu, (la, lb) in layout for (a, b) in ((wa, wb), (la, lb)) for f in floors]
    F.skin(b0, b1, 2.7, z_att, ops, G, t=0.3, d=-0.3)                   # inner wall with the window openings
    for (wa, wb), pu, (la, lb) in layout:
        for k, f in enumerate(floors):
            F.window(wa, wb, f + 0.85, f + 2.55, "aluminium_frame", cols=3, rows=2, t=0.3, d=-0.3, key=f"RH{k}{wa:.1f}",
                     sill="concrete", glass="window_glass", fw=0.05, broken=0.12)
            louvre_window(F, la, lb, f + 0.85, f + 2.55, -0.3)
            F.bx(pu - 0.1, pu + 0.1, -0.3, 0.82, f, f + 3.0 - 0.3, W)    # short pier between them
    # ---- stair tower (solid, flush with the balcony fronts) ----------------------------------------------------
    tops = [(U(xb), U(xa), Z(ya), Z(yb)) for ya, yb in ((205, 125), (445, 365), (690, 590)) for xa, xb in ((645, 685), (760, 798))]
    F.bx(t0, t1, -0.62, 0.68, 2.7, Z(15), T)
    F.skin(t0, t1, 2.7, Z(15), tops, T, t=0.3, d=1.0)
    F.bx(t0 - 0.06, t1 + 0.06, -0.6, 1.08, Z(15) - 0.18, Z(15), "concrete")   # crown
    F.bx(t0, t1, -0.6, 1.0, Z(15), Z(15) + 0.02, "roof_flat")
    for (a, b, z0_, z1_) in tops:
        louvre_window(F, a, b, z0_, z1_, 1.0)
    # RUMAH HANTU BRAGA light box on the tower front + the 'ghost' hanging out of the next window up
    sb0, sb1, sz0, sz1 = U(812), U(683), Z(815), Z(685)
    F.bx(sb0 - 0.04, sb1 + 0.04, 1.0, 1.16, sz0 - 0.04, sz1 + 0.04, "metal_dark")
    F.sign((sb0 + sb1) / 2, (sz0 + sz1) / 2, sb1 - sb0, sz1 - sz0, "rh_sign_rumah_hantu", d=1.17)
    F.uplight((sb0 + sb1) / 2, 1.2, sz0)
    from braga_geo import cylinder
    gu, gz_ = U(835), Z(690)
    F.bx(gu - 0.02, gu + 0.02, 1.0, 1.35, gz_ + 0.05, gz_ + 0.6, "metal_dark")                 # hanging rod
    cylinder(F.g, gu, 1.35, gz_ - 1.3, gz_ + 0.05, 0.32, 12, F.S("ghost_dress_white"), xf=F.xf, r_top=0.12)
    F.bx(gu - 0.14, gu + 0.14, 1.22, 1.48, gz_ + 0.05, gz_ + 0.36, "ghost_dress_white")        # head
    F.bx(gu - 0.17, gu + 0.17, 1.2, 1.5, gz_ - 0.45, gz_ + 0.42, "hair_black")                 # long black hair
    # ---- south neighbour slice (its balconies continue) --------------------------------------------------------
    F.bx(0.0, t0, -0.6, -0.3, 2.7, Z(80), G)
    for f in floors + [12.6]:
        F.bx(0.0, t0, -0.3, 0.95, f - 0.3, f, W)
        F.bx(0.0, t0, 0.82, 0.95, f, f + 1.0, W)
    # ---- ground floor -------------------------------------------------------------------------------------------
    gf = 2.7
    F.bx(0.0, b1, -0.3, 1.65, gf, gf + 0.32, W)                          # deep canopy slab over the walk
    F.bx(0.0, b1, 1.55, 1.68, gf - 0.2, gf + 0.32, "concrete_stained")   # its fascia (down-stand)
    F.bx(0.0, L, -6.0, 0.15, -0.6, 0.0, "concrete")                     # ground slab under the shops
    F.bx(0.0, L, -6.0, -5.8, 0.0, gf, "brick_red_old")                    # back wall (brick, horror decor)
    # painting stall (north): white gate, canvases for sale
    F.bx(U(130), L, -0.3, 0.0, 0.0, gf, G)
    F.bx(U(215), U(130), -1.2, -1.18, 0.0, gf - 0.1, "cafe_interior_dark")
    F.railing(U(215), U(130), 0.0, gf - 0.2, -0.2, "paint_white_iron", 0.12)
    paintings(F, U(215) - 0.3, U(95) + 0.1, 2)
    # Cafe Horor: brick piers, red carpet, counter, menu standees, JUICE BUAH banner
    piers = [U(220), U(345), U(470), U(605)]
    for pu in piers:
        F.bx(pu - 0.22, pu + 0.22, -0.3, 0.12, 0.0, gf, "brick_red_old")
    F.bx(U(605), U(220), -5.8, 0.15, 0.0, 0.03, "carpet_red")
    F.bx(U(605) + 0.4, U(605) + 2.2, -2.6, -2.1, 0.0, 1.05, "cafe_wood_top")                    # counter
    F.sign(U(410), 1.7, 1.6, 1.0, "rh_cafe_horor_board", d=-5.75)                              # dark menu board inside
    F.int_lights.append(F.xf((U(410), -2.5, gf - 0.2)))
    F.int_lights.append(F.xf((U(290), -2.5, gf - 0.2)))
    for su, slot in ((U(395), "rh_cafe_horor_menu"), (U(460), "rh_cafe_horor_menu"), (U(615), "rh_promo_gratis")):
        standee(F, su, 0.55, 0.62, 1.75, slot)
    F.sign(U(285), gf - 0.32, 2.0, 0.42, "rh_juice_buah", d=0.14)
    F.bx(U(470) - 0.6, U(470) + 0.6, 0.35, 0.75, 0.0, 0.85, "cafe_wood_top")                  # food cart / stall table
    F.sign(U(470), 0.5, 1.15, 0.6, "rh_cafe_horor_cart", d=0.76)
    # haunted-house entrance (tower): brick walls, red carpet, white diamond gates
    F.bx(U(805), U(615), -5.8, 0.15, 0.0, 0.03, "carpet_red")
    for pu in (U(805), U(700)):
        F.bx(pu - 0.2, pu + 0.2, -0.3, 0.12, 0.0, gf, "brick_red_old")
    for a, b in ((U(700) + 0.2, U(615) - 0.2), (U(805) + 0.2, U(700) - 0.2)):
        F.railing(a, b, 0.0, 2.2, 0.0, "paint_white_iron", 0.14)
        m = (a + b) / 2
        for p0, p1 in (((a, 1.1), (m, 0.5)), ((m, 0.5), (b, 1.1)), ((a, 1.1), (m, 1.7)), ((m, 1.7), (b, 1.1))):
            F.quad((p0[0], 0.02, p0[1]), (p0[0] + 0.05, 0.02, p0[1]), (p1[0] + 0.05, 0.02, p1[1]), (p1[0], 0.02, p1[1]),
                   (0, 1, 0), "paint_white_iron", both=True)
    F.int_lights.append(F.xf((U(705), -2.0, gf - 0.3)))
    # street props: parking pay sign + tariff board, red parking pay machine, bench
    pu = U(205)
    F.bx(pu - 0.03, pu + 0.03, 2.55, 2.61, 0.0, 3.3, "metal_box_grey")
    F.sign(pu, 3.0, 0.48, 0.62, "rh_parking_p", d=2.62)
    F.sign(pu, 1.95, 0.85, 1.05, "rh_parking_tarif", d=2.62)
    mu = U(355)
    F.bx(mu - 0.2, mu + 0.2, 0.7, 1.05, 0.0, 1.45, "barrier_paint_red")
    F.bx(mu - 0.14, mu + 0.14, 1.05, 1.06, 0.85, 1.25, "cafe_interior_dark")
    F.bx(U(870) - 0.6, U(870) + 0.9, 0.5, 0.95, 0.42, 0.48, "cafe_wood_top")
    for bu in (U(870) - 0.5, U(870) + 0.8):
        F.bx(bu - 0.04, bu + 0.04, 0.55, 0.9, 0.0, 0.42, "metal_dark")
    return z_att


def diamond_gate(F, u0, u1, z0, h, d, slot="paint_white_iron", gap=0.12):
    """White iron security gate: vertical bars + rails, a diamond motif in each leaf (Braga shop gates)."""
    F.railing(u0, u1, z0, h, d, slot, gap)
    n = max(1, int((u1 - u0) / 1.6))
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n + 0.1, u0 + (u1 - u0) * (k + 1) / n - 0.1
        m, zc, r = (a + b) / 2, z0 + h * 0.45, min(0.45, (b - a) / 2)
        for p0, p1 in (((m - r, zc), (m, zc - r)), ((m, zc - r), (m + r, zc)), ((m + r, zc), (m, zc + r)), ((m, zc + r), (m - r, zc))):
            F.quad((p0[0], d + 0.02, p0[1]), (p0[0] + 0.05, d + 0.02, p0[1]), (p1[0] + 0.05, d + 0.02, p1[1]), (p1[0], d + 0.02, p1[1]),
                   (0, 1, 0), slot, both=True)


def cuanki_block(F, s):
    """Jl. Braga east, lot BS3_E_JUICE: 1980s four-storey concrete block, mouldy grey-white. Two solid piers (north one
    lower) frame a recessed aluminium curtain wall over three floors under a deep soffit; a plain fascia band with SEWA
    banners; red tubular canopy frame on the north side. Ground floor: BAKSO CUANKI PANGERAN (red front, arched door,
    drinks fridge), the deep dark empty shop behind white diamond gates hung with canvases for sale, bench.
    Measured on Street View 2024-05 pano eUAeFISuZsjw8wERQW0A5Q (straight projection, 60 px/m)."""
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 60.0, 3)
    Z = lambda y: round(16.0 - y / 60.0, 3)
    C, G = "concrete_moldy", "plaster_old_white"
    gf, zf = Z(770), Z(690)                                              # fascia band bottom / top
    pn0, pn1 = U(245), U(20)                                             # north pier
    ps0, ps1 = U(786), U(635)                                            # south pier
    gz0, gz1, rec = Z(700), Z(265), 0.85                                 # curtain wall bottom / top, recess depth
    zn, zm, zs = Z(140), Z(100), Z(70)                                   # roof lines (north pier, middle, south pier)
    # ---- upper masses -------------------------------------------------------------------------------------------
    F.bx(0.0, L, -dep, -1.45, gf, zm - 0.3, G)
    F.bx(ps1, pn0, -1.44, -1.42, gz0, gz1, "cafe_interior_dark")          # rooms behind the curtain wall
    F.bx(pn0, L, -dep, 0.0, gf, zn, C)                                   # north pier (solid, lower)
    F.bx(0.0, ps1, -dep, 0.0, gf, zs, C)                                 # south pier
    F.bx(ps1, pn0, -dep, 0.0, gz1, zm, C)                                # head band over the glass
    F.bx(ps1, pn0, -rec, 0.0, zf, gz0, C)                                # sill band
    for (a, b, top) in ((pn0, L, zn), (0.0, ps1, zs), (ps1, pn0, zm)):
        F.bx(a - 0.04, b + 0.04, -0.3, 0.06, top - 0.12, top, "concrete")  # coping
        F.bx(a, b, -dep, 0.0, top, top + 0.02, "roof_flat")
    # recessed curtain wall: aluminium grid, tinted glass, dark rooms; soffit + reveals are the C mass faces
    F.bx(ps1, pn0, -rec - 0.04, -rec, gz0, gz1, "window_glass")
    xs = [250, 312, 375, 437, 500, 562, 625]
    for x in xs:
        F.bx(U(x) - 0.04, U(x) + 0.04, -rec, -rec + 0.12, gz0, gz1, "aluminium_frame")
    for y in (300, 355, 395, 480, 545, 590, 655):
        F.bx(ps1, pn0, -rec, -rec + 0.1, Z(y) - 0.035, Z(y) + 0.035, "aluminium_frame")
    for z0_ in (gz0 + 0.02, Z(395), Z(545)):                             # floor slabs seen through the glass
        F.bx(ps1, pn0, -rec - 0.5, -rec - 0.06, z0_ - 0.25, z0_, "cafe_interior_dark")
    # fascia band + SEWA banners
    F.bx(0.0, L, -0.3, 0.12, gf, zf, C)
    F.bx(0.0, L, 0.1, 0.14, gf - 0.12, gf, "concrete")                  # drip edge
    F.sign(U(440), (gf + zf) / 2 + 0.05, 2.0, 0.62, "ck_sewa_banner", d=0.15)
    F.sign(U(750), Z(718), 1.25, 0.45, "ck_sewa_banner", d=0.15)
    # red tubular canopy frame (north)
    from braga_geo import cylinder
    rz0, rz1, ru0, ru1 = Z(700), Z(630), U(275), U(0)
    for k in range(5):
        u = ru0 + (ru1 - ru0) * k / 4
        F.quad((u - 0.025, 0.15, rz0), (u + 0.025, 0.15, rz0), (u + 0.025, 1.6, rz1), (u - 0.025, 1.6, rz1), (0, 0, 1), "barrier_paint_red", both=True)
    for t in (0.0, 0.5, 1.0):
        zz, dd = rz0 + (rz1 - rz0) * t, 0.15 + 1.45 * t
        F.bx(ru0, ru1, dd - 0.025, dd + 0.025, zz - 0.025, zz + 0.025, "barrier_paint_red")
    # ---- ground floor -------------------------------------------------------------------------------------------
    F.bx(0.0, L, -dep, -4.2, -0.6, gf, G)
    F.bx(0.0, L, -4.2, 0.12, -0.6, 0.0, "concrete")
    F.bx(0.0, L, -4.2, -0.3, gf - 0.05, gf, "cafe_interior_dark")       # dark ceiling
    for uw in (0.0, L - 0.25):
        F.bx(uw, uw + 0.25, -4.2, 0.12, 0.0, gf, C)
    # Cuanki Pangeran: red front, arched door, drinks fridge, sign on the fascia
    cu0, cu1 = U(225), U(120)
    F.skin(cu0, cu1, 0.0, gf, [(cu0 + 0.25, cu1 - 0.25, 0.0, 2.05)], "barrier_paint_red", t=0.33, d=0.08)   # door opening
    F.bx(cu0, cu1, -4.0, -0.25, 0.0, 0.02, "floor_tiles_cream")
    arch_ring(F, (cu0 + cu1) / 2, 2.05, (cu1 - cu0) / 2 - 0.25, (cu1 - cu0) / 2 - 0.1, -0.25, 0.1, "barrier_paint_red", n=12,
              glass="cafe_interior_dark")
    F.bx(cu0 + 0.35, cu1 - 0.35, -2.4, -1.9, 0.0, 1.9, "glass_clear")                         # drinks fridge
    F.bx(cu0 + 0.37, cu1 - 0.37, -2.42, -2.38, 0.1, 1.85, "products_shelf")
    F.sign(U(150), Z(752), 1.5, 1.2, "ck_cuanki_sign", d=0.16)
    F.int_lights.append(F.xf(((cu0 + cu1) / 2, -1.5, gf - 0.3)))
    F.bx(U(120), L - 0.25, -0.25, 0.08, 0.0, gf, C)                     # north corner wall
    F.sign(U(80), 1.9, 0.6, 0.6, "ck_round_red", d=0.1)
    # dark empty shop behind white diamond gates, canvases for sale on the gates and the walk
    sh0, sh1 = U(640), U(225)
    for pu in (U(440),):
        F.bx(pu - 0.25, pu + 0.25, -0.3, 0.12, 0.0, gf, C)
    F.bx(sh0, sh1, -4.18, -4.16, 0.0, gf, "cafe_interior_dark")
    diamond_gate(F, sh0 + 0.1, U(440) - 0.25, 0.0, 2.3, 0.0)
    diamond_gate(F, U(440) + 0.25, sh1 - 0.1, 0.0, 2.3, 0.0)
    paintings(F, sh0 + 0.2, sh1 - 0.2, 2)
    # south: canvases on the pier, bench
    F.bx(0.0, U(640), -0.3, 0.12, 0.0, gf, C)
    paintings(F, 0.2, U(640) - 0.2, 2)
    bu = U(700)
    F.bx(bu - 0.8, bu + 0.8, 0.45, 0.9, 0.42, 0.48, "cafe_wood_top")
    for k in (-0.7, 0.7):
        F.bx(bu + k - 0.04, bu + k + 0.04, 0.5, 0.85, 0.0, 0.42, "metal_dark")
    F.bx(bu - 0.8, bu + 0.8, 0.43, 0.47, 0.48, 0.9, "cafe_wood_top")
    F.uplight(U(440), 0.6, gf)
    return zs


def ionic_column(F, u, d, z0, z1, r=0.32, slot="plaster_white_aged"):
    """Round column: base plinth + torus, shaft, ionic capital block with two scroll volutes."""
    from braga_geo import cylinder
    F.bx(u - r - 0.1, u + r + 0.1, d - r - 0.1, d + r + 0.1, z0, z0 + 0.3, slot)
    cylinder(F.g, u, d, z0 + 0.3, z0 + 0.42, r + 0.06, 20, F.S(slot), xf=F.xf)
    cylinder(F.g, u, d, z0 + 0.42, z1 - 0.45, r, 20, F.S(slot), xf=F.xf, r_top=r * 0.9)
    F.bx(u - r - 0.12, u + r + 0.12, d - r - 0.05, d + r + 0.05, z1 - 0.45, z1 - 0.3, slot)      # echinus
    for s_ in (-1, 1):                                                                       # volute scrolls
        F.bx(u + s_ * (r + 0.02) - 0.11, u + s_ * (r + 0.02) + 0.11, d - r - 0.1, d + r + 0.1, z1 - 0.44, z1 - 0.2, slot)
    F.bx(u - r - 0.15, u + r + 0.15, d - r - 0.15, d + r + 0.15, z1 - 0.18, z1, slot)        # abacus


def balusters(F, u0, u1, d, z0, h, slot, step=0.28):
    """Classical balustrade: plinth, turned (square) balusters, handrail."""
    F.bx(u0, u1, d - 0.15, d + 0.15, z0, z0 + 0.18, slot)
    F.bx(u0 - 0.03, u1 + 0.03, d - 0.17, d + 0.17, z0 + h - 0.14, z0 + h, slot)
    u = u0 + step / 2
    while u < u1:
        F.bx(u - 0.06, u + 0.06, d - 0.06, d + 0.06, z0 + 0.18, z0 + h - 0.14, slot)
        F.bx(u - 0.09, u + 0.09, d - 0.09, d + 0.09, z0 + 0.38, z0 + 0.52, slot)               # belly
        u += step


def quarter_dome_awning(F, uc, w, z0, proj, frame="barrier_paint_red", mesh="cafe_interior_dark", n=10):
    """Red-framed half-round 'shell' awning over a window: ribs on a quarter ellipse, dark mesh between."""
    r = w / 2
    pts = [(uc + r * math.cos(math.pi * k / n), z0 + r * 0.8 * math.sin(math.pi * k / n)) for k in range(n + 1)]
    for (ua, za), (ub, zb) in zip(pts, pts[1:]):                                             # mesh fan to the wall
        F.quad((ua, proj, za), (ub, proj, zb), (ub, 0.0, z0 + (zb - z0) * 1.15), (ua, 0.0, z0 + (za - z0) * 1.15),
               (0, 1, 0.6), mesh, both=True)
        F.quad((ua, proj, za), (ub, proj, zb), (ub, proj - 0.08, zb + 0.06), (ua, proj - 0.08, za + 0.06), (0, 1, 0), frame, both=True)
    F.bx(uc - r - 0.04, uc + r + 0.04, proj - 0.08, proj, z0 - 0.06, z0, frame)


def braga_colonnade(F, s):
    """Jl. Braga east, lot BS3_E_COLONNADE_CORNER (+ old BS3_E_COLUMNS, one building): white neo-classical 1990s
    block - giant ionic columns on the street line carry a deep roof slab (timber soffit, attic band, balustrade with
    urns); centre bay: tall arched stained-glass window under a huge ribbed half-vault hood; wings: three bays each
    with red shell awnings, small cantilevered balconies and grilled windows; first-floor terrace with balustrade and
    a round bay over the ground-floor arcade (food shop, low white walls, railings, planters, clock post).
    Measured on Street View 2024-05 pano 0rOvHb0uKTSnYwoZ09OFhQ (straight projection, 50 px/m; u = L - x / 50)."""
    from braga_geo import cylinder
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 50.0, 3)
    Z = lambda y: round(17.5 - y / 50.0, 3)
    Wt, Sf = "plaster_white_aged", "wood_slats"
    b0, b1 = 0.0, U(125)                                                # building (u); north of b1 = neighbour stack
    z_sof, z_att, z_bal = 12.3, 13.9, 14.9                              # roof soffit, attic top, balustrade top
    zt0, zt1 = Z(720), Z(665)                                           # terrace slab bottom / top
    D = 2.2                                                             # roof / column line out from the wall
    # ---- masses ---------------------------------------------------------------------------------------------------
    F.bx(b0, b1, -dep, -0.3, zt0, z_att, Wt)
    F.bx(b0, b1, -dep, -0.3, z_att, z_att + 0.02, "roof_flat")
    F.bx(b0, b1, -dep, -4.5, -0.6, zt0, Wt)
    # roof slab, timber soffit, attic band, balustrade with urns
    F.bx(b0, b1, -0.3, D + 0.15, z_sof, z_sof + 0.3, Wt)
    F.bx(b0 + 0.05, b1 - 0.05, -0.3, D + 0.1, z_sof - 0.02, z_sof, Sf)
    for k in range(int((b1 - b0) / 1.6)):                               # recessed down-lights in the soffit
        uu = b0 + 0.8 + k * 1.6
        cylinder(F.g, uu, D * 0.6, z_sof - 0.03, z_sof - 0.02, 0.07, 10, F.S("lantern_glass_warm"), xf=F.xf)
    F.bx(b0 - 0.05, b1 + 0.05, D - 0.1, D + 0.25, z_sof, z_att, Wt)     # attic band
    for zz in (z_sof + 0.35, z_att - 0.25):
        F.bx(b0 - 0.08, b1 + 0.08, D + 0.2, D + 0.32, zz - 0.06, zz + 0.06, Wt)   # mouldings
    balusters(F, b0 + 0.3, b1 - 0.3, D + 0.05, z_att, z_bal - z_att, Wt)
    for uu in (b0 + 0.4, U(380), U(670), b1 - 0.4):                     # pedestals + urn finials
        F.bx(uu - 0.25, uu + 0.25, D - 0.2, D + 0.3, z_att, z_bal + 0.1, Wt)
        cylinder(F.g, uu, D + 0.05, z_bal + 0.1, z_bal + 0.55, 0.18, 12, F.S(Wt), xf=F.xf, r_top=0.08)
    # ---- centre bay: arched stained-glass window + ribbed half-vault hood -------------------------------------------
    hc, hr = (U(380) + U(670)) / 2, (U(380) - U(670)) / 2               # hood centre / radius
    hz = Z(300) + 0.4                                                   # springing line of the hood
    n = 16
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        p0 = (hc + hr * math.cos(a0), hz + hr * 0.95 * math.sin(a0))
        p1 = (hc + hr * math.cos(a1), hz + hr * 0.95 * math.sin(a1))
        q0 = (hc + (hr - 0.35) * math.cos(a0), hz + (hr - 0.35) * 0.95 * math.sin(a0))
        q1 = (hc + (hr - 0.35) * math.cos(a1), hz + (hr - 0.35) * 0.95 * math.sin(a1))
        am = (a0 + a1) / 2
        F.quad((p0[0], 0.0, p0[1]), (p1[0], 0.0, p1[1]), (p1[0], D + 0.6, p1[1]), (p0[0], D + 0.6, p0[1]),
               (math.cos(am), 0, math.sin(am)), Wt)                                                  # vault top
        F.quad((q0[0], 0.0, q0[1]), (q1[0], 0.0, q1[1]), (q1[0], D + 0.6, q1[1]), (q0[0], D + 0.6, q0[1]),
               (-math.cos(am), 0, -math.sin(am)), "plaster_dark_grey")                              # ribbed underside
        F.quad((p0[0], D + 0.6, p0[1]), (p1[0], D + 0.6, p1[1]), (q1[0], D + 0.6, q1[1]), (q0[0], D + 0.6, q0[1]),
               (0, 1, 0), Wt)                                                                        # front ring
        for t in (0.25, 0.5, 0.75):                                                                 # ribs
            dd = (D + 0.6) * t
            F.quad((q0[0], dd - 0.04, q0[1]), (q1[0], dd - 0.04, q1[1]), (q1[0] * 0.98 + hc * 0.02, dd + 0.04, q1[1] - 0.06),
                   (q0[0] * 0.98 + hc * 0.02, dd + 0.04, q0[1] - 0.06), (0, 0, -1), Wt, both=True)
    disc_pts = [(hc + (hr - 0.3) * math.cos(math.pi * k / n), hz + (hr - 0.3) * 0.95 * math.sin(math.pi * k / n)) for k in range(n + 1)]
    v = [F.xf((pu, -0.1, pz)) for pu, pz in disc_pts]                                              # wall closing the vault
    add(F.g, v, [tuple(range(len(v)))], F.S("plaster_dark_grey"))     # dark like the ribbed hood underside
    add(F.g, v[::-1], [tuple(range(len(v)))], F.S("plaster_dark_grey"))
    for s_ in (-1, 1):                                                                              # hood side legs
        uu = hc + s_ * (hr - 0.18)
        F.bx(uu - 0.18, uu + 0.18, -0.3, D + 0.6, Z(300) - 1.2, hz, Wt)
    wa, wb, wz0, wz1 = U(655), U(515), Z(645), Z(330)                    # tall arched window
    wc, wr = (wa + wb) / 2, (wb - wa) / 2
    F.skin(wa - 0.3, wb + 0.3, zt1, wz1 + wr, [(wa, wb, wz0, wz1)], Wt, t=0.25, d=0.0)
    F.window(wa, wb, wz0, wz1, "aluminium_frame", cols=4, rows=6, t=0.25, d=0.0, key="CLarch", sill=None,
             glass="window_stained_dark", fw=0.05, lit=True)
    arch_ring(F, wc, wz1, wr, wr + 0.14, 0.0, 0.08, "aluminium_frame", n=14, glass="window_stained_dark")   # fanlight
    for k in range(1, 4):                                                                           # fan glazing bars
        a_ = math.pi * k / 4
        F.quad((wc, 0.03, wz1), (wc + 0.04, 0.03, wz1), (wc + wr * math.cos(a_) + 0.04, 0.03, wz1 + wr * math.sin(a_)),
               (wc + wr * math.cos(a_), 0.03, wz1 + wr * math.sin(a_)), (0, 1, 0), "aluminium_frame", both=True)
    # ---- wings: shell awnings, balconies, grilled windows ---------------------------------------------------------
    for xa, xb in ((175, 300), (285, 380), (405, 500), (675, 750), (780, 855), (865, 945)):
        ua, ub = U(xb), U(xa)
        uc_, w_ = (ua + ub) / 2, ub - ua
        F.window(ua + 0.15, ub - 0.15, Z(480), Z(410), "aluminium_frame", cols=2, rows=1, t=0.25, d=0.0, key="CLw2",
                 sill=None, glass="window_glass", fw=0.05)
        quarter_dome_awning(F, uc_, w_ - 0.1, Z(410), 0.9)
        F.bx(ua, ub, 0.0, 1.05, Z(555), Z(530), Wt)                     # balcony slab
        F.bx(ua, ub, 0.85, 1.05, Z(530), Z(485), Wt)                    # its solid front
        F.bx(ua - 0.03, ub + 0.03, 0.82, 1.08, Z(485), Z(478), "concrete")
        F.bx(ua, ub, 0.0, 1.04, Z(555) - 0.02, Z(555), Sf)               # timber soffit
        F.window(ua + 0.15, ub - 0.15, Z(645), Z(560), "aluminium_frame", cols=2, rows=1, t=0.25, d=0.0, key="CLw1",
                 sill=None, glass="window_glass", fw=0.05)
        F.railing(ua + 0.15, ub - 0.15, Z(645), 0.85, 0.03, "metal_dark", 0.12)       # window grille
    wops = [(U(xb) + 0.15, U(xa) - 0.15, z0, z1) for xa, xb in ((175, 300), (285, 380), (405, 500), (675, 750), (780, 855), (865, 945))
            for z0, z1 in ((Z(480), Z(410)), (Z(645), Z(560)))]
    F.skin(b0, b1, zt1, z_sof, wops + [(wa - 0.3, wb + 0.3, zt1, z_sof)], Wt, t=0.3, d=0.0)
    # ---- giant columns -----------------------------------------------------------------------------------------------
    for x in (168, 390, 762, 978):
        ionic_column(F, U(x), D - 0.25, 0.0, z_sof, r=0.32)
    # ---- first-floor terrace + balustrade + round bay, ground-floor arcade -----------------------------------------
    F.bx(b0, b1, -0.3, D + 0.2, zt0, zt1 - 0.6, Wt)                     # terrace slab (arcade roof)
    F.bx(b0 - 0.05, b1 + 0.05, D + 0.15, D + 0.3, zt0 - 0.1, zt1 - 0.55, Wt)       # its fascia
    balusters(F, b0 + 0.2, b1 - 0.2, D + 0.05, zt1 - 0.6, 0.95, Wt, step=0.3)
    bc = U(890)
    for k in range(10):                                                 # round bay on the terrace
        a0, a1 = math.pi * k / 10, math.pi * (k + 1) / 10
        F.quad((bc + 0.75 * math.cos(a0), D + 0.6 * math.sin(a0) + 0.1, zt1 - 0.6), (bc + 0.75 * math.cos(a1), D + 0.6 * math.sin(a1) + 0.1, zt1 - 0.6),
               (bc + 0.75 * math.cos(a1), D + 0.6 * math.sin(a1) + 0.1, zt1 + 0.35), (bc + 0.75 * math.cos(a0), D + 0.6 * math.sin(a0) + 0.1, zt1 + 0.35),
               (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0), Wt)
    F.bx(b0, b1, -4.5, -4.3, 0.0, zt0, "plaster_old_white")             # shop back wall
    F.bx(b0, b1, -4.5, D + 0.4, -0.6, 0.0, "floor_tiles_cream")
    F.bx(b0, b1, -4.5, -0.3, zt0 - 0.03, zt0, "plaster_white_aged")     # arcade ceiling
    # food shop (centre): glass front, lit counters, red floor
    fs0, fs1 = U(750), U(420)
    F.window(fs0, fs1, 0.1, zt0 - 0.35, "aluminium_frame", cols=4, rows=1, t=0.05, d=-0.3, key="CLshop", sill=None,
             glass="glass_clear", fw=0.06, lit=False)
    F.bx(fs0, fs1, -4.3, -0.35, 0.0, 0.02, "carpet_red")
    F.bx(fs0 + 0.5, fs1 - 0.5, -3.4, -2.8, 0.0, 1.0, "cafe_wood_top")
    F.bx(fs0 + 0.5, fs1 - 0.5, -4.28, -4.0, 0.9, 2.4, "products_shelf")
    F.sign((fs0 + fs1) / 2, zt0 - 0.2, 2.2, 0.35, "cl_shop_sign", d=-0.28)
    F.int_lights += [F.xf(((fs0 + fs1) / 2 + k, -2.0, zt0 - 0.3)) for k in (-2.0, 0.0, 2.0)]
    # side parts: low white walls + railings + planters, parking-rules banner, clock post
    for a, b in ((b0, U(785)), (U(410), b1)):
        F.bx(a + 0.2, b - 0.2, D - 0.6, D - 0.4, 0.0, 0.8, Wt)
        F.railing(a + 0.2, b - 0.2, 0.8, 0.75, D - 0.5, "paint_white_iron", 0.12)
        F.bx(a + 0.2, b - 0.2, D - 1.4, D - 0.6, 0.0, 0.45, "planter_black")
        F.shrubs += [(F.xf((u_, D - 1.0, 0.45)), 0.35) for u_ in [a + 0.6 + 1.1 * k for k in range(int((b - a - 0.8) / 1.1))]]
        F.bx(a, b, -0.3, -0.25, 0.0, zt0, "cafe_interior_dark")
    F.sign(U(298), 1.25, 1.7, 0.6, "cl_parking_rules", d=D - 0.38)
    cu = U(885)
    F.bx(cu - 0.12, cu + 0.12, D + 0.4, D + 0.64, 0.0, 2.0, "metal_dark")
    cylinder(F.g, cu, D + 0.52, 2.0, 2.06, 0.26, 16, F.S("metal_dark"), xf=F.xf)
    F.sign(cu, 2.35, 0.48, 0.48, "cl_clock_face", d=D + 0.65)
    # ---- neighbour stack north of the building (balconies, as seen in the survey) -------------------------------------
    F.bx(b1, L, -dep, -0.3, -0.6, Z(220), "plaster_peeling_white")
    for zz in (3.2, 6.4, 9.6):
        F.bx(b1, L, -0.3, 0.9, zz - 0.25, zz, "plaster_peeling_white")
        F.bx(b1, L, 0.78, 0.9, zz, zz + 1.0, "plaster_peeling_white")
    return z_bal + 0.55


def steel_ribbon(F, u0, u1, z0, z1, d, pane=0.42, rows=3, rust=0.35, broken=0.15):
    """Old steel-framed ribbon window: thin rusty muntins, many small panes, some broken (dark), dirty glass."""
    F.bx(u0, u1, d - 0.32, d - 0.3, z0, z1, "cafe_interior_dark")
    n = max(1, int((u1 - u0) / pane))
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
        for j in range(rows):
            c, e = z0 + (z1 - z0) * j / rows, z0 + (z1 - z0) * (j + 1) / rows
            if F.rnd.random() > broken:
                F.bx(a + 0.015, b - 0.015, d - 0.2, d - 0.19, c + 0.015, e - 0.015, "cafe_roof_glass")
    for k in range(n + 1):
        u = u0 + (u1 - u0) * k / n
        F.bx(u - 0.02, u + 0.02, d - 0.21, d - 0.15, z0, z1, "utility_rust_heavy" if F.rnd.random() < rust else "steel_painted_grey")
    for j in range(rows + 1):
        z = z0 + (z1 - z0) * j / rows
        F.bx(u0, u1, d - 0.21, d - 0.15, z - 0.02, z + 0.02, "steel_painted_grey")


def zinc_awning(F, u0, u1, z_top, depth, drop, rust=True):
    """Corrugated zinc canopy on steel brackets, sloping out over the walk, rusty drip edge."""
    F.quad((u0, 0.0, z_top), (u1, 0.0, z_top), (u1, depth, z_top - drop), (u0, depth, z_top - drop), (0, 0.4, 1), "zinc_corrugated", both=True)
    F.bx(u0, u1, depth - 0.03, depth + 0.02, z_top - drop - 0.2, z_top - drop + 0.02, "utility_rust_heavy" if rust else "zinc_corrugated")
    u = u0 + 0.3
    while u < u1:
        F.quad((u - 0.02, 0.0, z_top - 0.45), (u + 0.02, 0.0, z_top - 0.45), (u + 0.02, depth - 0.1, z_top - drop - 0.02),
               (u - 0.02, depth - 0.1, z_top - drop - 0.02), (1, 0, 0), "metal_dark", both=True)
        u += 2.2


def folding_gate(F, u0, u1, z0, z1, d, slot="steel_painted_grey"):
    """Pintu harmonika: vertical channels + X lattice."""
    n = max(2, int((u1 - u0) / 0.11))
    for k in range(n + 1):
        u = u0 + (u1 - u0) * k / n
        F.bx(u - 0.015, u + 0.015, d - 0.03, d + 0.03, z0, z1, slot)
    for zb in (z0 + 0.3, z0 + 1.0, z0 + 1.7):
        for k in range(n):
            a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
            F.quad((a, d + 0.035, zb), (a + 0.015, d + 0.035, zb), (b + 0.015, d + 0.035, zb + 0.35), (b, d + 0.035, zb + 0.35),
                   (0, 1, 0), slot, both=True)


def braga_longrow(F, s):
    """Jl. Braga east, lot BS3_E_GLASSBLOCK_ROW (39 m): a worn 1930s two-storey shop row - mouldy white attic band with
    rhombus ornaments and small vents, recessed steel ribbon windows (rusty, broken panes) along the upper floor, three
    newer white-framed windows at the north end; a long corrugated zinc canopy on brackets; ground floor: folding
    grille shop with neon, a dark glass shop, a graffiti-covered shutter, boarded unit, tall white timber doors and the
    painters' gallery corner with canvases everywhere. Behind the south half: the tall mouldy rear block.
    Measured on Street View 2024-05 panos F4CTuVXp3gS0WEkzh2u3Nw / 3WuKQvoDe9hE_kALp6bCnw / _YqO_EgZ8MRLBYtfxYbpZg
    (straight projections, 50 px/m; u = L - x / 50)."""
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 50.0, 3)
    W, G = "plaster_peeling_white", "plaster_old_white"
    gf, z_sl, z_par = 3.45, 4.2, 7.35                                   # ground-floor head, upper floor, parapet top
    F.bx(0.0, L, -dep, -0.6, z_sl, z_par, G)
    F.bx(0.0, L, -dep, -0.6, z_par, z_par + 0.02, "roof_flat")
    F.bx(0.0, L, -dep, -5.2, -0.6, z_sl, G)
    F.bx(0.0, U(930), -dep, -7.5, z_par, 13.5, "concrete_moldy")        # tall rear block (south half)
    F.bx(0.0, U(930), -dep, -7.5, 13.5, 13.52, "roof_flat")
    # upper floor: wall + attic band, ribbon windows recessed 0.3
    rib = [(U(940), U(280), 4.45, 5.65)]
    rib_s = [(U(1957) + 0.3, U(1000), 4.45, 5.65)]
    nw = [(U(x + 45), U(x), 4.6, 5.4) for x in (105, 150, 195)]          # north-end white windows
    F.skin(0.0, L, z_sl, 5.85, rib + rib_s + nw, W, t=0.3, d=0.0)
    for (a, b, z0, z1) in rib + rib_s:
        steel_ribbon(F, a, b, z0, z1, 0.0)
    for (a, b, z0, z1) in nw:
        F.window(a, b, z0, z1, "window_frame_white", cols=1, rows=1, t=0.3, d=0.0, key="LRn", sill="concrete", fw=0.06)
        F.bx(a - 0.08, b + 0.08, 0.0, 0.3, z1 + 0.08, z1 + 0.14, "concrete")
    F.bx(-0.05, L + 0.05, -0.3, 0.18, 5.85, z_par - 0.15, W)             # attic band
    F.bx(-0.08, L + 0.08, -0.3, 0.24, z_par - 0.15, z_par, "concrete_stained")   # coping
    F.bx(-0.05, L + 0.05, 0.12, 0.2, 5.82, 5.9, "concrete_stained")       # drip moulding
    u = 1.6
    while u < L - 0.8:                                                  # rhombus ornaments + vents
        r = 0.22
        F.quad((u - r, 0.19, 6.55), (u, 0.19, 6.55 - r), (u + r, 0.19, 6.55), (u, 0.19, 6.55 + r), (0, 1, 0), "concrete_stained")
        F.quad((u - r, 0.19, 6.55), (u, 0.19, 6.55 + r), (u, 0.3, 6.55), (u, 0.3, 6.55), (-1, 1, 1), "concrete_stained", both=True)
        F.quad((u, 0.19, 6.55 - r), (u + r, 0.19, 6.55), (u, 0.3, 6.55), (u, 0.3, 6.55), (1, 1, -1), "concrete_stained", both=True)
        F.bx(u + 1.1, u + 1.35, 0.17, 0.19, 6.05, 6.17, "cafe_interior_dark")     # small vents
        u += 3.3
    F.pipe(U(270), 0.0, z_par, 0.15, "steel_painted_grey")              # downpipe
    F.bx(U(585), U(575), 0.1, 0.16, 4.2, 6.2, "utility_rust_heavy")     # rusty pipe
    # zinc canopy along the front (north part slightly higher)
    zinc_awning(F, U(940), U(280), gf + 0.55, 1.5, 0.45)
    zinc_awning(F, 0.2, U(950), gf + 0.6, 1.6, 0.5)
    # ---- ground floor units -----------------------------------------------------------------------------------------
    F.bx(0.0, L, -5.2, 0.12, -0.6, 0.0, "concrete")
    F.bx(0.0, L, -5.2, -0.3, gf, gf + 0.05, "cafe_interior_dark")
    piers = [U(x) for x in (95, 235, 295, 565, 945, 1105, 1390, 1650, 1957)] + [L]
    for pu in piers:
        F.bx(max(0.0, pu - 0.18), min(L, pu + 0.18), -0.3, 0.1, 0.0, z_sl, W)
    F.skin(0.0, L, gf, z_sl, [], W, t=0.3, d=0.0)                       # fascia over the shops
    # north end: folding grille shop with red neon
    a, b = U(235), U(95)
    F.bx(a, b, -4.0, -3.98, 0.0, gf, "cafe_interior_dark")
    folding_gate(F, a + 0.15, b - 0.15, 0.0, gf - 0.2, -0.1)
    F.sign((a + b) / 2, gf - 0.12, b - a - 0.4, 0.2, "lr_neon_red", d=0.12)
    # dark glass shop
    a, b = U(565), U(295)
    F.bx(a, b, -4.5, -4.48, 0.0, gf, "plaster_old_white")
    F.bx(a, b, -4.5, -0.3, 0.0, 0.02, "floor_tiles_cream")
    F.window(a + 0.2, b - 0.2, 0.1, gf - 0.3, "aluminium_frame", cols=3, rows=1, t=0.05, d=-0.25, key="LRg", sill=None,
             glass="window_glass", fw=0.06, lit=False)
    F.bx(b - 0.6, b - 0.4, -0.3, 0.05, 0.0, gf, "paint_green_aged")
    F.int_lights.append(F.xf(((a + b) / 2, -2.5, gf - 0.3)))
    # graffiti roll shutter + canvases
    a, b = U(945), U(565)
    F.shutter(a + 0.1, b - 0.1, 0.0, gf - 0.25, "shutter_braga_grey", rust=0.6)
    F.bx(a + 0.4, b - 0.4, -0.135, -0.13, 0.4, gf - 0.6, "graffiti_tags")
    paintings(F, a + 0.3, a + 4.5, 1)
    # boarded unit (plywood)
    a, b = U(1105), U(945)
    F.bx(a + 0.1, b - 0.1, -0.2, -0.15, 0.0, gf - 0.2, "wood_slats")
    F.bx(a + 0.1, b - 0.1, -0.15, -0.14, 1.2, 1.6, "graffiti_tags")
    # tall white timber doors
    a, b = U(1390), U(1105)
    F.bx(a, b, -0.62, -0.6, 0.0, gf, "cafe_interior_dark")
    n = 3
    for k in range(n):
        p_, q_ = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
        F.bx(p_ + 0.04, q_ - 0.04, -0.2, -0.12, 0.0, gf - 0.25, "plaster_white_aged")
        F.bx(p_ + 0.2, q_ - 0.2, -0.12, -0.1, 0.4, 1.4, "plaster_white_aged")
        F.bx(p_ + 0.2, q_ - 0.2, -0.12, -0.1, 1.7, gf - 0.5, "plaster_white_aged")
    # painters' gallery (south end): open front, canvases on walls and walk
    a, b = U(1957), U(1390)
    F.bx(a, b, -4.5, -4.48, 0.0, gf, "plaster_old_white")
    F.bx(a, b, -4.5, -0.3, 0.0, 0.02, "floor_tiles_cream")
    paintings(F, a + 0.2, b - 0.2, 2)
    F.int_lights.append(F.xf(((a + b) / 2, -2.0, gf - 0.3)))
    F.uplight(U(700), 1.7, gf)
    return 13.5


def tiramisusu_v2(F, s):
    """Tiramisusu by Chocomory (Jl. Braga west, lot BS3_W_SNOW_MOUNTAIN), rebuilt 2026-10-16 from a straight Street View
    projection (pano 9KiOTSB5K_oZ-5FgzGGJeA 2024-05, 50 px/m; u = L - x / 50, z = 22.5 - y / 50): teal 3-storey front,
    central tower between two fins with an inverted-trapezoid bulb light box, 'Cold, Creamy, Crunchy' box and the big
    Snow Mountain billboard on top (to 22 m); wide Tiramisusu banner over the entrance canopy (layered yellow ceiling,
    bulbs), arched 'Makin Sombong' sign, steps up into the lit shop, black slat screens left / right, cookie face signs,
    teal columns, heritage lamp with flower baskets, bench, bin."""
    from braga_geo import cylinder
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 50.0, 3)
    Z = lambda y: round(22.5 - y / 50.0, 3)
    T = "paint_teal"
    e0, e1 = U(480), U(150)                                             # entrance bay
    zc0, zc1 = Z(970), Z(870)                                           # canopy ceiling / top
    # ---- masses ------------------------------------------------------------------------------------------------------
    C = "concrete_moldy"                                                # flanks / back: bare rendered concrete
    F.bx(0.0, L, -dep, -1.6, zc1, Z(455), C)
    F.bx(0.0, L, -1.6, -0.6, zc1, Z(455), T)
    F.bx(U(650), U(110), -dep, -1.6, Z(455), Z(395), C)                 # taller middle
    F.bx(U(650), U(110), -1.6, -0.6, Z(455), Z(395), T)
    F.bx(0.0, L, -dep, -0.6, Z(455), Z(455) + 0.02, "roof_flat")
    F.bx(0.0, L, -dep, -4.0, -0.6, zc1, C)
    for uw, a in ((0.0, e0), (e1, L)):
        F.bx(uw, a, -4.0, -0.6, -0.6, zc1, T)
    # ---- upper floors: slat screens on dark recesses left / right, windows behind the tower ----------------------------
    for a, b in ((U(650), U(545)), (U(80), L)):
        F.bx(a, b, -0.62, -0.6, zc1, Z(455), "cafe_interior_dark")
        u = a + 0.05
        while u < b - 0.04:
            F.bx(u, u + 0.045, -0.45, -0.38, zc1 + 0.1, Z(460), "metal_dark")
            u += 0.13
        for zz in (zc1 + 0.05, Z(665), Z(460)):
            F.bx(a, b, -0.6, -0.3, zz - 0.1, zz + 0.1, T)
    for a, b in ((U(545), U(510)), (U(110), U(80))):                    # teal columns full height
        F.bx(a, b, -0.6, 0.15, 0.0, Z(455), T)
    F.bx(U(470), U(185), -0.62, -0.6, Z(600), Z(470), "window_glass")    # windows behind the tower
    for x in (300, 370):
        F.bx(U(x) - 0.04, U(x) + 0.04, -0.6, -0.52, Z(600), Z(470), "aluminium_frame")
    # ---- tower: fins, inverted-trapezoid bulb box, cold box, billboard ---------------------------------------------------
    for a, b in ((U(510), U(470)), (U(185), U(120))):
        F.bx(a, b, -0.6, 1.0, Z(670), Z(320), T)
    za, zb = Z(670), Z(445)                                             # sloped canopy: wall edge (low) .. front edge (high)
    top0, top1, bot0, bot1 = U(480), U(185), U(410), U(225)
    D0, D1 = 0.15, 1.45                                                 # projection at the low / high edge
    # user 2026-10-16: the dotted panel is a canopy with small hanging lamps, not dots stuck on a wall. The underside
    # slopes from the wall (z za) up and out to the cold box (z zb, 1.45 m out); bulbs hang under it on short cords.
    F.quad((bot0, D0, za), (bot1, D0, za), (top1, D1, zb), (top0, D1, zb), (0, D1 - D0, -(zb - za)), T)       # underside
    F.quad((bot0, D0, za + 0.12), (bot1, D0, za + 0.12), (top1, D1, zb + 0.12), (top0, D1, zb + 0.12), (0, -1, 1), T)  # top
    for (pb, pt) in ((bot0, top0), (bot1, top1)):                       # side cheeks (triangular)
        F.quad((pb, D0, za), (pt, D1, zb), (pt, D1, zb + 0.12), (pb, D0, za + 0.12), (pb - (bot0 + bot1) / 2, 0, 0), T, both=True)
        F.quad((pb, -0.6, za), (pb, D0, za), (pt, D1, zb), (pt, -0.6, zb), (pb - (bot0 + bot1) / 2, 0, 0), T, both=True)
    F.bx(bot0, bot1, -0.6, D0, za - 0.25, za + 0.12, T)                 # bottom edge beam on the wall
    for k in range(6):                                                  # bulbs on cords under the sloped canopy
        t = (k + 0.5) / 6
        zz, dd = za + (zb - za) * t, D0 + (D1 - D0) * t
        ua, ub = bot0 + (top0 - bot0) * t, bot1 + (top1 - bot1) * t
        lo, hi = min(ua, ub), max(ua, ub)
        n = max(1, int((hi - lo - 0.3) / 0.42))
        for j in range(n + 1):
            uu = lo + 0.15 + j * (hi - lo - 0.3) / n
            F.bx(uu - 0.006, uu + 0.006, dd - 0.006, dd + 0.006, zz - 0.18, zz, "cable_black")     # cord
            cylinder(F.g, uu, dd, zz - 0.3, zz - 0.18, 0.045, 8, F.S("cafe_bulb_warm"), xf=F.xf, r_top=0.03)
    F.bx(U(485), U(180), 0.0, 1.5, Z(445), Z(355), T)                   # cold box
    F.sign((U(485) + U(180)) / 2, (Z(445) + Z(355)) / 2, U(180) - U(485) - 0.1, Z(355) - Z(445) - 0.1, "tira_cold_box", d=1.51)
    bb0, bb1, bz0, bz1 = U(495), U(195), Z(390), Z(30)                  # billboard on a steel frame
    F.bx(bb0 - 0.1, bb1 + 0.1, 0.25, 0.75, bz0, bz1 - 0.3, T)
    for k in range(6):                                                  # curved top edge (raised ends)
        a, b = bb0 + (bb1 - bb0) * k / 6, bb0 + (bb1 - bb0) * (k + 1) / 6
        h = 0.45 * ((2 * (k + 0.5) / 6 - 1) ** 2)
        F.bx(a - 0.1 * (k == 0), b + 0.1 * (k == 5), 0.25, 0.75, bz1 - 0.3, bz1 - 0.3 + h + 0.15, T)
    F.sign((bb0 + bb1) / 2, (bz0 + bz1 - 0.3) / 2, bb1 - bb0 - 0.3, bz1 - bz0 - 0.6, "tira_snow_billboard", d=0.76)
    F.uplight((bb0 + bb1) / 2, 1.6, bz0)
    # ---- main banner (cut-out top: product shapes are part of the print) --------------------------------------------------
    F.bx(U(565), U(85), 0.05, 0.4, Z(835), Z(640), "metal_dark")
    F.sign((U(565) + U(85)) / 2, (Z(835) + Z(640)) / 2, U(85) - U(565), Z(640) - Z(835), "tira_banner_main", d=0.42)
    F.uplight((U(565) + U(85)) / 2, 0.9, Z(835))
    # ---- canopy, arched sign, layered yellow ceiling + bulbs -------------------------------------------------------------
    # canopy (user 2026-10-16 'tiramisu aneh': was a 2 m solid block): thin teal beam with rafters, like the photo
    F.bx(U(600), U(90), 1.2, 1.5, zc1 - 0.55, zc1 - 0.05, T)                     # front beam
    F.bx(U(600), U(90), -0.6, 1.5, zc1 - 0.12, zc1 - 0.05, T)                     # thin roof plate
    for x in range(110, 600, 75):                                                 # rafters
        F.bx(U(x) - 0.07, U(x) + 0.07, -0.6, 1.2, zc1 - 0.45, zc1 - 0.12, T)
    ac, ar = (U(400) + U(210)) / 2, (U(210) - U(400)) / 2
    for k in range(8):                                                  # arched sign panel
        a0, a1 = math.pi * k / 8, math.pi * (k + 1) / 8
        p0 = (ac - ar * math.cos(a0), Z(875) + 0.25 * math.sin(a0))
        p1 = (ac - ar * math.cos(a1), Z(875) + 0.25 * math.sin(a1))
        F.quad((p0[0], 1.56, Z(875) - 0.55), (p1[0], 1.56, Z(875) - 0.55), (p1[0], 1.56, p1[1] + 0.25), (p0[0], 1.56, p0[1] + 0.25), (0, 1, 0), T)
    F.bx(ac - ar, ac + ar, 0.6, 1.55, Z(875) - 0.6, Z(875) - 0.5, T)              # arched sign hood underside
    F.sign(ac, Z(875) - 0.12, 2 * ar - 0.3, 0.45, "tira_makin_arch", d=1.58)
    for k in range(5):                                                  # layered yellow ceiling
        zz = zc0 + k * 0.13
        F.bx(e0 + 0.1 + k * 0.1, e1 - 0.1 - k * 0.1, -3.6 + k * 0.7, 1.3, zz, zz + 0.09, "paint_yellow")
        u = e0 + 0.35 + k * 0.1
        while u < e1 - 0.35:
            cylinder(F.g, u, 1.15 - k * 0.05, zz - 0.07, zz, 0.035, 8, F.S("cafe_bulb_warm"), xf=F.xf)
            u += 0.32
    F.int_lights += [F.xf((e0 + 1.5, -1.0, zc0 - 0.3)), F.xf((e1 - 1.5, -1.0, zc0 - 0.3))]
    # ---- entrance: recess, stone walls, steps, shop glass, green door ----------------------------------------------------
    F.bx(e0, e1, -4.0, 0.15, -0.6, 0.0, "plaster_grey")
    for uw in (e0, e1 - 0.15):
        F.bx(uw, uw + 0.15, -4.0, -0.6, 0.0, zc0, "stone_blocks_light")
    for k in range(4):
        F.bx(U(390), U(210), -1.2 - k * 0.32, 0.15 - k * 0.32 * (k > 0), 0.0, 0.16 * (k + 1), "granite_dark")
    F.bx(U(430), U(170), -9.0, -3.9, 0.6, 0.62, "floor_tiles_cream")                  # shop floor (raised)
    F.bx(U(430), U(170), -9.0, -8.9, 0.6, zc0, "cafe_wall_beige")
    F.bx(U(430), U(170), -9.0, -3.9, zc0 - 0.05, zc0, "plaster_white_aged")
    for k in range(3):                                                                # shelves / display tables inside
        F.bx(U(410), U(190), -8.85, -8.5, 0.62, 2.6, "products_shelf") if k == 0 else             F.bx(U(380) + k * 0.3, U(220) - k * 0.3, -7.6 + k * 1.3, -6.9 + k * 1.3, 0.62, 1.5, "cafe_wood_top")
    F.window(U(430), U(170), 0.62, zc0 - 0.05, "aluminium_frame", cols=4, rows=1, transom=[zc0 - 0.6], t=0.05, d=-3.85,
             key="TIRAshop", sill=None, glass="glass_clear", fw=0.06, lit=False)
    F.int_lights += [F.xf(((U(430) + U(170)) / 2 + k, -6.5, zc0 - 0.3)) for k in (-1.5, 1.5)]
    F.bx(U(470), U(430), -3.9, -3.7, 0.6, 2.8, "sign_green")            # green service door
    F.int_lights.append(F.xf(((e0 + e1) / 2, -3.0, zc0 - 0.3)))
    # ---- side bays: black slat screens, cookie faces, round sign, side door, gate -----------------------------------------
    for a, b in ((U(650), U(545)), (U(80), L)):
        F.bx(a, b, -0.62, -0.6, 0.0, zc1, "cafe_interior_dark")
        u = a + 0.05
        while u < b - 0.04:
            F.bx(u, u + 0.045, -0.45, -0.38, 0.0, zc0 - 0.2, "metal_dark")
            u += 0.13
    F.sign(U(25), Z(470), 1.0, 1.0, "tira_cookie_sign", d=0.05)
    F.sign(U(25), Z(640), 1.0, 1.0, "tira_cookie_sign", d=0.05)
    F.sign(U(45), Z(950), 1.4, 0.7, "tira_cold_round", d=0.05)
    F.bx(U(130), U(110), -0.6, -0.4, 0.0, 2.3, "plaster_white_aged")    # white side door
    # ---- street furniture: heritage lamp with baskets, bench, green bin -------------------------------------------------
    heritage_lamp(F, U(70), 1.8)
    F.bx(U(60) - 0.7, U(60) + 0.7, 0.4, 0.8, 0.42, 0.48, "cafe_wood_top")
    for k in (-0.6, 0.6):
        F.bx(U(60) + k - 0.04, U(60) + k + 0.04, 0.45, 0.75, 0.0, 0.42, "metal_dark")
    F.bx(U(175) - 0.2, U(175) + 0.2, 0.3, 0.7, 0.0, 0.9, "sign_green")
    cylinder(F.g, U(330), 0.6, 0.0, 0.9, 0.12, 12, F.S("train_stainless"), xf=F.xf)
    return Z(30)


def jumuso_v2(F, s):
    """JUMUSO (Jl. Braga west, lot BS3_W_TEAL_SHOP), rebuilt 2026-10-16 from a straight Street View projection (pano
    qj4nFF28bVuR3ZXVDzqPVg 2024-05, 60 px/m; u = L - x / 60, z = 13 - y / 60): mint two-storey block, three bays on
    asymmetric piers with capitals; tall white-framed multi-pane windows under deep hoods; two stacked cantilever roof
    slabs; a projecting canopy box over the entrance carrying big white JUMUSO letters; shop windows + glass doors
    with the bright store behind; round logo sign, heritage lamp, bench."""
    L, dep = s["length"], s.get("depth", 16.0)
    U = lambda x: round(L - x / 60.0, 3)
    Z = lambda y: round(13.0 - y / 60.0, 3)
    M = "paint_mint"
    gf = Z(600)
    piers = [(U(135), U(95)), (U(355), U(310)), (U(540), U(480))]
    bays = [(U(95), L), (U(310), U(135)), (U(480), U(355))]          # left / centre / right (viewer)
    hollow_shell(F, L, dep, gf, Z(215), M)
    mart_interior(F, 0.3, L - 0.3, 10.0, gf - 0.25, brand="jumuso", door="left")
    F.bx(0.0, U(540), -dep, -0.3, -0.6, Z(300), M)                    # end bay behind the right pier
    # ---- piers with capitals, bands -----------------------------------------------------------------------------------
    for a, b in piers:
        F.bx(a, b, -0.3, 0.3, 0.0, Z(300), M)
        F.bx(a - 0.06, b + 0.06, -0.3, 0.38, Z(370), Z(335), M)            # upper capital
        F.bx(a - 0.06, b + 0.06, -0.3, 0.38, gf + 0.05, gf + 0.3, M)       # lower capital
    F.bx(U(585), L + 0.05, -0.3, 0.35, gf - 0.65, gf, M)                  # lintel band over the shops
    F.bx(U(585), L + 0.05, -0.3, 0.25, Z(335), Z(300), M)                 # band under the slabs
    # ---- upper windows: white frames, 4 x 3 panes + transom, deep hoods ------------------------------------------------
    wz0, wz1 = Z(555), Z(385)
    ops = []
    for (a, b) in bays:
        a_, b_ = a + 0.08, min(b, L - 0.05) - 0.08
        ops.append((a_, b_, wz0, wz1))
        F.window(a_, b_, wz0, wz1, "window_frame_white", cols=max(3, int((b_ - a_) / 0.6)), rows=3, t=0.3, d=0.0,
                 key=f"JU{a:.1f}", sill=M, glass="window_glass", fw=0.05, transom=[wz1 - 0.55])
        F.bx(a - 0.1, min(b, L) + 0.05, -0.3, 0.75, wz1 + 0.05, Z(335), M)                      # hood box
        F.bx(a - 0.1, min(b, L) + 0.05, 0.7, 0.78, wz1 - 0.08, Z(335), M)
    F.skin(0.0, U(540), gf, Z(300), ops, M, t=0.3, d=0.0)
    # ---- stacked cantilever slabs ---------------------------------------------------------------------------------------
    F.bx(U(585), L + 0.1, -0.3, 0.95, Z(300), Z(255), M)
    F.bx(U(585), L + 0.1, -0.3, 0.85, Z(255), Z(215), M)
    F.bx(U(585) - 0.05, L + 0.15, -0.3, 1.15, Z(215), Z(185), M)
    F.bx(U(585) - 0.05, L + 0.15, 1.1, 1.17, Z(225), Z(185), "concrete_stained")
    # ---- canopy box + JUMUSO letters -----------------------------------------------------------------------------------
    cb0, cb1 = U(420), U(90)
    F.bx(cb0, cb1, -0.3, 1.25, Z(560), Z(515), M)
    F.bx(cb0, cb1, 1.2, 1.27, Z(565), Z(515), M)
    F.letters.append(("JUMUSO", F.xf(((U(405) + U(180)) / 2, 1.05, Z(515) + 0.02)), F.N, 0.72, 0.1, "plaster_white_aged",
                      "C:/Windows/Fonts/arialbd.ttf"))
    F.uplight((U(405) + U(180)) / 2, 1.3, Z(515))
    # ---- ground floor: shop windows, glass doors -----------------------------------------------------------------------
    for (a, b), key in zip(bays, ("L", "C", "R")):
        b = min(b, L - 0.05)
        if key == "C":
            F.window(a + 0.05, b - 0.05, 0.05, gf - 0.7, "aluminium_frame", cols=2, rows=1, transom=[gf - 1.3], d=0.0, t=0.28,
                     key="JD", sill=None, glass="glass_clear", fw=0.07, lit=False)
            for uu in ((a + b) / 2 - 0.1, (a + b) / 2 + 0.1):
                F.bx(uu - 0.02, uu + 0.02, -0.22, -0.16, 0.9, 1.4, "train_stainless")
        else:
            F.window(a + 0.05, b - 0.05, 0.3, gf - 0.7, "aluminium_frame", cols=2, rows=1, transom=[gf - 1.3], d=0.0, t=0.28,
                     key=f"JW{key}", sill=None, glass="glass_clear", fw=0.07, lit=False)
            F.bx(a, b, -0.3, 0.05, 0.0, 0.3, M)
    F.skin(0.0, L, 0.0, gf, [(a + 0.05, min(b, L - 0.05) - 0.05, 0.0 if i == 1 else 0.3, gf - 0.7) for i, (a, b) in enumerate(bays)],
           M, t=0.3, d=0.0)
    F.sign(U(25), 2.4, 0.8, 0.8, "jumuso_round", d=0.32)
    heritage_lamp(F, U(105), 1.7)
    F.bx(U(470) - 0.8, U(470) + 0.8, 0.6, 1.0, 0.0, 0.42, "metal_dark")
    F.bx(U(470) - 0.8, U(470) + 0.8, 0.62, 0.98, 0.42, 0.48, "cafe_wood_top")
    F.bx(U(470) - 0.8, U(470) + 0.8, 0.95, 1.0, 0.48, 0.9, "cafe_wood_top")
    return Z(185)


# ---------------------------------------------------------------------------------- 2026-10-16 measured facades
# User 2026-10-16: model every Braga building Tiramisu -> Suniaraja, no renders until done. Each lot carries
# s["m"] = {"ppm": .., "zt": .., "els": [...]}: elements in PIXELS of its straight Street View projection
# (data/references/photos/braga_culture_sv/measure/facade_<lot>_albedo.png, sv_facade.py; u = L - x / ppm,
# z = zt - y / ppm; x0 < x1 and y0 < y1 in the image, i.e. x0 = viewer's left). Depths (d) are metres out from the
# wall line (+ = street). Element kinds:
#   mass   [x0, x1, ytop] (+slot, back)      building block from the ground to ytop, body set back 0.3
#   box    [x0, x1, y0, y1, d0, d1] (+slot)   any slab / fin / band / ledge / parapet / balcony front
#   win    [x0, x1, y0, y1] (+cols, rows, frame, glass, rec, sill, transom) framed window in an opening
#   ribbon [x0, x1, y0, y1] (+pane, rows)    old rusty steel ribbon window
#   louvre [x0, x1, y0, y1]                  aluminium louvre window
#   gblock [x0, x1, y0, y1]                  glass-block panel
#   shop   [x0, x1, y0, y1] (+back, fit, lit, frame)   glazed shop with interior
#   open   [x0, x1, y0, y1] (+back, fit)              open shop front (no glass), interior + counter
#   shutter[x0, x1, y0, y1] (+slot, tags)    rolling shutter
#   gate   [x0, x1, y0, y1] (+diamond)       white iron gate
#   fgate  [x0, x1, y0, y1]                  folding harmonica gate
#   doors  [x0, x1, y0, y1] (+n, slot)       tall timber doors
#   sign   [x0, x1, y0, y1] (+mat, d, box)   flat sign / banner (texture); box = backing slot
#   awning [x0, x1, y_top] (+kind fabric|zinc|slab, depth, drop, slot)
#   rail   [x0, x1, y_bottom, h_m] (+d, slot)
#   col    [x, y0, y1] (+r, d, slot)          round column
#   lamp   [x] (+d)                          heritage lamp post on the walk
#   paint  [x0, x1] (+rows)                  canvases for sale
#   plant  [x0, x1] (+d)                     planter boxes with shrubs
#   ac     [x, y]                            split AC unit
#   letters[x0, x1, y_bottom, size_m] (+text, slot, font, d)

def measured(F, s):
    from braga_geo import cylinder
    m = s["m"]
    L, dep, ppm, zt = s["length"], s.get("depth", 14.0), m["ppm"], m["zt"]
    U = lambda x: L - x / ppm
    Z = lambda y: zt - y / ppm
    W = m.get("wall", "plaster_old_white")
    top = 0.0
    ops = []                                                            # openings punched into the wall skins
    for e in m["els"]:
        if e[0] in ("win", "ribbon", "louvre", "gblock", "shop", "open", "shutter", "gate", "fgate", "doors"):
            ops.append((U(e[2]), U(e[1]), Z(e[4]), Z(e[3])))
    floor = 0.0
    for e in m["els"]:
        k, a = e[0], e[1:]
        o = a[-1] if a and isinstance(a[-1], dict) else {}
        if k == "mass":
            u0, u1, z1 = U(a[1]), U(a[0]), Z(a[2])
            sl = o.get("slot", W)
            F.bx(u0, u1, -dep, -0.6, -0.6, z1, o.get("back", "concrete_moldy"))
            F.bx(u0, u1, -0.6, -0.3, -0.6, z1, sl)                      # front zone (behind the skin)
            F.bx(u0, u1, -dep, -0.3, z1, z1 + 0.02, "roof_flat")
            mine = [q for q in ops if q[0] >= u0 - 0.01 and q[1] <= u1 + 0.01]
            F.skin(u0, u1, -0.6, z1, mine, sl, t=0.3, d=0.0)
            for (p0, p1, q0, q1) in mine:                               # dark rooms behind upper openings
                if q0 > 2.0:
                    F.bx(p0, p1, -0.62, -0.6, q0, q1, "cafe_interior_dark")
            top = max(top, z1)
        elif k == "box":
            F.bx(U(a[1]), U(a[0]), a[4], a[5], Z(a[3]), Z(a[2]), o.get("slot", W))
            top = max(top, Z(a[2]))
        elif k == "win":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            F.window(u0, u1, z0, z1, o.get("frame", "aluminium_frame"), cols=o.get("cols", max(1, int((u1 - u0) / 0.8))),
                     rows=o.get("rows", 1), t=0.3, d=0.0, key=f"M{u0:.1f}{z0:.1f}", sill=o.get("sill", "concrete"),
                     glass=o.get("glass", "window_glass"), fw=o.get("fw", 0.05), broken=o.get("broken", 0.05),
                     transom=[z1 - o["transom"]] if o.get("transom") else None)
        elif k == "ribbon":
            steel_ribbon(F, U(a[1]), U(a[0]), Z(a[3]), Z(a[2]), 0.0, pane=o.get("pane", 0.42), rows=o.get("rows", 3))
        elif k == "louvre":
            louvre_window(F, U(a[1]), U(a[0]), Z(a[3]), Z(a[2]), 0.0)
        elif k == "gblock":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            F.bx(u0, u1, -0.22, -0.18, z0, z1, "glass_block")
            for kk in range(1, int((u1 - u0) / 0.2)):
                F.bx(u0 + kk * 0.2 - 0.01, u0 + kk * 0.2 + 0.01, -0.18, -0.16, z0, z1, "concrete")
            for kk in range(1, int((z1 - z0) / 0.2)):
                F.bx(u0, u1, -0.18, -0.16, z0 + kk * 0.2 - 0.01, z0 + kk * 0.2 + 0.01, "concrete")
        elif k in ("shop", "open"):
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            back = o.get("back", 6.0)
            F.bx(u0, u1, -back, -back + 0.1, z0, z1 + 0.3, o.get("interior", "cafe_wall_beige"))
            F.bx(u0, u1, -back, -0.3, z0 - 0.02, z0 + 0.01, o.get("floor", "floor_tiles_cream"))
            F.bx(u0, u1, -back, -0.3, z1 + 0.25, z1 + 0.3, "plaster_white_aged")
            for uw in (u0 - 0.1, u1):
                F.bx(uw, uw + 0.1, -back, -0.3, z0, z1 + 0.3, o.get("interior", "cafe_wall_beige"))
            fit = o.get("fit", "products_shelf")
            if fit == "cafe":                                           # tables + chairs
                for kk in range(max(1, int((u1 - u0) / 1.6))):
                    uu = u0 + 0.8 + kk * 1.6
                    cylinder(F.g, uu, -back / 2, z0, z0 + 0.72, 0.04, 8, F.S("metal_dark"), xf=F.xf)
                    F.bx(uu - 0.35, uu + 0.35, -back / 2 - 0.35, -back / 2 + 0.35, z0 + 0.72, z0 + 0.76, "cafe_wood_top")
                    for sd in (-0.55, 0.55):
                        F.bx(uu - 0.2, uu + 0.2, -back / 2 + sd - 0.2, -back / 2 + sd + 0.2, z0 + 0.42, z0 + 0.46, "cafe_wood_top")
                F.bx(u0 + 0.3, u1 - 0.3, -back + 0.1, -back + 0.6, z0, z0 + 1.05, "cafe_wood_top")
            elif fit:
                F.bx(u0 + 0.3, u1 - 0.3, -back + 0.1, -back + 0.55, z0, z0 + 2.0, fit)
                F.bx(u0 + 0.4, u1 - 0.4, -2.2, -1.6, z0, z0 + 0.95, "cafe_wood_top")
            if o.get("lit", True):
                F.int_lights.append(F.xf(((u0 + u1) / 2, -back / 2, z1)))
                F.bx((u0 + u1) / 2 - 0.5, (u0 + u1) / 2 + 0.5, -back / 2 - 0.1, -back / 2 + 0.1, z1 + 0.22, z1 + 0.25, "spbu_led_white")
            if k == "shop":
                F.window(u0, u1, z0, z1, o.get("frame", "aluminium_frame"), cols=max(1, int((u1 - u0) / 1.4)), rows=1,
                         t=0.3, d=0.0, key=f"S{u0:.1f}", sill=None, glass="glass_clear", fw=0.06, lit=False,
                         transom=[z1 - 0.45] if z1 - z0 > 2.6 else None)
        elif k == "shutter":
            F.shutter(U(a[1]), U(a[0]), Z(a[3]), Z(a[2]), o.get("slot", "shutter_braga_grey"), rust=o.get("rust", 0.4))
            if o.get("tags"):
                F.bx(U(a[1]) + 0.2, U(a[0]) - 0.2, -0.163, -0.16, Z(a[3]) + 0.4, Z(a[2]) - 0.5, "graffiti_tags")
        elif k == "gate":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            F.bx(u0, u1, -3.0, -2.98, z0, z1, "cafe_interior_dark")
            if o.get("diamond", True):
                diamond_gate(F, u0 + 0.05, u1 - 0.05, z0, z1 - z0, -0.1)
            else:
                F.railing(u0 + 0.05, u1 - 0.05, z0, z1 - z0, -0.1, "paint_white_iron", 0.12)
        elif k == "fgate":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            F.bx(u0, u1, -3.0, -2.98, z0, z1, "cafe_interior_dark")
            folding_gate(F, u0 + 0.05, u1 - 0.05, z0, z1, -0.1)
        elif k == "doors":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            n = o.get("n", 2)
            F.bx(u0, u1, -0.62, -0.6, z0, z1, "cafe_interior_dark")
            for kk in range(n):
                p_, q_ = u0 + (u1 - u0) * kk / n, u0 + (u1 - u0) * (kk + 1) / n
                F.bx(p_ + 0.03, q_ - 0.03, -0.2, -0.12, z0, z1, o.get("slot", "window_frame_dark_wood"))
                F.bx(p_ + 0.15, q_ - 0.15, -0.12, -0.1, z0 + 0.3, (z0 + z1) / 2 - 0.1, o.get("slot", "window_frame_dark_wood"))
                F.bx(p_ + 0.15, q_ - 0.15, -0.12, -0.1, (z0 + z1) / 2 + 0.1, z1 - 0.3, o.get("slot", "window_frame_dark_wood"))
        elif k == "sign":
            u0, u1, z0, z1 = U(a[1]), U(a[0]), Z(a[3]), Z(a[2])
            d = o.get("d", 0.06)
            if o.get("box"):
                F.bx(u0 - 0.04, u1 + 0.04, 0.0, d, z0 - 0.04, z1 + 0.04, o["box"])
            F.sign((u0 + u1) / 2, (z0 + z1) / 2, u1 - u0, z1 - z0, o["mat"], d=d + 0.01)
            if o.get("light", True):
                F.uplight((u0 + u1) / 2, d, z0)
        elif k == "awning":
            u0, u1, z_ = U(a[1]), U(a[0]), Z(a[2])
            kind = o.get("kind", "fabric")
            if kind == "fabric":
                awning(F, u0, u1, z_, o.get("depth", 1.4), o.get("drop", 0.6), o.get("slot", "awning_maroon"))
            elif kind == "zinc":
                zinc_awning(F, u0, u1, z_, o.get("depth", 1.5), o.get("drop", 0.4))
            else:
                F.bx(u0, u1, 0.0, o.get("depth", 1.2), z_ - 0.15, z_, o.get("slot", "concrete_stained"))
        elif k == "rail":
            F.railing(U(a[1]), U(a[0]), Z(a[2]), a[3], o.get("d", 0.1), o.get("slot", "metal_dark"), o.get("gap", 0.12))
        elif k == "col":
            r = o.get("r", 0.2)
            cylinder(F.g, U(a[0]), o.get("d", 0.2), Z(a[2]), Z(a[1]), r, 16, F.S(o.get("slot", W)), xf=F.xf)
        elif k == "lamp":                                               # lamps live in s["street"] (kerb placement)
            pass
        elif k == "tree":                                               # street tree at the kerb (Street View position)
            F.street_req.append(("tree", F.xf((U(a[0]), 0.0, 0.0))[:2], F.N,
                                 {"h": o.get("h", 8.0), "preset": o.get("preset", "shade_spreading")}))
        elif k == "paint":
            paintings(F, U(a[1]), U(a[0]), o.get("rows", 2))
        elif k == "plant":
            u0, u1, d = U(a[1]), U(a[0]), o.get("d", 0.5)
            F.bx(u0, u1, d - 0.25, d + 0.25, 0.0, 0.5, "planter_black")
            F.shrubs += [(F.xf((uu, d, 0.5)), 0.32) for uu in [u0 + 0.35 + 0.7 * kk for kk in range(max(1, int((u1 - u0) / 0.7)))]]
        elif k == "ac":
            F.ac_unit(U(a[0]), Z(a[1]), 0.0)
        elif k == "letters":
            F.letters.append((o["text"], F.xf(((U(a[1]) + U(a[0])) / 2, o.get("d", 0.1), Z(a[2]))), F.N, a[3], o.get("depth", 0.08),
                              o.get("slot", "plaster_white_aged"), o.get("font", "C:/Windows/Fonts/arialbd.ttf")))
    F.bx(0.0, L, -dep, 0.1, -0.6, 0.0, "concrete")                     # ground slab under the shops
    return top


def street_items(F, s):
    """Lot-level street lamps / trees at their Street View positions: s["street"] = [["tree", u, h(, preset)] | ["lamp", u]]
    (u in metres along the lot, 0 = lot start A). Called by the build after every style."""
    for it in s.get("street", []):
        if it[0] == "lamp":
            heritage_lamp(F, it[1])
        else:
            F.street_req.append(("tree", F.xf((it[1], 0.0, 0.0))[:2], F.N,
                                 {"h": it[2] if len(it) > 2 else 8.0, "preset": it[3] if len(it) > 3 else "shade_spreading"}))
