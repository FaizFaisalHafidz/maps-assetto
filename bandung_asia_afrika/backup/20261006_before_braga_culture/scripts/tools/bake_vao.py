"""
bake_vao.py: bake per-vertex ambient occlusion for a track KN5 into a CSP VAO patch (<kn5 name>.vao-patch).

CSP loads <track>/<kn5 name>.vao-patch automatically (same as the 'perum' komplek map). Format (legacy 'Patch.data',
checked against content/tracks/perum/perum.vao-patch on 2026-10-06):
    zip with one entry 'Patch.data' = records, one per KN5 mesh node:
        int32 name_len, name bytes, int32 1, float32 x3 (mesh vertex 0 shifted by +-d on each axis),
        int32 vertex_count, float16 x vertex_count (AO: 1 = open sky, 0 = fully occluded)
The float3 is not documented; in perum it is always vertex 0 + d * (+-1, +-1, +-1) with d 0.1..0.7, so we write the same.

Rays: cosine-weighted hemisphere around the vertex normal, occluders = every visible mesh of the given KN5s
(pass both bandung KN5s so buildings of one shade the roads of the other). Distance falloff, so far geometry darkens less.

Run in Blender (needs mathutils), no scene needed:
    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/bake_vao.py -- OUT.vao-patch TARGET.kn5 [OCCLUDER.kn5 ...]
        [--rays 24] [--dist 6]
Ext config (optional) to tune it in game:  [VAO] OPACITY=1.0  MULTIPLIER=1.0
"""
import math
import os
import random
import struct
import sys
import zipfile

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kn5_io  # noqa: E402

SKIP = ("1WALL", "AC_", "XC_", "WALL_INVISIBLE")


def mesh_nodes(kn5):
    """[(node, world 4x4)] for every mesh node (KN5 matrices are row-major, translation in the last row)."""
    out = []

    def walk(nd, M):
        if nd["class"] == 1:
            M = np.array(nd["matrix"], dtype=float).reshape(4, 4) @ M
        elif nd["class"] == 2:
            out.append((nd, M))
        for c in nd["children"]:
            walk(c, M)
    walk(kn5["root"], np.eye(4))
    return out


def world(nd, M):
    a = np.asarray(nd["verts"], dtype=float)
    p = np.c_[a[:, :3], np.ones(len(a))] @ M
    n = a[:, 3:6] @ M[:3, :3]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return p[:, :3], n


def hemisphere(n_rays, seed=7):
    rnd = random.Random(seed)
    dirs = []
    for k in range(n_rays):                                   # stratified cosine-weighted samples (z = up)
        u = (k + rnd.random()) / n_rays
        phi = 2 * math.pi * ((k * 0.618034 + rnd.random() * 0.1) % 1.0)
        r = math.sqrt(u)
        dirs.append((r * math.cos(phi), r * math.sin(phi), math.sqrt(max(0.0, 1 - u))))
    return np.array(dirs)


def basis(n):
    t = np.array([0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    a = np.cross(t, n)
    a /= np.linalg.norm(a)
    return a, np.cross(n, a)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    rays = int(args[args.index("--rays") + 1]) if "--rays" in args else 24
    dist = float(args[args.index("--dist") + 1]) if "--dist" in args else 6.0
    files = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or not args[i - 1].startswith("--"))]
    out_path, target, occ_files = files[0], files[1], files[1:]
    kn5s = {f: kn5_io.read_kn5(f) for f in dict.fromkeys(occ_files)}
    verts, polys = [], []
    for f, k in kn5s.items():
        for nd, M in mesh_nodes(k):
            if not nd.get("visible", True) or nd["name"].startswith(SKIP) or "verts" not in nd:
                continue
            p, _ = world(nd, M)
            base = len(verts)
            verts += [tuple(v) for v in p]
            idx = nd["indices"]
            polys += [(base + idx[i], base + idx[i + 1], base + idx[i + 2]) for i in range(0, len(idx) - 2, 3)]
    print(f"VAO occluders: {len(polys)} triangles from {len(kn5s)} kn5", flush=True)
    bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
    H = hemisphere(rays)
    rnd = random.Random(1)
    parts = []
    total = 0
    cache = {}
    for nd, M in mesh_nodes(kn5s[target]):
        if "verts" not in nd:
            continue
        name = nd["name"].encode("utf-8")
        nv = len(nd["verts"])
        if nd["name"].startswith(SKIP) or not nd.get("visible", True) or nv == 0:
            ao = np.ones(nv)
        else:
            p, n = world(nd, M)
            ao = np.empty(nv)
            for i in range(nv):
                key = (round(p[i, 0], 2), round(p[i, 1], 2), round(p[i, 2], 2), round(n[i, 0], 1), round(n[i, 1], 1), round(n[i, 2], 1))
                v = cache.get(key)
                if v is None:
                    a, b = basis(n[i])
                    o = Vector(p[i] + n[i] * 0.03)
                    occ = 0.0
                    for hx, hy, hz in H:
                        d = Vector(a * hx + b * hy + n[i] * hz)
                        hit = bvh.ray_cast(o, d, dist)
                        if hit[0] is not None:
                            occ += 1.0 - (hit[3] / dist) ** 2
                    v = cache[key] = 1.0 - occ / rays
                ao[i] = v
            total += nv
        v0 = nd["verts"][0][:3] if nv else (0.0, 0.0, 0.0)
        d = rnd.uniform(0.1, 0.5)
        f3 = [v0[j] + d * rnd.choice((-1, 1)) for j in range(3)]
        parts.append(struct.pack("<i", len(name)) + name + struct.pack("<i3fi", 1, *f3, nv) + ao.astype("<f2").tobytes())
        if len(parts) % 200 == 0:
            print(f"VAO {len(parts)} meshes, {total} vertices", flush=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Patch.data", b"".join(parts))
    print(f"VAO written {out_path}: {len(parts)} meshes, {total} vertices baked, {len(cache)} unique samples", flush=True)


if __name__ == "__main__":
    main()
