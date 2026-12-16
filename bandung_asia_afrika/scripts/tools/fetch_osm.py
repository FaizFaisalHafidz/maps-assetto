"""
fetch_osm.py — Download OSM road data via the Overpass API, archive the raw
response, and convert it to road GeoJSON.

Usage (Blender's Python works, no extra packages needed):
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/fetch_osm.py -- data/osm/asia_afrika_prototype.json

Re-convert an archived raw file without downloading:
    ... --python scripts/tools/fetch_osm.py -- data/osm/asia_afrika_prototype.json --raw data/references/osm/<file>.json

Every download is kept in data/references/osm/ with a UTC timestamp, so it is
always possible to see exactly which OSM state a road mesh came from.
"""

import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
sys.path.insert(0, SCRIPTS_DIR)

import osm_import  # noqa: E402

OVERPASS_URLS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
USER_AGENT = "bandung_asia_afrika-pipeline/0.1 (personal Assetto Corsa map project)"


def build_queries(config):
    """Two queries: the roads to build, and every highway connected to them
    (used to find junctions, e.g. where sidewalks must stop)."""
    s, w, n, e = config["bbox_south_west_north_east"]
    main = f"way{config['way_filter']}({s},{w},{n},{e})"
    # "out meta" keeps version/timestamp; ">;" pulls in every node of the ways.
    q_main = f"[out:json][timeout:90];{main};out meta;>;out skel qt;"
    q_connected = (f"[out:json][timeout:90];{main}->.main;node(w.main)->.n;"
                   f"way(bn.n)[\"highway\"];out meta;>;out skel qt;")
    return q_main, q_connected


STALE_AFTER_DAYS = 3


def warn_if_stale(data, url):
    """Overpass mirrors can lag behind OSM. Current conditions matter, so say
    loudly when the database snapshot is old (re-run later to refresh)."""
    stamp = data.get("osm3s", {}).get("timestamp_osm_base")
    if not stamp:
        return
    snapshot = datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    age = datetime.datetime.now(datetime.timezone.utc) - snapshot
    if age.days >= STALE_AFTER_DAYS:
        print(f"  WARNING: {url} returned an OSM snapshot from {stamp} ({age.days} days old). "
              f"Re-run later to get current data.")


def download(query, attempts=4):
    """POST an Overpass query. Retries busy servers (429/504) with backoff and
    alternates between public Overpass instances (same OSM data)."""
    body = urllib.parse.urlencode({"data": query}).encode("utf-8")
    last_error = None
    for attempt in range(attempts):
        url = OVERPASS_URLS[attempt % len(OVERPASS_URLS)]
        req = urllib.request.Request(url, data=body, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            warn_if_stale(data, url)
            return data
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            wait = 5 * (attempt + 1)
            print(f"  {url} failed ({exc}); retrying in {wait} s")
            time.sleep(wait)
    raise RuntimeError(f"Overpass download failed after {attempts} attempts: {last_error}")


def script_args():
    argv = sys.argv
    return argv[argv.index("--") + 1:] if "--" in argv else argv[1:]


def main():
    args = script_args()
    if not args:
        raise SystemExit("Usage: fetch_osm.py -- <config.json> [--raw <archived_raw.json>]")
    config_path = os.path.join(PROJECT_ROOT, args[0])
    with open(config_path, encoding="utf-8") as fh:
        config = json.load(fh)

    if "--raw" in args:
        raw_path = os.path.join(PROJECT_ROOT, args[args.index("--raw") + 1])
        print(f"Using archived raw data: {raw_path}")
    else:
        q_main, q_connected = build_queries(config)
        print(f"Overpass queries:\n  {q_main}\n  {q_connected}")
        raw = {"query_main": q_main, "query_connected": q_connected,
               "main": download(q_main), "connected": download(q_connected)}
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        raw_dir = os.path.join(PROJECT_ROOT, "data", "references", "osm")
        os.makedirs(raw_dir, exist_ok=True)
        raw_path = os.path.join(raw_dir, f"{config['name']}_{stamp}.json")
        with open(raw_path, "w", encoding="utf-8") as fh:
            json.dump(raw, fh, indent=1, ensure_ascii=False)
        print(f"Archived raw OSM data: {raw_path}")

    out_path = os.path.join(PROJECT_ROOT, config["output_geojson"])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    geojson = osm_import.convert_file(raw_path, out_path, config.get("description", ""))

    print(f"OSM data timestamp: {geojson['osm_data_timestamp']}")
    print(f"Wrote {len(geojson['features'])} road feature(s) to {out_path}")
    for f in geojson["features"]:
        p = f["properties"]
        print(f"  {p['id']}: {p['name']} | {p['highway']} oneway={p['oneway']} "
              f"lanes={p.get('lanes', 'UNKNOWN')} width={p.get('width', 'UNKNOWN')} | "
              f"{len(f['geometry']['coordinates'])} pts | ways {p['osm_way_ids']}")
        for j in p.get("junctions", []):
            print(f"      junction node {j['node_id']}: {j['other_name']} ({j['other_highway']}, "
                  f"way {j['other_way_id']}, bearing {j['branch_bearing_deg']:.0f} deg)")


if __name__ == "__main__":
    main()
