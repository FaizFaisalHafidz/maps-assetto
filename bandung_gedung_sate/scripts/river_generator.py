"""
river_generator.py — Open river channels (data/hydro/*.json) cut into the terrain.

The terrain is a 5 m heightfield, too coarse for an ~11 m wide channel, so instead
of lowering vertices:
  1. terrain cells touching the river polygon are removed from the terrain mesh,
  2. a bank fill mesh covers those cells again with a hole exactly at the polygon
     (bmesh scanfill of the cell outline + the polygon as inner loop),
  3. concrete channel walls with a parapet run along the polygon, then a bed, a
     water surface and a simple metal fence on top of the parapet.
Geometry dicts as elsewhere (verts / faces / uvs / material_indices).
"""

import math

import bmesh
import bpy

from facade_generator import _clip
from mesh_primitives import merge, tube

WALL, BED, WATER, FENCE = range(4)


def _inside(poly, x, y):
    inside = False
    for i in range(len(poly)):
        (xa, ya), (xb, yb) = poly[i], poly[i - 1]
        if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
            inside = not inside
    return inside


def _ccw(ring):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
    return ring if area > 0 else ring[::-1]


def prepare_ring(ring, max_y):
    ring = _ccw(ring)
    clipped = _clip(ring, (0.0, max_y), (0.0, 1.0), 0.0, True) if max_y is not None else ring
    return _ccw(clipped or ring)


def cut_terrain(terrain_obj, grid, ring, sample_z):
    """Remove terrain cells touching ring; return the bank fill geometry (hole at ring)."""
    X, Y, Z = grid
    ny, nx = X.shape
    x0, y0 = X[0, 0], Y[0, 0]
    cx, cy = X[0, 1] - X[0, 0], Y[1, 0] - Y[0, 0]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    cells = set()
    for j in range(max(0, int((min(ys) - y0) // cy) - 1), min(ny - 1, int((max(ys) - y0) // cy) + 2)):
        for i in range(max(0, int((min(xs) - x0) // cx) - 1), min(nx - 1, int((max(xs) - x0) // cx) + 2)):
            pts = [(X[j, i] + cx * a, Y[j, i] + cy * b) for a in (0, 0.25, 0.5, 0.75, 1) for b in (0, 0.25, 0.5, 0.75, 1)]
            if any(_inside(ring, x, y) for x, y in pts) or any(
                    X[j, i] <= px <= X[j, i] + cx and Y[j, i] <= py <= Y[j, i] + cy for px, py in ring):
                cells.add((i, j))
    # delete terrain faces whose centre lies in a removed cell
    me = terrain_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    dead = []
    for f in bm.faces:
        c = f.calc_center_median()
        if (int((c.x - x0) // cx), int((c.y - y0) // cy)) in cells:
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    # outline of the removed cells (grid edges used by exactly one removed cell)
    count = {}
    for (i, j) in cells:
        for e in (((i, j), (i + 1, j)), ((i + 1, j), (i + 1, j + 1)), ((i + 1, j + 1), (i, j + 1)), ((i, j + 1), (i, j))):
            k = tuple(sorted(e))
            count[k] = count.get(k, 0) + 1
    outline = [k for k, n in count.items() if n == 1]
    bm = bmesh.new()
    gv = {}

    def grid_vert(i, j):
        if (i, j) not in gv:
            gv[(i, j)] = bm.verts.new((float(X[j, i]), float(Y[j, i]), float(Z[j, i])))
        return gv[(i, j)]

    edges = [bm.edges.new((grid_vert(*a), grid_vert(*b))) for a, b in outline]
    rv = [bm.verts.new((x, y, sample_z(x, y))) for x, y in ring]
    edges += [bm.edges.new((rv[k], rv[(k + 1) % len(rv)])) for k in range(len(rv))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges, normal=(0.0, 0.0, 1.0))
    # drop triangles that ended up inside the river polygon (scanfill may fill the hole)
    for f in [f for f in bm.faces if _inside(ring, *tuple(f.calc_center_median())[:2])]:
        bm.faces.remove(f)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    verts = [tuple(v.co) for v in bm.verts]
    idx = {v: k for k, v in enumerate(bm.verts)}
    faces = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    return {"verts": verts, "faces": faces, "uvs": [(v[0], v[1]) for v in verts], "material_indices": [0] * len(faces)}, len(cells)


def channel_geometry(ring, sample_z, cfg):
    """Walls + parapet (WALL), bed (BED), water (WATER), fence (FENCE)."""
    n = len(ring)
    t, par = cfg["wall_thickness_m"], cfg["parapet_m"]
    verts, faces, uvs, mats = [], [], [], []

    def quad(a, b, c, d, m, uv=None):
        base = len(verts)
        verts.extend([a, b, c, d])
        uvs.extend(uv or [(0, 0), (1, 0), (1, 1), (0, 1)])
        faces.append((base, base + 1, base + 2, base + 3))
        mats.append(m)

    gz = [sample_z(*p) for p in ring]
    zb = min(gz) - cfg["bed_below_ground_m"]
    zw = min(gz) - cfg["water_below_ground_m"]
    fence = []
    for k in range(n):
        a, b = ring[k], ring[(k + 1) % n]
        L = math.dist(a, b)
        if L < 1e-3:
            continue
        dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        ox, oy = dy * t, -dx * t                              # outward (CCW ring -> right side)
        za, zbb = gz[k] + par, gz[(k + 1) % n] + par
        uv_in = [(0, zb), (L, zb), (L, zbb), (0, za)]
        # inner face (faces the river), outer face (above ground), top cap
        quad((a[0], a[1], zb), (a[0], a[1], za), (b[0], b[1], zbb), (b[0], b[1], zb), WALL, uv_in)
        quad((a[0] + ox, a[1] + oy, gz[k] - 0.3), (b[0] + ox, b[1] + oy, gz[(k + 1) % n] - 0.3),
             (b[0] + ox, b[1] + oy, zbb), (a[0] + ox, a[1] + oy, za), WALL)
        quad((a[0], a[1], za), (a[0] + ox, a[1] + oy, za), (b[0] + ox, b[1] + oy, zbb), (b[0], b[1], zbb), WALL)
        # fence posts every ~2.5 m and a top rail
        steps = max(1, int(L // 2.5))
        for s in range(steps + 1):
            f = s / steps
            px, py = a[0] + (b[0] - a[0]) * f + ox / 2, a[1] + (b[1] - a[1]) * f + oy / 2
            pz = za + (zbb - za) * f
            fence.append(tube([(px, py, pz), (px, py, pz + cfg["fence_m"])], 0.03, 5, FENCE))
        fence.append(tube([(a[0] + ox / 2, a[1] + oy / 2, za + cfg["fence_m"]),
                           (b[0] + ox / 2, b[1] + oy / 2, zbb + cfg["fence_m"])], 0.025, 5, FENCE))
        fence.append(tube([(a[0] + ox / 2, a[1] + oy / 2, za + cfg["fence_m"] * 0.5),
                           (b[0] + ox / 2, b[1] + oy / 2, zbb + cfg["fence_m"] * 0.5)], 0.015, 4, FENCE))
    walls = {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats}
    bed = {"verts": [(x, y, zb) for x, y in ring], "faces": [tuple(range(n))],
           "uvs": [(x, y) for x, y in ring], "material_indices": [BED]}
    water = {"verts": [(x, y, zw) for x, y in ring], "faces": [tuple(range(n))],
             "uvs": [(x, y) for x, y in ring], "material_indices": [WATER]}
    return walls, bed, water, merge(fence) if fence else None
