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
        # 2026-10-09 (user: fences / walls sunk into the sloping walk): zf(x, y) = real ground z. When set, everything in
        # front of the facade plane (d >= -0.05) and low (top <= 3.5 m: fences, lawns, walls, steps, signs on them)
        # follows the ground per vertex; base_drop (< -0.6) extends wall feet that start at -0.6 down to the lowest ground.
        self.zf, self.base_drop, self._follow = None, None, False

    def uplight(self, u, d, z_sign_bottom):
        """Spot light below a sign, aimed up at it (placed only when uplights_on)."""
        if self.uplights_on:
            self.lights.append(self.xf((u, d + 0.9, max(0.6, z_sign_bottom - 0.4))))

    def S(self, slot):
        if slot not in self.slots:
            self.slots.append(slot)
        return self.slots.index(slot)

    def xf(self, q):
        x, y = self.A[0] + self.U[0] * q[0] + self.N[0] * q[1], self.A[1] + self.U[1] * q[0] + self.N[1] * q[1]
        if self._follow and self.zf is not None:
            return (x, y, self.zf(x, y) + q[2])
        return (x, y, self.gz + q[2])

    def follows(self, dmin, ztop, dmax=None):
        if self.zf is None or ztop > 3.5:
            return False
        dmax = dmin if dmax is None else dmax
        return getattr(self, "follow_all", False) or dmin >= 0.5 or (dmin >= -0.05 and dmax >= 1.0)

    def vec(self, v):
        return (self.U[0] * v[0] + self.N[0] * v[1], self.U[1] * v[0] + self.N[1] * v[1], v[2])

    def bx(self, u0, u1, d0, d1, z0, z1, slot):
        z0, z1 = min(z0, z1), max(z0, z1)
        prev = self._follow
        self._follow = prev or self.follows(min(d0, d1), z1, max(d0, d1))
        ua, ub, da, db = min(u0, u1), max(u0, u1), min(d0, d1), max(d0, d1)
        if self._follow and z1 - z0 < 1.2 and (ub - ua > 4.5 or db - da > 4.5):   # big ground slab: grid so bumps can't poke through
            nu, nd = max(1, int((ub - ua) / 4.0 + 0.999)), max(1, int((db - da) / 4.0 + 0.999))
            for i in range(nu):
                for j in range(nd):
                    box(self.g, ua + (ub - ua) * i / nu, ua + (ub - ua) * (i + 1) / nu, da + (db - da) * j / nd,
                        da + (db - da) * (j + 1) / nd, z0, z1, self.S(slot), xf=self.xf)
            self._follow = prev
            return
        if not self._follow and self.base_drop is not None and z0 <= -0.59:
            z0 = min(z0, self.base_drop)
        box(self.g, min(u0, u1), max(u0, u1), min(d0, d1), max(d0, d1), z0, z1, self.S(slot), xf=self.xf)
        self._follow = prev

    def quad(self, a, b, c, d, expect, slot, both=False):
        prev = self._follow
        self._follow = prev or self.follows(min(a[1], b[1], c[1], d[1]), max(a[2], b[2], c[2], d[2]), max(a[1], b[1], c[1], d[1]))
        quad_facing(self.g, self.xf(a), self.xf(b), self.xf(c), self.xf(d), self.vec(expect), self.S(slot))
        if both:
            quad_facing(self.g, self.xf(a), self.xf(b), self.xf(c), self.xf(d), self.vec((-expect[0], -expect[1], -expect[2])), self.S(slot))
        self._follow = prev

    def sign(self, uc, zc, w, h, slot, d=0.03):
        """Photo quad (UV 0..1) facing the street; viewer's right = -U."""
        if self.follows(d, zc + h / 2):                                  # sign on a fence / low wall: sit on the ground there
            x, y = self.A[0] + self.U[0] * uc + self.N[0] * d, self.A[1] + self.U[1] * uc + self.N[1] * d
            zc = zc + self.zf(x, y) - self.gz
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

def heritage_lamp(F, u, d, flowers=True):
    """Braga heritage lamp post: black pole, two hanging lanterns on scroll arms, flower baskets."""
    from braga_geo import cylinder
    F.bx(u - 0.2, u + 0.2, d - 0.2, d + 0.2, 0.0, 0.3, "metal_dark")
    cylinder(F.g, u, d, 0.3, 4.4, 0.07, 10, F.S("metal_dark"), xf=F.xf)
    for sd in (-1, 1):
        F.bx(u + sd * 0.05, u + sd * 0.75, d - 0.03, d + 0.03, 3.7, 3.75, "metal_dark")
        F.bx(u + sd * 0.75 - 0.15, u + sd * 0.75 + 0.15, d - 0.15, d + 0.15, 3.2, 3.65, "lamp_glass")
        F.bx(u + sd * 0.75 - 0.17, u + sd * 0.75 + 0.17, d - 0.17, d + 0.17, 3.65, 3.72, "metal_dark")
        if flowers:
            F.bx(u + sd * 0.55 - 0.25, u + sd * 0.55 + 0.25, d - 0.15, d + 0.15, 2.0, 2.2, "plaster_white_aged")
            F.shrubs.append((F.xf((u + sd * 0.55, d, 2.2)), 0.3))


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
    """Gedung De Majestic (1925, Art Deco cinema): tall white front, dark grey stepped pilasters, a deep entrance under a
    curved canopy with iron grille doors, green fabric awnings over the side windows, 'DE MAJESTIC' letters on the
    attic, black tile dado along the side bays."""
    L, H = s["length"], s.get("height", 11.5)
    e0, e1 = s["entrance_u"]
    dep = s.get("depth", 28.0)
    F.bx(0.0, L, -dep, -6.2, -0.6, H, "plaster_white_aged")                          # main mass behind the lobby
    F.bx(0.0, e0, -6.2, -1.2, -0.6, H, "plaster_white_aged")
    F.bx(e1, L, -6.2, -1.2, -0.6, H, "plaster_white_aged")
    F.bx(e0, e1, -6.2, -0.3, 4.2, H, "plaster_white_aged")
    for u in s.get("windows_u", []):                                                   # dark rooms behind the side windows
        F.bx(u - 0.8, u + 0.8, -1.2, -1.1, 0.9, 3.0, "cafe_interior_dark")
    F.skin(0.0, L, -0.6, H - 2.0, [(e0, e1, 0.0, 4.2)] + [(u - 0.8, u + 0.8, 0.9, 3.0) for u in s.get("windows_u", [])],
           "plaster_white_aged")
    F.bx(e0, e1, -6.0, -5.9, 0.0, 4.2, "cafe_interior_dark")                         # lobby back + grille doors
    F.bx(e0, e1, -6.0, -0.3, -0.05, 0.0, "floor_tiles_cream")
    for k in range(3):
        a, b = e0 + (e1 - e0) * k / 3 + 0.2, e0 + (e1 - e0) * (k + 1) / 3 - 0.2
        F.railing(a, b, 0.0, 3.0, -3.0, "metal_dark", 0.1)
    for uc in s.get("pilasters_u", []):                                               # dark stepped pilasters
        F.bx(uc - 0.45, uc + 0.45, 0.0, 0.35, -0.6, H - 1.2, "plaster_dark_grey")
        F.bx(uc - 0.3, uc + 0.3, 0.35, 0.5, 0.0, H - 0.6, "plaster_dark_grey")
    import math
    cu, cr = (e0 + e1) / 2, (e1 - e0) / 2 + 1.0                                      # curved canopy over the entrance
    for k in range(10):
        a0, a1 = math.pi * k / 10, math.pi * (k + 1) / 10
        F.quad((cu + cr * math.cos(a0), 1.6 * math.sin(a0), 4.3), (cu + cr * math.cos(a1), 1.6 * math.sin(a1), 4.3),
               (cu + cr * math.cos(a1), 1.6 * math.sin(a1), 4.75), (cu + cr * math.cos(a0), 1.6 * math.sin(a0), 4.75), (0, 1, 0), "plaster_white_aged")
    F.bx(e0 - 1.0, e1 + 1.0, 0.0, 1.6, 4.3, 4.35, "plaster_white_aged")
    for k in range(4):
        F.bx(e0 + (e1 - e0) * (k + 0.5) / 4 - 0.1, e0 + (e1 - e0) * (k + 0.5) / 4 + 0.1, 0.4, 0.6, 4.25, 4.3, "lantern_glass_warm")
        F.int_lights.append(F.xf((e0 + (e1 - e0) * (k + 0.5) / 4, 0.8, 4.0)))
    for u in s.get("windows_u", []):                                                   # windows + green awnings + dado
        F.window(u - 0.8, u + 0.8, 0.9, 3.0, "metal_dark", cols=2, rows=1, key="M", fw=0.08, sill=None)
        F.quad((u - 0.95, 0.0, 3.3), (u + 0.95, 0.0, 3.3), (u + 0.95, 0.9, 2.9), (u - 0.95, 0.9, 2.9), (0, 1, 1), "sign_green", both=True)
        F.bx(u - 1.1, u + 1.1, 0.0, 0.06, -0.6, 0.9, "granite_dark")
    F.bx(-0.1, L + 0.1, -0.3, 0.4, H - 2.0, H - 1.7, "plaster_white_aged")             # attic band + letters
    F.letters.append(("DE MAJESTIC", F.xf((L / 2, 0.42, H - 1.55)), F.N, 0.85, 0.12, "plaster_dark_grey", "C:/Windows/Fonts/bahnschrift.ttf"))
    F.bx(-0.1, L + 0.1, -0.3, 0.25, H - 0.3, H, "plaster_white_aged")
    F.uplight(L / 2, 0.6, H - 2.0)
    return H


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
        F.bx(a + 0.4, b - 0.4, -1.4, -0.8, 0.0, 0.95, "vendor_cart_wood" if i % 2 else "plaster_white_aged")
        F.bx(a + 0.3, b - 0.3, -1.45, -0.75, 0.95, 1.0, "metal_box_grey")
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
