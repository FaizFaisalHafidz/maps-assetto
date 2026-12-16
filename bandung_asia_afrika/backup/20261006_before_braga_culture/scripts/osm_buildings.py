"""
osm_buildings.py — Convert raw OpenStreetMap building data (Overpass
"out meta") into a building GeoJSON (one Polygon feature per building part).

Pure Python (no bpy).

    - closed ways tagged building=*            -> one polygon
    - multipolygon relations tagged building=* -> rings assembled from member
      ways (split ways are joined end to end), holes = inner rings
      (a relation with several outer rings becomes several features)
    - a way that is the outer ring of a building relation is skipped as a
      separate building, so it is not built twice
    - every OSM tag is kept under "osm_tags" (nothing is interpreted here)

OSM data (c) OpenStreetMap contributors, ODbL 1.0.
"""

import json


def _index(osm):
    nodes, ways, relations = {}, {}, []
    for el in osm.get("elements", []):
        if el["type"] == "node":
            nodes[el["id"]] = (el["lat"], el["lon"])
        elif el["type"] == "way":
            ways[el["id"]] = el
        elif el["type"] == "relation":
            relations.append(el)
    return nodes, ways, relations


def _point_in_ring(pt, ring):
    x, y = pt
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def assemble_rings(node_lists):
    """Join open node sequences end-to-end into closed rings.
    Returns (rings, leftovers) where rings are closed node-id lists."""
    pending = [list(n) for n in node_lists if len(n) >= 2]
    rings, leftovers = [], []
    while pending:
        ring = pending.pop(0)
        changed = True
        while ring[0] != ring[-1] and changed:
            changed = False
            for i, seq in enumerate(pending):
                if seq[0] == ring[-1]:
                    ring += seq[1:]
                elif seq[-1] == ring[-1]:
                    ring += seq[::-1][1:]
                elif seq[-1] == ring[0]:
                    ring = seq[:-1] + ring
                elif seq[0] == ring[0]:
                    ring = seq[::-1][:-1] + ring
                else:
                    continue
                pending.pop(i)
                changed = True
                break
        (rings if ring[0] == ring[-1] and len(ring) >= 4 else leftovers).append(ring)
    return rings, leftovers


def _feature(fid, outer, holes, element, data_timestamp):
    tags = element.get("tags", {})
    return {
        "type": "Feature",
        "properties": {
            "id": fid,
            "osm_type": element["type"],
            "osm_id": element["id"],
            "osm_version": element.get("version"),
            "osm_timestamp": element.get("timestamp", "UNKNOWN"),
            "osm_data_timestamp": data_timestamp,
            "osm_tags": tags,
        },
        "geometry": {"type": "Polygon", "coordinates": [outer] + holes},
    }


def osm_to_geojson(osm, description="", log=print):
    nodes, ways, relations = _index(osm)
    data_timestamp = osm.get("osm3s", {}).get("timestamp_osm_base", "UNKNOWN")

    def coords(node_ids):
        return [[nodes[n][1], nodes[n][0]] for n in node_ids]   # [lon, lat]

    features, used_as_outer = [], set()

    for rel in relations:
        tags = rel.get("tags", {})
        if tags.get("type") != "multipolygon" or "building" not in tags:
            continue
        members = [m for m in rel.get("members", []) if m["type"] == "way" and m["ref"] in ways]
        outer_ids = [m["ref"] for m in members if m.get("role") in ("outer", "")]
        inner_ids = [m["ref"] for m in members if m.get("role") == "inner"]
        used_as_outer.update(outer_ids)
        outers, bad_o = assemble_rings([ways[i]["nodes"] for i in outer_ids])
        inners, bad_i = assemble_rings([ways[i]["nodes"] for i in inner_ids])
        if bad_o or bad_i:
            log(f"  [WARN] relation {rel['id']}: {len(bad_o) + len(bad_i)} unclosed ring(s) skipped")
        outer_c = [coords(r) for r in outers]
        inner_c = [coords(r) for r in inners]
        for k, outer in enumerate(outer_c):
            holes = [h for h in inner_c if _point_in_ring(h[0], outer)]
            fid = f"r{rel['id']}" + (f"_{k}" if len(outer_c) > 1 else "")
            features.append(_feature(fid, outer, holes, rel, data_timestamp))

    skipped_open = 0
    for way in ways.values():
        tags = way.get("tags", {})
        if "building" not in tags or way["id"] in used_as_outer:
            continue
        if way["nodes"][0] != way["nodes"][-1] or len(way["nodes"]) < 4:
            skipped_open += 1
            continue
        if any(n not in nodes for n in way["nodes"]):
            log(f"  [WARN] way {way['id']}: missing nodes, skipped")
            continue
        features.append(_feature(f"w{way['id']}", coords(way["nodes"]), [], way, data_timestamp))
    if skipped_open:
        log(f"  [WARN] {skipped_open} unclosed building way(s) skipped")

    features.sort(key=lambda f: f["properties"]["id"])
    return {
        "type": "FeatureCollection",
        "description": description,
        "osm_data_timestamp": data_timestamp,
        "attribution": "(c) OpenStreetMap contributors, ODbL 1.0",
        "features": features,
    }


def convert_file(raw_path, out_path, description="", log=print):
    with open(raw_path, encoding="utf-8") as fh:
        osm = json.load(fh)
    geojson = osm_to_geojson(osm, description, log)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(geojson, fh, ensure_ascii=False)
    return geojson
