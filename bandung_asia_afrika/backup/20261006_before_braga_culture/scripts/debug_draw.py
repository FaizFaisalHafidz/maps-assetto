"""
debug_draw.py — Visual debug helpers (never exported to Assetto Corsa).

DEBUG_COORDINATES
    DEBUG_ORIGIN        empty at Blender (0,0,0) = project origin lat/lon
    DEBUG_AXES          50 m arrows: X = East, Y = North
    DEBUG_SCALE_100m    100 m reference bar
    "N" / "E" labels

DEBUG_ROAD
    DEBUG_ROAD_<id>_centerline   input centerline (drawn in front of the road)
    DEBUG_ROAD_<id>_pt_###       one marker per ORIGINAL input point
    DEBUG_ROAD_<id>_label_L/R    which side is "left" / "right" for overrides
    DEBUG_ROAD_<id>_junction_*   OSM junction nodes (cone), names in properties
    DEBUG_ROAD_<id>_gap_*        where sidewalks are interrupted

DEBUG_TERRAIN
    DEBUG_TERRAIN_boundary         edge of the terrain mesh
    DEBUG_TERRAIN_dem_raw_samples  unfiltered DEM pixels (shows roof/tree noise)
"""

import bpy

from road_generator import cumulative_distances, point_at_distance, project_onto_polyline


def _tag(idblock):
    idblock["bam_generated"] = True
    return idblock


def _edge_object(name, verts, edges, collection):
    mesh = _tag(bpy.data.meshes.new(name + "_mesh"))
    mesh.from_pydata(verts, edges, [])
    mesh.update()
    obj = _tag(bpy.data.objects.new(name, mesh))
    obj.show_in_front = True
    obj.hide_render = True
    collection.objects.link(obj)
    return obj


def _empty(name, location, collection, display="PLAIN_AXES", size=1.0):
    obj = _tag(bpy.data.objects.new(name, None))
    obj.empty_display_type = display
    obj.empty_display_size = size
    obj.location = location
    obj.show_in_front = True
    obj.hide_render = True
    collection.objects.link(obj)
    return obj


def _text(name, body, location, collection, size=8.0):
    curve = _tag(bpy.data.curves.new(name + "_text", type="FONT"))
    curve.body = body
    curve.size = size
    curve.align_x = "CENTER"
    obj = _tag(bpy.data.objects.new(name, curve))
    obj.location = location
    obj.show_in_front = True
    obj.hide_render = True
    collection.objects.link(obj)
    return obj


def draw_coordinate_debug(georef, collection):
    origin = _empty("DEBUG_ORIGIN", (0.0, 0.0, 0.0), collection, "ARROWS", 10.0)
    origin["origin_lat"] = georef.origin_lat
    origin["origin_lon"] = georef.origin_lon
    origin["origin_ele"] = georef.origin_ele

    _edge_object("DEBUG_AXES_E50m_N50m",
                 [(0, 0, 0), (50, 0, 0), (0, 50, 0),
                  (46, 2, 0), (46, -2, 0), (2, 46, 0), (-2, 46, 0)],
                 [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)],
                 collection)
    _text("DEBUG_LABEL_E", "E", (56, 0, 0), collection)
    _text("DEBUG_LABEL_N", "N", (0, 56, 0), collection)

    ticks = [(x, -20.0, 0.0) for x in range(0, 101, 10)]
    verts = [(0.0, -20.0, 0.0), (100.0, -20.0, 0.0)]
    edges = [(0, 1)]
    for x, y, z in ticks:
        tick_len = 3.0 if x % 50 == 0 else 1.5
        verts += [(x, y - tick_len, z), (x, y + tick_len, z)]
        edges.append((len(verts) - 2, len(verts) - 1))
    _edge_object("DEBUG_SCALE_100m", verts, edges, collection)
    _text("DEBUG_LABEL_100m", "100 m", (50, -30, 0), collection, size=4.0)


def draw_road_debug(road, geometry, collection, georef, gaps=None, lift_m=0.05):
    """Centerline, input point markers, L/R side labels and junction markers."""
    centerline = geometry["centerline"]
    pts = [(x, y, z + lift_m) for x, y, z in centerline]
    line = _edge_object(f"DEBUG_ROAD_{road.road_id}_centerline", pts,
                        [(i, i + 1) for i in range(len(pts) - 1)], collection)
    line["road_id"] = road.road_id

    # Markers at the ORIGINAL input points, at the final road height
    dists = cumulative_distances(centerline)
    for i, ((x, y, _), wgs) in enumerate(zip(road.points_local, road.points_wgs84)):
        s, _, _ = project_onto_polyline(centerline, (x, y))
        z = point_at_distance(centerline, dists, s)[2]
        marker = _empty(f"DEBUG_ROAD_{road.road_id}_pt_{i:03d}", (x, y, z + lift_m),
                        collection, "SPHERE", 0.4)
        marker["lat"] = wgs[0]
        marker["lon"] = wgs[1]
        marker["ele_source_data"] = "UNKNOWN" if wgs[2] is None else wgs[2]

    # L / R labels near the start, so "left/right" in overrides is unambiguous
    (x0, y0, z0), (x1, y1, _) = centerline[0], centerline[1]
    length = max(1e-9, ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5)
    nx, ny = -(y1 - y0) / length, (x1 - x0) / length
    off = road.width_m / 2.0 + 8.0
    _text(f"DEBUG_ROAD_{road.road_id}_label_L", "L", (x0 + nx * off, y0 + ny * off, z0 + 1), collection, 5.0)
    _text(f"DEBUG_ROAD_{road.road_id}_label_R", "R", (x0 - nx * off, y0 - ny * off, z0 + 1), collection, 5.0)

    # Junction nodes from OSM
    seen = set()
    for j in road.junctions:
        if j["node_id"] in seen:
            continue
        seen.add(j["node_id"])
        jx, jy, _ = georef.to_local(j["lat"], j["lon"])
        s, _, _ = project_onto_polyline(centerline, (jx, jy))
        z = point_at_distance(centerline, dists, s)[2]
        names = sorted({f"{k['other_name']} ({k['other_highway']})"
                        for k in road.junctions if k["node_id"] == j["node_id"]})
        marker = _empty(f"DEBUG_ROAD_{road.road_id}_junction_{j['node_id']}", (jx, jy, z + 1.0),
                        collection, "CONE", 1.5)
        marker["osm_node_id"] = str(j["node_id"])
        marker["connected"] = "; ".join(names)

    # Sidewalk gaps as short red-ish bars drawn on the sidewalk line
    for side, items in (gaps or {}).items():
        sign = 1.0 if side == "L" else -1.0
        for k, g in enumerate(items):
            a = point_at_distance(centerline, dists, g["s0"])
            b = point_at_distance(centerline, dists, g["s1"])
            o = sign * (road.width_m / 2.0 + 1.0)
            verts = []
            for p in (a, b):
                _, _, d = project_onto_polyline(centerline, p[:2])
                ox, oy = -d[1] * o, d[0] * o          # left normal * signed offset
                verts += [(p[0] + ox, p[1] + oy, p[2] + 0.3), (p[0] + ox, p[1] + oy, p[2] + 2.5)]
            edges = [(0, 1), (2, 3), (1, 3)]
            obj = _edge_object(f"DEBUG_ROAD_{road.road_id}_gap_{side}_{k:02d}", verts, edges, collection)
            obj["gap"] = g["name"]
            obj["status"] = g["status"]


def draw_building_debug(buildings, ground_z, relations, collection):
    """All footprints in one edge object + vertical red-flag lines where a
    footprint reaches into a sidewalk / carriageway."""
    verts, edges = [], []
    for b, z in zip(buildings, ground_z):
        for ring in [b.outer] + b.holes:
            start = len(verts)
            verts += [(x, y, z + 0.1) for x, y in ring]
            edges += [(start + i, start + (i + 1) % len(ring)) for i in range(len(ring))]
    _edge_object("DEBUG_BUILDINGS_footprints", verts, edges, collection)

    # Original OSM outline of buildings that were moved by an override
    verts, edges = [], []
    for b, z in zip(buildings, ground_z):
        if b.shift_xy != (0.0, 0.0) and b.original_outer:
            start = len(verts)
            verts += [(x, y, z + 0.2) for x, y in b.original_outer]
            n = len(b.original_outer)
            edges += [(start + i, start + (i + 1) % n) for i in range(n)]
    if verts:
        obj = _edge_object("DEBUG_BUILDINGS_original_osm_position", verts, edges, collection)
        obj["note"] = "OSM footprint before align_to_sidewalk (building_overrides.json)"

    verts, edges = [], []
    for b, z, rel in zip(buildings, ground_z, relations):
        if rel["conflict_xy"] is None:
            continue
        x, y = rel["conflict_xy"]
        i = len(verts)
        verts += [(x, y, z), (x, y, z + 15.0)]
        edges.append((i, i + 1))
    if verts:
        obj = _edge_object("DEBUG_BUILDINGS_road_conflicts", verts, edges, collection)
        obj["note"] = "Footprints reaching into sidewalk / carriageway (see build report)"


def draw_point_markers(items, collection, prefix, display="PLAIN_AXES", size=1.5):
    """items: [{"osm_id", "xyz", "kind", "reason"}] -> one empty each."""
    for it in items:
        obj = _empty(f"{prefix}_{it['osm_id']}", it["xyz"], collection, display, size)
        obj["osm_id"] = it["osm_id"]
        obj["kind"] = it.get("kind", "")
        obj["reason"] = it.get("reason", "")


def draw_facing_arrows(items, collection, name):
    """items: [(x, y, z, dx, dy)] -> one edge object with 2 m arrows."""
    verts, edges = [], []
    for x, y, z, dx, dy in items:
        i = len(verts)
        tip = (x + dx * 2.0, y + dy * 2.0, z)
        side = (-dy * 0.4, dx * 0.4)
        verts += [(x, y, z), tip,
                  (tip[0] - dx * 0.5 + side[0], tip[1] - dy * 0.5 + side[1], z),
                  (tip[0] - dx * 0.5 - side[0], tip[1] - dy * 0.5 - side[1], z)]
        edges += [(i, i + 1), (i + 1, i + 2), (i + 1, i + 3)]
    if verts:
        _edge_object(name, verts, edges, collection)


def draw_terrain_debug(X, Y, Z_terrain, dem, georef, collection):
    """Terrain boundary loop + raw (unfiltered) DEM samples as small crosses."""
    ny, nx = X.shape
    loop = ([(0, c) for c in range(nx)] + [(r, nx - 1) for r in range(1, ny)] +
            [(ny - 1, c) for c in range(nx - 2, -1, -1)] + [(r, 0) for r in range(ny - 2, 0, -1)])
    verts = [(float(X[r, c]), float(Y[r, c]), float(Z_terrain[r, c]) + 0.5) for r, c in loop]
    _edge_object("DEBUG_TERRAIN_boundary", verts,
                 [(i, (i + 1) % len(verts)) for i in range(len(verts))], collection)

    verts, edges = [], []
    rows, cols = dem.shape
    for r in range(rows):
        for c in range(cols):
            lat = dem.lat0 + r * dem.dlat
            lon = dem.lon0 + c * dem.dlon
            x, y, _ = georef.to_local(lat, lon)
            z = dem.values[r, c] - georef.origin_ele
            i = len(verts)
            verts += [(x - 1, y, z), (x + 1, y, z), (x, y - 1, z), (x, y + 1, z)]
            edges += [(i, i + 1), (i + 2, i + 3)]
    obj = _edge_object("DEBUG_TERRAIN_dem_raw_samples", verts, edges, collection)
    obj["note"] = "Unfiltered Copernicus DSM pixel centres (roofs/trees included)"
