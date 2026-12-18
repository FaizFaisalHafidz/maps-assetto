"""
tree_generator.py — Procedural trees for Assetto Corsa: a trunk and branches
(low-poly tubes) plus a crown of leaf-cluster cards (alpha-tested quads using a
2 x 2 atlas, see texture "leaf_cluster"). Pure Python geometry.

A preset (data/vegetation/tree_config.json) describes one tree shape at a
reference size; every placed tree is an instance of a preset / variant / LOD
mesh, scaled to its own crown radius and height. LODs:
    LOD0  trunk + main and secondary branches + many small cards
    LOD1  trunk + main branches + fewer, larger cards
    LOD2  trunk only + a handful of big cards (far distance)
Material slots: 0 = bark, 1 = leaves (names given by the preset).
"""

import math
import random
import zlib

from mesh_primitives import merge, tube

LOD_CARDS = {"LOD0": (1.0, 1.0), "LOD1": (0.33, 1.65), "LOD2": (0.1, 2.8)}   # (card count factor, card size factor)


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def crown_frame(p):
    """(crown centre z, horizontal radius, vertical half-height) at reference size."""
    h, r = p["ref_height_m"], p["ref_crown_radius_m"]
    base = p["trunk_ratio"] * h
    rv = (h - base) / 2.0
    return base + rv, r, rv


def _cards(p, lod, rnd):
    cz, R, Rv = crown_frame(p)
    count_f, size_f = LOD_CARDS[lod]
    n = max(4, int(round(p["cards"] * count_f)))
    verts, faces, uvs = [], [], []
    for _ in range(n):
        # point in the crown, biased to the outer shell, more at the top than below
        d = _norm([rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0.25, 1)])
        f = p.get("shell_min", 0.55) + (1 - p.get("shell_min", 0.55)) * rnd.random() ** 0.5
        c = [d[0] * R * f, d[1] * R * f, cz + d[2] * Rv * f]
        s = p["card_m"] * size_f * rnd.uniform(0.8, 1.25)
        # card faces roughly outwards, its "up" stays near world up (leaf shading reads right)
        nrm = _norm([d[0] + rnd.uniform(-0.5, 0.5), d[1] + rnd.uniform(-0.5, 0.5), d[2] * 0.6 + rnd.uniform(-0.3, 0.3)])
        up = [0.0, 0.0, 1.0]
        t = _cross(up, nrm)
        if math.sqrt(sum(x * x for x in t)) < 1e-3:
            t = [1.0, 0.0, 0.0]
        t = _norm(t)
        b = _norm(_cross(nrm, t))
        roll = rnd.uniform(-0.6, 0.6)
        t, b = ([t[k] * math.cos(roll) + b[k] * math.sin(roll) for k in range(3)],
                [-t[k] * math.sin(roll) + b[k] * math.cos(roll) for k in range(3)])
        base = len(verts)
        for su, sv in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
            verts.append(tuple(c[k] + t[k] * s * su + b[k] * s * sv * p.get("card_aspect", 1.0) for k in range(3)))
        cell = rnd.randrange(4)
        u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
        uvs += [(u0 + 0.004, v0 + 0.004), (u0 + 0.496, v0 + 0.004), (u0 + 0.496, v0 + 0.496), (u0 + 0.004, v0 + 0.496)]
        faces.append((base, base + 1, base + 2, base + 3))
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": [1] * len(faces)}


def _wood(p, lod, rnd):
    h = p["ref_height_m"]
    base = p["trunk_ratio"] * h
    r0 = p["trunk_radius_m"]
    sides = {"LOD0": 7, "LOD1": 5, "LOD2": 4}[lod]
    lean = [rnd.uniform(-1, 1) * p.get("lean_m", 0.3), rnd.uniform(-1, 1) * p.get("lean_m", 0.3)]
    top = [lean[0], lean[1], base]
    parts = [tube([(0.0, 0.0, -0.4), (lean[0] * 0.3, lean[1] * 0.3, base * 0.5), tuple(top),
                   (lean[0] * 1.1, lean[1] * 1.1, base + p.get("leader_m", 0.0))],
                  r0, sides, 0, radius_end=r0 * 0.55)]
    if lod == "LOD2":
        return parts
    cz, R, Rv = crown_frame(p)
    n_main = p["branches"] if lod == "LOD0" else (max(2, p["branches"] // 2) if p["branches"] else 0)
    for k in range(n_main):
        a = 2 * math.pi * (k + rnd.random() * 0.6) / n_main
        z0 = base * rnd.uniform(0.8, 1.0)
        end = [math.cos(a) * R * rnd.uniform(0.5, 0.75), math.sin(a) * R * rnd.uniform(0.5, 0.75),
               cz + Rv * rnd.uniform(-0.2, 0.5)]
        mid = [end[0] * 0.45 + top[0] * 0.55, end[1] * 0.45 + top[1] * 0.55, (z0 + end[2]) / 2 + Rv * 0.15]
        parts.append(tube([(top[0], top[1], z0), tuple(mid), tuple(end)], r0 * 0.5, max(4, sides - 2), 0,
                          radius_end=r0 * 0.12))
        if lod == "LOD0":                                   # two secondary branches
            for j in range(2):
                b = a + rnd.uniform(-0.9, 0.9)
                s0 = mid if j == 0 else end
                tip = [s0[0] + math.cos(b) * R * 0.35, s0[1] + math.sin(b) * R * 0.35, s0[2] + Rv * rnd.uniform(0.0, 0.4)]
                parts.append(tube([tuple(s0), tuple(tip)], r0 * 0.2, 4, 0, radius_end=r0 * 0.06))
    return parts


def build_tree(preset, lod, variant):
    """Geometry of one preset / variant / LOD at reference size, origin at the trunk base."""
    rnd = random.Random(zlib.crc32(f"{preset['name']}|{variant}".encode()))   # deterministic
    wood = _wood(preset, lod, random.Random(rnd.random()))
    cards = _cards(preset, lod, random.Random(rnd.random()))
    geo = merge(wood + [cards])
    geo["material_slots"] = [preset["bark_material"], preset["leaf_material"]]
    return geo


def thin_detections(trees, small_m=2.7, overlap=0.9, min_gap_m=1.2):
    """Drop crown fragments: a small crown largely inside a bigger accepted one,
    and near-duplicates. trees: dicts with x, y, crown_radius_m."""
    kept = []
    for t in sorted(trees, key=lambda t: -t["crown_radius_m"]):
        bad = False
        for k in kept:
            d = math.hypot(t["x"] - k["x"], t["y"] - k["y"])
            if d < min_gap_m or (t["crown_radius_m"] <= small_m
                                 and d < overlap * (t["crown_radius_m"] + k["crown_radius_m"]) * 0.75):
                bad = True
                break
        if not bad:
            kept.append(t)
    return kept


def height_from_crown(preset, crown_r):
    a, b = preset["height_model"]
    lo, hi = preset.get("height_range_m", (4.0, 25.0))
    return max(lo, min(hi, a * crown_r + b))


def _catmull(pts, sub=4):
    """Smooth polyline through the control points (bent trunks, not kinked tubes)."""
    out = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in range(3)))
    out.append(tuple(pts[-1]))
    return out


def build_custom(spec, seed, bark, leaf, xf=lambda q: q):
    """Hand-shaped tree from photos: spec = {"stems": [{"pts": [[x, y, z] ...], "r": [r0, r1]}], "crowns": [{"c": [x, y, z],
    "r": [rxy, rz], "cards": n}], "card_m": s, "twigs": n per crown}. Coordinates relative to the trunk base (metres);
    xf maps them (local street frame -> world-aligned offsets). Twigs grow from the nearest stem point into each crown."""
    rnd = random.Random(seed)
    parts, stem_pts = [], []
    for st in spec["stems"]:
        path = [xf(p) for p in _catmull(st["pts"])]
        r0, r1 = st["r"]
        sides = 9 if r0 > 0.12 else 6
        parts.append(tube(path, r0, sides, 0, radius_end=r1))
        stem_pts += [(p, r0 + (r1 - r0) * i / max(len(path) - 1, 1)) for i, p in enumerate(path)]
    if spec.get("flare"):                                          # root flare into the planter gravel
        r0 = spec["stems"][0]["r"][0]
        parts.append(tube([xf((0, 0, -0.1)), xf((0, 0, 0.25)), xf((0, 0, 0.7))], r0 * spec["flare"], 9, 0, radius_end=r0 * 0.98))
    cards = {"verts": [], "faces": [], "uvs": [], "material_indices": []}
    for cr in spec["crowns"]:
        c = xf(cr["c"])
        rxy, rz = cr["r"]
        for _ in range(spec.get("twigs", 5)):                      # twigs: stem -> into the crown
            tip = (c[0] + rnd.uniform(-0.8, 0.8) * rxy, c[1] + rnd.uniform(-0.8, 0.8) * rxy, c[2] + rnd.uniform(-0.6, 0.5) * rz)
            src, sr = min(stem_pts, key=lambda q: math.dist(q[0], tip) + (0.0 if q[1] > 0.04 else 3.0))
            if math.dist(src, tip) < 0.4:
                continue
            mid = tuple((src[j] + tip[j]) / 2 + (0.25 if j == 2 else rnd.uniform(-0.2, 0.2)) for j in range(3))
            parts.append(tube([src, mid, tip], min(sr * 0.6, 0.06), 4, 0, radius_end=0.012))
        for _ in range(cr.get("cards", 30)):                       # leaf cards, biased to the outer shell
            d = _norm([rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0.2, 1)])
            f = 0.45 + 0.55 * rnd.random() ** 0.5
            cc = [c[0] + d[0] * rxy * f, c[1] + d[1] * rxy * f, c[2] + d[2] * rz * f]
            s = spec.get("card_m", 1.6) * rnd.uniform(0.75, 1.25)
            nrm = _norm([d[0] + rnd.uniform(-0.5, 0.5), d[1] + rnd.uniform(-0.5, 0.5), d[2] * 0.6 + rnd.uniform(-0.3, 0.3)])
            t = _cross([0.0, 0.0, 1.0], nrm)
            t = _norm(t) if math.sqrt(sum(x * x for x in t)) > 1e-3 else [1.0, 0.0, 0.0]
            b = _norm(_cross(nrm, t))
            base = len(cards["verts"])
            for su, sv in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
                cards["verts"].append(tuple(cc[k] + t[k] * s * su + b[k] * s * sv for k in range(3)))
            cell = rnd.randrange(4)
            u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
            cards["uvs"] += [(u0 + 0.004, v0 + 0.004), (u0 + 0.496, v0 + 0.004), (u0 + 0.496, v0 + 0.496), (u0 + 0.004, v0 + 0.496)]
            cards["faces"].append((base, base + 1, base + 2, base + 3))
            cards["material_indices"].append(1)
    geo = merge(parts + [cards])
    geo["material_slots"] = [bark, leaf]
    return geo
