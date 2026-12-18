"""
mohtoha_refs.py: private Street View references for Gerbang Tol Moh. Toha (lane counts, canopy, plaza) (user 2026-12-16
"Boleh, unduh"). Crawl: best-first from the GT Kopo pano along the toll ways (OSM motorway / motorway_link) toward the gate.

    python scripts/mohtoha_refs.py  -> data/streetview/mohtoha/<view>.jpg + views.json
"""
import heapq
import json
import math
import os
import time
import xml.etree.ElementTree as ET

import gt2_refs as r

OUT = os.path.join(r.ROOT, "data", "streetview", "mohtoha")
GOAL = (3200.0, -140.0)
# name: (point the pano must be near, compass yaw, pitch, fov). Entry carriageway runs west (OSM 576544625, booth 3193),
# exit carriageway east (1246217322, booth 3267).
VIEWS = {
    "in_approach": ((3240, -140), 262, 5, 90), "in_close": ((3215, -143), 262, 12, 100), "in_back": ((3150, -152), 82, 8, 90),
    "out_approach": ((3222, -118), 68, 5, 90), "out_close": ((3245, -110), 68, 12, 100), "out_back": ((3300, -92), 248, 8, 90),
    "plaza_across": ((3230, -128), 340, 5, 100), "akses_down": ((3050, -183), 232, 0, 90), "akses_up": ((2960, -255), 45, 0, 90),
    "flyover": ((2878, -470), 185, 5, 90),
}


def corridor():
    pls = []
    for f in ("kopo.osm", "mohtoha.osm"):
        root = ET.parse(os.path.join(r.ROOT, "data", "osm", f)).getroot()
        nd = {n.get("id"): r.xy(float(n.get("lat")), float(n.get("lon"))) for n in root.findall("node")}
        for w in root.findall("way"):
            t = {x.get("k"): x.get("v") for x in w.findall("tag")}
            if t.get("highway") in ("motorway", "motorway_link"):
                pl = [nd[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nd]
                if pl and -700 <= min(p[0] for p in pl) and max(p[0] for p in pl) <= 3400:
                    pls.append(pl)
    return pls + [r.ENTRY]


def main():
    os.makedirs(OUT, exist_ok=True)
    CORR = corridor()
    near = lambda p: min(r.seg_dist(p, pl) for pl in CORR) < 25
    cache = os.path.join(OUT, "panos_all.json")
    panos = json.load(open(cache)) if os.path.isfile(cache) else {}
    seen, todo, n = set(), [(0.0, r.SEED)], 0
    while todo and n < 1400:                                         # ponytail: ~10 KB metadata per request
        _, pid = heapq.heappop(todo)
        if pid in seen:
            continue
        seen.add(pid)
        n += 1
        try:
            txt = r.get(r.META.format(pid=pid)).decode("utf-8", "replace")
        except Exception as e:                                       # noqa: BLE001
            print("META fail", pid, e)
            continue
        date = (r.re.search(r'"launch",\[\d+\]\],null,\[(20\d\d),(\d{1,2})\]', txt)
                or r.re.search(r'\[(20\d\d),(\d{1,2})\]', txt))
        for nid, lat, lon in r.NEIGH.findall(txt):
            p = r.xy(float(lat), float(lon))
            if nid == pid:
                panos[pid] = {"x": round(p[0], 1), "y": round(p[1], 1),
                              "date": f"{date.group(1)}-{int(date.group(2)):02d}" if date else ""}
            elif nid not in seen and near(p):
                heapq.heappush(todo, (math.dist(p, GOAL), nid))
        if n % 50 == 0:
            print("crawl", n, "nearest", round(min(math.dist((v["x"], v["y"]), GOAL) for v in panos.values())), flush=True)
        # stop once every view spot has a pano close by
        if all(any(math.dist((v["x"], v["y"]), pt) < 12 for v in panos.values()) for pt, *_ in VIEWS.values()):
            break
        time.sleep(0.2)
    json.dump(panos, open(cache, "w"), indent=0)
    print("PANOS", len(panos), "requests", n, flush=True)
    meta = {}
    for name, (pt, yaw, pitch, fov) in VIEWS.items():
        cand = [(v["date"] >= "2024", v["date"], -math.dist((v["x"], v["y"]), pt), pid) for pid, v in panos.items()
                if math.dist((v["x"], v["y"]), pt) < 15]
        if not cand:
            print("NO PANO", name)
            continue
        _, date, nd_, pid = max(cand)
        f = os.path.join(OUT, name + ".jpg")
        if not os.path.isfile(f):
            open(f, "wb").write(r.get(r.THUMB.format(p=pitch, pid=pid, y=yaw, f=fov)))
            time.sleep(0.3)
        meta[name] = {"pano": pid, "date": date, "pano_xy": [panos[pid]["x"], panos[pid]["y"]], "yaw": yaw, "pitch": pitch}
        print(name, pid, date, round(-nd_, 1), "m", os.path.getsize(f), flush=True)
    json.dump(meta, open(os.path.join(OUT, "views.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
