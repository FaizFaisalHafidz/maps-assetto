"""
building_data.py — Load building footprints (GeoJSON from osm_buildings.py),
convert to local metres, decide heights and landmark status.

Pure Python (no bpy).

Height priority (first available wins, status recorded on every building):
    1. override height_m                     -> "override (source, date, confidence)"
    2. override levels x level_height        -> "override levels ... ESTIMATED height"
    3. OSM height tag                        -> "OSM height tag"
    4. OSM building:levels x level_height    -> "ESTIMATED from OSM building:levels"
    5. placeholder_levels x level_height     -> "PLACEHOLDER - REQUIRES_REFERENCE"

Landmarks: override landmark=true, or OSM tags historic / heritage / wikidata,
tourism=museum|gallery|attraction, or a named place of worship.

Structures over the road (e.g. pedestrian bridges tagged building=*) need
min_height_m (override or OSM min_height); otherwise build_map skips any
footprint that overlaps a carriageway, so no wall is built across a road.
"""

import json
import re
from dataclasses import dataclass, field

REQUIRES_REFERENCE = "REQUIRES_REFERENCE"
LANDMARK_TOURISM = {"museum", "gallery", "attraction"}


@dataclass
class BuildingSpec:
    building_id: str
    name: str
    outer: list                 # [(x, y)] counter-clockwise, not closed
    holes: list                 # [[(x, y)]] clockwise
    tags: dict
    height_m: float
    height_status: str
    min_height_m: float = 0.0
    allow_road_overlap: bool = False   # override: build even if it overlaps a carriageway
    align_to_sidewalk: bool = False    # override: push the footprint away from the road
    facade_gap_m: float = 0.0          # extra distance kept from the sidewalk edge
    shift_xy: tuple = (0.0, 0.0)       # applied shift (set by building_generator)
    original_outer: list = None        # OSM footprint before any shift
    landmark: bool = False
    landmark_reason: str = ""
    metadata: dict = field(default_factory=dict)


def _number(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    if not m:
        return None
    number = float(m.group(0).replace(",", "."))
    return number * 0.3048 if "'" in str(value) or "ft" in str(value) else number


def _signed_area(ring):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))


def _clean_ring(lonlat_ring, georef, ccw):
    pts = []
    for lon, lat in (c[:2] for c in lonlat_ring):
        x, y, _ = georef.to_local(lat, lon)
        if not pts or abs(x - pts[-1][0]) + abs(y - pts[-1][1]) > 0.01:
            pts.append((x, y))
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) + abs(pts[0][1] - pts[-1][1]) <= 0.01:
        pts.pop()                                  # drop closing duplicate
    if len(pts) < 3:
        return None
    if (_signed_area(pts) > 0) != ccw:
        pts.reverse()
    return pts


def _landmark_reason(tags):
    reasons = [f"{k}={tags[k]}" for k in ("historic", "heritage", "wikidata") if k in tags]
    if tags.get("tourism") in LANDMARK_TOURISM:
        reasons.append(f"tourism={tags['tourism']}")
    if tags.get("amenity") == "place_of_worship" and tags.get("name"):
        reasons.append("named place_of_worship")
    return ", ".join(reasons)


def load_buildings(geojson_path, georef, overrides_path=None, log=print):
    with open(geojson_path, encoding="utf-8") as fh:
        data = json.load(fh)
    overrides = {"defaults": {}, "buildings": {}}
    if overrides_path:
        with open(overrides_path, encoding="utf-8") as fh:
            overrides = json.load(fh)
    d = overrides["defaults"]
    level_h = float(d.get("level_height_m", 3.5))
    placeholder_levels = float(d.get("placeholder_levels", 2))
    per_building = overrides.get("buildings", {})

    buildings, skipped = [], 0
    for feat in data.get("features", []):
        props = feat["properties"]
        if per_building.get(props.get("id"), {}).get("skip"):        # rebuilt in detail elsewhere (Braga slice, 2026-10-06)
            skipped += 1
            continue
        tags = props.get("osm_tags", {})
        rings = feat["geometry"]["coordinates"]
        outer = _clean_ring(rings[0], georef, ccw=True)
        if outer is None or abs(_signed_area(outer)) < 1.0:
            skipped += 1
            continue
        holes = [h for h in (_clean_ring(r, georef, ccw=False) for r in rings[1:]) if h]

        bid = props["id"]
        ov = {k: v for k, v in per_building.get(bid, {}).items() if v is not None}
        origin = (f"override ({ov['source']}, {ov.get('reference_date', 'UNKNOWN')}, "
                  f"confidence {ov.get('confidence', 'UNKNOWN')})" if ov.get("source")
                  else f"override without source - {REQUIRES_REFERENCE}")

        osm_height = _number(tags.get("height"))
        osm_levels = _number(tags.get("building:levels"))
        if "height_m" in ov:
            height, status = float(ov["height_m"]), origin
        elif "levels" in ov:
            height = float(ov["levels"]) * level_h
            status = f"levels from {origin}; height ESTIMATED ({ov['levels']:g} x {level_h} m)"
        elif osm_height:
            height, status = osm_height, "OSM height tag"
        elif osm_levels:
            height = osm_levels * level_h
            status = f"ESTIMATED from OSM building:levels ({osm_levels:g} x {level_h} m) - {REQUIRES_REFERENCE}"
        else:
            height = placeholder_levels * level_h
            status = f"PLACEHOLDER ({placeholder_levels:g} levels x {level_h} m) - {REQUIRES_REFERENCE}"

        reason = ", ".join(r for r in ("override landmark=true" if ov.get("landmark") else "",
                                       _landmark_reason(tags)) if r)
        min_height = ov.get("min_height_m", _number(tags.get("min_height")) or 0.0)
        meta = {
            "osm_id": f"{props.get('osm_type')}/{props.get('osm_id')}",
            "osm_version": str(props.get("osm_version")),
            "source": "OpenStreetMap (ODbL, (c) OpenStreetMap contributors)",
            "reference_date": props.get("osm_timestamp", "UNKNOWN"),
            "osm_data_timestamp": props.get("osm_data_timestamp", "UNKNOWN"),
            "building_type": tags.get("building", "UNKNOWN"),
            "osm_building_colour": tags.get("building:colour", "UNKNOWN"),
            "osm_roof_colour": tags.get("roof:colour", "UNKNOWN"),
            "osm_roof_shape": tags.get("roof:shape", "UNKNOWN"),
        }
        if ov.get("landmark_note"):
            meta["landmark_note"] = ov["landmark_note"]
        if ov.get("note"):
            meta["override_note"] = ov["note"]
        if ov.get("align_to_sidewalk"):
            meta["align_source"] = origin
        buildings.append(BuildingSpec(
            bid, tags.get("name", "UNKNOWN"), outer, holes, tags, height, status,
            min_height_m=float(min_height),
            allow_road_overlap=bool(ov.get("allow_road_overlap") or min_height > 0),
            align_to_sidewalk=bool(ov.get("align_to_sidewalk")),
            facade_gap_m=float(ov.get("facade_gap_m", 0.0)),
            original_outer=list(outer),
            landmark=bool(reason), landmark_reason=reason, metadata=meta))

    if skipped:
        log(f"  [WARN] {skipped} degenerate footprint(s) skipped (< 3 points or < 1 m2)")
    return buildings, d
