"""
akses_refs.py: private Street View references for every building seen from the toll access road (GT Kopo -> Kopo Sayati
T; user 2026-12-17: "bangunan apapun ... semirip mungkin satu persatu", download approved).

    python3 scripts/akses_refs.py
        for each OSM building within 25 m of the exit / entry carriageways (+ the hand-traced showroom and glass block)
        pick the newest pano on the road 8-45 m away, aim at the footprint and save
        -> data/streetview/akses/<id>[_b].jpg + refs.json (pano, date, xy, yaw, fov)
"""
import json
import math
import os
import time
import xml.etree.ElementTree as ET

from gt2_refs import THUMB, get, seg_dist, O, C, ROOT

ROADS = [[(213, -179), (198, -139), (168, -119), (153, -108), (134, -95), (101, -74), (28, -28), (8, -15), (-9, -1),
          (-31, 20), (-59, 41)],
         [(-59, 41), (-9, -1), (28, -28), (100.3, -51.2), (118.7, -58.6), (140, -72.5), (167.1, -97.6), (181.1, -108.6),
          (208.9, -129.6), (236.8, -154)]]
EXTRA = {"showroom": [(250.4, -168.9), (273.6, -140.5), (281.4, -146.8), (258.1, -175.2)],
         "glass": [(242.1, -174.1), (249.4, -171.0), (253.6, -182.5), (246.3, -185.2)]}


def main():
    out = os.path.join(ROOT, "data", "streetview", "akses")
    os.makedirs(out, exist_ok=True)
    r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
    nd = {n.get("id"): ((float(n.get("lon")) - O[1]) * 110574 * C, (float(n.get("lat")) - O[0]) * 110574)
          for n in r.findall("node")}
    A = json.load(open(os.path.join(ROOT, "data", "akses", "sat_analysis.json")))["buildings"]
    rd = lambda p: min(seg_dist(p, R) for R in ROADS)
    tg = dict(EXTRA)
    for w in r.findall("way"):
        ring = [nd[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nd]
        if w.get("id") in A and ring and min(rd(p) for p in ring) < 25:
            tg[w.get("id")] = ring[:-1] if ring[0] == ring[-1] else ring
    panos = {}
    for f in ("junction", "gt2"):
        panos.update(json.load(open(os.path.join(ROOT, "data", "streetview", f, "panos_all.json"))))
    panos = {k: v for k, v in panos.items() if rd((v["x"], v["y"])) < 8 and v["date"]}
    refs = json.load(open(os.path.join(out, "refs.json"))) if os.path.isfile(os.path.join(out, "refs.json")) else {}
    for bid, ring in tg.items():
        c = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
        ext = max(math.dist(a, b) for a in ring for b in ring)
        aims = [("", c)] if ext < 22 else [("", ring[max(range(len(ring)), key=lambda k: -math.dist(ring[k], ring[0]) * 0)]),
                                          ("_b", c)]
        if ext >= 22:                                               # long building: both halves
            far = max(ring, key=lambda p: math.dist(p, ring[0]))
            aims = [("", ((ring[0][0] + c[0]) / 2, (ring[0][1] + c[1]) / 2)), ("_b", ((far[0] + c[0]) / 2, (far[1] + c[1]) / 2))]
        for tag, p in aims:
            cand = [(v["date"] >= "2024", v["date"], -abs(math.dist((v["x"], v["y"]), p) - 20), pid) for pid, v in panos.items()
                    if 8 < math.dist((v["x"], v["y"]), p) < 45]
            if not cand:
                print("NO PANO", bid, [round(x) for x in p])
                continue
            _, date, _, pid = max(cand)
            v = panos[pid]
            d = math.dist((v["x"], v["y"]), p)
            yaw = math.degrees(math.atan2(p[0] - v["x"], p[1] - v["y"])) % 360
            fov = max(50, min(100, round(2 * math.degrees(math.atan(min(ext, 22) / 2 / d)) + 20)))
            f = os.path.join(out, f"{bid}{tag}.jpg")
            if not os.path.isfile(f):
                open(f, "wb").write(get(THUMB.format(p=6, pid=pid, y=round(yaw, 1), f=fov)))
                time.sleep(0.3)
            refs[bid + tag] = {"pano": pid, "date": date, "pano_xy": [v["x"], v["y"]], "aim": [round(x, 1) for x in p],
                               "yaw": round(yaw, 1), "fov": fov, "dist": round(d, 1)}
            print("REF", bid + tag, date, round(d), "m fov", fov, flush=True)
    json.dump(refs, open(os.path.join(out, "refs.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
