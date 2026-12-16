"""
vegetation_generator.py — Procedural plants built stem by stem and leaf by leaf.

Pure Python geometry (deterministic: same seed -> same plant).

    shrub(center, radius, spec, lod, seed, slots)

spec (from data/props/street_furniture.json -> "plants"):
    stems            number of stems at LOD0
    height_m         [min, max] stem height
    lean_deg         maximum outward lean of a stem
    leaves_per_stem  [min, max]
    leaf_length_m    [min, max]; leaves get smaller towards the tip
    leaf_width_ratio width / length
    leaf_pitch_deg   [min, max] angle of a leaf above the horizontal
    area             "all" or "back" (back third of the bowl, -Y side)

Leaves are 5-vertex lance shapes with a raised midrib (V-crease) so they
catch light like real leaves. UVs are per leaf (0..1, V from base to tip)
for the leaf texture. Leaves are single-sided; the AC export must render
the leaf materials double-sided (noted on the material).

slots: {"stem": index, "leaf": index} material indices to use.
"""

import math
import random

from mesh_primitives import tube

LOD_FACTOR = {"LOD0": 1.0, "LOD1": 0.3}


def _leaf(base, direction, side, length, width, droop):
    """Lance-shaped leaf. direction: unit vector along the leaf (outward/up),
    side: unit vector across the leaf. Returns (verts, faces, uvs)."""
    def at(t, s, lift=0.0):
        return tuple(base[k] + direction[k] * length * t + side[k] * width * s
                     + (lift - droop * t * t) * (1.0 if k == 2 else 0.0) for k in range(3))
    crease = width * 0.12
    verts = [at(0.0, 0.0), at(0.4, -0.5), at(0.4, 0.0, crease), at(0.4, 0.5), at(1.0, 0.0)]
    uvs = [(0.5, 0.0), (0.0, 0.4), (0.5, 0.4), (1.0, 0.4), (0.5, 1.0)]
    faces = [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)]     # upper side faces up (towards light)
    return verts, faces, uvs


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def shrub(center, radius, spec, lod, seed, slots):
    rng = random.Random(seed)
    factor = LOD_FACTOR.get(lod, 0.3)
    stems = max(3, int(spec["stems"] * factor))
    verts, faces, uvs, mats = [], [], [], []

    def add(part, material):
        base = len(verts)
        verts.extend(part["verts"])
        uvs.extend(part["uvs"])
        faces.extend(tuple(i + base for i in f) for f in part["faces"])
        mats.extend([material] * len(part["faces"]))

    cx, cy, cz = center
    for k in range(stems):
        # stem root position inside the bowl (uniform on a disc / back third)
        while True:
            r = radius * math.sqrt(rng.random())
            a = rng.uniform(0, 2 * math.pi)
            px, py = r * math.cos(a), r * math.sin(a)
            if spec.get("area", "all") != "back" or py < -radius * 0.25:
                break
        height = rng.uniform(*spec["height_m"]) * (1.0 - 0.25 * (r / radius))   # lower near the rim
        lean = math.radians(rng.uniform(0, spec["lean_deg"])) * (0.4 + r / radius)
        out = _norm([px, py, 0.0]) if r > 1e-6 else [1.0, 0.0, 0.0]
        tip_dir = _norm([out[0] * math.sin(lean), out[1] * math.sin(lean), math.cos(lean)])
        segments = 4
        path = []
        for i in range(segments + 1):
            t = i / segments
            bend = t * t                                   # stems curve outward more at the top
            path.append((cx + px + tip_dir[0] * height * bend * 0.6,
                         cy + py + tip_dir[1] * height * bend * 0.6,
                         cz + tip_dir[2] * height * t))
        if lod == "LOD0":
            add(tube(path, spec.get("stem_radius_m", 0.0035), 3, slots["stem"],
                     radius_end=spec.get("stem_radius_m", 0.0035) * 0.5), slots["stem"])

        def point_on(pts, t):
            n_seg = len(pts) - 1
            i0 = min(int(t * n_seg), n_seg - 1)
            f = t * n_seg - i0
            return [pts[i0][c] + (pts[i0 + 1][c] - pts[i0][c]) * f for c in range(3)]

        def leaves_along(pts, count, t_from, size_scale):
            yaw = rng.uniform(0, 2 * math.pi)
            for j in range(count):
                t = t_from + (1.0 - t_from) * (j + 1) / count
                p = point_on(pts, t)
                yaw += math.pi * rng.uniform(0.55, 0.85)       # alternate / spiral arrangement
                pitch = math.radians(rng.uniform(*spec["leaf_pitch_deg"]))
                d = [math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)]
                side = _norm([-math.sin(yaw), math.cos(yaw), 0.0])
                length = rng.uniform(*spec["leaf_length_m"]) * size_scale * (1.0 - 0.35 * t)
                v, fc, uv = _leaf(p, d, side, length, length * spec["leaf_width_ratio"], length * 0.2)
                add({"verts": v, "faces": fc, "uvs": uv}, slots["leaf"])

        leaf_factor = 1.0 if lod == "LOD0" else 0.5
        leaves_along(path, max(2, int(rng.randint(*spec["leaves_per_stem"]) * leaf_factor)), 0.2, 1.0)

        # side branches fan out from the stem -> bushy mound instead of bare sticks
        n_branch = rng.randint(*spec.get("branches", [0, 0])) if lod == "LOD0" else min(1, spec.get("branches", [0, 0])[1])
        for _ in range(n_branch):
            start = point_on(path, rng.uniform(0.3, 0.8))
            yaw = rng.uniform(0, 2 * math.pi)
            pitch = math.radians(rng.uniform(25, 60))
            blen = height * rng.uniform(*spec.get("branch_len_ratio", [0.3, 0.5]))
            bdir = [math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)]
            bpath = [start, [start[c] + bdir[c] * blen * 0.5 + (0.0 if c < 2 else blen * 0.08) for c in range(3)],
                     [start[c] + bdir[c] * blen for c in range(3)]]
            if lod == "LOD0":
                add(tube(bpath, spec.get("stem_radius_m", 0.0035) * 0.6, 3, slots["stem"]), slots["stem"])
            leaves_along(bpath, max(2, int(rng.randint(*spec.get("leaves_per_branch", [4, 6])) * leaf_factor)),
                         0.1, 0.9)
        # crown leaf cluster at the stem tip
        tip = path[-1]
        for j in range(2 if lod == "LOD0" else 1):
            yaw = rng.uniform(0, 2 * math.pi)
            d = [math.cos(yaw) * 0.5, math.sin(yaw) * 0.5, 0.85]
            side = _norm([-math.sin(yaw), math.cos(yaw), 0.0])
            length = spec["leaf_length_m"][0] * 0.8
            v, fc, uv = _leaf(tip, _norm(d), side, length, length * spec["leaf_width_ratio"], 0.0)
            add({"verts": v, "faces": fc, "uvs": uv}, slots["leaf"])

    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats}
