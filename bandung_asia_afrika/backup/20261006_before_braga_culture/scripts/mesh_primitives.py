"""
mesh_primitives.py — Reusable detailed mesh building blocks (pure Python).

All functions return geometry dicts {verts, faces, uvs, material_indices}
compatible with road_generator.merge_geometries / blender_mesh.

    lathe(profile, segments)          surface of revolution (poles, bases, rings)
    tube(path, radius, sides)         circular tube swept along a 3D polyline
    uv_sphere(center, radius, ...)    spheres (lamp globes)
    spiral(...)                       2D scroll curve for wrought-iron ornaments
    transform(geo, ...)               rotate about Z / translate

Faces point outward. UVs are in metres (U around, V along).
"""

import math

from road_generator import merge_geometries


def _geo(verts, faces, uvs, material):
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": [material] * len(faces)}


def merge(parts):
    out = merge_geometries(parts)
    out["material_indices"] = [i for p in parts for i in p["material_indices"]]
    return out


def lathe(profile, segments=16, material=0, cap_top=True, cx=0.0, cy=0.0):
    """profile: [(radius, z), ...] bottom -> top. Revolved around the Z axis."""
    verts, faces, uvs = [], [], []
    v_acc = [0.0]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        v_acc.append(v_acc[-1] + math.hypot(r1 - r0, z1 - z0))
    ring = segments + 1
    for (r, z), v in zip(profile, v_acc):
        for i in range(ring):
            a = 2 * math.pi * i / segments
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
            uvs.append((2 * math.pi * max(r, 0.02) * i / segments, v))
    for j in range(len(profile) - 1):
        for i in range(segments):
            a, b = j * ring + i, j * ring + i + 1
            faces.append((a, b, b + ring, a + ring))
    if cap_top and profile[-1][0] > 1e-6:
        top = len(verts)
        r, z = profile[-1]
        for i in range(segments):
            a = 2 * math.pi * i / segments
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
            uvs.append((r * math.cos(a), r * math.sin(a)))
        faces.append(tuple(range(top, top + segments)))
    return _geo(verts, faces, uvs, material)


def _frames(path):
    """Parallel-transport frames (normal, binormal) along a polyline."""
    tangents = []
    for i in range(len(path)):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        t = [b[k] - a[k] for k in range(3)]
        n = math.sqrt(sum(c * c for c in t)) or 1.0
        tangents.append([c / n for c in t])
    t0 = tangents[0]
    ref = [0.0, 0.0, 1.0] if abs(t0[2]) < 0.9 else [1.0, 0.0, 0.0]
    n0 = _cross(_cross(t0, ref), t0)
    frames = [(_unit(n0), _unit(_cross(t0, n0)))]
    for t_prev, t in zip(tangents, tangents[1:]):
        n_prev = frames[-1][0]
        # remove the tangent component -> transported normal
        dot = sum(n_prev[k] * t[k] for k in range(3))
        n = _unit([n_prev[k] - dot * t[k] for k in range(3)])
        frames.append((n, _unit(_cross(t, n))))
    return frames


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def tube(path, radius, sides=8, material=0, radius_end=None):
    """Circular tube along a 3D polyline (radius may taper to radius_end)."""
    frames = _frames(path)
    verts, faces, uvs = [], [], []
    ring = sides + 1
    length = 0.0
    n_pts = len(path)
    for i, (p, (n, b)) in enumerate(zip(path, frames)):
        if i:
            length += math.dist(path[i - 1], p)
        r = radius if radius_end is None else radius + (radius_end - radius) * i / max(n_pts - 1, 1)
        for k in range(ring):
            a = 2 * math.pi * k / sides
            c, s = math.cos(a), math.sin(a)
            verts.append(tuple(p[j] + r * (c * n[j] + s * b[j]) for j in range(3)))
            uvs.append((2 * math.pi * radius * k / sides, length))
    for i in range(n_pts - 1):
        for k in range(sides):
            a, bb = i * ring + k, i * ring + k + 1
            faces.append((a, bb, bb + ring, a + ring))       # (around) x (along) -> outward
    return _geo(verts, faces, uvs, material)


def uv_sphere(center, radius, rings=8, segments=12, material=0, squash=1.0):
    cx, cy, cz = center
    verts, faces, uvs = [], [], []
    for j in range(rings + 1):
        phi = math.pi * j / rings
        for i in range(segments + 1):
            th = 2 * math.pi * i / segments
            verts.append((cx + radius * math.sin(phi) * math.cos(th),
                          cy + radius * math.sin(phi) * math.sin(th),
                          cz - radius * squash * math.cos(phi)))
            uvs.append((i / segments * 2 * math.pi * radius, j / rings * math.pi * radius))
    row = segments + 1
    for j in range(rings):
        for i in range(segments):
            a = j * row + i
            faces.append((a, a + 1, a + row + 1, a + row))
    return _geo(verts, faces, uvs, material)


def spiral(turns, r_start, r_end, points=40, start_angle=0.0, direction=1.0):
    """2D Archimedean spiral [(x, y)] around the origin (scroll ornaments)."""
    out = []
    for i in range(points):
        t = i / (points - 1)
        a = start_angle + direction * 2 * math.pi * turns * t
        r = r_start + (r_end - r_start) * t
        out.append((r * math.cos(a), r * math.sin(a)))
    return out


def transform(geo, yaw=0.0, offset=(0.0, 0.0, 0.0)):
    c, s = math.cos(yaw), math.sin(yaw)
    out = dict(geo)
    out["verts"] = [(x * c - y * s + offset[0], x * s + y * c + offset[1], z + offset[2])
                    for x, y, z in geo["verts"]]
    return out
