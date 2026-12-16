"""
sv_braga_survey.py: pick the newest Street View pano every ~8 m along Jl. Braga (Tiramisu -> Suniaraja, user 2026-10-15)
from sv_crawl_aa.py's panos_all.json and download facade views of both sides (straight + 35 deg obliques).

    python scripts/tools/sv_braga_survey.py data/references/photos/braga_culture_sv [MIN_YEAR]

Writes OUT/survey/<y>_<side>_<view>.jpg and OUT/survey.json (pano id, date, x, y per station).
"""
import json
import math
import os
import sys
import time
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
THUMB = ("https://streetviewpixels-pa.googleapis.com/v1/thumbnail?cb_client=maps_sv.tactile&w=1600&h=1000&pitch={p}"
         "&panoid={pid}&yaw={y}&thumbfov={f}")
A, B = (107.0, 142.0), (8.0, 540.0)                    # Braga axis in the project frame (Naripan jct -> Suniaraja)
HEAD = math.degrees(math.atan2(B[0] - A[0], B[1] - A[1])) % 360   # compass heading of the street (north-ish)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.google.com/"})
    return urllib.request.urlopen(req, timeout=60).read()


def axis(x, y):
    ax, ay = A
    bx, by = B
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
    return math.hypot(x - (ax + t * (bx - ax)), y - (ay + t * (by - ay))), t * math.sqrt(L2)


def main():
    out = sys.argv[1]
    min_year = int(sys.argv[2]) if len(sys.argv) > 2 else 2023
    panos = json.load(open(os.path.join(out, "panos_all.json")))
    best = {}
    for pid, p in panos.items():
        d, s = axis(p["x"], p["y"])
        if d > 15.0 or not p["date"] or int(p["date"][:4]) < min_year or s < 30:   # s < 30: south of Tiramisu
            continue
        k = int(s // 8)
        if k not in best or p["date"] > best[k][1]["date"]:
            best[k] = (pid, p)
    os.makedirs(os.path.join(out, "survey"), exist_ok=True)
    rows = []
    for k in sorted(best):
        pid, p = best[k]
        tag = f"s{k * 8:03d}"
        rows.append({"station": tag, "pano": pid, **p})
        for side, yaw0 in (("E", HEAD + 90), ("W", HEAD - 90)):
            for view, dy, fov in (("front", 0, 75), ("fwd", -35, 75), ("back", 35, 75), ("up", 0, 75)):
                f = os.path.join(out, "survey", f"{tag}_{side}_{view}.jpg")
                if os.path.isfile(f):
                    continue
                yaw = (yaw0 + (dy if side == "E" else -dy)) % 360
                try:
                    open(f, "wb").write(get(THUMB.format(p=-28 if view == "up" else 5, pid=pid, y=round(yaw, 1), f=fov)))
                except Exception as e:                                  # noqa: BLE001
                    print("fail", f, e)
                time.sleep(0.15)
    json.dump(rows, open(os.path.join(out, "survey.json"), "w"), indent=1)
    print("STATIONS", len(rows), "heading", round(HEAD, 1), "dates", sorted({r["date"] for r in rows}))


if __name__ == "__main__":
    main()
