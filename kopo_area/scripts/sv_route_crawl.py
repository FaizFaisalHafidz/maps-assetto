"""
sv_route_crawl.py: walk Street View neighbour links from a seed pano, keeping only panos within CORRIDOR m of the route
(data/widths/route.json, Kopo local frame); then for each check sample pick the newest pano and save a down-the-road
view + both kerb views (pitch -15) for width checks.

    python scripts/sv_route_crawl.py SEED_PANO
"""
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, r"D:/PROJECT/KAI/bandung_asia_afrika/scripts/tools")
from sv_crawl_aa import META, NEIGH, get  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "streetview")
O = (-6.9556, 107.5800)
C = math.cos(math.radians(O[0]))
CORRIDOR = 15.0
CHECK = (2, 6, 12, 20, 26, 33, 42, 53)
THUMB = ("https://streetviewpixels-pa.googleapis.com/v1/thumbnail?cb_client=maps_sv.tactile&w=1600&h=1000&pitch={p}"
         "&panoid={pid}&yaw={y}&thumbfov={f}")


def xy(lat, lon):
    return ((lon - O[1]) * 110574 * C, (lat - O[0]) * 110574)


def main():
    R = json.load(open(os.path.join(ROOT, "data", "widths", "route.json")))
    pl = R["polyline"]

    def dist(p):
        best = 1e9
        for a, b in zip(pl, pl[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy or 1e-9
            t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
            best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
        return best
    os.makedirs(OUT, exist_ok=True)
    cache = os.path.join(OUT, "panos_all.json")
    panos = json.load(open(cache)) if os.path.isfile(cache) else {}
    seen = set()
    todo = [sys.argv[1]] + [k for k, v in panos.items() if v["date"] >= "2022"]
    if "--pick-only" in sys.argv:
        todo = []
    while todo:
        pid = todo.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        try:
            txt = get(META.format(pid=pid)).decode("utf-8", "replace")
        except Exception as e:                                       # noqa: BLE001
            print("META fail", pid, e)
            continue
        date = re.search(r'"launch",\[\d+\]\],null,\[(20\d\d),(\d{1,2})\]', txt) or re.search(r'\[(20\d\d),(\d{1,2})\]', txt)
        for nid, lat, lon in NEIGH.findall(txt):
            p = xy(float(lat), float(lon))
            if nid == pid:
                panos[pid] = {"x": round(p[0], 1), "y": round(p[1], 1), "date": f"{date.group(1)}-{int(date.group(2)):02d}" if date else ""}
            elif nid not in seen and dist(p) < CORRIDOR and (not date or date.group(1) >= "2022"):
                todo.append(nid)                                    # expand only from recent captures (old ones fan out)
        if len(panos) % 50 == 0:
            json.dump(panos, open(cache, "w"))
            print("panos", len(panos), flush=True)
        time.sleep(0.25)
    json.dump(panos, open(cache, "w"), indent=0)
    print("PANOS", len(panos))
    for k in CHECK:
        s = R["samples"][k]
        cand = [(v["date"], -math.hypot(v["x"] - s["x"], v["y"] - s["y"]), pid) for pid, v in panos.items()
                if math.hypot(v["x"] - s["x"], v["y"] - s["y"]) < 30 and v["date"] >= "2024"]   # user: 2024 or newer only
        if not cand:
            print("NO PANO near sample", k)
            continue
        date, nd, pid = max(cand)
        for tag, dy, pitch, fov in (("ahead", 0, -8, 90), ("left", -90, -15, 90), ("right", 90, -15, 90)):
            f = os.path.join(OUT, f"s{k:02d}_{tag}.jpg")
            open(f, "wb").write(get(THUMB.format(p=-pitch, pid=pid, y=round((s["heading"] + dy) % 360, 1), f=fov)))
        print("CHECK", k, s.get("road"), pid, date, round(-nd, 1), "m from sample")


if __name__ == "__main__":
    main()
