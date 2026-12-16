"""
marking_generator.py — Road markings from data. Phase 4: zebra crossings at
OSM highway=crossing nodes that lie on a built carriageway.

Pure Python (no bpy).

Which OSM crossings get stripes:
    crossing=zebra / marked / traffic_signals, crossing_ref=zebra -> yes
    crossing=uncontrolled  -> only if the catalog says mark_uncontrolled=true.
                              Default false: Street View (2024-05) shows NO
                              stripes at one such node (s ~632 m)
    crossing=unmarked      -> no
    no crossing=* tag      -> no (UNKNOWN), reported
Stripes run parallel to the road (Indonesian zebra style), across the full
carriageway, following the road surface height. Sizes are GENERIC
(prop_catalog.json -> zebra_crossing).
"""

from road_generator import cumulative_distances, extrude_profile, merge_geometries, slice_polyline

MARKED = {"zebra", "marked", "traffic_signals"}
LIFT_M = 0.01      # paint sits 1 cm above the asphalt (avoids z-fighting)


def crossing_decision(tags, mark_uncontrolled=False):
    """(make_marking, status)"""
    kind = tags.get("crossing")
    if tags.get("crossing_ref") == "zebra" or kind in MARKED:
        return True, f"OSM crossing={kind or 'zebra'}"
    if kind == "uncontrolled":
        if mark_uncontrolled:
            return True, "OSM crossing=uncontrolled (assumed marked) - markings REQUIRES_REFERENCE"
        return False, "OSM crossing=uncontrolled: markings UNKNOWN - REQUIRES_REFERENCE"
    if kind == "unmarked":
        return False, "OSM crossing=unmarked"
    return False, "OSM crossing type UNKNOWN (no crossing=* tag) - REQUIRES_REFERENCE"


def zebra_geometry(centerline, s_center, road_edge_m, cfg):
    """Stripes for one crossing centred at along-distance s_center."""
    length = cumulative_distances(centerline)[-1]
    half = cfg["length_along_road_m"] / 2.0
    s0, s1 = max(0.0, s_center - half), min(length, s_center + half)
    if s1 - s0 < 0.5:
        return None
    piece = slice_polyline(centerline, s0, s1)
    usable = road_edge_m - cfg["edge_margin_m"]
    step = cfg["stripe_width_m"] + cfg["gap_m"]
    count = int((2 * usable + cfg["gap_m"]) // step)
    start = -(count * step - cfg["gap_m"]) / 2.0          # centre the stripe pattern
    stripes = []
    for k in range(count):
        a = start + k * step
        stripes.append(extrude_profile(piece, [(a, LIFT_M), (a + cfg["stripe_width_m"], LIFT_M)]))
    return merge_geometries(stripes) if stripes else None


LANE_LIFT_M = 0.012


def _intervals_without(length, skips, start=0.0):
    """[(a, b)] covering [start, length] minus the skip intervals."""
    out, cur = [], start
    for a, b in sorted(skips):
        if a > cur:
            out.append((cur, min(a, length)))
        cur = max(cur, b)
    if cur < length:
        out.append((cur, length))
    return [(a, b) for a, b in out if b - a > 0.3]


def lane_markings_geometry(centerline, half_width, cfg, skip_s=()):
    """Lane lines and cycle-lane paint from a road's "lane_markings" config.
    Offsets are measured from the LEFT carriageway edge (+ lateral side).
    Returns (white_geometry_or_None, green_geometry_or_None)."""
    length = cumulative_distances(centerline)[-1]
    skips = [(s - 2.5, s + 2.5) for s in skip_s]           # keep zebra crossings clear
    white, green = [], []
    for line in cfg.get("lines", []):
        lat = half_width - line["from_left_edge_m"]
        w = line["width_m"]
        profile = [(lat - w / 2, LANE_LIFT_M), (lat + w / 2, LANE_LIFT_M)]
        if line["type"] == "solid":
            pieces = _intervals_without(length - 1.0, skips, 1.0)
        else:
            dash, gap = line["dash_m"], line["gap_m"]
            pieces, s = [], line.get("phase_m", 0.0)
            while s < length:
                pieces += _intervals_without(min(s + dash, length), skips + [(-1e9, s)], s)
                s += dash + gap
        for a, b in pieces:
            white.append(extrude_profile(slice_polyline(centerline, a, b), profile))
    bike = cfg.get("bike_lane")
    if bike:
        lo, hi = half_width - bike["to_left_edge_m"], half_width - bike["from_left_edge_m"]
        s = bike.get("first_box_m", 10.0)
        while s + bike["box_length_m"] < length:
            for a, b in _intervals_without(s + bike["box_length_m"], skips + [(-1e9, s)], s):
                green.append(extrude_profile(slice_polyline(centerline, a, b),
                                             [(lo, LANE_LIFT_M), (hi, LANE_LIFT_M)]))
            s += bike["box_spacing_m"]
    return (merge_geometries(white) if white else None, merge_geometries(green) if green else None)


def plan_crossings(points, roads, georef, classify_point, mark_uncontrolled=False):
    """Returns (crossings_to_build, not_built). Each built record carries the
    road, along-distance s and status."""
    build, not_built = [], []
    for f in points:
        props = f["properties"]
        tags = props.get("osm_tags", {})
        if tags.get("highway") != "crossing":
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        x, y, _ = georef.to_local(lat, lon)
        record = {"osm_id": props["id"], "tags": tags, "xy": (x, y),
                  "reference_date": props.get("osm_timestamp", "UNKNOWN")}
        c = classify_point(x, y, roads) if roads else None
        if c is None or c["zone"] != "carriageway":
            continue      # crossings of side roads / footways: not on a built road
        make, status = crossing_decision(tags, mark_uncontrolled)
        record.update(road=c["road"], s=c["s"], status=status)
        (build if make else not_built).append(record)
    return build, not_built
