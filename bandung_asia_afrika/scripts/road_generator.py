"""
road_generator.py — Polyline helpers + cross-section extrusion + road mesh.

Layers:
    1. polyline helpers and extrude_profile()  — pure Python math
    2. build_road_geometry()                   — road surface (lane columns)
    3. create_road_object()                    — via blender_mesh (Blender only)

extrude_profile() sweeps a 2D cross-section (lateral offset, height) along a
centerline. Roads, curbs and sidewalks all use it, so they share exactly the
same frames and line up without gaps.

Conventions:
    - offset > 0 is LEFT of the drawing direction, offset < 0 is RIGHT
    - profile points must be ordered by increasing offset (right -> left);
      with that order every face normal points up / away from the road
    - constant width through bends via mitred joins (clamped)

Not handled yet: intersections, camber, very sharp corners where the inner
edge folds over itself.
"""

import math

# Clamp for mitre scaling. 1/cos(theta/2) grows without bound at hairpins;
# 3.0 allows joins up to ~141 deg before the corner is clipped.
MAX_MITER_SCALE = 3.0


# =============================================================================
# Polyline helpers
# =============================================================================
def _norm(v):
    length = math.hypot(v[0], v[1])
    return (v[0] / length, v[1] / length) if length > 1e-12 else (0.0, 0.0)


def _left_normal(d):
    """Left-hand perpendicular of a 2D direction (rotate +90 deg)."""
    return (-d[1], d[0])


def _dist2d(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def cumulative_distances(points):
    """Horizontal distance along the polyline at every point."""
    out = [0.0]
    for a, b in zip(points, points[1:]):
        out.append(out[-1] + _dist2d(a, b))
    return out


def resample_polyline(points, max_segment_m):
    """Insert points on straight lines so no segment exceeds max_segment_m.

    Purely linear — never changes the road shape. max_segment_m <= 0 disables it.
    """
    if max_segment_m is None or max_segment_m <= 0:
        return list(points)
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        # 1 cm tolerance: a "100 m" segment measured as 100.0001 m (coordinate
        # rounding) must give 20 steps of 5 m, not 21
        steps = max(1, math.ceil((_dist2d(a, b) - 0.01) / max_segment_m))
        for i in range(1, steps + 1):
            t = i / steps
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(3)))
    return out


def point_at_distance(points, dists, s):
    """Interpolated (x, y, z) at along-distance s (clamped to the polyline)."""
    s = min(max(s, 0.0), dists[-1])
    for i in range(1, len(points)):
        if dists[i] >= s:
            seg = dists[i] - dists[i - 1]
            t = 0.0 if seg <= 0 else (s - dists[i - 1]) / seg
            a, b = points[i - 1], points[i]
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
    return tuple(points[-1])


def slice_polyline(points, s0, s1):
    """Sub-polyline between along-distances s0 < s1 (interpolated ends)."""
    dists = cumulative_distances(points)
    inner = [p for p, d in zip(points, dists) if s0 + 1e-6 < d < s1 - 1e-6]
    return [point_at_distance(points, dists, s0)] + inner + [point_at_distance(points, dists, s1)]


def project_onto_polyline(points, xy):
    """Nearest point on the polyline to xy: returns (along_distance, signed
    lateral offset (+ left), segment unit direction)."""
    dists = cumulative_distances(points)
    best = None
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        seg = _dist2d(a, b)
        if seg <= 1e-9:
            continue
        d = ((b[0] - a[0]) / seg, (b[1] - a[1]) / seg)
        t = ((xy[0] - a[0]) * d[0] + (xy[1] - a[1]) * d[1])
        t = min(max(t, 0.0), seg)
        px, py = a[0] + d[0] * t, a[1] + d[1] * t
        dist = math.hypot(xy[0] - px, xy[1] - py)
        if best is None or dist < best[0]:
            lateral = d[0] * (xy[1] - a[1]) - d[1] * (xy[0] - a[0])  # cross > 0 = left
            best = (dist, dists[i] + t, lateral, d)
    return best[1], best[2], best[3]


def interpolate_profile(control_points, s):
    """Piecewise-linear value at s from [[s, value], ...] (constant outside)."""
    if not control_points:
        return 0.0
    if s <= control_points[0][0]:
        return control_points[0][1]
    for (s0, v0), (s1, v1) in zip(control_points, control_points[1:]):
        if s <= s1:
            return v0 if s1 <= s0 else v0 + (v1 - v0) * (s - s0) / (s1 - s0)
    return control_points[-1][1]


def offset_polyline(points, control_points):
    """Shift a centerline sideways (+ = left) by a profile [[s, offset_m], ...]
    evaluated along the ORIGINAL line. Mitred like the road edges, so a
    constant offset keeps exactly the same distance through bends."""
    if not control_points:
        return list(points)
    dists = cumulative_distances(points)
    out = []
    for p, d, (normal, scale, _) in zip(points, dists, point_frames(points)):
        off = interpolate_profile(control_points, d) * scale
        out.append((p[0] + normal[0] * off, p[1] + normal[1] * off, p[2]))
    return out


def point_frames(points):
    """For each point return (left_normal, miter_scale, tangent)."""
    count = len(points)
    frames = []
    for i in range(count):
        d_prev = _norm((points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])) if i > 0 else None
        d_next = _norm((points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])) if i < count - 1 else None

        if d_prev is None:
            frames.append((_left_normal(d_next), 1.0, d_next))
            continue
        if d_next is None:
            frames.append((_left_normal(d_prev), 1.0, d_prev))
            continue

        tangent = _norm((d_prev[0] + d_next[0], d_prev[1] + d_next[1]))
        if tangent == (0.0, 0.0):  # road doubles back on itself
            tangent = d_prev
        normal = _left_normal(tangent)
        n_prev = _left_normal(d_prev)
        cos_half = normal[0] * n_prev[0] + normal[1] * n_prev[1]
        scale = min(1.0 / max(cos_half, 1e-6), MAX_MITER_SCALE)
        frames.append((normal, scale, tangent))
    return frames


# =============================================================================
# Geometry
# =============================================================================
def extrude_profile(points, profile, uv_tile_m=1.0, cap_start=False, cap_end=False):
    """Sweep a cross-section along a centerline.

    points  : [(x, y, z)] centerline (z = road surface height at that point)
    profile : [(offset, dz)] ordered by increasing offset; dz is added to z
    caps    : close the profile at the ends with one polygon (for strips that
              stop in the middle of a road, e.g. sidewalks at a junction)

    Returns dict(verts, faces, uvs, rows, columns).
    """
    if len(points) < 2 or len(profile) < 2:
        raise ValueError("extrude_profile needs >= 2 points and >= 2 profile entries")
    frames = point_frames(points)
    columns = len(profile)

    # U runs along the profile surface (metres), V along the road (metres)
    u_along_profile = [0.0]
    for (o0, z0), (o1, z1) in zip(profile, profile[1:]):
        u_along_profile.append(u_along_profile[-1] + math.hypot(o1 - o0, z1 - z0))

    verts, uvs = [], []
    v_dist = 0.0
    for i, (p, (normal, scale, _)) in enumerate(zip(points, frames)):
        if i > 0:
            q = points[i - 1]
            v_dist += math.hypot(_dist2d(q, p), p[2] - q[2])
        for (off, dz), u in zip(profile, u_along_profile):
            verts.append((p[0] + normal[0] * off * scale,
                          p[1] + normal[1] * off * scale,
                          p[2] + dz))
            uvs.append((u / uv_tile_m, v_dist / uv_tile_m))

    faces = []
    for i in range(len(points) - 1):
        row, nxt = i * columns, (i + 1) * columns
        for j in range(columns - 1):
            faces.append((row + j, nxt + j, nxt + j + 1, row + j + 1))

    # End caps: the profile is open, so close it with its bottom edge.
    # Start cap faces backwards (-tangent), end cap forwards (+tangent).
    if cap_start and columns >= 3:
        faces.append(tuple(range(columns)))
    if cap_end and columns >= 3:
        last = (len(points) - 1) * columns
        faces.append(tuple(reversed(range(last, last + columns))))

    return {"verts": verts, "faces": faces, "uvs": uvs, "rows": len(points), "columns": columns}


def merge_geometries(parts):
    """Concatenate several extrude_profile() results into one mesh."""
    verts, faces, uvs = [], [], []
    for part in parts:
        base = len(verts)
        verts += part["verts"]
        uvs += part["uvs"]
        faces += [tuple(i + base for i in f) for f in part["faces"]]
    return {"verts": verts, "faces": faces, "uvs": uvs}


def build_road_geometry(points, width_m, lane_count=1, uv_tile_m=1.0, max_segment_m=0.0):
    """Road surface: flat cross-section with one vertex column per lane boundary.

    Returns extrude_profile() dict plus: centerline, length_2d, length_3d.
    """
    if len(points) < 2:
        raise ValueError("A road needs at least 2 centerline points")
    if width_m <= 0:
        raise ValueError(f"Road width must be > 0 (got {width_m})")
    lane_count = max(1, int(lane_count))

    pts = resample_polyline(points, max_segment_m)
    half = width_m / 2.0
    profile = [(-half + width_m * j / lane_count, 0.0) for j in range(lane_count + 1)]
    geo = extrude_profile(pts, profile, uv_tile_m)

    length_2d = cumulative_distances(pts)[-1]
    length_3d = sum(math.hypot(_dist2d(a, b), b[2] - a[2]) for a, b in zip(pts, pts[1:]))
    geo.update(centerline=pts, length_2d=length_2d, length_3d=length_3d)
    return geo


# =============================================================================
# Blender
# =============================================================================
def create_road_object(road, geometry, collection, material=None):
    """Road surface object with full traceability metadata."""
    from blender_mesh import create_mesh_object   # Blender only
    first, last = road.points_wgs84[0], road.points_wgs84[-1]
    props = {
        "bam_type": "road",
        "road_id": road.road_id,
        "road_name": road.name,
        "width_m": road.width_m,
        "lane_count": road.lane_count,
        "length_2d_m": round(geometry["length_2d"], 3),
        "length_3d_m": round(geometry["length_3d"], 3),
        "start_wgs84": f"{first[0]:.8f}, {first[1]:.8f}",
        "end_wgs84": f"{last[0]:.8f}, {last[1]:.8f}",
        **road.metadata,
    }
    return create_mesh_object(f"ROAD_{road.road_id}", geometry, collection, material, props)
