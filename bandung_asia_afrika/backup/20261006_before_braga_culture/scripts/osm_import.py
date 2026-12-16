"""
osm_import.py — Convert raw OpenStreetMap JSON (Overpass "out meta") into
the road GeoJSON format read by road_data.py.

Pure Python (no bpy).

    - consecutive ways with identical road tags are merged head-to-tail into
      one polyline, so the road mesh has no seams at OSM way boundaries
    - every source way id / version / edit date is kept in the properties
    - only tags that exist are copied; nothing is filled in here
      (missing width is handled later by road_data.py and flagged)

OSM data (c) OpenStreetMap contributors, ODbL 1.0.
Attribution is required if the map is distributed.
"""

import json
import math

# Tags that must match for two ways to be merged into one road object.
MERGE_KEYS = ("name", "highway", "oneway", "lanes", "width", "surface", "layer", "bridge", "tunnel")


def _index_elements(osm):
    nodes, ways = {}, []
    for el in osm.get("elements", []):
        if el["type"] == "node":
            nodes[el["id"]] = (el["lat"], el["lon"])
        elif el["type"] == "way":
            ways.append(el)
    return nodes, ways


def _bearing_deg(a, b):
    """Approximate compass bearing (0 = North, 90 = East) from a to b (lat, lon)."""
    d_north = b[0] - a[0]
    d_east = (b[1] - a[1]) * math.cos(math.radians(a[0]))
    return math.degrees(math.atan2(d_east, d_north)) % 360.0


def find_junctions(chain, all_ways, nodes):
    """Every place where another highway way shares a node with this chain.

    One record per branch leaving the junction (a way passing through the
    node gives two branches). Nothing is filtered here; consumers decide
    which highway types matter (e.g. sidewalks ignore footways).
    """
    chain_ids = {w["id"] for w in chain}
    chain_nodes = set()
    for w in chain:
        chain_nodes.update(w["nodes"])

    junctions = []
    for other in all_ways:
        if other["id"] in chain_ids:
            continue
        tags = other.get("tags", {})
        seq = other["nodes"]
        for i, node_id in enumerate(seq):
            if node_id not in chain_nodes:
                continue
            for j in (i - 1, i + 1):
                if not 0 <= j < len(seq) or seq[j] not in nodes:
                    continue
                junctions.append({
                    "node_id": node_id,
                    "lat": nodes[node_id][0],
                    "lon": nodes[node_id][1],
                    "branch_lat": nodes[seq[j]][0],
                    "branch_lon": nodes[seq[j]][1],
                    "branch_bearing_deg": round(_bearing_deg(nodes[node_id], nodes[seq[j]]), 1),
                    "other_way_id": other["id"],
                    "other_name": tags.get("name", "UNKNOWN"),
                    "other_highway": tags.get("highway", "UNKNOWN"),
                    "other_lanes": tags.get("lanes"),
                    "other_width": tags.get("width"),
                    "other_oneway": tags.get("oneway"),
                })
    return junctions


def _merge_key(way):
    tags = way.get("tags", {})
    return tuple(tags.get(k) for k in MERGE_KEYS)


def build_chains(ways):
    """Group ways into head-to-tail chains. Returns list of lists of ways.

    A way is joined to the next only when exactly one way of the same group
    starts where it ends (and vice versa), so branches are never merged.
    """
    groups = {}
    for w in ways:
        groups.setdefault(_merge_key(w), []).append(w)

    chains = []
    for group in groups.values():
        starts, ends = {}, {}
        for w in group:
            starts.setdefault(w["nodes"][0], []).append(w)
            ends.setdefault(w["nodes"][-1], []).append(w)

        def successor(w):
            nxt = starts.get(w["nodes"][-1], [])
            if len(nxt) == 1 and len(ends.get(w["nodes"][-1], [])) == 1 and nxt[0] is not w:
                return nxt[0]
            return None

        has_predecessor = {id(successor(w)) for w in group if successor(w) is not None}
        used = set()
        # Start chains at ways without a predecessor; leftovers are loops.
        for w in sorted(group, key=lambda x: id(x) in has_predecessor):
            if id(w) in used:
                continue
            chain = [w]
            used.add(id(w))
            nxt = successor(w)
            while nxt is not None and id(nxt) not in used:
                chain.append(nxt)
                used.add(id(nxt))
                nxt = successor(nxt)
            chains.append(chain)
    return chains


def chain_to_feature(chain, nodes, data_timestamp, all_ways=()):
    node_ids = list(chain[0]["nodes"])
    for w in chain[1:]:
        node_ids += w["nodes"][1:]  # shared node not repeated

    missing = [n for n in node_ids if n not in nodes]
    if missing:
        raise ValueError(f"OSM data incomplete: {len(missing)} node(s) missing, e.g. {missing[:3]}")

    tags = chain[0].get("tags", {})
    edit_dates = sorted(w.get("timestamp", "UNKNOWN") for w in chain)
    props = {
        "id": f"OSM_{chain[0]['id']}",           # first way; all ids in osm_way_ids
        "name": tags.get("name", "UNKNOWN"),
        "highway": tags.get("highway", "UNKNOWN"),
        "oneway": tags.get("oneway", "UNKNOWN"),
        "surface": tags.get("surface", "UNKNOWN"),
        "source": "OpenStreetMap (ODbL, (c) OpenStreetMap contributors)",
        "reference_date": edit_dates[-1],        # most recent edit of these ways
        "osm_data_timestamp": data_timestamp,    # when the data was downloaded
        "confidence": "medium (OSM geometry, not yet checked against imagery)",
        "osm_way_ids": ",".join(str(w["id"]) for w in chain),
        "osm_way_versions": ",".join(str(w.get("version", "?")) for w in chain),
    }
    if "lanes" in tags:
        props["lanes"] = tags["lanes"]
    if "width" in tags:
        props["width"] = tags["width"]
        props["width_source"] = "OSM width tag"

    props["junctions"] = find_junctions(chain, all_ways, nodes)

    coords = [[nodes[n][1], nodes[n][0]] for n in node_ids]  # GeoJSON: [lon, lat]
    return {"type": "Feature", "properties": props,
            "geometry": {"type": "LineString", "coordinates": coords}}


def osm_json_to_geojson(osm, description=""):
    """osm: either a plain Overpass response (roads only), or
    {"main": <roads to build>, "connected": <highways sharing their nodes>}."""
    main = osm.get("main", osm)
    nodes, ways = _index_elements(main)
    all_ways = {w["id"]: w for w in ways}
    if "connected" in osm:
        c_nodes, c_ways = _index_elements(osm["connected"])
        nodes.update(c_nodes)
        for w in c_ways:
            all_ways.setdefault(w["id"], w)
    data_timestamp = main.get("osm3s", {}).get("timestamp_osm_base", "UNKNOWN")
    chains = build_chains(ways)
    features = [chain_to_feature(c, nodes, data_timestamp, all_ways.values()) for c in chains]
    features.sort(key=lambda f: f["properties"]["id"])
    return {
        "type": "FeatureCollection",
        "description": description,
        "osm_data_timestamp": data_timestamp,
        "attribution": "(c) OpenStreetMap contributors, ODbL 1.0",
        "features": features,
    }


def convert_file(raw_path, out_path, description=""):
    with open(raw_path, encoding="utf-8") as fh:
        osm = json.load(fh)
    geojson = osm_json_to_geojson(osm, description)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(geojson, fh, indent=2, ensure_ascii=False)
    return geojson
