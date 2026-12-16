"""
fetch_osm_tiles.py: raw OSM data for the Kopo map from the OSM API (0.6 /map, tiled under the 50k-node limit) - used
while the public Overpass servers are down (2026-10-16). Writes data/osm/tiles/t_<i>_<j>.osm and merges them into
data/osm/kopo.osm (nodes / ways / relations de-duplicated by id).

    python scripts/fetch_osm_tiles.py [W S E N] [step_lon step_lat]
"""
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "osm")
UA = "KAI-map-research/1.0 (neoflashtech@gmail.com)"


def main():
    a = [float(x) for x in sys.argv[1:]]
    W, S, E, N = a[:4] if len(a) >= 4 else (107.545, -6.990, 107.595, -6.945)
    dx, dy = a[4:6] if len(a) >= 6 else (0.01, 0.009)
    os.makedirs(os.path.join(OUT, "tiles"), exist_ok=True)
    files = []
    i = 0
    x = W
    while x < E - 1e-9:
        j = 0
        y = S
        while y < N - 1e-9:
            f = os.path.join(OUT, "tiles", f"t_{i}_{j}.osm")
            ok = os.path.isfile(f) and os.path.getsize(f) > 1000
            if not ok:
                url = f"https://api.openstreetmap.org/api/0.6/map?bbox={x:.4f},{y:.4f},{min(x + dx, E):.4f},{min(y + dy, N):.4f}"
                for k in range(4):
                    try:
                        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()
                        open(f, "wb").write(data)
                        break
                    except Exception as e:                       # noqa: BLE001
                        print("retry", f, e)
                        time.sleep(5 * (k + 1))
                time.sleep(1)
            print("TILE", os.path.basename(f), os.path.getsize(f) if os.path.isfile(f) else 0, flush=True)
            files.append(f)
            y += dy
            j += 1
        x += dx
        i += 1
    seen, root = set(), ET.Element("osm", version="0.6", generator="fetch_osm_tiles")
    kinds = {"node": [], "way": [], "relation": []}
    for f in files:
        for e in ET.parse(f).getroot():
            if e.tag in kinds and (e.tag, e.get("id")) not in seen:
                seen.add((e.tag, e.get("id")))
                kinds[e.tag].append(e)
    for k in ("node", "way", "relation"):
        root.extend(kinds[k])
    ET.ElementTree(root).write(os.path.join(OUT, "kopo.osm"), encoding="utf-8", xml_declaration=True)
    print("MERGED", {k: len(v) for k, v in kinds.items()})


if __name__ == "__main__":
    main()
