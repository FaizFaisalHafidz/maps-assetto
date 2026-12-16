"""
spatial.py — Vectorised (numpy) spatial queries shared by terrain and
building generators.
"""

import math

import numpy as np

from road_generator import cumulative_distances


def nearest_on_polyline(px, py, centerline):
    """Project many points onto one polyline.

    px, py     : numpy arrays (any shape) of point coordinates
    centerline : [(x, y, z)] polyline

    Returns dict of arrays (same shape as px):
        d        distance to the polyline
        s        along-distance of the nearest point
        lateral  signed offset (+ = left of the drawing direction)
        z        polyline z interpolated at the nearest point
        beyond   True where the point lies before the start / after the end
    """
    px = np.asarray(px, dtype=np.float64)
    py = np.asarray(py, dtype=np.float64)
    pts = np.asarray(centerline, dtype=np.float64)
    seg_s = cumulative_distances(centerline)
    n_seg = len(pts) - 1

    best_d = np.full(px.shape, np.inf)
    best_s = np.zeros(px.shape)
    best_lat = np.zeros(px.shape)
    best_z = np.zeros(px.shape)
    beyond = np.zeros(px.shape, dtype=bool)
    for i in range(n_seg):
        a, b = pts[i], pts[i + 1]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if seg < 1e-9:
            continue
        dx, dy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        t_raw = (px - a[0]) * dx + (py - a[1]) * dy
        t = np.clip(t_raw, 0.0, seg)
        d = np.hypot(px - (a[0] + dx * t), py - (a[1] + dy * t))
        closer = d < best_d
        best_d = np.where(closer, d, best_d)
        best_s = np.where(closer, seg_s[i] + t, best_s)
        best_lat = np.where(closer, dx * (py - a[1]) - dy * (px - a[0]), best_lat)
        best_z = np.where(closer, a[2] + (b[2] - a[2]) * t / seg, best_z)
        past = (t_raw < 0) if i == 0 else np.zeros(px.shape, dtype=bool)
        if i == n_seg - 1:
            past = past | (t_raw > seg)
        beyond = np.where(closer, past, beyond)
    return {"d": best_d, "s": best_s, "lateral": best_lat, "z": best_z, "beyond": beyond}


def walk_width_at(info, s):
    """Sidewalk width on one side at along-distance s (scalar or array).
    info: one side of a road layout (sidewalk_generator.paved_layout)."""
    s = np.asarray(s, dtype=np.float64)
    width = np.full(s.shape, float(info.get("default_walk", 0.0)))
    for s0, s1, w in info.get("walk_segments", []):
        width = np.where((s >= s0) & (s <= s1), w, width)
    return width


def paved_edge_at(info, s):
    """Distance from the centerline to the outer edge of curb + sidewalk at s.
    Old-style layouts (only "paved_edge") are supported unchanged."""
    if "default_walk" not in info:
        return np.full(np.shape(s), float(info["paved_edge"]))
    width = walk_width_at(info, s)
    return np.where(width > 0, info["road_edge"] + info["curb_width"] + width, info["road_edge"])


def sidewalk_height_at(info, s):
    if "default_walk" not in info:
        return np.full(np.shape(s), float(info["sidewalk_height"]))
    return np.where(walk_width_at(info, s) > 0, info["curb_height"], 0.0)


def sample_regular_grid(X, Y, Z, px, py):
    """Bilinear sample of a regular grid (from np.meshgrid) at points px, py.
    Points outside the grid are clamped to its edge."""
    x0, dx = X[0, 0], X[0, 1] - X[0, 0]
    y0, dy = Y[0, 0], Y[1, 0] - Y[0, 0]
    ny, nx = Z.shape
    c = np.clip((np.asarray(px) - x0) / dx, 0, nx - 1.000001)
    r = np.clip((np.asarray(py) - y0) / dy, 0, ny - 1.000001)
    c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
    fc, fr = c - c0, r - r0
    top = Z[r0, c0] * (1 - fc) + Z[r0, c0 + 1] * fc
    bottom = Z[r0 + 1, c0] * (1 - fc) + Z[r0 + 1, c0 + 1] * fc
    return top * (1 - fr) + bottom * fr


def densify_ring(ring, step_m):
    """Insert points along a closed ring [(x, y)] (first != last) so that no
    edge is longer than step_m. Used for distance tests, not for geometry."""
    out = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step_m)))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out
