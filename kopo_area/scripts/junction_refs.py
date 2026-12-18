"""
junction_refs.py: private Street View references for the Kopo Sayati T-junction ("depan showroom": right to Miko Mall,
left to Cibolerang) and the U-turn loop by the toll exit (user 2026-12-16, downloads approved).

    python scripts/junction_refs.py  -> data/streetview/junction/<view>.jpg + views.json
"""
import json
import math
import os
import time

import gt2_refs as r

OUT = os.path.join(r.ROOT, "data", "streetview", "junction")
CORR = [[(100, -51), (140, -73), (167, -98), (209, -130), (234, -145), (242, -152), (234, -164), (187, -229), (136, -295)],
        [(234, -145), (251, -123), (294, -69), (334, -10)], [(213, -179), (198, -139), (134, -95), (122, -76), (140, -73)]]
SEED = "ZgzYPo4bldqCqYNoAJ48GA"                         # entry-link pano (42, -36), 2026-09
# name: (point the pano must be near, compass yaw, pitch, fov)
VIEWS = {
    "toll_to_junction": ((200, -125), 123, 0, 90),      # exit link arriving at the T
    "junction_right_miko": ((232, -150), 211, 0, 90),   # turn right / south to Miko Mall
    "junction_left_cibolerang": ((240, -140), 37, 0, 90),
    "junction_showroom": ((225, -142), 100, 0, 100),    # across the T (showroom side)
    "from_miko": ((175, -245), 34, 0, 90),              # Kopo Sayati northbound toward the T
    "from_cibolerang": ((290, -75), 216, 0, 90),        # Kopo Sayati southbound toward the T
    "westbound_start": ((213, -175), 340, 0, 90),       # entry link leaving Kopo Sayati
    "uturn_from_west": ((150, -105), 315, 0, 90),       # westbound, U-turn loop ahead-left
    "uturn_from_exit": ((110, -55), 147, 0, 90),        # exit road, loop on the right
    "dual_left": ((160, -95), 43, 5, 90),               # mid dual section, both sides (widths)
    "dual_right": ((160, -95), 223, 5, 90),
    "dual_ahead": ((160, -95), 133, 0, 90),
}


def dist(p, pls):
    return min(r.seg_dist(p, pl) for pl in pls)


def main():
    os.makedirs(OUT, exist_ok=True)
    cache = os.path.join(OUT, "panos_all.json")
    panos = json.load(open(cache)) if os.path.isfile(cache) else {}
    seen, todo = set(), [SEED] + list(panos)
    while todo and len(seen) < 400:
        pid = todo.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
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
            elif nid not in seen and dist(p, CORR) < 25:
                todo.append(nid)
        time.sleep(0.25)
    json.dump(panos, open(cache, "w"), indent=0)
    print("PANOS", len(panos))
    meta = {}
    for name, (pt, yaw, pitch, fov) in VIEWS.items():
        cand = [(v["date"] >= "2024", v["date"], -math.dist((v["x"], v["y"]), pt), pid) for pid, v in panos.items()
                if math.dist((v["x"], v["y"]), pt) < 15]
        if not cand:
            print("NO PANO", name)
            continue
        _, date, nd, pid = max(cand)
        f = os.path.join(OUT, name + ".jpg")
        open(f, "wb").write(r.get(r.THUMB.format(p=pitch, pid=pid, y=yaw, f=fov)))
        meta[name] = {"pano": pid, "date": date, "pano_xy": [panos[pid]["x"], panos[pid]["y"]], "yaw": yaw}
        print(name, pid, date, round(-nd, 1), "m", os.path.getsize(f), flush=True)
        time.sleep(0.3)
    json.dump(meta, open(os.path.join(OUT, "views.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
