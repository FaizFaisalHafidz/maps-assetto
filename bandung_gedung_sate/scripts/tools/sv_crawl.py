"""
sv_crawl.py: walk Google Street View neighbour links from a seed pano and list every pano inside a local box
(origin Gedung Sate), then download 4 thumbnails per pano (reference survey, private).

    python scripts/tools/sv_crawl.py SEED_PANO X0 X1 Y0 Y1 OUT_DIR [--min-gap 12] [--no-img]
"""
import json
import math
import os
import re
import sys
import time
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
META = ("https://www.google.com/maps/photometa/v1?authuser=0&hl=en&gl=us&pb=!1m4!1smaps_sv.tactile!11m2!2m1!1b1!2m2!1sen!2sus"
        "!3m3!1m2!1e2!2s{pid}!4m57!1e1!1e2!1e3!1e4!1e5!1e6!1e8!1e12!2m1!1e1!4m1!1i48!5m1!1e1!5m1!1e2!6m1!1e1!6m1!1e2!9m36"
        "!1m3!1e2!2b1!3e2!1m3!1e2!2b0!3e3!1m3!1e3!2b1!3e2!1m3!1e3!2b0!3e3!1m3!1e8!2b0!3e3!1m3!1e1!2b0!3e3!1m3!1e4!2b0!3e3"
        "!1m3!1e10!2b1!3e2!1m3!1e10!2b0!3e3")
THUMB = ("https://streetviewpixels-pa.googleapis.com/v1/thumbnail?cb_client=maps_sv.tactile&w=1600&h=900&pitch={p}"
         "&panoid={pid}&yaw={y}&thumbfov={f}")
O = (-6.9024715, 107.6187018)
NEIGH = re.compile(r'\[\[2,"([A-Za-z0-9_-]{22})"\],null,\[\[null,null,(-?\d+\.\d+),(-?\d+\.\d+)\]')


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.google.com/"})
    return urllib.request.urlopen(req, timeout=60).read()


ROAD = [(-260, 124), (-195, 125), (0, 128), (72, 138), (300, 146), (550, 150), (860, 155), (940, 157)]


def road_y(x):
    for (a, ya), (b, yb) in zip(ROAD, ROAD[1:]):
        if a <= x <= b:
            return ya + (yb - ya) * (x - a) / (b - a)
    return ROAD[-1][1]


def loc(lat, lon):
    return (lon - O[1]) * 111320 * math.cos(math.radians(O[0])), (lat - O[0]) * 110574


def main():
    a = sys.argv[1:]
    seed, x0, x1, y0, y1, out = a[0], float(a[1]), float(a[2]), float(a[3]), float(a[4]), a[5]
    gap = float(a[a.index("--min-gap") + 1]) if "--min-gap" in a else 12.0
    os.makedirs(out, exist_ok=True)
    seen, todo, panos = set(), [seed], {}
    while todo:
        pid = todo.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        try:
            txt = get(META.format(pid=pid)).decode("utf-8", "replace")
        except Exception as e:                                         # noqa: BLE001
            print("META fail", pid, e)
            continue
        date = (re.search(r'"launch",\[\d+\]\],null,\[(20\d\d),(\d{1,2})\]', txt)   # the pano's own capture date
                or re.search(r'\[(20\d\d),(\d{1,2})\]', txt))
        for nid, lat, lon in NEIGH.findall(txt):
            x, y = loc(float(lat), float(lon))
            if nid == pid:
                panos[pid] = {"x": round(x, 1), "y": round(y, 1), "lat": float(lat), "lon": float(lon),
                              "date": f"{date.group(1)}-{int(date.group(2)):02d}" if date else ""}
            elif x0 <= x <= x1 and y0 <= y <= y1 and nid not in seen:
                todo.append(nid)
        time.sleep(0.3)
    json.dump(panos, open(os.path.join(out, "panos_all.json"), "w"), indent=1)
    keep, picked = [], []
    on_road = lambda p: abs(p["y"] - road_y(p["x"])) < 14 or (-60 < p["x"] < 70 and 20 < p["y"] < 125)   # + Gedung Sate forecourt
    for pid, p in sorted(panos.items(), key=lambda kv: kv[1]["date"], reverse=True):   # newest first, min gap
        if on_road(p) and all(math.hypot(p["x"] - q["x"], p["y"] - q["y"]) >= gap for q in picked):
            picked.append(p)
            keep.append((pid, p))
    keep.sort(key=lambda kv: kv[1]["x"])
    json.dump({pid: p for pid, p in keep}, open(os.path.join(out, "panos.json"), "w"), indent=1)
    print(f"PANOS {len(panos)} found, {len(keep)} kept (gap {gap} m)")
    if "--no-img" in a:
        return
    for i, (pid, p) in enumerate(keep):
        for yaw in (0, 90, 180, 270):
            f = os.path.join(out, f"{i:03d}_x{int(p['x'])}_y{int(p['y'])}_{yaw}.jpg")
            if not os.path.isfile(f):
                open(f, "wb").write(get(THUMB.format(p=0, pid=pid, y=yaw, f=90)))
    print("IMAGES", len(keep) * 4)


if __name__ == "__main__":
    main()
