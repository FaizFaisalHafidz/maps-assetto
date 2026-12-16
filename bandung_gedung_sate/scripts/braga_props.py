"""
braga_props.py: modelled Braga street props (round 2, 2026-10-06, user: 'se real mungkin, bukan tempelan').
  * tugu_clock      the white clock tugu with leaping lions in the Braga / Lembong triangle (sv2024_tugu_lembong_close)
  * police_shelter  blue 'SHELTER PATROLI' pyramid tent with valance, legs, water barrier, sign board (user_shelter_patroli)
  * screen_box      MLD-style LED billboard: deep housing, louvred service box, bezel, screen (sv2026_indische_front)
Pure geometry (braga_geo); the caller owns the material slot list. Every function takes a slot map S(name) -> index.
"""
import math

from braga_geo import box, cylinder, ellipsoid, prism, frustum, quad_facing, photo_quad, signed_area, extend, add


def _frame(c, ax):
    L = math.hypot(*ax)
    ux, uy = ax[0] / L, ax[1] / L
    return lambda q: (c[0] + ux * q[0] - uy * q[1], c[1] + uy * q[0] + ux * q[1], q[2]), (ux, uy), (-uy, ux)


def _bx(g, xf, a0, a1, b0, b1, z0, z1, m):
    box(g, a0, a1, b0, b1, z0, z1, m, xf=xf)


def _ring(xf, a, b, z=0.0):
    r = [xf((x, y, z))[:2] for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]
    return r if signed_area(r) > 0 else r[::-1]


def tugu_clock(g, S, c, zb, ax, statue_fn):
    """Braga / Lembong tugu (photo sv2024_tugu_lembong_close): cream base course, white stepped plinth with mouldings,
    square shaft with sunk panels, two lions leaping out of the sides, stained-glass window under a clock on every face,
    cornice, attic block, round open lantern on 8 columns, dome + finial; two scroll wing walls on cream bases."""
    xf, U, V = _frame(c, ax)
    W, CR, SD = S("plaster_white_aged"), S("sandstone_tan"), S("concrete_stained")
    for hw, z0, z1, m in ((1.75, 0.0, 0.55, CR), (1.6, 0.55, 0.62, W), (1.45, 0.62, 1.15, W), (1.52, 1.15, 1.25, W),
                          (1.3, 1.25, 1.75, W), (1.38, 1.75, 1.85, W), (1.12, 1.85, 2.3, W)):
        _bx(g, xf, -hw, hw, -hw, hw, zb + z0, zb + z1, m)
    hw = 0.82                                                                   # shaft
    _bx(g, xf, -hw, hw, -hw, hw, zb + 2.3, zb + 7.0, W)
    for k in range(4):                                                          # per face: window, clock, frames, strips
        ang = k * math.pi / 2
        nl = (math.cos(ang), math.sin(ang))                                     # local outward normal
        tl = (-nl[1], nl[0])
        nv = (U[0] * nl[0] + V[0] * nl[1], U[1] * nl[0] + V[1] * nl[1])          # world outward normal
        rv = (-nv[1], nv[0], 0.0)                                               # viewer's right
        fc = xf((nl[0] * (hw + 0.012), nl[1] * (hw + 0.012), 0))
        photo_quad(g, (fc[0], fc[1], zb + 4.45), rv, (0, 0, 1), 0.5, 1.1, S("braga_tugu_window"))
        photo_quad(g, (fc[0] + nv[0] * 0.03, fc[1] + nv[1] * 0.03, zb + 5.95), rv, (0, 0, 1), 0.78, 0.78, S("braga_tugu_clock"))

        def fb(t0, t1, d0, d1, z0, z1, m):                                      # box in face coords (t along, d out)
            pts = [(nl[0] * (hw + d) + tl[0] * t, nl[1] * (hw + d) + tl[1] * t) for t in (t0, t1) for d in (d0, d1)]
            xs, ys = [p_[0] for p_ in pts], [p_[1] for p_ in pts]
            _bx(g, xf, min(xs), max(xs), min(ys), max(ys), zb + z0, zb + z1, m)
        fb(-0.5, 0.5, 0.0, 0.03, 5.5, 5.56, W)                                  # clock surround
        fb(-0.5, 0.5, 0.0, 0.03, 6.34, 6.4, W)
        fb(-0.5, -0.44, 0.0, 0.03, 5.5, 6.4, W)
        fb(0.44, 0.5, 0.0, 0.03, 5.5, 6.4, W)
        fb(-0.34, 0.34, 0.0, 0.06, 3.85, 3.92, W)                               # window sill + head
        fb(-0.34, 0.34, 0.0, 0.06, 5.02, 5.1, W)
        for t0 in (-0.82, 0.66):                                                # corner pilaster strips
            fb(t0, t0 + 0.16, 0.0, 0.05, 2.3, 6.95, W)
        fb(-0.66, 0.66, -0.0, 0.02, 2.45, 2.5, SD)                              # dirt line above the plinth
    for hw2, z0, z1 in ((0.95, 3.05, 3.2), (0.95, 5.2, 5.35), (1.02, 6.95, 7.2), (0.9, 7.2, 7.85), (1.0, 7.85, 8.05)):
        _bx(g, xf, -hw2, hw2, -hw2, hw2, zb + z0, zb + z1, W)               # mouldings, cornice, attic
    for k in range(4):                                                          # corner urns on the cornice
        sx, sy = (1, 1, -1, -1)[k], (1, -1, 1, -1)[k]
        q = xf((sx * 0.85, sy * 0.85, 0))
        cylinder(g, q[0], q[1], zb + 8.05, zb + 8.25, 0.1, 8, W)
    cylinder(g, c[0], c[1], zb + 8.05, zb + 8.25, 0.72, 20, W)                   # lantern base
    for k in range(8):                                                          # open lantern columns
        a = 2 * math.pi * k / 8 + math.pi / 8
        cylinder(g, c[0] + 0.58 * math.cos(a), c[1] + 0.58 * math.sin(a), zb + 8.25, zb + 9.65, 0.065, 8, W)
    cylinder(g, c[0], c[1], zb + 9.65, zb + 9.85, 0.74, 20, W)                    # entablature
    cylinder(g, c[0], c[1], zb + 9.85, zb + 9.95, 0.68, 20, W)
    ellipsoid(g, (c[0], c[1], zb + 9.95), 0.66, 0.62, 6, 18, W)                  # dome
    cylinder(g, c[0], c[1], zb + 10.5, zb + 10.75, 0.07, 8, W)
    cylinder(g, c[0], c[1], zb + 10.75, zb + 11.25, 0.04, 6, W, r_top=0.01)        # finial
    for sd in (1, -1):                                                          # lions leaping out of the shaft sides
        _bx(g, xf, min(sd * hw, sd * (hw + 0.55)), max(sd * hw, sd * (hw + 0.55)), -0.3, 0.3, zb + 3.2, zb + 3.38, W)   # corbel
        cq = xf((sd * (hw + 0.4), 0.0, 0))
        lg = statue_fn(cq[0], cq[1], zb + 3.38, math.degrees(math.atan2(U[0] * sd, U[1] * sd)), 1.6)
        extend(g, lg, mat=W)
    for sd in (1, -1):                                                          # scroll wing walls on cream bases
        for k in range(10):                                                     # quarter-circle scroll top, stepped
            a0, a1 = k / 10 * math.pi / 2, (k + 1) / 10 * math.pi / 2
            x0, x1 = 3.0 + 1.3 * math.sin(a0), 3.0 + 1.3 * math.sin(a1)
            ztop = 1.35 + 1.0 * math.cos(a0)
            _bx(g, xf, min(sd * x0, sd * x1), max(sd * x0, sd * x1), -0.22, 0.22, zb + 0.7, zb + ztop, W)
        _bx(g, xf, min(sd * 2.85, sd * 4.45), max(sd * 2.85, sd * 4.45), -0.32, 0.32, zb, zb + 0.7, CR)
        _bx(g, xf, min(sd * 2.8, sd * 4.5), max(sd * 2.8, sd * 4.5), -0.36, 0.36, zb + 0.66, zb + 0.74, W)
        _bx(g, xf, min(sd * 2.8, sd * 3.2), max(sd * 2.8, sd * 3.2), -0.3, 0.3, zb + 0.7, zb + 2.55, W)   # inner post
        _bx(g, xf, min(sd * 2.75, sd * 3.25), max(sd * 2.75, sd * 3.25), -0.34, 0.34, zb + 2.55, zb + 2.68, W)


def police_shelter(g, S, c, z, ax, text_slot=None):
    """'SHELTER PATROLI' pop-up gazebo (sv2024_tugu_shelter + user_shelter_patroli): 3 x 3 m, concave pagoda roof
    (curved sides rising to a small peak) with the Polda Jawa Barat badge on every panel, light-blue valance with navy
    'SHELTER PATROLI', white trim, folding-truss legs, clear PVC side curtains (partly tied back), GUDANG JAM notice
    board on a stand, orange water barrier with a chevron plate."""
    xf, U, V = _frame(c, ax)
    h = 1.5
    zl, zv = 2.05, 2.4                                                          # leg top / valance bottom..top
    M, R, Pl = S("metal_lamp_paint"), S("braga_shelter_roof"), S("shelter_plastic")
    corners = [(-h, -h), (h, -h), (h, h), (-h, h)]
    for (sx, sy) in corners:                                                   # telescopic legs + feet
        q = xf((sx * 0.98, sy * 0.98, 0))
        cylinder(g, q[0], q[1], z, z + zl + 0.35, 0.028, 8, M)
        cylinder(g, q[0], q[1], z, z + 0.9, 0.034, 8, M)
        box(g, q[0] - 0.1, q[0] + 0.1, q[1] - 0.1, q[1] + 0.1, z, z + 0.015, M)
    for k in range(4):                                                         # scissor trusses between the legs
        a, b = corners[k], corners[(k + 1) % 4]
        for (t0, z0), (t1, z1) in (((0.0, zl - 0.35), (1.0, zl + 0.3)), ((0.0, zl + 0.3), (1.0, zl - 0.35))):
            p0 = xf((a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0, 0))
            p1 = xf((a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1, 0))
            for dz in (0.0, 0.03):
                quad_facing(g, (p0[0], p0[1], z + z0 + dz), (p1[0], p1[1], z + z1 + dz), (p1[0], p1[1], z + z1 + dz + 0.03),
                            (p0[0], p0[1], z + z0 + dz + 0.03), (p1[1] - p0[1], -(p1[0] - p0[0]), 0), M)
    for k in range(4):                                                         # valance with the printed name
        a, b = corners[k], corners[(k + 1) % 4]
        pa, pb = xf((a[0] * 1.02, a[1] * 1.02, 0)), xf((b[0] * 1.02, b[1] * 1.02, 0))
        mx, my = (pa[0] + pb[0]) / 2 - c[0], (pa[1] + pb[1]) / 2 - c[1]
        quad_facing(g, (pa[0], pa[1], z + zl + 0.02), (pb[0], pb[1], z + zl + 0.02), (pb[0], pb[1], z + zv), (pa[0], pa[1], z + zv),
                    (-mx, -my, 0), S("tarp_blue"))
        L = math.dist(pa[:2], pb[:2])
        nl = math.hypot(mx, my)
        right = ((pb[0] - pa[0]) / L, (pb[1] - pa[1]) / L, 0.0)
        if (right[0] * my - right[1] * mx) > 0:
            right = (-right[0], -right[1], 0.0)
        cen = ((pa[0] + pb[0]) / 2 + mx / nl * 0.004, (pa[1] + pb[1]) / 2 + my / nl * 0.004, z + (zl + zv) / 2 + 0.01)
        if text_slot is not None:
            photo_quad(g, cen, right, (0, 0, 1), L, zv - zl - 0.02, text_slot)
        for zz in (zl + 0.01, zv - 0.02):                                       # white trim piping
            quad_facing(g, (pa[0] + mx / nl * 0.006, pa[1] + my / nl * 0.006, z + zz),
                        (pb[0] + mx / nl * 0.006, pb[1] + my / nl * 0.006, z + zz),
                        (pb[0] + mx / nl * 0.006, pb[1] + my / nl * 0.006, z + zz + 0.025),
                        (pa[0] + mx / nl * 0.006, pa[1] + my / nl * 0.006, z + zz + 0.025), (mx, my, 0), S("plaster_white_aged"))
    # concave roof: each panel is a curved triangle-ish strip from the eave square up to the peak ring
    rings = 10
    rise = 1.45
    prof = [(1.0 - (k / rings)) ** 2.3 for k in range(rings + 1)]             # half-width factor per ring (concave)
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        for r in range(rings):
            f0, f1 = prof[r] * 1.04 + 0.04 * (r / rings), prof[r + 1] * 1.04 + 0.04 * ((r + 1) / rings)
            z0, z1 = zv + rise * r / rings, zv + rise * (r + 1) / rings
            A0 = xf((a[0] * f0, a[1] * f0, 0)); B0 = xf((b[0] * f0, b[1] * f0, 0))
            A1 = xf((a[0] * f1, a[1] * f1, 0)); B1 = xf((b[0] * f1, b[1] * f1, 0))
            mx, my = (A0[0] + B0[0]) / 2 - c[0], (A0[1] + B0[1]) / 2 - c[1]
            for side in (1, -1):                                               # underside 1.5 cm lower: no coincident faces
                dz_ = 0.0 if side > 0 else -0.015
                vs = [(A0[0], A0[1], z + z0 + dz_), (B0[0], B0[1], z + z0 + dz_), (B1[0], B1[1], z + z1 + dz_), (A1[0], A1[1], z + z1 + dz_)]
                nb = len(g["verts"])
                quad_facing(g, *vs, (mx * side, my * side, 0.6 * side), S("tarp_blue"))
                if False:                                                      # (logo now a flat badge, below)
                    td = (B0[0] - A0[0], B0[1] - A0[1])
                    tl_ = math.hypot(*td)
                    td = (td[0] / tl_, td[1] / tl_)
                    uvv = []
                    for p_ in g["verts"][nb:]:
                        lat = (p_[0] - c[0]) * td[0] + (p_[1] - c[1]) * td[1]
                        uvv.append((0.5 + lat / (2 * h * 1.04), (p_[2] - z - zv) / rise))
                    g["uvs"][nb:] = uvv
    for k in range(4):                                                         # flat badge per roof face (2026-10-07:
        a, b = corners[k], corners[(k + 1) % 4]                                # mapping it over the curved strips split it)
        r0, r1 = 1, 5
        f0, f1 = prof[r0] * 1.04 + 0.04 * (r0 / rings), prof[r1] * 1.04 + 0.04 * (r1 / rings)
        m0 = xf(((a[0] + b[0]) / 2 * f0, (a[1] + b[1]) / 2 * f0, 0))
        m1 = xf(((a[0] + b[0]) / 2 * f1, (a[1] + b[1]) / 2 * f1, 0))
        za, zb = z + zv + rise * r0 / rings, z + zv + rise * r1 / rings
        ex_, ey_ = m0[0] - c[0], m0[1] - c[1]
        el_ = math.hypot(ex_, ey_) or 1.0
        nx_, ny_ = ex_ / el_, ey_ / el_
        tx_, ty_ = -ny_, nx_
        hw_ = 0.42
        sl_ = math.hypot(math.dist(m0[:2], m1[:2]), zb - za) or 1.0
        nz_ = math.dist(m0[:2], m1[:2]) / sl_
        off = (nx_ * 0.03, ny_ * 0.03, nz_ * 0.03)
        vs = [(m0[0] - tx_ * hw_ + off[0], m0[1] - ty_ * hw_ + off[1], za + off[2]), (m0[0] + tx_ * hw_ + off[0], m0[1] + ty_ * hw_ + off[1], za + off[2]),
              (m1[0] + tx_ * hw_ + off[0], m1[1] + ty_ * hw_ + off[1], zb + off[2]), (m1[0] - tx_ * hw_ + off[0], m1[1] - ty_ * hw_ + off[1], zb + off[2])]
        nb = len(g["verts"])
        quad_facing(g, *vs, (nx_, ny_, 0.6), R)
        uv4 = {0: (0.0, 0.0), 1: (1.0, 0.0), 2: (1.0, 1.0), 3: (0.0, 1.0)}
        got = g["verts"][nb:]
        g["uvs"][nb:] = [uv4[min(range(4), key=lambda i_: math.dist(q_, vs[i_]))] for q_ in got]
    cylinder(g, c[0], c[1], z + zv + rise - 0.02, z + zv + rise + 0.12, 0.1, 10, S("tarp_blue"))       # peak cap + finial
    cylinder(g, c[0], c[1], z + zv + rise + 0.12, z + zv + rise + 0.35, 0.025, 6, M, r_top=0.01)
    for k in (1, 2):                                                           # clear PVC curtains on two sides
        a, b = corners[k], corners[(k + 1) % 4]
        n_f = 12
        for i in range(n_f):
            t0, t1 = i / n_f, (i + 1) / n_f
            if k == 2 and t0 > 0.55:                                           # one curtain tied back half way
                break
            w0, w1 = 0.06 * (1 if i % 2 else -1), 0.06 * (1 if (i + 1) % 2 else -1)
            pa = xf((a[0] + (b[0] - a[0]) * t0 + w0 * 0.3, a[1] + (b[1] - a[1]) * t0 + w0, 0))
            pb = xf((a[0] + (b[0] - a[0]) * t1 + w1 * 0.3, a[1] + (b[1] - a[1]) * t1 + w1, 0))
            for nn in (1, -1):
                quad_facing(g, (pa[0], pa[1], z + 0.15), (pb[0], pb[1], z + 0.15), (pb[0], pb[1], z + zl), (pa[0], pa[1], z + zl),
                            ((pb[1] - pa[1]) * nn, -(pb[0] - pa[0]) * nn, 0), Pl)
    q0, q1 = xf((-h - 0.7, -1.4, 0)), xf((-h - 0.7, -0.4, 0))                  # GUDANG JAM board on a stand
    for q in (q0, q1):
        cylinder(g, q[0], q[1], z, z + 1.2, 0.022, 6, M)
    mid = ((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2)
    nrm = (q1[1] - q0[1], -(q1[0] - q0[0]))
    Ln = math.hypot(*nrm)
    nrm = (nrm[0] / Ln, nrm[1] / Ln)
    if nrm[0] * (mid[0] - c[0]) + nrm[1] * (mid[1] - c[1]) < 0:
        nrm = (-nrm[0], -nrm[1])
    rt = (-nrm[1], nrm[0], 0.0)
    for sg in (1, -1):
        photo_quad(g, (mid[0] + nrm[0] * 0.012 * sg, mid[1] + nrm[1] * 0.012 * sg, z + 0.95), (rt[0] * sg, rt[1] * sg, 0), (0, 0, 1),
                   0.98, 0.7, S("braga_gudang_jam"))
    wb = xf((-h - 0.6, 0.7, 0))                                                 # orange water barrier (moulded profile)
    prof_ = [(-0.23, 0.0), (0.23, 0.0), (0.21, 0.24), (0.13, 0.32), (0.13, 0.72), (0.09, 0.8), (-0.09, 0.8), (-0.13, 0.72),
             (-0.13, 0.32), (-0.21, 0.24)]
    bu, bv = V, U                                                              # barrier runs along V, faces U
    hl = 0.6
    P_ = lambda s_, w_, h_: (wb[0] + bu[0] * s_ + bv[0] * w_, wb[1] + bu[1] * s_ + bv[1] * w_, z + h_)
    O = S("cone_orange")
    for (w0, h0), (w1, h1) in zip(prof_, prof_[1:] + prof_[:1]):
        mw, mh = (w0 + w1) / 2, (h0 + h1) / 2
        quad_facing(g, P_(-hl, w0, h0), P_(hl, w0, h0), P_(hl, w1, h1), P_(-hl, w1, h1), (bv[0] * mw, bv[1] * mw, mh - 0.4), O)
    for s_ in (-hl, hl):
        pts = [P_(s_, w_, h_) for w_, h_ in prof_]
        for i in range(1, len(pts) - 1):
            quad_facing(g, pts[0], pts[i], pts[i + 1], pts[i + 1], (bu[0] * s_, bu[1] * s_, 0), O)
    cp = P_(0.0, -0.135, 0.52)
    photo_quad(g, cp, (-bu[0], -bu[1], 0.0), (0, 0, 1), 0.7, 0.26, S("braga_chevron_sign"))   # faces -U (the road)


def screen_box(g, S, c, z0, facing, w, h, screen_slot, depth=0.6, service=True):
    """LED billboard like the MLD screen on Indische Cafe: deep grey housing with a rounded bezel, screen inset,
    louvred service box behind / above, bracket arms back to the wall."""
    L = math.hypot(*facing)
    nx, ny = facing[0] / L, facing[1] / L
    rx, ry = -ny, nx
    xf = lambda q: (c[0] + rx * q[0] + nx * q[1], c[1] + ry * q[0] + ny * q[1], z0 + q[2])
    G, D = S("metal_box_grey"), S("metal_dark")
    box(g, -w / 2 - 0.12, w / 2 + 0.12, -depth, 0.0, -0.12, h + 0.12, G, xf=xf)          # housing
    for s_ in (-1, 1):                                                            # bezel strips (raised)
        box(g, -w / 2 - 0.14, w / 2 + 0.14, 0.0, 0.06, (h + 0.02) if s_ > 0 else -0.14, (h + 0.14) if s_ > 0 else -0.02, G, xf=xf)
        box(g, (w / 2 + 0.02) if s_ > 0 else (-w / 2 - 0.14), (w / 2 + 0.14) if s_ > 0 else (-w / 2 - 0.02), 0.0, 0.06, -0.02,
            h + 0.02, G, xf=xf)
    photo_quad(g, xf((0.0, 0.015, h / 2)), (rx, ry, 0.0), (0, 0, 1), w, h, screen_slot)
    box(g, -w / 2, w / 2, 0.0, 0.01, -0.12, -0.02, D, xf=xf)
    if service:
        sw = min(1.6, w * 0.3)
        box(g, w / 2 - sw - 0.2, w / 2 - 0.2, -depth - 1.2, -depth, h * 0.25, h + 0.6, G, xf=xf)
        for k in range(9):                                                      # louvres on the service box side
            zz = h * 0.35 + k * (h * 0.55) / 9
            box(g, w / 2 - 0.205, w / 2 - 0.19, -depth - 1.0, -depth - 0.2, zz, zz + 0.04, D, xf=xf)
    for s_ in (-0.35, 0.35):                                                      # brackets back to the wall
        box(g, s_ * w - 0.05, s_ * w + 0.05, -depth - 1.4, -depth, h * 0.4, h * 0.4 + 0.12, D, xf=xf)
