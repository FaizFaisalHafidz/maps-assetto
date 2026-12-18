"""
sayati_refs.py: private Street View references for Jl. Kopo Sayati from the T-junction to the Whoosh viaduct (route
s 300-780, viaduct crossing s ~720, Tol Padaleunyi bridge s ~760-776) (user 2026-12-16, downloads approved).

    python scripts/sayati_refs.py  -> data/streetview/sayati/<view>.jpg + views.json
"""
import json
import math
import os
import time

import gt2_refs as r

OUT = os.path.join(r.ROOT, "data", "streetview", "sayati")
R = json.load(open(os.path.join(r.ROOT, "data", "widths", "route.json")))["polyline"]
S = [0.0]
for a, b in zip(R, R[1:]):
    S.append(S[-1] + math.dist(a, b))


def at(s):
    """Route point and compass heading at widths-s."""
    k = max(i for i in range(len(S) - 1) if S[i] <= s)
    a, b = R[k], R[k + 1]
    t = (s - S[k]) / math.dist(a, b)
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360


CORR = [[at(s)[0] for s in range(260, 840, 10)]]
VIA = (-8.0, -498.0)                                    # Whoosh viaduct over the road (OSM w1007369197 x route)
TOLL = (-35.0, -536.0)                                  # Tol Padaleunyi bridge over the road (OSM w166752496/7)
# name: (point the pano must be near, compass yaw, pitch, fov)
VIEWS = {}
for s in range(310, 770, 30):
    p, h = at(s)
    VIEWS[f"s{s}_ahead"] = (p, round(h), 0, 90)
    VIEWS[f"s{s}_back"] = (p, round(h + 180) % 360, 0, 90)
p, h = at(680)
VIEWS["viaduct_approach_up"] = (p, round(h), 20, 100)  # viaduct deck + piers ahead
p, h = at(720)
VIEWS["viaduct_under_left"] = (p, round(h - 83) % 360, 10, 100)   # along the viaduct, both sides of the road
VIEWS["viaduct_under_right"] = (p, round(h + 97) % 360, 10, 100)
p, h = at(800)
VIEWS["toll_bridge_back"] = (p, round(h + 180) % 360, 15, 100)    # Padaleunyi bridge + viaduct behind, looking back


def dist(p, pls):
    return min(r.seg_dist(p, pl) for pl in pls)


def main():
    os.makedirs(OUT, exist_ok=True)
    cache = os.path.join(OUT, "panos_all.json")
    seed_cache = os.path.join(r.ROOT, "data", "streetview", "junction", "panos_all.json")
    panos = json.load(open(cache)) if os.path.isfile(cache) else {}
    seeds = json.load(open(seed_cache)) if os.path.isfile(seed_cache) else {}
    seed = min(seeds, key=lambda k: dist((seeds[k]["x"], seeds[k]["y"]), CORR))
    far = [at(s)[0] for s in range(500, 840, 10)]                # resume: only crawl on from the far end of the cache
    todo = [k for k in panos if r.seg_dist((panos[k]["x"], panos[k]["y"]), far) < 25] or [seed] + list(panos)
    seen = set(panos) - set(todo)
    cap = len(seen) + 400
    while todo and len(seen) < cap:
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
    print("PANOS", len(panos), flush=True)
    meta = {}
    for name, (pt, yaw, pitch, fov) in VIEWS.items():
        cand = [(v["date"] >= "2024", v["date"], -math.dist((v["x"], v["y"]), pt), pid) for pid, v in panos.items()
                if math.dist((v["x"], v["y"]), pt) < 15]
        if not cand:
            print("NO PANO", name)
            continue
        _, date, nd, pid = max(cand)
        f = os.path.join(OUT, name + ".jpg")
        if os.path.isfile(f):
            meta[name] = {"pano": pid, "date": date, "pano_xy": [panos[pid]["x"], panos[pid]["y"]], "yaw": yaw, "pitch": pitch}
            continue
        open(f, "wb").write(r.get(r.THUMB.format(p=pitch, pid=pid, y=yaw, f=fov)))
        meta[name] = {"pano": pid, "date": date, "pano_xy": [panos[pid]["x"], panos[pid]["y"]], "yaw": yaw, "pitch": pitch}
        print(name, pid, date, round(-nd, 1), "m", os.path.getsize(f), flush=True)
        time.sleep(0.3)
    json.dump(meta, open(os.path.join(OUT, "views.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
