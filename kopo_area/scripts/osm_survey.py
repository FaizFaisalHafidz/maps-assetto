"""osm_survey.py: list the main roads / toll gate / railways / landmarks in data/osm/kopo.osm (R1 research)."""
import json
import math
import os
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r = ET.parse(os.path.join(ROOT, "data", "osm", "kopo.osm")).getroot()
nodes = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in r.findall("node")}
T = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
out = {"ways": [], "points": []}
for n in r.findall("node"):
    t = T(n)
    if t.get("barrier") == "toll_booth" or t.get("amenity") == "hospital" or t.get("shop") == "mall" or \
            ("Tol" in t.get("name", "") and t.get("highway") != "bus_stop"):
        out["points"].append({"id": n.get("id"), "ll": nodes[n.get("id")], "tags": t})
KEEP = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link", "tertiary")
for w in r.findall("way"):
    t = T(w)
    if t.get("highway") in KEEP or t.get("railway") or t.get("barrier") == "toll_booth" or t.get("amenity") == "hospital" \
            or t.get("shop") == "mall" or (t.get("highway") in ("residential",) and "Kopo" in t.get("name", "")):
        ll = [nodes[x.get("ref")] for x in w.findall("nd") if x.get("ref") in nodes]
        L = sum(math.hypot((b[0] - a[0]) * 110574, (b[1] - a[1]) * 110574 * math.cos(math.radians(a[0]))) for a, b in zip(ll, ll[1:]))
        out["ways"].append({"id": w.get("id"), "len_m": round(L), "a": ll[0] if ll else None, "b": ll[-1] if ll else None, "tags": t})
json.dump(out, open(os.path.join(ROOT, "data", "osm", "survey_main.json"), "w"), indent=1)
for p in out["points"]:
    print("P", [round(v, 5) for v in p["ll"]], {k: v for k, v in p["tags"].items() if k in ("name", "barrier", "amenity", "shop", "highway")})
agg = {}
for w in out["ways"]:
    t = w["tags"]
    k = (t.get("name"), t.get("highway") or t.get("railway") or t.get("amenity") or t.get("shop"))
    a = agg.setdefault(k, {"n": 0, "len": 0, "lanes": set(), "width": set(), "oneway": set(), "bridge": set(), "ref": t.get("ref")})
    a["n"] += 1
    a["len"] += w["len_m"]
    for f in ("lanes", "width", "oneway", "bridge"):
        if t.get(f):
            a[f].add(t[f])
for k, a in sorted(agg.items(), key=lambda kv: -kv[1]["len"]):
    print("W", k, "ways", a["n"], "len", a["len"], "lanes", sorted(a["lanes"]), "width", sorted(a["width"]), "oneway", sorted(a["oneway"]),
          "bridge", sorted(a["bridge"]), "ref", a["ref"])
