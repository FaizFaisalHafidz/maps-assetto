"""
test_pipeline.py — Self-checks for the pure-Python parts of the pipeline
(coordinates, road/sidewalk geometry, OSM import, DEM, terrain).

Run (no GUI needed; Blender's Python already has numpy):
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tests/test_pipeline.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from coordinate import GeoReference, geodesic_distance  # noqa: E402
from road_generator import build_road_geometry  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAILURES.append(name)


def test_vincenty_reference():
    # Vincenty (1975) published test line: Flinders Peak -> Buninyong, 54 972.271 m
    d = geodesic_distance(-(37 + 57 / 60 + 3.72030 / 3600), 144 + 25 / 60 + 29.52440 / 3600,
                          -(37 + 39 / 60 + 10.15610 / 3600), 143 + 55 / 60 + 35.38390 / 3600)
    check("Vincenty reference distance", abs(d - 54972.271) < 0.001, f"{d:.3f} m")


def test_origin_is_zero():
    g = GeoReference(-6.9, 107.6, 700.0)
    x, y, z = g.to_local(-6.9, 107.6, 700.0)
    check("origin maps to (0,0,0)", max(abs(x), abs(y), abs(z)) < 1e-6, f"({x:.2e}, {y:.2e}, {z:.2e})")


def test_round_trip():
    g = GeoReference(-6.9, 107.6, 0.0)
    worst = 0.0
    for x in (-5000, -500, 0, 1234.5, 5000):
        for y in (-5000, -77.7, 0, 500, 5000):
            lat, lon, _ = g.to_wgs84(x, y)
            x2, y2, _ = g.to_local(lat, lon)
            worst = max(worst, math.hypot(x2 - x, y2 - y))
    check("local -> WGS84 -> local round trip (+-5 km)", worst < 1e-6, f"worst {worst:.2e} m")


def test_orientation():
    g = GeoReference(-6.9, 107.6, 0.0)
    xn, yn, _ = g.to_local(-6.899, 107.6)   # 0.001 deg north
    xe, ye, _ = g.to_local(-6.9, 107.601)   # 0.001 deg east
    check("north -> +Y", yn > 100 and abs(xn) < 0.01, f"({xn:.3f}, {yn:.3f})")
    check("east  -> +X", xe > 100 and abs(ye) < 0.01, f"({xe:.3f}, {ye:.3f})")


def test_scale_against_geodesic():
    g = GeoReference(-6.9, 107.6, 0.0)
    worst = 0.0
    for (x1, y1), (x2, y2) in [((0, 0), (500, 0)), ((0, 0), (0, 1000)),
                               ((-2000, 1500), (2500, -3000)), ((3000, 3000), (3700, 3100))]:
        a, b = g.to_wgs84(x1, y1), g.to_wgs84(x2, y2)
        proj = math.hypot(x2 - x1, y2 - y1)
        geo = geodesic_distance(a[0], a[1], b[0], b[1])
        worst = max(worst, abs(proj - geo) / geo)
    check("projected vs geodesic distance (+-5 km)", worst < 2e-6, f"worst relative error {worst:.2e}")


def test_straight_road_geometry():
    geo = build_road_geometry([(0, 0, 0), (500, 0, 0)], width_m=7.0, lane_count=2, max_segment_m=5.0)
    xs = [v[0] for v in geo["verts"]]
    ys = [v[1] for v in geo["verts"]]
    check("straight road length 500 m", abs(max(xs) - min(xs) - 500) < 1e-9)
    check("straight road width 7 m", abs(max(ys) - min(ys) - 7.0) < 1e-9)
    check("lane columns = lanes + 1", geo["columns"] == 3)
    check("resampled to 5 m rows", geo["rows"] == 101, f"rows {geo['rows']}")


def _face_normal_z(verts, face):
    # Newell's method, z component
    z = 0.0
    for i, a in enumerate(face):
        b = face[(i + 1) % len(face)]
        z += (verts[a][0] - verts[b][0]) * (verts[a][1] + verts[b][1])
    return z


def test_normals_up_and_corner_width():
    pts = [(0, 0, 0), (100, 0, 0), (100, 100, 0)]   # 90 deg left turn
    geo = build_road_geometry(pts, width_m=10.0, lane_count=1)
    check("all faces point up (+Z)", all(_face_normal_z(geo["verts"], f) > 0 for f in geo["faces"]))
    # Corner row: right edge (index 2) and left edge (index 3) must lie on the
    # offset lines x/y = 100 +- 5, i.e. width stays 10 m through the bend.
    right, left = geo["verts"][2], geo["verts"][3]
    check("mitred corner keeps width", abs(right[0] - 105) < 1e-9 and abs(right[1] + 5) < 1e-9
          and abs(left[0] - 95) < 1e-9 and abs(left[1] - 5) < 1e-9, f"right {right[:2]} left {left[:2]}")


def test_osm_chain_merge():
    from osm_import import osm_json_to_geojson
    tags = {"highway": "primary", "name": "Test", "oneway": "yes", "lanes": "4"}
    osm = {"elements": [
        {"type": "node", "id": i, "lat": -6.92, "lon": 107.60 + i * 0.001} for i in range(1, 6)
    ] + [
        {"type": "way", "id": 20, "nodes": [3, 4, 5], "tags": tags},   # out of order on purpose
        {"type": "way", "id": 10, "nodes": [1, 2, 3], "tags": tags},
        {"type": "way", "id": 30, "nodes": [2, 5], "tags": {**tags, "lanes": "2"}},  # different tags
    ]}
    feats = osm_json_to_geojson(osm)["features"]
    main = [f for f in feats if f["properties"]["osm_way_ids"] == "10,20"]
    check("OSM ways merged head-to-tail", len(feats) == 2 and len(main) == 1
          and len(main[0]["geometry"]["coordinates"]) == 5, f"{[f['properties']['osm_way_ids'] for f in feats]}")


def test_width_estimate_flagged():
    import json, tempfile
    from road_data import load_roads
    g = GeoReference(-6.92, 107.60, 0.0)
    fc = {"type": "FeatureCollection", "features": [{"type": "Feature",
          "properties": {"id": "w", "lanes": "4"},
          "geometry": {"type": "LineString", "coordinates": [[107.60, -6.92], [107.601, -6.92]]}}]}
    with tempfile.NamedTemporaryFile("w", suffix=".geojson", delete=False) as fh:
        json.dump(fc, fh)
    road = load_roads(fh.name, g, default_lane_width_m=3.0, log=lambda *_: None)[0]
    os.remove(fh.name)
    check("width estimated from lanes and flagged", road.width_m == 12.0
          and "REQUIRES_REFERENCE" in road.metadata["width_status"], road.metadata["width_status"])


def _normal(verts, face):
    """Newell normal (unnormalised) of a polygon."""
    nx = ny = nz = 0.0
    for i, a in enumerate(face):
        b = face[(i + 1) % len(face)]
        (x1, y1, z1), (x2, y2, z2) = verts[a], verts[b]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    return nx, ny, nz


def _road_spec(width=12.0, walk=3.0, junctions=()):
    from road_data import RoadSpec
    cs = {"curb_height_m": 0.15, "curb_width_m": 0.15, "sidewalk_left_m": walk, "sidewalk_right_m": walk,
          "corner_radius_m": 3.0, "side_road_default_width_m": 6.0}
    return RoadSpec("t", "test", width, 4, [], [], {}, list(junctions), cs)


def test_sidewalk_normals():
    from sidewalk_generator import build_sidewalks
    road = _road_spec()
    line = [(0.0, 0.0, 0.0), (50.0, 0.0, 0.0)]   # along +X, left = +Y
    walks = build_sidewalks(road, line, {"L": [], "R": []})
    ok = True
    for side, sign in (("L", 1.0), ("R", -1.0)):
        for kind in ("curb", "sidewalk"):
            g = walks[side][kind]
            for f in g["faces"]:
                nx, ny, nz = _normal(g["verts"], f)
                mean_abs_y = sum(abs(g["verts"][i][1]) for i in f) / len(f)
                if abs(nz) > 1e-9:
                    ok &= nz > 0                              # horizontal faces point up
                elif mean_abs_y > 9.0:
                    ok &= ny * sign > 0                       # outer skirt looks away from the road
                else:
                    ok &= ny * sign < 0                       # curb face / hidden inner face look at the road
    check("curb / sidewalk normals point up or outward", ok)
    top = max(v[2] for v in walks["L"]["sidewalk"]["verts"])
    outer = max(v[1] for v in walks["L"]["sidewalk"]["verts"])
    check("sidewalk top = curb height, outer edge = w/2 + curb + walk",
          abs(top - 0.15) < 1e-9 and abs(outer - (6.0 + 0.15 + 3.0)) < 1e-9, f"top {top} outer {outer}")


def test_junction_gap():
    from sidewalk_generator import junction_gaps, kept_intervals
    g = GeoReference(-6.92, 107.60, 0.0)
    # Road along +X (east) for 100 m; a residential road leaves to the north at x = 50
    jlat, jlon, _ = g.to_wgs84(50.0, 0.0)
    blat, blon, _ = g.to_wgs84(50.0, 30.0)
    junction = {"node_id": 1, "lat": jlat, "lon": jlon, "branch_lat": blat, "branch_lon": blon,
                "other_way_id": 9, "other_name": "Side", "other_highway": "residential",
                "other_lanes": None, "other_width": None}
    road = _road_spec(junctions=[junction])
    gaps, _ = junction_gaps(road, [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)], g, 3.0)
    expected = (50.0 - 3.0 - 3.0, 50.0 + 3.0 + 3.0)   # half side width 3 m + corner radius 3 m
    got = (gaps["L"][0]["s0"], gaps["L"][0]["s1"]) if gaps["L"] else None
    check("perpendicular side road -> gap on the left only", got is not None and not gaps["R"]
          and abs(got[0] - expected[0]) < 0.01 and abs(got[1] - expected[1]) < 0.01, f"{got}")
    pieces = kept_intervals(100.0, gaps["L"])
    check("sidewalk split into 2 pieces around the gap", len(pieces) == 2, f"{pieces}")


def test_geotiff_float_predictor():
    """Write a tiny tiled float32 TIFF with Deflate + floating-point predictor
    exactly as GDAL does, then read it back."""
    import struct
    import tempfile
    import zlib
    import numpy as np
    from geotiff_reader import GeoTiff
    w = h = 16
    data = (np.arange(w * h, dtype="<f4").reshape(h, w) * 1.5 + 700.0)
    # floating point predictor: bytes MSB-first per row, then byte differencing
    rows = []
    for r in range(h):
        b = data[r].astype(">f4").view(np.uint8).reshape(w, 4).T.reshape(-1)
        rows.append(np.diff(b, prepend=np.uint8(0)).astype(np.uint8))
    payload = zlib.compress(np.concatenate(rows).tobytes())
    tags = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 1, 32), (259, 3, 1, 8), (277, 3, 1, 1),
            (317, 3, 1, 3), (322, 3, 1, w), (323, 3, 1, h), (324, 4, 1, 0), (325, 4, 1, len(payload)),
            (339, 3, 1, 3)]
    extra = [(33550, 12, 3, struct.pack("<3d", 0.1, 0.1, 0.0)),
             (33922, 12, 6, struct.pack("<6d", 0, 0, 0, 107.0, -6.0, 0)),
             (34735, 3, 8, struct.pack("<8H", 1, 1, 0, 1, 1025, 0, 1, 2))]
    n = len(tags) + len(extra)
    ifd_size = 2 + n * 12 + 4
    extra_off = 8 + ifd_size
    blobs = b"".join(e[3] for e in extra)
    data_off = extra_off + len(blobs)
    out = bytearray(b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", n))
    entries = []
    for tag, typ, cnt, val in tags:
        if tag == 324:
            val = data_off
        fmt = "<HHIH2x" if typ == 3 else "<HHII"
        entries.append((tag, struct.pack(fmt, tag, typ, cnt, val)))
    off = extra_off
    for tag, typ, cnt, blob in extra:
        entries.append((tag, struct.pack("<HHII", tag, typ, cnt, off)))
        off += len(blob)
    for _, e in sorted(entries):
        out += e
    out += struct.pack("<I", 0) + blobs + payload
    with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as fh:
        fh.write(out)
    tif = GeoTiff(fh.name)
    back = tif.read_window(0, h, 0, w)
    os.remove(fh.name)
    check("GeoTIFF Deflate + float predictor decodes exactly", np.array_equal(back, data.astype(np.float64)))
    check("PixelIsPoint georeference", tif.pixel_is_point and tif.lon0 == 107.0 and tif.lat0 == -6.0)


def test_ground_filter_removes_building():
    import numpy as np
    from dem import DemGrid
    v = np.full((11, 11), 700.0) + np.arange(11)[None, :] * 0.5   # gentle slope
    v[5, 5] += 15.0                                                  # one "building" pixel
    dem = DemGrid(v.copy(), 0.0, 0.0, -1.0, 1.0).ground_filtered(2)
    check("ground filter removes a 1-pixel building, keeps the slope",
          abs(dem.values[5, 5] - (700.0 + 2.5)) < 1.01 and abs(dem.values[5, 9] - dem.values[5, 1] - 4.0) < 1.01,
          f"centre {dem.values[5, 5]:.2f}")


def test_terrain_never_above_road():
    import numpy as np
    from terrain_generator import conform_to_roads
    xs = np.arange(-40.0, 41.0, 5.0)
    X, Y = np.meshgrid(xs, xs)
    Z_dem = 3.0 + 0.2 * X          # DEM higher than the road on one side
    line = [(-60.0, 0.0, 0.0), (60.0, 0.0, 0.0)]
    layout = {s: {"road_edge": 6.0, "paved_edge": 9.15, "sidewalk_height": 0.15, "gaps": []} for s in ("L", "R")}
    Z = conform_to_roads(X, Y, Z_dem, [(line, layout)], 20.0, 1.0)
    in_road = np.abs(Y) <= 6.0
    in_walk = (np.abs(Y) > 6.0) & (np.abs(Y) <= 9.15)
    check("terrain below road and sidewalk surfaces",
          np.all(Z[in_road] <= -1.0 + 1e-9) and np.all(Z[in_walk] <= 0.15 - 0.05 + 1e-9))
    check("terrain equals DEM far from the road", np.allclose(Z[np.abs(Y) > 30], Z_dem[np.abs(Y) > 30]))


def test_building_with_courtyard():
    from building_generator import building_geometry
    outer = [(0.0, 0.0), (20.0, 0.0), (20.0, 20.0), (0.0, 20.0)]           # CCW
    hole = [(5.0, 5.0), (5.0, 15.0), (15.0, 15.0), (15.0, 5.0)]            # CW
    g = building_geometry(outer, [hole], -1.0, 10.0)
    roof_area, ok_walls = 0.0, True
    for f in g["faces"]:
        nx, ny, nz = _normal(g["verts"], f)
        if abs(nz) > 1e-9:
            ok_walls &= nz > 0
            roof_area += nz / 2.0
        else:
            cx = sum(g["verts"][i][0] for i in f) / len(f)
            cy = sum(g["verts"][i][1] for i in f) / len(f)
            in_courtyard = 5.0 <= cx <= 15.0 and 5.0 <= cy <= 15.0
            # outer walls point away from the centre, courtyard walls towards it
            away = nx * (cx - 10.0) + ny * (cy - 10.0) > 0
            ok_walls &= away != in_courtyard
    check("building walls face outward / into courtyard, roof faces up", ok_walls)
    check("roof area excludes courtyard (400 - 100 m2)", abs(roof_area - 300.0) < 1e-6, f"{roof_area:.3f}")


def test_building_over_road_detected():
    from building_data import BuildingSpec
    from building_generator import road_relations
    layout = {s: {"road_edge": 6.0, "paved_edge": 9.15, "sidewalk_height": 0.15, "gaps": []} for s in ("L", "R")}
    road = ("r", [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)], layout)
    bridge = BuildingSpec("bridge", "JPO", [(40, -15), (44, -15), (44, 15), (40, 15)], [], {}, 7.0, "x")
    beside = BuildingSpec("beside", "shop", [(60, 8), (70, 8), (70, 20), (60, 20)], [], {}, 7.0, "x")
    far = BuildingSpec("far", "house", [(60, 200), (70, 200), (70, 210), (60, 210)], [], {}, 7.0, "x")
    rel = road_relations([bridge, beside, far], [road], 25.0, 80.0)
    check("bridge over the road -> CARRIAGEWAY conflict", "CARRIAGEWAY" in rel[0]["conflict_kind"])
    check("building 1.15 m into sidewalk -> SIDEWALK conflict",
          "SIDEWALK" in rel[1]["conflict_kind"] and abs(rel[1]["conflict_depth"] - 1.15) < 1e-6,
          f"{rel[1]['conflict_kind']} {rel[1]['conflict_depth']:.3f}")
    check("detail tiers HIGH / HIGH / LOW", [r["tier"] for r in rel] == ["HIGH", "HIGH", "LOW"])


def test_primitives_outward():
    from props_generator import box, cylinder
    ok = True
    for g, (cx, cy, cz) in ((box(0, 0, 0, 2, 1, 3), (0, 0, 1.5)), (cylinder(0, 0, 0, 0.5, 4), (0, 0, 2))):
        for f in g["faces"]:
            n = _normal(g["verts"], f)
            c = [sum(g["verts"][i][k] for i in f) / len(f) for k in range(3)]
            ok &= n[0] * (c[0] - cx) + n[1] * (c[1] - cy) + n[2] * (c[2] - cz) > 0
    check("box / cylinder normals point outward", ok)


def _prop_roads(oneway="yes"):
    from props_generator import prepare_roads
    layout = {s: {"road_edge": 6.0, "paved_edge": 9.15, "sidewalk_height": 0.15, "gaps": []} for s in ("L", "R")}
    layout["R"]["gaps"] = [(45.0, 55.0)]
    return prepare_roads([("r", [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)], layout)], {"r": {"oneway": oneway}})


def _point(g, x, y, tags, pid="n1"):
    lat, lon, _ = g.to_wgs84(x, y)
    return {"properties": {"id": pid, "osm_tags": tags}, "geometry": {"coordinates": [lon, lat]}}


def test_prop_placement_rules():
    from props_generator import plan_props
    g = GeoReference(-6.92, 107.60, 0.0)
    roads = _prop_roads()
    pts = [_point(g, 30, 1, {"highway": "street_lamp"}, "lamp_on_road"),
           _point(g, 30, 8, {"highway": "street_lamp"}, "lamp_on_walk"),
           _point(g, 50, -8, {"highway": "street_lamp"}, "lamp_in_mouth"),
           _point(g, 70, 0, {"highway": "traffic_signals"}, "signal"),
           _point(g, 20, 8, {"barrier": "gate"}, "gate")]
    placed, skipped, markers = plan_props(pts, roads, g)
    by_id = {p["osm_id"]: p for p in placed}
    skip_ids = {s["osm_id"] for s in skipped}
    check("lamp on carriageway skipped, in side-road mouth skipped",
          {"lamp_on_road", "lamp_in_mouth"} <= skip_ids, f"{skip_ids}")
    lamp = by_id.get("lamp_on_walk")
    check("lamp on sidewalk placed at sidewalk height, arm facing the road",
          lamp is not None and abs(lamp["z"] - 0.15) < 1e-9 and lamp["facing"][1] < -0.99, f"{lamp and lamp['facing']}")
    sig = by_id.get("signal")
    # road drawn +X, oneway -> travel +X, keep left -> left kerb = +Y; faces approaching traffic (-X)
    check("signal snapped to LEFT kerb of travel, facing approaching traffic",
          sig is not None and abs(sig["xy"][1] - 6.65) < 1e-6 and sig["facing"][0] < -0.99,
          f"{sig and (sig['xy'], sig['facing'])}")
    check("gate becomes marker only", [m["osm_id"] for m in markers] == ["gate"])


def test_zebra_geometry():
    from marking_generator import zebra_geometry, crossing_decision
    cfg = {"length_along_road_m": 3.0, "stripe_width_m": 0.3, "gap_m": 0.45, "edge_margin_m": 0.3}
    geo = zebra_geometry([(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)], 50.0, 6.0, cfg)
    ys = [v[1] for v in geo["verts"]]
    xs = [v[0] for v in geo["verts"]]
    stripes = len(geo["faces"])
    check("zebra stripes stay inside the carriageway and are centred",
          max(ys) <= 5.7 + 1e-9 and min(ys) >= -5.7 - 1e-9 and abs(max(ys) + min(ys)) < 1e-9,
          f"{stripes} stripes, y {min(ys):.2f}..{max(ys):.2f}")
    check("zebra length along road 3 m", abs(max(xs) - min(xs) - 3.0) < 1e-9)
    check("crossing=unmarked -> no stripes; no tag -> UNKNOWN",
          not crossing_decision({"crossing": "unmarked"})[0] and "UNKNOWN" in crossing_decision({})[1])
    check("crossing=uncontrolled -> no stripes unless explicitly enabled",
          not crossing_decision({"crossing": "uncontrolled"})[0]
          and crossing_decision({"crossing": "uncontrolled"}, mark_uncontrolled=True)[0])


def test_signage_rules():
    from signage_generator import plan_signs, plate_geometry
    ok_sign = {"id": "s1", "lat": -6.9, "lon": 107.6, "facing_bearing_deg": 90, "plate_size_m": [1.0, 0.5],
               "bottom_height_m": 2.0, "mount": "pole", "reference_source": "photo 2026-09"}
    no_ref = dict(ok_sign, id="s2", reference_source=None)
    valid, rejected = plan_signs({"signs": [ok_sign, no_ref, dict(ok_sign, id="s3", enabled=False)]})
    check("signs without reference_source are rejected, disabled ones ignored",
          [s["id"] for s in valid] == ["s1"] and [r[0] for r in rejected] == ["s2"])
    geo = plate_geometry(1.0, 0.5, 2.0)
    front = geo["faces"][4]
    # front faces +Y; viewer on +Y sees +X on the LEFT -> vertex with largest x must have u = 0
    left = max(front, key=lambda i: geo["verts"][i][0])
    check("sign texture not mirrored (u = 0 on the viewer's left)", abs(geo["uvs"][left][0]) < 1e-9)


def test_textures_tileable_and_png():
    import struct
    import tempfile
    import zlib
    import numpy as np
    from texture_generator import fbm, voronoi, write_png, gen_pavers
    rng = np.random.default_rng(1)
    f = fbm((64, 64), rng)
    inner = np.abs(np.diff(f, axis=1)).mean()
    wrap = np.abs(f[:, 0] - f[:, -1]).mean()
    check("fbm noise tiles (wrap-around step like an inner step)", wrap < 3 * inner, f"wrap {wrap:.4f} inner {inner:.4f}")
    f1, _, _ = voronoi((64, 64), rng, 6)
    check("voronoi tiles", np.abs(f1[:, 0] - f1[:, -1]).max() <= 1.5 and np.abs(f1[0] - f1[-1]).max() <= 1.5)
    p = {"stone_size_m": [0.4, 0.2], "tile_m": 2.0, "joint_m": 0.01, "base_rgb": [80, 80, 80],
         "joint_rgb": [50, 50, 50], "roughness": 0.8}
    alb, _, _ = gen_pavers(p, (100, 100), rng)
    joints_left = (alb[:, 0].mean(axis=-1) < 0.25).mean()
    check("paver joints line up at the tile edge (5 stones / tile)", joints_left > 0.4, f"{joints_left:.2f}")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
        path = fh.name
    write_png(path, np.linspace(0, 1, 12).reshape(3, 4))
    data = open(path, "rb").read()
    os.remove(path)
    w, h = struct.unpack(">II", data[16:24])
    idat = data[data.index(b"IDAT") + 4: data.index(b"IEND") - 8]
    rows = zlib.decompress(idat)
    check("PNG writer: valid header and pixel data", data[:8] == b"\x89PNG\r\n\x1a\n" and (w, h) == (4, 3)
          and rows[1] == 0 and rows[-1] == 255)


def test_primitives_and_lamp():
    import json
    from mesh_primitives import lathe, tube, uv_sphere
    from asset_lamp_asia_afrika import build_lamp
    ok = True
    for g, axis_center in ((lathe([(0.2, 0.0), (0.1, 1.0)], 8), None),
                           (uv_sphere((0, 0, 0), 1.0, 6, 8), (0, 0, 0)),
                           (tube([(0, 0, 0), (0, 0, 1), (0, 0, 2)], 0.1, 6), None)):
        for f in g["faces"]:
            n = _normal(g["verts"], f)
            c = [sum(g["verts"][i][k] for i in f) / len(f) for k in range(3)]
            if abs(n[0]) + abs(n[1]) + abs(n[2]) < 1e-12:
                continue                                   # degenerate pole triangles
            if axis_center is None:                         # radial test around the Z axis
                if abs(n[2]) < 0.99 * math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2):
                    ok &= n[0] * c[0] + n[1] * c[1] > 0
            else:
                ok &= sum(n[k] * (c[k] - axis_center[k]) for k in range(3)) > 0
    check("lathe / sphere / tube normals point outward", ok)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(root, "data", "props", "lamp_asia_afrika.json"), encoding="utf-8") as fh:
        params = json.load(fh)
    tris = {lod: build_lamp(params, lod)["triangles"] for lod in ("LOD0", "LOD1", "LOD2")}
    g0 = build_lamp(params, "LOD0")
    zs = [v[2] for v in g0["verts"]]
    ys = [v[1] for v in g0["verts"]]
    check("lamp LODs get lighter (LOD0 > LOD1 > LOD2)", tris["LOD0"] > tris["LOD1"] > tris["LOD2"], f"{tris}")
    globe_r = params["lantern"]["globe_radius_m"]
    # outermost geometry = arm reach + globe radius (the globe hangs centred under the arm end)
    check("lamp size matches the reference estimate (~5.7 m tall, arm reach ~1.7 m / 0.9 m)",
          5.3 < max(zs) < 6.1 and abs(max(ys) - globe_r - 1.70) < 0.03 and abs(min(ys) + globe_r + 0.90) < 0.03,
          f"height {max(zs):.2f} reach +{max(ys) - globe_r:.2f} / {min(ys) + globe_r:.2f}")


def test_sidewalk_width_segments():
    import numpy as np
    from sidewalk_generator import build_sidewalks, paved_layout
    from spatial import paved_edge_at
    road = _road_spec()
    road.cross_section["sidewalk_right_segments"] = [[40.0, 60.0, 4.36, "measured"]]
    line = [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)]
    walks = build_sidewalks(road, line, {"L": [], "R": []})
    pieces = walks["R"]["pieces"]
    check("right sidewalk split into 3 pieces with the measured width in the middle",
          [round(w, 2) for _, _, w in pieces] == [3.0, 4.36, 3.0] and walks["L"]["pieces"] == [(0.0, 100.0, 3.0)],
          f"{pieces}")
    lay = paved_layout(road, {"L": [], "R": []})["R"]
    edges = paved_edge_at(lay, np.array([10.0, 50.0, 90.0]))
    check("paved edge follows the segments (terrain / buildings / props see it too)",
          np.allclose(edges, [6.0 + 0.15 + 3.0, 6.0 + 0.15 + 4.36, 6.0 + 0.15 + 3.0]), f"{edges}")


def test_align_building_to_sidewalk():
    from building_data import BuildingSpec
    from building_generator import align_to_sidewalks, road_relations
    layout = {s: {"road_edge": 6.0, "paved_edge": 9.15, "sidewalk_height": 0.15, "gaps": []} for s in ("L", "R")}
    roads = [("r", [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)], layout)]
    b = BuildingSpec("b", "shop", [(60, 8), (70, 8), (70, 20), (60, 20)], [], {}, 7.0, "x",
                     align_to_sidewalk=True, original_outer=[(60, 8), (70, 8), (70, 20), (60, 20)])
    moved = align_to_sidewalks([b], roads, 25.0, 80.0)
    rel = road_relations([b], roads, 25.0, 80.0)[0]
    check("aligned building pushed straight back, clear of the sidewalk",
          not rel["conflict_kind"] and abs(b.shift_xy[0]) < 1e-9 and 1.15 <= b.shift_xy[1] <= 1.2
          and len(moved) == 1 and b.original_outer[0] == (60, 8), f"shift {b.shift_xy}")


def test_facade_slicing_and_elements():
    from facade_generator import slice_ring, inset_ring, edge_frames, facade_elements
    ring = [(0.0, 0.0), (30.0, 0.0), (30.0, 20.0), (0.0, 20.0)]            # CCW
    part = slice_ring(ring, (0.0, 0.0), (1.0, 0.0), 10.0, 20.0)
    xs = sorted({round(p[0], 6) for p in part})
    check("slice_ring keeps only the u range", xs == [10.0, 20.0] and len(part) == 4, f"{part}")
    inner = inset_ring(ring, 2.0)
    check("inset_ring moves every edge inwards", min(p[0] for p in inner) == 2.0 and max(p[1] for p in inner) == 18.0,
          f"{inner}")
    south = edge_frames(ring)[0]
    check("edge 0 of a CCW rectangle faces south (180 deg)", abs(south["bearing"] - 180.0) < 1e-9)
    spec = {"bearing_range": [150, 230], "plinth_m": 0.9, "bay_m": 3.0, "pilaster": {"w": 0.5, "d": 0.15},
            "floors": [{"z": [1.0, 4.0], "window": {"w": 1.2, "h": 2.0, "sill_m": 0.5}}], "cornices_z": [4.2]}
    parts = facade_elements(ring, 0.0, 8.0, spec)
    ys = [v[1] for p in parts for v in p["verts"]]
    check("facade elements only on the south wall, in front of it",
          parts and max(ys) <= 1e-9 and min(ys) >= -0.31, f"y range {min(ys):.2f}..{max(ys):.2f}")

def test_facade_features():
    from facade_generator import facade_elements, part_geometry, dormer_geometry, roof_geometry, GLASS, TILE
    ring = [(0.0, 0.0), (30.0, 0.0), (30.0, 20.0), (0.0, 20.0)]            # CCW, edge 0 faces south
    spec = {"bearing_range": [150, 230], "plinth_m": 0.0, "bay_m": 3.0, "pilaster": None,
            "bay_centers": {"0": [5.0, 8.0, 15.0]},
            "floors": [{"z": [0.0, 3.0], "window": {"w": 1.2, "h": 2.0, "sill_m": 0.5}}], "cornices_z": [],
            "features": [{"edge": 0, "type": "arch_window", "u_m": 15.0, "z0_m": 0.5, "w_m": 2.0, "h_m": 2.0,
                          "replaces_floor": 0}]}
    glass_x = sorted({round(sum(v[0] for v in p["verts"]) / len(p["verts"]), 1) for p in facade_elements(ring, 0.0, 8.0, spec)
                      if p["material_indices"] and all(m == GLASS for m in p["material_indices"])})
    check("bay_centers place windows at the measured positions; the arch window replaces the one at u=15",
          glass_x == [5.0, 8.0], f"glass centres {glass_x}")
    arch = [p for p in facade_elements(ring, 0.0, 8.0, spec) if len(p["verts"]) > 20]
    top = max(v[2] for p in arch for v in p["verts"])
    check("arch window is round-headed: top = sill + h + frame", abs(top - (0.5 + 2.0 + 0.14)) < 1e-6, f"top {top:.3f}")
    ph = {"bearing_range": [150, 230], "plinth_m": 0.0, "bay_m": 99, "floors": [], "cornices_z": [], "pilaster": None,
          "portholes": {"bearing_range": [150, 230], "min_edge_m": 25.0, "u_from_start_m": 4.0, "count": 2,
                        "z0_m": 2.0, "dz_m": 2.0, "radius_m": 0.4}}
    parts = facade_elements(ring, 0.0, 8.0, ph)
    xs = [v[0] for p in parts for v in p["verts"]]
    check("portholes honour u_from_start_m and min_edge_m (30 m edge only)",
          len(parts) == 2 and abs(min(xs) - (4.0 - 0.52)) < 1e-6 and abs(max(xs) - (4.0 + 0.52)) < 1e-6,
          f"{len(parts)} parts, x {min(xs):.2f}..{max(xs):.2f}")
    roof = roof_geometry(ring, 8.0, {"type": "pyramid", "rise_m": 3.0, "overhang_m": 0.5, "finial_m": 1.0})
    check("pyramid roof with finial reaches rise + finial", abs(max(v[2] for v in roof["verts"]) - 12.0) < 1e-6)
    dorm = dormer_geometry(ring, 0.0, 8.0, {"edges": {"0": [15.0]}, "w_m": 2.0, "h_m": 1.5, "depth_m": 2.0,
                                            "inset_m": 0.5, "base_above_eave_m": 1.0,
                                            "window": {"w": 1.4, "h": 0.8, "sill_m": 0.3, "lights": 3},
                                            "roof": {"type": "hip", "rise_m": 0.6, "overhang_m": 0.2, "top_inset_m": 0.8}})
    ys = [v[1] for p in dorm for v in p["verts"]]
    check("dormer stands behind the wall line (front at inset 0.5 m, window frames just in front)",
          len(dorm) == 1 and min(ys) > 0.2 and max(ys) < 2.9, f"y {min(ys):.2f}..{max(ys):.2f}")
    geo = part_geometry(ring, 0.0, 8.0, {"bearing_range": [0, 0], "bay_m": 99, "floors": [], "cornices_z": []},
                        roof={"type": "hip", "rise_m": 2.0, "overhang_m": 1.0, "top_inset_m": 4.0, "rafters_every_m": 1.0})
    low = [v for v in geo["verts"] if 7.79 < v[2] < 7.81]
    check("rafters hang under the eave out to the overhang", low and min(v[1] for v in low) < -0.9,
          f"{len(low)} rafter verts")


def test_weathering_and_details():
    from facade_generator import (weathering_geometry, round_tower_geometry, _edge_point, GRIME, DECAL_OFFSET_M,
                                  weeds_geometry)
    ring = [(0.0, 0.0), (30.0, 0.0), (30.0, 20.0), (0.0, 20.0)]            # edge 0 faces south
    spec = {"bearing_range": [150, 230], "plinth_m": 0.0, "bay_m": 3.0, "pilaster": None,
            "floors": [{"z": [3.0, 6.0], "window": {"w": 1.2, "h": 2.0, "sill_m": 0.5}}], "cornices_z": [3.0]}
    cfg = {"base_m": 1.0, "streaks_m": 1.0, "sill_streaks_m": 0.8, "soot_m": 1.0}
    dec = weathering_geometry(ring, 0.0, 8.0, spec, cfg)
    ys = {round(v[1], 6) for d in dec for v in d["verts"]}
    vs = [uv[1] for d in dec for uv in d["uvs"]]
    check("weathering decals sit just in front of the wall, grime material, UV v inside the atlas",
          ys == {-DECAL_OFFSET_M} and all(m == GRIME for d in dec for m in d["material_indices"])
          and min(vs) > 0.0 and max(vs) < 1.0, f"{len(dec)} decals, y {ys}")
    check("one decal per window sill + base + cornice + soot", len(dec) == 10 + 3, f"{len(dec)}")
    t = round_tower_geometry(0.0, 0.0, 0.0, {"shaft": {"r": 0.8, "z0": 5.0},
                                              "lantern": {"r": 1.0, "z0": 6.0, "z1": 7.0, "windows": 4, "win_w": 0.3, "win_h": 0.5},
                                              "cornice": {"r": 1.2, "h": 0.1}, "tiers": [[1.3, 0.7, 0.5], [0.8, 0.0, 1.0]],
                                              "drum_m": 0.2})
    top = max(v[2] for v in t["verts"])
    check("round tower: tiers + drum stack to 7.1 + 0.5 + 0.2 + 1.0", abs(top - 8.8) < 1e-6, f"top {top:.2f}")
    x, y, gz, facing = _edge_point({"b": ring}, {"b": 1.0}, {"building_id": "b", "edge": 0, "u_m": 10.0,
                                                             "inset_m": 5.0, "facing": "+u", "offset_m": 0.02})
    check("_edge_point on a face across the edge (+u)", abs(x - 10.02) < 1e-9 and abs(y - 5.0) < 1e-9
          and facing == (1.0, 0.0) and gz == 1.0, f"{x}, {y}, {facing}")
    spec_w = dict(spec, balustrade={"z_m": 3.0, "h_m": 1.0, "d_m": 0.7, "post_every_m": 0.2},
                  weeds={"balcony": True, "every_m": 0.5, "prob": 1.0})
    from facade_generator import inset_ring, statue_geometry
    top = inset_ring(ring, [9.9, 2.0, 9.9, 2.0])                     # long edges 9.9 in, short edges 2 in
    xs, ys2 = sorted(p[0] for p in top), sorted(p[1] for p in top)
    check("per-edge inset_ring gives a long ridge (x 2..28 at y ~10)",
          abs(xs[0] - 2.0) < 1e-9 and abs(xs[-1] - 28.0) < 1e-9 and abs(ys2[0] - 9.9) < 1e-9 and abs(ys2[-1] - 10.1) < 1e-9,
          f"{top}")
    m = statue_geometry(0.0, 0.0, 10.0, 90.0, 1.2)
    mx = [v[0] for v in m["verts"]]
    head = max(m["verts"], key=lambda v: v[2])                       # ears = highest point
    check("maung statue faces its bearing (90 deg = east: head east) and stands on z", head[0] > 0.3
          and abs(min(v[2] for v in m["verts"]) - 10.0) < 1e-9, f"x {min(mx):.2f}..{max(mx):.2f}")
    tufts = weeds_geometry(ring, 0.0, spec_w)
    check("weeds stand on the balcony floor in front of the wall",
          tufts and all(min(v[2] for v in t_["verts"]) == 3.0 and max(v[1] for v in t_["verts"]) < 0.0 for t_ in tufts),
          f"{len(tufts)} tufts")



def test_centerline_offset():
    from road_generator import offset_polyline, interpolate_profile
    line = [(0.0, 0.0, 1.0), (100.0, 0.0, 1.0), (100.0, 100.0, 2.0)]   # left turn
    shifted = offset_polyline(line, [[0.0, 2.0]])                        # constant 2 m left
    check("constant offset keeps 2 m through a bend, z unchanged",
          abs(shifted[0][1] - 2.0) < 1e-9 and abs(shifted[1][0] - 98.0) < 1e-9 and abs(shifted[1][1] - 2.0) < 1e-9
          and abs(shifted[2][0] - 98.0) < 1e-9 and shifted[2][2] == 2.0, f"{shifted}")
    prof = [[10.0, 0.0], [30.0, 2.0]]
    check("offset profile interpolates and is constant outside",
          interpolate_profile(prof, 0) == 0.0 and abs(interpolate_profile(prof, 20) - 1.0) < 1e-12
          and interpolate_profile(prof, 99) == 2.0)
    check("empty offset profile returns the line unchanged", offset_polyline(line, []) == line)


if __name__ == "__main__":
    for fn in [v for k, v in sorted(globals().items()) if k.startswith("test_")]:
        fn()
    print("\nALL TESTS PASSED" if not FAILURES else f"\n{len(FAILURES)} TEST(S) FAILED: {FAILURES}")
    if FAILURES:
        sys.exit(1)
