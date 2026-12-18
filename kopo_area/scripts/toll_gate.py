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

LANE, ISL, OUT_ISL = 3.2, 2.2, 1.5
# per gate: name, lane count, LAJUR KHUSUS lanes (frame), lanes with the 3.5 m roundel (others 2.9), ISI ULANG plates
# office = (gap from the plaza edge, depth, height); 2026 look (data/streetview/gt1_2026, gt2): orange downstream fascia,
# ladder at the canopy edge, kiosks per gate colour; GT1 white INFO TOL panel with railing on the downstream roof edge
GT1 = {"name": "GERBANG TOL KOPO 1", "nl": 5, "khusus": (3, 4), "h35": (0, 1), "isi": (), "letters": "paint_orange",
       "kiosk": "paint_orange", "office": (2.3, 8.0, 6.4), "back_panel": "GERBANG TOL KOPO"}
GT2 = {"name": "GERBANG TOL KOPO 2", "nl": 3, "khusus": (2,), "h35": (0,), "isi": (), "letters": "steel_painted_grey",
       "kiosk": "sign_blue", "office": (0.6, 4.4, 3.0), "no_solid": 1}          # entry; curved approach: no solid lines
# Gerbang Tol Moh. Toha (OSM toll_booth 2746819041 entry / 588190009 exit), SV 2024 data/streetview/mohtoha:
# entry 5 lanes, LAJUR KHUSUS 2 right lanes, concrete plaza (in_close / in_back); exit "GERBANG TOL MOH. TOHA 1"
# 6 lanes, 4 LAJUR KHUSUS frames on the right, name letters on the canopy, office left (out_approach / out_back)
GTM_IN = {"name": "GERBANG TOL MOH. TOHA", "nl": 5, "khusus": (3, 4), "h35": (1,), "isi": (), "letters": "paint_orange",
          "kiosk": "paint_orange", "no_name": 1}
GTM_OUT = {"name": "GERBANG TOL MOH. TOHA 1", "nl": 6, "khusus": (2, 3, 4, 5), "h35": (0, 1), "isi": (), "letters": "steel_painted_grey",
           "kiosk": "paint_orange", "office": (2.3, 8.0, 6.4)}


def half(cfg):
    return (cfg["nl"] * LANE + (cfg["nl"] - 1) * ISL + 2 * OUT_ISL) / 2


HALF = half(GT1)                                                 # 13.9 m
ISL_S = (-18.0, 12.0)                                            # island extent along t (nose upstream)
CAN_S, Z_SOF, Z_FAS = (-7.0, 7.0), 5.6, 7.2
SLOTS = ["concrete", "toll_island_kerb", "toll_island_green", "toll_column_mustard", "toll_soffit", "toll_fascia_ribbed",
         "sign_blue", "gold", "metal_box_grey", "window_glass", "cafe_interior_dark", "pole_red_white", "lantern_glass_warm",
         "toll_jersey_chevron", "paint_yellow", "steel_painted_grey", "zinc_corrugated", "plaster_white_aged",
         "crossing_paint_yellow", "road_paint_white", "lane_signal_green", "sign_height_35", "sign_height_29",
         "sign_isi_ulang", "sign_lajur_khusus", "sign_tinggi_maks", "sign_gerbang_tol", "sign_bayar_tol", "jasa_marga_logo",
         "concrete_pole", "lamp_glass", "paint_orange", "led_display_amber", "signal_lens_red", "signal_lens_green",
         "barrier_paint_white"]


RAMP_L, RAMP_H = 8.0, 1.0                                        # island nose ramp length / top height
COL_W, COL_S = 1.3, 1.0                                          # canopy column width, row position (s)
FRAME_S = -10.0                                                  # LAJUR KHUSUS frames, just before the canopy
LAMP_S, LAMP_ARM = (-45.0, 30.0, 70.0), 2.6                     # street lamp rows (s), left side only (right = separator)
# night (CSP MATERIAL_ADJUSTMENT ksEmissive "r, g, b, value", condition NIGHT_SMOOTH); keep values small, AC auto
# exposure burns anything above ~0.2 to white (Braga lessons 2026-10-04)
NIGHT_EMISSIVE = {
    "lantern_glass_warm": ((255, 246, 230), 0.6),                # canopy down-lights (LED, cool white)
    "lamp_glass": ((255, 244, 228), 0.7),                        # street lamps (LED heads, neutral white)
    "lane_signal_green": ((255, 255, 255), 0.9),                 # lane arrows: texture x emissive
    "signal_lens_green": ((60, 255, 140), 0.6),                  # exit lane signal: open (green on, red dark)
    "led_display_amber": ((255, 140, 30), 0.35),                 # exit tariff LED display
}


def lights(cfg=GT1):
    """CSP lights in the gate frame: dict(p=(a, s, z), color=(r, g, b, intensity) as CSP COLOR, range m, spot deg or 0).
    Strength from the Braga night tests (user 2026-10-09: lamps 6.5 / 30 m, fills ~3 / 10 m)."""
    out = []
    W2 = half(cfg) + 1.2
    for k in range(int(2 * W2 / 3.0)):                               # canopy down-lights (one CSP spot each)
        for s in (-4.0, 0.0, 4.0):
            out.append({"p": (-W2 + 1.5 + k * 3.0, s, Z_SOF - 0.1), "color": (1.0, 0.97, 0.92, 3.0), "range": 10.0,
                        "spot": 120})
    for s in LAMP_S:
        for sg in (-1,):
            out.append({"p": (sg * (half(cfg) + 1.5 - LAMP_ARM), s, 10.0), "color": (1.0, 0.95, 0.88, 6.5), "range": 30.0,
                        "spot": 140})
    return out


def lane_centres(cfg=GT1):
    """Offsets (along n) of the lane centres and the inner island centres, left to right."""
    NL = cfg["nl"]
    x = -half(cfg) + OUT_ISL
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

    def tube(self, pts, r, sl, seg=10):
        """Pipe through frame points [(a, s, z), ...] (bent pipe = several points)."""
        for p0, p1 in zip(pts, pts[1:]):
            d = [p1[k] - p0[k] for k in range(3)]
            L = math.sqrt(sum(x * x for x in d))
            if L < 1e-6:
                continue
            d = [x / L for x in d]
            u = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
            e1 = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
            n1 = math.sqrt(sum(x * x for x in e1))
            e1 = [x / n1 for x in e1]
            e2 = [d[1] * e1[2] - d[2] * e1[1], d[2] * e1[0] - d[0] * e1[2], d[0] * e1[1] - d[1] * e1[0]]
            ring = lambda p, ang: self.P(*[p[k] + r * (math.cos(ang) * e1[k] + math.sin(ang) * e2[k]) for k in range(3)])
            for k in range(seg):
                a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
                self.g.quad(sl, ring(p0, a0), ring(p0, a1), ring(p1, a1), ring(p1, a0),
                            [(k / seg, 0), ((k + 1) / seg, 0), ((k + 1) / seg, L), (k / seg, L)])

    def cyl(self, a, s, z0, z1, r, sl, seg=12):
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p = lambda ang, z: self.P(a + r * math.cos(ang), s + r * math.sin(ang), z)
            self.g.quad(sl, p(a0, z0), p(a1, z0), p(a1, z1), p(a0, z1),
                        [(k / seg, z0), ((k + 1) / seg, z0), ((k + 1) / seg, z1), (k / seg, z1)])


def build(g, c, t, letters=None, cfg=GT1):
    """g: Geo with SLOTS; c gate centre (xy); t unit travel direction; letters(text, P0, facing, size, depth, slot)."""
    F = Frame(g, c, t)
    lanes, isl = lane_centres(cfg)
    HALF, NL = half(cfg), cfg["nl"]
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
        # sloped concrete nose ramp (z2.jpg: light grey wedge rising to ~1 m, then the red-white pole + GERBANG TOL disc)
        w0, w1, r0, r1 = a0 + 0.15, a1 - 0.15, s0 + 1.6, s0 + RAMP_L
        lo = [P(w0, r0, 0.26), P(w1, r0, 0.26)]
        hi = [P(w0, r1, RAMP_H), P(w1, r1, RAMP_H)]
        g.quad("concrete", lo[0], lo[1], hi[1], hi[0], [(w0, 0), (w1, 0), (w1, RAMP_L), (w0, RAMP_L)])
        for w, sg in ((w0, -1), (w1, 1)):
            q = [P(w, r0, 0.26), P(w, r1, 0.26), P(w, r1, RAMP_H)]
            g.tri("concrete", *(q if sg > 0 else q[::-1]), [(0, 0), (RAMP_L, 0), (RAMP_L, RAMP_H)])
        F.box(w0, w1, r1, r1 + 0.02, 0.26, RAMP_H, "concrete", top=False)
        if 0 < k < len(isl_all) - 1:
            F.cyl(am, r1 + 0.4, 0.26, 3.4, 0.09, "pole_red_white")           # tall red-white pole + round sign
            F.disc_sign(am, r1 + 0.29, 2.1, 0.42, "sign_gerbang_tol", face=-1)
            F.box(am - 0.4, am + 0.4, r1 + 0.31, r1 + 0.33, 1.35, 1.6, "barrier_paint_white")
            F.decal(am, r1 + 0.3, 1.47, 0.78, 0.22, "sign_bayar_tol", face=-1)
            # exit side (z4.jpg): yellow-black bollards, lane signal (red / green) + orange LED tariff display
            for da in (-0.55, 0.55):
                for j in range(7):
                    F.cyl(am + da, 6.0, 0.26 + j * 0.17, 0.43 + j * 0.17, 0.12,
                          "paint_yellow" if j % 2 == 0 else "cafe_interior_dark")
            xl = am - ISL / 2 + 0.35                                    # left edge of the island = right of the lane
            F.cyl(xl, 3.6, 0.26, 1.9, 0.05, "steel_painted_grey")
            F.box(xl - 0.22, xl + 0.22, 3.45, 3.75, 1.3, 2.1, "paint_orange")
            F.box(xl - 0.18, xl + 0.18, 3.43, 3.45, 1.35, 1.65, "led_display_amber", top=False)
            F.disc_sign(xl - 0.09, 3.43, 1.88, 0.07, "signal_lens_red", face=-1)
            F.disc_sign(xl + 0.09, 3.43, 1.88, 0.07, "signal_lens_green", face=-1)
            # GTO kiosk (machine + roof + screen) at the gate line, ISI ULANG box in front
            F.box(am - 0.55, am + 0.55, -2.4, -0.6, 0.26, 1.3, cfg["kiosk"])               # lane.jpg: coloured base,
            F.box(am - 0.5, am + 0.5, -2.35, -0.65, 1.3, 2.2, "cafe_interior_dark")       # dark machine, light hood
            F.box(am - 0.56, am + 0.56, -2.45, -0.55, 2.2, 2.45, "barrier_paint_white")
            if cfg["isi"]:
                F.box(am - 0.4, am + 0.4, -6.0, -5.3, 0.26, 1.2, "paint_yellow")
                F.decal(am, -6.0, 0.8, 0.7, 0.6, "sign_isi_ulang", face=-1)
            else:                                                       # grey concrete block in front of the kiosk
                F.box(am - 0.45, am + 0.45, -4.0, -3.2, 0.26, 1.1, "concrete")
            F.box(am - 0.3, am + 0.3, -9.0, -8.6, 0.26, 2.6, "metal_box_grey")             # info board (tariff)
            F.decal(am, -9.0, 2.0, 0.55, 1.1, "sign_bayar_tol", face=-1)
            # exit boom (lowered, red-white) toward the lane on the left of the island
            F.cyl(am - ISL / 2 + 0.25, 1.5, 0.25, 1.15, 0.12, "steel_painted_grey")
            F.box(am - ISL / 2 - LANE + 0.3, am - ISL / 2 + 0.25, 1.45, 1.55, 1.0, 1.1, "pole_red_white")
    if cfg.get("office"):                                              # gate office left of the plaza (p07 / p12, front_40)
        gap, dep, hgt = cfg["office"]
        a0, a1, s0, s1 = -HALF - gap - dep, -HALF - gap, -6.5, 3.5
        F.box(a0, a1, s0, s1, 0.0, hgt, "plaster_white_aged")
        for z in range(int(hgt // 3.2)):                               # one window band per storey
            F.box(a1, a1 + 0.03, s0 + 0.8, s1 - 0.8, 1.0 + z * 3.2, 2.4 + z * 3.2, "window_glass", top=False)
            F.box(a0 + 0.8, a1 - 0.8, s0 - 0.03, s0, 1.0 + z * 3.2, 2.4 + z * 3.2, "window_glass", top=False)
            if z:                                                      # blue floor band
                F.box(a0 - 0.2, a1 + 0.2, s0 - 0.2, s1 + 0.2, z * 3.2 - 0.2, z * 3.2 + 0.3, "sign_blue")
        for sc in (s0, (s0 + s1) / 2 - 0.17, s1 - 0.35):
            F.box(a1 - 0.1, a1 + 0.25, sc, sc + 0.35, 0.0, hgt + 0.1, "paint_orange")
        F.box(a0 - 0.4, a1 + 0.7, s0 - 0.5, s1 + 0.4, hgt + 0.1, hgt + 0.75, "sign_blue")
    # ---- canopy: one row of big tiled mustard columns behind the kiosks (z3 / z4.jpg), one per island
    for (a0, a1) in isl_all:
        am, cw = (a0 + a1) / 2, min(COL_W, a1 - a0 - 0.2) / 2
        F.box(am - cw, am + cw, COL_S - 0.6, COL_S + 0.6, 0.26, Z_SOF, "toll_column_mustard")
    W2 = HALF + 1.2
    F.box(-W2, W2, CAN_S[0], CAN_S[1], Z_SOF, Z_SOF + 0.02, "toll_soffit", top=False, bottom=True)
    F.box(-W2, W2, CAN_S[0], CAN_S[1], Z_FAS - 0.3, Z_FAS, "concrete")                    # roof slab
    for s, face in ((CAN_S[0], -1), (CAN_S[1], 1)):                    # fascia: ribbed + blue stripe upstream, orange downstream
        F.box(-W2, W2, s - 0.08 if face < 0 else s, s if face < 0 else s + 0.08, Z_SOF, Z_FAS,
              "toll_fascia_ribbed" if face < 0 else "paint_orange", top=False)
        if face < 0:
            F.box(-W2, W2, s - 0.1, s, Z_SOF - 0.05, Z_SOF + 0.2, "sign_blue")
        F.box(-W2 - 0.05, W2 + 0.05, s - 0.18 if face < 0 else s - 0.05, s + 0.05 if face < 0 else s + 0.18, Z_FAS, Z_FAS + 0.15, "concrete")
    for k in range(int(2 * W2 / 3.0)):                                 # down-lights
        for s in (-4.0, 0.0, 4.0):
            a = -W2 + 1.5 + k * 3.0
            F.box(a - 0.15, a + 0.15, s - 0.15, s + 0.15, Z_SOF - 0.01, Z_SOF, "lantern_glass_warm", top=False, bottom=True)
    for k, x in enumerate(lanes):                                      # per lane on the upstream fascia
        F.box(x - 0.3, x + 0.3, CAN_S[0] - 0.35, CAN_S[0] - 0.08, 6.1, 6.7, "cafe_interior_dark")
        F.decal(x, CAN_S[0] - 0.35, 6.4, 0.5, 0.5, "lane_signal_green", face=-1)
        F.disc_sign(x - 1.05, CAN_S[0] - 0.1, 6.4, 0.32, "sign_height_35" if k in cfg["h35"] else "sign_height_29", face=-1)
        if k in cfg["isi"]:
            F.decal(x + 1.05, CAN_S[0] - 0.1, 6.4, 0.8, 0.6, "sign_isi_ulang", face=-1)
    # letters on the fascia top, flanked tight (z1.jpg): Jasa Marga square plate left of G, blue roundel right of 1
    if not cfg.get("no_name"):                                        # GTO Moh Toha entry: bare canopy (SV in_close)
        hw = (letters(cfg["name"], F.P(0.0, CAN_S[0] - 0.05, Z_FAS + 0.15), (-t[0], -t[1]), 0.85, 0.12, cfg["letters"])
              if letters else None) or 5.6
        F.box(-hw - 1.3, -hw - 0.4, CAN_S[0] - 0.1, CAN_S[0] + 0.1, Z_FAS + 0.15, Z_FAS + 1.05, "paint_yellow")
        F.box(hw + 0.35, hw + 1.25, CAN_S[0] - 0.1, CAN_S[0] + 0.1, Z_FAS + 0.15, Z_FAS + 1.05, "steel_painted_grey", top=False)
        F.disc_sign(hw + 0.8, CAN_S[0] - 0.1, Z_FAS + 0.6, 0.44, "jasa_marga_logo", face=-1)
    if cfg.get("back_panel") and letters:                              # g.jpg: white panel + railing on the downstream edge
        sb, z0 = CAN_S[1] - 0.3, Z_FAS + 0.15
        bw = (letters(cfg["back_panel"], F.P(0.0, sb + 0.06, z0 + 0.3), t, 0.62, 0.06, "cafe_interior_dark") or 4.5) + 1.2
        F.box(-bw, bw + 2.6, sb - 0.06, sb + 0.06, z0, z0 + 1.2, "barrier_paint_white")   # INFO TOL on the viewer's left (+n)
        for k, line in enumerate(("INFO TOL", "021-80880123")):
            letters(line, F.P(bw + 1.3, sb + 0.06, z0 + 0.7 - k * 0.32), t, 0.24, 0.03, "cafe_interior_dark")
        for a in [-bw + k * 1.5 for k in range(int((2 * bw + 2.6) / 1.5) + 1)]:   # railing posts + top rail
            F.cyl(a, sb - 0.5, Z_FAS, z0 + 1.1, 0.025, "steel_painted_grey", seg=6)
        F.tube([(-bw, sb - 0.5, z0 + 1.1), (bw + 2.6, sb - 0.5, z0 + 1.1)], 0.03, "steel_painted_grey", seg=6)
    ax = isl_all[1][0] + 0.4                                           # ladder at the downstream canopy edge (back.jpg, p13)
    for da in (-0.22, 0.22):
        F.box(ax + da - 0.03, ax + da + 0.03, CAN_S[1] + 0.3, CAN_S[1] + 0.36, 0.26, Z_FAS + 1.0, "steel_painted_grey")
    for z in [0.6 + k * 0.3 for k in range(int((Z_FAS + 0.6) / 0.3))]:
        F.box(ax - 0.22, ax + 0.22, CAN_S[1] + 0.31, CAN_S[1] + 0.35, z, z + 0.03, "steel_painted_grey")
    # ---- LAJUR KHUSUS frames over the two right lanes, just before the canopy (z1 / z2 / z5.jpg): yellow posts on
    # the islands, bent grey pipe top, blue sign + TINGGI MAKS plate, yellow-black 2.1 m bar, lane signal on top
    for k in cfg["khusus"]:
        x, s = lanes[k], FRAME_S
        aL = x - LANE / 2 - ISL / 2
        aR = x + LANE / 2 + (ISL / 2 if k < NL - 1 else OUT_ISL / 2)
        top, rb = 6.3, 0.35                                          # top pipe height, bend radius
        for a in (aL, aR):
            F.cyl(a, s, 0.26, 4.0, 0.1, "paint_yellow")
        bend = lambda a0, sgn: [(a0 + sgn * rb * (1 - math.cos(math.radians(d))), s, top - rb + rb * math.sin(math.radians(d)))
                                for d in range(0, 91, 30)]
        F.tube([(aL, s, 4.0)] + bend(aL, 1) + bend(aR, -1)[::-1] + [(aR, s, 4.0)], 0.09, "steel_painted_grey")
        F.box(x - 1.45, x + 1.45, s - 0.06, s + 0.06, 4.5, 5.95, "sign_blue")
        F.decal(x, s - 0.06, 5.25, 2.9, 1.4, "sign_lajur_khusus", face=-1)
        F.box(x - 1.45, x + 1.45, s - 0.05, s + 0.05, 3.95, 4.4, "barrier_paint_white")
        F.decal(x, s - 0.06, 4.17, 2.9, 0.42, "sign_tinggi_maks", face=-1)
        F.box(aL, aR, s - 0.08, s + 0.08, 2.1, 2.28, "toll_jersey_chevron")       # 2.1 m height bar
        for a in (x - 0.9, x + 0.9):                                 # hangers sign -> top pipe
            F.cyl(a, s + 0.05, 5.95, top, 0.03, "steel_painted_grey")
        F.box(x - 0.3, x + 0.3, s - 0.25, s + 0.25, top + 0.05, top + 0.65, "cafe_interior_dark")   # lane signal
        F.decal(x, s - 0.25, top + 0.35, 0.45, 0.45, "lane_signal_green", face=-1)
    # (approach jersey + roofed fence + left wall follow the curved road: build_kopo.build_approach_fence)
    # ---- markings: lane lines up / downstream, yellow gores before the island noses
    for k in range(NL - 1):
        a = lanes[k] + LANE / 2 + ISL / 2                              # island centre line
        F.box(a - ISL / 2, a + ISL / 2, ISL_S[0] - 14.0, ISL_S[0], 0.008, 0.012, "crossing_paint_yellow")
        if not cfg.get("no_solid"):
            F.box(a - 0.07, a + 0.07, -45.0, ISL_S[0] - 14.0, 0.008, 0.012, "road_paint_white")   # solid near the gate (a.jpg)
        for s0 in range(int(ISL_S[1]) + 4, 50, 8):
            F.box(a - 0.07, a + 0.07, s0, s0 + 3, 0.008, 0.012, "road_paint_white")
    # ---- street lamps (a.jpg): grey steel pole ~10 m, long curved arm over the road, flat LED head
    for s in LAMP_S:
        for sg in (-1,):
            a, ah = sg * (HALF + 1.6), sg * (HALF + 1.6) - sg * LAMP_ARM
            for j, (r, z0, z1) in enumerate(((0.12, 0.0, 4.0), (0.1, 4.0, 7.5), (0.08, 7.5, 9.4))):   # stepped taper
                F.cyl(a, s, z0, z1, r, "steel_painted_grey")
            arc = [(a - sg * LAMP_ARM * (1 - math.cos(math.radians(d))), s, 9.4 + 0.9 * math.sin(math.radians(d)))
                   for d in range(0, 91, 15)]
            F.tube(arc, 0.055, "steel_painted_grey")
            F.box(ah - sg * 0.1 - 0.35, ah - sg * 0.1 + 0.35, s - 0.16, s + 0.16, 10.15, 10.35, "steel_painted_grey")
            F.box(ah - sg * 0.1 - 0.3, ah - sg * 0.1 + 0.3, s - 0.12, s + 0.12, 10.13, 10.15, "lamp_glass", top=False,
                  bottom=True)
    return g
