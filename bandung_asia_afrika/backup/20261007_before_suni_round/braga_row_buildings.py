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
               sill="concrete", transom=None, glass="window_glass", fw=0.06):
        db = d - t
        dark = self.rnd.random() < broken
        if dark:                                                       # broken / missing glass: dark room behind
            self.bx(u0, u1, db - 1.2, db - 1.18, z0, z1, "cafe_interior_dark")
            self.bx(u0, u1, db - 1.2, db, z0 - 0.01, z0, "cafe_interior_dark")
        else:
            self.bx(u0, u1, db, db + 0.02, z0, z1, "window_lit_warm" if self.lit(f"{key}{u0:.1f}{z0:.1f}") else glass)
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
        self.bx(u0, u1, d - 0.03, d + 0.03, z + h - 0.04, z + h, slot)
        self.bx(u0, u1, d - 0.02, d + 0.02, z + 0.08, z + 0.11, slot)
        u = u0
        while u <= u1 + 1e-6:
            self.bx(u - 0.012, u + 0.012, d - 0.012, d + 0.012, z, z + h, slot)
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
    body(F, L, dep, H, wall)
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
            F.bx(o0 + 0.3, o1 - 0.3, -back + 0.1, -back + 0.6, z0, z0 + 1.6,
                 un.get("fit", "products_shelf") if un.get("shelves", True) else "cafe_wood_top")
            for kk in range(int((o1 - o0) / 2.2)):                              # ceiling lights
                uu = o0 + 1.1 + kk * 2.2
                F.bx(uu - 0.3, uu + 0.3, -back / 2 - 0.3, -back / 2 + 0.3, z1 + 0.33, z1 + 0.35, "spbu_led_white")
            if k == "glass":
                F.window(o0, o1, z0, z1, un.get("frame", "metal_dark"), cols=max(1, int((o1 - o0) / 1.6)), rows=1,
                         transom=[z1 - 0.5], key=f"G{u0:.0f}", sill=None, glass="glass_clear", fw=0.06)
            else:                                                               # open front: counter
                F.bx(o0 + 0.4, o1 - 0.4, -1.4, -1.0, z0, z0 + 1.0, un.get("counter", "cafe_wood_top"))
        elif k == "doors":                                                      # tall timber doors
            n = un.get("leaves", 2)
            F.bx(o0, o1, -0.62, -0.6, z0, z1, "cafe_interior_dark")
            for kk in range(n):
                a_, b_ = o0 + (o1 - o0) * kk / n, o0 + (o1 - o0) * (kk + 1) / n
                F.bx(a_ + 0.02, b_ - 0.02, -0.2, -0.14, z0, z1, un.get("slot", "shutter_brown"))
                F.bx(a_ + 0.12, b_ - 0.12, -0.14, -0.12, z0 + 0.3, z1 - 0.4, "vendor_cart_wood")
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
    for sg in s.get("signs", []):                                               # free signs: u, z, w, h, material, out
        if sg.get("box"):
            F.bx(sg["u"] - sg["w"] / 2 - 0.05, sg["u"] + sg["w"] / 2 + 0.05, 0.0, sg.get("out", 0.2),
                 sg["z"] - sg["h"] / 2 - 0.05, sg["z"] + sg["h"] / 2 + 0.05, sg["box"])
        F.sign(sg["u"], sg["z"], sg["w"], sg["h"], sg["mat"], d=sg.get("out", 0.2) + 0.01)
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
