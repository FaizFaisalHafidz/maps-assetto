"""
building_generator.py — Basic building volumes from footprints.

Phase 3 scope ("basic buildings"):
    - straight extrusion of the real footprint (holes / courtyards supported)
    - flat roof (roof shapes come later, OSM has almost no roof:shape here)
    - base on the final terrain surface (lowest footprint point) and walls
      continue foundation_depth below it, so nothing floats on slopes
    - detail tier per building from distance to the nearest built road edge:
      HIGH / MEDIUM / LOW (used by later phases for facades and LOD)
    - conflict check: footprints reaching into a sidewalk or carriageway
      are REPORTED, not modified (either the OSM footprint, the road
      centerline or the sidewalk width is wrong -> needs a reference),
      unless building_overrides.json sets align_to_sidewalk for that
      building: then it is pushed straight back (align_to_sidewalks)

Geometry is pure Python; roofs with holes need mathutils (Blender).
"""

import math

import numpy as np

from road_generator import project_onto_polyline
from spatial import densify_ring, nearest_on_polyline, paved_edge_at, sample_regular_grid

DENSIFY_STEP_M = 2.0


# =============================================================================
# Geometry
# =============================================================================
def _roof_faces(outer, holes, base_index):
    """Faces for the roof (vertices: outer ring then each hole, in order)."""
    if not holes:
        return [tuple(range(base_index, base_index + len(outer)))]   # one n-gon
    from mathutils.geometry import tessellate_polygon            # Blender only
    rings = [outer] + holes
    tris = tessellate_polygon([[(x, y, 0.0) for x, y in r] for r in rings])
    # tessellate_polygon indexes the concatenated rings; keep CCW (+Z) winding
    faces = []
    flat = [p for r in rings for p in r]
    for a, b, c in tris:
        (x1, y1), (x2, y2), (x3, y3) = flat[a], flat[b], flat[c]
        ccw = (x2 - x1) * (y3 - y1) - (y2 - y1) * (x3 - x1) > 0
        faces.append(tuple(base_index + i for i in ((a, b, c) if ccw else (a, c, b))))
    return faces


def building_geometry(outer, holes, z_bottom, z_top, uv_tile_m=1.0):
    """Walls (one quad per footprint edge, outward normals) + flat roof.

    outer must be counter-clockwise, holes clockwise (building_data does this).
    Wall UVs: U = metres along the wall, V = metres of height.
    Roof UVs: world X/Y in metres.
    """
    verts, faces, uvs = [], [], []
    for ring in [outer] + holes:
        u = 0.0
        for i, a in enumerate(ring):
            b = ring[(i + 1) % len(ring)]
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            base = len(verts)
            verts += [(a[0], a[1], z_bottom), (b[0], b[1], z_bottom),
                      (b[0], b[1], z_top), (a[0], a[1], z_top)]
            uvs += [(u / uv_tile_m, 0.0), ((u + length) / uv_tile_m, 0.0),
                    ((u + length) / uv_tile_m, (z_top - z_bottom) / uv_tile_m),
                    (u / uv_tile_m, (z_top - z_bottom) / uv_tile_m)]
            faces.append((base, base + 1, base + 2, base + 3))
            u += length

    wall_faces = len(faces)
    roof_base = len(verts)
    for ring in [outer] + holes:
        for x, y in ring:
            verts.append((x, y, z_top))
            uvs.append((x / uv_tile_m, y / uv_tile_m))
    faces += _roof_faces(outer, holes, roof_base)
    # material slot 0 = walls, 1 = roof
    indices = [0] * wall_faces + [1] * (len(faces) - wall_faces)
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": indices}


# =============================================================================
# Placement and road relations
# =============================================================================
def _sample_points(buildings):
    """Densified outer-ring points of all buildings + owning building index."""
    xs, ys, owner = [], [], []
    for i, b in enumerate(buildings):
        for x, y in densify_ring(b.outer, DENSIFY_STEP_M):
            xs.append(x)
            ys.append(y)
            owner.append(i)
    return np.array(xs), np.array(ys), np.array(owner)


def ground_heights(buildings, terrain_grid=None, fallback_z=0.0):
    """Terrain height under each footprint outline: the LOWEST point for
    normal buildings (walls reach the ground everywhere), the HIGHEST point
    for raised structures with min_height (bridges: clearance is measured
    from the highest surface beneath, not from terrain pushed under a road)."""
    if terrain_grid is None:
        return [fallback_z] * len(buildings)
    X, Y, Z = terrain_grid
    xs, ys, owner = _sample_points(buildings)
    z = sample_regular_grid(X, Y, Z, xs, ys)
    lowest = np.full(len(buildings), np.inf)
    highest = np.full(len(buildings), -np.inf)
    np.minimum.at(lowest, owner, z)
    np.maximum.at(highest, owner, z)
    return [float(hi if b.min_height_m > 0 else lo) for b, lo, hi in zip(buildings, lowest, highest)]


def road_relations(buildings, roads, tier_high_m, tier_medium_m):
    """roads: [(road_id, centerline, layout)] as used for the terrain.

    Returns per building: dict(distance_to_road_edge, tier, conflict_depth,
    conflict_kind, conflict_xy, road_id).
    """
    xs, ys, owner = _sample_points(buildings)
    n = len(buildings)
    dist = np.full(n, np.inf)
    nearest_road = [""] * n
    depth = np.zeros(n)
    kind = [""] * n
    where = [None] * n
    conflict_road = [""] * n

    for road_id, centerline, layout in roads:
        near = nearest_on_polyline(xs, ys, centerline)
        lat, s, beyond = near["lateral"], near["s"], near["beyond"]
        road_edge = np.where(lat >= 0, layout["L"]["road_edge"], layout["R"]["road_edge"])
        edge_dist = np.where(beyond, near["d"], np.abs(lat)) - road_edge

        per_b = np.full(n, np.inf)
        np.minimum.at(per_b, owner, edge_dist)
        for i in np.nonzero(per_b < dist)[0]:
            dist[i] = per_b[i]
            nearest_road[i] = road_id

        for side, sign in (("L", 1.0), ("R", -1.0)):
            info = layout[side]
            mask = ((lat * sign) >= 0) & ~beyond
            in_gap = np.zeros(xs.shape, dtype=bool)
            for g0, g1 in info["gaps"]:
                in_gap |= (s >= g0) & (s <= g1)
            paved = np.where(in_gap, info["road_edge"], paved_edge_at(info, s))
            d = paved - np.abs(lat)
            for k in np.nonzero(mask & (d > 0.01))[0]:
                i = owner[k]
                if d[k] > depth[i]:
                    depth[i] = d[k]
                    kind[i] = (f"overlaps CARRIAGEWAY of {road_id}" if abs(lat[k]) < info["road_edge"]
                               else f"overlaps SIDEWALK of {road_id} ({side})")
                    where[i] = (float(xs[k]), float(ys[k]))
                    conflict_road[i] = road_id

    result = []
    for i in range(n):
        tier = ("HIGH" if dist[i] <= tier_high_m else "MEDIUM" if dist[i] <= tier_medium_m else "LOW")
        result.append({"distance_to_road_edge": float(dist[i]), "tier": tier, "road_id": nearest_road[i],
                       "conflict_depth": float(depth[i]), "conflict_kind": kind[i], "conflict_xy": where[i],
                       "conflict_road_id": conflict_road[i]})
    return result


def align_to_sidewalks(buildings, roads, tier_high_m, tier_medium_m, max_iterations=5):
    """Push buildings flagged align_to_sidewalk straight away from the road
    (perpendicular at the deepest overlap) until they clear the sidewalk.
    Returns [(building, total_shift_m)]. Footprints are moved in place;
    original_outer keeps the OSM position."""
    flagged = [b for b in buildings if b.align_to_sidewalk]
    by_id = {rid: cl for rid, cl, _ in roads}
    moved = {}
    for _ in range(max_iterations):
        if not flagged:
            break
        rel = road_relations(flagged, roads, tier_high_m, tier_medium_m)
        still = []
        for b, r in zip(flagged, rel):
            if not r["conflict_kind"]:
                continue
            _, lat, t = project_onto_polyline(by_id[r["conflict_road_id"]], r["conflict_xy"])
            sign = 1.0 if lat >= 0 else -1.0
            away = (-t[1] * sign, t[0] * sign)                 # left normal, flipped to the building side
            dist = r["conflict_depth"] + b.facade_gap_m + 0.02
            dx, dy = away[0] * dist, away[1] * dist
            b.outer = [(x + dx, y + dy) for x, y in b.outer]
            b.holes = [[(x + dx, y + dy) for x, y in h] for h in b.holes]
            b.shift_xy = (b.shift_xy[0] + dx, b.shift_xy[1] + dy)
            moved[b.building_id] = b
            still.append(b)
        flagged = still
    return [(b, math.hypot(*b.shift_xy)) for b in moved.values()]
