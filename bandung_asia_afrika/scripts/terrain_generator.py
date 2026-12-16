"""
terrain_generator.py — Road elevation profile + terrain mesh from a DEM.

Pure Python + numpy (no bpy); the object is created via
blender_mesh.create_mesh_object().

1. road_elevation_profile(): sample the (ground-filtered) DEM along a road
   centerline and smooth it along the road (Gaussian). Roads do not follow
   every DEM pixel; this keeps realistic, drivable grades.
2. build_terrain_geometry(): regular grid over the terrain AOI, Z from DEM.
3. conform_to_roads(): near roads the DEM is replaced so the terrain never
   pokes through asphalt or sidewalks:
       inside the carriageway   -> road surface - under_road_depth (hidden)
       under curb + sidewalk     -> sidewalk top - 5 cm (hidden)
       blend band outside        -> smooth transition to the DEM
       past the road ends        -> blends from road level to the DEM
"""

import math

import numpy as np

from road_generator import cumulative_distances
from spatial import nearest_on_polyline, paved_edge_at, sidewalk_height_at

SIDEWALK_CLEARANCE_M = 0.05


# =============================================================================
# Road elevation
# =============================================================================
def road_elevation_profile(points, georef, dem, sigma_m):
    """Return z (relative to the project origin elevation) for each point."""
    lats, lons = [], []
    for x, y, _ in points:
        lat, lon, _ = georef.to_wgs84(x, y)
        lats.append(lat)
        lons.append(lon)
    raw = dem.sample(np.array(lats), np.array(lons)) - georef.origin_ele

    if sigma_m <= 0:
        return raw.tolist()
    s = np.array(cumulative_distances(points))
    smoothed = np.empty_like(raw)
    for i, si in enumerate(s):
        w = np.exp(-0.5 * ((s - si) / sigma_m) ** 2)
        smoothed[i] = np.sum(w * raw) / np.sum(w)
    return smoothed.tolist()


def grade_stats(points):
    """(max |grade| %, mean |grade| %) along a centerline with z."""
    grades = []
    for a, b in zip(points, points[1:]):
        run = math.hypot(b[0] - a[0], b[1] - a[1])
        if run > 1e-6:
            grades.append(abs(b[2] - a[2]) / run * 100.0)
    return (max(grades), sum(grades) / len(grades)) if grades else (0.0, 0.0)


# =============================================================================
# Terrain grid
# =============================================================================
def aoi_local_rect(georef, aoi_swne):
    s, w, n, e = aoi_swne
    corners = [georef.to_local(lat, lon) for lat, lon in ((s, w), (s, e), (n, w), (n, e))]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    # Inner rectangle so the grid never leaves the AOI (and the DEM crop)
    return (sorted(xs)[1], sorted(ys)[1], sorted(xs)[2], sorted(ys)[2])


def build_terrain_grid(georef, dem, rect, cell_m):
    """Regular grid. Returns (X, Y, Z_dem) as 2D numpy arrays (rows = Y)."""
    x0, y0, x1, y1 = rect
    nx = int(math.floor((x1 - x0) / cell_m)) + 1
    ny = int(math.floor((y1 - y0) / cell_m)) + 1
    xs = x0 + np.arange(nx) * cell_m
    ys = y0 + np.arange(ny) * cell_m
    X, Y = np.meshgrid(xs, ys)
    lat = np.empty_like(X)
    lon = np.empty_like(X)
    for idx in np.ndindex(X.shape):
        lat[idx], lon[idx], _ = georef.to_wgs84(X[idx], Y[idx])
    Z = dem.sample(lat, lon) - georef.origin_ele
    return X, Y, Z


def _smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _road_influence(X, Y, centerline, layout, blend_m, depth_m, margin_m=0.0):
    """Per-vertex (target_z, weight) for one road. weight 1 = fully replaced."""
    near = nearest_on_polyline(X, Y, centerline)
    best_d, best_s, best_lat = near["d"], near["s"], near["lateral"]
    best_z, beyond = near["z"], near["beyond"]

    target = np.zeros(X.shape)
    weight = np.zeros(X.shape)
    for side, sign in (("L", 1.0), ("R", -1.0)):
        info = layout[side]
        on_side = (best_lat * sign) >= 0
        in_gap = np.zeros(X.shape, dtype=bool)
        for g0, g1 in info["gaps"]:
            in_gap |= (best_s >= g0) & (best_s <= g1)
        paved_edge = np.where(in_gap, info["road_edge"], paved_edge_at(info, best_s))
        walk_h = np.where(in_gap, 0.0, sidewalk_height_at(info, best_s))
        d = np.abs(best_lat)

        z_road = best_z - depth_m
        z_walk = best_z + walk_h - SIDEWALK_CLEARANCE_M
        # margin: a grid cell never spans a narrow road; it stays under the sidewalk band (no ditch
        # behind the sidewalk) and is 1 m at most where a side has no sidewalk
        reach = np.minimum(margin_m, np.maximum(paved_edge - info["road_edge"], 1.0))
        in_road = d <= info["road_edge"] + reach
        in_walk = ~in_road & (d <= paved_edge)
        in_blend = ~in_road & ~in_walk & (d <= paved_edge + blend_m)

        # under the carriageway: depth_m below; in the margin band (under the sidewalk / 1 m verge):
        # just under road level, so no cell pierces the road and no deep ditch shows behind the sidewalk
        side_target = np.where(d <= info["road_edge"], z_road, np.where(in_road, best_z - 0.03, z_walk))
        side_weight = np.where(in_road | in_walk, 1.0, 0.0)
        side_weight = np.where(in_blend, 1.0 - _smoothstep((d - paved_edge) / blend_m), side_weight)

        mask = on_side & ~beyond
        target = np.where(mask, side_target, target)
        weight = np.where(mask, side_weight, weight)

    # Past the road ends: blend from road level, no hole (the real road continues)
    end_target = best_z - SIDEWALK_CLEARANCE_M
    end_weight = 1.0 - _smoothstep(best_d / blend_m)
    target = np.where(beyond, end_target, target)
    weight = np.where(beyond, end_weight, weight)
    return target, weight


def conform_to_roads(X, Y, Z_dem, roads, blend_m, depth_m, margin_m=0.0):
    """roads: [(centerline_with_z, layout)]. Returns new Z array."""
    best_w = np.zeros(Z_dem.shape)
    best_t = Z_dem.copy()
    for centerline, layout in roads:
        t, w = _road_influence(X, Y, centerline, layout, blend_m, depth_m, margin_m)
        # Stronger influence wins; on ties (two roads both fully covering a
        # vertex) the lower target wins so neither surface is pierced.
        take = (w > best_w + 1e-9) | ((np.abs(w - best_w) <= 1e-9) & (w > 0) & (t < best_t))
        best_w = np.where(take, w, best_w)
        best_t = np.where(take, t, best_t)
    return best_w * best_t + (1.0 - best_w) * Z_dem


def grid_to_geometry(X, Y, Z, uv_tile_m=1.0):
    ny, nx = X.shape
    verts = [(float(X[r, c]), float(Y[r, c]), float(Z[r, c])) for r in range(ny) for c in range(nx)]
    uvs = [(v[0] / uv_tile_m, v[1] / uv_tile_m) for v in verts]
    faces = []
    for r in range(ny - 1):
        for c in range(nx - 1):
            i = r * nx + c
            faces.append((i, i + 1, i + nx + 1, i + nx))   # CCW from above -> +Z normals
    return {"verts": verts, "faces": faces, "uvs": uvs}
