"""
fetch_osm_props.py — Download OSM point objects (signals, lamps, crossings,
street furniture ...) via Overpass, archive the raw response, convert to a
GeoJSON of Point features (all OSM tags kept, nothing interpreted).

Usage:
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/fetch_osm_props.py -- data/osm/asia_afrika_props.json
Re-convert an archived raw file:
    ... -- data/osm/asia_afrika_props.json --raw data/references/osm/<file>.json
"""

import collections
import datetime
import json
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.dirname(TOOLS_DIR)
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
sys.path.insert(0, TOOLS_DIR)

from fetch_osm import download, script_args  # noqa: E402


def build_query(config):
    s, w, n, e = config["bbox_south_west_north_east"]
    bbox = f"({s},{w},{n},{e})"
    parts = "".join(f"{sel}{bbox};" for sel in config["selectors"])
    return f"[out:json][timeout:120];({parts});out meta;"


def to_geojson(osm, description=""):
    stamp = osm.get("osm3s", {}).get("timestamp_osm_base", "UNKNOWN")
    feats = []
    for el in osm.get("elements", []):
        if el["type"] != "node":
            continue
        feats.append({
            "type": "Feature",
            "properties": {"id": f"n{el['id']}", "osm_id": el["id"], "osm_version": el.get("version"),
                           "osm_timestamp": el.get("timestamp", "UNKNOWN"), "osm_data_timestamp": stamp,
                           "osm_tags": el.get("tags", {})},
            "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]},
        })
    feats.sort(key=lambda f: f["properties"]["id"])
    return {"type": "FeatureCollection", "description": description, "osm_data_timestamp": stamp,
            "attribution": "(c) OpenStreetMap contributors, ODbL 1.0", "features": feats}


def main():
    args = script_args()
    if not args:
        raise SystemExit("Usage: fetch_osm_props.py -- <config.json> [--raw <archived_raw.json>]")
    with open(os.path.join(PROJECT_ROOT, args[0]), encoding="utf-8") as fh:
        config = json.load(fh)

    if "--raw" in args:
        with open(os.path.join(PROJECT_ROOT, args[args.index("--raw") + 1]), encoding="utf-8") as fh:
            osm = json.load(fh)
    else:
        query = build_query(config)
        print(f"Overpass query:\n  {query}")
        osm = download(query)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        raw_dir = os.path.join(PROJECT_ROOT, "data", "references", "osm")
        os.makedirs(raw_dir, exist_ok=True)
        raw_path = os.path.join(raw_dir, f"{config['name']}_{stamp}.json")
        with open(raw_path, "w", encoding="utf-8") as fh:
            json.dump({"query": query, **osm}, fh, ensure_ascii=False)
        print(f"Archived raw OSM data: {raw_path}")

    geojson = to_geojson(osm, config.get("description", ""))
    out_path = os.path.join(PROJECT_ROOT, config["output_geojson"])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(geojson, fh, ensure_ascii=False, indent=1)

    kinds = collections.Counter()
    for f in geojson["features"]:
        t = f["properties"]["osm_tags"]
        key = next((f"{k}={t[k]}" for k in ("highway", "traffic_sign", "amenity", "barrier", "man_made",
                                             "advertising", "power", "emergency", "tourism", "historic",
                                             "natural") if k in t), "other")
        kinds[key] += 1
    print(f"OSM data timestamp: {geojson['osm_data_timestamp']}")
    print(f"Wrote {len(geojson['features'])} point(s) to {out_path}")
    print("  " + ", ".join(f"{k}: {v}" for k, v in kinds.most_common()))


if __name__ == "__main__":
    main()
