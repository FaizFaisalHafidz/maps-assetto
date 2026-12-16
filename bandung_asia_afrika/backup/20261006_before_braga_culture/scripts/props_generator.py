"""
props_generator.py — Street props from OSM points: procedural generic models
+ placement rules. Pure Python (no bpy); Blender objects are created by
build_map.py through blender_mesh (one shared mesh per prop type).

Positions come from OSM nodes. Models are GENERIC (prop_catalog.json) until
replaced by assets made from reference photos.

Placement rules (never put an obstacle on a road):
    zone "carriageway"      : street furniture is SKIPPED and reported,
                              traffic signals / bus stops are SNAPPED to the
                              left kerb of travel (Indonesia drives on the
                              left) and flagged DERIVED
    zone "side_road_mouth"  : inside a sidewalk gap where a side road joins;
                              that road is not built yet -> SKIPPED
    zone "sidewalk" / "outside": placed at the OSM position
Objects whose real shape/size is unknown (gates, monuments, artwork ...)
become debug markers only.
"""

import math

from road_generator import cumulative_distances, merge_geometries, point_at_distance, project_onto_polyline
from spatial import paved_edge_at, sidewalk_height_at

KERB_CLEARANCE_M = 0.65          # curb width + clearance for snapped poles
FACE_ROAD_MAX_M = 15.0           # props closer than this to the paved edge face the road
SIGNAL_SNAP_UPSTREAM_M = 1.0     # move a snapped signal this far before a junction gap

MARKER_ONLY = {
    "barrier": "shape/size UNKNOWN (gate/barrier on an access) - REQUIRES_REFERENCE",
    "tourism": "artwork / information board: shape/size UNKNOWN - REQUIRES_REFERENCE",
    "historic": "monument / memorial: shape/size UNKNOWN - REQUIRES_REFERENCE",
    "emergency": "emergency equipment: shape/size UNKNOWN - REQUIRES_REFERENCE",
    "advertising": "advertising: size/content UNKNOWN - use the signage system",
    "power": "utility pole: height UNKNOWN - REQUIRES_REFERENCE",
    "natural": "tree: species/size UNKNOWN - vegetation phase",
}


# =============================================================================
# Mesh primitives (local frame: origin at base, +Y = facing, +Z up)
# =============================================================================
def box(cx, cy, z0, sx, sy, sz):
    x0, x1, y0, y1, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, z0 + sz
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    # duplicate vertices per face so every face gets its own box-mapped UVs
    verts, uvs, out = [], [], []
    for f in faces:
        base = len(verts)
        pts = [v[i] for i in f]
        verts += pts
        n = _face_axis(pts)
        uvs += [((p[1] if n == 0 else p[0]), (p[1] if n == 2 else p[2])) for p in pts]
        out.append(tuple(range(base, base + 4)))
    return {"verts": verts, "faces": out, "uvs": uvs}


def _face_axis(pts):
    xs, ys, zs = ({p[k] for p in pts} for k in range(3))
    return 0 if len(xs) == 1 else 1 if len(ys) == 1 else 2


def cylinder(cx, cy, z0, radius, height, segments=8):
    verts, faces, uvs = [], [], []
    for i in range(segments + 1):                      # seam column duplicated for UVs
        a = 2 * math.pi * i / segments
        x, y = cx + radius * math.cos(a), cy + radius * math.sin(a)
        verts += [(x, y, z0), (x, y, z0 + height)]
        u = 2 * math.pi * radius * i / segments
        uvs += [(u, 0.0), (u, height)]
    for i in range(segments):
        a, b = 2 * i, 2 * (i + 1)
        faces.append((a, b, b + 1, a + 1))
    top = len(verts)
    for i in range(segments):
        a = 2 * math.pi * i / segments
        verts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z0 + height))
        uvs.append((math.cos(a) * radius, math.sin(a) * radius))
    faces.append(tuple(range(top, top + segments)))
    return {"verts": verts, "faces": faces, "uvs": uvs}


def _with_material(geo, index):
    geo["material_indices"] = [index] * len(geo["faces"])
    return geo


def _merge(parts):
    merged = merge_geometries(parts)
    merged["material_indices"] = [i for p in parts for i in p.get("material_indices", [0] * len(p["faces"]))]
    return merged


# =============================================================================
# Models. Material slots: 0 = metal / structure, 1 = accent (lamp head,
# signal head, sign plate, seat)
# =============================================================================
def model_street_lamp(p):
    h, r, arm = p["pole_height_m"], p["pole_radius_m"], p["arm_length_m"]
    hx, hy, hz = p["head_size_m"]
    return _merge([_with_material(cylinder(0, 0, 0, r, h), 0),
                   _with_material(box(0, arm / 2, h - 0.1, 0.08, arm, 0.08), 0),
                   _with_material(box(0, arm - hy / 2, h - 0.1 - hz, hx, hy, hz), 1)])


def model_traffic_signal(p):
    h, r = p["pole_height_m"], p["pole_radius_m"]
    hx, hy, hz = p["head_size_m"]
    return _merge([_with_material(cylinder(0, 0, 0, r, h), 0),
                   _with_material(box(0, r + hy / 2, h - hz, hx, hy, hz), 1)])


def model_bus_stop_pole(p):
    h, r = p["pole_height_m"], p["pole_radius_m"]
    w, ph = p["plate_size_m"]
    return _merge([_with_material(cylinder(0, 0, 0, r, h), 0),
                   _with_material(box(0, r + 0.02, h - ph, w, 0.03, ph), 1)])


def model_bus_shelter(p):
    sx, sy, sz = p["size_m"]
    parts = [_with_material(box(0, 0, sz - 0.1, sx, sy, 0.1), 0),            # roof
             _with_material(box(0, -sy / 2 + 0.05, 0.3, sx, 0.05, sz - 0.6), 0),  # back panel
             _with_material(box(0, -sy / 2 + 0.35, 0.42, sx * 0.8, 0.4, 0.05), 1)]  # bench seat
    for x in (-sx / 2 + 0.1, sx / 2 - 0.1):
        for y in (-sy / 2 + 0.1, sy / 2 - 0.1):
            parts.append(_with_material(box(x, y, 0, 0.08, 0.08, sz - 0.1), 0))
    return _merge(parts)


def model_bench(p):
    sx, sy, sz = p["size_m"]
    return _merge([_with_material(box(0, 0, sz - 0.06, sx, sy * 0.8, 0.06), 1),
                   _with_material(box(0, -sy / 2 + 0.03, sz, sx, 0.05, 0.4), 1),
                   _with_material(box(-sx / 2 + 0.15, 0, 0, 0.06, sy * 0.8, sz - 0.06), 0),
                   _with_material(box(sx / 2 - 0.15, 0, 0, 0.06, sy * 0.8, sz - 0.06), 0)])


def model_bollard(p):
    return _with_material(cylinder(0, 0, 0, p["radius_m"], p["height_m"]), 0)


def model_cctv(p):
    h, r = p["pole_height_m"], p["pole_radius_m"]
    cx, cy, cz = p["camera_size_m"]
    return _merge([_with_material(cylinder(0, 0, 0, r, h), 0),
                   _with_material(box(0, r + cy / 2, h - cz - 0.1, cx, cy, cz), 1)])


MODELS = {
    "street_lamp": model_street_lamp, "traffic_signal": model_traffic_signal,
    "bus_stop_pole": model_bus_stop_pole, "bus_shelter": model_bus_shelter,
    "bench": model_bench, "bollard": model_bollard, "cctv": model_cctv,
}


# =============================================================================
# Placement
# =============================================================================
def prepare_roads(road_layouts, road_meta):
    """road_layouts: [(road_id, centerline, layout)]; road_meta: {road_id: {"oneway": ...}}"""
    return [{"road_id": rid, "centerline": cl, "layout": lay, "dists": cumulative_distances(cl),
             "oneway": road_meta.get(rid, {}).get("oneway", "UNKNOWN")} for rid, cl, lay in road_layouts]


def classify_point(x, y, roads):
    """Where is (x, y) relative to the built roads? Returns dict or None."""
    best = None
    for r in roads:
        s, lat, tangent = project_onto_polyline(r["centerline"], (x, y))
        p = point_at_distance(r["centerline"], r["dists"], s)
        d = math.hypot(x - p[0], y - p[1])
        if best is not None and d >= best["d"]:
            continue
        side = "L" if lat >= 0 else "R"
        info = r["layout"][side]
        beyond = s <= 1e-6 or s >= r["dists"][-1] - 1e-6
        in_gap = any(g0 <= s <= g1 for g0, g1 in info["gaps"])
        paved = float(paved_edge_at(info, s))
        a = abs(lat)
        if beyond:   # past the end of the built road: only its end cap counts
            zone = "carriageway" if d <= info["road_edge"] else "outside"
        elif a <= info["road_edge"]:
            zone = "carriageway"
        elif in_gap and a <= info["road_edge"] + 12.0:   # no sidewalk inside a junction gap
            zone = "side_road_mouth"
        elif a <= paved:
            zone = "sidewalk"
        else:
            zone = "outside"
        best = {"road": r, "zone": zone, "s": s, "lateral": lat, "side": side, "d": d,
                "z_road": p[2], "tangent": tangent, "info": info, "in_gap": in_gap,
                "edge_distance": a - paved, "walk_height": float(sidewalk_height_at(info, s))}
    return best


def _left_normal(t):
    return (-t[1], t[0])


def _travel_directions(oneway, signal_direction=None):
    dirs = {"yes": [1], "true": [1], "1": [1], "-1": [-1], "reverse": [-1]}.get(str(oneway).lower(), [1, -1])
    if signal_direction == "forward":
        dirs = [d for d in dirs if d == 1]
    elif signal_direction == "backward":
        dirs = [d for d in dirs if d == -1]
    return dirs


def snap_to_left_kerb(c, travel):
    """Point on the left kerb of travel at the node's along-distance. If that
    kerb has a junction gap there, move upstream to just before the gap."""
    road = c["road"]
    side = "L" if travel > 0 else "R"
    sign = 1.0 if side == "L" else -1.0
    info = road["layout"][side]
    s = c["s"]
    for g0, g1 in info["gaps"]:
        if g0 <= s <= g1:
            s = g0 - SIGNAL_SNAP_UPSTREAM_M if travel > 0 else g1 + SIGNAL_SNAP_UPSTREAM_M
    s = min(max(s, 0.0), road["dists"][-1])
    p = point_at_distance(road["centerline"], road["dists"], s)
    _, _, tangent = project_onto_polyline(road["centerline"], p[:2])
    n = _left_normal(tangent)
    has_walk = float(paved_edge_at(info, s)) > info["road_edge"]
    lateral = sign * (info["road_edge"] + KERB_CLEARANCE_M if has_walk else info["road_edge"] + 0.5)
    xy = (p[0] + n[0] * lateral, p[1] + n[1] * lateral)
    z = p[2] + (float(sidewalk_height_at(info, s)) if has_walk else 0.0)
    return xy, z, tangent, s


def _surface_z(c):
    if c["zone"] == "sidewalk":
        return c["z_road"] + c["walk_height"]
    if c["zone"] in ("carriageway", "side_road_mouth"):
        return c["z_road"]
    return None   # outside: caller samples the terrain


def _face_road(c):
    if c is None or c["zone"] == "outside" and (c["edge_distance"] > FACE_ROAD_MAX_M or c["d"] > 60):
        return None
    sign = 1.0 if c["lateral"] >= 0 else -1.0
    n = _left_normal(c["tangent"])
    return (-sign * n[0], -sign * n[1])


def _street_lamp_kind(c, special_lamps):
    """Road-specific lamp model (e.g. the Asia Afrika decorative lamp) for lamps
    on that road's sidewalk; the generic model everywhere else."""
    if special_lamps and c is not None and c["road"]["road_id"] in special_lamps["roads"]:
        if c["zone"] == "sidewalk" or (c["zone"] == "outside" and c["edge_distance"] < 2.5):
            return special_lamps["kind"]
    return "street_lamp"


def plan_patterns(roads, patterns, occupied_xy, avoid_s=None, object_radius_m=0.4):
    """Regularly spaced objects along curbs (stone spheres, planters) that are
    seen in photos but not mapped individually. Never in junction gaps, never
    closer than clearance_m to an existing prop / pattern object, only where
    the sidewalk is wide enough. Returns placements like plan_props().

    patterns: {kind: {"roads", "sides", "spacing_m", "offset_from_curb_m",
                      "clearance_m", "start_offset_m"?, "status"}}
    occupied_xy: [(x, y)] already placed objects.  avoid_s: {road_id: [s]}
    """
    from spatial import walk_width_at
    placed = []
    taken = list(occupied_xy)
    for kind, cfg in patterns.items():
        for road in roads:
            if road["road_id"] not in cfg["roads"]:
                continue
            length = road["dists"][-1]
            for side in cfg["sides"]:
                info = road["layout"][side]
                sign = 1.0 if side == "L" else -1.0
                clr = cfg["clearance_m"]
                s = cfg.get("start_offset_m", cfg["spacing_m"] / 2.0)
                while s < length - 2.0:
                    candidate = None
                    for ds in (0.0, 1.0, -1.0, 2.0, -2.0):      # small shifts to dodge other props
                        si = s + ds
                        if any(g0 - clr <= si <= g1 + clr for g0, g1 in info["gaps"]):
                            continue
                        if any(abs(si - a) < 3.0 for a in (avoid_s or {}).get(road["road_id"], [])):
                            continue
                        if float(walk_width_at(info, si)) < cfg["offset_from_curb_m"] + object_radius_m:
                            continue
                        p = point_at_distance(road["centerline"], road["dists"], si)
                        _, _, tangent = project_onto_polyline(road["centerline"], p[:2])
                        n = _left_normal(tangent)
                        lat = sign * (info["road_edge"] + info["curb_width"] + cfg["offset_from_curb_m"])
                        xy = (p[0] + n[0] * lat, p[1] + n[1] * lat)
                        if any(b[0] <= xy[0] <= b[2] and b[1] <= xy[1] <= b[3]    # driveways, observed gaps
                               for b in cfg.get("exclude_boxes", [])):
                            continue
                        if all(math.hypot(xy[0] - q[0], xy[1] - q[1]) >= clr for q in taken):
                            candidate = (xy, p[2] + info["curb_height"], (-sign * n[0], -sign * n[1]))
                            break
                    if candidate:
                        xy, z, facing = candidate
                        taken.append(xy)
                        placed.append({"osm_id": f"pattern_{road['road_id']}_{side}_{int(s)}", "name": "",
                                       "tags": {}, "xy": xy, "z": z, "facing": facing, "prop_type": kind,
                                       "reference_date": "UNKNOWN", "osm_data_timestamp": "n/a",
                                       "position_status": cfg["status"],
                                       "facing_status": "faces the road (pattern)"})
                    s += cfg["spacing_m"]
    return placed


def plan_props(points, roads, georef, special_lamps=None):
    """points: GeoJSON Point features. Returns (placements, skipped, markers).
    special_lamps: {"kind": prop type, "roads": [road ids]} or None."""
    placements, skipped, markers = [], [], []
    for f in points:
        props = f["properties"]
        tags = props.get("osm_tags", {})
        lon, lat = f["geometry"]["coordinates"][:2]
        x, y, _ = georef.to_local(lat, lon)
        base = {"osm_id": props["id"], "name": tags.get("name", ""), "tags": tags, "xy": (x, y),
                "reference_date": props.get("osm_timestamp", "UNKNOWN"),
                "osm_data_timestamp": props.get("osm_data_timestamp", "UNKNOWN")}
        c = classify_point(x, y, roads) if roads else None
        zone = c["zone"] if c else "outside"
        hw = tags.get("highway")

        if hw == "crossing":
            continue                                     # handled by marking_generator
        marker_key = next((k for k in MARKER_ONLY if k in tags and not (k == "barrier" and tags[k] == "bollard")),
                          None)
        if marker_key:
            markers.append(dict(base, reason=MARKER_ONLY[marker_key], kind=f"{marker_key}={tags[marker_key]}"))
            continue

        kinds = []
        if hw == "street_lamp":
            kinds = [_street_lamp_kind(c, special_lamps)]
        elif hw == "traffic_signals":
            kinds = ["traffic_signal"]
        elif hw == "bus_stop":
            kinds = (["bus_stop_pole"] if tags.get("pole", "yes") != "no" else []) + \
                    (["bus_shelter"] if tags.get("shelter") == "yes" else []) + \
                    (["bench"] if tags.get("bench") == "yes" and tags.get("shelter") != "yes" else [])
        elif tags.get("amenity") == "bench":
            kinds = ["bench"]
        elif tags.get("barrier") == "bollard":
            kinds = ["bollard"]
        elif tags.get("man_made") == "surveillance":
            kinds = ["cctv"]
        if not kinds:
            markers.append(dict(base, reason="no generic model for this object type", kind=str(tags)[:60]))
            continue

        if hw == "traffic_signals":
            if zone != "carriageway":
                skipped.append(dict(base, kind="traffic_signal",
                                    reason=f"node not on a built carriageway ({zone}); side road pending"))
                continue
            for travel in _travel_directions(c["road"]["oneway"], tags.get("traffic_signals:direction")):
                xy, z, tangent, s_new = snap_to_left_kerb(c, travel)
                placements.append(dict(base, prop_type="traffic_signal", xy=xy, z=z,
                                       facing=(-travel * tangent[0], -travel * tangent[1]),
                                       position_status=(f"DERIVED: OSM node on carriageway snapped to left kerb "
                                                        f"of travel (s {c['s']:.1f} -> {s_new:.1f} m) - "
                                                        f"REQUIRES_REFERENCE"),
                                       facing_status="faces approaching traffic (derived)"))
            continue

        if zone in ("carriageway", "side_road_mouth"):
            if hw == "bus_stop" and zone == "carriageway":
                travel = _travel_directions(c["road"]["oneway"])[0]
                xy, z, tangent, _ = snap_to_left_kerb(c, travel)
                n = _left_normal(tangent)
                sign = 1.0 if travel > 0 else -1.0
                for kind in kinds:
                    placements.append(dict(base, prop_type=kind, xy=xy, z=z, facing=(-sign * n[0], -sign * n[1]),
                                           position_status="DERIVED: bus stop node on carriageway snapped to "
                                                           "left kerb of travel - REQUIRES_REFERENCE",
                                           facing_status="faces the road (derived)"))
                continue
            for kind in kinds:
                skipped.append(dict(base, kind=kind, reason=f"OSM node in {zone}: would be an obstacle"))
            continue

        facing = _face_road(c)
        for kind in kinds:
            placements.append(dict(base, prop_type=kind, xy=(x, y), z=_surface_z(c) if c else None,
                                   facing=facing, position_status="OSM node",
                                   facing_status="faces the nearest built road (derived)" if facing
                                   else "UNKNOWN (no built road nearby)"))
    return placements, skipped, markers
