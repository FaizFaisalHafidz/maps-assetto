"""
sidewalk_generator.py — Curbs and sidewalks along a road, with gaps at
junctions with other car roads.

Pure Python (no bpy); objects are created by build_map.py.

Cross-section per side (left side shown, right side is mirrored):

          sidewalk top (z + curb_h)
      curb  ______________________
     ___|  |                      |  <- skirt (hides terrain seams)
    road   w/2  w/2+curb_w        w/2+curb_w+sidewalk

Gaps: a junction branch creates a gap on the side it leaves from when
    - the other way is a car road (CAR_HIGHWAYS); driveways ("service") and
      footways keep the sidewalk continuous (dropped curbs come later), and
    - it meets the road at more than ~30 deg (not a continuation/merge).
    Gap length = side road width / sin(angle) + 2 * corner radius.
    Side road width: OSM width > lanes x lane width > default; all but the
    first are ESTIMATES (REQUIRES_REFERENCE).
"""

import math
import re

from road_generator import (cumulative_distances, extrude_profile, merge_geometries,
                            project_onto_polyline, slice_polyline)

CAR_HIGHWAYS = {
    "motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
    "living_street", "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link",
}
MIN_JUNCTION_SIN = 0.5      # ignore branches within ~30 deg of the road direction
SKIRT_M = 0.5               # vertical skirt below the sidewalk outer edge
MIN_PIECE_M = 0.5           # drop sidewalk pieces shorter than this


def _number(value):
    if value is None:
        return None
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    return float(m.group(0).replace(",", ".")) if m else None


def side_road_width(junction, cross_section, lane_width_m):
    """(width, status) of the side road at a junction."""
    width = _number(junction.get("other_width"))
    if width:
        return width, "OSM width tag"
    lanes = _number(junction.get("other_lanes"))
    if lanes and lane_width_m:
        return lanes * lane_width_m, f"ESTIMATED ({lanes:g} lanes x {lane_width_m} m) - REQUIRES_REFERENCE"
    return cross_section["side_road_default_width_m"], "DEFAULT - REQUIRES_REFERENCE"


def junction_gaps(road, centerline, georef, lane_width_m=None, node_tolerance_m=0.5):
    """Return ({"L": [...], "R": [...]}, report_lines). Each gap is a dict
    with s0, s1 (along-distance, metres), name and status.
    node_tolerance_m: how far an OSM junction node may be from the centerline
    (larger when the centerline was shifted by a measured offset)."""
    cs = road.cross_section
    half = road.width_m / 2.0
    gaps = {"L": [], "R": []}
    report = []

    for j in road.junctions:
        label = f"{j.get('other_name', 'UNKNOWN')} ({j.get('other_highway')}, way {j.get('other_way_id')})"
        if j.get("other_highway") not in CAR_HIGHWAYS:
            continue
        jx, jy, _ = georef.to_local(j["lat"], j["lon"])
        bx, by, _ = georef.to_local(j["branch_lat"], j["branch_lon"])
        s, lateral, seg_dir = project_onto_polyline(centerline, (jx, jy))
        if abs(lateral) > node_tolerance_m:
            report.append(f"    [skip] {label}: junction node {abs(lateral):.2f} m off the centerline")
            continue
        blen = math.hypot(bx - jx, by - jy)
        if blen < 1e-6:
            continue
        b = ((bx - jx) / blen, (by - jy) / blen)
        sin = seg_dir[0] * b[1] - seg_dir[1] * b[0]     # > 0: branch leaves to the left
        cos = seg_dir[0] * b[0] + seg_dir[1] * b[1]
        if abs(sin) < MIN_JUNCTION_SIN:
            report.append(f"    [skip] {label}: angle {math.degrees(math.asin(min(1.0, abs(sin)))):.0f} deg "
                          f"(continuation / merge, no gap)")
            continue

        side = "L" if sin > 0 else "R"
        width, status = side_road_width(j, cs, lane_width_m)
        centre = s + half * cos / abs(sin)          # where the side road crosses the sidewalk line
        half_len = (width / 2.0) / abs(sin) + cs["corner_radius_m"]
        gaps[side].append({"s0": centre - half_len, "s1": centre + half_len,
                           "name": label, "status": f"side road width {width:g} m: {status}"})
        report.append(f"    [gap {side}] {label}: s = {centre - half_len:.1f} .. {centre + half_len:.1f} m "
                      f"(width {width:g} m, {status})")

    for side in gaps:
        gaps[side] = _merge_intervals(gaps[side])
    return gaps, report


def _merge_intervals(gaps):
    merged = []
    for g in sorted(gaps, key=lambda g: g["s0"]):
        if merged and g["s0"] <= merged[-1]["s1"]:
            merged[-1]["s1"] = max(merged[-1]["s1"], g["s1"])
            merged[-1]["name"] += " + " + g["name"]
        else:
            merged.append(dict(g))
    return merged


def kept_intervals(length, gaps):
    """Complement of the gaps inside [0, length]."""
    pieces, start = [], 0.0
    for g in gaps:
        if g["s0"] > start:
            pieces.append((start, min(g["s0"], length)))
        start = max(start, g["s1"])
    if start < length:
        pieces.append((start, length))
    return [(a, b) for a, b in pieces if b - a >= MIN_PIECE_M]


def _profiles(side, half, curb_w, curb_h, walk_w):
    """(curb_profile, sidewalk_profile) ordered by increasing offset."""
    inner, outer = half + curb_w, half + curb_w + walk_w
    if side == "L":
        curb = [(half, 0.0), (half, curb_h), (inner, curb_h)]
        walk = [(inner, 0.0), (inner, curb_h), (outer, curb_h), (outer, curb_h - SKIRT_M)]
    else:
        curb = [(-inner, curb_h), (-half, curb_h), (-half, 0.0)]
        walk = [(-outer, curb_h - SKIRT_M), (-outer, curb_h), (-inner, curb_h), (-inner, 0.0)]
    return curb, walk


SIDE_KEYS = (("L", "sidewalk_left_m"), ("R", "sidewalk_right_m"))


def walk_segments(cs, width_key):
    """Measured per-segment widths for one side: [(s0, s1, width)]."""
    return [(float(a), float(b), float(w)) for a, b, w, *_ in cs.get(width_key.replace("_m", "_segments"), [])]


def _split_at_segments(pieces, segments, default_w):
    """Split kept pieces where the sidewalk width changes. -> [(s0, s1, w)]"""
    out = []
    for a, b in pieces:
        cuts = sorted({a, b} | {c for s0, s1, _ in segments for c in (s0, s1) if a < c < b})
        for c0, c1 in zip(cuts, cuts[1:]):
            mid = (c0 + c1) / 2
            w = next((w for s0, s1, w in segments if s0 <= mid <= s1), default_w)
            if w > 0 and c1 - c0 >= MIN_PIECE_M:
                out.append((c0, c1, w))
    return out


def build_sidewalks(road, centerline, gaps, uv_tile_m=1.0):
    """Curb + sidewalk geometry per side. Width per piece comes from the
    measured segments (sidewalk_*_segments) or the side's default width;
    where the width changes the sidewalk is closed with end caps (a step).

    Returns {side: {"curb": geometry, "sidewalk": geometry, "pieces": [(s0, s1, w)],
                    "outlines": [[(x, y)], ...]}} for sides with a sidewalk.
    """
    cs = road.cross_section
    half = road.width_m / 2.0
    length = cumulative_distances(centerline)[-1]
    result = {}
    for side, width_key in SIDE_KEYS:
        segments = walk_segments(cs, width_key)
        if cs[width_key] <= 0 and not segments:
            continue
        pieces = _split_at_segments(kept_intervals(length, gaps.get(side, [])), segments, cs[width_key])
        curbs, walks, outlines = [], [], []
        for s0, s1, walk_w in pieces:
            curb_p, walk_p = _profiles(side, half, cs["curb_width_m"], cs["curb_height_m"], walk_w)
            outer = half + cs["curb_width_m"] + walk_w
            lo, hi = (half, outer) if side == "L" else (-outer, -half)   # curb + sidewalk footprint
            pts = slice_polyline(centerline, s0, s1)
            caps = dict(cap_start=s0 > 1e-6, cap_end=s1 < length - 1e-6)
            curbs.append(extrude_profile(pts, curb_p, uv_tile_m, **caps))
            walks.append(extrude_profile(pts, walk_p, uv_tile_m, **caps))
            # Outline of the footprint (for KML checks): col 0 forward, col 1 back
            strip = extrude_profile(pts, [(lo, 0.0), (hi, 0.0)])
            v = strip["verts"]
            outlines.append([v[i][:2] for i in range(0, len(v), 2)] +
                            [v[i][:2] for i in range(len(v) - 1, 0, -2)])
        if pieces:
            result[side] = {"curb": merge_geometries(curbs), "sidewalk": merge_geometries(walks),
                            "pieces": pieces, "outlines": outlines}
    return result


def paved_layout(road, gaps):
    """Per-side description used by terrain, buildings and props
    (query it with spatial.paved_edge_at / sidewalk_height_at)."""
    cs = road.cross_section
    half = road.width_m / 2.0
    layout = {}
    for side, width_key in SIDE_KEYS:
        walk = cs[width_key]
        segments = walk_segments(cs, width_key)
        has_any = walk > 0 or any(w > 0 for _, _, w in segments)
        layout[side] = {
            "road_edge": half,
            "curb_width": cs["curb_width_m"],
            "curb_height": cs["curb_height_m"],
            "default_walk": walk,
            "walk_segments": segments,
            # defaults, kept for simple consumers / reports
            "paved_edge": half + cs["curb_width_m"] + walk if walk > 0 else half,
            "sidewalk_height": cs["curb_height_m"] if walk > 0 else 0.0,
            "gaps": [(g["s0"], g["s1"]) for g in gaps.get(side, [])] if has_any else [],
        }
    return layout
