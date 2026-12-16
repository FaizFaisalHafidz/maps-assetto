"""
forecourt_generator.py — Hotel forecourt between a facade and the street sidewalk
(Savoy Homann): paved driveway pad, hedge along the sidewalk with driveway gaps, a
dark stone sign wall with metal lettering, and kerb ramps at the driveway gaps so cars
roll from the sidewalk level down to the road instead of hitting the kerb.

Heights come from ray casts onto the already built sidewalk / curb / road / terrain
objects, so call it after the roads and sidewalks exist. Config: data/props/forecourts.json.
Frame: the street runs roughly along X; "north" (+Y) of the facade is the street side,
`side_sign` = +1 when the street is at larger Y than the facade (Savoy: south side of
Jl. Asia Afrika -> +1).
"""

import math

import bpy
from mathutils import Vector

STEP_M = 0.5
SCAN_M = 0.05
UP = Vector((0.0, 0.0, 1.0))


def _hit(objs, x, y):
    """Highest surface z of `objs` at (x, y), or None. Objects carry world-space vertices."""
    best = None
    for o in objs:
        ok, loc, _, _ = o.ray_cast(Vector((x, y, 500.0)), Vector((0.0, 0.0, -1.0)))
        if ok and (best is None or loc.z > best):
            best = loc.z
    return best


def _north_boundary(ring, x):
    """Largest y where the vertical line at x crosses the footprint (the street-side facade)."""
    ys = []
    for (xa, ya), (xb, yb) in zip(ring, ring[1:] + ring[:1]):
        if (xa <= x < xb) or (xb <= x < xa):
            ys.append(ya + (yb - ya) * (x - xa) / (xb - xa))
    return max(ys) if ys else None


def _box(verts, faces, uvs, x0, x1, ya0, yb0, ya1, yb1, z0a, z1a, z0b, z1b):
    """Prism over a quad strip segment: (x0: ya0..yb0, z0a..z1a) -> (x1: ya1..yb1, z0b..z1b).
    Top, both long sides; returns nothing (appends)."""
    i = len(verts)
    pts = [(x0, ya0, z0a), (x0, yb0, z0a), (x0, yb0, z1a), (x0, ya0, z1a),
           (x1, ya1, z0b), (x1, yb1, z0b), (x1, yb1, z1b), (x1, ya1, z1b)]
    verts += pts
    uvs += [(p[0] + p[1], p[2]) for p in pts[:2]] + [(p[0], p[1]) for p in pts[2:4]] \
        + [(p[0] + p[1], p[2]) for p in pts[4:6]] + [(p[0], p[1]) for p in pts[6:8]]
    faces += [(i + 3, i + 2, i + 6, i + 7),          # top
              (i + 0, i + 3, i + 7, i + 4),          # street side (ya)
              (i + 1, i + 5, i + 6, i + 2)]          # back side (yb)


def _cap(verts, faces, uvs, x, ya, yb, z0, z1, flip):
    i = len(verts)
    verts += [(x, ya, z0), (x, yb, z0), (x, yb, z1), (x, ya, z1)]
    uvs += [(ya, z0), (yb, z0), (yb, z1), (ya, z1)]
    faces.append((i, i + 1, i + 2, i + 3) if flip else (i + 3, i + 2, i + 1, i))


def build_forecourt(fc, ring, lib, coll, mesh_mod, log):
    """fc: one entry of forecourts.json; ring: footprint [(x, y)] in local metres."""
    get = bpy.data.objects.get
    sidewalk = [get(n) for n in fc["street_sidewalk_objects"] if get(n)]
    curb = [get(n) for n in fc["street_curb_objects"] if get(n)]
    road = [get(n) for n in fc["street_road_objects"] if get(n)]
    terrain = [o for o in (get("TERRAIN_main"),) if o]
    if not (sidewalk and curb and road):
        log(f"  forecourt {fc['id']}: street objects missing, skipped")
        return []
    s = fc.get("side_sign", 1.0)
    x0, x1 = fc["x_range"]
    side_lim = [get(n) for n in fc.get("west_limit_sidewalk_objects", []) if get(n)]
    if side_lim:                                         # stop at the side street's sidewalk
        xs = [(o.matrix_world @ v.co).x for o in side_lim for v in o.data.vertices
              if fc["west_limit_y_window"][0] <= (o.matrix_world @ v.co).y <= fc["west_limit_y_window"][1]]
        if xs:
            x0 = max(x0, max(xs) + 0.02)

    rows = []                                            # (x, y_back, y_top, z_top, y_curb, y_road, z_side, z_road)
    x = x0
    while x <= x1 + 1e-6:
        yb = _north_boundary(ring, x)
        if yb is None:
            x += STEP_M
            continue
        y, y_top, y_road0 = yb, None, None
        while abs(y - yb) < 40.0:                        # walk out from the facade to the sidewalk (or road)
            y += s * SCAN_M
            if _hit(sidewalk, x, y) is not None:
                y_top = y
                break
            if _hit(road, x, y) is not None:             # driveway: sidewalk and kerb cut, road reached
                y_road0 = y
                break
        if y_top is None:
            if y_road0 is not None:
                zr0 = _hit(road, x, y_road0 + s * 0.3)
                rows.append((x, yb - s * 0.3, None, None, None, y_road0, None, zr0))
            x += STEP_M
            continue
        z_top = _hit(sidewalk, x, y_top + s * 0.1)
        y, y_curb, y_road = y_top, None, None
        while abs(y - y_top) < 8.0:
            y += s * SCAN_M
            if y_curb is None and _hit(curb, x, y) is not None and _hit(sidewalk, x, y) is None:
                y_curb = y
            zr = _hit(road, x, y)
            if zr is not None and (_hit(curb, x, y) is None or _hit(curb, x, y) < zr + 0.01):
                y_road = y
                break
        z_side = _hit(sidewalk + curb, x, (y_curb or y_top) - s * 0.15)
        z_road = _hit(road, x, y_road + s * 0.3) if y_road is not None else None
        rows.append((x, yb - s * 0.3, y_top, z_top, y_curb, y_road, z_side, z_road))
        x += STEP_M
    valid = [r for r in rows if r[2] is not None]
    if len(valid) < 2:
        log(f"  forecourt {fc['id']}: no sidewalk found in front of the facade, skipped")
        return []
    drive = {}                                           # driveway rows: sidewalk edge interpolated across the cut
    for i, r in enumerate(rows):
        if r[2] is not None:
            continue
        lo = max((v for v in valid if v[0] < r[0]), key=lambda v: v[0], default=None)
        hi = min((v for v in valid if v[0] > r[0]), key=lambda v: v[0], default=None)
        lo, hi = lo or hi, hi or lo
        f = 0.0 if hi[0] == lo[0] else (r[0] - lo[0]) / (hi[0] - lo[0])
        yt, zt = lo[2] + (hi[2] - lo[2]) * f, lo[3] + (hi[3] - lo[3]) * f
        rows[i] = (r[0], r[1], yt, zt, None, r[5], None, r[7])
        drive[r[0]] = True
    props = {"bam_type": "forecourt", "forecourt": fc["id"], "model_status": fc["status"]}
    made = []

    # --- driveway pad (flat at the sidewalk level, skirt down to the terrain) -------------
    verts, faces, uvs = [], [], []
    for (x, yb, yt, zt, *_r) in rows:
        zb = max(zt, (_hit(terrain, x, yb) or zt) + 0.03)
        verts += [(x, yb, zb), (x, yt, zt)]
        uvs += [(x, yb), (x, yt)]
    n = len(rows)
    for i in range(n - 1):
        a = 2 * i
        faces.append((a, a + 2, a + 3, a + 1) if s > 0 else (a, a + 1, a + 3, a + 2))
    base = len(verts)
    for vi in [1] + [2 * i for i in range(n)] + [2 * (n - 1) + 1]:
        vx, vy, vz = verts[vi]
        verts.append((vx, vy, vz - fc["pad"]["skirt_m"]))
        uvs.append((vx + vy, vz - fc["pad"]["skirt_m"]))
    top_chain = [1] + [2 * i for i in range(n)] + [2 * (n - 1) + 1]
    for k in range(len(top_chain) - 1):
        a, b = top_chain[k], top_chain[k + 1]
        faces.append((a, base + k, base + k + 1, b) if s > 0 else (b, base + k + 1, base + k, a))
    made.append(mesh_mod.create_mesh_object(fc["pad"]["object"], {"verts": verts, "faces": faces, "uvs": uvs},
                                            coll, [lib[fc["pad"]["material"]]], dict(props, part="driveway pad")))

    def rows_in(xa, xb, straight=False):
        rr = [r for r in rows if xa - 1e-6 <= r[0] <= xb + 1e-6]
        if straight and len(rr) >= 2:                    # straight line between the end rows (sign wall)
            a, b = rr[0], rr[-1]
            f = lambda r: (r[0] - a[0]) / (b[0] - a[0])
            rr = [(r[0], r[1], a[2] + (b[2] - a[2]) * f(r), max(a[3], b[3])) + tuple(r[4:]) for r in rr]
        return rr

    def strip(name, ranges, d0, d1, h, material, part, inflate=0.0, z0=-0.05, straight=False):
        """Prism along the sidewalk edge, d0..d1 metres back from it, height h above the pad."""
        verts, faces, uvs = [], [], []
        for xa, xb in ranges:
            rr = rows_in(xa, xb, straight)
            if len(rr) < 2:
                continue
            for r, q in zip(rr, rr[1:]):
                _box(verts, faces, uvs, r[0] - (inflate if r is rr[0] else 0), q[0] + (inflate if q is rr[-1] else 0),
                     r[2] - s * (d0 - inflate), r[2] - s * (d1 + inflate), q[2] - s * (d0 - inflate), q[2] - s * (d1 + inflate),
                     r[3] + z0, r[3] + h + inflate, q[3] + z0, q[3] + h + inflate)
            _cap(verts, faces, uvs, rr[0][0] - inflate, rr[0][2] - s * (d0 - inflate), rr[0][2] - s * (d1 + inflate),
                 rr[0][3] + z0, rr[0][3] + h + inflate, s > 0)
            _cap(verts, faces, uvs, rr[-1][0] + inflate, rr[-1][2] - s * (d0 - inflate), rr[-1][2] - s * (d1 + inflate),
                 rr[-1][3] + z0, rr[-1][3] + h + inflate, s < 0)
        if faces:
            if s < 0:
                faces = [f[::-1] for f in faces]
            made.append(mesh_mod.create_mesh_object(name, {"verts": verts, "faces": faces, "uvs": uvs}, coll,
                                                    [lib[material]], dict(props, part=part)))
            return made[-1]

    # --- hedge: solid core (collides) + alpha leaf shell -----------------------------------
    hg = fc["hedge"]
    strip(f"SOLID_{fc['id'].upper()}_HEDGE", hg["x_ranges"], hg["setback_m"], hg["setback_m"] + hg["width_m"],
          hg["height_m"], hg["core_material"], "hedge core")
    shell = strip(f"{fc['id'].upper()}_HEDGE_LEAVES", hg["x_ranges"], hg["setback_m"], hg["setback_m"] + hg["width_m"],
                  hg["height_m"], hg["leaf_material"], "hedge leaves", inflate=0.06,
                  z0=hg.get("base", {}).get("height_m", -0.05))
    if shell:
        shell.visible_shadow = False

    pil = hg.get("pillars")
    if pil:
        ranges = []
        for xa, xb in hg["x_ranges"]:
            rr = rows_in(xa, xb)
            if len(rr) >= 2:
                ranges += [[rr[0][0], rr[0][0] + STEP_M], [rr[-1][0] - STEP_M, rr[-1][0]]]
        strip(f"SOLID_{fc['id'].upper()}_HEDGE_PILLARS", [[a, b] for a, b in ranges], hg["setback_m"] - 0.05,
              hg["setback_m"] + hg["width_m"] + 0.05, pil["height_m"], pil["material"], "hedge pillars")
    if hg.get("base"):
        strip(f"SOLID_{fc['id'].upper()}_HEDGE_BASE", hg["x_ranges"], hg["setback_m"] - 0.03,
              hg["setback_m"] + hg["width_m"] + 0.03, hg["base"]["height_m"], hg["base"]["material"], "hedge stone base")

    # --- sign wall + metal lettering -------------------------------------------------------
    sw = fc["sign_wall"]
    strip(f"SOLID_{fc['id'].upper()}_SIGN_WALL", [sw["x_range"]], sw["setback_m"], sw["setback_m"] + sw["thickness_m"],
          sw["height_m"], sw["material"], "sign wall", straight=True)
    strip(f"{fc['id'].upper()}_SIGN_WALL_CAP", [sw["x_range"]], sw["setback_m"] - 0.04, sw["setback_m"] + sw["thickness_m"] + 0.04,
          sw["height_m"] + 0.06, sw["cap_material"], "sign wall cap", straight=True)
    rr = rows_in(*sw["x_range"], straight=True)
    if rr:
        xa, xb = rr[0], rr[-1]
        tx, ty = xb[0] - xa[0], xb[2] - xa[2]
        L = math.hypot(tx, ty) or 1.0
        facing = (-ty / L, tx / L)                       # normal of the sidewalk edge, towards the street
        if facing[1] * s < 0:
            facing = (-facing[0], -facing[1])
        mid = rr[len(rr) // 2]
        for k, line in enumerate(sw["lettering"]):
            loc = (mid[0], mid[2] - s * sw["setback_m"] + s * (line["depth_m"] / 2 + 0.004), mid[3] + line["z_m"])
            made.append(mesh_mod.create_text_mesh_object(
                f"{fc['id'].upper()}_SIGN_LETTERING_{k}", line["text"], line["height_m"], line["depth_m"], loc, facing,
                coll, lib[sw["lettering_material"]], dict(props, part="lettering", text=line["text"]),
                width_m=line.get("width_m")))

    if fc.get("lobby"):
        made += _lobby(fc, ring, rows, s, lib, coll, mesh_mod, props)

    # --- driveway ramps: the street sidewalk and kerb are cut (build_map adds the gaps); the ramp
    #     slopes from the pad edge down to the road edge across the whole sidewalk width (~5 %)
    rp = fc["ramp"]
    for g, (xa, xb) in enumerate(fc["driveway_gaps"]):
        rr = [r for r in rows_in(xa - STEP_M, xb + STEP_M) if r[5] is not None and r[7] is not None
              and (r[0] in drive or xa - STEP_M <= r[0] <= xb + STEP_M)]
        rr = [r for r in rr if r[0] in drive]
        if len(rr) < 2:
            log(f"  forecourt {fc['id']}: driveway {g} has no sidewalk cut under it, skipped")
            continue
        verts, faces, uvs = [], [], []
        for (x, _yb, yt, zt, _yc, yr, _zs, zr) in rr:
            verts += [(x, yt, zt), (x, yr + s * 0.02, zr + rp["lift_m"])]
            uvs += [(x, yt), (x, yr)]
        for i in range(len(rr) - 1):
            a2, b2 = 2 * i, 2 * (i + 1)
            faces.append((a2, b2, b2 + 1, a2 + 1) if s > 0 else (a2, a2 + 1, b2 + 1, b2))
        made.append(mesh_mod.create_mesh_object(f"ROAD_{fc['id'].upper()}_RAMP_{g}", {"verts": verts, "faces": faces, "uvs": uvs},
                                                coll, [lib[rp["material"]]], dict(props, part="driveway ramp")))
    log(f"  forecourt {fc['id']}: pad {len(rows)} rows x {rows[0][0]:.1f}..{rows[-1][0]:.1f}, "
        f"{len(fc['driveway_gaps'])} driveway gap(s), objects {len(made)}")
    return made


def _quad_box(verts, faces, uvs, corners, z0, z1):
    """Closed box (no bottom) from 4 ground corners (CCW seen from above)."""
    i = len(verts)
    for (x, y) in corners:
        verts.append((x, y, z0)); uvs.append((x + y, z0))
    for (x, y) in corners:
        verts.append((x, y, z1)); uvs.append((x, y))
    for k in range(4):
        a, b = k, (k + 1) % 4
        faces.append((i + a, i + b, i + 4 + b, i + 4 + a))
    faces.append((i + 4, i + 5, i + 6, i + 7))


def _lobby(fc, ring, rows, s, lib, coll, mesh_mod, props):
    """Entrance canopy (soffit slab + fascia), dark glass doors and stone-clad piers on the facade."""
    lb = fc["lobby"]
    xa, xb = lb["x_range"]
    ya, yb = _north_boundary(ring, xa), _north_boundary(ring, xb)
    if ya is None or yb is None:
        return []
    near = [r[3] for r in rows if xa - 1 <= r[0] <= xb + 1]
    z_ground = min(near) if near else rows[0][3]
    L = math.hypot(xb - xa, yb - ya)
    t = ((xb - xa) / L, (yb - ya) / L)
    n = (-t[1], t[0])
    if n[1] * s < 0:                                     # towards the street
        n = (-n[0], -n[1])

    def P(u, d):
        return (xa + t[0] * u + n[0] * d, ya + t[1] * u + n[1] * d)

    def corners(u0, u1, d0, d1):
        c = [P(u0, d0), P(u1, d0), P(u1, d1), P(u0, d1)]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1]))
        return c if area > 0 else c[::-1]

    groups = {}

    def add(material, crn, z0, z1):
        g = groups.setdefault(material, ([], [], []))
        _quad_box(g[0], g[1], g[2], crn, z_ground + z0, z_ground + z1)

    c = lb["canopy"]
    add(c["material"], corners(-0.2, L + 0.2, -0.3, c["depth_m"]), c["z0_m"], c["z1_m"])
    add(c["fascia_material"], corners(-0.25, L + 0.25, c["depth_m"] - 0.05, c["depth_m"] + 0.08),
        c["z0_m"] - 0.15, c["z1_m"] + 0.12)
    d = lb["doors"]
    du0 = (L - d["w_m"]) / 2
    add(d["material"], corners(du0, du0 + d["w_m"], -0.3, d["d_m"]), 0.0, d["h_m"])
    add(d["frame_material"], corners(du0 - 0.1, du0 + d["w_m"] + 0.1, -0.3, d["d_m"] + 0.03), d["h_m"], d["h_m"] + 0.25)
    p = lb["piers"]
    for u0 in (du0 - 0.1 - p["w_m"], du0 + d["w_m"] + 0.1):
        add(p["material"], corners(u0, u0 + p["w_m"], -0.3, p["d_m"]), 0.0, c["z0_m"])
    out = []
    for material, (verts, faces, uvs) in groups.items():
        out.append(mesh_mod.create_mesh_object(f"{fc['id'].upper()}_LOBBY_{material}",
                                               {"verts": verts, "faces": faces, "uvs": uvs}, coll, [lib[material]],
                                               dict(props, part="lobby", model_status=lb["status"])))
    return out


def _prism_along(pts, d0, d1, z0, z1, verts, faces, uvs):
    """Prism following polyline pts [(x, y, z_ground)], d0 < d1 metres to the LEFT of it."""
    i0 = len(verts)
    for k, (x, y, z) in enumerate(pts):
        a, b = pts[max(k - 1, 0)], pts[min(k + 1, len(pts) - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        for dd in (d0, d1):
            verts.append((x + nx * dd, y + ny * dd, z + z0)); uvs.append((x + y, z + z0))
            verts.append((x + nx * dd, y + ny * dd, z + z1)); uvs.append((x, y))
    for k in range(len(pts) - 1):
        a, b = i0 + 4 * k, i0 + 4 * (k + 1)
        faces.append((a + 1, b + 1, b + 3, a + 3))        # top
        faces.append((a + 0, b + 0, b + 1, a + 1))        # d0 side (outer, right of the left offset)
        faces.append((a + 2, a + 3, b + 3, b + 2))        # d1 side
    a, b = i0, i0 + 4 * (len(pts) - 1)
    faces.append((a, a + 1, a + 3, a + 2))
    faces.append((b + 2, b + 3, b + 1, b))


def build_perimeter_fence(fe, ring, lib, coll, mesh_mod, log):
    """Low black base + metal bar fence + hedge behind it, following footprint edges at a garden offset
    (capped at the sidewalk edge). fe: one entry of forecourts.json "fences"."""
    sidewalks = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SIDEWALK_")]
    terrain = [o for o in (bpy.data.objects.get("TERRAIN_main"),) if o]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    raw = []
    e0, e1 = fe["edges"]
    for i in range(e0, e1 + 1):
        p, q = ring[i % len(ring)], ring[(i + 1) % len(ring)]
        L = math.dist(p[:2], q[:2])
        if L < 1e-6:
            continue
        t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        n = (t[1], -t[0]) if area > 0 else (-t[1], t[0])            # outward
        k = 0
        while k * fe["step_m"] <= L:
            u = k * fe["step_m"]
            bx, by = p[0] + t[0] * u, p[1] + t[1] * u
            off, dd = fe["garden_m"], 0.1
            while fe.get("cap_at_sidewalk", True) and dd < fe["garden_m"] + 0.5:
                if _hit(sidewalks, bx + n[0] * dd, by + n[1] * dd) is not None:
                    off = min(off, dd - fe["sidewalk_gap_m"])
                    break
                dd += 0.05
            raw.append((bx + n[0] * off, by + n[1] * off))
            k += 1
    if len(raw) < 3:
        log(f"  fence {fe['id']}: no outline, skipped")
        return []
    w = fe.get("smooth_points", 4)                                 # round the corners
    smooth = []
    for k in range(len(raw)):
        sl = raw[max(0, k - w):k + w + 1]
        smooth.append((sum(p[0] for p in sl) / len(sl), sum(p[1] for p in sl) / len(sl)))
    pts = []
    for x, y in smooth:
        if pts and math.dist(pts[-1][:2], (x, y)) < fe["step_m"] * 0.6:
            continue
        z = _hit(sidewalks + terrain, x, y)
        pts.append((x, y, z if z is not None else 0.0))
    if area < 0:                                                    # walk so that the building is on the left
        pts = pts[::-1]
    props = {"bam_type": "fence", "fence": fe["id"], "model_status": fe["status"]}
    out = []

    def obj(name, material, build, part):
        verts, faces, uvs = [], [], []
        build(verts, faces, uvs)
        out.append(mesh_mod.create_mesh_object(name, {"verts": verts, "faces": faces, "uvs": uvs}, coll,
                                               [lib[material]], dict(props, part=part)))
        return out[-1]

    b = fe["base"]
    obj(f"SOLID_{fe['id'].upper()}_FENCE_BASE", b["material"],
        lambda v, f, u: _prism_along(pts, 0.0, b["thickness_m"], -0.3, b["height_m"], v, f, u), "fence base")
    bars = fe["bars"]

    def build_bars(v, f, u):
        dm = b["thickness_m"] / 2
        acc, step = 0.0, bars["spacing_m"]
        r = bars["size_m"] / 2
        for (x0, y0, z0), (x1, y1, z1) in zip(pts, pts[1:]):
            L = math.dist((x0, y0), (x1, y1))
            if L < 1e-6:
                continue
            tx, ty = (x1 - x0) / L, (y1 - y0) / L
            nx, ny = -ty, tx
            s_ = (step - acc) % step
            while s_ <= L:
                cx, cy, cz = x0 + tx * s_ + nx * dm, y0 + ty * s_ + ny * dm, z0 + (z1 - z0) * s_ / L
                crn = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
                _quad_box(v, f, u, crn, cz + b["height_m"], cz + b["height_m"] + bars["height_m"])
                s_ += step
            acc = (acc + L) % step
        for zr in (b["height_m"] + 0.08, b["height_m"] + bars["height_m"] - 0.06):
            _prism_along(pts, dm - 0.025, dm + 0.025, zr, zr + 0.05, v, f, u)

    obj(f"{fe['id'].upper()}_FENCE_BARS", bars["material"], build_bars, "fence bars")
    hg = fe["hedge"]
    d0 = b["thickness_m"] + 0.05
    d1 = d0 + hg["width_m"]
    obj(f"{fe['id'].upper()}_HEDGE", hg["core_material"],
        lambda v, f, u: _prism_along(pts, d0, d1, -0.2, hg["height_m"], v, f, u), "hedge core")
    sh = obj(f"{fe['id'].upper()}_HEDGE_LEAVES", hg["leaf_material"],
             lambda v, f, u: _prism_along(pts, d0 - 0.06, d1 + 0.06, 0.1, hg["height_m"] + 0.06, v, f, u), "hedge leaves")
    sh.visible_shadow = False
    length = sum(math.dist(a[:2], c[:2]) for a, c in zip(pts, pts[1:]))
    log(f"  fence {fe['id']}: {len(pts)} points, {length:.0f} m")
    return out


def _ground(x, y):
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("SIDEWALK_", "ROAD_", "CURB_", "TERRAIN_", "PAVED_"))]
    z = _hit(objs, x, y)
    return z if z is not None else 0.0


def _marker(name, xyz, lg, direction, coll):
    o = bpy.data.objects.new(name, None)
    o.location = xyz
    o.empty_display_size = 0.3
    coll.objects.link(o)
    o["bam_generated"] = True
    o["bam_type"] = "light_marker"
    o["color"] = lg["color"]
    o["range"] = float(lg["range"])
    o["spot_deg"] = float(lg.get("spot_deg", 0.0))
    o["spot_sharpness"] = float(lg.get("spot_sharpness", 0.3))
    o["fade_at"] = float(lg.get("fade_at", 250.0))
    o["direction"] = [float(c) for c in direction]
    o["model_status"] = lg["status"]
    return o


def build_lights(cfg, rings, lib, coll, mesh_mod, log):
    """CSP light markers (empties read by the track packager) and small emissive fixtures.
    cfg: forecourts.json "lights": {"floodlights": [...], "groups": [...], "fixtures": [...]}"""
    n_mark = n_fix = 0
    for fl in cfg.get("floodlights", []):                 # warm uplights along footprint edges, aimed at the wall
        ring = rings[fl["building_id"]]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
        e0, e1 = fl["edges"]
        carry = 0.0
        for i in range(e0, e1 + 1):
            p, q = ring[i % len(ring)], ring[(i + 1) % len(ring)]
            L = math.dist(p[:2], q[:2])
            if L < 1e-6:
                continue
            t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
            n = (t[1], -t[0]) if area > 0 else (-t[1], t[0])     # outward
            u = (fl["spacing_m"] - carry) % fl["spacing_m"]
            while u <= L:
                x, y = p[0] + t[0] * u + n[0] * fl["offset_m"], p[1] + t[1] * u + n[1] * fl["offset_m"]
                d = (-n[0] * fl["aim_in"], -n[1] * fl["aim_in"], 1.0)
                _marker(f"LIGHTMARK_{fl['id']}_{n_mark:03d}", (x, y, _ground(x, y) + fl["z_m"]), fl, d, coll)
                n_mark += 1
                u += fl["spacing_m"]
            carry = (carry + L) % fl["spacing_m"]
    for lg in cfg.get("groups", []):                       # explicit positions (x, y, height above ground)
        for k, (x, y, h) in enumerate(lg["positions"]):
            if lg.get("cycle_colors"):                   # colour cycle: one light per colour, CSP fades them in turn
                for c, col in enumerate(lg["cycle_colors"]):
                    o = _marker(f"LIGHTMARK_{lg['id']}_{k:02d}_c{c}", (x, y, _ground(x, y) + h), dict(lg, color=col),
                                lg["direction"], coll)
                    o["condition"] = lg["cycle_condition"].format(k=c)
                    n_mark += 1
                continue
            lk = dict(lg, color=lg["colors"][k % len(lg["colors"])]) if lg.get("colors") else lg
            _marker(f"LIGHTMARK_{lg['id']}_{k:02d}", (x, y, _ground(x, y) + h), lk, lg["direction"], coll)
            n_mark += 1
    for fx in cfg.get("fixtures", []):                    # small emissive boxes (get CSP lights via their material)
        verts, faces, uvs = [], [], []
        sx, sy, sz = fx["size_m"]
        for (x, y, h) in fx["positions"]:
            z = _ground(x, y) + h
            if fx.get("ceiling"):                              # stick to the underside above (JPO deck)
                ok, loc, *_ = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),
                                                         Vector((x, y, _ground(x, y) + 1.0)), Vector((0, 0, 1)))
                if ok:
                    z = loc.z - 0.003
            crn = [(x - sx / 2, y - sy / 2), (x + sx / 2, y - sy / 2), (x + sx / 2, y + sy / 2), (x - sx / 2, y + sy / 2)]
            i = len(verts)
            _quad_box(verts, faces, uvs, crn, z - sz, z)
            faces.append((i + 3, i + 2, i + 1, i))               # bottom face (the visible one)
            n_fix += 1
        mesh_mod.create_mesh_object(fx["object"], {"verts": verts, "faces": faces, "uvs": uvs}, coll,
                                    [lib[fx["material"]]], {"bam_type": "fixture", "model_status": fx["status"]})
    log(f"  lights: {n_mark} CSP light marker(s), {n_fix} small fixture(s)")


def _disc(verts, faces, uvs, cx, cy, r, z0, z1, n=40):
    """Round plinth: top disc + side wall."""
    i = len(verts)
    verts.append((cx, cy, z1)); uvs.append((cx, cy))
    for k in range(n):
        a = 2 * math.pi * k / n
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        verts += [(x, y, z1), (x, y, z0)]
        uvs += [(x, y), (x + y, z0)]
    for k in range(n):
        a, b = i + 1 + 2 * k, i + 1 + 2 * ((k + 1) % n)
        faces.append((i, a, b))
        faces.append((a, a + 1, b + 1, b))


def _blob(cx, cy, r, k, n=72):
    """Wavy closed outline (stepped plaza tiers)."""
    return [(cx + r * (1 + 0.1 * math.sin(3 * a + k) + 0.05 * math.cos(5 * a + 2 * k)) * math.cos(a),
             cy + r * (1 + 0.1 * math.sin(3 * a + k) + 0.05 * math.cos(5 * a + 2 * k)) * math.sin(a))
            for a in (2 * math.pi * i / n for i in range(n))]


def build_sculpture(sc, lib, coll, mesh_mod, log):
    """Street letters standing apart on a stepped, wavy plaza ringed by bollards (e.g. 'BRAGA')."""
    cx, cy = sc["plaza_xy"]
    zg = _ground(cx, cy)
    props = {"bam_type": "sculpture", "model_status": sc["status"]}
    v, f, u = [], [], []
    for k, (r, h) in enumerate(sc["plaza_tiers"]):                 # stacked tiers, each a wavy prism
        ring = _blob(cx, cy, r, k * 1.7)
        i0 = len(v)
        v.append((cx, cy, zg + h)); u.append((cx, cy))
        for x, y in ring:
            v += [(x, y, zg + h), (x, y, zg - 0.3)]
            u += [(x, y), (x + y, zg)]
        n = len(ring)
        for j in range(n):
            a, b = i0 + 1 + 2 * j, i0 + 1 + 2 * ((j + 1) % n)
            f.append((i0, a, b))
            f.append((a, a + 1, b + 1, b))
    mesh_mod.create_mesh_object(f"SOLID_{sc['id'].upper()}_PLAZA", {"verts": v, "faces": f, "uvs": u}, coll,
                                [lib[sc["plaza_material"]]], dict(props, part="plaza"))
    outer = _blob(cx, cy, sc["plaza_tiers"][0][0] + 0.5, 0.0, n=int(2 * math.pi * sc["plaza_tiers"][0][0] / sc["bollard_spacing_m"]))
    vb, fb_, ub, vc, fc, uc = [], [], [], [], [], []
    g0, g1 = sc.get("bollard_gap_deg", [0, 0])
    for x, y in outer:
        a = math.degrees(math.atan2(x - cx, y - cy)) % 360           # compass bearing from the centre
        if g0 <= a <= g1:
            continue
        z, r_ = _ground(x, y), 0.07
        sq = [(x - r_, y - r_), (x + r_, y - r_), (x + r_, y + r_), (x - r_, y + r_)]
        _quad_box(vb, fb_, ub, sq, z - 0.1, z + 0.78)
        _quad_box(vc, fc, uc, sq, z + 0.78, z + 0.9)
    mesh_mod.create_mesh_object(f"{sc['id'].upper()}_BOLLARDS", {"verts": vb, "faces": fb_, "uvs": ub}, coll,
                                [lib["metal_dark"]], dict(props, part="bollards"))
    mesh_mod.create_mesh_object(f"{sc['id'].upper()}_BOLLARD_CAPS", {"verts": vc, "faces": fc, "uvs": uc}, coll,
                                [lib[sc["bollard_cap_material"]]], dict(props, part="bollard caps"))
    fbr = math.radians(sc["facing_bearing_deg"])
    facing = (math.sin(fbr), math.cos(fbr))
    top = max(h for _, h in sc["plaza_tiers"])
    for k, lt in enumerate(sc["letters"]):
        x, y = lt["xy"]
        dist = math.hypot(x - cx, y - cy)                    # stand on the tier under the letter
        z = zg + max([h for r, h in sc["plaza_tiers"] if dist < r * 0.9] or [top])
        font = sc.get("font")
        H, D = sc["letter_height_m"], sc["letter_depth_m"]
        layers = [("SOLID_", "", sc["letter_side_material"], 0.0, D, 0.0),        # red body = red sides
                  ("", "_FACE", sc["letter_face_material"], 0.0, 0.02, D / 2 + 0.01),
                  ("", "_STRIPE", sc["letter_side_material"], -0.06, 0.02, D / 2 + 0.025),
                  ("", "_CORE", sc["letter_face_material"], -0.17, 0.02, D / 2 + 0.04)]
        for pre, suf, mat_name, off, depth, push in layers:
            mesh_mod.create_text_mesh_object(
                f"{pre}{sc['id'].upper()}_LETTER_{k}{suf}", lt["text"], H, depth,
                (x + facing[0] * push, y + facing[1] * push, z), facing, coll, lib[mat_name],
                dict(props, part="letter" + suf.lower(), text=lt["text"]), offset_m=off, font_path=font)
        rx, ry = facing[1], -facing[0]                           # along the letter face
        base = [(x - rx * 0.95 - facing[0] * 0.4, y - ry * 0.95 - facing[1] * 0.4),
                (x + rx * 0.95 - facing[0] * 0.4, y + ry * 0.95 - facing[1] * 0.4),
                (x + rx * 0.95 + facing[0] * 0.4, y + ry * 0.95 + facing[1] * 0.4),
                (x - rx * 0.95 + facing[0] * 0.4, y - ry * 0.95 + facing[1] * 0.4)]
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(base, base[1:] + base[:1])) < 0:
            base = base[::-1]
        vb2, fb2, ub2 = [], [], []
        _quad_box(vb2, fb2, ub2, base, z - 0.02, z + 0.08)
        mesh_mod.create_mesh_object(f"{sc['id'].upper()}_LETTER_{k}_BASE", {"verts": vb2, "faces": fb2, "uvs": ub2},
                                    coll, [lib[sc["letter_side_material"]]], dict(props, part="letter base"))
    log(f"  sculpture {sc['id']}: {len(sc['letters'])} letters on a {len(sc['plaza_tiers'])}-tier plaza")


def build_gate(gt, lib, coll, mesh_mod, log):
    """Hotel / car-park entrance on a street: two pillars, a beam, a banner frame on poles and short fences."""
    (ax, ay), (bx, by) = gt["line"]                       # street-side line of the gate, from A to B
    L = math.hypot(bx - ax, by - ay)
    t = ((bx - ax) / L, (by - ay) / L)
    n = (-t[1], t[0]) if gt.get("inward_left", True) else (t[1], -t[0])      # into the property
    if gt.get("street_road_id"):                          # snap the gate line to the sidewalk's back edge
        rid = gt["street_road_id"]
        walks = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(
            (f"SIDEWALK_{rid}_", f"ROAD_{rid}", f"CURB_{rid}_"))]
        mx, my = (ax + bx) / 2, (ay + by) / 2
        edge = None
        for k in range(0, 400):                           # from 15 m inside the property towards the street
            d_ = 15.0 - k * 0.05
            if _hit(walks, mx + n[0] * d_, my + n[1] * d_) is not None:
                edge = d_
                break
        if edge is not None:
            shift = edge + 0.05
            ax, ay, bx, by = ax + n[0] * shift, ay + n[1] * shift, bx + n[0] * shift, by + n[1] * shift
    P = lambda s_, d_: (ax + t[0] * s_ + n[0] * d_, ay + t[1] * s_ + n[1] * d_)
    zg = _ground(*P(L / 2, 0.0))
    props = {"bam_type": "gate", "model_status": gt["status"]}
    groups = {}

    def box(material, s0, s1, d0, d1, z0, z1):
        g = groups.setdefault(material, ([], [], []))
        c = [P(s0, d0), P(s1, d0), P(s1, d1), P(s0, d1)]
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(c, c[1:] + c[:1]))
        _quad_box(g[0], g[1], g[2], c if area > 0 else c[::-1], zg + z0, zg + z1)

    o0, o1 = gt["opening_m"]
    for s_ in (o0 - 0.6, o1):                              # pillars
        box(gt["pillar_material"], s_, s_ + 0.6, 0.0, 0.6, -0.2, gt["pillar_height_m"])
    box(gt["pillar_material"], o0 - 0.7, o1 + 0.7, -0.1, 0.7, gt["pillar_height_m"] - 0.6, gt["pillar_height_m"])  # beam
    bf = gt["banner"]
    for s_ in (bf["s_range"][0], bf["s_range"][1] - 0.15):                                   # banner poles
        box("metal_dark", s_, s_ + 0.15, bf["d_m"], bf["d_m"] + 0.15, gt["pillar_height_m"], bf["z_range"][1] + 0.6)
    box(bf["material"], bf["s_range"][0], bf["s_range"][1], bf["d_m"] + 0.15, bf["d_m"] + 0.25, *bf["z_range"])
    box("metal_dark", bf["s_range"][0], bf["s_range"][1], bf["d_m"], bf["d_m"] + 0.15, bf["z_range"][1] + 0.5,
        bf["z_range"][1] + 0.6)                                                               # top rail
    for s0, s1 in gt["fences"]:                            # low white wall + black bars + pillars
        box(gt["pillar_material"], s0, s1, 0.1, 0.4, -0.2, 0.6)
        k = s0
        while k <= s1:
            box("metal_dark", k, k + 0.03, 0.22, 0.27, 0.6, 1.6)
            k += 0.14
        k = s0
        while k <= s1:
            box(gt["pillar_material"], k - 0.2, k + 0.2, 0.05, 0.45, -0.2, 1.8)
            k += 3.0
    for material, (v, f, u) in groups.items():
        mesh_mod.create_mesh_object(f"SOLID_{gt['id'].upper()}_GATE_{material}", {"verts": v, "faces": f, "uvs": u},
                                    coll, [lib[material]], dict(props, part="gate"))
    log(f"  gate {gt['id']}: opening {o1 - o0:.1f} m")


def build_street_parking(sp, lib, coll, mesh_mod, log):
    """Kerb-side parking area between a street and a facade: asphalt with painted bays and cones, then a
    sidewalk with a kerb along the facade (the street's own sidewalk is cut there by build_map)."""
    road = bpy.data.objects.get(f"ROAD_{sp['road_id']}")
    if road is None:
        log(f"  street parking {sp['id']}: road missing, skipped")
        return
    (ax, ay), (bx, by) = sp["front"]
    L = math.hypot(bx - ax, by - ay)
    t = ((bx - ax) / L, (by - ay) / L)
    n = (-t[1], t[0])
    probe = lambda nn: next((d for d in [k * 0.1 for k in range(1, 400)]
                             if _hit([road], ax + t[0] * L / 2 + nn[0] * d, ay + t[1] * L / 2 + nn[1] * d) is not None), None)
    if probe(n) is None or (probe((-n[0], -n[1])) is not None and probe((-n[0], -n[1])) < probe(n)):
        n = (-n[0], -n[1])                                   # towards the street
    rows = []
    k = 0
    while k <= L + 1e-6:
        px, py = ax + t[0] * k, ay + t[1] * k
        d = next((d for d in [j * 0.1 for j in range(1, 400)] if _hit([road], px + n[0] * d, py + n[1] * d) is not None), None)
        if d is not None:
            z = _hit([road], px + n[0] * (d + 0.3), py + n[1] * (d + 0.3))
            rows.append((k, px, py, d, z))
        k += 1.0
    if len(rows) < 2:
        log(f"  street parking {sp['id']}: street not found in front of the facade, skipped")
        return
    sw = sp["sidewalk_m"]
    props = {"bam_type": "street_parking", "model_status": sp["status"]}
    pad, walk, kerb = ([], [], []), ([], [], []), ([], [], [])
    P = lambda r, dd, dz=0.0: (r[1] + n[0] * dd, r[2] + n[1] * dd, r[4] + dz)
    for g, (d0, d1, dz) in ((pad, (sw, None, 0.004)), (walk, (0.0, sw, 0.15))):
        v, f, u = g
        for r in rows:
            far = r[3] + 0.3 if d1 is None else d1
            for dd in (d0, far):
                v.append(P(r, dd, dz)); u.append((v[-1][0], v[-1][1]))
        for i in range(len(rows) - 1):
            a = 2 * i
            f.append((a, a + 2, a + 3, a + 1))
    v, f, u = kerb                                          # kerb face along the sidewalk edge
    for i in range(len(rows) - 1):
        r, q = rows[i], rows[i + 1]
        j = len(v)
        v += [P(r, sw, 0.0), P(q, sw, 0.0), P(q, sw, 0.15), P(r, sw, 0.15)]
        u += [(0, 0), (1, 0), (1, 1), (0, 1)]
        f.append((j, j + 1, j + 2, j + 3))
    for name, (v, f, u), mat in ((f"ROAD_{sp['id'].upper()}_PARKING", pad, "asphalt"),
                                 (f"SIDEWALK_{sp['id'].upper()}_FRONT", walk, "sidewalk_andesite"),
                                 (f"CURB_{sp['id'].upper()}_FRONT", kerb, "curb_painted")):
        o = mesh_mod.create_mesh_object(name, {"verts": v, "faces": f, "uvs": u}, coll, [lib[mat]], dict(props, part=name))
        # faces must look up: flip the strip if it came out upside down
        if o.data.polygons and o.data.polygons[0].normal.z < 0 and "CURB" not in name:
            for poly in o.data.polygons:
                poly.flip()
    # bay lines (diagonal) and cones
    v, f, u = [], [], []
    ang = math.radians(sp["bay_angle_deg"])
    depth = 5.0
    k = 1.0
    while k < L - 1.0:
        r = min(rows, key=lambda r: abs(r[0] - k))
        sx, sy = r[1] + n[0] * sw, r[2] + n[1] * sw
        dx = n[0] * math.sin(ang) + t[0] * math.cos(ang)
        dy = n[1] * math.sin(ang) + t[1] * math.cos(ang)
        ex, ey = sx + dx * depth, sy + dy * depth
        w = 0.06
        j = len(v)
        z = r[4] + 0.01
        v += [(sx - dy * w, sy + dx * w, z), (sx + dy * w, sy - dx * w, z), (ex + dy * w, ey - dx * w, z), (ex - dy * w, ey + dx * w, z)]
        u += [(0, 0), (1, 0), (1, 1), (0, 1)]
        f.append((j, j + 1, j + 2, j + 3))
        k += sp["bay_spacing_m"]
    if f:
        o = mesh_mod.create_mesh_object(f"MARKING_{sp['id'].upper()}_BAYS", {"verts": v, "faces": f, "uvs": u}, coll,
                                        [lib["road_paint_white"]], dict(props, part="bays"))
        for poly in o.data.polygons:
            if poly.normal.z < 0:
                poly.flip()
    from mesh_primitives import lathe, merge
    cones = []
    for ft, fd in sp.get("cones", []):
        r = min(rows, key=lambda r: abs(r[0] - ft * L))
        cx, cy = r[1] + n[0] * (sw + fd * (r[3] - sw)), r[2] + n[1] * (sw + fd * (r[3] - sw))
        z = r[4] + 0.004
        cones.append(lathe([(0.0, z), (0.2, z), (0.2, z + 0.04), (0.14, z + 0.05), (0.03, z + 0.7), (0.0, z + 0.7)], 10, 0,
                           cx=cx, cy=cy))
    if cones:
        g = merge(cones)
        mesh_mod.create_mesh_object(f"{sp['id'].upper()}_CONES", g, coll, [lib["cone_orange"]], dict(props, part="cones"))
    n_l = place_braga_lamps(sp, rows, n, sw, lib, coll, mesh_mod)
    log(f"  street parking {sp['id']}: {len(rows)} rows, {len(sp.get('cones', []))} cones, {n_l} lamps")


def build_road_decals(decals, lib, coll, mesh_mod, log):
    """Alpha-blended paint decals lying on the road (writing, numbered crossings). up_bearing_deg = compass
    direction of the top of the writing (the far side for drivers who read it)."""
    roads = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("ROAD_", "PAVED_"))]
    n = 0
    for dc in decals:
        cx, cy = dc["center"]
        w, h = dc["size"]
        b = math.radians(dc["up_bearing_deg"])
        up = (math.sin(b), math.cos(b))
        road = bpy.data.objects.get(f"ROAD_{dc['road_id']}") if dc.get("road_id") else None
        if road is not None:                              # centre on the carriageway, never onto the kerb
            side = (up[1], -up[0])
            hit = lambda d_: _hit([road], cx + side[0] * d_, cy + side[1] * d_) is not None
            lo = next((d_ for d_ in [-k * 0.05 for k in range(1, 400)] if not hit(d_)), -10.0)
            hi = next((d_ for d_ in [k * 0.05 for k in range(1, 400)] if not hit(d_)), 10.0)
            mid = (lo + hi) / 2
            cx, cy = cx + side[0] * mid, cy + side[1] * mid
            w = min(w, (hi - lo) - 2 * dc.get("kerb_clearance_m", 0.4))
        right = (-up[1], up[0]) if False else (up[1], -up[0])     # 90 deg clockwise from up = reader's right
        steps_u, steps_v = max(2, int(w / 0.5)), max(2, int(h / 0.5))   # follow the road surface
        verts, faces, uvs = [], [], []
        for j in range(steps_v + 1):
            for i in range(steps_u + 1):
                fu, fv = i / steps_u, j / steps_v
                x = cx + right[0] * (fu - 0.5) * w + up[0] * (fv - 0.5) * h
                y = cy + right[1] * (fu - 0.5) * w + up[1] * (fv - 0.5) * h
                z = _hit(roads, x, y)
                verts.append((x, y, (z if z is not None else _ground(x, y)) + 0.012))
                uvs.append((fu, fv))
        for j in range(steps_v):
            for i in range(steps_u):
                a = j * (steps_u + 1) + i
                faces.append((a, a + 1, a + steps_u + 2, a + steps_u + 1))
        o = mesh_mod.create_mesh_object(f"DECAL_{dc['id'].upper()}", {"verts": verts, "faces": faces, "uvs": uvs}, coll,
                                        [lib[dc["material"]]], {"bam_type": "road_marking", "model_status": dc["status"]})
        o["ac_alpha_blend"] = True
        o.visible_shadow = False
        for poly in o.data.polygons:
            if poly.normal.z < 0:
                poly.flip()
        n += 1
    log(f"  road decals: {n}")


def place_braga_lamps(sp, rows, n, sw, lib, coll, mesh_mod):
    """Braga lamps along a parking sidewalk (kerb side), facing the street."""
    from asset_lamp_asia_afrika import build_lamp_braga
    every = sp.get("lamps_every_m")
    if not every:
        return 0
    geo = build_lamp_braga({"pole_height_m": 4.3, "arm_reach_m": 0.62, "maung_height_m": 0.6}, "LOD0")
    yaw = math.atan2(n[1], n[0]) - math.pi / 2                # local +Y -> n (towards the street)
    c, s_ = math.cos(yaw), math.sin(yaw)
    count, k = 0, every / 2
    L = rows[-1][0]
    while k < L:
        r = min(rows, key=lambda r: abs(r[0] - k))
        px, py = r[1] + n[0] * (sw - 0.6), r[2] + n[1] * (sw - 0.6)
        z = r[4] + 0.15
        g = {"verts": [(px + x * c - y * s_, py + x * s_ + y * c, z + zz) for x, y, zz in geo["verts"]],
             "faces": geo["faces"], "uvs": geo["uvs"], "material_indices": geo["material_indices"]}
        mesh_mod.create_mesh_object(f"STREET_LAMP_BRAGA_{sp['id'].upper()}_{count}", g, coll,
                                    [lib["metal_lamp_paint"], lib["lamp_glass"], lib["planter_white"], lib["flower_red"]],
                                    {"bam_type": "street_lamp_braga", "lod_level": "LOD0", "lod_out_m": 70.0,
                                     "model_status": "Braga lamp on the parking sidewalk"})
        count += 1
        k += every
    return count
