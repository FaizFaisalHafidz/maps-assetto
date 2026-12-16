"""
asset_street_furniture.py — Detailed street furniture of Jl. Asia Afrika
modelled from the user's photos (data/references/street_level/references.json,
USERPHOTOS_20261002). Parameters: data/props/street_furniture.json.

    stone_sphere(p, lod)   rough stone ball on the sidewalk (photos 21, 23, 26, 27)
    bowl_planter(p, lod)   black bowl on stone turtles on a square pedestal (18, 19, 22, 25)
    bench_slats(p, lod)    wooden slat bench with cast-iron ends (18, 21)

Local frame: origin on the ground, +Y = towards the road. Each geometry
carries "material_slots" (catalog material names, index = material_indices).
"""

import math

from mesh_primitives import lathe, merge, tube, uv_sphere
from props_generator import box

LOD_DETAIL = {"LOD0": 1.0, "LOD1": 0.5, "LOD2": 0.25}


def _with(geo, index):
    geo["material_indices"] = [index] * len(geo["faces"])
    return geo


def _jitter(i, amount):
    """Deterministic pseudo-random value in [-amount, amount] for vertex i."""
    return amount * (2.0 * ((math.sin(i * 12.9898) * 43758.5453) % 1.0) - 1.0)


def foliage_clump(base, radius, clusters, lod, material):
    """Irregular shrub: overlapping small leaf balls of varying size inside
    a dome (instead of one smooth dome). Deterministic."""
    if lod == "LOD2" or clusters <= 1:
        return [uv_sphere(base, radius, 3, 6, material, squash=0.4)]
    d = LOD_DETAIL[lod]
    out = []
    n = clusters if lod == "LOD0" else max(3, clusters // 3)
    for k in range(n):
        a = k * 2.399963                                     # golden angle spread
        rr = radius * 0.75 * math.sqrt((k + 0.5) / n)
        size = radius * (0.32 + 0.12 * ((math.sin(k * 7.13) + 1) / 2))
        z = base[2] + size * 0.5 + (radius * 0.35) * (1 - rr / radius)
        out.append(uv_sphere((base[0] + rr * math.cos(a), base[1] + rr * math.sin(a), z), size,
                             max(3, int(5 * d)), max(5, int(8 * d)), material, squash=0.8))
    return out


def stone_sphere(p, lod="LOD0"):
    d = LOD_DETAIL[lod]
    r = p["diameter_m"] / 2.0
    rings, segs = max(4, int(14 * d)), max(6, int(22 * d))
    geo = uv_sphere((0.0, 0.0, r - p["sink_m"]), r, rings, segs, 0)
    if lod == "LOD0":                                       # rough, hand-cut surface
        verts = []
        for i, (x, y, z) in enumerate(geo["verts"]):
            cz = r - p["sink_m"]
            k = 1.0 + _jitter(i, p["roughness_m"]) / r
            verts.append((x * k, y * k, cz + (z - cz) * k))
        geo["verts"] = verts
    geo = _with(geo, 0)
    geo["material_slots"] = ["stone_rough"]
    return geo


def bowl_planter(p, lod="LOD0", variant=0):
    """Material slots: 0 bowl, 1 pedestal, 2 turtles, 3 soil, 4 green leaves,
    5 red leaves, 6 stems, 7 simple foliage (LOD2)."""
    d = LOD_DETAIL[lod]
    seg = max(6, int(24 * d))
    ped_w, ped_h = p["pedestal_size_m"], p["pedestal_height_m"]
    bowl_r, bowl_h = p["bowl_radius_m"], p["bowl_depth_m"]
    bowl_z = ped_h + p["turtle_height_m"]
    parts = [_with(box(0.0, 0.0, 0.0, ped_w, ped_w, ped_h), 1),
             _with(box(0.0, 0.0, ped_h - 0.04, ped_w + 0.06, ped_w + 0.06, 0.04), 1)]    # top lip
    if lod != "LOD2":                                        # turtles carrying the bowl
        for k in range(3):
            a = 2 * math.pi * k / 3 + 0.5
            cx, cy = 0.17 * math.cos(a), 0.17 * math.sin(a)
            shell = uv_sphere((cx, cy, ped_h + 0.02), 0.12, max(3, int(6 * d)), max(5, int(10 * d)), 2, squash=0.7)
            parts.append(shell)
            if lod == "LOD0":
                parts.append(uv_sphere((cx + 0.14 * math.cos(a), cy + 0.14 * math.sin(a), ped_h + 0.05),
                                       0.045, 4, 6, 2))
    else:
        parts.append(_with(lathe([(0.15, ped_h), (0.15, bowl_z)], seg, 2, cap_top=False), 2))
    bowl = lathe([(0.0, bowl_z), (bowl_r * 0.35, bowl_z), (bowl_r * 0.8, bowl_z + bowl_h * 0.45),
                  (bowl_r, bowl_z + bowl_h), (bowl_r * 0.95, bowl_z + bowl_h + 0.02)], seg, 0, cap_top=False)
    parts.append(bowl)
    soil_z = bowl_z + bowl_h - 0.03
    soil = lathe([(bowl_r * 0.93, soil_z - 0.01), (0.0, soil_z)], seg, 3, cap_top=False)
    soil["uvs"] = [(x, y) for x, y, _ in soil["verts"]]      # planar UVs: no swirl in the mulch texture
    parts.append(soil)
    plants = p.get("plants")
    if plants and lod in ("LOD0", "LOD1"):               # stem-by-stem, leaf-by-leaf shrubs
        from vegetation_generator import shrub
        for i, (name, spec) in enumerate(plants.items()):
            slots = {"stem": 6, "leaf": 4 if spec.get("leaf") == "green" else 5}
            parts.append(shrub((0.0, 0.0, soil_z), bowl_r * 0.82, spec, lod, seed=variant * 101 + i * 7 + 1,
                               slots=slots))
    else:
        parts += foliage_clump((0.0, 0.0, soil_z + 0.01), bowl_r * 0.85, p.get("foliage_clusters", 11), lod, 7)
    geo = merge(parts)
    geo["material_slots"] = ["planter_black", "concrete", "stone_rough", "soil_mulch",
                             "leaf_green", "leaf_red", "plant_stem", "vegetation"]
    return geo


def bench_slats(p, lod="LOD0"):
    L, depth, seat_h = p["length_m"], p["depth_m"], p["seat_height_m"]
    parts = []
    n_seat = p["seat_slats"] if lod == "LOD0" else 1
    slat_d = depth / n_seat
    for k in range(n_seat):                                  # seat slats (+Y = front)
        y = -depth / 2 + slat_d * (k + 0.5)
        parts.append(_with(box(0.0, y, seat_h - 0.03, L, slat_d * 0.82, 0.03), 0))
    n_back = p["back_slats"] if lod == "LOD0" else 1
    for k in range(n_back):
        z = seat_h + 0.08 + k * (p["back_height_m"] / n_back)
        parts.append(_with(box(0.0, -depth / 2 - 0.02 - k * 0.025, z, L, 0.025,
                               p["back_height_m"] / n_back * (0.8 if n_back > 1 else 1.0)), 0))
    if lod != "LOD2":                                        # cast-iron ends (photo 18)
        from mesh_primitives import spiral
        r_bar = p.get("frame_bar_radius_m", 0.03)
        for x in (-L / 2 + 0.07, L / 2 - 0.07):
            sides = 6 if lod == "LOD0" else 4
            # front leg: splayed foot, curving up into the armrest
            parts.append(_with(tube([(x, depth / 2 + 0.06, 0.0), (x, depth / 2 - 0.02, seat_h * 0.35),
                                     (x, depth / 2 - 0.04, seat_h * 0.8), (x, depth / 2 - 0.01, seat_h + 0.14),
                                     (x, depth / 2 + 0.04, seat_h + 0.2)], r_bar, sides, 1), 1))
            # back leg + back post
            parts.append(_with(tube([(x, -depth / 2 - 0.04, 0.0), (x, -depth / 2 + 0.03, seat_h * 0.5),
                                     (x, -depth / 2 + 0.01, seat_h), (x, -depth / 2 - 0.05, seat_h + p["back_height_m"] + 0.1)],
                                    r_bar, sides, 1), 1))
            # armrest with a curled front end
            parts.append(_with(tube([(x, depth / 2 + 0.04, seat_h + 0.2), (x, 0.05, seat_h + 0.25),
                                     (x, -depth / 2 - 0.02, seat_h + 0.22)], r_bar * 0.8, sides, 1), 1))
            parts.append(_with(box(x, 0.0, seat_h - 0.07, 0.05, depth + 0.04, 0.05), 1))   # seat rail
            if lod == "LOD0":
                # scroll ornament between the legs + round badge on the front leg (logo not modelled)
                for k, (cy, cz, turns, rad) in enumerate(((0.06, seat_h * 0.45, 1.4, 0.11), (-0.12, seat_h * 0.3, 1.2, 0.08))):
                    curve = spiral(turns, rad, rad * 0.15, points=26, start_angle=k * 2.0,
                                   direction=1.0 if k else -1.0)
                    parts.append(_with(tube([(x, cy + a, cz + b) for a, b in curve], 0.012, 5, 1), 1))
                badge = lathe([(0.0, -0.012), (0.06, -0.012), (0.06, 0.012), (0.0, 0.012)], 12, 1)
                badge["verts"] = [(x + (vz if x > 0 else -vz), depth / 2 - 0.02 + vx, seat_h * 0.62 + vy)
                                  for vx, vy, vz in badge["verts"]]
                parts.append(badge)
    geo = merge(parts)
    geo["material_slots"] = ["wood_slats", "metal_dark"]
    return geo


ASSETS = {"stone_sphere": stone_sphere, "bowl_planter": bowl_planter, "bench": bench_slats}


def _braga_lamp(p, lod="LOD0"):
    from asset_lamp_asia_afrika import build_lamp_braga
    return build_lamp_braga(p, lod)


ASSETS["street_lamp_braga"] = _braga_lamp
