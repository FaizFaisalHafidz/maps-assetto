"""
build_map.py — Main entry point. Builds everything implemented so far.

Run from Blender's Text Editor (open this file from disk, press Run Script),
or from a terminal:
    D:\\Blender\\blender.exe --python scripts/build_map.py

Phase 1: coordinate system, road surface from OSM centerlines
Phase 2: DEM-based road elevation, terrain, curbs, sidewalks, junction gaps,
         KML export for checking in Google Earth Pro
Phase 3: OSM building footprints -> basic volumes, landmarks, detail tiers,
         footprint / sidewalk conflict report
Phase 4: street lamps, traffic signals, bus stops, benches, bollards, CCTV
         (OSM positions, generic instanced models), zebra crossings,
         reference-based signage

Re-running is safe: only objects created by this pipeline are replaced.
Report: output/build_report.txt   KML: output/check_in_google_earth.kml
"""

import importlib
import json
import math
import os
import sys
import zlib

import bpy
import mathutils

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
# Leave empty to auto-detect. Set it if auto-detection fails, e.g.
# PROJECT_ROOT_OVERRIDE = r"D:\PROJECT\KAI\bandung_asia_afrika"
PROJECT_ROOT_OVERRIDE = ""

BUILD_TERRAIN = True
BUILD_SIDEWALKS = True
BUILD_BUILDINGS = True
BUILD_PROPS = True        # street lamps, signals, bus stops, benches, bollards, CCTV
BUILD_MARKINGS = True     # zebra crossings
BUILD_SIGNAGE = True      # signs from data/signage/signage.json (reference-based only)
JUNCTIONS = True          # round-kerb T-junctions between modelled roads (junction_generator)
BUILD_TREES = True        # trees from data/vegetation (detected crowns + configured rows)
EXPORT_KML = True

DEBUG_COORDINATES = True
DEBUG_ROAD = True
DEBUG_TERRAIN = True
DEBUG_BUILDINGS = True
DEBUG_PROPS = True
DEBUG_SIGNAGE = True

# "pbr"   : textured materials from data/materials/material_catalog.json (Phase 5)
# "debug" : flat colours that show data quality (purple = placeholder building height)
MATERIAL_MODE = "pbr"

RESAMPLE_MAX_SEGMENT_M = 2.0   # linear densify of centerlines (shape unchanged); 2 m keeps grades smooth
UV_TILE_M = 1.0                # 1 UV unit = 1 metre (world-scale UVs)
LENGTH_TOLERANCE_M_PER_KM = 0.01

COLORS = {  # placeholder materials (real PBR materials come in Phase 5)
    "road": (0.08, 0.08, 0.085, 1.0),
    "curb": (0.55, 0.55, 0.52, 1.0),
    "sidewalk": (0.42, 0.40, 0.37, 1.0),
    "terrain": (0.22, 0.25, 0.16, 1.0),
    "building": (0.72, 0.70, 0.66, 1.0),              # height from data / estimate
    "building_placeholder": (0.60, 0.42, 0.62, 1.0),  # height is a PLACEHOLDER
    "landmark": (0.85, 0.66, 0.30, 1.0),
    "metal": (0.18, 0.19, 0.20, 1.0),         # poles, frames
    "prop_accent": (0.85, 0.80, 0.55, 1.0),   # lamp heads, signal heads, plates, seats
    "paint_white": (0.90, 0.90, 0.88, 1.0),   # road markings
    "sign_unknown": (0.55, 0.55, 0.55, 1.0),  # sign face without texture / known colour
    "glass": (0.95, 0.93, 0.85, 1.0),         # lamp globes
    "roof": (0.45, 0.43, 0.42, 1.0),
}

# debug material key -> PBR catalog material (MATERIAL_MODE = "pbr")
PBR_MATERIALS = {
    "road": "asphalt", "curb": "curb_painted", "sidewalk": "sidewalk_andesite", "terrain": "terrain",
    "landmark": "wall_landmark", "metal": "metal_lamp_paint", "prop_accent": "metal_dark",
    "paint_white": "road_paint_white", "sign_unknown": "sign_unknown", "glass": "lamp_glass",
    "roof": "roof_flat",
}
WALL_VARIANTS = ("wall_plaster_1", "wall_plaster_2", "wall_plaster_3", "wall_plaster_4")

# Reload order matters: a module must come after the modules it imports.
MODULES = ("blender_mesh", "coordinate", "road_data", "road_generator", "spatial", "dem", "terrain_generator",
           "sidewalk_generator", "building_data", "building_generator", "props_generator",
           "marking_generator", "signage_generator", "mesh_primitives", "asset_lamp_asia_afrika",
           "vegetation_generator", "asset_street_furniture", "facade_generator", "tree_generator", "river_generator",
           "forecourt_generator", "junction_generator",
           "material_generator", "lod_generator", "kml_export",
           "blender_scene", "debug_draw")


# ---------------------------------------------------------------------------
def find_project_root():
    candidates = []
    if PROJECT_ROOT_OVERRIDE:
        candidates.append(PROJECT_ROOT_OVERRIDE)
    if "__file__" in globals():  # blender --python scripts/build_map.py
        candidates.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    space = getattr(bpy.context, "space_data", None)  # Text Editor
    text = getattr(space, "text", None) if space else None
    if text is not None and text.filepath:
        candidates.append(os.path.dirname(os.path.dirname(bpy.path.abspath(text.filepath))))
    for t in bpy.data.texts:
        if t.filepath and os.path.basename(t.filepath) == "build_map.py":
            candidates.append(os.path.dirname(os.path.dirname(bpy.path.abspath(t.filepath))))
    for root in candidates:
        if os.path.isfile(os.path.join(root, "data", "project.json")):
            return os.path.normpath(root)
    raise RuntimeError("Project root not found. Open build_map.py from disk in the Text Editor, "
                       "or set PROJECT_ROOT_OVERRIDE.\nTried: " + "; ".join(candidates))


def import_modules(scripts_dir):
    """Import (and reload, so edits apply without restarting Blender)."""
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    mods = {}
    for name in MODULES:
        mod = sys.modules.get(name)
        mods[name] = importlib.reload(mod) if mod else importlib.import_module(name)
    return mods


def prop_collection(kind):
    """Street lamps (generic or road-specific models) -> STREET_LIGHTS, rest -> PROPS."""
    return "STREET_LIGHTS" if kind.startswith("street_lamp") else "PROPS"


def build_street_items(root, project, georef, terrain_grid, road_layouts, road_meta, colls, mats,
                       kml_doc, log, m):
    """Phase 4: props (OSM points), zebra crossings, reference-based signage."""
    props_gen, marking_gen, sign_gen = m["props_generator"], m["marking_generator"], m["signage_generator"]
    mesh_mod, spatial, scene_mod, debug = m["blender_mesh"], m["spatial"], m["blender_scene"], m["debug_draw"]

    def ground_z(xy, z=None):
        if z is not None:
            return z
        if terrain_grid is None:
            return 0.0
        X, Y, Z = terrain_grid
        return float(spatial.sample_regular_grid(X, Y, Z, [xy[0]], [xy[1]])[0])

    with open(os.path.join(root, project["prop_catalog_file"]), encoding="utf-8") as fh:
        catalog = json.load(fh)
    points = []
    for rel_path in project.get("prop_files", []):
        with open(os.path.join(root, rel_path), encoding="utf-8") as fh:
            points += json.load(fh)["features"]
    roads = props_gen.prepare_roads(road_layouts, road_meta)

    # --- props ---------------------------------------------------------------
    # Detailed assets (with LODs) declared in the catalog via "asset_file"
    asset_params = {}
    for kind, spec in catalog["types"].items():
        if spec.get("asset_file"):
            with open(os.path.join(root, spec["asset_file"]), encoding="utf-8") as fh:
                asset_params[kind] = json.load(fh)
    special_lamps = ({"kind": "street_lamp_asia_afrika",
                      "roads": asset_params["street_lamp_asia_afrika"]["applies_to_roads"]}
                     if "street_lamp_asia_afrika" in asset_params else None)
    asset_builders = {"street_lamp_asia_afrika": m["asset_lamp_asia_afrika"].build_lamp}
    furniture_path = os.path.join(root, project.get("street_furniture_file", ""))
    furniture = {"assets": {}, "patterns": {}}
    if os.path.isfile(furniture_path):
        with open(furniture_path, encoding="utf-8") as fh:
            furniture = json.load(fh)
        for kind, spec in furniture["assets"].items():
            asset_params[kind] = spec
            asset_builders[kind] = m["asset_street_furniture"].ASSETS[kind]

    def slot_materials(geo, kind):
        """Materials for a prop mesh: named slots from detailed assets, else metal + accent."""
        if "material_slots" in geo:
            lib = mats.get("_library")
            fallback = {"lamp_glass": "glass", "metal_lamp_paint": "metal"}
            return [lib[n] if lib else mats.get(fallback.get(n, ""), mats["prop_accent"]) for n in geo["material_slots"]]
        return [mats["metal"], mats["glass"] if kind.startswith("street_lamp") else mats["prop_accent"]]

    if BUILD_PROPS and points:
        placements, skipped, markers = props_gen.plan_props(points, roads, georef, special_lamps)
        gone = set(furniture.get("remove_osm_nodes", {}))           # user-checked removals (data/props/street_furniture.json)
        skipped += [dict(p_, kind=p_["prop_type"], reason="removed: " + furniture["remove_osm_nodes"][p_["osm_id"]])
                    for p_ in placements if p_["osm_id"] in gone]
        placements = [p_ for p_ in placements if p_["osm_id"] not in gone]
        if furniture["patterns"]:
            crossings = marking_gen.plan_crossings(points, roads, georef, props_gen.classify_point, True)
            avoid_s = {}
            for c in crossings[0] + crossings[1]:
                avoid_s.setdefault(c["road"]["road_id"], []).append(c["s"])
            pattern_items = props_gen.plan_patterns(roads, furniture["patterns"],
                                                    [p["xy"] for p in placements], avoid_s)
            log(f"\npattern furniture placed: " + ", ".join(
                f"{k}: {sum(1 for p in pattern_items if p['prop_type'] == k)}" for k in furniture["patterns"]))
            placements += pattern_items
        shared, counts, arrows = {}, {}, []
        for p in placements:
            kind = p["prop_type"]
            lods = list(asset_params[kind]["lod"]) if kind in asset_params else ["LOD0"]
            n_var = asset_params.get(kind, {}).get("variants", 1)
            variant = zlib.crc32(p["osm_id"].encode()) % n_var        # deterministic per object
            for lod in lods:
                if (kind, lod, variant) not in shared:
                    if kind in asset_params:
                        extra = {"variant": variant} if n_var > 1 else {}
                        geo = asset_builders[kind](asset_params[kind], lod, **extra)
                    else:
                        geo = props_gen.MODELS[kind](catalog["types"][kind])
                    shared[(kind, lod, variant)] = mesh_mod.create_shared_mesh(
                        f"PROPMESH_{kind}_{lod}" + (f"_v{variant}" if n_var > 1 else ""), geo,
                        slot_materials(geo, kind), smooth=kind in asset_params)
            z = ground_z(p["xy"], p["z"])
            yaw = mesh_mod.yaw_from_direction(*p["facing"]) if p["facing"] else 0.0
            n = counts.get(kind, 0)
            counts[kind] = n + 1
            base_coll = colls[prop_collection(kind)]
            for lod in lods:
                coll = base_coll if lod == "LOD0" else scene_mod.ensure_child_collection(
                    base_coll, f"{base_coll.name}_FAR_LODS")
                lod_cfg = asset_params[kind]["lod"][lod] if kind in asset_params else {}
                mesh_mod.create_instance(
                    f"{kind.upper()}_{p['osm_id']}" + (f"_{n}" if kind == "traffic_signal" else "")
                    + ("" if lod == "LOD0" else f"_{lod}"),
                    shared[(kind, lod, variant)], coll, (p["xy"][0], p["xy"][1], z), yaw, {
                        "bam_type": kind, "lod_level": lod, "osm_id": p["osm_id"], "name": p["name"],
                        "source": "OpenStreetMap (ODbL)", "reference_date": p["reference_date"],
                        "osm_data_timestamp": p["osm_data_timestamp"],
                        "position_status": p["position_status"], "facing_status": p["facing_status"],
                        "model_status": (catalog["types"].get(kind) or asset_params.get(kind, {})).get("status", "UNKNOWN"),
                        "lod_in_m": float(lod_cfg.get("visible_from_m", 0.0)),
                        "lod_out_m": float(lod_cfg.get("visible_to_m", 0.0)),
                        "confidence": "position: medium" if p["position_status"] == "OSM node" else "position: low",
                    })
            if p["facing"]:
                arrows.append((p["xy"][0], p["xy"][1], z + 0.3, *p["facing"]))
            folder = ("Props (OSM position)" if p["position_status"] == "OSM node" else
                      "Props (PATTERN placement)" if p["position_status"].startswith("PATTERN") else
                      "Props (DERIVED position)")
            lat, lon, _ = georef.to_wgs84(*p["xy"])
            kml_doc.point_wgs84(folder, f"{kind} {p['name']}".strip(), lat, lon,
                                f"{p['osm_id']} - {p['position_status']}")
        # far LOD variants overlap LOD0 in the viewport: keep them hidden (still exported)
        for name in ("STREET_LIGHTS_FAR_LODS", "PROPS_FAR_LODS"):
            scene_mod.set_collection_visible(name, False)
        log(f"\nprops placed: " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
        derived = [p for p in placements if p["position_status"].startswith("DERIVED")]
        log(f"  positions DERIVED (snapped to kerb): {len(derived)}")
        for p in derived:
            log(f"    {p['prop_type']} {p['osm_id']} {p['name']}: {p['position_status']}")
        log(f"  skipped (would be an obstacle / side road pending): {len(skipped)}")
        for s in skipped:
            log(f"    {s['kind']} {s['osm_id']} {s['name']}: {s['reason']}")
        log(f"  marker only (shape/size unknown): {len(markers)}")
        for s in skipped + markers:
            lat, lon, _ = georef.to_wgs84(*s["xy"])
            kml_doc.point_wgs84("Props skipped / marker only", s.get("kind", ""), lat, lon,
                                f"{s['osm_id']} - {s['reason']}")
        if DEBUG_PROPS:
            debug.draw_point_markers([dict(s, xyz=(s["xy"][0], s["xy"][1], ground_z(s["xy"]) + 1.0))
                                      for s in skipped], colls["DEBUG_PROPS"], "DEBUG_PROP_SKIPPED", "CUBE", 0.5)
            debug.draw_point_markers([dict(s, xyz=(s["xy"][0], s["xy"][1], ground_z(s["xy"]) + 1.0))
                                      for s in markers], colls["DEBUG_PROPS"], "DEBUG_PROP_MARKER")
            debug.draw_facing_arrows(arrows, colls["DEBUG_PROPS"], "DEBUG_PROPS_facing")

    # --- zebra crossings -----------------------------------------------------
    if BUILD_MARKINGS and points:
        build, not_built = marking_gen.plan_crossings(
            points, roads, georef, props_gen.classify_point,
            catalog["zebra_crossing"].get("mark_uncontrolled", False))
        made = 0
        for c in build:
            road = c["road"]
            geo = marking_gen.zebra_geometry(road["centerline"], c["s"], road["layout"]["L"]["road_edge"],
                                             catalog["zebra_crossing"])
            if geo is None:
                continue
            made += 1
            mesh_mod.create_mesh_object(f"MARKING_ZEBRA_{c['osm_id']}", geo, colls["ROAD"], mats["paint_white"], {
                "bam_type": "road_marking", "marking": "zebra_crossing", "osm_id": c["osm_id"],
                "road_id": road["road_id"], "s_m": round(c["s"], 2), "source": "OpenStreetMap (ODbL)",
                "reference_date": c["reference_date"], "crossing_status": c["status"],
                "model_status": catalog["zebra_crossing"]["status"]})
            lat, lon, _ = georef.to_wgs84(*c["xy"])
            kml_doc.point_wgs84("Zebra crossings", c["osm_id"], lat, lon, c["status"])
        log(f"\nzebra crossings built: {made}")
        for c in build:
            log(f"    {c['osm_id']} at s {c['s']:.1f} m: {c['status']}")
        log(f"  crossings on the road WITHOUT markings: {len(not_built)}")
        for c in not_built:
            log(f"    {c['osm_id']} at s {c['s']:.1f} m: {c['status']}")

        # lane lines and cycle-lane paint (road_overrides "lane_markings")
        for road in roads:
            meta = road_meta.get(road["road_id"], {})
            if not meta.get("lane_markings"):
                continue
            zebra_s = [c["s"] for c in build if c["road"] is road]
            white, green = marking_gen.lane_markings_geometry(road["centerline"], meta["half_width"],
                                                              meta["lane_markings"], zebra_s)
            props = {"bam_type": "road_marking", "road_id": road["road_id"],
                     "marking_status": meta["lane_markings"].get("status", "UNKNOWN")}
            if white:
                mesh_mod.create_mesh_object(f"MARKING_LANES_{road['road_id']}", white, colls["ROAD"],
                                            mats["paint_white"], dict(props, marking="lane_lines"))
            if green:
                mesh_mod.create_mesh_object(f"MARKING_BIKELANE_{road['road_id']}", green, colls["ROAD"],
                                            mats.get("bike_lane", mats["paint_white"]),
                                            dict(props, marking="cycle_lane_paint"))
            log(f"  lane markings on {road['road_id']}: {len(white['faces']) if white else 0} line faces, "
                f"{len(green['faces']) if green else 0} cycle-lane faces ({meta['lane_markings'].get('status', '')[:60]}...)")

    # --- signage -------------------------------------------------------------
    sign_path = os.path.join(root, project.get("signage_file", ""))
    if BUILD_SIGNAGE and os.path.isfile(sign_path):
        with open(sign_path, encoding="utf-8") as fh:
            signs, rejected = sign_gen.plan_signs(json.load(fh))
        arrows = []
        for sign in signs:
            x, y = (sign["xy_local"] if sign.get("xy_local")
                    else georef.to_local(sign["lat"], sign["lon"])[:2])
            c = props_gen.classify_point(x, y, roads) if roads else None
            z = ground_z((x, y), props_gen._surface_z(c) if c else None)
            texture = sign.get("texture")
            if texture and os.path.isfile(os.path.join(root, texture)):
                face = scene_mod.get_image_material(f"MAT_sign_{os.path.basename(texture)}",
                                                    os.path.join(root, texture))
            else:
                rgba = scene_mod.hex_to_rgba((sign.get("colors") or {}).get("background"))
                face = (scene_mod.get_placeholder_material(f"MAT_sign_{sign['id']}", rgba)
                        if rgba != (0.5, 0.5, 0.5, 1.0) else mats["sign_unknown"])
            geo = sign_gen.sign_geometry(sign)
            obj = mesh_mod.create_mesh_object(f"SIGN_{sign['id']}", geo, colls["SIGNAGE"], None, {
                "bam_type": "sign", **{k: str(v) for k, v in sign.items() if k not in ("lat", "lon")},
                "lat": sign.get("lat", ""), "lon": sign.get("lon", "")})
            lib_ = mats.get("_library") or {}
            obj.data.materials.append(lib_.get("metal_lamp_paint", mats["metal"]))   # same paint as the lamp poles
            obj.data.materials.append(face)
            obj.data.polygons.foreach_set("material_index", geo["material_indices"])
            obj.location = (x, y, z)
            dx, dy = sign_gen.bearing_to_direction(sign["facing_bearing_deg"])
            obj.rotation_euler = (0.0, 0.0, mesh_mod.yaw_from_direction(dx, dy))
            arrows.append((x, y, z + sign["bottom_height_m"], dx, dy))
        log(f"\nsignage: {len(signs)} sign(s) built from references, {len(rejected)} rejected")
        for sid, problems in rejected:
            log(f"    rejected {sid}: {', '.join(problems)}")
        if DEBUG_SIGNAGE:
            debug.draw_facing_arrows(arrows, colls["DEBUG_SIGNAGE"], "DEBUG_SIGNAGE_facing")


SHARP_ROADS = {"OSM_1232501589"}   # measured s-ranges (sidewalk segments, markings) depend on its exact line


def road_chains(cls, join_m=4.5, max_turn_deg=45.0):
    """Group ways that continue each other end to end (OSM splits one street into several ways).
    cls: {road_id: centerline}. Returns [[(road_id, reversed), ...], ...] in driving order."""
    def end_info(cl, end):
        p = cl[0] if end == "start" else cl[-1]
        q = next((c for c in (cl if end == "start" else cl[::-1]) if math.hypot(c[0] - p[0], c[1] - p[1]) > 6.0),
                 cl[-1] if end == "start" else cl[0])
        L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
        return p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L)          # direction into the road
    ends = {(rid, e): end_info(cl, e) for rid, cl in cls.items() for e in ("start", "end")}
    link = {}
    for (r1, e1), (p1, v1) in ends.items():
        best = None
        for (r2, e2), (p2, v2) in ends.items():
            if r2 == r1:
                continue
            d = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if d < join_m and v1[0] * v2[0] + v1[1] * v2[1] < -math.cos(math.radians(max_turn_deg)) \
                    and (best is None or d < best[0]):
                best = (d, (r2, e2))
        if best:
            link[(r1, e1)] = best[1]
    link = {k: v for k, v in link.items() if link.get(v) == k}       # mutual best matches only
    chains, seen = [], set()
    for rid in cls:
        if rid in seen:
            continue
        head, rev = rid, False                                       # walk back to the chain head
        guard = 0
        while (head, "end" if rev else "start") in link and guard < 50:
            nxt, e = link[(head, "end" if rev else "start")]
            if nxt == rid:
                break
            head, rev = nxt, e == "start"
            guard += 1
        chain, cur, cur_rev = [], head, rev
        while cur not in seen:
            seen.add(cur)
            chain.append((cur, cur_rev))
            out_end = "start" if cur_rev else "end"
            if (cur, out_end) not in link:
                break
            cur, e = link[(cur, out_end)]
            cur_rev = e == "end"
        chains.append(chain)
    return chains


def round_kinks(pts, max_cut_m=6.0, min_turn_deg=3.0, steps=8):
    """Replace every kink of a polyline by a quadratic Bezier between points max_cut_m before / after it
    (limited to 45 % of the way to the neighbouring kinks / ends). Ends stay where they are."""
    s = [0.0]
    for p, q in zip(pts, pts[1:]):
        s.append(s[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    kinks = []
    for i in range(1, len(pts) - 1):
        a = math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0])
        b = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
        turn = abs((b - a + math.pi) % (2 * math.pi) - math.pi)
        if math.degrees(turn) > min_turn_deg:
            kinks.append(i)
    if not kinks:
        return pts

    def at(sv):
        sv = max(0.0, min(s[-1], sv))
        for i in range(len(s) - 1):
            if s[i] <= sv <= s[i + 1]:
                f = (sv - s[i]) / ((s[i + 1] - s[i]) or 1e-9)
                return tuple(pts[i][j] + (pts[i + 1][j] - pts[i][j]) * f for j in range(len(pts[i])))
        return pts[-1]

    marks = [0.0] + [s[i] for i in kinks] + [s[-1]]
    out, last_s = [pts[0]], 0.0
    for n, i in enumerate(kinks, 1):
        c = min(max_cut_m, 0.45 * (marks[n] - marks[n - 1]), 0.45 * (marks[n + 1] - marks[n]))
        if c < 0.3:
            continue
        s0, s1 = s[i] - c, s[i] + c
        out += [p for p, sv in zip(pts, s) if last_s < sv < s0]
        A, V, B = at(s0), pts[i], at(s1)
        for k in range(steps + 1):
            t = k / steps
            out.append(tuple((1 - t) ** 2 * A[j] + 2 * (1 - t) * t * V[j] + t * t * B[j] for j in range(len(A))))
        last_s = s1
    out += [p for p, sv in zip(pts, s) if sv > last_s]
    return out


def driveway_gaps(root, road_id, centerline):
    """Sidewalk + kerb cuts where a forecourt driveway (data/props/forecourts.json) meets this road."""
    path = os.path.join(root, "data", "props", "forecourts.json")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    s_list = [0.0]
    for p, q in zip(centerline, centerline[1:]):
        s_list.append(s_list[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    out = []
    for sp in cfg.get("street_parking", []):              # kerb-side parking: the street sidewalk is cut
        if sp["road_id"] != road_id:
            continue
        ss = []
        for x, y in sp["front"]:
            best = None
            for i in range(len(centerline) - 1):
                p, q = centerline[i], centerline[i + 1]
                dx, dy = q[0] - p[0], q[1] - p[1]
                L2 = dx * dx + dy * dy or 1e-9
                f = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / L2))
                dd = math.hypot(p[0] + dx * f - x, p[1] + dy * f - y)
                if best is None or dd < best[0]:
                    best = (dd, s_list[i] + f * (s_list[i + 1] - s_list[i]))
            ss.append(best[1])
        out.append({"s0": min(ss) - 0.5, "s1": max(ss) + 0.5, "side": sp["side"], "name": f"{sp['id']} parking",
                    "status": "kerb-side parking (forecourts.json)"})
    for fc in cfg.get("forecourts", []):
        if fc.get("street_road_id") != road_id:
            continue
        for xa, xb in fc["driveway_gaps"]:
            ss = []
            for x in (xa, xb):                            # s where the centreline passes x (street runs along X)
                i = min(range(len(centerline) - 1), key=lambda k: abs((centerline[k][0] + centerline[k + 1][0]) / 2 - x))
                p, q = centerline[i], centerline[i + 1]
                f = (x - p[0]) / ((q[0] - p[0]) or 1e-9)
                ss.append(s_list[i] + max(0.0, min(1.0, f)) * (s_list[i + 1] - s_list[i]))
            out.append({"s0": min(ss), "s1": max(ss), "side": fc["street_side"], "name": f"{fc['id']} driveway",
                        "status": "driveway cut (forecourts.json)"})
    return out


RIVER_RINGS = []        # filled by build_rivers, used to keep trees out of the water
FORECOURT_TREE_ROWS = []  # filled by build_forecourts (small cypress behind the hedges)


def build_forecourts(root, project, georef, colls, mats, log, m):
    """Hotel forecourts (paved pad, hedge, sign wall, lobby, kerb ramps) and garden fences
    from data/props/forecourts.json. Needs the sidewalks / curbs / roads already built."""
    path = os.path.join(root, "data", "props", "forecourts.json")
    lib = mats.get("_library")
    if not os.path.isfile(path) or not lib:
        return
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    rings = {}
    for rel in project.get("building_files", []):
        bl, _ = m["building_data"].load_buildings(os.path.join(root, rel), georef, None, log=lambda *a: None)
        rings.update({b.building_id: [tuple(p[:2]) for p in b.outer] for b in bl})
    fg, mesh_mod = m["forecourt_generator"], m["blender_mesh"]
    log("\nforecourts / garden fences:")
    for fc in cfg.get("forecourts", []):
        made = fg.build_forecourt(fc, rings[fc["building_id"]], lib, colls["PROPS"], mesh_mod, log)
        cy = fc.get("cypress")
        pad = bpy.data.objects.get(fc["pad"]["object"])
        if cy and made and pad:
            edge = {}                                    # sidewalk-edge y per x from the pad's street-side verts
            for v in pad.data.vertices:
                k = round(v.co.x * 2)
                if k not in edge or v.co.y * fc.get("side_sign", 1.0) > edge[k] * fc.get("side_sign", 1.0):
                    edge[k] = v.co.y
            for xa, xb in cy["x_ranges"]:
                ka, kb = min(edge, key=lambda k: abs(k / 2 - xa)), min(edge, key=lambda k: abs(k / 2 - xb))
                sgn = fc.get("side_sign", 1.0)
                FORECOURT_TREE_ROWS.append({
                    "name": f"{fc['id']} cypress {xa:.0f}-{xb:.0f}", "preset": "cypress",
                    "from": [ka / 2, edge[ka] - sgn * cy["setback_m"]], "to": [kb / 2, edge[kb] - sgn * cy["setback_m"]],
                    "spacing_m": cy["spacing_m"], "height_m": cy["height_m"], "crown_radius_m": cy["crown_radius_m"],
                    "clear_detections_m": 3.0, "status": cy["status"]})
    for fe in cfg.get("fences", []):
        fg.build_perimeter_fence(fe, rings[fe["building_id"]], lib, colls["PROPS"], mesh_mod, log)
    if cfg.get("lights"):
        fg.build_lights(cfg["lights"], rings, lib, colls["PROPS"], mesh_mod, log)
    for sc in cfg.get("sculptures", []):
        fg.build_sculpture(sc, lib, colls["PROPS"], mesh_mod, log)
    for gt in cfg.get("gates", []):
        fg.build_gate(gt, lib, colls["PROPS"], mesh_mod, log)
    for sp in cfg.get("street_parking", []):
        if sp.get("cut_only"):                            # sidewalk + kerb cut only: the lot builds its own apron
            continue
        fg.build_street_parking(sp, lib, colls["ROAD"], mesh_mod, log)
    if cfg.get("road_decals"):
        fg.build_road_decals(cfg["road_decals"], lib, colls["ROAD"], mesh_mod, log)


def build_rivers(root, project, georef, terrain_grid, colls, mats, log, m):
    """Open river channels from data/hydro/*.json cut into the terrain (river_generator)."""
    river_gen, mesh_mod, spatial = m["river_generator"], m["blender_mesh"], m["spatial"]
    terrain = bpy.data.objects.get("TERRAIN_main")
    lib = mats.get("_library")
    if terrain is None or terrain_grid is None or not lib:
        log("\nrivers: skipped (needs the terrain and PBR materials)")
        return
    X, Y, Z = terrain_grid

    def sample_z(x, y):
        return float(spatial.sample_regular_grid(X, Y, Z, [x], [y])[0])

    hydro_dir = os.path.join(root, "data", "hydro")
    for fname in sorted(os.listdir(hydro_dir)) if os.path.isdir(hydro_dir) else []:
        if not fname.endswith(".json"):
            continue
        with open(os.path.join(hydro_dir, fname), encoding="utf-8") as fh:
            data = json.load(fh)
        for k, r in enumerate(data["rivers"]):
            ring = [georef.to_local(lat, lon)[:2] for lat, lon in r["ring_latlon"]]
            ring = river_gen.prepare_ring(ring, r.get("max_y_m"))
            RIVER_RINGS.append(ring)
            tag = f"{os.path.splitext(fname)[0]}_{k}"
            props = {"bam_type": "river", "name": r["name"], "osm_way": str(r.get("osm_way", "")),
                     "source": "OpenStreetMap (ODbL)", "model_status": r["status"]}
            fill, n_cells = river_gen.cut_terrain(terrain, terrain_grid, ring, sample_z)
            mesh_mod.create_mesh_object(f"TERRAIN_riverbank_{tag}", fill, colls["TERRAIN"], [lib["terrain"]],
                                        dict(props, part="bank fill"))
            walls, bed, water, fence = river_gen.channel_geometry(ring, sample_z, r)
            mesh_mod.create_mesh_object(f"RIVER_WALL_{tag}", walls, colls["TERRAIN"], [lib["concrete"]],
                                        dict(props, part="channel walls"))
            bed["material_indices"] = [0]
            mesh_mod.create_mesh_object(f"TERRAIN_riverbed_{tag}", bed, colls["TERRAIN"], [lib["stone_rough"]],
                                        dict(props, part="river bed"))
            water["material_indices"] = [0]
            mesh_mod.create_mesh_object(f"RIVER_WATER_{tag}", water, colls["TERRAIN"], [lib["river_water"]],
                                        dict(props, part="water"))
            if fence:
                fence["material_indices"] = [0] * len(fence["faces"])
                mesh_mod.create_mesh_object(f"RIVER_FENCE_{tag}", fence, colls["TERRAIN"], [lib["metal_dark"]],
                                            dict(props, part="fence"))
            log(f"\nriver {r['name']}: {len(ring)} outline points, {n_cells} terrain cells replaced by a bank fill")


def build_road_wear(road_meta, colls, mats, log):
    """Alpha decal copy of every road with lane markings (wheel paths, oil, kerb grit).
    The road mesh UVs are metres (U across from one edge, V along), so the decal keeps them."""
    lib = mats.get("_library")
    if not lib:
        return
    for rid, meta in road_meta.items():
        road = bpy.data.objects.get(f"ROAD_{rid}")
        if road is None or not meta.get("lane_markings"):
            continue
        me = road.data.copy()
        for v in me.vertices:
            v.co.z += 0.006
        me.materials.clear()
        me.materials.append(lib["road_wear"])
        for p in me.polygons:
            p.material_index = 0
        obj = bpy.data.objects.new(f"DECAL_ROADWEAR_{rid}", me)
        colls["ROAD"].objects.link(obj)
        obj.matrix_world = road.matrix_world.copy()
        obj.visible_shadow = False
        obj["bam_generated"] = True
        obj["bam_type"] = "road_marking"
        obj["ac_alpha_blend"] = True
        obj["model_status"] = "PROCEDURAL wear decal (wheel paths, oil, kerb grit)"
        log(f"  road wear decal on {rid}")


def build_trees(root, project, georef, terrain_grid, road_layouts, road_meta, colls, mats, kml_doc, log, m):
    """Trees: detected crowns (aerial imagery analysis) + configured rows, as
    instances of procedural preset meshes (tree_generator) with three LODs."""
    tree_gen, props_gen, spatial = m["tree_generator"], m["props_generator"], m["spatial"]
    mesh_mod, scene_mod, building_data = m["blender_mesh"], m["blender_scene"], m["building_data"]
    with open(os.path.join(root, project["tree_config_file"]), encoding="utf-8") as fh:
        cfg = json.load(fh)
    with open(os.path.join(root, cfg["detections_file"]), encoding="utf-8") as fh:
        feats = json.load(fh)["features"]
    lib = mats.get("_library")
    if not lib:
        log("\ntrees: skipped (needs MATERIAL_MODE = 'pbr' for the leaf cards)")
        return
    roads = props_gen.prepare_roads(road_layouts, road_meta)

    def ground_z(xy, z=None):
        if z is not None:
            return z
        if terrain_grid is None:
            return 0.0
        X, Y, Z = terrain_grid
        return float(spatial.sample_regular_grid(X, Y, Z, [xy[0]], [xy[1]])[0])

    # building footprints on a coarse grid (a trunk may not stand inside a building)
    rings, cell = [], 25.0
    for rel in project.get("building_files", []):
        bl, _ = building_data.load_buildings(os.path.join(root, rel), georef, None, log=lambda *a: None)
        rings += [b.outer for b in bl]
    grid = {}
    for k, ring in enumerate(rings):
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        for gx in range(int(min(xs) // cell), int(max(xs) // cell) + 1):
            for gy in range(int(min(ys) // cell), int(max(ys) // cell) + 1):
                grid.setdefault((gx, gy), []).append(k)

    def inside_building(x, y):
        for k in grid.get((int(x // cell), int(y // cell)), []):
            ring, inside = rings[k], False
            for i in range(len(ring)):
                (xa, ya), (xb, yb) = ring[i], ring[i - 1]
                if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
                    inside = not inside
            if inside:
                return True
        return False

    def zone_of(x, y):
        hits = [z for z in cfg.get("zones", [])
                if z["box_xy"][0] <= x <= z["box_xy"][2] and z["box_xy"][1] <= y <= z["box_xy"][3]]
        drops = [z for z in hits if z.get("drop")]
        return (drops or hits or [None])[0]

    dropped = {}

    def drop(reason):
        dropped[reason] = dropped.get(reason, 0) + 1

    trees = []
    for f in feats:
        lon, lat = f["geometry"]["coordinates"]
        x, y, _ = georef.to_local(lat, lon)
        trees.append({"x": x, "y": y, "crown_radius_m": f["properties"]["crown_radius_m"], "id": f["properties"]["id"],
                      "source": f["properties"]["source"], "status": "DETECTED crown (aerial imagery), ESTIMATED"})
    n_detected = len(trees)
    trees = tree_gen.thin_detections(trees, **cfg["thin"])
    for t in trees:                                          # per-tree corrections from references
        ov = cfg.get("tree_overrides", {}).get(t["id"])
        if ov:
            t.update(x=ov["xy"][0], y=ov["xy"][1], preset=ov["preset"], height_m=ov["height_m"],
                     crown_radius_m=ov["crown_radius_m"], fixed=True, status=ov["status"])
    drop_frag = n_detected - len(trees)
    row_trees = []
    for row in cfg.get("rows", []) + FORECOURT_TREE_ROWS:
        (xa, ya), (xb, yb) = row["from"], row["to"]
        n = max(1, int(math.hypot(xb - xa, yb - ya) // row["spacing_m"]) + 1)
        for k in range(n):
            t = k / max(n - 1, 1)
            row_trees.append({"x": xa + (xb - xa) * t, "y": ya + (yb - ya) * t, "crown_radius_m": row["crown_radius_m"],
                              "height_m": row["height_m"], "preset": row["preset"], "id": f"ROW{len(row_trees):03d}",
                              "source": "tree_config rows", "status": row["status"], "clear": row["clear_detections_m"]})
    trees = [t for t in trees if all(math.hypot(t["x"] - r["x"], t["y"] - r["y"]) > r["clear"] for r in row_trees)]

    placed = []
    for t in trees + row_trees:
        if not t.get("preset") and t["crown_radius_m"] < cfg.get("min_crown_radius_m", 0.0):
            drop("crown smaller than min_crown_radius_m")
            continue
        z_info = zone_of(t["x"], t["y"])
        if z_info and z_info.get("drop") and not t.get("preset"):     # configured rows stay
            drop("zone: " + z_info["name"])
            continue
        c = props_gen.classify_point(t["x"], t["y"], roads)
        if c is None or c["d"] > cfg["max_road_distance_m"]:
            drop("far from the roads")
            continue
        if c["zone"] in ("carriageway", "side_road_mouth") and not t.get("fixed"):
            edge = c["info"]["road_edge"]
            if abs(c["lateral"]) <= edge - cfg["carriageway_nudge_m"]:
                drop("crown centre over the carriageway (overhanging tree, trunk position unknown)")
                continue
            nx, ny = -c["tangent"][1], c["tangent"][0]               # crown centre just over the kerb:
            shift = (edge + 0.6 - abs(c["lateral"])) * (1.0 if c["lateral"] >= 0 else -1.0)   # trunk onto the sidewalk
            t = dict(t, x=t["x"] + nx * shift, y=t["y"] + ny * shift, status=t["status"] + "; trunk moved onto the sidewalk")
            c = props_gen.classify_point(t["x"], t["y"], roads)
            z_info = zone_of(t["x"], t["y"])                     # the nudged trunk may land in a drop zone
            if z_info and z_info.get("drop"):                     # (1994 Coffee driveway tree, user 2026-12-17)
                drop("zone: " + z_info["name"])
                continue
        if any(m["river_generator"]._inside(r, t["x"], t["y"]) for r in RIVER_RINGS):
            drop("in the river")
            continue
        if inside_building(t["x"], t["y"]):
            drop("inside a building footprint")
            continue
        for sz in cfg.get("side_zones", []):
            if (not t.get("preset") and c and c["road"]["road_id"] == sz["road_id"] and c["side"] == sz["side"]
                    and sz["x_range"][0] <= t["x"] <= sz["x_range"][1]
                    and t["crown_radius_m"] <= sz.get("max_crown_radius_m", 99.0)):
                t = dict(t, preset=sz["preset"], status=t["status"] + "; " + sz["name"])
        preset = t.get("preset") or (z_info["preset"] if z_info else
                                     cfg["large_preset"]["preset"]
                                     if t["crown_radius_m"] >= cfg["large_preset"]["min_crown_radius_m"]
                                     else cfg["default_preset"])
        placed.append(dict(t, preset=preset, z=ground_z((t["x"], t["y"]), props_gen._surface_z(c) if c else None)))

    shared, counts = {}, {}
    base_coll = colls["VEGETATION"]
    far = scene_mod.ensure_child_collection(base_coll, "VEGETATION_FAR_LODS")
    for t in placed:
        p = cfg["presets"][t["preset"]]
        variant = zlib.crc32(t["id"].encode()) % cfg["variants"]
        h = t.get("height_m") or tree_gen.height_from_crown(p, t["crown_radius_m"])
        sxy, sz = t["crown_radius_m"] / p["ref_crown_radius_m"], h / p["ref_height_m"]
        yaw = (zlib.crc32((t["id"] + "yaw").encode()) % 360) * math.pi / 180.0
        counts[t["preset"]] = counts.get(t["preset"], 0) + 1
        for lod, lod_cfg in cfg["lod"].items():
            key = (t["preset"], variant, lod)
            if key not in shared:
                geo = tree_gen.build_tree(p, lod, variant)
                shared[key] = mesh_mod.create_shared_mesh(f"TREEMESH_{t['preset']}_{lod}_v{variant}", geo,
                                                          [lib[n] for n in geo["material_slots"]])
            obj = mesh_mod.create_instance(
                f"TREE_{t['id']}" + ("" if lod == "LOD0" else f"_{lod}"), shared[key],
                base_coll if lod == "LOD0" else far, (t["x"], t["y"], t["z"]), yaw, {
                    "bam_type": "tree", "lod_level": lod, "tree_preset": t["preset"],
                    "crown_radius_m": round(t["crown_radius_m"], 2), "height_m": round(h, 2),
                    "source": t["source"], "position_status": t["status"], "model_status": p["status"],
                    "lod_in_m": float(lod_cfg.get("visible_from_m", 0.0)),
                    "lod_out_m": float(lod_cfg.get("visible_to_m", 0.0))})
            obj.scale = (sxy, sxy, sz)
        lat, lon, _ = georef.to_wgs84(t["x"], t["y"])
        kml_doc.point_wgs84("Trees", t["preset"], lat, lon, f"{t['id']} r {t['crown_radius_m']} m")
    scene_mod.set_collection_visible("VEGETATION_FAR_LODS", False)
    log(f"\ntrees placed: {len(placed)} (" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + ")")
    log(f"  detections {n_detected}, crown fragments merged {drop_frag}; dropped: "
        + "; ".join(f"{k}: {v}" for k, v in sorted(dropped.items())))


def build_buildings(root, project, georef, terrain_grid, road_layouts, colls, mats, kml_doc, log,
                    building_data, building_gen, mesh_mod, debug, facade_gen=None):
    """Phase 3: basic building volumes from OSM footprints."""
    overrides_path = os.path.join(root, project.get("building_overrides_file", ""))
    buildings, defaults = [], {}
    for rel_path in project["building_files"]:
        log(f"\nbuilding file: {rel_path}")
        loaded, defaults = building_data.load_buildings(
            os.path.join(root, rel_path), georef,
            overrides_path if os.path.isfile(overrides_path) else None, log=log)
        buildings += loaded
    if not buildings:
        return

    tier_high = defaults.get("detail_tier_high_max_m", 25.0)
    tier_medium = defaults.get("detail_tier_medium_max_m", 80.0)
    shifted = building_gen.align_to_sidewalks(buildings, road_layouts, tier_high, tier_medium)
    for b, dist in shifted:
        b.metadata["position_status"] = (f"SHIFTED {dist:.2f} m away from the road to align with the sidewalk "
                                         f"({b.metadata.get('align_source', 'override')})")
        b.metadata["shift_east_north_m"] = f"{b.shift_xy[0]:.2f}, {b.shift_xy[1]:.2f}"
        log(f"  [aligned] {b.building_id} ({b.name}): pushed back {dist:.2f} m from the road")
    ground = building_gen.ground_heights(buildings, terrain_grid)
    relations = building_gen.road_relations(buildings, road_layouts, tier_high, tier_medium)
    foundation = defaults.get("foundation_depth_m", 1.0)

    # Landmarks with a detailed reference-based spec (data/buildings/landmarks/*.json)
    specs = []
    spec_dir = os.path.join(root, project.get("landmark_specs_dir", ""))
    if facade_gen and os.path.isdir(spec_dir):
        for fname in sorted(os.listdir(spec_dir)):
            if fname.endswith(".json"):
                with open(os.path.join(spec_dir, fname), encoding="utf-8") as fh:
                    specs.append((os.path.splitext(fname)[0], json.load(fh)))
    # "enabled": false = the building moved to the Braga pipeline (braga_row.json, AA detail stages 2026-10-08):
    # nothing is built for its footprints here
    moved_ids = {bid for _, s in specs if s.get("enabled", True) is False for bid in s["buildings"]}
    specs = [(n, s) for n, s in specs if s.get("enabled", True) is not False]
    spec_ids = {bid for _, s in specs for bid in s["buildings"]}
    spec_footprints, spec_ground = {}, {}

    counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    height_sources = {}
    landmarks, skipped_on_road, culled = [], [], []
    generic_decals = []                         # weathering decals of the generic buildings
    for b, z0, rel in zip(buildings, ground, relations):
        if b.building_id in moved_ids:
            log(f"  [moved] {b.building_id}: built by the Braga pipeline")
            continue
        if "CARRIAGEWAY" in rel["conflict_kind"] and not b.allow_road_overlap:
            skipped_on_road.append((b, rel))       # never build a wall across a road
            continue
        vis = defaults.get("visibility_cull")
        if vis and b.building_id not in spec_ids and not b.landmark:
            d = rel["distance_to_road_edge"]       # user 2026-10-04: keep only what a driver can see
            if not (d <= vis["frontage_m"] or (b.height_m >= vis["tall_min_height_m"] and d <= vis["tall_max_dist_m"])):
                culled.append(b)
                continue
        if b.building_id in spec_ids:              # built below from its detailed spec
            spec_footprints[b.building_id] = b.outer
            spec_ground[b.building_id] = z0
            landmarks.append(b)
            counts[rel["tier"]] += 1
            continue
        z_bottom = z0 + b.min_height_m - (foundation if b.min_height_m == 0 else 0.0)
        z_top = z0 + b.height_m
        if z_top <= z_bottom + 0.5:
            log(f"  [skip] {b.building_id}: height {b.height_m} m <= min_height {b.min_height_m} m")
            continue
        geo = building_gen.building_geometry(b.outer, b.holes, z_bottom, z_top)
        placeholder = b.height_status.startswith("PLACEHOLDER")
        if b.landmark:
            name = f"LMK_{b.building_id}"
            coll, wall = colls["LANDMARKS"], mats["landmark"]
            landmarks.append(b)
        else:
            name = f"BLD_{b.building_id}"
            coll = colls["BUILDINGS"]
            if mats["walls"]:      # PBR: deterministic plaster variant per building (colour UNKNOWN)
                wall = mats["walls"][zlib.crc32(b.building_id.encode()) % len(mats["walls"])]
            else:
                wall = mats["building_placeholder" if placeholder else "building"]
        mat = [wall, mats["roof"]]
        props = {
            "bam_type": "landmark" if b.landmark else "building",
            "building_id": b.building_id,
            "building_name": b.name,
            "height_m": round(b.height_m, 2),
            "height_status": b.height_status,
            "ground_z_m": round(z0 + georef.origin_ele, 2),
            "detail_tier": rel["tier"],
            "distance_to_road_edge_m": round(rel["distance_to_road_edge"], 2),
            "nearest_built_road": rel["road_id"],
            "confidence": "footprint: medium (OSM); height: " + ("low" if placeholder else "medium"),
            **b.metadata,
        }
        if b.landmark:
            props["landmark_reason"] = b.landmark_reason
        if rel["conflict_kind"]:
            props["road_conflict"] = f"{rel['conflict_kind']}, {rel['conflict_depth']:.2f} m"
        mesh_mod.create_mesh_object(name, geo, coll, mat, props)
        if facade_gen is not None and mats.get("_library") and not b.landmark:
            ring = list(b.outer)
            if sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(ring, ring[1:] + ring[:1])) < 0:
                ring = ring[::-1]
            floors = [3.6 * k for k in range(1, int(b.height_m // 3.6) + 1) if 3.6 * k < b.height_m - 0.8]
            spec_g = {"bearing_range": [0, 360], "min_edge_m": 3.0, "bay_m": 99, "floors": [], "pilaster": None,
                      "cornices_z": floors}
            generic_decals += facade_gen.weathering_geometry(
                ring, z0, b.height_m, spec_g, {"base_m": 1.0, "streaks_m": 0.9, "soot_m": 1.1, "blotches_per_10m": 1.0},
                z_start=b.min_height_m, seed=zlib.crc32(b.building_id.encode()) % 100000)

        counts[rel["tier"]] += 1
        key = b.height_status.split(" (")[0]
        height_sources[key] = height_sources.get(key, 0) + 1
        style = "landmark" if b.landmark else ("building_placeholder" if placeholder else "building")
        kml_doc.extruded_polygon("Buildings (height check)", f"{b.name} [{b.building_id}]", style,
                                 b.outer, b.height_m, b.holes,
                                 f"{b.height_m:.1f} m - {b.height_status}")

    for spec_name, spec in specs:
        if not all(bid in spec_footprints for bid in spec["buildings"]):
            log(f"  [WARN] landmark spec {spec_name}: footprint(s) missing, skipped")
            continue
        objects, letterings = facade_gen.build_landmark(spec, spec_footprints, spec_ground)
        lib = mats.get("_library")
        slot_mats = ([lib[n] for n in facade_gen.SLOTS] if lib else
                     [mats["landmark"], mats["roof"], mats["metal"], mats["prop_accent"], mats["glass"],
                      mats["prop_accent"], mats["metal"], mats["roof"], mats["landmark"]] + [mats["landmark"]] * 4)
        props = {"bam_type": "landmark", "landmark_spec": spec_name, "model_status": spec["status"],
                 "buildings": ", ".join(spec["buildings"]), "source": "OSM footprints + Street View / user photos",
                 "lod_in_m": 0.0, "lod_out_m": float(spec.get("lod", {}).get("visible_to_m", 0))}
        tris = 0
        for part_name, geo, overrides in objects:
            if part_name == "grime" and not lib:
                continue                                  # decals only make sense with the PBR textures
            part_mats = list(slot_mats)
            if lib:                                       # slot -> catalog material (spec-wide, then per part)
                for slot, mat_name in dict(spec.get("materials", {}), **(overrides or {})).items():
                    part_mats[facade_gen.SLOT_BY_NAME[slot]] = lib[mat_name]
            obj = mesh_mod.create_mesh_object(f"LMK_{spec_name}_{part_name}", geo, colls["LANDMARKS"], part_mats,
                                              dict(props, part=part_name))
            if part_name == "grime":                      # alpha decals: no shadows (AC: alpha blend)
                obj.visible_shadow = False
                obj["ac_alpha_blend"] = True
            tris += sum(len(f) - 2 for f in geo["faces"])
        for k, lt in enumerate(letterings):
            mesh_mod.create_text_mesh_object(
                f"LMK_{spec_name}_lettering_{k}", lt["text"], lt["height_m"], lt["depth_m"], lt["location"],
                lt["facing"], colls["LANDMARKS"],
                (lib[lt["material"]] if lib and lt.get("material") in lib else
                 slot_mats[facade_gen.SLOT_BY_NAME.get(lt.get("material", "gold"), facade_gen.GOLD)]),
                dict(props, part="lettering", lettering_text=lt["text"], lettering_status=lt["status"]),
                width_m=lt.get("width_m"))
        log(f"  landmark spec {spec_name}: {len(objects)} part object(s), {tris:,} triangles"
            + "".join(f", lettering '{lt['text']}'" for lt in letterings))

    if generic_decals:                          # merge into a few alpha-blended decal objects
        lib = mats["_library"]
        per = 4000
        for k in range(0, len(generic_decals), per):
            geo = facade_gen.merge(generic_decals[k:k + per])
            geo["material_indices"] = [0] * len(geo["faces"])
            obj = mesh_mod.create_mesh_object(f"BLD_GRIME_{k // per:03d}", geo, colls["BUILDINGS"], [lib["grime_decals"]],
                                              {"bam_type": "decal", "part": "grime", "model_status": "PROCEDURAL weathering"})
            obj.visible_shadow = False
            obj["ac_alpha_blend"] = True
        log(f"  weathering decals on generic buildings: {len(generic_decals)} quads")
    log(f"  NOT built, not visible from any road (visibility_cull): {len(culled)}")
    log(f"  buildings built: {sum(counts.values())} | tiers HIGH {counts['HIGH']} / "
        f"MEDIUM {counts['MEDIUM']} / LOW {counts['LOW']}")
    log("  height sources: " + "; ".join(f"{k}: {v}" for k, v in sorted(height_sources.items())))
    log(f"  landmarks ({len(landmarks)}):")
    for b in landmarks:
        log(f"    LMK_{b.building_id}: {b.name} | {b.height_m:.1f} m ({b.height_status.split(' (')[0]}) "
            f"| {b.landmark_reason}")

    log(f"  NOT built, footprint overlaps a carriageway ({len(skipped_on_road)}). Add min_height_m "
        f"(e.g. bridge clearance) or allow_road_overlap in building_overrides.json once checked:")
    for b, rel in skipped_on_road:
        log(f"    {b.building_id} ({b.name}, building={b.tags.get('building')}): "
            f"{rel['conflict_kind']}, {rel['conflict_depth']:.2f} m")

    conflicts = sorted(((rel["conflict_depth"], b, rel) for b, rel in zip(buildings, relations)
                        if rel["conflict_kind"] and "SIDEWALK" in rel["conflict_kind"]), key=lambda t: -t[0])
    log(f"  built, but footprint reaches into a sidewalk: {len(conflicts)} "
        f"(OSM footprint, centerline or sidewalk width needs a reference)")
    for depth, b, rel in conflicts[:15]:
        log(f"    {b.building_id} ({b.name}): {rel['conflict_kind']}, {depth:.2f} m")
    if DEBUG_BUILDINGS:
        debug.draw_building_debug(buildings, ground, relations, colls["DEBUG_BUILDINGS"])


def main():
    root = find_project_root()
    m = import_modules(os.path.join(root, "scripts"))
    coordinate, road_data, road_gen = m["coordinate"], m["road_data"], m["road_generator"]
    dem_mod, terrain_gen, walk_gen = m["dem"], m["terrain_generator"], m["sidewalk_generator"]
    kml, scene_mod, debug = m["kml_export"], m["blender_scene"], m["debug_draw"]
    building_data, building_gen = m["building_data"], m["building_generator"]
    mesh_mod = m["blender_mesh"]

    with open(os.path.join(root, "data", "project.json"), encoding="utf-8") as fh:
        project = json.load(fh)
    o = project["origin"]
    georef = coordinate.GeoReference(o["lat"], o["lon"], o.get("ele", 0.0))
    terrain_cfg = project.get("terrain", {})

    lines = ["BUILD REPORT", f"project root : {root}", f"origin       : {georef}", ""]
    log = lines.append

    # --- scene -----------------------------------------------------------------
    scene_mod.setup_units()
    scene_mod.setup_viewport()
    colls = scene_mod.ensure_collections()
    removed = scene_mod.clear_generated([colls[c] for c in ("TERRAIN", "ROAD", "SIDEWALK", "BUILDINGS",
                                                             "LANDMARKS", "SIGNAGE", "STREET_LIGHTS",
                                                             "PROPS", "VEGETATION", "DEBUG")])
    log(f"removed {removed} previously generated objects")
    mats = {k: scene_mod.get_placeholder_material(f"MAT_{k}_placeholder", c) for k, c in COLORS.items()}
    if MATERIAL_MODE == "pbr":
        library = m["material_generator"].build_library(
            os.path.join(root, "data", "materials", "material_catalog.json"),
            os.path.join(root, "assets", "textures"))
        mats.update({k: library[v] for k, v in PBR_MATERIALS.items()})
        mats["walls"] = [library[v] for v in WALL_VARIANTS]
        mats["bike_lane"] = library["bike_lane_green"]
        mats["_library"] = library
        log(f"materials: PBR ({len(library)} shared materials)")
    else:
        mats["walls"] = None
        mats["_library"] = None
        log("materials: DEBUG colours")
    for name, flag in (("DEBUG_COORDINATES", DEBUG_COORDINATES), ("DEBUG_ROAD", DEBUG_ROAD),
                       ("DEBUG_TERRAIN", DEBUG_TERRAIN), ("DEBUG_BUILDINGS", DEBUG_BUILDINGS),
                       ("DEBUG_PROPS", DEBUG_PROPS), ("DEBUG_SIGNAGE", DEBUG_SIGNAGE)):
        scene_mod.set_collection_visible(name, flag)
    if DEBUG_COORDINATES:
        debug.draw_coordinate_debug(georef, colls["DEBUG_COORDINATES"])

    # --- DEM ---------------------------------------------------------------------
    dem = None
    dem_path = os.path.join(root, terrain_cfg.get("dem_file", ""))
    if terrain_cfg and os.path.isfile(dem_path):
        dem_raw = dem_mod.DemGrid.load(dem_path)
        dem = dem_raw.ground_filtered(terrain_cfg.get("ground_filter_radius_px", 0))
        log(f"DEM: {dem_raw.meta.get('source')} | {dem_raw.shape[0]} x {dem_raw.shape[1]} px | "
            f"ground filter r = {terrain_cfg.get('ground_filter_radius_px', 0)} px")
    else:
        log("DEM: not found -> elevation UNKNOWN, everything flat (run scripts/tools/fetch_dem.py)")

    # --- roads -------------------------------------------------------------------
    lane_w = project.get("default_lane_width_m")
    roads = []
    for rel_path in project.get("road_files", []):
        log(f"\nroad file: {rel_path}")
        roads += road_data.load_roads(os.path.join(root, rel_path), georef,
                                      default_width_m=project.get("default_road_width_m", 7.0),
                                      default_lane_width_m=lane_w, log=log)
    overrides_path = os.path.join(root, project.get("road_overrides_file", ""))
    if os.path.isfile(overrides_path):
        road_data.apply_overrides(roads, overrides_path, log=log)

    all_ok = True
    road_objects, terrain_roads, road_layouts, road_meta = [], [], [], {}
    kml_doc = kml.KmlWriter(georef, "bandung_asia_afrika - generated geometry check")
    prepared = {}
    for road in roads:
        osm_centerline = road_gen.resample_polyline(road.points_local, RESAMPLE_MAX_SEGMENT_M)
        # Measured correction: the real carriageway centre may differ from the OSM line
        centerline = road_gen.offset_polyline(osm_centerline, road.centerline_offsets)
        if road.road_id not in SHARP_ROADS:            # round the OSM kinks of side streets
            centerline = round_kinks(centerline)
        prepared[road.road_id] = (osm_centerline, centerline)
    # elevation: one DEM profile per chain of ways that continue each other (no edge bias at way joints)
    if dem is not None:
        sigma = terrain_cfg.get("road_profile_sigma_m", 25.0)
        todo = [r for r in roads if r.metadata.get("elevation_status") == "UNKNOWN"]
        for chain in road_chains({r.road_id: prepared[r.road_id][1] for r in todo}):
            pts, spans = [], []
            for rid, rev in chain:
                cl = prepared[rid][1][::-1] if rev else prepared[rid][1]
                spans.append((rid, rev, len(pts), len(cl)))
                pts += cl
            zs = terrain_gen.road_elevation_profile(pts, georef, dem, sigma)
            for rid, rev, i0, n in spans:
                part = [(p[0], p[1], z) for p, z in zip(pts[i0:i0 + n], zs[i0:i0 + n])]
                prepared[rid] = (prepared[rid][0], part[::-1] if rev else part)
        for r in todo:
            r.metadata["elevation_status"] = (
                f"FROM DEM ({dem.meta.get('source')}, ground filter, smoothed sigma {sigma} m along chains of "
                f"continuing ways) - confidence low - REQUIRES_REFERENCE")
    # smooth T-junctions: elevation blend, trim / extend, sidewalk gaps, round kerbs
    jx_gaps, jx_corners, jx_records, rds = {}, [], [], {}
    if JUNCTIONS:
        log("\njunctions:")
        rds = {r.road_id: {"cl": list(prepared[r.road_id][1]), "half": r.width_m / 2.0, "cs": r.cross_section,
                           "name": r.name} for r in roads}
        jx_gaps, jx_corners, jx_records = m["junction_generator"].analyse(rds, log=log)
        for r in roads:
            prepared[r.road_id] = (prepared[r.road_id][0], rds[r.road_id]["cl"])
    ROAD_SURFACES = json.load(open(os.path.join(root, "data", "roads", "road_overrides.json"), encoding="utf-8")).get("surfaces", {})
    # 2026-10-09 (user: 'celah tengah jalan'): two OSM ways of one street meeting at an angle leave a wedge gap on
    # the outer side of the bend; a road-surface disc just under the joint fills it.
    from blender_mesh import create_mesh_object
    widths = {r.road_id: r.width_m for r in roads}
    n_joint = 0
    for chain in road_chains({r.road_id: prepared[r.road_id][1] for r in roads}):
        for (ra, reva), (rb, _) in zip(chain, chain[1:]):
            p = prepared[ra][1][0] if reva else prepared[ra][1][-1]
            rad = max(widths[ra], widths[rb]) / 2.0
            verts = [(p[0], p[1], p[2] - 0.004)] + [(p[0] + rad * math.cos(math.pi * k / 12), p[1] + rad * math.sin(math.pi * k / 12),
                                                     p[2] - 0.004) for k in range(24)]
            surf_ = ROAD_SURFACES.get(ra)
            create_mesh_object(f"ROAD_JOINT_{ra}_{rb}", {"verts": verts, "faces": [(0, 1 + k, 1 + (k + 1) % 24) for k in range(24)],
                                                          "uvs": [(v[0] / UV_TILE_M, v[1] / UV_TILE_M) for v in verts]},
                               colls["ROAD"], (mats.get("_library") or {}).get(surf_, mats["road"]) if surf_ else mats["road"],
                               {"bam_type": "road_joint"})
            n_joint += 1
    log(f"road joints filled: {n_joint}")
    for road in roads:
        osm_centerline, centerline = prepared[road.road_id]
        geom = road_gen.build_road_geometry(centerline, road.width_m, road.lane_count, uv_tile_m=UV_TILE_M)
        surf_ = ROAD_SURFACES.get(road.road_id)                    # e.g. Jl. Braga = dark stone pavers (user 2026-10-06)
        road_mat = (mats.get("_library") or {}).get(surf_, mats["road"]) if surf_ else mats["road"]
        road_objects.append(road_gen.create_road_object(road, geom, colls["ROAD"], road_mat))

        # length check against an independent geodesic
        geodesic = coordinate.polyline_geodesic_length([(p[0], p[1]) for p in road.points_wgs84])
        # 1:1 scale check on the OSM line itself (a sideways shift slightly changes length in bends)
        diff = road_gen.cumulative_distances(osm_centerline)[-1] - geodesic
        ok = abs(diff) <= max(0.002, LENGTH_TOLERANCE_M_PER_KM * geodesic / 1000.0)
        all_ok &= ok
        z_values = [p[2] for p in centerline]
        g_max, g_mean = terrain_gen.grade_stats(centerline)
        log(f"  ROAD_{road.road_id}  ({road.name})")
        log(f"    width {road.width_m} m | lanes {road.lane_count} | rows {geom['rows']}")
        log(f"    length {geom['length_2d']:.3f} m | geodesic {geodesic:.3f} m | "
            f"diff {diff * 1000:+.1f} mm -> {'OK' if ok else 'CHECK!'}")
        log(f"    elevation {min(z_values) + georef.origin_ele:.1f} .. {max(z_values) + georef.origin_ele:.1f} m "
            f"| grade max {g_max:.2f} % mean {g_mean:.2f} %")
        log(f"    width_status: {road.metadata.get('width_status')}")
        log(f"    elevation_status: {road.metadata.get('elevation_status')}")
        log(f"    centerline_offset_status: {road.metadata.get('centerline_offset_status')}")

        # sidewalks + curbs
        gaps = {"L": [], "R": []}
        has_sidewalk = road.cross_section and (road.cross_section["sidewalk_left_m"] > 0 or
                                               road.cross_section["sidewalk_right_m"] > 0)
        if BUILD_SIDEWALKS and has_sidewalk:
            max_shift = max((abs(o) for _, o in road.centerline_offsets), default=0.0)
            if JUNCTIONS:                                  # gaps from the modelled junctions only
                gaps = {k: list(v) for k, v in jx_gaps.get(road.road_id, {"L": [], "R": []}).items()}
                for g in driveway_gaps(root, road.road_id, centerline):
                    gaps[g["side"]].append(g)
                for k in gaps:                             # kept_intervals() needs sorted gaps
                    gaps[k].sort(key=lambda g: g["s0"])
            else:
                gaps, gap_report = walk_gen.junction_gaps(road, centerline, georef, lane_w,
                                                          node_tolerance_m=0.5 + max_shift)
                lines.extend(gap_report)
            walks = walk_gen.build_sidewalks(road, centerline, gaps, UV_TILE_M)
            for side, parts in walks.items():
                props = {"road_id": road.road_id, "side": side,
                         "side_note": "relative to the road drawing direction",
                         "cross_section_source": road.metadata.get("cross_section_source", "UNKNOWN"),
                         "pieces": len(parts["pieces"])}
                mesh_mod.create_mesh_object(f"CURB_{road.road_id}_{side}", parts["curb"], colls["SIDEWALK"],
                                            mats["curb"], dict(props, bam_type="curb"))
                mesh_mod.create_mesh_object(f"SIDEWALK_{road.road_id}_{side}", parts["sidewalk"],
                                            colls["SIDEWALK"], mats["sidewalk"], dict(props, bam_type="sidewalk"))
                for k, outline in enumerate(parts["outlines"]):
                    kml_doc.polygon("Sidewalks (curb + sidewalk)", f"SIDEWALK_{road.road_id}_{side}_{k:02d}",
                                    "sidewalk", outline, road.metadata.get("cross_section_source", ""))
                widths = sorted({round(w, 2) for _, _, w in parts["pieces"]})
                log(f"    sidewalk {side}: {len(parts['pieces'])} piece(s), widths {widths} m")
        layout = (walk_gen.paved_layout(road, gaps) if road.cross_section else
                  {s: {"road_edge": road.width_m / 2, "paved_edge": road.width_m / 2,
                       "sidewalk_height": 0.0, "gaps": []} for s in ("L", "R")})
        terrain_roads.append((centerline, layout))
        road_layouts.append((road.road_id, centerline, layout))
        road_meta[road.road_id] = {"oneway": road.metadata.get("oneway", "UNKNOWN"),
                                   "lane_markings": road.lane_markings, "half_width": road.width_m / 2.0}

        kml_doc.polygon("Road surfaces", f"ROAD_{road.road_id}", "road", kml.road_outline(geom),
                        f"width {road.width_m} m - {road.metadata.get('width_status')}")
        kml_doc.line("Centerlines (OSM)", f"CENTERLINE_{road.road_id}", "centerline",
                     [p[:2] for p in centerline], road.metadata.get("osm_way_ids", ""))
        for j in road.junctions:
            if j["other_highway"] in walk_gen.CAR_HIGHWAYS:
                kml_doc.point_wgs84("Junctions (car roads)", j["other_name"], j["lat"], j["lon"],
                                    f"{j['other_highway']} way {j['other_way_id']}")
        if DEBUG_ROAD:
            debug.draw_road_debug(road, geom, colls["DEBUG_ROAD"], georef, gaps)

    # --- terrain -----------------------------------------------------------------
    terrain_grid = None
    if BUILD_TERRAIN and dem is not None:
        rect = terrain_gen.aoi_local_rect(georef, terrain_cfg["aoi_south_west_north_east"])
        X, Y, Z_dem = terrain_gen.build_terrain_grid(georef, dem, rect, terrain_cfg.get("cell_size_m", 5.0))
        Z = terrain_gen.conform_to_roads(X, Y, Z_dem, terrain_roads,
                                         terrain_cfg.get("blend_distance_m", 20.0),
                                         terrain_cfg.get("under_road_depth_m", 1.0),
                                         0.75 * terrain_cfg.get("cell_size_m", 5.0))
        tgeo = terrain_gen.grid_to_geometry(X, Y, Z, UV_TILE_M)
        mesh_mod.create_mesh_object("TERRAIN_main", tgeo, colls["TERRAIN"], mats["terrain"], {
            "bam_type": "terrain",
            "source": dem.meta.get("source", "UNKNOWN"),
            "attribution": dem.meta.get("attribution", ""),
            "cell_size_m": terrain_cfg.get("cell_size_m", 5.0),
            "confidence": "low (DSM, ground-filtered)",
        }, smooth=True)
        log(f"\nterrain: {X.shape[1]} x {X.shape[0]} vertices, cell {terrain_cfg.get('cell_size_m', 5.0)} m, "
            f"{len(tgeo['faces'])} faces, size {rect[2] - rect[0]:.0f} x {rect[3] - rect[1]:.0f} m")
        kml_doc.polygon("Terrain area", "TERRAIN_main", "terrain",
                        [(rect[0], rect[1]), (rect[2], rect[1]), (rect[2], rect[3]), (rect[0], rect[3])])
        if DEBUG_TERRAIN:
            debug.draw_terrain_debug(X, Y, Z, dem_raw, georef, colls["DEBUG_TERRAIN"])
        terrain_grid = (X, Y, Z)
        build_rivers(root, project, georef, terrain_grid, colls, mats, log, m)

    # --- buildings ---------------------------------------------------------------
    if BUILD_BUILDINGS and project.get("building_files"):
        build_buildings(root, project, georef, terrain_grid, road_layouts, colls, mats, kml_doc, log,
                        building_data, building_gen, mesh_mod, debug, m["facade_generator"])

    # --- props, markings, signage ------------------------------------------------
    if project.get("prop_catalog_file"):
        build_street_items(root, project, georef, terrain_grid, road_layouts, road_meta, colls, mats,
                           kml_doc, log, m)
    build_road_wear(road_meta, colls, mats, log)
    if jx_records:                                  # twist side roads onto the host surface near joints
        jg = m["junction_generator"]
        moved = 0
        for rec in jx_records:
            rid = rec["side"]
            names = [f"ROAD_{rid}", f"SIDEWALK_{rid}_L", f"SIDEWALK_{rid}_R", f"CURB_{rid}_L", f"CURB_{rid}_R",
                     f"MARKING_LANES_{rid}", f"MARKING_BIKELANE_{rid}", f"DECAL_ROADWEAR_{rid}"]
            for o in bpy.data.objects:                    # zebra crossings lying on the twisted part
                if o.name.startswith("MARKING_ZEBRA") and o.type == "MESH" and len(o.data.vertices):
                    c = sum((v.co for v in o.data.vertices), mathutils.Vector()) / len(o.data.vertices)
                    sl = jg._cum(rds[rid]["cl"])
                    s_, foot, _, lat = jg._project(rds[rid]["cl"], sl, (c.x, c.y))
                    lam = s_ if rec["end"] == "start" else sl[-1] - s_
                    if abs(lat) < rds[rid]["half"] + 0.5 and 0.5 < lam < 12.0:
                        names.append(o.name)
            for nm in names:
                o = bpy.data.objects.get(nm)
                if o is None:
                    continue
                for v in o.data.vertices:
                    dz = jg.warp_offset(rec, rds, (v.co.x, v.co.y))
                    if dz:
                        v.co.z += dz
                        moved += 1
                o.data.update()
        log(f"\njunction warp: {moved} vertices moved onto host surfaces ({len(jx_records)} joints)")
    if jx_corners:
        jroad, jwalk, jkerb = m["junction_generator"].corner_geometry(jx_corners, rds)
        jprops = {"bam_type": "junction", "model_status": "GENERATED round kerb corners (corner_radius_m), shape ESTIMATED"}
        mesh_mod.create_mesh_object("ROAD_JUNCTION_FILLETS", jroad, colls["ROAD"], mats["road"], jprops)
        if jwalk["faces"]:
            mesh_mod.create_mesh_object("SIDEWALK_JUNCTION_CORNERS", jwalk, colls["SIDEWALK"], mats["sidewalk"], jprops)
            mesh_mod.create_mesh_object("CURB_JUNCTION_CORNERS", jkerb, colls["SIDEWALK"], mats["curb"], jprops)
        log(f"\njunction corners: {len(jx_corners)} (fillet faces {len(jroad['faces'])}, walk faces {len(jwalk['faces'])})")

    build_forecourts(root, project, georef, colls, mats, log, m)
    if BUILD_TREES and project.get("tree_config_file"):
        build_trees(root, project, georef, terrain_grid, road_layouts, road_meta, colls, mats, kml_doc, log, m)

    # --- output ------------------------------------------------------------------
    out_dir = os.path.join(root, "output")
    os.makedirs(out_dir, exist_ok=True)
    if EXPORT_KML:
        kml_path = os.path.join(out_dir, "check_in_google_earth.kml")
        kml_doc.write(kml_path)
        log(f"\nKML written: {kml_path}")

    # --- LOD distances + performance report (Phase 5) ------------------------------
    lod_mod = m["lod_generator"]
    lod_cfg = os.path.join(root, "data", "lod_config.json")
    if os.path.isfile(lod_cfg):
        n_lod = lod_mod.apply_lod_distances(colls["BANDUNG_MAP"].all_objects, lod_cfg)
        log(f"\nLOD distances set on {n_lod} object(s)")
        lines.extend(lod_mod.performance_report(
            {c: colls[c] for c in ("TERRAIN", "ROAD", "SIDEWALK", "BUILDINGS", "LANDMARKS",
                                   "STREET_LIGHTS", "PROPS", "SIGNAGE")},
            os.path.join(root, "assets", "textures", "textures_index.json"), lod_cfg))

    scene_mod.select_and_frame(road_objects)
    log("\nRESULT: " + ("PASS - road lengths match real-world geodesic lengths"
                        if all_ok else "CHECK - at least one road length differs, see above"))
    report = "\n".join(lines)
    print(report)
    with open(os.path.join(out_dir, "build_report.txt"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")


if __name__ == "__main__":
    main()
