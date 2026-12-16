"""
fetch_osm_buildings.py — Download OSM building footprints (ways + multipolygon
relations) via Overpass, archive the raw response, convert to GeoJSON.

Usage:
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/fetch_osm_buildings.py -- data/osm/asia_afrika_buildings.json

Re-convert an archived raw file without downloading:
    ... -- data/osm/asia_afrika_buildings.json --raw data/references/osm/<file>.json
"""

import collections
import datetime
import json
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.dirname(TOOLS_DIR)
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
sys.path.insert(0, SCRIPTS_DIR)
sys.path.insert(0, TOOLS_DIR)

import osm_buildings  # noqa: E402
from fetch_osm import download, script_args  # noqa: E402


def build_query(config):
    s, w, n, e = config["bbox_south_west_north_east"]
    bbox = f"({s},{w},{n},{e})"
    return (f"[out:json][timeout:120];"
            f"(way[\"building\"]{bbox};relation[\"building\"][\"type\"=\"multipolygon\"]{bbox};);"
            f"out meta;>;out skel qt;")


def main():
    args = script_args()
    if not args:
        raise SystemExit("Usage: fetch_osm_buildings.py -- <config.json> [--raw <archived_raw.json>]")
    with open(os.path.join(PROJECT_ROOT, args[0]), encoding="utf-8") as fh:
        config = json.load(fh)

    if "--raw" in args:
        raw_path = os.path.join(PROJECT_ROOT, args[args.index("--raw") + 1])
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

    out_path = os.path.join(PROJECT_ROOT, config["output_geojson"])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    geojson = osm_buildings.convert_file(raw_path, out_path, config.get("description", ""))

    feats = geojson["features"]
    tag_count = collections.Counter()
    for f in feats:
        for k in ("height", "building:levels", "min_height", "roof:shape", "name", "historic",
                  "heritage", "wikidata", "building:colour", "roof:colour", "building:part"):
            if k in f["properties"]["osm_tags"]:
                tag_count[k] += 1
    print(f"OSM data timestamp: {geojson['osm_data_timestamp']}")
    print(f"Wrote {len(feats)} building feature(s) to {out_path}")
    print("Tag coverage: " + ", ".join(f"{k}={v}" for k, v in tag_count.most_common()))
    types = collections.Counter(f["properties"]["osm_tags"].get("building") for f in feats)
    print("building=* values: " + ", ".join(f"{k}:{v}" for k, v in types.most_common(12)))


if __name__ == "__main__":
    main()
