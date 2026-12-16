"""
asset_lamp_asia_afrika.py — Procedural model of the decorative double-arm
street lamp of Jl. Asia Afrika (parameters: data/props/lamp_asia_afrika.json).

Pure Python geometry; material slots (geo["material_slots"]):
0 = painted cast iron, 1 = glass globe, 2 = plants (flower basket).

    build_lamp(params, lod)   lod "LOD0" (full detail), "LOD1", "LOD2"

LOD0 keeps the full silhouette: profiled pole with all rings, both crook
arms, the scrollwork band inside each arm, bracket scroll, lanterns with
caps, hangers and knobs, and the finial proxy. LOD1 drops the small
scrolls and lowers segment counts; LOD2 is a minimal silhouette.
"""

import math

from mesh_primitives import lathe, merge, spiral, tube, uv_sphere

LOD_SETTINGS = {
    "LOD0": {"pole_seg": 16, "tube_sides": 8, "arc_pts": 40, "scrolls": True, "sphere": (12, 20), "profile_step": 1},
    "LOD1": {"pole_seg": 8, "tube_sides": 5, "arc_pts": 16, "scrolls": False, "sphere": (6, 8), "profile_step": 2},
    "LOD2": {"pole_seg": 5, "tube_sides": 3, "arc_pts": 7, "scrolls": False, "sphere": (3, 5), "profile_step": 4},
}


def _arm_points(direction, attach_z, rise, reach, radius_offset=0.0, theta_from=math.pi, theta_to=0.0, n=40):
    """Crook arm in the YZ plane: rises from the pole, semicircle over the top,
    ends pointing down at y = direction * reach."""
    r = reach / 2.0 - radius_offset
    zc = attach_z + rise
    pts = []
    for i in range(n):
        th = theta_from + (theta_to - theta_from) * i / (n - 1)
        pts.append((0.0, direction * (reach / 2.0 + r * math.cos(th)), zc + r * math.sin(th)))
    return pts, zc


def _arm(direction, arm, s, metal=0):
    attach, rise, reach = arm["attach_z"], arm["rise_m"], arm["reach_m"]
    parts = []
    arc, zc = _arm_points(direction, attach, rise, reach, n=s["arc_pts"])
    stem = [(0.0, 0.0, attach), (0.0, 0.0, zc)]
    tail = [arc[-1], (0.0, direction * reach, zc - 0.04)]
    parts.append(tube(stem + arc[1:] + tail[1:], arm["tube_radius_m"], s["tube_sides"], metal))

    band = arm["band_width_m"]
    if s["arc_pts"] >= 10:                                  # inner rail of the ornamental band
        inner, _ = _arm_points(direction, attach, rise, reach, radius_offset=band,
                               theta_from=math.pi, theta_to=0.12 * math.pi, n=max(6, s["arc_pts"] // 2))
        parts.append(tube([(0.0, 0.0, zc)] + inner + [arc[-3]], arm["inner_tube_radius_m"], s["tube_sides"], metal))

    if s["scrolls"]:
        r_mid = reach / 2.0 - band / 2.0
        count = arm["scrolls"]
        for k in range(count):
            th = math.pi * (0.92 - 0.8 * k / max(count - 1, 1))       # fill the band from pole to end
            cy = direction * (reach / 2.0 + r_mid * math.cos(th))
            cz = zc + r_mid * math.sin(th)
            radial = (direction * math.cos(th), math.sin(th))
            tangent = (-direction * math.sin(th), math.cos(th))
            curve = spiral(arm["scroll_turns"], arm["scroll_radius_m"], arm["scroll_radius_m"] * 0.15,
                           points=28, start_angle=k * 0.7, direction=1.0 if k % 2 else -1.0)
            pts = [(0.0, cy + a * radial[0] + b * tangent[0], cz + a * radial[1] + b * tangent[1]) for a, b in curve]
            parts.append(tube(pts, arm["scroll_tube_radius_m"], 5, metal))
    return parts, (direction * reach, zc - 0.04)


def _lantern(end_yz, lan, s, metal=0, glass=1):
    y, z_top = end_yz
    hanger_bottom = z_top - lan["hanger_m"]
    cap_bottom = hanger_bottom - lan["cap_height_m"]
    globe_c = cap_bottom - lan["globe_radius_m"] * 0.92
    parts = [tube([(0.0, y, z_top), (0.0, y, hanger_bottom)], 0.012, max(3, s["tube_sides"] - 2), metal),
             lathe([(0.0, cap_bottom - 0.0001), (lan["cap_radius_m"], cap_bottom), (lan["cap_radius_m"] * 0.9, cap_bottom + 0.03),
                    (lan["cap_radius_m"] * 0.35, cap_bottom + lan["cap_height_m"] * 0.8), (0.015, hanger_bottom)],
                   s["pole_seg"], metal, cap_top=False, cy=y),
             uv_sphere((0.0, y, globe_c), lan["globe_radius_m"], *s["sphere"], material=glass)]
    if s["scrolls"]:
        parts.append(uv_sphere((0.0, y, globe_c - lan["globe_radius_m"] - 0.02), 0.025, 4, 6, material=metal))
    return parts


def _finial(top_z, fin, s, metal=0):
    """STYLIZED standing tiger (maung) on a small plinth, facing +Y.
    Silhouette only: body, four legs, head, ears, raised tail."""
    rings, segs = s["sphere"]
    length, height = fin["length_m"], fin["height_m"]
    plinth_top = top_z + 0.05
    parts = [lathe([(0.0, top_z), (0.1, top_z), (0.1, plinth_top), (0.0, plinth_top)], s["pole_seg"], metal)]
    leg_h = height * 0.42
    body_z = plinth_top + leg_h + height * 0.12
    body_r = height * 0.15
    body = uv_sphere((0.0, 0.0, 0.0), body_r, rings, segs, metal)
    body["verts"] = [(x, y * (length * 0.36 / body_r), z + body_z) for x, y, z in body["verts"]]   # stretch along Y
    parts.append(body)
    if s["arc_pts"] >= 10:                                   # LOD0 / LOD1: full silhouette
        sides = max(3, s["tube_sides"] - 3)
        for lx in (-0.045, 0.045):
            for ly in (-length * 0.27, length * 0.25):
                parts.append(tube([(lx, ly, plinth_top), (lx, ly * 1.05, body_z)], 0.022, sides, metal))
        head_y, head_z = length * 0.42, body_z + height * 0.16
        parts.append(tube([(0.0, length * 0.3, body_z + 0.02), (0.0, head_y - 0.04, head_z - 0.02)], 0.05, sides, metal))
        parts.append(uv_sphere((0.0, head_y, head_z), height * 0.13, rings, segs, metal, squash=0.9))
        parts.append(uv_sphere((0.0, head_y + height * 0.12, head_z - 0.02), height * 0.06, 4, 6, metal))   # muzzle
        for ex in (-0.04, 0.04):
            parts.append(uv_sphere((ex, head_y - 0.01, head_z + height * 0.12), 0.022, 3, 5, metal))
        tail = [(0.0, -length * 0.36 - 0.02 * i, body_z + 0.05 * i * i) for i in range(5)]
        parts.append(tube(tail, 0.014, sides, metal, radius_end=0.008))
    return parts


def _pole_filigree(attach_z, fil, s, metal=0):
    """Vertical scroll panel on the road side of the pole, below the main arm."""
    top = attach_z - fil["top_offset_m"]
    bottom = top - fil["length_m"]
    w = fil["width_m"]
    rail = [(0.0, 0.07, top)] + [(0.0, w, top - 0.12)] + [(0.0, w, bottom + 0.12)] + [(0.0, 0.07, bottom)]
    parts = [tube(rail, 0.012, 5, metal)]
    n = int(fil["length_m"] / fil["scroll_spacing_m"])
    for k in range(n):
        cz = top - 0.12 - (k + 0.5) * (fil["length_m"] - 0.24) / n
        curve = spiral(1.3, w * 0.42, w * 0.06, points=24, start_angle=k * 1.3, direction=1.0 if k % 2 else -1.0)
        parts.append(tube([(0.0, 0.07 + w * 0.46 + a, cz + b) for a, b in curve], 0.009, 5, metal))
    return parts


def _flower_basket(fb, s, metal=0, plant=2):
    """Bracket from the pole (road side), three chains, basket and plant mound."""
    z, reach = fb["bracket_z"], fb["bracket_reach_m"]
    rim_z = z - fb["drop_m"]
    r, depth = fb["basket_radius_m"], fb["basket_depth_m"]
    parts = [tube([(0.0, 0.06, z), (0.0, reach, z)], 0.015, 5, metal),
             tube([(0.0, 0.06, z - 0.18), (0.0, reach * 0.6, z - 0.02)], 0.01, 4, metal)]       # diagonal stay
    for k in range(3):
        a = 2 * math.pi * k / 3
        parts.append(tube([(0.0, reach, z), (r * 0.9 * math.cos(a), reach + r * 0.9 * math.sin(a), rim_z)],
                          0.004, 3, metal))
    parts.append(lathe([(0.02, rim_z - depth), (r * 0.6, rim_z - depth), (r * 0.95, rim_z - depth * 0.4), (r, rim_z)],
                       s["pole_seg"], metal, cap_top=True, cy=reach))
    from asset_street_furniture import foliage_clump
    parts += foliage_clump((0.0, reach, rim_z - 0.02), r * 1.1, 7 if s["scrolls"] else 3,
                           "LOD0" if s["scrolls"] else "LOD1", plant)
    return parts


def build_lamp(params, lod="LOD0"):
    s = LOD_SETTINGS[lod]
    profile = params["pole_profile_r_z"]
    profile = profile[::s["profile_step"]] + ([profile[-1]] if (len(profile) - 1) % s["profile_step"] else [])
    parts = [lathe(profile, s["pole_seg"], 0)]

    main_parts, main_end = _arm(+1.0, params["main_arm"], s)
    second_parts, second_end = _arm(-1.0, params["second_arm"], s)
    parts += main_parts + second_parts
    parts += _lantern(main_end, params["lantern"], s)
    parts += _lantern(second_end, params["lantern"], s)

    if s["scrolls"]:
        b = params["bracket_scroll"]
        attach = params["main_arm"]["attach_z"]
        curve = spiral(b["turns"], b["radius_m"], b["radius_m"] * 0.12, points=40, start_angle=math.pi)
        pts = [(0.0, 0.03 + b["radius_m"] + a, attach - 0.05 - b["radius_m"] + c) for a, c in curve]
        parts.append(tube(pts, b["tube_radius_m"], 5, 0))

    if s["scrolls"] and "pole_filigree" in params:
        parts += _pole_filigree(params["main_arm"]["attach_z"], params["pole_filigree"], s)
    if lod != "LOD2" and "flower_basket" in params:
        parts += _flower_basket(params["flower_basket"], s)
    if lod != "LOD2":
        parts += _finial(profile[-1][1], params["finial"], s)
    geo = merge(parts)
    geo["triangles"] = sum(len(f) - 2 for f in geo["faces"])
    geo["material_slots"] = ["metal_lamp_paint", "lamp_glass", "vegetation"]
    return geo


def _rearing_maung(top_z, h, metal=0, sides=6):
    """STYLIZED maung standing up on its hind legs (Jl. Braga lamp finial, user photo 2026-10-03)."""
    parts = [lathe([(0.0, top_z), (0.09, top_z), (0.09, top_z + 0.05), (0.0, top_z + 0.05)], 10, metal)]
    z0 = top_z + 0.05
    hip, chest = (0.0, -0.03, z0 + 0.30 * h), (0.0, 0.08, z0 + 0.72 * h)
    for lx in (-0.04, 0.04):                                  # hind legs
        parts.append(tube([(lx, 0.02, z0), (lx, -0.05, z0 + 0.15 * h), (lx, hip[1], hip[2])], 0.022, sides, metal))
    parts.append(tube([hip, chest], 0.075 * h / 0.6, sides + 2, metal, radius_end=0.06 * h / 0.6))   # body
    head = (0.0, 0.13, z0 + 0.86 * h)
    parts.append(uv_sphere(head, 0.06 * h / 0.6, 5, 8, material=metal))
    parts.append(uv_sphere((0.0, 0.18, head[2] - 0.01), 0.03 * h / 0.6, 4, 6, material=metal))     # muzzle
    for ex in (-0.03, 0.03):
        parts.append(uv_sphere((ex, 0.11, head[2] + 0.05), 0.015, 3, 5, material=metal))
    for lx in (-0.045, 0.045):                                 # raised front legs
        parts.append(tube([(lx, chest[1], chest[2] - 0.02), (lx, 0.17, chest[2] + 0.04), (lx, 0.2, chest[2] - 0.05)],
                          0.018, sides, metal))
    parts.append(tube([(0.0, hip[1] - 0.03, hip[2] - 0.05), (0.0, -0.16, z0 + 0.12), (0.0, -0.24, z0 + 0.2)],
                      0.012, sides, metal, radius_end=0.007))                                       # tail
    return parts


def _box_lantern(cx, cy, top_z, s, metal=0, glass=1, segs=4):
    """Square cast-iron lantern: cap, tapered glass body, bottom finial (4-sided lathe)."""
    body_top, body_bot = top_z - 0.08, top_z - 0.38
    return [lathe([(0.0, top_z + 0.06), (0.03, top_z + 0.05), (0.15, body_top + 0.01), (0.17, body_top - 0.01),
                   (0.0, body_top - 0.02)], segs, metal, cx=cx, cy=cy),
            lathe([(0.0, body_top - 0.02), (0.14, body_top - 0.02), (0.1, body_bot), (0.0, body_bot)], segs, glass,
                  cx=cx, cy=cy),
            lathe([(0.0, body_bot), (0.11, body_bot), (0.06, body_bot - 0.06), (0.0, body_bot - 0.12)], segs, metal,
                  cx=cx, cy=cy),
            tube([(cx, cy, top_z + 0.05), (cx, cy, top_z + 0.14)], 0.01, 4, metal)]


def _ornate_lantern(cx, cy, hook_z, s, metal=0, glass=1):
    """Hanging Braga lantern (Street View 2024 close-up, Jl. Braga lamp): hook + ring, flared pyramid roof with a
    crown, square tapered body with ornate cast frame (thick corner posts, belt bands), glass panels, bottom bowl +
    drop finial. Top of the hook at hook_z."""
    t = hook_z - 0.12                                                    # roof top
    parts = [tube([(cx, cy, hook_z), (cx, cy, t)], 0.012, 4, metal),
             lathe([(0.0, t + 0.04), (0.04, t + 0.03), (0.05, t), (0.0, t - 0.01)], 4, metal, cx=cx, cy=cy),       # crown
             lathe([(0.0, t), (0.06, t - 0.01), (0.2, t - 0.12), (0.22, t - 0.15), (0.17, t - 0.17), (0.0, t - 0.17)],
                   4, metal, cx=cx, cy=cy),                                                                         # roof
             lathe([(0.0, t - 0.17), (0.16, t - 0.17), (0.12, t - 0.5), (0.0, t - 0.5)], 4, glass, cx=cx, cy=cy),  # glass
             lathe([(0.0, t - 0.19), (0.175, t - 0.19), (0.17, t - 0.23), (0.0, t - 0.23)], 4, metal, cx=cx, cy=cy),
             lathe([(0.0, t - 0.47), (0.135, t - 0.47), (0.13, t - 0.52), (0.08, t - 0.56), (0.0, t - 0.57)], 4, metal,
                   cx=cx, cy=cy),                                                                                   # bowl
             tube([(cx, cy, t - 0.57), (cx, cy, t - 0.66)], 0.018, 4, metal, radius_end=0.004)]                     # drop
    for sx in (-1, 1):                                                   # ornate corner posts
        for sy in (-1, 1):
            parts.append(tube([(cx + sx * 0.165, cy + sy * 0.165, t - 0.17), (cx + sx * 0.125, cy + sy * 0.125, t - 0.48)],
                              0.016, 4, metal))
    return parts


def _crook(direction, attach_z, reach, rise, n, sides, metal=0):
    """Shepherd's-crook arm in the plane of `direction` (unit xy): leaves the pole, sweeps up and out, curls over
    and ends pointing down at `reach`; returns (tube parts, end point)."""
    dx, dy = direction
    pts = []
    for i in range(n):
        t = i / (n - 1)
        r = reach * (0.15 + 0.85 * math.sin(t * math.pi * 0.62) / math.sin(math.pi * 0.62))   # out
        z = attach_z + rise * math.sin(t * math.pi)                                          # up then down
        pts.append((dx * r, dy * r, z))
    end = pts[-1]
    pts.append((end[0], end[1], end[2] - 0.06))
    return [tube([(0.0, 0.0, attach_z - 0.05)] + pts, 0.02, sides, metal)], end


def build_lamp_braga(params, lod="LOD0"):
    """Jl. Braga street lamp, redrawn 2026-10-16 from Street View 2024-05 close-ups (pano eUAeFISuZsjw8wERQW0A5Q,
    data/references/photos/braga_culture_sv/lamp/): slim dark cast-iron pole on a fluted base; three shepherd's-crook
    arms with scroll curls (two along the street, one toward the road), each carrying an ornate hanging lantern;
    a scroll ring bracket at ~2.4 m holding two white pots of red poinsettia; rearing maung on top.
    Local +Y = towards the road. Slots: 0 metal, 1 glass, 2 white pot, 3 flowers."""
    s = LOD_SETTINGS[lod]
    H = params.get("pole_height_m", 4.3) + 0.6
    prof = [(0.16, 0.0), (0.16, 0.18), (0.12, 0.24), (0.12, 0.42), (0.09, 0.5), (0.075, 0.9), (0.09, 0.93), (0.07, 0.98),
            (0.062, 2.3), (0.075, 2.33), (0.062, 2.38), (0.055, H - 0.25), (0.075, H - 0.22), (0.05, H - 0.15), (0.05, H)]
    parts = [lathe(prof[::s["profile_step"]] + ([prof[-1]] if (len(prof) - 1) % s["profile_step"] else []), s["pole_seg"], 0)]
    n = max(8, s["arc_pts"] // 2)
    for (d, reach, az, rise) in (((1.0, 0.0), 0.78, H - 0.85, 0.55), ((-1.0, 0.0), 0.78, H - 0.85, 0.55),
                                 ((0.0, 1.0), 0.5, H - 1.05, 0.45)):
        arm, end = _crook(d, az, reach, rise, n, s["tube_sides"])
        parts += arm
        if s["scrolls"]:                                                 # C-scroll curl inside the crook
            curve = spiral(1.6, 0.13, 0.02, points=22, start_angle=0.0, direction=1.0)
            mx, my = d[0] * reach * 0.42, d[1] * reach * 0.42
            parts.append(tube([(mx + d[0] * a_, my + d[1] * a_, az + rise * 0.45 + b_) for a_, b_ in curve], 0.011, 5, 0))
        parts += _ornate_lantern(end[0], end[1], end[2] - 0.06, s)
    # flower bracket: two scroll rings on a bar, white pots, red poinsettia
    zb = 2.35
    parts.append(tube([(-0.62, 0.0, zb), (0.62, 0.0, zb)], 0.014, 5, 0))
    for sd in (-1, 1):
        ring = [(sd * (0.38 + 0.2 * math.cos(2 * math.pi * k / 14)), 0.0, zb - 0.02 + 0.2 * math.sin(2 * math.pi * k / 14))
                for k in range(15)]
        parts.append(tube(ring, 0.01, 4, 0))
        cx = sd * 0.42
        parts.append(lathe([(0.0, zb), (0.13, zb), (0.16, zb + 0.24), (0.0, zb + 0.24)], 10, 2, cx=cx, cy=0.0))   # pot
        parts.append(lathe([(0.0, zb + 0.22), (0.2, zb + 0.26), (0.24, zb + 0.36), (0.14, zb + 0.48), (0.0, zb + 0.52)],
                           8, 3, cx=cx, cy=0.0))                                                                     # flowers
    if lod != "LOD2":
        parts += _rearing_maung(H, params.get("maung_height_m", 0.6))
    geo = merge(parts)
    geo["triangles"] = sum(len(f) - 2 for f in geo["faces"])
    geo["material_slots"] = ["metal_lamp_paint", "lamp_glass", "planter_white", "flower_red"]
    return geo
