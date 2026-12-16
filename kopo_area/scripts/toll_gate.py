"""
toll_gate.py: Gerbang Tol Kopo 1 (exit plaza, Jasa Marga) modelled from Street View 2024-06/07
(data/streetview/gt/: panos Bi0AgiYJH0WhQF5rGNRDNw, ghyj0O6Sn7zMrUzSCmkczA, 0RmqzS73zEmb3-6bp2tk7Q).

Frame: gate centre c, t = travel direction (upstream -> downstream), n = right of travel. Measured / estimated:
  5 lanes x 3.2 m, 4 inner islands x 2.2 m, 2 outer islands 1.5 m  -> 27.8 m between the outer kerbs
  canopy 14 m deep, soffit 5.6 m, ribbed aluminium fascia 1.6 m with a blue base stripe, mustard soffit panels with
  down-lights, mustard square columns 0.8 m on the islands, 3D letters 'GERBANG TOL KOPO 1' + Jasa Marga roundel on top
  of the upstream fascia; per lane on the fascia: green lane signal, height-limit roundel (3.5 m / 2.9 m), ISI ULANG sign
  islands 0.25 m high, 30 m long, yellow-black kerbs, green-painted noses, GTO kiosk + ISI ULANG box, red-white
  bollards at the noses, exit booms; 'GERBANG TOL' roundel + 'BAYAR TOL' plates
  two pre-gate frames (yellow pipe) 25 m upstream over the right lanes: LAJUR KHUSUS NON TUNAI KENDARAAN KECIL +
  TINGGI MAKS 2,1 M + yellow-black height bar; yellow gore paint before every island; concrete (rigid) pavement
  approach: yellow-black chevron jersey barrier + roofed panel fence on the right, white panel wall on the left
"""
import math

LANE, ISL, OUT_ISL, NL = 3.2, 2.2, 1.5, 5
HALF = (NL * LANE + (NL - 1) * ISL + 2 * OUT_ISL) / 2           # 13.9 m
ISL_S = (-18.0, 12.0)                                            # island extent along t (nose upstream)
CAN_S, Z_SOF, Z_FAS = (-7.0, 7.0), 5.6, 7.2
SLOTS = ["concrete", "toll_island_kerb", "toll_island_green", "toll_column_mustard", "toll_soffit", "toll_fascia_ribbed",
         "sign_blue", "gold", "metal_box_grey", "window_glass", "cafe_interior_dark", "pole_red_white", "lantern_glass_warm",
         "toll_jersey_chevron", "paint_yellow", "steel_painted_grey", "zinc_corrugated", "plaster_white_aged",
         "crossing_paint_yellow", "road_paint_white", "lane_signal_green", "sign_height_35", "sign_height_29",
         "sign_isi_ulang", "sign_lajur_khusus", "sign_tinggi_maks", "sign_gerbang_tol", "sign_bayar_tol", "jasa_marga_logo",
         "concrete_pole", "lamp_glass"]


def lane_centres():
    """Offsets (along n) of the lane centres and the inner island centres, left to right."""
    x = -HALF + OUT_ISL
    lanes, isl = [], []
    for k in range(NL):
        lanes.append(x + LANE / 2)
        x += LANE
        if k < NL - 1:
            isl.append(x + ISL / 2)
            x += ISL
    return lanes, isl


class Frame:
    def __init__(self, g, c, t):
        self.g, self.c, self.t = g, c, t
        self.n = (t[1], -t[0])

    def P(self, a, s, z):
        return (self.c[0] + self.n[0] * a + self.t[0] * s, self.c[1] + self.n[1] * a + self.t[1] * s, z)

    def box(self, a0, a1, s0, s1, z0, z1, sl, top=True, bottom=False):
        a0, a1, s0, s1 = min(a0, a1), max(a0, a1), min(s0, s1), max(s0, s1)
        B = [self.P(a0, s0, z0), self.P(a1, s0, z0), self.P(a1, s1, z0), self.P(a0, s1, z0)]
        T = [self.P(a0, s0, z1), self.P(a1, s0, z1), self.P(a1, s1, z1), self.P(a0, s1, z1)]
        L = [a1 - a0, s1 - s0, a1 - a0, s1 - s0]
        for k in range(4):                                           # sides: u along the side, v = z
            self.g.quad(sl, B[k], B[(k + 1) % 4], T[(k + 1) % 4], T[k], [(0, z0), (L[k], z0), (L[k], z1), (0, z1)])
        if top:
            self.g.quad(sl, T[0], T[1], T[2], T[3], [(a0, s0), (a1, s0), (a1, s1), (a0, s1)])
        if bottom:
            self.g.quad(sl, B[3], B[2], B[1], B[0], [(a0, s1), (a1, s1), (a1, s0), (a0, s0)])

    def decal(self, a, s, z, w, h, sl, face=-1, off=0.02):
        """Flat sign (UV 0..1) facing upstream (face -1) or downstream (+1), centred at (a, s, z)."""
        sd = s + face * off
        sgn = -face                                                  # viewer's right = -n when facing upstream
        A = [self.P(a - sgn * w / 2, sd, z - h / 2), self.P(a + sgn * w / 2, sd, z - h / 2),
             self.P(a + sgn * w / 2, sd, z + h / 2), self.P(a - sgn * w / 2, sd, z + h / 2)]
        self.g.quad(sl, A[0], A[1], A[2], A[3], [(0, 0), (1, 0), (1, 1), (0, 1)])

    def disc_sign(self, a, s, z, r, sl, face=-1, seg=20):
        """Round sign (UV unit disc) facing up/downstream."""
        sd = s + face * 0.02
        sgn = -face
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p = lambda ang: self.P(a + sgn * r * math.cos(ang), sd, z + r * math.sin(ang))
            uv = lambda ang: (0.5 + 0.5 * math.cos(ang), 0.5 + 0.5 * math.sin(ang))
            self.g.tri(sl, self.P(a, sd, z), p(a0), p(a1), [(0.5, 0.5), uv(a0), uv(a1)])

    def cyl(self, a, s, z0, z1, r, sl, seg=12):
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p = lambda ang, z: self.P(a + r * math.cos(ang), s + r * math.sin(ang), z)
            self.g.quad(sl, p(a0, z0), p(a1, z0), p(a1, z1), p(a0, z1),
                        [(k / seg, z0), ((k + 1) / seg, z0), ((k + 1) / seg, z1), (k / seg, z1)])


def build(g, c, t, letters=None):
    """g: Geo with SLOTS; c gate centre (xy); t unit travel direction; letters(text, P0, facing, size, depth, slot)."""
    F = Frame(g, c, t)
    lanes, isl = lane_centres()
    # ---- islands: concrete body, yellow-black kerb skirt, green-painted noses, bollards, booms
    isl_all = [(-HALF, -HALF + OUT_ISL)] + [(x - ISL / 2, x + ISL / 2) for x in isl] + [(HALF - OUT_ISL, HALF)]
    for k, (a0, a1) in enumerate(isl_all):
        s0, s1 = ISL_S
        F.box(a0, a1, s0 + 1.5, s1, 0.0, 0.25, "concrete", top=False)
        F.box(a0 + 0.06, a1 - 0.06, s0 + 1.5, s1, 0.25, 0.26, "concrete")
        for (p0, p1) in ((a0, a0 + 0.02), (a1 - 0.02, a1)):              # yellow-black kerb faces
            F.box(p0, p1, s0 + 1.5, s1, 0.0, 0.25, "toll_island_kerb", top=False)
        am = (a0 + a1) / 2                                           # tapered nose (triangle prism)
        P = F.P
        tip, l, r_ = P(am, s0, 0.0), P(a0, s0 + 1.5, 0.0), P(a1, s0 + 1.5, 0.0)
        tipz, lz, rz = P(am, s0, 0.25), P(a0, s0 + 1.5, 0.25), P(a1, s0 + 1.5, 0.25)
        g.quad("toll_island_kerb", l, tip, tipz, lz, [(0, 0), (1.8, 0), (1.8, 0.25), (0, 0.25)])
        g.quad("toll_island_kerb", tip, r_, rz, tipz, [(0, 0), (1.8, 0), (1.8, 0.25), (0, 0.25)])
        g.tri("toll_island_green", lz, tipz, rz, [(0, 0), (0.5, 1), (1, 0)])
        F.box(a0 + 0.06, a1 - 0.06, s0 + 1.5, s0 + 7.0, 0.26, 0.265, "toll_island_green")     # green paint on the nose
        F.box(a0 + 0.06, a1 - 0.06, s1 - 4.0, s1, 0.26, 0.265, "toll_island_green")
        if 0 < k < len(isl_all) - 1:
            F.cyl(am, s0 + 0.6, 0.25, 3.2, 0.09, "pole_red_white")           # nose bollard
            F.cyl(am - 0.6, s0 + 2.2, 0.25, 1.2, 0.08, "pole_red_white")
            F.cyl(am + 0.6, s0 + 2.2, 0.25, 1.2, 0.08, "pole_red_white")
            # GTO kiosk (machine + roof + screen) at the gate line, ISI ULANG box in front
            F.box(am - 0.55, am + 0.55, -2.4, -0.6, 0.26, 2.2, "metal_box_grey")
            F.box(am - 0.56, am + 0.56, -2.45, -0.55, 2.2, 2.45, "steel_painted_grey")
            F.box(am - 0.35, am + 0.35, -2.43, -2.4, 1.1, 1.9, "cafe_interior_dark", top=False)
            F.box(am - 0.4, am + 0.4, -6.0, -5.3, 0.26, 1.2, "paint_yellow")
            F.decal(am, -6.0, 0.8, 0.7, 0.6, "sign_isi_ulang", face=-1)
            F.box(am - 0.3, am + 0.3, -9.0, -8.6, 0.26, 2.6, "metal_box_grey")             # info board (tariff)
            F.decal(am, -9.0, 2.0, 0.55, 1.1, "sign_bayar_tol", face=-1)
            # exit boom (lowered, red-white) toward the lane on the left of the island
            F.cyl(am - ISL / 2 + 0.25, 1.5, 0.25, 1.15, 0.12, "steel_painted_grey")
            F.box(am - ISL / 2 - LANE + 0.3, am - ISL / 2 + 0.25, 1.45, 1.55, 1.0, 1.1, "pole_red_white")
    for x in (lanes[0] - LANE / 2 - OUT_ISL / 2, lanes[-1] + LANE / 2 + OUT_ISL / 2):
        F.cyl(x, -16.0, 0.25, 2.3, 0.05, "steel_painted_grey")
        F.disc_sign(x, -16.06, 2.0, 0.45, "sign_gerbang_tol", face=-1)
    # ---- canopy: columns on every inner island, soffit, ribbed fascia (both faces), cap, letters, signals
    for (a0, a1) in isl_all[1:-1]:
        am = (a0 + a1) / 2
        for s in (CAN_S[0] + 1.2, CAN_S[1] - 1.2):
            F.box(am - 0.4, am + 0.4, s - 0.4, s + 0.4, 0.26, Z_SOF, "toll_column_mustard")
    for a in (-HALF - 0.4, HALF + 0.4):
        for s in (CAN_S[0] + 1.2, CAN_S[1] - 1.2):
            F.box(a - 0.4, a + 0.4, s - 0.4, s + 0.4, 0.0, Z_SOF, "toll_column_mustard")
    W2 = HALF + 1.2
    F.box(-W2, W2, CAN_S[0], CAN_S[1], Z_SOF, Z_SOF + 0.02, "toll_soffit", top=False, bottom=True)
    F.box(-W2, W2, CAN_S[0], CAN_S[1], Z_FAS - 0.3, Z_FAS, "concrete")                    # roof slab
    for s, face in ((CAN_S[0], -1), (CAN_S[1], 1)):                    # fascia band + blue base stripe
        F.box(-W2, W2, s - 0.08 if face < 0 else s, s if face < 0 else s + 0.08, Z_SOF, Z_FAS, "toll_fascia_ribbed", top=False)
        F.box(-W2, W2, s - 0.1 if face < 0 else s, s if face < 0 else s + 0.1, Z_SOF - 0.05, Z_SOF + 0.2, "sign_blue")
        F.box(-W2 - 0.05, W2 + 0.05, s - 0.18 if face < 0 else s - 0.05, s + 0.05 if face < 0 else s + 0.18, Z_FAS, Z_FAS + 0.15, "concrete")
    for k in range(int(2 * W2 / 3.0)):                                 # down-lights
        for s in (-4.0, 0.0, 4.0):
            a = -W2 + 1.5 + k * 3.0
            F.box(a - 0.15, a + 0.15, s - 0.15, s + 0.15, Z_SOF - 0.01, Z_SOF, "lantern_glass_warm", top=False, bottom=True)
    for k, x in enumerate(lanes):                                      # per lane on the upstream fascia
        F.box(x - 0.3, x + 0.3, CAN_S[0] - 0.35, CAN_S[0] - 0.08, 6.1, 6.7, "cafe_interior_dark")
        F.decal(x, CAN_S[0] - 0.35, 6.4, 0.5, 0.5, "lane_signal_green", face=-1)
        F.disc_sign(x - 1.05, CAN_S[0] - 0.1, 6.4, 0.32, "sign_height_35" if k in (0, 1) else "sign_height_29", face=-1)
        if k in (1, 3):
            F.decal(x + 1.05, CAN_S[0] - 0.1, 6.4, 0.8, 0.6, "sign_isi_ulang", face=-1)
    # letters on top of the upstream fascia + Jasa Marga roundel (right) and the small logo plate (left)
    if letters:
        letters("GERBANG TOL KOPO 1", F.P(0.0, CAN_S[0] - 0.05, Z_FAS + 0.15), (-t[0], -t[1]), 0.85, 0.12, "gold")
    F.box(W2 - 2.0, W2 - 0.9, CAN_S[0] - 0.1, CAN_S[0] + 0.1, Z_FAS + 0.15, Z_FAS + 1.15, "steel_painted_grey")
    F.disc_sign(W2 - 1.45, CAN_S[0] - 0.1, Z_FAS + 0.65, 0.48, "jasa_marga_logo", face=-1)
    F.box(-W2 + 0.9, -W2 + 1.8, CAN_S[0] - 0.1, CAN_S[0] + 0.1, Z_FAS + 0.15, Z_FAS + 1.0, "paint_yellow")
    # ---- pre-gate frames over the two right lanes (25 m upstream)
    for x in lanes[3:]:
        s = -25.0
        for a in (x - 1.7, x + 1.7):
            F.cyl(a, s, 0.0, 6.4, 0.11, "paint_yellow")
        F.box(x - 1.8, x + 1.8, s - 0.1, s + 0.1, 6.25, 6.45, "paint_yellow")
        F.box(x - 1.45, x + 1.45, s - 0.06, s + 0.06, 4.7, 6.2, "sign_blue")
        F.decal(x, s - 0.06, 5.45, 2.9, 1.5, "sign_lajur_khusus", face=-1)
        F.decal(x, s - 0.06, 4.45, 2.9, 0.38, "sign_tinggi_maks", face=-1)
        F.box(x - 1.7, x + 1.7, s - 0.08, s + 0.08, 2.1, 2.3, "toll_jersey_chevron")   # 2.1 m height bar
    # ---- approach: right jersey + roofed fence, left white panel wall (upstream 120 m)
    for s0 in range(-120, -20, 4):
        s1 = s0 + 4
        F.box(HALF + 0.4, HALF + 1.0, s0, s1, 0.0, 0.9, "toll_jersey_chevron")
        F.box(HALF + 1.0, HALF + 1.05, s0, s1, 0.9, 2.8, "steel_painted_grey")
        F.box(HALF + 0.95, HALF + 1.1, s0, s0 + 0.12, 0.9, 3.2, "sign_blue")               # blue posts
        g.quad("zinc_corrugated", F.P(HALF + 1.1, s0, 3.2), F.P(HALF + 1.1, s1, 3.2), F.P(HALF + 2.6, s1, 3.7),
               F.P(HALF + 2.6, s0, 3.7), [(0, 0), (4, 0), (4, 1.6), (0, 1.6)])
        F.box(-HALF - 1.2, -HALF - 1.0, s0, s1, 0.0, 2.2, "plaster_white_aged")
    # ---- markings: lane lines up / downstream, yellow gores before the island noses
    for k in range(NL - 1):
        a = lanes[k] + LANE / 2 + ISL / 2                              # island centre line
        F.box(a - ISL / 2, a + ISL / 2, ISL_S[0] - 14.0, ISL_S[0], 0.008, 0.012, "crossing_paint_yellow")
        for s0 in (range(-70, -32, 8)):
            F.box(a - 0.07, a + 0.07, s0, s0 + 4, 0.008, 0.012, "road_paint_white")
        for s0 in range(int(ISL_S[1]) + 4, 50, 8):
            F.box(a - 0.07, a + 0.07, s0, s0 + 3, 0.008, 0.012, "road_paint_white")
    # ---- street lamps (single arm, both sides)
    for s in (-60.0, 30.0):
        for sg in (-1, 1):
            a = sg * (HALF + 1.6)
            F.cyl(a, s, 0.0, 9.0, 0.09, "concrete_pole")
            F.box(min(a, a - sg * 2.2), max(a, a - sg * 2.2), s - 0.04, s + 0.04, 8.9, 9.0, "concrete_pole")
            F.box(a - sg * 2.2 - 0.25, a - sg * 2.2 + 0.25, s - 0.12, s + 0.12, 8.75, 8.9, "lamp_glass", bottom=True)
    return g
