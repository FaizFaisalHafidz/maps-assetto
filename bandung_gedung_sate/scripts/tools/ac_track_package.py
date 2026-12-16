"""
ac_track_package.py — Assetto Corsa track packaging helpers, used by export_ksedit.py
inside Blender on a built .blend. Config: data/ac_track.json.

    collect_inputs()   read what is needed from the scene before the exporter deletes
                       DEBUG / vegetation objects (centrelines, tree list, sidewalk verts)
    add_track_objects() physics names, invisible building collision walls (1WALL_*),
                       the Savoy Homann pit pad, AC_START / AC_PIT / AC_HOTLAP / AC_TIME empties
    write_track_folder() data/surfaces.ini, ui/ui_track.json, map.png + data/map.ini,
                       extension/ext_config.ini + CSP tree list (extension/trees/trees.txt)

Coordinates: Blender (x east, y north, z up) -> AC (x, y up, z) = (x, z, -y).
AC spawn dummies look along their local +Z = Blender empty local -Y (see data/ac_track.json).
"""

import json
import math
import os
import shutil
import zlib

import bpy


def _crc(s):
    return zlib.crc32(s.encode())


def _polyline_s(pts):
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a[:2], b[:2]))
    return s


def _at_s(pts, s_list, s):
    for i in range(1, len(pts)):
        if s_list[i] >= s:
            t = (s - s_list[i - 1]) / max(s_list[i] - s_list[i - 1], 1e-9)
            p = [pts[i - 1][k] + (pts[i][k] - pts[i - 1][k]) * t for k in range(3)]
            dx, dy = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            L = math.hypot(dx, dy) or 1.0
            return p, (dx / L, dy / L)
    raise ValueError("s beyond the polyline")


def collect_inputs(cfg):
    """Scene data needed later; call before any object is removed."""
    out = {"centerlines": {}, "trees": [], "sidewalk_verts": {}, "lamps": [], "light_markers": []}
    for o in bpy.data.objects:
        if o.get("bam_type") == "light_marker":                 # spot / flood lights (forecourt_generator)
            out["light_markers"].append({"xyz": tuple(o.matrix_world.translation), "color": o["color"],
                                         "range": o["range"], "spot": o["spot_deg"], "sharp": o["spot_sharpness"],
                                         "fade": o["fade_at"], "dir": tuple(o["direction"]),
                                         "condition": o.get("condition", "NIGHT_SMOOTH")})
            continue
        if o.name.startswith("DEBUG_ROAD_") and o.name.endswith("_centerline"):
            rid = o.name[len("DEBUG_ROAD_"):-len("_centerline")]
            out["centerlines"][rid] = [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
        elif o.get("bam_type") == "tree" and o.get("lod_level") == "LOD0":
            out["trees"].append({"id": o.name, "xyz": tuple(o.location), "preset": o["tree_preset"],
                                 "height_m": float(o["height_m"]), "crown_radius_m": float(o["crown_radius_m"])})
        elif o.name.startswith("SIDEWALK_") and o.type == "MESH":
            out["sidewalk_verts"][o.name] = [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
        if o.type == "MESH" and o.get("lod_level", "LOD0") == "LOD0":
            glass = {i for i, m in enumerate(o.data.materials) if m and m.name in ("MAT_lamp_glass", "MAT_lantern_glass_warm")}
            if glass:
                kind = "lantern" if any(o.data.materials[i].name == "MAT_lantern_glass_warm" for i in glass) else "lamp"
                centres = []
                for p in o.data.polygons:
                    if p.material_index in glass:
                        c = o.matrix_world @ p.center
                        for cl in centres:                     # one light per lamp pole (both globes)
                            if (cl[0] - c).length < (4.0 if kind == "lamp" else 0.9):
                                cl[1] += 1
                                cl[0] = cl[0] + (c - cl[0]) / cl[1]
                                break
                        else:
                            centres.append([c.copy(), 1])
                out["lamps"] += [(kind, tuple(c)) for c, n in centres]
    return out


def _new_mesh_object(name, verts, faces, uvs, material, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            uv.data[li].uv = uvs[vi]
    me.materials.append(material)
    me.update()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def _wall_edges(o):
    """Bottom outline edges of a massing mesh (world coords) at its lowest z."""
    me = o.data
    mw = o.matrix_world
    zs = [(mw @ v.co).z for v in me.vertices]
    if not zs:
        return [], 0.0
    zmin = min(zs)
    low = {i for i, z in enumerate(zs) if z < zmin + 0.05}
    edges = set()
    for p in me.polygons:
        vs = list(p.vertices)
        if all(v in low for v in vs):                         # bottom cap, not a wall
            continue
        for a, b in zip(vs, vs[1:] + vs[:1]):
            if a in low and b in low:
                edges.add((min(a, b), max(a, b)))
    return [((mw @ me.vertices[a].co)[:2], (mw @ me.vertices[b].co)[:2]) for a, b in edges], zmin


def add_track_objects(cfg, inputs, keep, library, log):
    """Rename physics meshes and add walls, pit pad and spawn empties. Returns new mesh objects."""
    coll = bpy.context.scene.collection
    new = []
    # --- physics names
    renamed = 0
    for o in keep:
        for old, new_prefix in cfg["physics_names"].items():
            if o.name.startswith(old):
                o.name = new_prefix + o.name[len(old):]
                renamed += 1
                break
    log(f"TRACK physics meshes renamed: {renamed}")

    # --- invisible collision walls round buildings
    wc = cfg["walls"]
    skip = set(wc["skip_buildings"])
    no_wall_parts = {"grime", "statues", "lanterns", "flagpoles", "canopy", "lettering"}
    quads = []
    for o in keep:
        bt = o.get("bam_type")
        if bt not in ("building", "landmark"):
            continue
        ids = {o.get("building_id", "")} | {s.strip() for s in str(o.get("buildings", "")).split(",")}
        part = str(o.get("part", ""))
        if ids & skip or part in no_wall_parts or part.endswith(("_weeds0", "_weeds1")) or "lettering" in o.name:
            continue
        edges, zmin = _wall_edges(o)
        for (a, b) in edges:
            quads.append((a, b, zmin - 1.0, zmin + wc["height_m"]))
    chunk, k = [], 0
    def flush(chunk, k):
        verts, faces, uvs = [], [], []
        for a, b, z0, z1 in chunk:
            i = len(verts)
            verts += [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
            uvs += [(0, 0), (1, 0), (1, 1), (0, 1)]
            faces += [(i, i + 1, i + 2, i + 3), (i + 3, i + 2, i + 1, i)]   # both sides collide
        o = _new_mesh_object(f"1WALL_BUILDINGS_{k:03d}", verts, faces, uvs, library["collision_invisible"], coll)
        o["ac_invisible"] = True
        new.append(o)
    for q in quads:
        chunk.append(q)
        if len(chunk) * 4 >= wc["max_vertices"]:
            flush(chunk, k); chunk, k = [], k + 1
    if chunk:
        flush(chunk, k); k += 1
    log(f"TRACK collision walls: {len(quads)} wall quads in {k} object(s)")

    # --- pit pad in the Savoy Homann forecourt
    pc = cfg["pit"]
    pad = None
    if pc.get("boxes_xy"):                                    # explicit pit boxes on the road (bandung_gedung_sate)
        from mathutils import Vector
        sc_, dg_ = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
        for k, (bx_, by_) in enumerate(pc["boxes_xy"]):
            o_, z_ = Vector((bx_, by_, 400.0)), 0.0
            for _ in range(14):
                h_ = sc_.ray_cast(dg_, o_, Vector((0, 0, -1)))
                if not h_[0]:
                    break
                if h_[4].name.startswith(("ROAD", "1ROAD")):
                    z_ = h_[1].z
                    break
                o_ = h_[1] - Vector((0, 0, 0.02))
            _empty(f"AC_PIT_{k}", (bx_, by_, z_ + 0.05), tuple(pc.get("direction", (1.0, 0.0))), coll)
        inputs["pit_boxes"] = len(pc["boxes_xy"])
        log(f"TRACK pit boxes (explicit): {len(pc['boxes_xy'])}")
        pc = dict(pc, building_id="__none__")
    savoy = next((o for o in keep if o.get("landmark_spec") == "savoy_homann" and str(o.get("part")) == "main"), None)
    ring_edge = _footprint_edge(pc["building_id"], pc["edge"]) if "edge" in pc else None
    sw = [v for name, vs in inputs["sidewalk_verts"].items() for v in vs]
    if ring_edge and sw:
        (ax, ay), (bx, by) = ring_edge
        L = math.hypot(bx - ax, by - ay)
        d = ((bx - ax) / L, (by - ay) / L)
        n = (d[1], -d[0])                                     # outward = towards the road
        rows = []
        u = pc["u_range_m"][0]
        while u <= pc["u_range_m"][1] + 1e-6:
            px, py = ax + d[0] * u, ay + d[1] * u
            near = [v for v in sw if abs((v[0] - px) * d[0] + (v[1] - py) * d[1]) < 1.5
                    and pc["inner_offset_m"] + 2.0 < (v[0] - px) * n[0] + (v[1] - py) * n[1] < pc["inner_offset_m"] + 25.0]
            if near:
                outer = min((v[0] - px) * n[0] + (v[1] - py) * n[1] for v in near) - pc["outer_margin_m"]
                z = max(v[2] for v in near
                        if (v[0] - px) * n[0] + (v[1] - py) * n[1] < outer + pc["outer_margin_m"] + 1.0)
                rows.append((u, px, py, outer, z))
            u += 1.0
        if len(rows) >= 2:
            verts, faces, uvs = [], [], []
            for (u, px, py, outer, z) in rows:
                for off in (pc["inner_offset_m"], outer):
                    x, y = px + n[0] * off, py + n[1] * off
                    verts.append((x, y, z)); uvs.append((x, y))
            for i in range(len(rows) - 1):
                a = 2 * i
                faces.append((a, a + 2, a + 3, a + 1))
            # skirt along the facade side and the two ends (pad sits above the terrain)
            base = len(verts)
            for (u, px, py, outer, z) in rows:
                x, y = px + n[0] * pc["inner_offset_m"], py + n[1] * pc["inner_offset_m"]
                verts.append((x, y, z - 0.6)); uvs.append((x, z))
            for i in range(len(rows) - 1):
                faces.append((2 * i, base + i, base + i + 1, 2 * (i + 1)))
            pad = next((o for o in keep if o.name == pc["name"]), None)   # built by forecourt_generator
            if pad is None:
                pad = _new_mesh_object(pc["name"], verts, faces, uvs, library[pc["material"]], coll)
                new.append(pad)
            log(f"TRACK pit pad: {len(rows)} rows, depth {rows[0][3] - pc['inner_offset_m']:.1f} m")
            inputs["pit_polygon"] = ([(v[0], v[1]) for v in verts[0:2 * len(rows):2]]
                                     + [(v[0], v[1]) for v in verts[1:2 * len(rows):2]][::-1])
            mid = (pc["inner_offset_m"] + min(r[3] for r in rows)) / 2.0
            u0, u1 = rows[0][0] + 3.0, rows[-1][0] - 3.0          # boxes evenly on the pad, >= 5.5 m apart
            n_box = max(1, min(pc["boxes"], int((u1 - u0) // 5.5) + 1))
            inputs["pit_boxes"] = n_box
            for k in range(n_box):
                ub = u0 + (u1 - u0) * k / max(n_box - 1, 1)
                r = min(rows, key=lambda r: abs(r[0] - ub))
                _empty(f"AC_PIT_{k}", (r[1] + n[0] * mid, r[2] + n[1] * mid, r[4] + 0.05), d, coll)
    if pad is None and not pc.get("boxes_xy"):
        log("TRACK WARNING pit pad not built (footprint edge or sidewalk not found)")

    # --- start grid, hotlap start, timing gate on the main road
    sc = cfg["spawn"]
    pts = inputs["centerlines"].get(sc["road_id"])
    if pts:
        s_list = _polyline_s(pts)
        for k in range(sc["grid_count"]):
            p, t = _at_s(pts, s_list, sc["start_s_m"] - k * sc["grid_spacing_m"])
            lat = sc["grid_lateral_m"] * (1 if k % 2 == 0 else -1)
            ln = (-t[1], t[0])
            _empty(f"AC_START_{k}", (p[0] + ln[0] * lat, p[1] + ln[1] * lat, p[2] + 0.05), t, coll)
        p, t = _at_s(pts, s_list, sc["hotlap_s_m"])
        _empty("AC_HOTLAP_START_0", (p[0], p[1], p[2] + 0.05), t, coll)
        for g, s in enumerate(sc["timing_s_m"]):
            p, t = _at_s(pts, s_list, s)
            ln = (-t[1], t[0])
            hw = sc["timing_half_width_m"]
            _empty(f"AC_TIME_{g}_L", (p[0] + ln[0] * hw, p[1] + ln[1] * hw, p[2] + 0.5), t, coll)
            _empty(f"AC_TIME_{g}_R", (p[0] - ln[0] * hw, p[1] - ln[1] * hw, p[2] + 0.5), t, coll)
        log(f"TRACK spawns: {sc['grid_count']} AC_START, AC_HOTLAP_START_0, {len(sc['timing_s_m'])} timing gate(s)")
    return new


def _empty(name, loc, direction, coll):
    """Empty whose local -Y points along direction (= AC dummy +Z forward)."""
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.location = loc
    e.rotation_euler = (0.0, 0.0, math.atan2(direction[0], -direction[1]))
    coll.objects.link(e)
    return e


_FOOTPRINTS = None


def _footprint_edge(building_id, edge):
    global _FOOTPRINTS
    if _FOOTPRINTS is None:
        import building_data
        from coordinate import GeoReference
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        project = json.load(open(os.path.join(root, "data", "project.json"), encoding="utf-8"))
        o = project["origin"]
        g = GeoReference(o["lat"], o["lon"], o.get("ele", 0.0))
        _FOOTPRINTS = {}
        for rel in project.get("building_files", []):
            bl, _ = building_data.load_buildings(os.path.join(root, rel), g, None, log=lambda *a: None)
            _FOOTPRINTS.update({b.building_id: b.outer for b in bl})
    ring = _FOOTPRINTS.get(building_id)
    if not ring:
        return None
    return ring[edge], ring[(edge + 1) % len(ring)]


def _inside(poly, x, y):
    inside = False
    for i in range(len(poly)):
        (xa, ya), (xb, yb) = poly[i], poly[i - 1]
        if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
            inside = not inside
    return inside


def write_track_folder(cfg, inputs, track_dir, preview_png, write_png, log):
    os.makedirs(os.path.join(track_dir, "data"), exist_ok=True)
    os.makedirs(os.path.join(track_dir, "ui"), exist_ok=True)
    # surfaces
    lines = []
    for i, s in enumerate(cfg["surfaces"]):
        lines += [f"[SURFACE_{i}]", f"KEY={s['KEY']}", f"FRICTION={s['FRICTION']}", "DAMPING=0", f"WAV={s['WAV']}",
                  f"WAV_PITCH={s['WAV_PITCH']}", "FF_EFFECT=NULL", f"DIRT_ADDITIVE={s['DIRT_ADDITIVE']}",
                  "BLACK_FLAG_TIME=0", f"IS_VALID_TRACK={s['IS_VALID_TRACK']}", f"SIN_HEIGHT={s['SIN_HEIGHT']}",
                  f"SIN_LENGTH={s['SIN_LENGTH']}", "IS_PITLANE=0", f"VIBRATION_GAIN={s['VIBRATION_GAIN']}",
                  f"VIBRATION_LENGTH={s['VIBRATION_LENGTH']}", ""]
    open(os.path.join(track_dir, "data", "surfaces.ini"), "w", newline="\r\n").write("\n".join(lines))

    # ui
    ui = cfg["ui"]
    main = inputs["centerlines"].get(cfg["spawn"]["road_id"], [])
    length = _polyline_s(main)[-1] if main else 0
    json.dump({"name": ui["name"], "description": ui["description"], "tags": ui["tags"], "country": ui["country"],
               "city": ui["city"], "length": f"{length:.0f}m", "width": "10m", "pitboxes": str(inputs.get("pit_boxes", cfg["pit"]["boxes"])),
               "run": ui["run"], "author": ui["author"], "version": ui["version"], "year": ui["year"],
               "geotags": ["6° 55′ 16″ S", "107° 36′ 32″ E"]},
              open(os.path.join(track_dir, "ui", "ui_track.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    if preview_png and os.path.isfile(preview_png):
        shutil.copyfile(preview_png, os.path.join(track_dir, "ui", "preview.png"))

    # map.png / outline.png + data/map.ini (1 px per metre, AC x / z axes)
    import numpy as np
    lines_ac = [[(p[0], -p[1]) for p in pts] for pts in inputs["centerlines"].values()]
    xs = [p[0] for l in lines_ac for p in l]; zs = [p[1] for l in lines_ac for p in l]
    margin = 20
    x0, z0 = min(xs) - margin, min(zs) - margin
    W, H = int(max(xs) - x0 + margin), int(max(zs) - z0 + margin)
    img = np.zeros((H, W, 4))
    for l in lines_ac:
        for a, b in zip(l, l[1:]):
            n = int(math.dist(a, b) * 2) + 1
            for t in range(n + 1):
                cx, cz = a[0] + (b[0] - a[0]) * t / n - x0, a[1] + (b[1] - a[1]) * t / n - z0
                img[max(int(cz) - 3, 0):int(cz) + 4, max(int(cx) - 3, 0):int(cx) + 4] = (1, 1, 1, 1)
    write_png(os.path.join(track_dir, "map.png"), img)
    write_png(os.path.join(track_dir, "ui", "outline.png"), img)
    open(os.path.join(track_dir, "data", "map.ini"), "w", newline="\r\n").write(
        f"[PARAMETERS]\nWIDTH={W}\nHEIGHT={H}\nX_OFFSET={-x0:.3f}\nZ_OFFSET={-z0:.3f}\nMARGIN={margin}\n"
        "SCALE_FACTOR=1\nDRAWING_SIZE=10\n")

    # CSP trees
    ct = cfg["csp_trees"]
    ext = os.path.join(track_dir, "extension")
    if ct["enabled"]:
        os.makedirs(os.path.join(ext, "trees"), exist_ok=True)
        pit = inputs.get("pit_polygon")
        out, used = ["configure: size variance = 0.900000,1.100000", "configure: width variance = 0.900000,1.150000",
                     "configure: angle variance = 0.000000,360.000000", "configure: brightness variance = 0.700000,1.000000",
                     ""], set()
        dropped = 0
        for t in inputs["trees"]:
            x, y, z = t["xyz"]
            if pit and _inside(pit, x, y):
                dropped += 1
                continue
            models = ct["models"].get(t["preset"]) or ct["models"]["shade_round"]
            model = models[_crc(t["id"]) % len(models)]
            used.add(model)
            size = max(ct["size_range"][0], min(ct["size_range"][1], t["height_m"] / ct["model_height_m"]))
            out.append(f"tree:{model}; {x:.3f},{z:.3f},{-y:.3f};size={size:.3f};angle={_crc(t['id'] + 'a') % 360}")
        open(os.path.join(ext, "trees", "trees.txt"), "w", newline="\r\n").write("\n".join(out) + "\n")
        copied = 0
        for m in sorted(used):
            src = os.path.join(ct["models_dir"], m)
            if os.path.isfile(src):
                shutil.copyfile(src, os.path.join(ext, "trees", m))
                copied += 1
        log(f"TRACK CSP trees: {len(out) - 5} listed, {dropped} dropped on the pit pad, {copied} model file(s) copied")
    os.makedirs(ext, exist_ok=True)
    open(os.path.join(ext, "ext_config.ini"), "w", newline="\r\n").write(ext_config_text(cfg, inputs))
    log(f"TRACK ext_config: {len(inputs.get('lamps', []))} CSP lights, rain / grass / water / night materials")
    log(f"TRACK folder written: {track_dir}")


def ext_config_text(cfg, inputs):
    """CSP extension config (patterns from the user's 'perum' track and CSP common templates)."""
    e = cfg["ext"]
    m = lambda key: ", ".join(e[key])
    out = ["[ABOUT]", "AUTHOR = Bandung AC map project", "VERSION = 0.2", "",
           "[INCLUDE]", "INCLUDE = common/conditions.ini, common/materials_track.ini, common/grass_fx.ini", "",
           "[BASIC]", "SUPPORTS_WIND = 1", "IGNORE_OTHER_CONFIGS = 1", "",
           "[MISCELLANEOUS]", "USE_DISTANT_EMISSIVES_GLOW = 1", "USE_DISTANT_EMISSIVES_FOG_GLOW = 1", "",
           "[LIGHTING]", f"LIT_MULT = {e['lit_mult']}", "CAR_LIGHTS_LIT_MULT = 1.0", "SPECULAR_MULT = 1.0", "",
           "[RAIN_FX]", f"PUDDLES_MATERIALS = {m('puddles')}", f"SOAKING_MATERIALS = {m('soaking')}",
           f"SMOOTH_MATERIALS = {m('smooth')}", f"ROUGH_MATERIALS = {m('rough')}", f"LINES_MATERIALS = {m('lines')}", "",
           "[GRASS_FX]", f"GRASS_MATERIALS = {m('grass')}", "SHAPE_SIZE = 1.2", "SHAPE_TIDY = 0.2", "SHAPE_CUT = 0.6",
           "SHAPE_WIDTH = 1", "MASK_MAIN_THRESHOLD = -1", "MASK_RED_THRESHOLD = 0.2", "MASK_MIN_LUMINANCE = 0",
           "MASK_MAX_LUMINANCE = 5", "",
           "[BOUNCED_LIGHT]", "SUPPORTED = 1", f"SURFACE_MATERIALS = {m('bounce')}", "",
           "[Material_Water]", f"Materials = {m('water')}", "Type = POND", "UseRecommendedTextures = 1", "",
           "[TREES]", "ACTIVE = 1", "LIST_1 = trees\\trees.txt", ""]
    for k, adj in enumerate(e["night_emissive"]):
        out += [f"[MATERIAL_ADJUSTMENT_{k}]", "ACTIVE = 1", f"VISIBILITY_LEVEL = {adj.get('visibility', 8)}",
                f"MATERIALS = {', '.join(adj['materials'])}", "KEY_0 = ksEmissive", f"VALUE_0 = {adj['value']}",
                "VALUE_0_OFF = 0, 0, 0", "CONDITION = NIGHT_SMOOTH", ""]
    lc = e["lights"]
    for k, (kind, (x, y, z)) in enumerate(inputs.get("lamps", [])):
        p = lc[kind]
        out += [f"[LIGHT_{k}]", f"POSITION = {x:.3f}, {z + p.get('offset_z', 0.0):.3f}, {-y:.3f}", f"COLOR = {p['color']}",
                f"RANGE = {p['range']}", "RANGE_GRADIENT_OFFSET = 0.2", "DIFFUSE_CONCENTRATION = 0.85",
                "SPECULAR_MULT = 1.0", "SPOT = 0", f"FADE_AT = {p['fade_at']}", "FADE_SMOOTH = 80",
                f"SHADOWS = {p.get('shadows', 0)}", "CONDITION = NIGHT_SMOOTH", ""]
    k0 = len(inputs.get("lamps", []))
    for k, m in enumerate(inputs.get("light_markers", [])):
        (x, y, z), (dx, dy, dz) = m["xyz"], m["dir"]
        n = (dx * dx + dy * dy + dz * dz) ** 0.5 or 1.0
        out += [f"[LIGHT_{k0 + k}]", f"POSITION = {x:.3f}, {z:.3f}, {-y:.3f}", f"COLOR = {m['color']}",
                f"RANGE = {m['range']:.1f}", "RANGE_GRADIENT_OFFSET = 0.2", "DIFFUSE_CONCENTRATION = 0.85",
                "SPECULAR_MULT = 1.0", f"SPOT = {m['spot']:.0f}", f"SPOT_SHARPNESS = {m['sharp']:.2f}",
                f"DIRECTION = {dx / n:.3f}, {dz / n:.3f}, {-dy / n:.3f}",
                f"FADE_AT = {m['fade']:.0f}", "FADE_SMOOTH = 80", "SHADOWS = 0", f"CONDITION = {m['condition']}", ""]
    rc = e.get("rgb_cycle")
    if rc:                                          # night x synced pulse, one slot of the cycle per colour
        n, f = rc["count"], rc["fade"]
        for k in range(n):
            a0, b0 = k / n, min((k + 1) / n, 1.0 - f)
            lut = f"(|0=0|{a0:.3f}=0|{a0 + f:.3f}=1|{b0:.3f}=1|{b0 + f:.3f}=0|1=0|)" if k else \
                  f"(|0=1|{b0:.3f}=1|{b0 + f:.3f}=0|{1 - f:.3f}=0|1=1|)"
            out += [f"[CONDITION_{rc['first_index'] + k}]", f"NAME = {rc['name'].format(k=k)}", "INPUT = SUN",
                    "LUT = (|0=0|88=0|88=1|180=1)", "LAG = 0.97",
                    f"FLASHING_FREQUENCY = {1.0 / rc['period_s']:.4f}", "FLASHING_SMOOTHNESS = LINEAR",
                    "FLASHING_SKIP_OFF_STATE = 1", "FLASHING_SKIP_DOWNHILL_STATE = 1", "FLASHING_NOISE_AMPLITUDE = 0",
                    "FLASHING_MIN_VALUE = 0", "FLASHING_SYNCED = 1", f"FLASHING_LUT = {lut}", ""]
    return "\n".join(out)
