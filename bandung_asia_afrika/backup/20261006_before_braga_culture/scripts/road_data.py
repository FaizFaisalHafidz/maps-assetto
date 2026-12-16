"""
road_data.py — Load road centerlines from GeoJSON and convert them to metres.

Pure Python (no bpy).

Input format: GeoJSON FeatureCollection of LineString features, coordinates in
WGS84 [lon, lat] or [lon, lat, elevation] (standard GeoJSON order!).
This is the same format overpass-turbo exports for OpenStreetMap ways, so
real OSM data can be dropped in later with only width/lane properties added.

Recognised feature properties (first match wins):
    id            : "id", "@id", "osm_id"
    name          : "name"
    width (m)     : "width_m", "width"          (OSM "width" like "7" or "7 m")
    lane count    : "lane_count", "lanes"
    metadata      : "source", "reference_date", "confidence", "width_source"

Other properties listed in PASSTHROUGH_PROPS (OSM way ids, versions, ...)
are copied unchanged into the object metadata for traceability.

Missing data is NEVER invented silently:
    - missing width  -> lanes x default lane width (width_status = "ESTIMATED ...
                        REQUIRES_REFERENCE"), or the project default width if
                        lanes are unknown too (width_status = "REQUIRES_REFERENCE")
    - missing lanes  -> 1 lane,                  lanes_status = "REQUIRES_REFERENCE"
    - missing elevation on a point -> z = 0,     elevation_status = "UNKNOWN"
"""

import json
import re
from dataclasses import dataclass, field

UNKNOWN = "UNKNOWN"
REQUIRES_REFERENCE = "REQUIRES_REFERENCE"

PASSTHROUGH_PROPS = ("highway", "oneway", "surface", "osm_way_ids", "osm_way_versions",
                     "osm_data_timestamp")


@dataclass
class RoadSpec:
    road_id: str
    name: str
    width_m: float
    lane_count: int
    points_wgs84: list          # [(lat, lon, ele_or_None), ...]
    points_local: list          # [(x, y, z), ...] metres, Blender space
    metadata: dict = field(default_factory=dict)
    junctions: list = field(default_factory=list)      # from osm_import (may be empty)
    cross_section: dict = field(default_factory=dict)  # curb / sidewalk sizes, see apply_overrides
    centerline_offsets: list = field(default_factory=list)  # [[s, offset_m]], see apply_overrides
    lane_markings: dict = None                               # road_overrides "lane_markings"


def _first(props, keys, default=None):
    for k in keys:
        if k in props and props[k] not in (None, ""):
            return props[k]
    return default


def _parse_number(value):
    """Parse 7, 7.5, "7", "7.5 m", "7,5" -> float. Returns None if impossible."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    return float(m.group(0).replace(",", ".")) if m else None


def _safe_name(text):
    """Make a string safe for Blender object names."""
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", str(text)).strip("_") or "road"


def _dedupe_consecutive(local, wgs84, min_dist=0.01):
    """Remove consecutive duplicate points (closer than min_dist metres),
    keeping the local and WGS84 lists aligned."""
    out_local, out_wgs = [local[0]], [wgs84[0]]
    for p, w in zip(local[1:], wgs84[1:]):
        q = out_local[-1]
        if ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5 >= min_dist:
            out_local.append(p)
            out_wgs.append(w)
    return out_local, out_wgs


def load_roads(geojson_path, georef, default_width_m=7.0, default_lane_width_m=None, log=print):
    """Read a GeoJSON file and return a list of RoadSpec in local metres.

    Width priority: width tag > lanes x default_lane_width_m (flagged
    ESTIMATED) > default_width_m (flagged REQUIRES_REFERENCE).
    """
    with open(geojson_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    if data.get("type") != "FeatureCollection":
        raise ValueError(f"{geojson_path}: expected a GeoJSON FeatureCollection")

    roads = []
    for index, feature in enumerate(data.get("features", [])):
        geom = feature.get("geometry") or {}
        props = feature.get("properties") or {}
        if geom.get("type") != "LineString":
            log(f"  [skip] feature {index}: geometry {geom.get('type')} is not LineString")
            continue

        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            log(f"  [skip] feature {index}: fewer than 2 points")
            continue

        road_id = _safe_name(_first(props, ("id", "@id", "osm_id"), f"road_{index:03d}"))
        name = str(_first(props, ("name",), UNKNOWN))

        metadata = {
            "source": str(_first(props, ("source",), UNKNOWN)),
            "reference_date": str(_first(props, ("reference_date",), UNKNOWN)),
            "confidence": str(_first(props, ("confidence",), UNKNOWN)),
        }
        for key in PASSTHROUGH_PROPS:
            if key in props:
                metadata[key] = str(props[key])

        # Lanes -------------------------------------------------------------
        lanes = _parse_number(_first(props, ("lane_count", "lanes")))
        lanes_known = lanes is not None and lanes >= 1
        if not lanes_known:
            lanes = 1
            metadata["lanes_status"] = REQUIRES_REFERENCE
            log(f"  [WARN] {road_id}: lane count missing -> 1 (REQUIRES_REFERENCE)")
        else:
            metadata["lanes_status"] = "from_data"

        # Width -------------------------------------------------------------
        width = _parse_number(_first(props, ("width_m", "width")))
        if width is not None and width > 0:
            metadata["width_status"] = str(_first(props, ("width_source",), "from_data"))
        elif lanes_known and default_lane_width_m:
            width = lanes * float(default_lane_width_m)
            metadata["width_status"] = (f"ESTIMATED ({int(lanes)} lanes x {default_lane_width_m} m) "
                                        f"- {REQUIRES_REFERENCE}")
            log(f"  [WARN] {road_id}: width missing -> estimated {width} m from lanes ({REQUIRES_REFERENCE})")
        else:
            width = float(default_width_m)
            metadata["width_status"] = REQUIRES_REFERENCE
            log(f"  [WARN] {road_id}: width missing -> default {width} m ({REQUIRES_REFERENCE})")

        # Points: GeoJSON is [lon, lat, (ele)] ---------------------------------
        wgs84, local, missing_ele = [], [], 0
        for c in coords:
            lon, lat = float(c[0]), float(c[1])
            ele = float(c[2]) if len(c) > 2 and c[2] is not None else None
            if ele is None:
                missing_ele += 1
            wgs84.append((lat, lon, ele))
            local.append(georef.to_local(lat, lon, ele))

        if missing_ele == len(coords):
            metadata["elevation_status"] = UNKNOWN
        elif missing_ele:
            metadata["elevation_status"] = f"PARTIAL ({missing_ele}/{len(coords)} points UNKNOWN)"
            log(f"  [WARN] {road_id}: {missing_ele} points have no elevation -> z = 0")
        else:
            metadata["elevation_status"] = "from_data"

        local, wgs84 = _dedupe_consecutive(local, wgs84)
        if len(local) < 2:
            log(f"  [skip] {road_id}: all points collapse to one location")
            continue

        roads.append(RoadSpec(road_id, name, width, int(lanes), wgs84, local, metadata,
                              junctions=list(props.get("junctions") or [])))

    return roads


CROSS_SECTION_KEYS = ("curb_height_m", "curb_width_m", "sidewalk_left_m", "sidewalk_right_m",
                      "corner_radius_m", "side_road_default_width_m")


def apply_overrides(roads, overrides_path, log=print):
    """Apply data/roads/road_overrides.json: default cross-section for every
    road, then per-road values. A null value means "no override".

    Every value records where it came from in metadata["cross_section_source"].
    """
    with open(overrides_path, encoding="utf-8") as fh:
        overrides = json.load(fh)
    defaults = overrides.get("defaults", {})
    per_road = overrides.get("roads", {})

    for road in roads:
        entry = {k: v for k, v in per_road.get(road.road_id, {}).items() if v is not None}
        source = entry.get("source")
        if source:
            origin = (f"override ({source}, {entry.get('reference_date', UNKNOWN)}, "
                      f"confidence {entry.get('confidence', UNKNOWN)})")
        else:
            origin = f"override without source - {REQUIRES_REFERENCE}"

        sources = {}
        for key in CROSS_SECTION_KEYS:
            if key in entry:
                road.cross_section[key] = float(entry[key])
                sources[key] = origin
            else:
                road.cross_section[key] = float(defaults[key])
                sources[key] = f"default - {defaults.get('status', REQUIRES_REFERENCE)}"

        # Measured sidewalk widths for parts of the road: [[s0, s1, width_m, note?], ...]
        for key in ("sidewalk_left_segments", "sidewalk_right_segments"):
            if entry.get(key):
                road.cross_section[key] = [list(seg) for seg in entry[key]]
                sources[key] = f"{len(entry[key])} measured segment(s), {origin}"

        if "width_m" in entry:
            road.width_m = float(entry["width_m"])
            road.metadata["width_status"] = origin
            log(f"  [override] {road.road_id}: width {road.width_m} m ({origin})")

        offsets = entry.get("centerline_offset_m") or []
        if offsets:
            road.centerline_offsets = sorted([float(s), float(o)] for s, o in offsets)
            road.metadata["centerline_offset_status"] = (
                f"OSM centerline shifted by {road.centerline_offsets} ({origin})")
            log(f"  [override] {road.road_id}: centerline offset control points {road.centerline_offsets}")
        else:
            road.metadata["centerline_offset_status"] = "none (OSM centerline used as is)"

        if entry.get("lane_markings"):
            road.lane_markings = entry["lane_markings"]
            road.metadata["lane_markings_status"] = entry["lane_markings"].get("status", origin)

        road.metadata["cross_section_source"] = "; ".join(f"{k}: {v}" for k, v in sources.items())
        if "note" in entry:
            road.metadata["override_note"] = entry["note"]
