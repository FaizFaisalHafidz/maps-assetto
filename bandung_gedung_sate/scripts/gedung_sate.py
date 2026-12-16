"""
gedung_sate.py: Gedung Sate (1920-1924, J. Gerber) as a detailed landmark for the bandung_gedung_sate track.

Frame (braga_row_buildings.Fac): A = west end of the front wall, N = (0, 1) north (Jl. Diponegoro), u = east along the
front, d = north (out of the facade), z = up from the forecourt level gz.

Facade layers (bottom -> top), from the forecourt photosphere 2025 (CIHM0ogKEICAgICEmrancw) and Street View 2024:
  ground floor  round-arched windows with dark teak sunburst fanlights under a moulded hood with a keystone
  first floor   loggia: deep window bays between square piers, each bay framed by a pair of slender white columns,
                teak casements with transom set back behind the column line
  pent eave     very deep dark-brown eave on exposed rafters, tiled on top
  attic         row of short white posts (vent band) between two rails
  main eave     the same deep rafter eave, dark brown tiled hip roof above
  tower         white block with a scalloped parapet, ball-capped corner pinnacles and a grey stepped 'candi' relief on
                each face; small white storey with a window band; three wide dark meru tiers; grey-green spire with
                six 'jambu air' balls (the 'tusuk sate')
Footprint / wing layout measured on the Esri ortho z19 (R2 report section 3, +-1 m); heights ESTIMATED (+-10 %).
All numbers live in SPEC.
"""
import math

from braga_geo import cylinder
from braga_row_buildings import Fac, hip_roof, arch_ring, tri

SPEC = {
    "front_len": 112.0,            # u 0..112 (x -48 .. +64)
    "wing_depth": 15.0,
    "rear_wing": [-37.0, -24.0],
    "t_wing": [33.0, 73.0, -83.0],
    "end_pav": 13.0,               # end pavilions step forward 1.5 m
    "centre": [44.0, 68.0],        # centre pavilion steps forward 3 m
    "porch": [49.0, 63.0, 8.5],
    "gf": 5.0,                     # ground floor top
    "pent": 9.9,                   # pent eave line (top of the loggia)
    "attic": [10.5, 12.4],         # vent band
    "eave": 13.0,                  # main eave
    "roof_rise": 5.0,
    "eave_out": 2.0,               # main eave overhang
    "pent_out": 1.7,
    "bay": 4.0,
    "loggia_depth": 1.1,
    "umbul_umbul": True,           # curved red / white banners along the central path (events, Street View 2024 / 2025)
    "tower": {"w": 10.5, "d": -2.0, "base_top": 19.6,      # front face flush with the centre pavilion (d 3.25)
              "upper_w": 7.2, "upper_top": 22.6,
              "tiers": [[13.0, 8.4, 22.6, 23.9], [10.2, 6.6, 24.5, 25.6], [7.6, 3.6, 26.1, 27.4]], "spire_top": 33.0},
}
WALL, PLINTH, ROOF = "sate_wall_white", "stone_batukali", "roof_tile_sate"
EAVE, WOOD, GLASS, DARK = "sate_eave_wood", "sate_window_wood", "window_glass", "cafe_interior_dark"


def side(F, u, d, n, name):
    """Sub-frame sharing F's geometry: origin at (u, d) of F, outward normal n in F's (u, d) axes."""
    A = F.xf((u, d, 0.0))[:2]
    N = (F.U[0] * n[0] + F.N[0] * n[1], F.U[1] * n[0] + F.N[1] * n[1])
    s = Fac(A, N, F.gz, g=F.g, slots=F.slots, name=F.name + name, lit_pct=F.lit_pct)
    s.lights, s.int_lights = F.lights, F.int_lights
    s.grime_g = getattr(F, "grime_g", None)
    return s


def medallion(F, uc, zc, r, d, slot):
    """Round wall medallion (octagon of boxes) on plane d."""
    for k in range(8):                                                                   # 8 slices -> near-round disc
        a = math.pi / 2 * (k + 0.5) / 8
        w, h = r * math.cos(a), r * math.sin(a)
        F.bx(uc - w, uc + w, d, d + 0.08, zc - h, zc + h, slot)
    F.bx(uc - r * 0.5, uc + r * 0.5, d + 0.08, d + 0.12, zc - r * 0.5, zc + r * 0.5, slot)   # raised centre


def crest(F, uc, zc, d, rw):
    """Oval coat-of-arms medallion (photo of the real one) in a bronze oval frame on plane d; rw = half width."""
    rh = rw * 1.42
    F.sign(uc, zc, rw * 2.0, rh * 2.0, "sate_crest_jabar", d=d + 0.07)
    n = 20
    for k in range(n):                                                                    # oval frame ring
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, r: (uc + r * rw * math.cos(a), zc + r * rh * math.sin(a))
        (ua, za), (ub, zb), (uc2, zc2), (ud, zd) = p(a0, 1.0), p(a1, 1.0), p(a1, 1.12), p(a0, 1.12)
        F.quad((ua, d + 0.09, za), (ub, d + 0.09, zb), (uc2, d + 0.09, zc2), (ud, d + 0.09, zd), (0, 1, 0), "sate_eave_wood")
    F.bx(uc - rw * 1.15, uc + rw * 1.15, d, d + 0.06, zc - rh * 1.15, zc + rh * 1.15, WALL)   # backing plate
    F.lights.append(F.xf((uc, d + 1.2, zc - rh - 0.6)))


GRIME_ROWS = {"base_damp": 0, "streaks": 1, "soot": 2, "blotch": 3}   # rows of the grime_decals atlas (facade_generator)


def grime(F, u0, u1, z0, z1, d, band):
    """Alpha grime decal facing +d on plane d (1.2 cm in front). Geometry goes to F.grime_g (own object, slot 0 =
    grime_decals); UV u in metres with a per-call offset so neighbouring decals do not repeat."""
    if u1 - u0 < 0.05 or z1 - z0 < 0.05:
        return
    g = F.grime_g
    off = (F.rnd.random() * 40.0)
    b = len(g["verts"])
    for (u, z) in ((u0, z0), (u1, z0), (u1, z1), (u0, z1)):
        g["verts"].append(F.xf((u, d + 0.012, z)))
    v0, v1 = GRIME_ROWS[band] * 0.25 + 0.004, (GRIME_ROWS[band] + 1) * 0.25 - 0.004
    g["uvs"] += [(u0 + off, v0), (u1 + off, v0), (u1 + off, v1), (u0 + off, v1)]
    g["faces"].append((b, b + 1, b + 2, b + 3))
    g["material_indices"].append(0)


def gaps(u0, u1, holes, pad=0.1):
    """Intervals of u0..u1 not covered by the (a, b) holes (padded)."""
    out, cur = [], u0
    for a, b in sorted(holes):
        if a - pad > cur:
            out.append((cur, a - pad))
        cur = max(cur, b + pad)
    if cur < u1:
        out.append((cur, u1))
    return out


# ------------------------------------------------------------------------------------------------- small parts
def rafter_eave(F, u0, u1, d, out, z, pitch=0.42, tiles=True, spacing=0.6):
    """Deep eave on exposed rafters along u0..u1 from the wall plane d out to d + out at height z (soffit level):
    tiled top sloping up to the wall, boarded soffit, rafter ends, dark fascia."""
    rise = out * pitch
    if tiles:
        F.quad((u0, d, z + 0.2 + rise), (u0, d + out, z + 0.2), (u1, d + out, z + 0.2), (u1, d, z + 0.2 + rise), (0, 1, 2.2), ROOF)
    F.quad((u0, d + out, z + 0.2), (u0, d, z + 0.2 + rise), (u1, d, z + 0.2 + rise), (u1, d + out, z + 0.2), (0, -1, -2.2), EAVE)
    F.bx(u0, u1, d + out - 0.06, d + out + 0.04, z - 0.05, z + 0.25, EAVE)              # fascia board
    n = max(1, int((u1 - u0) / spacing))
    for k in range(n + 1):                                                              # exposed rafters
        uu = u0 + (u1 - u0) * k / n
        F.quad((uu - 0.05, d, z + rise), (uu - 0.05, d + out - 0.06, z), (uu - 0.05, d + out - 0.06, z + 0.16),
               (uu - 0.05, d, z + rise + 0.16), (-1, 0, 0), EAVE)
        F.quad((uu + 0.05, d + out - 0.06, z), (uu + 0.05, d, z + rise), (uu + 0.05, d, z + rise + 0.16),
               (uu + 0.05, d + out - 0.06, z + 0.16), (1, 0, 0), EAVE)
        F.quad((uu - 0.05, d, z + rise), (uu + 0.05, d, z + rise), (uu + 0.05, d + out - 0.06, z), (uu - 0.05, d + out - 0.06, z),
               (0, 0, -1), EAVE)
    F.bx(u0, u1, d, d + 0.18, z + rise - 0.25, z + rise + 0.05, WALL)                   # wall plate band


def fanlight(F, uc, zc, r, d):
    """Semicircular teak fanlight with radial bars (sunburst) at plane d."""
    n = 14
    lit = F.lit(f"f{uc:.1f}{zc:.1f}")
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        tri(F, (uc, d, zc), (uc + r * math.cos(a0), d, zc + r * math.sin(a0)), (uc + r * math.cos(a1), d, zc + r * math.sin(a1)),
            "window_lit_warm" if lit else GLASS)
    for k in range(1, 8):                                                               # radial bars
        a = math.pi * k / 8
        ca, sa = math.cos(a), math.sin(a)
        nx, nz = -sa * 0.03, ca * 0.03
        F.quad((uc + nx, d + 0.03, zc + nz), (uc - nx, d + 0.03, zc - nz), (uc + r * ca - nx, d + 0.03, zc + r * sa - nz),
               (uc + r * ca + nx, d + 0.03, zc + r * sa + nz), (0, 1, 0), WOOD)
    arch_ring(F, uc, zc, r * 0.38, r * 0.46, d, d + 0.04, WOOD, n=8)                    # inner hub ring
    arch_ring(F, uc, zc, r - 0.06, r, d, d + 0.05, WOOD, n=14)


def casement(F, u0, u1, z0, z1, d, transom=None, cols=2):
    """Teak casement window (glass + frame) at plane d, facing +d."""
    F.bx(u0, u1, d - 0.02, d, z0, z1, "window_lit_warm" if F.lit(f"c{u0:.1f}{z0:.1f}") else GLASS)
    fw = 0.08
    for a, b, c, e in ((u0, u1, z0, z0 + fw), (u0, u1, z1 - fw, z1), (u0, u0 + fw, z0, z1), (u1 - fw, u1, z0, z1)):
        F.bx(a, b, d, d + 0.07, c, e, WOOD)
    tz = transom if transom is not None else z1 - (z1 - z0) * 0.28
    F.bx(u0, u1, d, d + 0.07, tz - 0.04, tz + 0.04, WOOD)
    for k in range(1, cols):
        um = u0 + (u1 - u0) * k / cols
        F.bx(um - 0.035, um + 0.035, d, d + 0.06, z0, z1, WOOD)
    for k in range(1, 3):                                                              # glazing bars in the transom light
        um = u0 + (u1 - u0) * k / 3
        F.bx(um - 0.02, um + 0.02, d, d + 0.05, tz, z1, WOOD)


def column(F, u, d, z0, z1, r=0.13):
    """Slender white column: square base + plinth, 10-sided shaft with entasis, capital block."""
    F.bx(u - r - 0.08, u + r + 0.08, d - r - 0.08, d + r + 0.08, z0, z0 + 0.32, WALL)
    cylinder(F.g, u, d, z0 + 0.32, z1 - 0.36, r, 10, F.S(WALL), xf=F.xf, r_top=r * 0.86)
    F.bx(u - r - 0.03, u + r + 0.03, d - r - 0.03, d + r + 0.03, z1 - 0.36, z1 - 0.22, WALL)
    F.bx(u - r - 0.1, u + r + 0.1, d - r - 0.1, d + r + 0.1, z1 - 0.22, z1, WALL)


# ------------------------------------------------------------------------------------------------- wing facade
def facade(F, u0, u1, s, d=0.0, bay=None):
    """One straight facade run u0..u1 on plane d with the full layer stack (GF arches, loggia, pent eave, attic)."""
    gf, pent, (a0, a1), ev = s["gf"], s["pent"], s["attic"], s["eave"]
    bay = bay or s["bay"]
    n = max(1, round((u1 - u0) / bay))
    w = (u1 - u0) / n
    ld = s["loggia_depth"]
    # ground floor: wall skin with arched window openings
    gw, gsill, gtop = 1.7, 0.95, 3.25
    ops = [(u0 + w * (k + 0.5) - gw / 2, u0 + w * (k + 0.5) + gw / 2, gsill, gtop) for k in range(n)]
    F.skin(u0, u1, -0.6, gf, ops, WALL, d=d)
    for k in range(n):
        c = u0 + w * (k + 0.5)
        casement(F, c - gw / 2, c + gw / 2, gsill, gtop, d - 0.3, transom=gtop - 0.55)
        fanlight(F, c, gtop, gw / 2 - 0.02, d + 0.01)
        arch_ring(F, c, gtop, gw / 2, gw / 2 + 0.24, d, d + 0.12, WALL, n=12)           # moulded hood
        F.bx(c - 0.15, c + 0.15, d + 0.06, d + 0.18, gtop + gw / 2 + 0.05, gtop + gw / 2 + 0.5, WALL)   # keystone
        F.bx(c - gw / 2 - 0.15, c + gw / 2 + 0.15, d, d + 0.12, gsill - 0.12, gsill, WALL)   # sill
    F.bx(u0, u1, d - 0.05, d + 0.14, -0.6, 0.75, PLINTH)                                 # andesite plinth
    F.bx(u0, u1, d, d + 0.2, 0.75, 0.85, WALL)
    F.bx(u0, u1, d, d + 0.22, gf - 0.3, gf, WALL)                                        # string course
    # loggia: piers at the bay joints, column pairs, recessed teak windows
    F.bx(u0, u1, d - ld - 0.3, d - ld, gf, pent, WALL)                                   # back wall of the loggia
    F.bx(u0, u1, d - ld, d, gf - 0.02, gf + 0.02, "floor_tiles_cream")
    for k in range(n + 1):
        uk = u0 + w * k
        F.bx(uk - 0.45, uk + 0.45, d - ld, d + 0.1, gf, pent, WALL)                      # square pier
        F.bx(uk - 0.55, uk + 0.55, d, d + 0.16, gf, gf + 0.25, WALL)
        F.bx(uk - 0.55, uk + 0.55, d, d + 0.16, pent - 0.35, pent - 0.15, WALL)
    for k in range(n):
        c = u0 + w * (k + 0.5)
        for su in (-1, 1):
            column(F, c + su * (w / 2 - 0.85), d - 0.15, gf, pent - 0.4)
        casement(F, c - (w / 2 - 1.15), c + (w / 2 - 1.15), gf + 0.5, pent - 0.75, d - ld, cols=3)
        F.bx(c - w / 2 + 0.45, c + w / 2 - 0.45, d - ld, d + 0.05, pent - 0.4, pent - 0.1, WALL)   # lintel beam
        F.bx(c - w / 2 + 0.45, c + w / 2 - 0.45, d - 0.25, d - 0.05, gf, gf + 0.55, WALL)  # low parapet
    rafter_eave(F, u0, u1, d, s["pent_out"], pent)
    # attic vent band: short white posts between rails, dark behind
    F.bx(u0, u1, d - 0.5, d - 0.3, a0, a1, DARK)
    F.bx(u0, u1, d - 0.3, d + 0.05, a0 - 0.05, a0 + 0.12, WALL)
    F.bx(u0, u1, d - 0.3, d + 0.05, a1 - 0.12, a1 + 0.05, WALL)
    m = int((u1 - u0) / 0.42)
    for k in range(m + 1):
        uu = u0 + (u1 - u0) * k / m
        big = k % 8 == 0
        F.bx(uu - (0.16 if big else 0.07), uu + (0.16 if big else 0.07), d - 0.3, d + (0.08 if big else 0.0), a0 + 0.12, a1 - 0.12, WALL)
    F.bx(u0, u1, d - 0.3, d + 0.05, a1 + 0.05, ev, WALL)
    rafter_eave(F, u0, u1, d, s["eave_out"], ev, tiles=False)
    # weathering (Gedung Sate is repainted often: light rising damp, run-off under the string course and the sills,
    # soot under both eaves, a few stains on the piers)
    holes = [(c - gw / 2 - 0.3, c + gw / 2 + 0.3) for c in (u0 + w * (k + 0.5) for k in range(n))]
    for a, b in gaps(u0, u1, holes):
        grime(F, a, b, 0.85, 0.85 + F.rnd.uniform(0.5, 0.9), d + 0.02, "base_damp")
        grime(F, a, b, gf - 0.3 - F.rnd.uniform(0.7, 1.2), gf - 0.3, d + 0.02, "streaks")
    for c in (u0 + w * (k + 0.5) for k in range(n)):
        grime(F, c - gw / 2 - 0.1, c + gw / 2 + 0.1, 0.25, gsill - 0.12, d + 0.14, "streaks")
    for k in range(n + 1):
        uk = u0 + w * k
        grime(F, uk - 0.45, uk + 0.45, pent - 0.35 - F.rnd.uniform(0.8, 1.6), pent - 0.35, d + 0.1, "streaks")
        if F.rnd.random() < 0.35:
            zb = F.rnd.uniform(gf + 0.5, pent - 2.0)
            grime(F, uk - 0.45, uk + 0.45, zb, zb + F.rnd.uniform(0.6, 1.2), d + 0.1, "blotch")
    grime(F, u0, u1, gf, pent - 0.4, d - ld, "soot")
    grime(F, u0, u1, a1 + 0.05, ev, d + 0.05, "soot")


# ------------------------------------------------------------------------------------------------- tower
def frustum(F, uc, dc, w0, w1, z0, z1, slot):
    """Square meru tier: wide flat skirt (w0 at z0) rising to w1 at z1, dark rafter soffit underneath."""
    a, b = w0 / 2, w1 / 2
    c0 = [(uc - a, dc - a), (uc + a, dc - a), (uc + a, dc + a), (uc - a, dc + a)]
    c1 = [(uc - b, dc - b), (uc + b, dc - b), (uc + b, dc + b), (uc - b, dc + b)]
    for i in range(4):
        p, q = c0[i], c0[(i + 1) % 4]
        r, t = c1[(i + 1) % 4], c1[i]
        mx, my = (p[0] + q[0]) / 2 - uc, (p[1] + q[1]) / 2 - dc
        F.quad((p[0], p[1], z0), (q[0], q[1], z0), (r[0], r[1], z1), (t[0], t[1], z1), (mx, my, (a - b) * 1.2), slot)
    F.bx(uc - a, uc + a, dc - a, dc + a, z0 - 0.3, z0, EAVE)                             # fascia band
    for k in range(int(w0 / 0.55)):                                                     # soffit rafters on 4 sides
        t = -a + 0.3 + k * 0.55
        for (x0, x1, y0, y1) in ((uc + t - 0.04, uc + t + 0.04, dc - a, dc - b), (uc + t - 0.04, uc + t + 0.04, dc + b, dc + a),
                                 (uc - a, uc - b, dc + t - 0.04, dc + t + 0.04), (uc + b, uc + a, dc + t - 0.04, dc + t + 0.04)):
            F.bx(x0, x1, y0, y1, z0 - 0.5, z0 - 0.3, EAVE)
    F.bx(uc - b, uc + b, dc - b, dc + b, z1, z1 + 0.08, slot)


def candi_relief(F, uc, z0, d):
    """Grey stepped 'candi' relief on a tower face: 9 receding steps, a central slot and a cap stone."""
    for k in range(9):
        w = 4.2 - k * 0.42
        F.bx(uc - w / 2, uc + w / 2, d, d + 0.38 - k * 0.025, z0 + k * 0.42, z0 + k * 0.42 + 0.3, "sate_candi_grey")
    F.bx(uc - 0.18, uc + 0.18, d + 0.38, d + 0.42, z0 + 1.2, z0 + 3.0, DARK)
    F.bx(uc - 0.4, uc + 0.4, d, d + 0.3, z0 + 3.8, z0 + 4.4, "sate_candi_grey")
    F.bx(uc - 2.4, uc + 2.4, d, d + 0.45, z0 - 0.6, z0, "sate_candi_grey")             # base ledge


def tower(F, s, uc, ev):
    T = s["tower"]
    dc, tw, bt = T["d"], T["w"], T["base_top"]
    a = tw / 2
    F.bx(uc - a, uc + a, dc - a, dc + a, ev, bt, WALL)
    faces = (((0, 1), (uc - a, dc + a)), ((0, -1), (uc + a, dc - a)), ((1, 0), (uc + a, dc + a)), ((-1, 0), (uc - a, dc - a)))
    for n, (fu, fd) in faces:
        Fs = side(F, fu, fd, n, f"_tw{n}")
        candi_relief(Fs, a, ev + 1.6, 0.0)
        Fs.bx(-0.1, tw + 0.1, 0.0, 0.25, bt - 1.0, bt - 0.75, WALL)                       # frieze band
        for k in range(int(tw / 0.5)):
            Fs.bx(0.25 + k * 0.5 - 0.1, 0.25 + k * 0.5 + 0.1, 0.0, 0.18, bt - 1.25, bt - 1.0, WALL)
        Fs.bx(-0.15, tw + 0.15, 0.0, 0.35, bt - 0.2, bt, WALL)                            # parapet cornice
        Fs.grime_g = F.grime_g
        grime(Fs, 0.5, tw - 0.5, bt - 1.25 - Fs.rnd.uniform(1.0, 1.8), bt - 1.25, 0.0, "streaks")
        grime(Fs, a - 2.1, a + 2.1, ev + 1.0, ev + 1.6 + 0.4, 0.45, "streaks")
        for k in range(int(tw / 0.42)):                                                  # scalloped cresting
            Fs.bx(0.21 + k * 0.42 - 0.13, 0.21 + k * 0.42 + 0.13, 0.05, 0.25, bt, bt + 0.22, WALL)
            Fs.bx(0.21 + k * 0.42 - 0.08, 0.21 + k * 0.42 + 0.08, 0.05, 0.25, bt + 0.22, bt + 0.32, WALL)
    for cu, cd in ((uc - a, dc - a), (uc + a, dc - a), (uc + a, dc + a), (uc - a, dc + a)):   # corner pinnacles
        F.bx(cu - 0.5, cu + 0.5, cd - 0.5, cd + 0.5, ev, bt + 0.3, WALL)
        F.bx(cu - 0.4, cu + 0.4, cd - 0.4, cd + 0.4, bt + 0.3, bt + 1.2, WALL)
        F.bx(cu - 0.5, cu + 0.5, cd - 0.5, cd + 0.5, bt + 1.2, bt + 1.35, WALL)
        for j in range(4):
            r = 0.32 * math.sin(math.pi * (j + 0.5) / 4)
            F.bx(cu - r, cu + r, cd - r, cd + r, bt + 1.35 + j * 0.16, bt + 1.51 + j * 0.16, WALL)
    # upper storey with a window band (6 lights per face between short white posts)
    uw, ut = T["upper_w"], T["upper_top"]
    b = uw / 2
    F.bx(uc - b + 0.3, uc + b - 0.3, dc - b + 0.3, dc + b - 0.3, bt, ut, WALL)
    for n, (fu, fd) in (((0, 1), (uc - b, dc + b)), ((0, -1), (uc + b, dc - b)), ((1, 0), (uc + b, dc + b)), ((-1, 0), (uc - b, dc - b))):
        Fs = side(F, fu, fd, n, f"_tu{n}")
        Fs.bx(0.0, uw, -0.3, 0.0, bt, bt + 0.9, WALL)
        for k in range(7):
            Fs.bx(k * uw / 6 - 0.17, k * uw / 6 + 0.17, -0.3, 0.05, bt + 0.9, ut - 0.35, WALL)
        for k in range(6):
            casement(Fs, k * uw / 6 + 0.2, (k + 1) * uw / 6 - 0.2, bt + 1.0, ut - 0.45, -0.3, cols=1)
        Fs.bx(-0.1, uw + 0.1, -0.3, 0.12, ut - 0.35, ut, WALL)
    for (w0, w1, z0, z1) in T["tiers"]:
        frustum(F, uc, dc, w0, w1, z0, z1, ROOF)
        F.bx(uc - w1 / 2 + 0.25, uc + w1 / 2 - 0.25, dc - w1 / 2 + 0.25, dc + w1 / 2 - 0.25, z1, z1 + 0.6, WALL)
    top = T["tiers"][-1][3] + 0.6
    F.bx(uc - 0.45, uc + 0.45, dc - 0.45, dc + 0.45, top, top + 0.5, "sate_spire_green")
    st, z = T["spire_top"], top + 0.5
    seg = (st - z) / 7.2
    for k in range(6):                                                                   # the six 'jambu air' balls
        zc = z + seg * (k + 0.7)
        rr = 0.36 - k * 0.03
        cylinder(F.g, uc, dc, zc - seg / 2, zc + seg / 2, 0.06, 6, F.S("sate_spire_green"), xf=F.xf)
        for j in range(5):
            r0 = rr * math.sin(math.pi * j / 5)
            r1 = rr * math.sin(math.pi * (j + 1) / 5)
            cylinder(F.g, uc, dc, zc - rr + j * 2 * rr / 5, zc - rr + (j + 1) * 2 * rr / 5, max(r0, 0.02), 10,
                     F.S("sate_spire_green"), xf=F.xf, r_top=max(r1, 0.02))
    cylinder(F.g, uc, dc, st - seg * 0.5, st, 0.04, 6, F.S("sate_spire_green"), xf=F.xf, r_top=0.005)
    F.int_lights.append(F.xf((uc, dc, (bt + ut) / 2)))
    for k in range(4):                                                                    # tower floodlights on the roof
        an = math.pi / 2 * k + math.pi / 4
        F.lights.append(F.xf((uc + math.cos(an) * (a + 1.0), dc + math.sin(an) * (a + 1.0), ev + 0.4)))


# ------------------------------------------------------------------------------------------------- building
def build(F, s=SPEC):
    from braga_geo import new_geo
    F.grime_g = new_geo()
    L, wd, ev, rise = s["front_len"], s["wing_depth"], s["eave"], s["roof_rise"]
    ep, (c0, c1) = s["end_pav"], s["centre"]
    r0, r1 = s["rear_wing"]
    t0, t1, tf = s["t_wing"]
    eo = s["eave_out"]
    # massing (kept behind the facade layers: the loggia back wall sits at d = -1.4)
    F.bx(0, L, -wd, -1.5, -0.6, ev, WALL)
    F.bx(0, L, r0, r1, -0.6, ev, WALL)
    for a, b in ((0, ep), (L - ep, L), (c0, c1)):
        F.bx(a, b, r1, -wd, -0.6, ev, WALL)
    F.bx(t0, t1, tf, r0, -0.6, ev, WALL)
    # roofs: deep overhang on every side
    hip_roof(F, -eo, L + eo, -wd - eo, eo, ev + 0.6, rise, ROOF)
    hip_roof(F, -eo, L + eo, r0 - eo, r1 + eo, ev + 0.6, rise * 0.8, ROOF)
    hip_roof(F, t0 - eo, t1 + eo, tf - eo, r0 + eo, ev + 0.6, rise, ROOF)
    for a, b in ((0, ep), (L - ep, L)):
        F.bx(a, b, -wd, 0.0, -0.6, ev + 0.6, WALL)
        hip_roof(F, a - eo, b + eo, -wd - eo, 1.5 + eo, ev + 1.2, rise + 0.8, ROOF)
    F.bx(c0, c1, -wd, 1.5, -0.6, ev + 0.4, WALL)
    hip_roof(F, c0 - eo, c1 + eo, -wd - eo, 3.0 + eo, ev + 1.0, rise + 0.4, ROOF)
    # front facades
    for a, b in ((ep, c0), (c1, L - ep)):
        facade(F, a, b, s, d=0.0)
    for a, b in ((0, ep), (L - ep, L)):
        facade(F, a + 0.9, b - 0.9, dict(s, eave=ev + 0.6), d=1.5, bay=3.7)
        for uu in (a, b - 0.9):                                                          # rusticated corner piers
            F.bx(uu, uu + 0.9, 0.0, 1.75, -0.6, ev + 0.6, WALL)
            for k in range(int(ev / 0.6)):
                F.bx(uu - 0.04, uu + 0.94, 1.7, 1.8, k * 0.6, k * 0.6 + 0.45, WALL)
    facade(F, c0 + 1.0, c1 - 1.0, dict(s, eave=ev + 0.4), d=3.0, bay=3.6)
    for uu in (c0, c1 - 1.0):
        F.bx(uu, uu + 1.0, 1.5, 3.2, -0.6, ev + 0.4, WALL)
    # end facades (east / west), seen from the side streets
    for Fs in (side(F, 0.0, -wd, (-1, 0), "_endW"), side(F, L, 1.5, (1, 0), "_endE")):
        facade(Fs, 0.5, wd + 1.0, dict(s, eave=ev + 0.6), d=0.0, bay=4.0)
    # entrance porch: three-arch arcade, coat of arms, terracotta hip roof on rafters
    p0, p1, pf = s["porch"]
    F.bx(p0 - 1.0, p1 + 1.0, 3.0, pf, -0.6, 0.15, "granite_dark")
    for k in range(4):
        F.bx(p0 - 1.0, p1 + 1.0, pf + k * 0.35, pf + (k + 1) * 0.35, -0.6, 0.15 - (k + 1) * 0.04, "granite_dark")
    pw = (p1 - p0) / 3
    for k in range(4):
        uc = p0 + k * pw
        F.bx(uc - 0.55, uc + 0.55, pf - 1.2, pf, 0.15, 5.0, WALL)
        F.bx(uc - 0.7, uc + 0.7, pf - 1.35, pf + 0.15, 0.15, 0.9, WALL)
        F.bx(uc - 0.7, uc + 0.7, pf - 1.35, pf + 0.15, 4.6, 5.0, WALL)
    for k in range(3):
        uc = p0 + pw * (k + 0.5)
        arch_ring(F, uc, 3.4, pw / 2 - 0.55, pw / 2 - 0.1, pf - 1.2, pf, WALL, n=12)
        F.bx(uc - 0.15, uc + 0.15, pf, pf + 0.12, 3.4 + pw / 2 - 0.2, 3.4 + pw / 2 + 0.3, WALL)
    F.bx(p0 - 0.5, p1 + 0.5, 3.0, pf + 0.25, 5.0, 6.3, WALL)
    rafter_eave(F, p0 - 0.5, p1 + 0.5, pf + 0.25, 1.6, 6.3, pitch=0.5)
    hip_roof(F, p0 - 1.0, p1 + 1.0, 3.0, pf + 1.8, 6.7, 2.0, "roof_tile_red")
    F.bx(p0 + 1.2, p1 - 1.2, 3.0, 3.06, 0.15, 4.0, WOOD)                                  # main doors
    fanlight(F, (p0 + p1) / 2, 4.0, 1.4, 3.07)
    crest(F, (p0 + p1) / 2, 5.55, pf + 0.26, 0.62)                                        # West Java coat of arms
    for uc in (p0 + 0.0, p1 - 0.0):
        crest(F, uc, 3.9, pf + 0.16, 0.42)
    F.int_lights.append(F.xf(((p0 + p1) / 2, pf - 2.0, 4.5)))
    tower(F, s, (c0 + c1) / 2, ev)
    for k in range(10):                                                                   # facade floodlights in the lawn
        F.lights.append(F.xf((5.0 + k * 11.3, 7.0, 0.3)))
    return s["tower"]["spire_top"]


def fence_run(F, pts, gates=(), pier=3.5):
    """White pier + low wall + iron bar fence along a polyline in F's (u, d) frame (bends / curves allowed): piers at
    every vertex of the resampled line, panels between them in their own rotated sub-frames; follows the ground."""
    # resample to ~pier spacing, keeping the polyline shape
    pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 0.05]          # drop duplicate points
    out = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        L = math.dist(p, q)
        n = max(1, round(L / pier))
        for k in range(1, n + 1):
            out.append((p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n))
    for p in out:                                                                         # piers
        Fp = side(F, p[0], p[1], (0, 1), "_pier")
        Fp.zf, Fp.follow_all = F.zf, True
        Fp.bx(-0.32, 0.32, -0.32, 0.32, -0.4, 0.3, "stone_batukali")
        Fp.bx(-0.27, 0.27, -0.27, 0.27, 0.3, 1.95, WALL)
        Fp.bx(-0.35, 0.35, -0.35, 0.35, 1.95, 2.08, WALL)
        for j in range(3):
            r = 0.27 - j * 0.07
            Fp.bx(-r, r, -r, r, 2.08 + j * 0.08, 2.16 + j * 0.08, WALL)
    for p, q in zip(out, out[1:]):                                                        # panels
        L = math.dist(p, q)
        t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        Fs = side(F, p[0], p[1], (-t[1], t[0]), "_panel")
        Fs.zf, Fs.follow_all = F.zf, True
        Fs.grime_g = getattr(F, "grime_g", None)
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        if any(abs(mid[0] - g[0]) < g[1] / 2 and abs(mid[1] - g[2]) < 1.0 for g in gates):
            Fs.railing(0.32, L - 0.32, 0.0, 2.1, 0.0, "iron_fence", 0.13)               # gate leaves: bars to the ground
            continue
        Fs.bx(0.27, L - 0.27, -0.13, 0.13, -0.4, 0.7, WALL)
        Fs.bx(0.27, L - 0.27, -0.16, 0.16, 0.7, 0.76, WALL)                                # coping
        Fs.railing(0.27, L - 0.27, 0.76, 1.05, 0.0, "iron_fence", 0.12)
        if Fs.grime_g is not None:
            Fs._follow = True
            grime(Fs, 0.27, L - 0.27, -0.05, 0.65, 0.14, "base_damp")
            Fs._follow = False


def arc_pts(c, r, a0, a1, n=8):
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def forecourt(F, s=SPEC, fence_d=104.0, gate_u=56.0):
    """Front of Gedung Sate to Jl. Diponegoro (ortho + Street View 2024 'Mei 2024' pano): the centre is OPEN - an
    asphalt apron from the road, a wide raised paved terrace with three low steps along its front and rounded front
    corners, and the long paved axis to the porch; lawns with palms either side. The white-pier iron fence runs along the
    walk and, at the plaza, bends round (quarter curves) and turns back into the grounds along the terrace sides."""
    L = s["front_len"]
    PL0, PL1 = gate_u - 19.0, gate_u + 19.0                       # plaza mouth (u)
    DF = fence_d - 7.0                                            # terrace front (the steps); apron between
    DB = 72.0                                                     # terrace back
    R = 6.0                                                       # fence bend radius
    # lawns
    F.bx(-15, PL0 - 0.3, 0.6, fence_d, -0.4, 0.02, "turf_green")
    F.bx(PL1 + 0.3, L + 15, 0.6, fence_d, -0.4, 0.02, "turf_green")
    F.bx(PL0 - 0.3, PL1 + 0.3, 0.6, DB, -0.4, 0.02, "turf_green")
    # central paved axis + drop-off at the porch
    F.bx(gate_u - 6.0, gate_u + 6.0, 9.0, DB, 0.02, 0.06, "sidewalk_andesite")
    F.bx(gate_u - 24.0, gate_u + 24.0, 9.0, 22.0, 0.02, 0.06, "sidewalk_andesite")
    # asphalt apron from the walk to the steps: built as the drivable PAVED_DRIVE_GEDUNG_SATE pad by build_landmarks
    # raised terrace with three steps (rounded front corners as stepped quarter rings)
    prev_follow = F._follow
    F._follow = F.zf is not None                                                          # the whole terrace sits on the ground
    for k, (h, inset) in enumerate(((0.15, 0.0), (0.3, 0.45), (0.45, 0.9))):
        F.bx(PL0 + R, PL1 - R, DB, DF - inset, -0.3, h, "granite_dark" if k == 0 else "sidewalk_andesite")
        F.bx(PL0 + inset, PL1 - inset, DB, DF - R, -0.3, h, "granite_dark" if k == 0 else "sidewalk_andesite")
        for cu, sg in ((PL0 + R, -1), (PL1 - R, 1)):
            for j in range(8):
                a0, a1 = math.pi / 2 * j / 8, math.pi / 2 * (j + 1) / 8
                r = R - inset
                p0 = (cu + sg * r * math.sin(a0), DF - R + r * math.cos(a0))
                p1 = (cu + sg * r * math.sin(a1), DF - R + r * math.cos(a1))
                tri(F, (cu, DF - R, h), (p0[0], p0[1], h), (p1[0], p1[1], h), "sidewalk_andesite" if k else "granite_dark")
                F.quad((p0[0], p0[1], -0.3), (p1[0], p1[1], -0.3), (p1[0], p1[1], h), (p0[0], p0[1], h),
                       ((p0[0] + p1[0]) / 2 - cu, (p0[1] + p1[1]) / 2 - DF + R, 0), "granite_dark", both=True)
    F._follow = prev_follow
    # palms / shrubs / garden lamps / flower beds
    for k, (pu, pd) in enumerate([(gate_u - 10, 40), (gate_u + 10, 40), (gate_u - 10, 62), (gate_u + 10, 62), (gate_u - 30, 55),
                                  (gate_u + 30, 55), (PL0 - 6, 95), (PL1 + 6, 95)]):
        F.trees.append((F.xf((pu, pd, 0.0)), "palm", 16.0 if k < 4 else 13.0))
    for k in range(7):
        F.shrubs.append((F.xf((gate_u - 7.0, 26.0 + k * 7.0, 0.3)), 0.6))
        F.shrubs.append((F.xf((gate_u + 7.0, 26.0 + k * 7.0, 0.3)), 0.6))
    for k in range(4):
        for su in (-7.5, 7.5):
            uu, dd = gate_u + su, 30 + k * 12
            cylinder(F.g, uu, dd, 0.0, 3.2, 0.07, 8, F.S("metal_lamp_paint"), xf=F.xf)
            F.bx(uu - 0.2, uu + 0.2, dd - 0.2, dd + 0.2, 3.2, 3.6, "lamp_glass")
            F.int_lights.append(F.xf((uu, dd, 3.4)))
    for cu in (PL0 + 2.0, PL1 - 2.0):                                                     # flower beds on the terrace corners
        F.bx(cu - 1.2, cu + 1.2, DB + 2.0, DB + 9.0, 0.45, 0.75, "concrete_stained")
        for j in range(4):
            F.shrubs.append((F.xf((cu, DB + 3.0 + j * 1.8, 0.85)), 0.55))
    # fence: west run -> bend -> back along the terrace side; mirrored on the east
    west = [(-15.0, fence_d), (PL0 - R, fence_d)] + arc_pts((PL0 - R, fence_d - R), R, math.pi / 2, 0.0) + [(PL0, DB)]
    east = [(L + 15.0, fence_d), (PL1 + R, fence_d)] + arc_pts((PL1 + R, fence_d - R), R, math.pi / 2, math.pi) + [(PL1, DB)]
    side_gates = [(gate_u - 40.0, 6.0, fence_d), (gate_u + 40.0, 6.0, fence_d)]            # service gates in the long runs
    fence_run(F, west, gates=side_gates)
    fence_run(F, east, gates=side_gates)


def cloth(F, nu, nv, pos, slot):
    """Cloth grid for the AC ksFlags shader (waves in the game; CSP drives it with the session wind).
    pos(t, s) -> (u, d, z) in F's frame for t, s in 0..1; UV = (t, s) with t = 0 on the attached edge.
    Both faces are written (own vertices) so the cloth is visible from either side."""
    g = F.g
    for side_ in (0, 1):
        b = len(g["verts"])
        for j in range(nv + 1):
            for i in range(nu + 1):
                t, s_ = i / nu, j / nv
                g["verts"].append(F.xf(pos(t, s_)))
                g["uvs"].append((t, s_))
        for j in range(nv):
            for i in range(nu):
                q = (b + j * (nu + 1) + i, b + j * (nu + 1) + i + 1, b + (j + 1) * (nu + 1) + i + 1, b + (j + 1) * (nu + 1) + i)
                g["faces"].append(q if side_ == 0 else q[::-1])
                g["material_indices"].append(F.S(slot))


def flagpole(F, u, d, h=18.0):
    """White flagpole on a stepped base, halyard, truck, and the red-white flag as real cloth (ksFlags):
    3.0 x 2.0 m, 16 x 10 grid, resting shape already rippled and sagging so it reads as fabric in still renders."""
    for k in range(3):
        F.bx(u - 1.2 + k * 0.35, u + 1.2 - k * 0.35, d - 1.2 + k * 0.35, d + 1.2 - k * 0.35, -0.3 + k * 0.25, -0.05 + k * 0.25,
             "granite_dark" if k == 0 else WALL)
    cylinder(F.g, u, d, 0.7, h, 0.11, 12, F.S("plaster_white_aged"), xf=F.xf, r_top=0.05)
    cylinder(F.g, u, d, h, h + 0.12, 0.09, 10, F.S("gold"), xf=F.xf)
    F.bx(u - 0.1, u + 0.1, d - 0.1, d + 0.1, h + 0.12, h + 0.3, "gold")                  # truck / ball (simple)
    F.bx(u + 0.06, u + 0.075, d - 0.005, d + 0.005, 1.5, h - 0.05, "cable_black")        # halyard
    top, L, H = h - 0.35, 3.0, 2.0

    def pos(t, s_):
        wave = 0.22 * t * math.sin(2 * math.pi * (1.6 * t - 0.15 * s_))                  # travelling ripples, bigger at the fly
        return (u + 0.1 + L * t * (1 - 0.05 * t), d + wave, top - H + H * s_ - 0.35 * t * t * (1 - s_ * 0.3))
    cloth(F, 16, 10, pos, "sate_flag_merah_putih")


def umbul_umbul(F, u, d, lean, k):
    """Curved bamboo pole bending toward the path (lean = +-1 in u) with a long cloth banner hanging from the tip
    (ksFlags cloth, attached at the top) and a short pennant along the bend."""
    pts = []
    for j in range(13):
        t = j / 12
        pts.append((u + lean * 2.2 * t ** 2.2, d, 7.5 * math.sin(t * math.pi / 2 * 0.95)))
    for (ua, _, za), (ub, _, zb) in zip(pts, pts[1:]):                                   # smooth pole: 4-sided sweep
        Ls = math.hypot(ub - ua, zb - za) or 1.0
        nu, nz = -(zb - za) / Ls * 0.045, (ub - ua) / Ls * 0.045
        for (o, e0, e1, nrm) in (((nu, nz), -0.045, 0.045, (nu, 0, nz)), ((-nu, -nz), 0.045, -0.045, (-nu, 0, -nz))):
            F.quad((ua + o[0], d + e0, za + o[1]), (ua + o[0], d + e1, za + o[1]), (ub + o[0], d + e1, zb + o[1]),
                   (ub + o[0], d + e0, zb + o[1]), nrm, "vendor_cart_wood")
        for sd in (-0.045, 0.045):
            F.quad((ua + nu, d + sd, za + nz), (ub + nu, d + sd, zb + nz), (ub - nu, d + sd, zb - nz), (ua - nu, d + sd, za - nz),
                   (0, sd, 0), "vendor_cart_wood")
    main = "sate_cloth_red" if k % 2 == 0 else "sate_cloth_white"
    other = "sate_cloth_white" if main == "sate_cloth_red" else "sate_cloth_red"
    tu, _, tz = pts[-1]

    def hang(t, s_):                                                                     # t: 0 at the tip -> 1 at the bottom
        sway = 0.12 * t * math.sin(2 * math.pi * (1.2 * t + 0.3 * s_))
        return (tu - 0.35 + 0.7 * s_ + 0.15 * t * lean, d + sway, tz - 4.2 * t)
    cloth(F, 12, 2, hang, main)
    bend = pts[4:]

    def pennant(t, s_):                                                                  # t: 0 at the pole -> 1 hanging edge
        i = s_ * (len(bend) - 1)
        i0 = min(int(i), len(bend) - 2)
        f = i - i0
        ua = bend[i0][0] + (bend[i0 + 1][0] - bend[i0][0]) * f
        za = bend[i0][2] + (bend[i0 + 1][2] - bend[i0][2]) * f
        return (ua, d + 0.06 * t * math.sin(6.0 * s_), za - 0.8 * t)
    cloth(F, 3, 8, pennant, other)


def forecourt_extras(F, s=SPEC, fence_d=104.0, gate_u=56.0):
    """Photo-spot 'GEDUNG SATE' red letters by the fence (west of the main gate), flagpole, umbul-umbul."""
    F.bx(gate_u - 38.0, gate_u - 22.5, fence_d - 9.0, fence_d - 6.5, -0.3, 0.35, "granite_dark")   # letter plinth
    F.letters.append(("GEDUNG SATE", F.xf((gate_u - 30.25, fence_d - 7.75, 0.35)), F.N, 1.55, 0.4, "sign_red",
                      "C:/Windows/Fonts/ariblk.ttf"))
    for k in range(3):
        F.lights.append(F.xf((gate_u - 34.0 + k * 3.75, fence_d - 4.5, 0.2)))
    flagpole(F, gate_u - 12.0, 22.0)
    if s.get("umbul_umbul"):
        for k in range(6):                                                                 # along the axis, before the terrace
            dd = 30.0 + k * 7.0
            umbul_umbul(F, gate_u - 4.6, dd, 1, k)
            umbul_umbul(F, gate_u + 4.6, dd, -1, k + 1)
