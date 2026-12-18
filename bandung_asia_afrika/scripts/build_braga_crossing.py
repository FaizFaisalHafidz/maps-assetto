"""
build_braga_crossing.py: bandung_braga_crossing cinematic slice (JPL 162), phases R3 (blockout) and R4 (detail).

    D:\\Blender\\blender.exe --background --factory-startup --python scripts/build_braga_crossing.py

Everything uncertain comes from data/braga_crossing/blockout_params.json; edit there and re-run.
Origin / projection are read from data/project.json (same as bandung_asia_afrika).
Outputs (output/braga_crossing/): bandung_braga_crossing_R4.blend, r4_validation.json, previews/*.png

R4: detail geometry (asset_kai_train, asset_rail_crossing, facade_generator, tree_generator) + procedural PBR
materials (MATERIAL_MODE in params). No animation, no Lua, no export yet.
"""

import json
import math
import os
import random
import re
import sys
import xml.etree.ElementTree as ET
import zlib

import bpy
import mathutils

def _script_path():
    """Real path of this script. In Blender's Text Editor __file__ is only the text name,
    so look up the open text that was loaded from disk."""
    f = os.path.abspath(__file__)
    if os.path.isfile(f):
        return f
    for t in bpy.data.texts:
        p = bpy.path.abspath(t.filepath) if t.filepath else ""
        if p and os.path.basename(p) == os.path.basename(__file__) and os.path.isfile(p):
            return p
    raise RuntimeError("open this script from disk in the Text Editor (Text > Open), or run it from the command line")


HERE = os.path.dirname(_script_path())
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from coordinate import GeoReference  # noqa: E402
from blender_mesh import create_shared_mesh, create_instance, yaw_from_direction  # noqa: E402
from blender_scene import get_placeholder_material  # noqa: E402
from material_generator import build_material  # noqa: E402
import asset_kai_train as train_assets  # noqa: E402
import asset_rail_crossing as xing  # noqa: E402
import tree_generator  # noqa: E402
import facade_generator  # noqa: E402
import braga_props  # noqa: E402
from asset_lamp_asia_afrika import build_lamp_braga  # noqa: E402
from asset_street_furniture import stone_sphere  # noqa: E402
from mesh_primitives import merge  # noqa: E402
from braga_geo import sweep_miter, round_corners, dispenser_tatsuno, stool_plastic, bucket_plastic  # noqa: E402
from braga_geo import (new_geo, add, rot_x, rot_y, shift, box, cylinder, ellipsoid, prism, frustum, signed_area, scooter,  # noqa: E402
                       photo_quad, chain_xf,
                       quad_facing, Line, bisect, side_of, point_in_poly)

OUT = os.path.join(ROOT, "output", "braga_crossing")
PARAMS = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "blockout_params.json"), encoding="utf-8"))
PROJECT = json.load(open(os.path.join(ROOT, "data", "project.json"), encoding="utf-8"))
FURNITURE = json.load(open(os.path.join(ROOT, "data", "props", "street_furniture.json"), encoding="utf-8"))


def txt3d(txt, size, depth, font):
    """3D text (bpy FONT curve -> mesh): verts with x centred, y up, z = depth (+- depth / 2)."""
    cu_ = bpy.data.curves.new("TMP_TXT_S", "FONT")
    cu_.body, cu_.size, cu_.extrude = txt, size, depth / 2
    if font and os.path.isfile(font):
        cu_.font = bpy.data.fonts.load(font, check_existing=True)
    ob_ = bpy.data.objects.new("TMP_TXT_S", cu_)
    bpy.context.scene.collection.objects.link(ob_)
    me_ = ob_.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    tv_, tf_ = [tuple(v.co) for v in me_.vertices], [tuple(p.vertices) for p in me_.polygons]
    ob_.to_mesh_clear()
    bpy.data.objects.remove(ob_)
    bpy.data.curves.remove(cu_)
    if tv_:
        mx_ = (min(v[0] for v in tv_) + max(v[0] for v in tv_)) / 2
        tv_ = [(v[0] - mx_, v[1], v[2]) for v in tv_]
    return tv_, tf_


def P(group, key):
    return PARAMS[group][key]["value"]


REPORT = {"objects": {}, "checks": [], "warnings": [], "provisional": []}

# ----------------------------------------------------------------------------- scene


def reset_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials, bpy.data.images):
        for d in list(coll):
            coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


TREE = ["ROAD", "SIDEWALK", "BUILDINGS_HIGH", "BUILDINGS_MEDIUM", "BUILDINGS_LOW", "LANDMARKS", "STREET_FURNITURE",
        "SIGNS", "VEGETATION", "UTILITY",
        ("RAILWAY", ["TRACK", "CROSSING", "SIGNALS", "BARRIERS"]),
        ("TRAIN", ["LOCOMOTIVE", "POWER_CAR", "PANORAMIC", "EXECUTIVE_CARS", "LOD"]),
        "CINEMATIC_CAMERAS", "COLLISION", "GROUND"]
COLL = {}


def make_collections():
    root = bpy.data.collections.new("BANDUNG_BRAGA_CROSSING")
    bpy.context.scene.collection.children.link(root)
    for item in TREE:
        name, kids = (item, []) if isinstance(item, str) else item
        c = bpy.data.collections.new(name)
        root.children.link(c)
        COLL[name] = c
        for k in kids:
            kc = bpy.data.collections.new(k)   # names are unique in the tree (LOD only under TRAIN)
            c.children.link(kc)
            COLL[k] = kc


MAT = {}
MAT_COLORS = {
    "ROAD_PLACEHOLDER": (0.16, 0.16, 0.17, 1), "SIDEWALK_PLACEHOLDER": (0.55, 0.53, 0.5, 1),
    "KERB_PLACEHOLDER": (0.85, 0.85, 0.85, 1), "MARKING_PLACEHOLDER": (0.95, 0.95, 0.95, 1),
    "BIKE_LANE_PLACEHOLDER": (0.2, 0.55, 0.3, 1), "GROUND_PLACEHOLDER": (0.35, 0.38, 0.25, 1),
    "RAIL_PLACEHOLDER": (0.4, 0.33, 0.28, 1), "SLEEPER_PLACEHOLDER": (0.6, 0.6, 0.58, 1),
    "BALLAST_PLACEHOLDER": (0.45, 0.44, 0.42, 1), "BUILDING_PLACEHOLDER": (0.78, 0.76, 0.72, 1),
    "LANDMARK_PLACEHOLDER": (0.9, 0.88, 0.8, 1), "ROOF_PLACEHOLDER": (0.3, 0.3, 0.32, 1),
    "CROSSING_YELLOW_PLACEHOLDER": (0.95, 0.75, 0.1, 1), "CROSSING_DARK_PLACEHOLDER": (0.08, 0.08, 0.08, 1),
    "BARRIER_RED_PLACEHOLDER": (0.8, 0.08, 0.06, 1), "BARRIER_WHITE_PLACEHOLDER": (0.95, 0.95, 0.95, 1),
    "LIGHT_RED_PLACEHOLDER": (0.6, 0.02, 0.02, 1), "PLINTH_PLACEHOLDER": (0.55, 0.25, 0.2, 1),
    "SIGN_PLACEHOLDER": (0.8, 0.1, 0.1, 1), "SIGN_YELLOW_PLACEHOLDER": (0.95, 0.85, 0.15, 1),
    "METAL_PLACEHOLDER": (0.5, 0.5, 0.52, 1), "VEGETATION_PLACEHOLDER": (0.2, 0.4, 0.15, 1),
    "TRUNK_PLACEHOLDER": (0.3, 0.22, 0.15, 1), "STREET_FURNITURE_PLACEHOLDER": (0.12, 0.12, 0.13, 1),
    "LAMP_GLASS_PLACEHOLDER": (0.9, 0.9, 0.75, 1), "STONE_PLACEHOLDER": (0.6, 0.6, 0.6, 1),
    "TRAIN_PLACEHOLDER": (0.7, 0.71, 0.73, 1), "TRAIN_PANORAMIC_PLACEHOLDER": (0.08, 0.12, 0.25, 1),
    "TRAIN_LOCO_PLACEHOLDER": (0.92, 0.92, 0.92, 1), "TRAIN_LOCO_RED_PLACEHOLDER": (0.75, 0.08, 0.08, 1),
    "TRAIN_GLASS_PLACEHOLDER": (0.05, 0.06, 0.07, 1), "COLLISION_PLACEHOLDER": (1.0, 0.0, 1.0, 1),
}


# R4: placeholder roles -> procedural PBR catalog materials (data/materials/material_catalog.json)
PLACEHOLDER_TO_CATALOG = {
    "ROAD_PLACEHOLDER": "asphalt", "SIDEWALK_PLACEHOLDER": "sidewalk_braga_striped", "KERB_PLACEHOLDER": "curb_painted",
    "MARKING_PLACEHOLDER": "road_paint_white", "BIKE_LANE_PLACEHOLDER": "bike_lane_green",
    "GROUND_PLACEHOLDER": "ground_dirt_grass", "RAIL_PLACEHOLDER": "rail_rust", "SLEEPER_PLACEHOLDER": "sleeper_concrete",
    "BALLAST_PLACEHOLDER": "ballast_stone", "BUILDING_PLACEHOLDER": "plaster_white_aged",
    "LANDMARK_PLACEHOLDER": "plaster_cream_aged", "ROOF_PLACEHOLDER": "roof_dark_grey",
    "CROSSING_YELLOW_PLACEHOLDER": "crossing_paint_yellow", "CROSSING_DARK_PLACEHOLDER": "crossing_paint_black",
    "BARRIER_RED_PLACEHOLDER": "barrier_paint_red", "BARRIER_WHITE_PLACEHOLDER": "barrier_paint_white",
    "LIGHT_RED_PLACEHOLDER": "signal_lens_red", "PLINTH_PLACEHOLDER": "plinth_brick", "SIGN_PLACEHOLDER": "sign_stop_red",
    "SIGN_YELLOW_PLACEHOLDER": "sign_board_yellow", "METAL_PLACEHOLDER": "mechanism_grey",
    "VEGETATION_PLACEHOLDER": "tree_leaves", "TRUNK_PLACEHOLDER": "bark", "STREET_FURNITURE_PLACEHOLDER": "metal_lamp_paint",
    "LAMP_GLASS_PLACEHOLDER": "lamp_glass", "STONE_PLACEHOLDER": "stone_rough", "TRAIN_PLACEHOLDER": "train_stainless",
    "TRAIN_PANORAMIC_PLACEHOLDER": "train_paint_navy", "TRAIN_LOCO_PLACEHOLDER": "train_paint_white",
    "TRAIN_LOCO_RED_PLACEHOLDER": "loco_paint_red", "TRAIN_GLASS_PLACEHOLDER": "train_window_glass",
    "COLLISION_PLACEHOLDER": "collision_invisible",
}
CATALOG = json.load(open(os.path.join(ROOT, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
TEXTURE_DIR = os.path.join(ROOT, "assets", "textures")


def mat(name):
    """Placeholder role or catalog name -> Blender material (PBR in MATERIAL_MODE 'pbr')."""
    if name not in MAT:
        if P("r4", "MATERIAL_MODE") == "blockout" and name in MAT_COLORS:
            MAT[name] = get_placeholder_material(name, MAT_COLORS[name])
        else:
            cat = PLACEHOLDER_TO_CATALOG.get(name, name)
            MAT[name] = build_material(cat, CATALOG[cat], TEXTURE_DIR)
    return MAT[name]


EXPLICIT_UV_GENERATORS = ("photo", "fence_bars", "bike_icon", "leaf", "rug", "products", "graffiti", "paintings")


def box_uv(mesh, skip_explicit=False):
    """Box projection per face (metre UVs): side faces get (horizontal, z) so V = height.
    skip_explicit: leave faces whose material carries its own UV layout (photos, fence bars, bike symbols)."""
    uv = mesh.uv_layers[0].data if mesh.uv_layers else mesh.uv_layers.new(name="UVMap").data
    keep = set()
    if skip_explicit:
        for i, m in enumerate(mesh.materials):
            key = m.name[4:] if m and m.name.startswith("MAT_") else (m.name if m else "")
            if CATALOG.get(key, {}).get("generator") in EXPLICIT_UV_GENERATORS:
                keep.add(i)
    for poly in mesh.polygons:
        if poly.material_index in keep:
            continue
        nx, ny, nz = (abs(c) for c in poly.normal)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if nz >= nx and nz >= ny:
                uv[li].uv = (co.x, co.y)
            elif nx >= ny:
                uv[li].uv = (co.y, co.z)
            else:
                uv[li].uv = (co.x, co.z)


DETAIL_BOXES = [(270.0, 630.0, 0.0, 230.0)]   # x0, x1, y0, y1: areas that get bevels (1994 track, user 2026-10-10)


def in_detail_box(mesh, loc):
    if not mesh.vertices:
        return False
    step = max(1, len(mesh.vertices) // 50)
    vs = [mesh.vertices[i].co for i in range(0, len(mesh.vertices), step)]
    xs = [c.x + loc[0] for c in vs]
    ys = [c.y + loc[1] for c in vs]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    return any(x0 <= cx <= x1 and y0 <= cy <= y1 for x0, x1, y0, y1 in DETAIL_BOXES)


def realism(mesh, width=0.012, angle_deg=50.0):
    """Edges catch light like real masonry / metal (user 2026-10-10: 'jangan kayak mentahan blender'): weld, chamfer every
    hard edge by ~1 cm, smooth shading below 35 deg so cylinders / spheres read round."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # no weld: double-sided quads / tris (front + back face on the same or 8 mm offset verts) collapsed into one face, so
    # A-frame roofs, gables and thin panels went see-through in game (in-game test 2026-10-10). Skip fold-back edges too.
    lim, fold = math.radians(angle_deg), math.radians(150.0)
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and lim < e.calc_face_angle(0.0) < fold and e.calc_length() > 4 * width]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES",
                        clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    try:
        mesh.set_sharp_from_angle(angle=math.radians(35.0))
    except AttributeError:
        pass


def place(name, g, coll, mats, loc=(0, 0, 0), rot_z=0.0, parent=None, props=None, uv="box", mesh=None):
    """Object with its own mesh in LOCAL coordinates; origin = loc (pivot).
    uv='box': box-projected metre UVs; uv='keep': the geometry's own UVs. mesh: reuse a shared mesh."""
    if name in bpy.data.objects:
        raise RuntimeError(f"duplicate object name {name}")
    if mesh is None:
        mesh = create_shared_mesh(name + "_MESH", g, [mat(m) for m in mats])
        if uv == "box":
            box_uv(mesh)
        elif uv == "mixed":
            box_uv(mesh, skip_explicit=True)
    if coll in ("BUILDINGS_HIGH", "STREET_FURNITURE", "PROPS") and uv != "keep" and len(mesh.polygons) < 400000             and in_detail_box(mesh, loc):
        realism(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = (0.0, 0.0, rot_z)
    COLL[coll].objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj["bam_generated"] = True
    for k, v in (props or {}).items():
        obj[k] = v
    REPORT["objects"][name] = {"collection": coll, "triangles": sum(len(pp.vertices) - 2 for pp in mesh.polygons)}
    return obj


def empty(name, coll, loc=(0, 0, 0), rot_z=0.0, parent=None, props=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.location = loc
    obj.rotation_euler = (0, 0, rot_z)
    COLL[coll].objects.link(obj)
    if parent is not None:
        obj.parent = parent
    for k, v in (props or {}).items():
        obj[k] = v
    REPORT["objects"][name] = {"collection": coll, "triangles": 0}
    return obj


# ----------------------------------------------------------------------------- data



def build_aa_corner(bd, name):
    """Asia Afrika detail stage 1 (2026-10-08): multi-front corner building (braga_row_buildings.aa_corner_front per
    street face, shared geometry / slots / CSP lights). Returns (Fac, footprint, top height)."""
    import braga_row_buildings as brb
    F = None
    for fr in bd["fronts"]:
        Fk = brb.Fac(tuple(fr["A"]), tuple(fr["N"]), fr["gz"], g=F.g if F else None, slots=F.slots if F else None,
                     name=name + "_" + fr["part"], lit_pct=bd["lit_pct"])
        Fk.uplights_on = True
        brb.aa_corner_front(Fk, fr, bd["height"])
        if F is None:
            F = Fk
        else:
            F.lights += Fk.lights
            F.int_lights += Fk.int_lights
    fp = [tuple(q) for q in bd["ring"]]
    return F, (fp if signed_area(fp) > 0 else fp[::-1]), bd["height"] + 3.0


def load_osm():
    geo = GeoReference(PROJECT["origin"]["lat"], PROJECT["origin"]["lon"], PROJECT["origin"]["ele"])
    nodes, ways = {}, {}
    for f in [PARAMS["osm_file"]] + PARAMS.get("osm_files_extra", []):   # later files add / update (same ids = same object)
        root = ET.parse(os.path.join(ROOT, f)).getroot()
        nodes.update({n.get("id"): geo.to_local(float(n.get("lat")), float(n.get("lon")))[:2] for n in root.findall("node")})
        for w in root.findall("way"):
            ways[w.get("id")] = {"nodes": [x.get("ref") for x in w.findall("nd")],
                                 "tags": {t.get("k"): t.get("v") for t in w.findall("tag")}}
    return geo, nodes, ways


def chain(ways, nodes, ids):
    """Concatenate ways (given in order) into one point list, reversing ways as needed."""
    pts = []
    for wid in ids:
        seq = ways[wid]["nodes"]
        if pts and seq[-1] == pts[-1]:
            seq = seq[::-1]
        elif pts and seq[0] != pts[-1]:
            if seq[0] == pts[0] or seq[-1] == pts[0]:
                pts = pts[::-1]
                if seq[-1] == pts[-1]:
                    seq = seq[::-1]
            else:
                raise RuntimeError(f"way {wid} does not connect")
        pts += seq[1:] if pts else seq
    return [nodes[n] for n in pts]


# ----------------------------------------------------------------------------- build


def build():
    reset_scene()
    make_collections()
    geo, nodes, ways = load_osm()
    Z0 = P("terrain", "BASE_ELEVATION_M") - PROJECT["origin"]["ele"]     # road surface z
    ZG = Z0 - 0.2                                                          # ground z
    CN = PARAMS["aa_connector"]

    VL = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "viaduct_loop.json"), encoding="utf-8"))

    def valley_dz(x):
        """2026-10-06 Viaduct loop: the Cikapundung valley west of Braga. Piecewise smoothstep in x (VL.valley.profile_x),
        0 on Braga; the railway stays level (embankment + Viaduk bridge), the roads drop under it."""
        pr = VL["valley"]["profile_x"]
        if x >= pr[0][0]:
            return pr[0][1]
        for (xa, da), (xb, db) in zip(pr, pr[1:]):
            if xb <= x <= xa:
                t = (xa - x) / (xa - xb)
                return da + (db - da) * t * t * (3 - 2 * t)
        return pr[-1][1]

    def z_road(y, x=None):
        """Road surface z: flat Z0 north of CN.y1, smooth ramp down to the Asia Afrika map's Braga end (CN.y0, CN.z0);
        + the Cikapundung valley drop when x is given."""
        t = min(1.0, max(0.0, (y - CN["y0"]) / (CN["y1"] - CN["y0"])))
        return CN["z0"] + (Z0 - CN["z0"]) * t * t * (3 - 2 * t) + (valley_dz(x) if x is not None else 0.0)

    ref = nodes[PARAMS["reference_point"]["osm_node"]]
    REPORT["origin"] = {"PROJECT_ORIGIN": PROJECT["origin"], "COORDINATE_SYSTEM":
                        "local Transverse Mercator at the project origin, k0=1; X=East, Y=North, Z=elevation-700 m",
                        "SCALE": "1 Blender unit = 1 m", "REFERENCE_POINT": {"osm_node": PARAMS["reference_point"]["osm_node"],
                                                                         "local_xy": [round(ref[0], 3), round(ref[1], 3)]},
                        "BASE_ELEVATION_M": P("terrain", "BASE_ELEVATION_M"), "road_surface_z": Z0}

    # ---- road centreline (south -> north) ----
    pts = []
    for wid in P("road", "OSM_WAYS"):
        pts += [nodes[n] for n in ways[wid]["nodes"]]
    pts = sorted(set(pts), key=lambda p: p[1])
    y0, y1 = P("road", "Y_END_SOUTH"), P("road", "Y_END_NORTH")
    pts = [p for p in pts if y0 - 30 < p[1] < y1 + 30]
    for end, target in ((0, y0 - 1), (-1, y1 + 1)):          # extend straight past the slice ends if OSM stops short
        a, b = (pts[0], pts[1]) if end == 0 else (pts[-1], pts[-2])
        if (target < a[1]) if end == 0 else (target > a[1]):
            k = (target - a[1]) / (a[1] - b[1])
            q = (a[0] + (a[0] - b[0]) * k, target)
            pts = [q] + pts if end == 0 else pts + [q]
    cl = Line(pts)
    s_a = bisect(lambda s: cl.at(s)[1] - y0, 0, cl.length)
    s_b = bisect(lambda s: cl.at(s)[1] - y1, 0, cl.length)
    off = P("road", "ROAD_CENTERLINE_OFFSET_X")
    cl = Line([(x + off, y) for x, y in [cl.at(s_a + (s_b - s_a) * i / 120) for i in range(121)]])

    # ---- R6 junctions: north = tugu roundabout (Perintis Kemerdekaan / Wastukancana), south = tugu island in the
    # one-way triangle Braga / Lembong / Suniaraja (OSM 2026-10-03 extracts, params "junctions") ----
    def chaikin(pl, it=2, closed=False):
        """Corner cutting: OSM kinks become smooth curves (user 2026-10-06: 'beloknya mulus, tidak ada sudutan').
        Open lines keep both end points (they meet plazas / the AA map exactly)."""
        if len(pl) < 3:
            return pl
        for _ in range(it):
            src = pl + [pl[0]] if closed else pl
            cut = []
            for a_, b_ in zip(src, src[1:]):
                cut += [(0.75 * a_[0] + 0.25 * b_[0], 0.75 * a_[1] + 0.25 * b_[1]),
                        (0.25 * a_[0] + 0.75 * b_[0], 0.25 * a_[1] + 0.75 * b_[1])]
            pl = cut if closed else [pl[0]] + cut[1:-1] + [pl[-1]]
        return pl

    JUNCTIONS = []
    for J in PARAMS["junctions"]:
        loop = chain(ways, nodes, J["loop_ways"])
        if math.dist(loop[0], loop[-1]) < 0.05:
            loop = loop[:-1]
        loop = loop if signed_area(loop) > 0 else loop[::-1]
        legs = []
        for lg in J["legs"]:
            lp = chain(ways, nodes, lg["ways"])
            lp = [q for q in lp if lg["clip_x"][0] <= q[0] <= lg["clip_x"][1] and lg["clip_y"][0] <= q[1] <= lg["clip_y"][1]]
            lp = chaikin(lp)
            if min(math.dist(lp[-1], q) for q in loop) < min(math.dist(lp[0], q) for q in loop):
                lp = lp[::-1]                               # from the junction outwards
            if lg.get("end_xy"):
                lp = lp + [tuple(lg["end_xy"])]             # meet the Asia Afrika map's road end exactly
            if lg.get("end_extend_m"):                      # run a few metres onto the AA road (no terrain slit at the seam)
                (ax_, ay_), (bx_, by_) = lp[-2], lp[-1]
                l_ = math.dist(lp[-2], lp[-1]) or 1.0
                lp = lp + [(bx_ + (bx_ - ax_) / l_ * lg["end_extend_m"], by_ + (by_ - ay_) / l_ * lg["end_extend_m"])]
            legs.append((lg, lp))
        JUNCTIONS.append({"cfg": J, "mon": nodes[J["monument_node"]], "loop": loop, "legs": legs,
                          "plaza": facade_generator.inset_ring(loop, -J["plaza_offset_m"])})

    def dist_poly(q, pl):
        best = 1e9
        for a_, b_ in zip(pl, pl[1:]):
            dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
            L2 = dx_ * dx_ + dy_ * dy_ or 1e-9
            t_ = max(0.0, min(1.0, ((q[0] - a_[0]) * dx_ + (q[1] - a_[1]) * dy_) / L2))
            best = min(best, math.hypot(q[0] - a_[0] - t_ * dx_, q[1] - a_[1] - t_ * dy_))
        return best

    def on_junction_roads(q, margin=-0.5):
        for jn in JUNCTIONS:
            if point_in_poly(q, jn["plaza"]) or any(dist_poly(q, lp) < lg["width_m"] / 2 + margin for lg, lp in jn["legs"]):
                return True
        return False

    ws, wn = P("road", "ROAD_WIDTH_SOUTH"), P("road", "ROAD_WIDTH_NORTH")
    t0, t1 = P("road", "ROAD_WIDTH_TRANSITION_Y")

    def base_width(s):
        """Provisional street width away from the crossing (R2). Sidewalk outer edges, furniture and
        building checks follow this, so they do not move when the crossing width changes."""
        y = cl.at(s)[1]
        k = min(1.0, max(0.0, (y - t0) / (t1 - t0)))
        return ws + (wn - ws) * k

    def crossing_factor(s):
        """1 inside the JPL 162 crossing zone, tapering to 0 (distances along the track normal)."""
        p = cl.at(s)
        dn = (p[0] - cross_pt[0]) * tnrm[0] + (p[1] - cross_pt[1]) * tnrm[1]
        za, zb = P("road", "CROSSING_NARROW_ZONE_FROM_TRACK_01")
        taper = P("road", "CROSSING_WIDTH_TAPER_M")
        gap = (za - dn) if dn < za else (dn - zb) if dn > zb else 0.0
        return max(0.0, 1.0 - gap / taper)

    def width(s):
        """Carriageway width. R6: the street keeps its width over the crossing (user, Street View 2024:
        no narrowing); CROSSING_NARROWING_ENABLED switches the R3.1 6 m zone back on."""
        if not P("road", "CROSSING_NARROWING_ENABLED"):
            return base_width(s)
        return base_width(s) + (P("road", "ROAD_WIDTH_AT_CROSSING") - base_width(s)) * crossing_factor(s)

    def sw_width(s, side):  # side +1 = west (left of northward), -1 = east
        north = cl.at(s)[1] > ref[1]
        key = ("WEST" if side > 0 else "EAST") + ("_NORTH" if north else "_SOUTH")
        return P("road", "SIDEWALK_WIDTH_" + key)

    def pt(s, lat, z):
        p = cl.offset_point(s, lat)
        return (p[0], p[1], z)

    # ---- tracks ----
    t1_pts = chain(ways, nodes, P("rail", "OSM_WAYS_TRACK_01"))
    if t1_pts[0][0] > t1_pts[-1][0]:
        t1_pts = t1_pts[::-1]
    cx0, cx1 = P("slice", "RAIL_CORRIDOR_X")
    track1 = Line(t1_pts).clip_x(cx0, cx1).resampled(2.0)
    track2 = track1.offset(-P("rail", "TRACK_CENTER_DISTANCE"))           # south of the eastbound track
    s_x1 = bisect(lambda s: track1.at(s)[0] - cl.at(cl.length / 2)[0], 0, track1.length)
    s_cross = bisect(lambda s: track1.at(s)[0] - cl.at(bisect(lambda u: cl.at(u)[1] - track1.at(s)[1], 0, cl.length))[0],
                     s_x1 - 30, s_x1 + 30)
    cross_pt = track1.at(s_cross)
    tdir = track1.tangent(s_cross)
    tnrm = track1.normal(s_cross)                                            # north-ish
    REPORT["crossing_point_track_01"] = [round(cross_pt[0], 3), round(cross_pt[1], 3)]
    gauge = P("rail", "TRACK_GAUGE")
    margin = gauge / 2 + P("rail", "CROSSING_SURFACE_MARGIN")
    d12 = P("rail", "TRACK_CENTER_DISTANCE")
    plate_n_q = (cross_pt[0] + tnrm[0] * margin, cross_pt[1] + tnrm[1] * margin)
    plate_s_q = (cross_pt[0] - tnrm[0] * (d12 + margin), cross_pt[1] - tnrm[1] * (d12 + margin))

    def s_on_line(lat_fn, q):
        return bisect(lambda s: side_of(q, tdir, cl.offset_point(s, lat_fn(s))), 0, cl.length)

    def strip(g, lat_in, lat_out, z_fn, s_lo, s_hi, mat_i, n=None, clip=None):
        """Flat ribbon between two lateral offset functions, from s_lo to s_hi (per-edge ends may differ
        via clip=(q_lo, q_hi) plate lines: each edge is trimmed onto the line)."""
        e_in = [s_lo, s_hi]
        e_out = [s_lo, s_hi]
        if clip:
            for k, q in enumerate(clip):
                if q is not None:
                    e_in[k] = s_on_line(lat_in, q)
                    e_out[k] = s_on_line(lat_out, q)
        n = n or max(2, int(abs(s_hi - s_lo) / 2.0))
        for i in range(n):
            u0, u1 = i / n, (i + 1) / n
            a = [e_in[0] + (e_in[1] - e_in[0]) * u for u in (u0, u1)]
            b = [e_out[0] + (e_out[1] - e_out[0]) * u for u in (u0, u1)]
            quad_facing(g, pt(a[0], lat_in(a[0]), z_fn), pt(b[0], lat_out(b[0]), z_fn),
                        pt(b[1], lat_out(b[1]), z_fn), pt(a[1], lat_in(a[1]), z_fn), (0, 0, 1), mat_i)

    s_plate_n = s_on_line(lambda s: 0.0, plate_n_q)
    s_plate_s = s_on_line(lambda s: 0.0, plate_s_q)

    # ---- ROAD ----
    # 2026-10-07 (user: 'buang jalan yang sekarang, bikin baru agar tersambung sempurna, juga trotoarnya'): road + sidewalk
    # surfaces are no longer drawn piece by piece; every carriageway / sidewalk band is collected here and the ROAD NETWORK
    # block (after the junctions) unions them with shapely, rounds the kerb corners and triangulates one seamless mesh.
    NET = {"road": [], "sw": [], "isl": [], "pav": [], "caps": []}
    ns_ = max(2, int(cl.length))
    NET["road"].append([cl.offset_point(cl.length * k / ns_, width(cl.length * k / ns_) / 2) for k in range(ns_ + 1)] +
                       [cl.offset_point(cl.length * k / ns_, -width(cl.length * k / ns_) / 2) for k in range(ns_, -1, -1)])
    NET["pav"].append(("line", [cl.at(cl.length * k / ns_) for k in range(ns_ + 1)], max(width(cl.length * k / ns_) for k in range(ns_ + 1)) / 2 + 0.6))
    vm = P("road", "VIADUCT_MOUTH")                                      # None since 2026-10-06 (Jl. Viaduct removed)
    if vm:
        s_vm = bisect(lambda s: cl.at(s)[1] - vm["y"], 0, cl.length)
        g = new_geo()
        e = cl.offset_point(s_vm, base_width(s_vm) / 2)
        e_cur = cl.offset_point(s_vm, width(s_vm) / 2)                  # reaches the (narrower) carriageway edge
        box(g, e[0] - vm["length"], e_cur[0] + 0.05, vm["y"] - vm["width"] / 2, vm["y"] + vm["width"] / 2, Z0 - 0.3, Z0, 0)
        place("ROAD_VIADUCT_MOUTH", g, "ROAD", ["ROAD_PLACEHOLDER"], props={"status": "PROVISIONAL"})

    # crossing surface plate: verified carriageway width at JPL 162 + kerb strip each side, edges parallel to the track
    def plate_corner(q, lat):
        s = s_on_line(lambda u: lat, q)
        return cl.offset_point(s, lat)
    s_mid = (s_on_line(lambda s: 0.0, plate_n_q) + s_on_line(lambda s: 0.0, plate_s_q)) / 2
    half = width(s_mid) / 2 + P("rail", "CROSSING_SURFACE_EXTRA_EACH_SIDE")
    poly = [plate_corner(plate_s_q, -half), plate_corner(plate_n_q, -half), plate_corner(plate_n_q, half),
            plate_corner(plate_s_q, half)]
    g = new_geo()
    prism(g, poly, Z0 - 0.3, Z0, 0)
    place("CROSSING_SURFACE_JPL162", g, "CROSSING", ["ROAD_PLACEHOLDER"], props={"status": "PROVISIONAL margins"})
    plate_poly = poly

    # ---- SIDEWALKS (+ kerb face) ----
    kh = P("road", "KERB_HEIGHT")
    vm_gap = (vm["y"] - vm["width"] / 2 - 0.5, vm["y"] + vm["width"] / 2 + 0.5) if vm else (0.0, 0.0)
    sidewalk_geo = {}
    SLICE_ENDS = []
    for side in (1, -1):                                                # slice sidewalk bands (kerb line -> building side)
        NET["sw"].append([cl.offset_point(cl.length * k / ns_, side * width(cl.length * k / ns_) / 2) for k in range(ns_ + 1)] +
                         [cl.offset_point(cl.length * k / ns_, side * (base_width(cl.length * k / ns_) / 2 + sw_width(cl.length * k / ns_, side)))
                          for k in range(ns_, -1, -1)])
    RAIL_BAND = [(plate_s_q[0] - tdir[0] * 80, plate_s_q[1] - tdir[1] * 80), (plate_s_q[0] + tdir[0] * 80, plate_s_q[1] + tdir[1] * 80),
                 (plate_n_q[0] + tdir[0] * 80, plate_n_q[1] + tdir[1] * 80), (plate_n_q[0] - tdir[0] * 80, plate_n_q[1] - tdir[1] * 80)]

    # ---- ROAD MARKINGS ----
    lw = P("markings", "LINE_WIDTH")
    bike = P("road", "BIKE_LANE_WIDTH")
    s_stop = s_on_line(lambda s: 0.0, (cross_pt[0] + tnrm[0] * P("markings", "STOP_LINE_OFFSET_FROM_TRACK_01"),
                                       cross_pt[1] + tnrm[1] * P("markings", "STOP_LINE_OFFSET_FROM_TRACK_01")))
    solid_to = s_stop + P("markings", "SOLID_LANE_LINES_BEFORE_STOP_M")
    zm = Z0 + 0.012                                       # 1.2 cm over the asphalt: no z-fight with the wear decal (0.6 cm) in AC
    gm, gb = new_geo(), new_geo()
    za, zb = P("road", "CROSSING_NARROW_ZONE_FROM_TRACK_01")
    taper = P("road", "CROSSING_WIDTH_TAPER_M")
    s_free_n = s_on_line(lambda s: 0.0, (cross_pt[0] + tnrm[0] * (zb + taper), cross_pt[1] + tnrm[1] * (zb + taper)))
    s_free_s = s_on_line(lambda s: 0.0, (cross_pt[0] + tnrm[0] * (za - taper), cross_pt[1] + tnrm[1] * (za - taper)))
    if not P("road", "CROSSING_NARROWING_ENABLED"):          # full width everywhere: lane lines up to the stop line
        s_free_n, s_free_s = 0.0, cl.length
    # lane / bike / edge lines only where the street has its full provisional width (not in the 6 m crossing zone)
    regions = (("N", max(s_stop + P("markings", "STOP_LINE_WIDTH"), s_free_n), cl.length, P("road", "BIKE_LANE_SIDE_NORTH")),
               ("S", 0.0, min(s_plate_s - 0.5, s_free_s), P("road", "BIKE_LANE_SIDE_SOUTH")))
    for tag, lo, hi, bike_side in regions:
        bs = 1 if bike_side == "west" else -1

        def lane_edge(k, bs=bs):          # k = 0..3 lane boundaries across the general lanes
            return lambda s: (-bs * width(s) / 2) + bs * k * (width(s) - bike) / 3
        sep = lambda s, bs=bs: bs * (width(s) / 2 - bike)
        for k in (1, 2):
            f = lane_edge(k)
            s = lo
            while s < hi:
                if tag == "N" and s < solid_to:
                    e = min(solid_to, hi)
                else:
                    e = min(s + P("markings", "DASH_LENGTH"), hi)
                strip(gm, lambda u, f=f: f(u) + lw / 2, lambda u, f=f: f(u) - lw / 2, zm, s, e, 0, n=1)
                s = e if (tag == "N" and e == solid_to) else e + P("markings", "DASH_GAP")
        strip(gm, lambda u: sep(u) + lw / 2, lambda u: sep(u) - lw / 2, zm, lo, hi, 0)              # bike lane line
        strip(gb, lambda u, bs=bs: bs * (width(u) / 2 - 0.05), lambda u: sep(u) + 0.06 * bs, zm - 0.001, lo, hi, 0)
        if P("markings", "EDGE_LINES"):
            edge = lambda s, bs=bs: -bs * (width(s) / 2 - 0.3)
            strip(gm, lambda u: edge(u) + lw / 2, lambda u: edge(u) - lw / 2, zm, lo, hi, 0)
    strip(gm, lambda u: width(u) / 2 - 0.1, lambda u: -width(u) / 2 + 0.1, zm, s_stop, s_stop + P("markings", "STOP_LINE_WIDTH"), 0, n=1)
    place("ROAD_MARKINGS", gm, "ROAD", ["MARKING_PLACEHOLDER"], props={"status": "PROVISIONAL widths/dashes"})
    place("ROAD_BIKE_LANE", gb, "ROAD", ["BIKE_LANE_PLACEHOLDER"], props={"status": "OBSERVED side, PROVISIONAL width"})
    REPORT["stop_line_y"] = round(cl.at(s_stop)[1], 2)

    # ---- ROAD WEAR (R4): road_wear alpha decal (tyre tracks, oil, patches) stretched across the carriageway ----
    for name, lo, hi in (("ROAD_WEAR_SOUTH", 0.5, s_plate_s - 0.3), ("ROAD_WEAR_NORTH", s_plate_n + 0.3, cl.length - 0.5)):
        g = new_geo()
        n = max(2, int((hi - lo) / 2.0))
        tile_u = CATALOG["road_wear"]["tile_u_m"]
        for i in range(n):
            sa, sb = lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n
            corners = ((sa, 1), (sa, -1), (sb, -1), (sb, 1))            # west -> east, south -> north
            quad = []
            for s_, l_ in corners:
                p_ = cl.offset_point(s_, l_ * (width(s_) / 2 - 0.15))
                quad.append((p_[0], p_[1], Z0 + 0.006))
            add(g, quad, [(0, 1, 2, 3)])
            for k, (s_, l_) in enumerate(corners):
                g["uvs"][-4 + k] = ((1 - l_) / 2 * tile_u, s_)            # U across the road (fractions kept), V along
        place(name, g, "ROAD", ["road_wear"], uv="keep", props={"note": "alpha decal, reused from bandung_asia_afrika"})

    # ---- RAILWAY ----
    rh, hw = P("rail", "RAIL_HEIGHT"), P("rail", "RAIL_HEAD_WIDTH")
    zr = Z0 + P("rail", "RAIL_TOP_Z")
    bw, bh = P("rail", "BALLAST_TOP_WIDTH"), P("rail", "BALLAST_HEIGHT")
    sl, sw_, sh = P("rail", "SLEEPER_SIZE")
    sx0, sx1 = P("rail", "SLEEPERS_ONLY_WITHIN_X")
    ballast_geo = {}
    for idx, tr in ((1, track1), (2, track2)):
        name = f"RAIL_TRACK_{idx:02d}"
        par = empty(name, "TRACK", props={"gauge_m": gauge, "center_distance_m": d12, "status": "PROVISIONAL spacing",
                                          "role": "hero eastbound track" if idx == 1 else "second track",
                                          "centerline_json": json.dumps([[round(x, 3), round(y, 3)] for x, y in tr.p]),
                                          "rail_top_z": zr})
        offs = gauge / 2 + 0.035                                  # rail centreline (head centre) offset
        g, slots = xing.rails_geo([tr.offset(offs).p, tr.offset(-offs).p], zr)
        place(name + "_RAILS", g, "TRACK", slots, parent=par, props={"profile": "R54-like (PROVISIONAL)"})
        stations = []
        s = 0.0
        while s < tr.length:
            p = tr.at(s)
            if sx0 <= p[0] <= sx1 and not point_in_poly(p, plate_poly):
                t = tr.tangent(s)
                stations.append((p[0], p[1], math.atan2(t[1], t[0])))
            s += P("rail", "SLEEPER_SPACING")
        g, slots = xing.sleepers_geo(stations, zr, gauge, (sl, sw_, sh), rh)
        place(name + "_SLEEPERS", g, "TRACK", slots, parent=par,
              props={"note": f"sleepers only within x {sx0}..{sx1} (R2 budget), spacing {P('rail', 'SLEEPER_SPACING')} m"})
        g = new_geo()
        zt = zr - rh - sh + 0.04
        for i in range(len(tr.p) - 1):
            a, b = tr.s[i], tr.s[i + 1]
            prof = [(-(bw / 2 + 0.4), ZG - 0.02), (-bw / 2, zt), (bw / 2, zt), (bw / 2 + 0.4, ZG - 0.02)]
            ring = lambda s: [(tr.offset_point(s, l)[0], tr.offset_point(s, l)[1], z) for l, z in prof]
            ra, rb = ring(a), ring(b)
            for k in range(3):
                quad_facing(g, ra[k], ra[k + 1], rb[k + 1], rb[k], (0, 0, 1), 0)
        ballast_geo[name] = g
        place(name + "_BALLAST", g, "TRACK", ["BALLAST_PLACEHOLDER"], parent=par)
        REPORT["objects"][name]["length_m"] = round(tr.length, 1)

    # ---- CROSSING EQUIPMENT (north side, one post per kerb) ----
    pole_line_q = (cross_pt[0] + tnrm[0] * P("crossing", "POLE_OFFSET_FROM_TRACK_01"),
                   cross_pt[1] + tnrm[1] * P("crossing", "POLE_OFFSET_FROM_TRACK_01"))
    road_dir_n = cl.tangent(s_plate_n)
    yaw = yaw_from_direction(*road_dir_n)                    # local +Y = north (towards approaching traffic)
    pole_h, pole_d = P("crossing", "POLE_HEIGHT"), P("crossing", "POLE_DIAMETER")
    piv = P("crossing", "PIVOT_HEIGHT")
    L = P("crossing", "BARRIER_LENGTH")
    sec = P("crossing", "BARRIER_SECTION")
    mb = P("crossing", "MECHANISM_BOX")
    pl = P("crossing", "PLINTH")
    bol = P("crossing", "PLINTH_BOLLARDS")
    cb_len, cb_w = P("crossing", "CROSSBUCK_ARM")
    lz, ld, lsp = P("crossing", "LIGHT_Z"), P("crossing", "LIGHT_DIAMETER"), P("crossing", "LIGHT_SPACING")
    CP = {k: v["value"] for k, v in PARAMS["crossing"].items()}
    hinge_world = {}
    bar_obj = {}
    obstacles = []                                            # (name, (x, y)) for clearance checks
    setback = P("crossing", "POLE_SETBACK_FROM_KERB")

    def pole_xy(sd, wfn):
        lat = lambda s: sd * (wfn(s) / 2 + setback)
        sp_ = s_on_line(lat, pole_line_q)
        return cl.offset_point(sp_, lat(sp_)), sp_
    poles_xy = {"WEST": pole_xy(1, width)[0], "EAST": pole_xy(-1, width)[0]}
    old_west_xy = pole_xy(1, base_width)[0]                  # R3 pole position (provisional street width)
    for side_name, sd in (("WEST", 1), ("EAST", -1)):
        pxy, sp = pole_xy(sd, width)
        zb = Z0 + kh
        g, slots = xing.crossing_post_geo(CP)
        pole = place(f"CROSSING_POLE_{side_name}", g, "SIGNALS", slots,
                     loc=(pxy[0], pxy[1], zb), rot_z=yaw, props={"status": "PROVISIONAL position/size", "side": side_name})
        obstacles.append((pole.name, pxy))
        to_road = sd                                         # local X towards the road centre: west pole +X, east pole -X
        other = poles_xy["EAST" if side_name == "WEST" else "WEST"]
        wdx, wdy = other[0] - pxy[0], other[1] - pxy[1]      # world direction to the opposite post (pole line, parallel to track)
        swing_rot = math.atan2(-math.sin(yaw) * wdx + math.cos(yaw) * wdy, math.cos(yaw) * wdx + math.sin(yaw) * wdy)
        # crossbuck: double X (two tracks)
        g, slots = xing.crossbuck_geo(CP)
        place(f"CROSSING_CROSSBUCK_{side_name}", g, "SIGNALS", slots, parent=pole)
        for lr, dx in (("L", -lsp / 2), ("R", lsp / 2)):
            g, slots = xing.warning_light_geo(CP)
            place(f"CROSSING_WARNING_LIGHT_{side_name}_{lr}", g, "SIGNALS", slots, loc=(dx, 0.1, lz), parent=pole,
                  props={"animation": "R4: alternate flashing (pattern REFERENCE_REQUIRED)"})
        g, slots = xing.speaker_geo(CP)
        place(f"CROSSING_SPEAKER_{side_name}", g, "SIGNALS", slots,
              loc=(0, 0.05, P("crossing", "SPEAKER_Z")), parent=pole, props={"type": "electronic horn speaker (no bell), R2 F"})
        hx = to_road * (pole_d / 2 + mb[0] / 2 + 0.02)
        g, slots = xing.mechanism_geo(CP)
        place(f"CROSSING_MECHANISM_{side_name}", g, "BARRIERS", slots, loc=(hx, 0, 0), parent=pole)
        # barrier: origin = mechanical hinge; rest pose RAISED (idle). Local +Z = arm, local +X = towards road.
        # Lowering = rotate about local Y by +90 deg (R4).
        g, slots = xing.barrier_geo(CP)
        bar = place(f"CROSSING_BARRIER_{side_name}", g, "BARRIERS", slots,
                    loc=(hx, -(mb[1] / 2 + sec / 2 + 0.02), piv), rot_z=swing_rot, parent=pole,
                    props={"length_m": L, "length_status": P("crossing", "BARRIER_LENGTH_STATUS"), "pivot": "mechanical hinge",
                           "rest_pose": "RAISED (IDLE)", "lowered_pose": "local rotation Y +90 deg",
                           "swing_plane": "pole line, parallel to the track (PROVISIONAL)"})
        bar_obj[side_name] = bar
        bpy.context.view_layer.update()
        hinge_world[side_name] = tuple(bar.matrix_world.translation)
        # STOP sign + warning board: west side only (R2 F)
        if side_name == "WEST":
            st = P("crossing", "STOP_SIGN")
            g, slots = xing.stop_sign_geo(CP)
            stop = place("SIGN_STOP_WEST", g, "SIGNS", slots, uv="mixed",
                         loc=(-1.0, 0.35, 0.0), parent=pole, props={"status": "PROVISIONAL size/position"})
            wb = P("crossing", "WARNING_BOARD")
            g, slots = xing.warning_board_geo(CP)
            ox, oy = wb["offset_xy_from_west_pole"]
            bx_ = old_west_xy[0] + math.cos(yaw) * ox - math.sin(yaw) * oy   # kept at its R3 world position
            by_ = old_west_xy[1] + math.sin(yaw) * ox + math.cos(yaw) * oy
            board = place("SIGN_WARNING_BOARD_WEST", g, "SIGNS", slots, uv="mixed",
                          loc=(bx_, by_, zb), rot_z=yaw,
                          props={"text": "KURANGI KECEPATAN / HATI HATI / LINTASAN KERETA API (+ Jasa Raharja / KAI strip)",
                                 "status": "PROVISIONAL size/position; no typography in R3"})
            bpy.context.view_layer.update()
            obstacles += [("SIGN_STOP_WEST", tuple(stop.matrix_world.translation)[:2]),
                          ("SIGN_WARNING_BOARD_WEST", tuple(board.matrix_world.translation)[:2])]

    # barrier coverage when lowered (tips along +/-X of each hinge)
    hw_, he_ = hinge_world["WEST"], hinge_world["EAST"]
    dwe = math.hypot(he_[0] - hw_[0], he_[1] - hw_[1])
    gap = dwe - 2 * L
    REPORT["checks"].append({"check": "barrier coverage when lowered", "hinge_distance_m": round(dwe, 2),
                             "barrier_length_m": L, "gap_between_tips_m": round(gap, 2),
                             "result": ("COLLIDE: tips overlap" if gap < 0 else "OK (small tip gap)" if gap <= P("crossing", "MAX_TIP_GAP_M")
                                        else "GAP: booms do not close the road")})
    lat_of = lambda q, s: (q[0] - cl.at(s)[0]) * cl.normal(s)[0] + (q[1] - cl.at(s)[1]) * cl.normal(s)[1]
    issues = []
    for nm, sd in (("WEST", 1), ("EAST", -1)):
        h = hinge_world[nm]
        sh = bisect(lambda s: (cl.at(s)[0] - h[0]) * cl.tangent(s)[0] + (cl.at(s)[1] - h[1]) * cl.tangent(s)[1], 0, cl.length)
        lh = lat_of(h, sh) * sd
        if lh <= width(sh) / 2:
            issues.append(f"{nm} hinge not behind the kerb (lateral {lh:.2f} m, kerb {width(sh) / 2:.2f} m)")
        if lh >= base_width(sh) / 2 + sw_width(sh, sd):
            issues.append(f"{nm} hinge outside the sidewalk")
        tip = (h[0] + (hinge_world["EAST" if nm == "WEST" else "WEST"][0] - h[0]) / dwe * L,
               h[1] + (hinge_world["EAST" if nm == "WEST" else "WEST"][1] - h[1]) / dwe * L)
        st_ = bisect(lambda s: (cl.at(s)[0] - tip[0]) * cl.tangent(s)[0] + (cl.at(s)[1] - tip[1]) * cl.tangent(s)[1], 0, cl.length)
        if abs(lat_of(tip, st_)) > width(st_) / 2:
            issues.append(f"{nm} lowered tip beyond the opposite kerb")
        zt = h[2]
        if zt - (Z0 + kh) < 0.9:
            issues.append(f"{nm} lowered boom lower than 0.9 m above the sidewalk")
        d_rail = min(track1.distance(tip), track1.distance(h[:2])) - (gauge / 2 + hw)
        REPORT.setdefault("barrier_geometry", {})[nm] = {"hinge_xyz": [round(v, 3) for v in h], "lowered_tip_xy": [round(v, 3) for v in tip],
                                                       "hinge_lateral_from_centre_m": round(lh, 2), "kerb_lateral_m": round(width(sh) / 2, 2),
                                                       "boom_z_above_road_m": round(zt - Z0, 2), "lowered_min_dist_to_rail_m": round(d_rail, 2),
                                                       "raised_top_z_above_road_m": round(zt - Z0 + L, 2)}
        if d_rail < 1.0:
            issues.append(f"{nm} lowered boom within 1 m of a rail")
    REPORT["checks"].append({"check": "barrier UP/DOWN geometry (hinge behind kerb, tip over carriageway, above sidewalk, off the rails)",
                             "result": "OK" if not issues else "FAIL", "issues": issues})
    for nm, h in hinge_world.items():
        obstacles.append((f"CROSSING_BARRIER_{nm} (hinge)", h[:2]))
        # lowered arm points
        for t in (0.25, 0.5, 0.75, 1.0):
            obstacles.append((f"CROSSING_BARRIER_{nm} (lowered {int(t * 100)}%)",
                              (h[0] + (he_[0] - hw_[0]) / dwe * L * t * (1 if nm == "WEST" else -1),
                               h[1] + (he_[1] - hw_[1]) / dwe * L * t * (1 if nm == "WEST" else -1))))

    # ---- facade helper (R4): reuse facade_generator (windows, plinth, parapet) + weathering decals ----
    def facade_spec(kind, height):
        tpl = P("r4", "FACADE_TEMPLATES")[kind]
        z = tpl["plinth_m"]
        floors = []
        gf = tpl.get("ground")
        if gf:
            z1 = min(height - 0.3, z + gf["floor_h"])
            floors.append({"z": [z, z1], "window": dict(gf["window"])})
            z = z1
        up = tpl.get("upper")
        while up and z + up["floor_h"] <= height - 0.4:
            floors.append({"z": [z, z + up["floor_h"]], "window": dict(up["window"])})
            z += up["floor_h"]
        spec = {"bearing_range": [0, 360], "plinth_m": tpl["plinth_m"], "bay_m": tpl["bay_m"],
                "min_edge_m": tpl.get("min_edge_m", 3.0), "floors": floors}
        for key in ("parapet_m", "bands_every_m", "door"):
            if key in tpl:
                spec[key] = tpl[key]
        return spec

    def facade_building(name, ring, height, kind, wall, coll, props, seed, gz=None):
        ring = ring if signed_area(ring) > 0 else ring[::-1]
        spec = facade_spec(kind, height)
        facade_generator._LIT = P("r4", "GENERIC_LIT_WINDOWS")       # R6: a share of rooms lit at night (not dark / empty)
        if gz is None:
            gz = min(z_road(p[1], p[0]) for p in ring) - 0.2                  # = ZG except on the connector ramp / valley
        geo = facade_generator.part_geometry(ring, gz, height, spec)
        facade_generator._LIT = None
        slots = list(facade_generator.SLOTS)
        slots[0] = wall
        slots[facade_generator.EXTRA3] = "window_lit_warm"
        obj = place(name, geo, coll, slots, uv="keep", props=dict(props, facade=kind, wall_material=wall))
        decals = facade_generator.weathering_geometry(ring, gz, height, spec, P("r4", "WEATHERING"), seed=seed)
        if decals:
            place(name + "_GRIME", merge(decals), coll, slots, uv="keep", props={"note": "alpha-blended grime decals"})
        return obj

    # ---- GUARD HOUSES ----
    gh = PARAMS["guard_house"]
    fp = [nodes[n] for n in ways[gh["OSM_WAY"]["value"]]["nodes"][:-1]]
    g = new_geo()
    wall = gh["WALL_HEIGHT"]["value"]
    z = Z0 + wall
    scale = 1.0
    mean_r = sum(math.hypot(x - sum(p[0] for p in fp) / len(fp), y - sum(p[1] for p in fp) / len(fp)) for x, y in fp) / len(fp)
    for overhang, th in gh["ROOF_TIERS"]["value"]:
        base_scale = (mean_r + overhang) / mean_r
        cx_ = sum(p[0] for p in fp) / len(fp)
        cy_ = sum(p[1] for p in fp) / len(fp)
        base = [(cx_ + (x - cx_) * base_scale, cy_ + (y - cy_) * base_scale) for x, y in fp]
        frustum(g, base, z, z + th, 0.45, 1)
        z += th * 0.75
    house = facade_building("CROSSING_GUARD_HOUSE", fp, wall + 0.2, "guard_house", "plaster_white_aged", "CROSSING",
                            {"osm_way": gh["OSM_WAY"]["value"], "roof": "tiered pagoda", "height_status": "HEIGHT_PROVISIONAL"}, 7)
    place("CROSSING_GUARD_HOUSE_ROOF", g, "CROSSING", ["ROOF_PLACEHOLDER", "ROOF_PLACEHOLDER"],
          props={"roof": "tiered pagoda (2 tiers, SV 2026)", "height_status": "HEIGHT_PROVISIONAL"})
    obstacles.append(("CROSSING_GUARD_HOUSE", None, fp))
    fp2 = [nodes[n] for n in ways[gh["SE_BOX_OSM_WAY"]["value"]]["nodes"][:-1]]
    facade_building("CROSSING_BOX_JPL162_SE", fp2, gh["SE_BOX_HEIGHT"]["value"] + 0.2, "guard_house", "plaster_white_aged",
                    "CROSSING", {"osm_way": gh["SE_BOX_OSM_WAY"]["value"], "shape": "REFERENCE_REQUIRED", "height_status": "HEIGHT_PROVISIONAL"}, 8)
    obstacles.append(("CROSSING_BOX_JPL162_SE", None, fp2))

    # ---- BUILDINGS ----
    bx0, bx1 = P("slice", "BACKGROUND_X")
    by0, by1 = P("slice", "BACKGROUND_Y")
    lvl_h, dflt = P("buildings", "LEVEL_HEIGHT_M"), P("buildings", "DEFAULT_LEVELS")
    overrides = P("buildings", "HEIGHT_OVERRIDES_LEVELS")
    high, landmark, skip = P("buildings", "HIGH"), P("buildings", "LANDMARK"), P("buildings", "SKIP")
    REPORT["buildings"] = []
    AA_BUILDINGS = {f["properties"]["id"] for f in json.load(open(os.path.join(            # built by the Asia Afrika map:
        ROOT, "data", "buildings", "asia_afrika_buildings_osm.geojson"), encoding="utf-8"))["features"]}   # no duplicates
    for wid in sorted(ways, key=int):
        w = ways[wid]
        if "building" not in w["tags"] or wid in skip or w["nodes"][0] != w["nodes"][-1] or "w" + wid in AA_BUILDINGS:
            continue
        fp = [nodes[n] for n in w["nodes"][:-1] if n in nodes]
        if len(fp) < 3:
            continue
        cx_, cy_ = sum(p[0] for p in fp) / len(fp), sum(p[1] for p in fp) / len(fp)
        if not (bx0 <= cx_ <= bx1 and by0 <= cy_ <= by1):
            continue
        if any(on_junction_roads(q, 0.3) for q in fp):            # 2026-10-06: no corner may reach the carriageway
            REPORT["warnings"].append(f"building {wid} skipped: footprint on the junction roads")
            continue
        t = w["tags"]
        if wid in overrides:
            levels, hs = overrides[wid], "HEIGHT_PROVISIONAL (override)"
        elif t.get("building:levels"):
            levels, hs = float(t["building:levels"]), "HEIGHT_PROVISIONAL (OSM building:levels)"
        else:
            levels, hs = dflt, "HEIGHT_PROVISIONAL (default)"
        h = float(t["height"]) if t.get("height") else levels * lvl_h
        s_n = bisect(lambda s: cl.at(s)[1] - min(max(cy_, cl.at(0)[1] + 0.1), cl.at(cl.length)[1] - 0.1), 0, cl.length)
        lat_min = min(abs((p[0] - cl.at(s_n)[0])) for p in fp)
        if wid in landmark:
            coll, tier = "LANDMARKS", "LANDMARK"
        elif wid in high:
            coll, tier = "BUILDINGS_HIGH", "HIGH"
        elif lat_min - base_width(s_n) / 2 <= P("buildings", "MEDIUM_MAX_DIST_FROM_ROAD_M"):
            coll, tier = "BUILDINGS_MEDIUM", "MEDIUM"
        else:
            coll, tier = "BUILDINGS_LOW", "LOW"
        flags = []
        if any(abs(p[0] - cl.at(s_n)[0]) < base_width(s_n) / 2 for p in fp) and by0 < cy_ < by1:
            flags.append("OVERLAPS_CARRIAGEWAY")
        elif lat_min < base_width(s_n) / 2 + max(sw_width(s_n, 1), sw_width(s_n, -1)):
            flags.append("OVERLAPS_PROVISIONAL_SIDEWALK")
        label = re.sub(r"[^A-Z0-9]+", "_", t.get("name", "").upper()).strip("_")
        name = f"BUILDING_{wid}" + (f"_{label}" if label else "")
        walls = P("r4", "BUILDING_WALLS")
        wall_mat = walls.get(wid) or walls["_default"][int(wid) % len(walls["_default"])]
        kind = P("r4", "BUILDING_FACADES").get(wid) or P("r4", "BUILDING_FACADES")["_" + tier]
        props = {"osm_way": wid, "height_m": round(h, 2), "height_status": hs, "tier": tier, "flags": ",".join(flags)}
        spec_file = P("r4", "LANDMARK_SPECS").get(wid)
        if spec_file:                                   # R6: photo-based landmark spec (Asia Afrika facade_generator format)
            spec = json.load(open(os.path.join(ROOT, spec_file), encoding="utf-8"))
            ring = fp if signed_area(fp) > 0 else fp[::-1]
            gz_l = min(z_road(q[1], q[0]) for q in ring) - 0.2                  # valley / ramp aware (was flat ZG)
            objs, _ = facade_generator.build_landmark(spec, {"w" + wid: ring}, {"w" + wid: gz_l})
            for part, geo, over in objs:
                slots = list(facade_generator.SLOTS)
                for slot, m in dict(spec["materials"], **(over or {})).items():
                    slots[facade_generator.SLOT_BY_NAME[slot]] = m
                o = place(f"{name}_{part.upper()}", geo, coll, slots, uv="keep",
                          props=dict(props, landmark_spec=spec_file, model_status=spec["status"]))
                if part == "grime":
                    o.visible_shadow = False
            h = max(p_["height_m"] for p_ in spec["parts"])
            props["height_m"], hs = h, spec["status"]
        else:
            facade_building(name, fp, h + 0.2, kind, wall_mat, coll, props, int(wid) % 997)
        obstacles.append((name, None, fp))
        REPORT["buildings"].append({"name": name, "tier": tier, "height_m": round(h, 1), "height_status": hs, "flags": flags})


    # ---- BRAGA ROW (2026-10-06): modelled buildings with real window openings, shutters, broken eaves (user: 'se detail
    # mungkin kayak Tamblong, bukan tempelan, lusuh, atap bolong'); data/braga_crossing/braga_row.json ----
    import braga_row_buildings as brb
    BR_ = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "braga_row.json"), encoding="utf-8"))
    ROW_SHRUBS = []
    STREET_REQ = []                                                       # lamps / trees from the Braga lots (Street View spots)
    ROW_FRONTS = []                                                       # (name, A, U, N, length) of every Braga row lot
    for bd in BR_["buildings"]:
        nm = "BRAGA_ROW_" + bd["name"]
        if bd["style"] == "indische":
            cx_, cy_, r_ = bd["arc"]["center"][0], bd["arc"]["center"][1], bd["arc"]["r"]
            path = [tuple(bd["path_start"])]
            for k in range(25):                                                   # quarter arc, 25 points (smooth)
                a_ = math.radians(90.0 - 90.0 * k / 24)
                path.append((cx_ + r_ * math.cos(a_), cy_ + r_ * math.sin(a_)))
            path.append(tuple(bd["path_end"]))
            gz = min(z_road(q[1], q[0]) for q in path) - 0.2
            F = brb.PathFac(path, gz, name=nm, lit_pct=bd["lit_pct"])
            top_h = brb.indische2(F, bd)
            ring = path + [tuple(q) for q in bd["back"]]
            ring = ring if signed_area(ring) > 0 else ring[::-1]
            core = facade_generator.inset_ring(ring, 0.35)
            prism(F.g, core if signed_area(core) > 0 else core[::-1], gz - 0.5, gz + top_h - 0.1, F.S("plaster_white_aged"))
            roofr = facade_generator.inset_ring(ring, 2.2)
            frustum(F.g, roofr if signed_area(roofr) > 0 else roofr[::-1], gz + top_h - 0.1, gz + top_h + bd["roof_rise"], 0.45,
                    F.S("roof_tile_red"))
            # 3D letters along the curved fascia (Georgia serif, wide spacing like the real sign)
            tx = bd["letters"]
            tcu = bpy.data.curves.new("TMP_TXT", "FONT")
            tcu.body = tx["text"]
            tcu.size = tx["size"]
            tcu.space_character = tx["spacing"]
            tcu.extrude = tx["depth"] / 2
            fp_ = tx.get("font")
            if fp_ and os.path.isfile(fp_):
                tcu.font = bpy.data.fonts.load(fp_, check_existing=True)
            tob = bpy.data.objects.new("TMP_TXT", tcu)
            bpy.context.scene.collection.objects.link(tob)
            me_ = tob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            tv = [tuple(v.co) for v in me_.vertices]
            tfc = [tuple(p.vertices) for p in me_.polygons]
            tob.to_mesh_clear()
            bpy.data.objects.remove(tob)
            bpy.data.curves.remove(tcu)
            wmin, wmax = min(v[0] for v in tv), max(v[0] for v in tv)
            sc_ = tx["s_center"]
            mapped = [F.xf(sc_ + (wmax + wmin) / 2 - v[0], 0.77 + tx["depth"] / 2 + v[2], tx["z"] + v[1]) for v in tv]
            add(F.g, mapped, tfc, F.S("plaster_white_aged"))
            # MLD LED billboard on the corner + its louvred service box
            mb = bd["mld"]
            q_, _, n_ = F.frame(mb["s"])
            c_ = (q_[0] + n_[0] * mb["out"], q_[1] + n_[1] * mb["out"])
            braga_props.screen_box(F.g, F.S, c_, gz + mb["z"], n_, mb["w"], mb["h"], F.S(mb.get("screen", "braga_mld_screen2")), depth=0.5)
            ws_ = mb["warning"]                                                   # 'PERINGATAN' strip under the screen
            photo_quad(F.g, (c_[0] + n_[0] * 0.02, c_[1] + n_[1] * 0.02, gz + mb["z"] - 0.32), (-n_[1], n_[0], 0.0), (0, 0, 1),
                       mb["w"] * 0.7, 0.36, F.S(ws_))
            for sg in bd["signs"]:                                                # box / banner signs (crops)
                q_, t_, n_ = F.frame(sg["s"])
                c_ = (q_[0] + n_[0] * sg["out"], q_[1] + n_[1] * sg["out"], gz + sg["z"])
                if sg.get("blade"):
                    for sgn in (1, -1):
                        photo_quad(F.g, (c_[0] + t_[0] * sgn * 0.08, c_[1] + t_[1] * sgn * 0.08, c_[2]),
                                   (n_[0] * sgn, n_[1] * sgn, 0.0), (0, 0, 1), sg["w"], sg["h"], F.S(sg["material"]))
                    pb_ = [(c_[0] + t_[0] * a + n_[0] * b, c_[1] + t_[1] * a + n_[1] * b) for a, b in
                           ((-0.07, -sg["w"] / 2), (0.07, -sg["w"] / 2), (0.07, sg["w"] / 2), (-0.07, sg["w"] / 2))]
                    prism(F.g, pb_ if signed_area(pb_) > 0 else pb_[::-1], c_[2] - sg["h"] / 2, c_[2] + sg["h"] / 2, F.S("crossing_paint_black"))
                else:
                    photo_quad(F.g, c_, (-t_[0], -t_[1], 0.0), (0, 0, 1), sg["w"], sg["h"], F.S(sg["material"]))
            fp = ring
        elif bd["style"] == "antara":                                   # straight front + quarter-round corner + side street
            A_, N_ = tuple(bd["A"]), tuple(bd["N"])
            Ln_ = math.hypot(*N_)
            N_ = (N_[0] / Ln_, N_[1] / Ln_)
            U_ = (N_[1], -N_[0])
            pc_ = bd["path_corner"]
            r_, L1_ = pc_["r"], bd["length"] - pc_["r"]
            P1_ = (A_[0] + U_[0] * L1_, A_[1] + U_[1] * L1_)
            C_ = (P1_[0] - N_[0] * r_, P1_[1] - N_[1] * r_)
            path = [A_, P1_] + [(C_[0] + r_ * (N_[0] * math.cos(t_) + U_[0] * math.sin(t_)), C_[1] + r_ * (N_[1] * math.cos(t_) + U_[1] * math.sin(t_)))
                                for t_ in [math.pi / 2 * k / 12 for k in range(1, 13)]]
            E_ = path[-1]
            path.append((E_[0] - N_[0] * (pc_["side_m"] - r_), E_[1] - N_[1] * (pc_["side_m"] - r_)))
            gz = min(z_road(q[1], q[0]) for q in path) - 0.2
            F = brb.PathFac(path, gz, name=nm, lit_pct=bd["lit_pct"])
            top_h = brb.antara(F, bd)
            tx = bd.get("letters")
            if tx:                                                      # 3D letters following the curved front (like Indische)
                tcu = bpy.data.curves.new("TMP_TXT", "FONT")
                tcu.body, tcu.size, tcu.space_character, tcu.extrude = tx["text"], tx["size"], tx.get("spacing", 1.0), tx["depth"] / 2
                if tx.get("font") and os.path.isfile(tx["font"]):
                    tcu.font = bpy.data.fonts.load(tx["font"], check_existing=True)
                tob = bpy.data.objects.new("TMP_TXT", tcu)
                bpy.context.scene.collection.objects.link(tob)
                me_ = tob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
                tv = [tuple(v.co) for v in me_.vertices]
                tfc = [tuple(p_.vertices) for p_ in me_.polygons]
                tob.to_mesh_clear()
                bpy.data.objects.remove(tob)
                bpy.data.curves.remove(tcu)
                wmin, wmax = min(v[0] for v in tv), max(v[0] for v in tv)
                sc_ = tx["s_center"]
                add(F.g, [F.xf(sc_ + (wmax + wmin) / 2 - v[0], tx.get("d", 0.15) + tx["depth"] / 2 + v[2], tx["z"] + v[1]) for v in tv], tfc,
                    F.S(tx.get("material", "plaster_white_aged")))
            inner_ = [F.xf(sv_, -bd.get("depth", 9.0), 0)[:2] for sv_ in [F.L * k / 24 for k in range(25)]]
            ring = path + inner_[::-1]
            ring = ring if signed_area(ring) > 0 else ring[::-1]
            fp = ring
        elif bd["style"] == "aa_corner":                                # Starbucks / Circle K corner (AA detail stage 1)
            F, fp, top_h = build_aa_corner(bd, nm)
        elif bd["style"] == "indische_old":
            path = [tuple(q) for q in bd["path"]]
            gz = min(z_road(q[1], q[0]) for q in path) - 0.2
            F = brb.Fac(path[0], (0.0, 1.0), gz, name=nm, lit_pct=bd["lit_pct"])
            segs = brb.indische(F, path, bd, gz)
            ring = path + [tuple(q) for q in bd["back"]]
            ring = ring if signed_area(ring) > 0 else ring[::-1]
            core = facade_generator.inset_ring(ring, 0.3)                         # behind the facade skin (reveals 0.3)
            prism(F.g, core if signed_area(core) > 0 else core[::-1], gz - 0.5, gz + bd["height"], F.S("plaster_white_aged"))
            frustum(F.g, facade_generator.inset_ring(ring, -0.7), gz + bd["height"], gz + bd["height"] + bd["roof_rise"], 0.45,
                    F.S("roof_tile_red"))
            top_h = bd["height"] + bd["roof_rise"]
            fp = ring
        else:
            A, N = tuple(bd["A"]), tuple(bd["N"])
            F = brb.Fac(A, N, 0.0, name=nm, lit_pct=bd["lit_pct"])
            F.uplights_on = bool(bd.get("uplights"))
            L = bd["length"]
            ends = [F.xf((0.0, 0.0, 0.0)), F.xf((L, 0.0, 0.0))]
            F.gz = bd["gz"] if "gz" in bd else min(z_road(q[1], q[0]) for q in ends) - 0.2   # gz: AA-side lots (sidewalk z)
            import suni_frontages
            if bd.get("uplights"):                                      # spot lights on the brand signs (night); set before the style runs, F.uplight() is a no-op otherwise
                F.uplights_on = True
            import naripan_1994_styles as n94                              # hero pass 2026-12-17
            top_h = (getattr(brb, bd["style"], None) or getattr(n94, bd["style"], None) or getattr(suni_frontages, bd["style"]))(F, bd)
            if bd.get("photo") and not getattr(F, "photo_done", False):     # hybrid photo facade over a custom style
                brb.photo_skin(F, bd)
                top_h = max(top_h or 0.0, bd["height"])
            brb.street_items(F, bd)                                        # Street View lamp / tree spots (2026-10-16)
            if bd.get("extras"):                                           # phase E: AC units, meter box, grilles, roof tank
                brb.facade_extras(F, bd, top_h or bd.get("height", 6.0))
            for k_, (tp_, preset_, th_) in enumerate(F.trees):
                empty(f"TREE_{nm}_{k_:02d}", "VEGETATION", loc=tp_, props={"preset": preset_, "tree_height_m": th_, "status": "braga row tree (2026-10-07)"})
            for (txt_, lp_q, nf_, sz_, dp_, mt_, fo_) in F.letters:     # 3D shop letters
                tv_, tf_ = txt3d(txt_, sz_, dp_, fo_)
                rx_, ry_ = -nf_[1], nf_[0]
                add(F.g, [(lp_q[0] + rx_ * v[0] + nf_[0] * (v[2] + dp_ / 2), lp_q[1] + ry_ * v[0] + nf_[1] * (v[2] + dp_ / 2), lp_q[2] + v[1])
                          for v in tv_], tf_, F.S(mt_))
            fp = [F.xf((0.0, 0.0, 0))[:2], F.xf((L, 0.0, 0))[:2], F.xf((L, -bd["depth"], 0))[:2], F.xf((0.0, -bd["depth"], 0))[:2]]
            fp = fp if signed_area(fp) > 0 else fp[::-1]
        bprops = {"source": "user Street View screenshots 2024 (braga_row.json)", "status": "MODELLED, sizes ESTIMATED",
                  "height_m": round(top_h, 1)}
        if bd.get("lights_udz") and bd["style"] != "indische":                  # CSP point lights inside / under the canopy
            bprops["csp_lights"] = json.dumps([list(F.xf(tuple(q))) for q in bd["lights_udz"]])
            bprops["csp_light_cfg"] = json.dumps(bd["light_cfg"])
        place(nm, F.g, "BUILDINGS_HIGH", F.slots, uv="mixed", props=bprops)
        for tag_, X_, pr_ in getattr(F, "own", []):                         # naripan_1994_styles.own: doors, walk floors
            if pr_.get("walk"):
                place(f"1SIDEWALK_{nm}_{tag_}", X_.g, "COLLISION", X_.slots, props={"ac_invisible": True})
            else:
                place(f"{nm}_{tag_}", X_.g, "BUILDINGS_HIGH", X_.slots, uv="mixed", props=pr_)
        ROW_SHRUBS.extend(getattr(F, "shrubs", []))
        STREET_REQ.extend(getattr(F, "street_req", []))
        if hasattr(F, "A"):                                                   # straight lots only (PathFac curves skip)
            ROW_FRONTS.append((nm, F.A, F.U, F.N, L))
        SRC_ = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "street_rows.json"), encoding="utf-8"))
        for tag_, pts_, cfg_ in (("SIGN", getattr(F, "lights", []), SRC_.get("uplight_cfg")), ("SHOP", getattr(F, "int_lights", []), SRC_.get("shop_light_cfg"))):
            if pts_:
                empty(f"{nm}_{tag_}_LIGHTS", "BUILDINGS_HIGH", loc=tuple(pts_[0]),
                      props={"csp_lights": json.dumps([[round(c_, 3) for c_ in q_] for q_ in pts_]), "csp_light_cfg": json.dumps(cfg_)})
        gzf = min(z_road(q[1], q[0]) for q in fp) - 0.2
        wspec = {"bearing_range": [0, 360], "min_edge_m": 2.0, "bay_m": 99, "floors": [], "pilaster": None,
                 "cornices_z": [4.0, 7.5, 11.0]}
        wcfg = {"base_m": 1.5, "streaks_m": 2.2, "sill_streaks_m": 0.8, "soot_m": 1.6, "blotches_per_10m": 4.0}
        if bd.get("style") == "shoprow":                                    # shop fronts are recessed: no base grime over glass
            wcfg.update({"base_m": 0.0, "blotches_per_10m": 2.0})
            wspec = dict(wspec, cornices_z=[z_ for z_ in (7.5, 11.0) if z_ < top_h - 0.5])
        wall_h = min(top_h, bd.get("height", top_h), 14.0)                # roof rise / plant room excluded (decals floated in the sky)
        wspec = dict(wspec, cornices_z=[z_ for z_ in wspec["cornices_z"] if z_ < wall_h - 0.4])   # no run-off above the wall top
        dec = bd.get("weathering", True) and facade_generator.weathering_geometry(fp, gzf, wall_h, wspec, wcfg,
                                                                               seed=zlib.crc32(nm.encode()) % 997)
        if dec:
            place(nm + "_GRIME", merge(dec), "BUILDINGS_HIGH", list(facade_generator.SLOTS), uv="keep",
                  props={"note": "alpha-blended grime decals"})
        for k_, (ring_, h_) in enumerate(getattr(F, "grime_boxes", [])):   # set-back hero walls (naripan_1994_styles)
            ws_ = dict(wspec, cornices_z=[z_ for z_ in (4.0, 7.5, 11.0) if z_ < min(h_, 14.0) - 0.4])
            d_ = facade_generator.weathering_geometry(ring_, F.gz, min(h_, 14.0), ws_, wcfg, seed=(zlib.crc32(nm.encode()) + k_) % 997)
            if d_:
                place(f"{nm}_GRIME{k_}", merge(d_), "BUILDINGS_HIGH", list(facade_generator.SLOTS), uv="keep",
                      props={"note": "alpha-blended grime decals"})
        obstacles.append((nm, None, fp))
        REPORT["buildings"].append({"name": nm, "tier": "MODELLED", "height_m": round(top_h, 1), "height_status": "ESTIMATED",
                                    "flags": []})

    # ---- VEGETATION (R4: procedural trees from tree_generator, scaled to the canopy) ----
    trees = []
    tree_cfg = json.load(open(os.path.join(ROOT, "data", "vegetation", "tree_config.json"), encoding="utf-8"))
    tree_meshes = {}
    for ti, tdef in enumerate(P("vegetation", "TREES")):
        tx, ty = tdef["trunk"]
        r, h = tdef["canopy_r"], tdef["height"]
        rz = r * 0.55
        preset = tree_cfg["presets"][tdef.get("preset", "shade_spreading")]
        key = (preset["name"], ti % 3)
        if key not in tree_meshes:
            tg = tree_generator.build_tree(preset, "LOD0", ti % 3)
            tree_meshes[key] = create_shared_mesh(f"TREE_{preset['name'].upper()}_{ti % 3}_MESH", tg,
                                                  [mat(m) for m in tg["material_slots"]])
        tobj = place(tdef["id"], None, "VEGETATION", [], loc=(tx, ty, ZG), mesh=tree_meshes[key],
              props={"status": "PROVISIONAL (Esri canopy + SV)", "preset": preset["name"],
                     "canopy_bottom_z_above_road": round(h - 2 * rz - 0.2, 2)})
        tobj.scale = (r / preset["ref_crown_radius_m"], r / preset["ref_crown_radius_m"], h / preset["ref_height_m"])
        obstacles.append((tdef["id"] + " (trunk)", (tx, ty)))
        trees.append((tdef["id"], (tx, ty, ZG + h - rz), r, rz))
        for trk_name, trk in (("RAIL_TRACK_01", track1), ("RAIL_TRACK_02", track2)):
            if trk.distance((tx, ty)) < r and (h - 2 * rz - 0.2) < 3.815 + 0.5:
                REPORT["warnings"].append(f"{tdef['id']} canopy may hang into the train envelope over {trk_name}")

    # ---- STREET FURNITURE (reuse existing assets) ----
    lamp_geo = build_lamp_braga(FURNITURE["assets"]["street_lamp_braga"], "LOD1")
    lamp_mesh = create_shared_mesh("STREET_LAMP_BRAGA_MESH", lamp_geo,
                                   [mat("STREET_FURNITURE_PLACEHOLDER"), mat("LAMP_GLASS_PLACEHOLDER"), mat("planter_white"),
                                    mat("flower_red")])
    sph_geo = stone_sphere(FURNITURE["assets"]["stone_sphere"], "LOD1")
    sph_mesh = create_shared_mesh("STONE_SPHERE_MESH", sph_geo, [mat("STONE_PLACEHOLDER")])
    excl = P("street_furniture", "EXCLUDE_AROUND_TRACKS_M")
    lamps = []

    def furniture_ok(s, side):
        y = cl.at(s)[1]
        if abs(y - ref[1]) < excl or (side > 0 and vm_gap[0] - 1 < y < vm_gap[1] + 1):
            return False
        return True
    bld_zones = [facade_generator.inset_ring(o_[2] if signed_area(o_[2]) > 0 else o_[2][::-1], -1.7)
                 for o_ in obstacles if len(o_) == 3 and o_[2]]          # footprint + canopy / awning reach

    def under_building(q):
        return any(point_in_poly(q, z_) for z_ in bld_zones)
    k = 0
    for side in (1, -1):
        s = 6.0
        while s < cl.length - 2:
            lat = side * (base_width(s) / 2 + P("street_furniture", "LAMP_OFFSET_FROM_KERB_M"))
            for ds_ in (0.0, 2.5, -2.5, 5.0, -5.0):                   # slide past canopies (user: lamp through a building)
                if 0 < s + ds_ < cl.length and not under_building(cl.offset_point(s + ds_, lat)):
                    break
            else:
                ds_ = None
            if ds_ is not None and furniture_ok(s + ds_, side):
                p = cl.offset_point(s + ds_, lat)
                n = cl.normal(s + ds_)
                k += 1
                o = create_instance(f"STREET_LAMP_BRAGA_{k:02d}", lamp_mesh, COLL["STREET_FURNITURE"], (p[0], p[1], Z0 + kh),
                                    yaw_from_direction(-n[0] * side, -n[1] * side), {"status": "PATTERN (spacing PROVISIONAL)"})
                REPORT["objects"][o.name] = {"collection": "STREET_FURNITURE", "triangles": lamp_geo["triangles"]}
                lamps.append(p)
                obstacles.append((o.name, p))
            s += P("street_furniture", "LAMP_SPACING_M")
    k = 0
    sph_tris = sum(len(f) - 2 for f in sph_geo["faces"])
    for side in (1, -1):
        s = 2.0
        while s < cl.length - 1:
            north = cl.at(s)[1] > ref[1]
            allowed = north or side > 0                       # SV: north both sides, south west side only
            if allowed and furniture_ok(s, side):
                lat = side * (base_width(s) / 2 + P("street_furniture", "SPHERE_OFFSET_FROM_KERB_M"))
                p = cl.offset_point(s, lat)
                if min([math.hypot(p[0] - q[0], p[1] - q[1]) for q in lamps] + [9]) > 1.2:
                    k += 1
                    o = create_instance(f"STONE_SPHERE_{k:03d}", sph_mesh, COLL["STREET_FURNITURE"], (p[0], p[1], Z0 + kh),
                                        0.0, {"status": "PATTERN"})
                    REPORT["objects"][o.name] = {"collection": "STREET_FURNITURE", "triangles": sph_tris}
            s += P("street_furniture", "SPHERE_SPACING_M")
    for i, pdef in enumerate(P("street_furniture", "RAISED_PLANTERS"), 1):
        g = new_geo()
        a, b, c = pdef["size"]
        box(g, -a / 2, a / 2, -b / 2, b / 2, 0, c, 0)
        place(f"PLANTER_RAISED_{i:02d}", g, "STREET_FURNITURE", ["PLINTH_PLACEHOLDER"],
              loc=(pdef["xy"][0], pdef["xy"][1], Z0 + kh), props={"status": "PROVISIONAL"})
        obstacles.append((f"PLANTER_RAISED_{i:02d}", tuple(pdef["xy"])))

    DET_EARLY = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "details.json"), encoding="utf-8"))
    # ---- R6 JUNCTIONS (roads, plaza, sidewalks, lamps, island, tugu) + background towers ----
    from braga_geo import extend

    def offset_line(pl, d_):
        out = []
        for i, q in enumerate(pl):
            a_ = pl[max(0, i - 1)]
            b_ = pl[min(len(pl) - 1, i + 1)]
            dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
            L = math.hypot(dx_, dy_) or 1.0
            out.append((q[0] - dy_ / L * d_, q[1] + dx_ / L * d_))   # left of travel
        return out

    def densify(pl, step=4.0):
        out = [pl[0]]
        for a_, b_ in zip(pl, pl[1:]):
            n_ = max(1, int(math.dist(a_, b_) / step))
            out += [(a_[0] + (b_[0] - a_[0]) * k / n_, a_[1] + (b_[1] - a_[1]) * k / n_) for k in range(1, n_ + 1)]
        return out

    def tugu_geo(g, tx, ty, zb):
        """White tugu: stepped base, pedestal, shaft with dark niches, open lantern on 4 posts, dome, finial."""
        for hw_, z0_, z1_ in ((1.6, zb, zb + 0.35), (1.35, zb + 0.35, zb + 0.7), (1.05, zb + 0.7, zb + 2.6), (0.8, zb + 2.6, zb + 5.0)):
            box(g, tx - hw_, tx + hw_, ty - hw_, ty + hw_, z0_, z1_, 0)
        box(g, tx - 1.15, tx + 1.15, ty - 1.15, ty + 1.15, zb + 2.5, zb + 2.75, 0)
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cxn, cyn = tx + sx * 0.81, ty + sy * 0.81
            box(g, cxn - (0.02 if sx else 0.3), cxn + (0.02 if sx else 0.3), cyn - (0.3 if sx else 0.02), cyn + (0.3 if sx else 0.02),
                zb + 3.0, zb + 4.4, 3)
        box(g, tx - 1.0, tx + 1.0, ty - 1.0, ty + 1.0, zb + 5.0, zb + 5.2, 0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box(g, tx + sx * 0.8 - 0.13, tx + sx * 0.8 + 0.13, ty + sy * 0.8 - 0.13, ty + sy * 0.8 + 0.13, zb + 5.2, zb + 6.9, 0)
        box(g, tx - 1.05, tx + 1.05, ty - 1.05, ty + 1.05, zb + 6.9, zb + 7.15, 0)
        ellipsoid(g, (tx, ty, zb + 7.15), 0.85, 0.8, 6, 12, 0)
        cylinder(g, tx, ty, zb + 7.9, zb + 8.7, 0.05, 6, 0, r_top=0.02)

    def leg_geom(lg, lp):
        """Densified centreline + half widths per point (width_m, or width_profile [[s, w], ...] along the leg)."""
        lp = densify(lp)
        prof = lg.get("width_profile")
        if not prof:
            return lp, [lg["width_m"] / 2] * len(lp)
        hws, s_ = [], 0.0
        for i, q in enumerate(lp):
            if i:
                s_ += math.dist(lp[i - 1], q)
            if s_ <= prof[0][0]:
                w_ = prof[0][1]
            elif s_ >= prof[-1][0]:
                w_ = prof[-1][1]
            else:
                for (sa, wa), (sb, wb) in zip(prof, prof[1:]):
                    if sa <= s_ <= sb:
                        w_ = wa + (wb - wa) * (s_ - sa) / (sb - sa)
                        break
            hws.append(w_ / 2)
        return lp, hws

    def offset_var(pl, ds, sd):
        out = []
        for i, q in enumerate(pl):
            a_ = pl[max(0, i - 1)]
            b_ = pl[min(len(pl) - 1, i + 1)]
            dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
            L = math.hypot(dx_, dy_) or 1.0
            out.append((q[0] - dy_ / L * ds[i] * sd, q[1] + dx_ / L * ds[i] * sd))
        return out

    ALL_LEGS = [(lg["name"],) + leg_geom(lg, lp) for jn in JUNCTIONS for lg, lp in jn["legs"]]

    def in_other_road(q, own, margin):
        """True when q lies on the carriageway of another leg (T junctions: Viaduct / Perintis / Kebon Jukut)."""
        for nm_, lp_, hws_ in ALL_LEGS:
            if nm_ == own:
                continue
            for i in range(len(lp_) - 1):
                a_, b_ = lp_[i], lp_[i + 1]
                dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
                L2 = dx_ * dx_ + dy_ * dy_ or 1e-9
                t_ = max(0.0, min(1.0, ((q[0] - a_[0]) * dx_ + (q[1] - a_[1]) * dy_) / L2))
                if math.hypot(q[0] - a_[0] - t_ * dx_, q[1] - a_[1] - t_ * dy_) < hws_[i] + margin:
                    return True
        return False

    junction_roads = []
    CORNER_ENDS = list(SLICE_ENDS)
    DRAWN_LEGS = []                                                     # (centreline, half width) of legs already drawn
    cl_pts = [cl.at(cl.length * i / 200) for i in range(201)]
    for jn in JUNCTIONS:
        J, plaza, mon = jn["cfg"], jn["plaza"], jn["mon"]
        tag = J["name"]
        sww = J["sidewalk_width_m"]
        ring_out = facade_generator.inset_ring(plaza, -sww)
        gj, gjm, gjs = new_geo(), new_geo(), new_geo()
        NET["road"].append(list(plaza))
        NET["sw"].append(("buffer", list(plaza), sww))
        add(gj, [(x, y, Z0 + 0.004) for x, y in plaza], [tuple(range(len(plaza)))], 0)
        k = 0
        for lg, lp in jn["legs"]:
            lp, hws = leg_geom(lg, lp)
            A, Bq = offset_var(lp, hws, 1), offset_var(lp, hws, -1)
            mi_ = 1 if lg.get("surface") == "braga_road_pavers" else 0
            NET["road"].append(A + Bq[::-1])                            # -> ROAD NETWORK
            for sd_n in (1, -1):
                swn_ = lg.get("sidewalk_lr", [sww, sww])[0 if sd_n > 0 else 1]
                if swn_ > 0:
                    NET["sw"].append(offset_var(lp, hws, sd_n) + offset_var(lp, [h + swn_ for h in hws], sd_n)[::-1])
            NET["caps"].append((lp[-1], max(hws) + 1.5))
            if mi_:                                                     # pavers start past the junction corner, straight edge
                k0_ = next((k_ for k_ in range(len(lp)) if not point_in_poly(lp[k_], ring_out)), 0)
                NET["pav"].append(("line", lp[k0_:], max(hws) + 0.6))
            def zq(q):                                                  # own-position height: the valley slopes across the
                return z_road(q[1], q[0])                               # road too (centreline z let the terrain poke through)
            for i in range(len(lp) - 1):
                cq_ = ((A[i][0] + Bq[i][0] + A[i + 1][0] + Bq[i + 1][0]) / 4, (A[i][1] + Bq[i][1] + A[i + 1][1] + Bq[i + 1][1]) / 4)
                if point_in_poly(cq_, plaza) or any(dist_poly(cq_, plp_) < phw_ - 0.5 for plp_, phw_ in DRAWN_LEGS):
                    continue                                            # 2026-10-07: no stacked road quads (plaza / earlier leg):
                corner_ = any(point_in_poly(q_, ring_out) for q_ in (A[i], Bq[i], A[i + 1], Bq[i + 1]))   # the z-fight triangles
                quad_facing(gj, (*A[i], zq(A[i])), (*Bq[i], zq(Bq[i])), (*Bq[i + 1], zq(Bq[i + 1])), (*A[i + 1], zq(A[i + 1])),
                            (0, 0, 1), 0 if corner_ else mi_)           # pavers start past the junction corners (straight edge)
            DRAWN_LEGS.append((lp, min(hws)))
            for sd in (1, -1):
                sw_side = lg.get("sidewalk_lr", [sww, sww])[0 if sd > 0 else 1]   # left / right of the leg direction
                e0, e1 = offset_var(lp, [h - 0.35 for h in hws], sd), offset_var(lp, [h - 0.2 for h in hws], sd)
                s0, s1 = offset_var(lp, hws, sd), offset_var(lp, [h + sw_side for h in hws], sd)
                st_ = []                                                         # per segment: drawn / road / other
                for i in range(len(lp) - 1):
                    st_.append("other")
                    if point_in_poly(lp[i], plaza) or point_in_poly(lp[i + 1], plaza):
                        st_[-1] = "plaza"
                        continue
                    em = ((e0[i][0] + e0[i + 1][0]) / 2, (e0[i][1] + e0[i + 1][1]) / 2)
                    if in_other_road(em, lg["name"], 0.3):                                  # edge line stops at side roads
                        st_[-1] = "road"
                        continue
                    quad_facing(gjm, (*e0[i], zq(e0[i]) + 0.012), (*e1[i], zq(e1[i]) + 0.012), (*e1[i + 1], zq(e1[i + 1]) + 0.012),
                                (*e0[i + 1], zq(e0[i + 1]) + 0.012), (0, 0, 1), 0)
                    if sw_side <= 0 or point_in_poly(s1[i], ring_out) or point_in_poly(s1[i + 1], ring_out):
                        st_[-1] = "plaza" if sw_side > 0 else "other"
                        continue
                    sm = ((s0[i][0] + s1[i + 1][0]) / 2, (s0[i][1] + s1[i + 1][1]) / 2)
                    if in_other_road(sm, lg["name"], 0.4) or in_other_road(s0[i], lg["name"], 0.1) or in_other_road(s0[i + 1], lg["name"], 0.1):
                        st_[-1] = "road"
                        continue
                    st_[-1] = "drawn"
                    zs0a, zs0b = zq(s0[i]), zq(s0[i + 1])
                    quad_facing(gjs, (*s0[i], zs0a + kh), (*s1[i], max(zs0a, zq(s1[i])) + kh), (*s1[i + 1], max(zs0b, zq(s1[i + 1])) + kh),
                                (*s0[i + 1], zs0b + kh), (0, 0, 1), 0)
                    mx, my = (lp[i][0] + lp[i + 1][0]) / 2, (lp[i][1] + lp[i + 1][1]) / 2
                    quad_facing(gjs, (*s0[i], zs0a), (*s0[i + 1], zs0b), (*s0[i + 1], zs0b + kh), (*s0[i], zs0a + kh),
                                (mx - (s0[i][0] + s0[i + 1][0]) / 2, my - (s0[i][1] + s0[i + 1][1]) / 2, 0), 1)
                    zo_a, zo_b = max(zs0a, zq(s1[i])), max(zs0b, zq(s1[i + 1]))     # outer face down to the terrain
                    quad_facing(gjs, (*s1[i], zq(s1[i]) - 0.25), (*s1[i + 1], zq(s1[i + 1]) - 0.25), (*s1[i + 1], zo_b + kh), (*s1[i], zo_a + kh),
                                ((s1[i][0] + s1[i + 1][0]) / 2 - mx, (s1[i][1] + s1[i + 1][1]) / 2 - my, 0), 1)
                    pass
                for i in range(len(st_) - 1):                                   # sidewalk ends at a side road -> corner fill later
                    a_s, b_s = st_[i], st_[i + 1]
                    plaza_end_ = J.get("round_corners") and (a_s, b_s) in (("drawn", "plaza"), ("plaza", "drawn"))
                    if (a_s, b_s) in (("drawn", "road"), ("road", "drawn")) or plaza_end_:
                        j_ = i + 1
                        tdir = (lp[j_ + 1][0] - lp[j_][0], lp[j_ + 1][1] - lp[j_][1]) if a_s == "drawn" else (lp[j_ - 1][0] - lp[j_][0], lp[j_ - 1][1] - lp[j_][1])
                        tl_ = math.hypot(*tdir) or 1.0
                        CORNER_ENDS.append({"leg": lg["name"], "inner": s0[j_], "outer": s1[j_], "t": (tdir[0] / tl_, tdir[1] / tl_),
                                            "reach": 40.0 if plaza_end_ else 13.0})
            lamp_m = lg.get("lamp_every_m", J["lamp_every_m"])
            acc = lamp_m / 2
            for i_, (a_, b_) in enumerate(zip(lp, lp[1:])):                                   # lamps both sides
                seg = math.dist(a_, b_)
                hw = hws[i_]
                while acc <= seg and not lg.get("no_lamps"):
                    q = (a_[0] + (b_[0] - a_[0]) * acc / seg, a_[1] + (b_[1] - a_[1]) * acc / seg)
                    ux, uy = (b_[0] - a_[0]) / seg, (b_[1] - a_[1]) / seg
                    for sd in (1, -1):
                        nx_, ny_ = -uy * sd, ux * sd
                        lq = (q[0] + nx_ * (hw + 0.7), q[1] + ny_ * (hw + 0.7))
                        if in_other_road(lq, lg["name"], 0.5) or under_building(lq):
                            continue
                        if point_in_poly(lq, ring_out) or not (bx0 < lq[0] < bx1 and by0 < lq[1] < by1):
                            continue
                        k += 1
                        o = create_instance(f"STREET_LAMP_BRAGA_{tag}_{lg['name']}_{k:02d}", lamp_mesh, COLL["STREET_FURNITURE"],
                                            (lq[0], lq[1], z_road(lq[1], lq[0]) + kh), yaw_from_direction(-nx_, -ny_),
                                            {"status": "PATTERN on the junction legs (PROVISIONAL)"})
                        REPORT["objects"][o.name] = {"collection": "STREET_FURNITURE", "triangles": lamp_geo["triangles"]}
                    acc += lamp_m
                acc -= seg
            if lg.get("street_trees_every_m"):                          # small street trees between the lamps (Braga)
                acc_t, kt_ = lg["street_trees_every_m"] / 2 + lamp_m / 2, 0
                rt_ = random.Random(zlib.crc32(lg["name"].encode()))
                for i_, (a_, b_) in enumerate(zip(lp, lp[1:])):
                    seg = math.dist(a_, b_)
                    while acc_t <= seg:
                        q = (a_[0] + (b_[0] - a_[0]) * acc_t / seg, a_[1] + (b_[1] - a_[1]) * acc_t / seg)
                        ux, uy = (b_[0] - a_[0]) / seg, (b_[1] - a_[1]) / seg
                        for sd in (1, -1):
                            tq = (q[0] - uy * sd * (hws[i_] + 1.0), q[1] + ux * sd * (hws[i_] + 1.0))
                            if in_other_road(tq, lg["name"], 0.8) or under_building(tq) or point_in_poly(tq, ring_out):
                                continue
                            kt_ += 1
                            empty(f"TREE_STREET_{lg['name']}_{kt_:03d}", "VEGETATION", loc=(tq[0], tq[1], z_road(tq[1], tq[0]) + kh),
                                  props={"preset": rt_.choice(("shade_round", "shade_round", "tall_slender")),
                                         "tree_height_m": round(rt_.uniform(*lg.get("street_tree_h", [4.5, 6.5])), 1),
                                         "status": "small street tree (user 2026-10-07: Braga banyak lampu + pohon kecil)"})
                        acc_t += lg["street_trees_every_m"]
                    acc_t -= seg
        # sidewalk ring round the plaza, open where a road leaves it
        n_ = len(plaza)
        pcx, pcy = sum(p[0] for p in plaza) / n_, sum(p[1] for p in plaza) / n_
        road_gap = max(ws, wn) / 2 + 1.0
        for i in range(n_):
            j = (i + 1) % n_
            mid = ((plaza[i][0] + plaza[j][0]) / 2, (plaza[i][1] + plaza[j][1]) / 2)
            if J.get("round_corners"):                                 # 2026-10-07: kerb along every piece (~2 m) of a plaza
                nk_ = max(1, int(math.dist(plaza[i], plaza[j]) / 2.0))  # edge that is not a road mouth
                lerp_ = lambda a3, b3, t3: (a3[0] + (b3[0] - a3[0]) * t3, a3[1] + (b3[1] - a3[1]) * t3)
                for k_ in range(nk_):
                    pa_, pb_ = lerp_(plaza[i], plaza[j], k_ / nk_), lerp_(plaza[i], plaza[j], (k_ + 1) / nk_)
                    oa_, ob_ = lerp_(ring_out[i], ring_out[j], k_ / nk_), lerp_(ring_out[i], ring_out[j], (k_ + 1) / nk_)
                    mk_ = lerp_(pa_, pb_, 0.5)
                    if in_other_road(mk_, "", 0.3) or dist_poly(mk_, cl_pts) < max(ws, wn) / 2 + 0.3:
                        continue
                    quad_facing(gjs, (*pa_, Z0 + kh + 0.003), (*oa_, Z0 + kh + 0.003), (*ob_, Z0 + kh + 0.003), (*pb_, Z0 + kh + 0.003), (0, 0, 1), 0)
                    quad_facing(gjs, (*pa_, Z0), (*pb_, Z0), (*pb_, Z0 + kh), (*pa_, Z0 + kh), (pcx - mk_[0], pcy - mk_[1], 0), 1)
                continue
            elif any(dist_poly(mid, lp) < lg["width_m"] / 2 + sww for lg, lp in jn["legs"]) or dist_poly(mid, cl_pts) < road_gap + sww:
                continue
            quad_facing(gjs, (*plaza[i], Z0 + kh + 0.003), (*ring_out[i], Z0 + kh + 0.003), (*ring_out[j], Z0 + kh + 0.003),
                        (*plaza[j], Z0 + kh + 0.003), (0, 0, 1), 0)
            quad_facing(gjs, (*plaza[i], Z0), (*plaza[j], Z0), (*plaza[j], Z0 + kh), (*plaza[i], Z0 + kh), (pcx - mid[0], pcy - mid[1], 0), 1)
        if J.get("plaza_lamps"):
            for k4 in range(4):
                a_ = math.radians(45 + 90 * k4)
                q = (mon[0] + (J["plaza_offset_m"] + 9.5) * math.cos(a_), mon[1] + (J["plaza_offset_m"] + 9.5) * math.sin(a_))
                o = create_instance(f"STREET_LAMP_BRAGA_{tag}_PLAZA_{k4}", lamp_mesh, COLL["STREET_FURNITURE"], (q[0], q[1], Z0),
                                    yaw_from_direction(-math.cos(a_), -math.sin(a_)), {"status": "PROVISIONAL"})
                REPORT["objects"][o.name] = {"collection": "STREET_FURNITURE", "triangles": lamp_geo["triangles"]}
        # (piecewise ROAD_JUNCTION_* / SIDEWALK_JUNCTION_* meshes retired 2026-10-07: see ROAD NETWORK)

        # island + tugu (+ lions, posts, high mast, police tent on the south island)
        g = new_geo()
        # island = convex hull of the inset loop points that really lie inside (a narrow loop tip makes the plain
        # inset self-intersect)
        lp_c = jn["loop"] + [jn["loop"][0]]
        good = sorted({q for q in facade_generator.inset_ring(jn["loop"], J["island_inset_m"])
                       if point_in_poly(q, jn["loop"]) and dist_poly(q, lp_c) >= 0.85 * J["island_inset_m"]})
        isl = []
        for seq in (good, good[::-1]):
            part = []
            for q in seq:
                while len(part) >= 2 and ((part[-1][0] - part[-2][0]) * (q[1] - part[-2][1]) -
                                          (part[-1][1] - part[-2][1]) * (q[0] - part[-2][0])) <= 0:
                    part.pop()
                part.append(q)
            isl += part[:-1]
        NET["isl"].append(list(isl))
        prism(g, isl, ZG, Z0 + kh, 1)
        add(g, [(x, y, Z0 + kh + 0.02) for x, y in (isl if signed_area(isl) > 0 else isl[::-1])], [tuple(range(len(isl)))], 2)
        tx, ty = mon
        zb = Z0 + kh + 0.02
        TSL = ["plaster_white_aged", "curb_painted", J.get("island_material", "ground_dirt_grass"), "crossing_paint_black",
               "metal_lamp_paint", "lamp_glass"]

        def tslot(nm_):
            if nm_ not in TSL:
                TSL.append(nm_)
            return TSL.index(nm_)
        lights = [[tx + 2.6 * math.cos(a_), ty + 2.6 * math.sin(a_), Z0 + 0.6] for a_ in (0.4, 2.0, 3.5, 5.1)]
        if J.get("tugu_style") == "clock":                       # round 2: clock tugu with leaping lions (sv2024_tugu_lembong_close)
            braga_props.tugu_clock(g, tslot, (tx, ty), zb, tuple(J["lions_axis"]), facade_generator.statue_geometry)
        else:
            tugu_geo(g, tx, ty, zb)
        if J.get("lions_axis") and J.get("tugu_style") != "clock":
            ax_, ay_ = J["lions_axis"]
            La = math.hypot(ax_, ay_)
            ax_, ay_ = ax_ / La, ay_ / La
            for sd in (1, -1):
                px_, py_ = tx + sd * ax_ * 2.6, ty + sd * ay_ * 2.6
                box(g, px_ - 0.55, px_ + 0.55, py_ - 0.55, py_ + 0.55, zb, zb + 1.1, 0)
                extend(g, facade_generator.statue_geometry(px_, py_, zb + 1.1, math.degrees(math.atan2(sd * ax_, sd * ay_)), 1.3), mat=0)
                for po in (-1, 1):                                   # white posts at the wing ends
                    qx, qy = tx + sd * ax_ * 4.0 - ay_ * po * 0.9, ty + sd * ay_ * 4.0 + ax_ * po * 0.9
                    box(g, qx - 0.2, qx + 0.2, qy - 0.2, qy + 0.2, zb, zb + 0.9, 0)
        if J.get("high_mast"):
            mx_, my_ = J["high_mast"]
            cylinder(g, mx_, my_, zb, zb + 14.0, 0.16, 10, 4, r_top=0.1)
            box(g, mx_ - 1.1, mx_ + 1.1, my_ - 0.06, my_ + 0.06, zb + 13.6, zb + 13.75, 4)
            for k3 in (-1, 0, 1):
                box(g, mx_ + k3 * 0.95 - 0.25, mx_ + k3 * 0.95 + 0.25, my_ - 0.25, my_ + 0.25, zb + 13.75, zb + 14.05, 4)
                box(g, mx_ + k3 * 0.95 - 0.22, mx_ + k3 * 0.95 + 0.22, my_ - 0.22, my_ + 0.22, zb + 13.7, zb + 13.75, 5)
            lights += [[mx_, my_, zb + 13.5]]
        place(f"TUGU_{tag}", g, "LANDMARKS", TSL, uv="mixed",
              props={"source": J["_source"] + "; tugu shape / height ESTIMATED (~9 m)", "status": "ESTIMATED",
                     "wall_rings": json.dumps([[[list(p) for p in isl], Z0 - 0.5, Z0 + 3.0]]),   # island only (bbox blocked the lanes)
                     "csp_lights": json.dumps(lights)})
        obstacles.append((f"TUGU_{tag}", (tx, ty)))
        if J.get("tent"):                                        # round 2: modelled 'SHELTER PATROLI' tent (user photo)
            g = new_geo()
            ex, ey = J["tent"]
            SSL = []

            def sslot(nm_):
                if nm_ not in SSL:
                    SSL.append(nm_)
                return SSL.index(nm_)
            braga_props.police_shelter(g, sslot, (ex, ey), Z0 + (kh + 0.02 if J.get("tent_on_sidewalk") else 0.0), tuple(J.get("tent_axis", (1.0, 0.0))), sslot("braga_shelter_text"))
            place(f"TENT_{tag}", g, "STREET_FURNITURE", SSL, uv="mixed",
                  props={"source": "user_shelter_patroli.png + sv2024_wing_lok.webp: blue 'Shelter Patroli' tent", "status": "MODELLED"})

    # T-junction corners: join the sidewalk ends of two different legs with a rounded kerb (user 2026-10-06: 'trotoar ga
    # nyambung, masih ada tanah')
    def line_x(p0, d0, p1, d1):
        den = d0[0] * d1[1] - d0[1] * d1[0]
        if abs(den) < 1e-6:
            return None
        t_ = ((p1[0] - p0[0]) * d1[1] - (p1[1] - p0[1]) * d1[0]) / den
        return (p0[0] + d0[0] * t_, p0[1] + d0[1] * t_), t_
    gc = new_geo()
    used_, n_corners = set(), 0
    for i, ea in enumerate(CORNER_ENDS):
        best = None
        for j, eb in enumerate(CORNER_ENDS):
            if j <= i or eb["leg"] == ea["leg"] or i in used_ or j in used_:
                continue
            d_ = math.dist(ea["inner"], eb["inner"])
            mid_ = ((ea["outer"][0] + eb["outer"][0]) / 2, (ea["outer"][1] + eb["outer"][1]) / 2)
            far_ = min(ea.get("reach", 13.0), eb.get("reach", 13.0)) > 13.0
            if far_:                                                    # plaza corners: the two kerbs must really turn into
                cx_ = line_x(ea["inner"], ea["t"], eb["inner"], eb["t"])  # each other (no pairing across the plaza)
                cx2_ = line_x(eb["inner"], eb["t"], ea["inner"], ea["t"])
                if not (cx_ and cx2_ and 0 < cx_[1] < 45 and 0 < cx2_[1] < 45):
                    continue
                c_ = cx_[0]                                             # the kerb curve may not run over a carriageway
                smp_ = [((1 - t_) ** 2 * ea["inner"][0] + 2 * (1 - t_) * t_ * c_[0] + t_ * t_ * eb["inner"][0],
                         (1 - t_) ** 2 * ea["inner"][1] + 2 * (1 - t_) * t_ * c_[1] + t_ * t_ * eb["inner"][1]) for t_ in (0.2, 0.35, 0.5, 0.65, 0.8)]
                if any(in_other_road(q_, "", -0.3) or dist_poly(q_, cl_pts) < max(ws, wn) / 2 - 0.3 for q_ in smp_):
                    continue
            if d_ < min(ea.get("reach", 13.0), eb.get("reach", 13.0)) and not in_other_road(mid_, "", -0.2) and not under_building(mid_):
                if best is None or d_ < best[0]:
                    best = (d_, j)
        if best is None:
            continue
        eb = CORNER_ENDS[best[1]]
        ci = line_x(ea["inner"], ea["t"], eb["inner"], eb["t"])
        co = line_x(ea["outer"], ea["t"], eb["outer"], eb["t"])
        mid_i = ((ea["inner"][0] + eb["inner"][0]) / 2, (ea["inner"][1] + eb["inner"][1]) / 2)
        mid_o = ((ea["outer"][0] + eb["outer"][0]) / 2, (ea["outer"][1] + eb["outer"][1]) / 2)
        ci = ci if ci and 0 < ci[1] < 15 else (mid_i, 0)               # parallel / diverging: straight joint
        co = co if co and 0 < co[1] < 18 else (mid_o, 0)
        used_ |= {i, best[1]}
        n_corners += 1
        N_ = 10
        bez = lambda p0, c, p2, t_: ((1 - t_) ** 2 * p0[0] + 2 * (1 - t_) * t_ * c[0] + t_ * t_ * p2[0],
                                     (1 - t_) ** 2 * p0[1] + 2 * (1 - t_) * t_ * c[1] + t_ * t_ * p2[1])
        IN = [bez(ea["inner"], ci[0], eb["inner"], k / N_) for k in range(N_ + 1)]
        OUT = [bez(ea["outer"], co[0], eb["outer"], k / N_) for k in range(N_ + 1)]
        for k in range(N_):
            zi0, zi1 = z_road(IN[k][1], IN[k][0]), z_road(IN[k + 1][1], IN[k + 1][0])
            zo0, zo1 = max(zi0, z_road(OUT[k][1], OUT[k][0])), max(zi1, z_road(OUT[k + 1][1], OUT[k + 1][0]))
            quad_facing(gc, (*IN[k], zi0 + kh), (*OUT[k], zo0 + kh), (*OUT[k + 1], zo1 + kh), (*IN[k + 1], zi1 + kh), (0, 0, 1), 0)
            mxk, myk = (OUT[k][0] + OUT[k + 1][0]) / 2, (OUT[k][1] + OUT[k + 1][1]) / 2
            quad_facing(gc, (*IN[k], zi0), (*IN[k + 1], zi1), (*IN[k + 1], zi1 + kh), (*IN[k], zi0 + kh),
                        ((IN[k][0] + IN[k + 1][0]) / 2 - mxk, (IN[k][1] + IN[k + 1][1]) / 2 - myk, 0), 1)
    def build_road_network(NET, plate_poly, rail_band):
        """One seamless road + sidewalk surface (2026-10-07). All carriageways (Braga slice, junction legs, plazas) are
        unioned, concave kerb corners rounded (morphological closing), tugu islands / the JPL 162 plate cut out; sidewalks
        = union of the sidewalk bands + plaza rings, rounded, minus the road. Triangulated on a 3 m grid (heights from
        z_road at every vertex, so the valley slopes stay), kerb faces along every road / sidewalk edge, edge lines 0.2 m
        inside the kerb. Pavers (braga_road_pavers) only on Jl. Braga, starting with a straight edge past the corners."""
        import shapely
        from shapely.geometry import Polygon, LineString
        from shapely.ops import unary_union
        RC = 3.0                                                        # kerb corner radius (closing)

        def poly_(pts):
            p_ = Polygon(pts)
            return p_ if p_.is_valid else p_.buffer(0)
        road = unary_union([poly_(r_) for r_ in NET["road"] if len(r_) >= 3])
        road = road.buffer(RC, quad_segs=8).buffer(-RC, quad_segs=8)
        cut_ = unary_union([poly_(q_) for q_ in NET["isl"]] + [poly_(plate_poly)])
        road = road.difference(cut_)
        sws_ = []
        for b_ in NET["sw"]:
            if isinstance(b_, tuple):                                   # ("buffer", ring, width): plaza ring
                sws_.append(poly_(b_[1]).buffer(b_[2], quad_segs=8))
            elif len(b_) >= 3:
                sws_.append(poly_(b_))
        sw = unary_union(sws_).buffer(1.5, quad_segs=8).buffer(-1.5, quad_segs=8)
        sw = sw.difference(road).difference(cut_).difference(poly_(rail_band))
        sw = sw.buffer(-0.02).buffer(0.02)                              # drop slivers
        pav = unary_union([LineString(l_).buffer(w_, cap_style="flat") for _k, l_, w_ in NET["pav"] if len(l_) >= 2])
        road_p, road_a = road.intersection(pav), road.difference(pav)
        kerb_strip = sw.intersection(road.buffer(0.2))
        sw_main = sw.difference(road.buffer(0.2))

        def tri_into(g_, geom, zf_, mat_, cell=3.0):
            if geom.is_empty:
                return
            x0_, y0_, x1_, y1_ = geom.bounds
            xs_ = [x0_ + k_ * cell for k_ in range(int((x1_ - x0_) / cell) + 1)]
            ys_ = [y0_ + k_ * cell for k_ in range(int((y1_ - y0_) / cell) + 1)]
            boxes_ = shapely.box([x_ for x_ in xs_ for _ in ys_], [y_ for _ in xs_ for y_ in ys_],
                                 [x_ + cell for x_ in xs_ for _ in ys_], [y_ + cell for _ in xs_ for y_ in ys_])
            shapely.prepare(geom)
            hit_ = shapely.intersects(boxes_, geom)
            for piece in shapely.intersection(boxes_[hit_], geom):
                for pp_ in getattr(piece, "geoms", [piece]):
                    if pp_.geom_type != "Polygon" or pp_.area < 1e-4:
                        continue
                    for t_ in shapely.constrained_delaunay_triangles(pp_).geoms:
                        c_ = list(t_.exterior.coords)[:3]
                        if (c_[1][0] - c_[0][0]) * (c_[2][1] - c_[0][1]) - (c_[1][1] - c_[0][1]) * (c_[2][0] - c_[0][0]) < 0:
                            c_ = c_[::-1]
                        add(g_, [(x_, y_, zf_(x_, y_)) for x_, y_ in c_], [(0, 1, 2)], mat_)

        def edges_of(geom):
            for pg_ in getattr(geom, "geoms", [geom]):
                if pg_.geom_type != "Polygon":
                    continue
                for ring_ in [pg_.exterior] + list(pg_.interiors):
                    cs_ = list(ring_.coords)
                    for (ax_, ay_), (bx_, by_) in zip(cs_, cs_[1:]):
                        n_ = max(1, int(math.dist((ax_, ay_), (bx_, by_)) / 1.0))
                        for k_ in range(n_):
                            yield ((ax_ + (bx_ - ax_) * k_ / n_, ay_ + (by_ - ay_) * k_ / n_),
                                   (ax_ + (bx_ - ax_) * (k_ + 1) / n_, ay_ + (by_ - ay_) * (k_ + 1) / n_))

        def zr_(x_, y_):
            return z_road(y_, x_)
        g_r = new_geo()
        tri_into(g_r, road_a, zr_, 0)
        tri_into(g_r, road_p, zr_, 1)
        g_s = new_geo()
        tri_into(g_s, sw_main, lambda x_, y_: z_road(y_, x_) + kh, 0)
        tri_into(g_s, kerb_strip, lambda x_, y_: z_road(y_, x_) + kh + 0.002, 1)
        sw_near = sw.buffer(0.05)
        rd_buf = road.buffer(0.05)
        for gg_ in (sw, road, sw_near, rd_buf):
            shapely.prepare(gg_)
        n_k = 0
        for a_, b_ in edges_of(road):                                   # kerb faces (road side)
            m_ = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
            l_ = math.hypot(dx_, dy_) or 1e-9
            nx_, ny_ = -dy_ / l_, dx_ / l_
            p1_ = shapely.Point(m_[0] + nx_ * 0.1, m_[1] + ny_ * 0.1)
            out_ = p1_ if not road.contains(p1_) else shapely.Point(m_[0] - nx_ * 0.1, m_[1] - ny_ * 0.1)
            if not sw_near.contains(out_):
                continue
            to_road = (m_[0] - out_.x, m_[1] - out_.y, 0)
            za_, zb_ = z_road(a_[1], a_[0]), z_road(b_[1], b_[0])
            quad_facing(g_s, (*a_, za_ - 0.02), (*b_, zb_ - 0.02), (*b_, zb_ + kh), (*a_, za_ + kh), to_road, 1)
            n_k += 1
        for a_, b_ in edges_of(sw):                                     # outer sidewalk edge down to the ground
            m_ = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
            if rd_buf.contains(shapely.Point(m_)):
                continue
            dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
            l_ = math.hypot(dx_, dy_) or 1e-9
            nx_, ny_ = -dy_ / l_, dx_ / l_
            if sw.contains(shapely.Point(m_[0] + nx_ * 0.1, m_[1] + ny_ * 0.1)):
                nx_, ny_ = -nx_, -ny_
            za_, zb_ = z_road(a_[1], a_[0]), z_road(b_[1], b_[0])
            quad_facing(g_s, (*a_, za_ - 0.3), (*b_, zb_ - 0.3), (*b_, zb_ + kh), (*a_, za_ + kh), (nx_, ny_, 0), 0)
        # edge lines 0.2-0.35 m inside every kerb, not on the Braga slice (own markings), stopped at dead-end caps
        el_ = road.buffer(-0.2).difference(road.buffer(-0.35))
        el_ = el_.difference(LineString(cl_pts).buffer(max(ws, wn) / 2 + 1.0))
        el_ = el_.difference(unary_union([shapely.Point(q_).buffer(r_) for q_, r_ in NET["caps"]]))
        g_m = new_geo()
        tri_into(g_m, el_, lambda x_, y_: z_road(y_, x_) + 0.012, 0, cell=6.0)
        place("ROAD_NETWORK", g_r, "ROAD", ["ROAD_PLACEHOLDER", "braga_road_pavers"],
              props={"status": "seamless road network (shapely union, rounded kerbs) 2026-10-07"})
        place("ROAD_NETWORK_MARKINGS", g_m, "ROAD", ["MARKING_PLACEHOLDER"], props={"status": "edge lines along the kerbs"})
        place("SIDEWALK_JUNCTION_NET", g_s, "SIDEWALK", ["SIDEWALK_PLACEHOLDER", "KERB_PLACEHOLDER"],
              props={"status": "seamless sidewalk network (rounded corners) 2026-10-07"})
        sidewalk_geo["SIDEWALK_JUNCTION_NET"] = g_s
        junction_roads.append("ROAD_NETWORK")
        REPORT["checks"].append({"check": "road network", "road_m2": round(road.area), "sidewalk_m2": round(sw.area),
                                 "pavers_m2": round(road_p.area), "kerb_faces": n_k, "road_tris": len(g_r["faces"]),
                                 "sidewalk_tris": len(g_s["faces"]), "result": "OK"})

    build_road_network(NET, plate_poly, RAIL_BAND)
    REPORT["checks"].append({"check": "sidewalk corners filled", "count": n_corners, "ends": len(CORNER_ENDS), "result": "OK",
                             "far_ends": [[e["leg"], [round(v, 1) for v in e["inner"]], [round(v, 2) for v in e["t"]]] for e in CORNER_ENDS
                                          if e.get("reach", 13) > 13]})

    # background towers south of the Lembong junction (seen down Braga from the crossing)
    for tw in DET_EARLY.get("towers", []):
        ring = facade_generator.rect_ring(tw["center"], tw["size"], (1.0, 0.0))
        facade_building(tw["name"], ring, tw["height"], tw["kind"], tw["wall"], "BUILDINGS_HIGH",
                        {"osm_way": "tower", "height_m": tw["height"], "height_status": "ESTIMATED", "source": tw["source"]}, 17)
        sg = tw.get("sign")
        if sg:
            g = new_geo()
            (nx_, ny_), right, up = (0.0, 1.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
            cx_, cy_ = tw["center"][0], tw["center"][1] + tw["size"][1] / 2 + 0.25
            photo_quad(g, (cx_, cy_, ZG + tw["height"] - sg["from_top"]), right, up, sg["w"], sg["h"], 0)
            place(tw["name"] + "_SIGN", g, "SIGNS", [sg["material"]], uv="mixed", props={"source": tw["source"], "status": "PROVISIONAL"})

    # ---- UTILITY (R6): rusty poles + the messy Braga overhead tangle (user 2026-10-03). Hand-placed poles / spans
    # near the crossing (R4) + an automatic network along Braga and the junction legs. Deterministic (seeded). ----
    pass  # random imported at module level
    UT = P("r4", "UTILITY_NETWORK")
    rnd = random.Random(UT["seed"])
    upoles = P("street_furniture", "UTILITY_POLES")
    uph = P("street_furniture", "UTILITY_POLE_HEIGHT")
    spans = P("r4", "CABLE_SPANS")
    pole_meshes = {}

    def pole_mesh_for(kind):
        if kind not in pole_meshes:
            pg, pslots = xing.utility_pole_variant(kind, uph)
            pole_meshes[kind] = create_shared_mesh(f"UTILITY_POLE_{kind.upper()}_MESH", pg, [mat(m) for m in pslots])
            box_uv(pole_meshes[kind])
        return pole_meshes[kind]

    poles = []                                               # {xy, yaw, kind, line, top}

    def add_pole(xy, yaw, kind, line, gz=None):
        i = len(poles) + 1
        gz = z_road(xy[1], xy[0]) - 0.2 if gz is None else gz
        place(f"UTILITY_POLE_{i:02d}", None, "UTILITY", [], loc=(xy[0], xy[1], gz), rot_z=yaw, mesh=pole_mesh_for(kind),
              props={"status": "PROVISIONAL position; rusty pole (user photos)", "pole_kind": kind})
        obstacles.append((f"UTILITY_POLE_{i:02d}", tuple(xy)))
        poles.append({"xy": tuple(xy), "yaw": yaw, "kind": kind, "line": line,
                      "top": gz + uph - (1.2 if kind == "telecom" else 0.0)})
        return len(poles) - 1

    def anchor(ref_):
        return tuple(upoles[ref_ - 1]) if isinstance(ref_, int) else tuple(ref_[:2])
    pole_yaw = {}
    for sp in spans:                                         # cross-arms perpendicular to the first span of each pole
        a_, b_ = anchor(sp["from"]), anchor(sp["to"])
        for ref_, other in ((sp["from"], b_), (sp["to"], a_)):
            if isinstance(ref_, int) and ref_ not in pole_yaw:
                q = anchor(ref_)
                pole_yaw[ref_] = math.atan2(other[1] - q[1], other[0] - q[0])
    for i, (ux, uy) in enumerate(upoles, 1):
        add_pole((ux, uy), pole_yaw.get(i, 0.0), "transformer" if i == 1 else "steel", "xing")

    pts_obst = [o_[1] for o_ in obstacles if len(o_) == 2 and o_[1] is not None]
    kinds, weights = zip(*UT["kind_weights"].items())

    def free(q):
        # never on a carriageway: a pole of one leg used to land in the road of a crossing leg (user 2026-10-06:
        # 'tiang listrik tengah jalan' under the Viaduk)
        if in_other_road(q, "", 0.6) or dist_poly(q, cl_pts) < max(ws, wn) / 2 + 0.6:
            return False
        return (all(math.dist(q, p) > UT["clear_m"] for p in pts_obst) and all(math.dist(q, p["xy"]) > 10 for p in poles)
                and track1.distance(q) > UT["rail_clear_m"] and track2.distance(q) > UT["rail_clear_m"]
                and bx0 + 3 < q[0] < bx1 - 3 and by0 + 3 < q[1] < by1 - 3)

    def pole_line(samples, name):
        """samples: [(point, along-unit-vector)] at the wanted pole spots."""
        for q, (ux, uy) in samples:
            for dj in (0.0, 3.0, -3.0, 6.0, -6.0):              # slide along the kerb past lamps / trees
                q2 = (q[0] + ux * dj, q[1] + uy * dj)
                if free(q2):
                    add_pole(q2, math.atan2(uy, ux), rnd.choices(kinds, weights)[0], name)
                    break
    sp_m = UT["spacing_m"]
    for side in (1, -1):
        s = rnd.uniform(2.0, sp_m)
        smp = []
        while s < cl.length - 2:
            q = cl.offset_point(s, side * (base_width(s) / 2 + UT["kerb_offset_m"]))
            tt = cl.tangent(s)
            smp.append((q, tt))
            s += sp_m + rnd.uniform(-4.0, 4.0)
        pole_line(smp, f"BRAGA_{'W' if side > 0 else 'E'}")
    for jn in JUNCTIONS:
        for lg, lp in jn["legs"]:
            lp = densify(lp, 2.0)
            for sd in (1, -1):
                off = offset_line(lp, sd * (lg["width_m"] / 2 + UT["kerb_offset_m"]))
                smp, acc = [], rnd.uniform(14.0, 20.0)
                L = 0.0
                for i in range(len(lp) - 1):
                    seg = math.dist(lp[i], lp[i + 1])
                    if L + seg >= acc:
                        u = ((lp[i + 1][0] - lp[i][0]) / seg, (lp[i + 1][1] - lp[i][1]) / seg)
                        if not point_in_poly(off[i], jn["plaza"]):
                            smp.append((off[i], u))
                        acc += sp_m + rnd.uniform(-4.0, 4.0)
                    L += seg
                pole_line(smp, f"{jn['cfg']['name']}_{lg['name']}_{sd}")

    # wires
    wires = []
    slots_w = ["cable_black"] * 6 + ["cable_grey"] * 3 + ["cable_old"] * 2

    def attach(p, side_off=0.0, low=0.0):
        c, s_ = math.cos(p["yaw"]), math.sin(p["yaw"])
        return (p["xy"][0] - s_ * side_off, p["xy"][1] + c * side_off, p["top"] - low)

    def bundle(pa, pb, n, sag_lo, sag_hi, low_lo=0.25, low_hi=2.6):
        L = math.dist(pa["xy"], pb["xy"])
        for _ in range(n):
            so = rnd.uniform(-0.55, 0.55)
            lo = rnd.uniform(low_lo, low_hi)
            a_ = attach(pa, so, lo)
            b_ = attach(pb, so + rnd.uniform(-0.2, 0.2), lo + rnd.uniform(-0.35, 0.35))
            sag = rnd.uniform(sag_lo, sag_hi) * max(0.4, L / 30.0)
            wob = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25))
            r = rnd.choice((0.006, 0.008, 0.01, 0.012, 0.016, 0.022))
            wires.append({"pts": xing.catenary(a_, b_, sag, 10, wob), "r": r, "slot": rnd.choice(slots_w)})
    # hand spans (R4) keep their counts, plus some extra strands
    idx_of = {i: i - 1 for i in range(1, len(upoles) + 1)}
    for sp in spans:
        pa = poles[idx_of[sp["from"]]] if isinstance(sp["from"], int) else {"xy": tuple(sp["from"][:2]), "yaw": 0.0, "top": ZG + sp["from"][2]}
        pb = poles[idx_of[sp["to"]]] if isinstance(sp["to"], int) else {"xy": tuple(sp["to"][:2]), "yaw": 0.0, "top": ZG + sp["to"][2]}
        bundle(pa, pb, sp["wires"] + rnd.randint(3, 7), sp["sag"] * 0.8, sp["sag"] * 1.6, 0.2, 2.2 if sp.get("low") else 1.4)
    by_line = {}
    for p in poles:
        by_line.setdefault(p["line"], []).append(p)
    for line, ps in by_line.items():
        if line == "xing":
            continue
        ps = sorted(ps, key=lambda p: (p["xy"][1], p["xy"][0])) if line.startswith("BRAGA") else ps
        for pa, pb in zip(ps, ps[1:]):
            if math.dist(pa["xy"], pb["xy"]) < UT["max_span_m"]:
                bundle(pa, pb, rnd.randint(*UT["bundle_wires"]), 0.35, 1.5)
    west = [p for p in poles if p["line"] == "BRAGA_W"]
    east = [p for p in poles if p["line"] == "BRAGA_E"]
    for pw in west:                                          # cross-street spans
        pe = min(east, key=lambda p: math.dist(p["xy"], pw["xy"]), default=None)
        if pe and abs(pe["xy"][1] - pw["xy"][1]) < 14 and rnd.random() < UT["cross_prob"]:
            bundle(pw, pe, rnd.randint(2, 7), 0.4, 1.1, 0.1, 1.2)
    fps = [o_[2] for o_ in obstacles if len(o_) == 3 and o_[2]]
    for p in poles:                                          # service drops to the facades, coils, loose ends
        best = []
        for fp in fps:
            for i in range(len(fp)):
                a_, b_ = fp[i], fp[(i + 1) % len(fp)]
                dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
                L2 = dx_ * dx_ + dy_ * dy_ or 1e-9
                t_ = max(0.0, min(1.0, ((p["xy"][0] - a_[0]) * dx_ + (p["xy"][1] - a_[1]) * dy_) / L2))
                q = (a_[0] + t_ * dx_, a_[1] + t_ * dy_)
                d_ = math.dist(q, p["xy"])
                if 2.0 < d_ < UT["drop_max_m"]:
                    best.append((d_, q, (dx_, dy_)))
        best.sort()
        for d_, q, (dx_, dy_) in best[:rnd.randint(*UT["drops_per_pole"])]:
            L = math.hypot(dx_, dy_)
            q2 = (q[0] + dx_ / L * rnd.uniform(-2.5, 2.5), q[1] + dy_ / L * rnd.uniform(-2.5, 2.5))
            a_ = attach(p, rnd.uniform(-0.3, 0.3), rnd.uniform(0.8, 3.0))
            wires.append({"pts": xing.catenary(a_, (q2[0], q2[1], Z0 + rnd.uniform(3.4, 6.8)), rnd.uniform(0.15, 0.6), 8),
                          "r": rnd.choice((0.005, 0.007, 0.009)), "slot": rnd.choice(slots_w)})
        if rnd.random() < UT["coil_prob"]:                   # spare-cable coil hanging on the pole
            c, s_ = math.cos(p["yaw"]), math.sin(p["yaw"])
            zc = p["top"] - rnd.uniform(2.6, 4.2)
            rr = rnd.uniform(0.28, 0.45)
            for k in range(3):
                ring = [(p["xy"][0] - s_ * 0.2 + c * rr * math.cos(2 * math.pi * j / 14) + 0.015 * k,
                         p["xy"][1] + c * 0.2 + s_ * rr * math.cos(2 * math.pi * j / 14),
                         zc + rr * math.sin(2 * math.pi * j / 14) + 0.012 * k) for j in range(15)]
                wires.append({"pts": ring, "r": 0.01, "slot": "cable_black"})
        if rnd.random() < UT["loose_prob"]:                  # loose end dangling down the pole
            a_ = attach(p, 0.15, rnd.uniform(0.6, 1.8))
            e_ = (a_[0] + rnd.uniform(-0.4, 0.4), a_[1] + rnd.uniform(-0.4, 0.4), ZG + rnd.uniform(2.6, 4.0))
            wires.append({"pts": [a_, ((a_[0] + e_[0]) / 2 + 0.2, (a_[1] + e_[1]) / 2, (a_[2] + e_[2]) / 2 + 0.3), e_],
                          "r": 0.009, "slot": "cable_black"})
    cg, cslots = xing.cable_bundle_geo(wires)
    place("UTILITY_CABLES", cg, "UTILITY", cslots, props={"status": "PROCEDURAL tangle (seeded), PROVISIONAL routing",
                                                         "poles": len(poles), "wires": len(wires)})
    REPORT["utility"] = {"poles": len(poles), "wires": len(wires),
                         "kinds": {k: sum(1 for p in poles if p["kind"] == k) for k in kinds + ("steel", "transformer")}}

    # ---- R6 DETAILS (data/braga_crossing/details.json, from the user's Street View screenshots) ----
    DET = DET_EARLY

    def facing_frame(n):
        """Unit facing (x, y) -> (right, up) vectors for a viewer looking at the face."""
        L = math.hypot(n[0], n[1])
        nx, ny = n[0] / L, n[1] / L
        return (nx, ny), (-ny, nx, 0.0), (0.0, 0.0, 1.0)

    def board(g, M, cx, cy, n, w, h, z0, mat_front, depth=0.06, frame=0.05, box_h=None):
        (nx, ny), right, up = facing_frame(n)
        zc = z0 + h / 2
        ang = math.atan2(ny, nx) - math.pi / 2               # local +Y -> facing
        c, s_ = math.cos(ang), math.sin(ang)
        rz = lambda q: (cx + q[0] * c - q[1] * s_, cy + q[0] * s_ + q[1] * c, q[2])
        box(g, -w / 2 - frame, w / 2 + frame, -depth, 0.0, z0 - frame, z0 + (box_h or h) + frame, M["frame"], xf=rz)   # box_h: shaped tops
        photo_quad(g, (cx + nx * 0.006, cy + ny * 0.006, zc), right, up, w, h, M[mat_front])

    def edge_for(ring, facing):
        ring = ring if signed_area(ring) > 0 else ring[::-1]
        best = None
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            if L < 2.0:
                continue
            n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)          # outward for CCW
            score = n[0] * facing[0] + n[1] * facing[1]
            if best is None or score > best[0] + 0.05 or (abs(score - best[0]) <= 0.05 and L > best[3]):
                best = (score, a, b, L, n)
        return best

    # building panels (photo facades / logos / sign boxes)
    for bp in DET["building_panels"]:
        ring = [nodes[n] for n in ways[bp["building"]]["nodes"][:-1]]
        score, a, b, L, n = edge_for(ring, bp["facing"])
        mid = tuple(bp["center_xy"]) if bp.get("center_xy") else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        w = bp.get("width") or L * bp.get("width_frac", 1.0)
        w = min(w, L)
        off = bp.get("offset_out", 0.05)
        cx, cy = mid[0] + n[0] * off, mid[1] + n[1] * off
        z0, z1 = Z0 + bp["z"][0], Z0 + bp["z"][1]
        slots = [bp["material"], "crossing_paint_black", "plaster_white_aged", "shutter_metal",
                 (bp.get("ground_floor") or {}).get("canopy_material", "concrete")]
        M = {"frame": 1, bp["material"]: 0}
        g = new_geo()
        if bp.get("box_depth"):
            board(g, M, cx, cy, n, w, z1 - z0, z0, bp["material"], depth=bp["box_depth"], frame=0.04)
        else:
            _, right, up = facing_frame(n)
            photo_quad(g, (cx, cy, (z0 + z1) / 2), right, up, w, z1 - z0, 0)
        gf = bp.get("ground_floor")
        if gf:
            d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            ang = math.atan2(d[1], d[0])
            c, s_ = math.cos(ang), math.sin(ang)
            to_w = lambda q: (a[0] + q[0] * c - q[1] * s_, a[1] + q[0] * s_ + q[1] * c, q[2])   # x along edge, y = -outward
            box(g, 0.0, L, -gf["canopy_depth"] - 0.15, 0.0, Z0 + gf["canopy_z"][0], Z0 + gf["canopy_z"][1], 4, xf=to_w)
            k = 0
            u = 0.0
            while u < L - 0.5:
                u1 = min(L, u + gf["pillar_every_m"])
                box(g, u, u + 0.35, -0.18, 0.0, ZG, Z0 + gf["canopy_z"][0], 2, xf=to_w)                     # pillar
                box(g, u + 0.35, u1, -0.05, 0.0, Z0 + gf["shutter_z"][0], Z0 + gf["shutter_z"][1], 3, xf=to_w)  # shutter
                u = u1
                k += 1
        place(bp["name"], g, "LANDMARKS" if "MANDIRI" in bp["name"] else "BUILDINGS_HIGH", slots, uv="mixed",
              props={"source": bp["source"], "status": "PROVISIONAL position (photo)", "ac_wall_box": bool(bp.get("box_depth"))})

    # freestanding boards (videotron, billboards, PERHATIAN)
    def dsda_sign(fb):
        """Dinas Sumber Daya Air Jawa Barat sign (sv2024_kertamukti_*, user 2026-10-06: model it, no photo panel): stone
        plinth, white wall with a segmental arched top and grey coping, West Java emblem, raised letters, shrub bed."""
        cx, cy = fb["xy"]
        (nx, ny), right, up = facing_frame(fb["facing"])
        g = new_geo()
        SL = ["plaster_white_aged", "stone_batukali", "concrete_stained", "gold", "lettering_dark", "braga_jabar_emblem", "soil_mulch"]
        W_, side_h, top_h, th = fb["width"], 2.2, 3.3, 0.35
        zb_ = Z0 + 0.05

        def P_(x, d, z):                                                  # x along the sign, d toward the viewer
            return (cx + right[0] * x + nx * d, cy + right[1] * x + ny * d, zb_ + z)
        pl_ = [(P_(a, b, 0)[0], P_(a, b, 0)[1]) for a, b in ((-W_ / 2 - 0.2, -0.45), (W_ / 2 + 0.2, -0.45), (W_ / 2 + 0.2, 0.25),
                                                            (-W_ / 2 - 0.2, 0.25))]
        prism(g, pl_ if signed_area(pl_) > 0 else pl_[::-1], zb_ - 0.3, zb_ + 0.5, 1)     # stone plinth
        n_a = 24
        prof = [(-W_ / 2, 0.5)] + [(-W_ / 2 + W_ * k / n_a, side_h + (top_h - side_h) * math.sqrt(max(0.0, 1 - ((-W_ / 2 + W_ * k / n_a) / (W_ / 2)) ** 2)))
                                   for k in range(n_a + 1)] + [(W_ / 2, 0.5)]
        for dd, sgn in ((0.0, 1), (-th, -1)):                            # front / back faces (n-gons)
            vs_ = [P_(x, dd, z) for x, z in prof]
            add(g, vs_[::-1] if sgn > 0 else vs_, [tuple(range(len(vs_)))], 0)      # profile runs clockwise seen from the front
        for (x0, z0), (x1, z1) in zip(prof, prof[1:] + prof[:1]):         # edges + coping band on the arch
            quad_facing(g, P_(x0, 0.0, z0), P_(x1, 0.0, z1), P_(x1, -th, z1), P_(x0, -th, z0), (0, 0, 1) if z0 > 0.6 else (0, 0, -1), 0)
        for (x0, z0), (x1, z1) in zip(prof[1:-2], prof[2:-1]):
            quad_facing(g, P_(x0, 0.06, z0 + 0.02), P_(x1, 0.06, z1 + 0.02), P_(x1, -th - 0.06, z1 + 0.02), P_(x0, -th - 0.06, z0 + 0.02), (0, 0, 1), 2)
            quad_facing(g, P_(x0, 0.06, z0 - 0.1), P_(x1, 0.06, z1 - 0.1), P_(x1, 0.06, z1 + 0.02), P_(x0, 0.06, z0 + 0.02), (nx, ny, 0), 2)
        photo_quad(g, P_(0.0, 0.012, 2.62), right, (0, 0, 1), 0.86, 0.91, 5)          # emblem
        for txt, size, z_, slot in (("PEMERINTAH PROVINSI JAWA BARAT", 0.2, 1.98, 4), ("DINAS SUMBER DAYA AIR", 0.44, 1.32, 3),
                                    ("Jl. Braga No. 137  Bandung", 0.15, 0.92, 4)):
            tv_, tf_ = txt3d(txt, size, 0.03, "C:/Windows/Fonts/georgiab.ttf")
            if tv_:
                add(g, [P_(v[0], 0.03 + v[2], z_ + v[1]) for v in tv_], tf_, slot)
        box_ = [(P_(a, b, 0)[0], P_(a, b, 0)[1]) for a, b in ((-W_ / 2, 0.3), (W_ / 2, 0.3), (W_ / 2, 1.1), (-W_ / 2, 1.1))]
        prism(g, box_ if signed_area(box_) > 0 else box_[::-1], zb_ - 0.1, zb_ + 0.25, 1)          # planter in front
        for k in range(9):
            q_ = P_(-W_ / 2 + 0.45 + k * (W_ - 0.9) / 8, 0.7, 0.25)
            ROW_SHRUBS.append((q_, 0.38 + 0.08 * (k % 3)))
        place(fb["name"], g, "SIGNS", SL, uv="mixed", props={"source": fb["source"], "status": "MODELLED (round 3), sizes ESTIMATED",
                                                             "ac_wall_box": True})
        obstacles.append((fb["name"], (cx, cy)))

    for fb in DET["freestanding_boards"]:
        if fb.get("modelled") == "dsda":
            dsda_sign(fb)
            continue
        cx, cy = fb["xy"]
        (nx, ny), right, up = facing_frame(fb["facing"])
        g = new_geo()
        M = {"frame": 1, fb["material"]: 0}
        z0 = Z0 + fb["z_bottom"]
        board(g, M, cx, cy, fb["facing"], fb["width"], fb["height"], z0, fb["material"],
              depth=fb.get("box_depth", 0.12), frame=fb.get("frame", 0.05), box_h=fb.get("box_height"))
        if fb.get("double_sided"):                      # blade sign: picture on the back as well
            d_ = fb.get("box_depth", 0.12)
            board(g, M, cx - nx * d_, cy - ny * d_, (-fb["facing"][0], -fb["facing"][1]), fb["width"], fb["height"], z0,
                  fb["material"], depth=0.0, frame=0.0)
        top = Z0 + fb.get("post_height", fb["z_bottom"] + fb["height"])
        for k in range(fb.get("posts", 0)):
            off = 0.0 if fb["posts"] == 1 else (k - (fb["posts"] - 1) / 2) * fb["width"] * 0.6
            px, py = cx + right[0] * off - nx * 0.15, cy + right[1] * off - ny * 0.15
            cylinder(g, px, py, ZG, top, 0.07 if fb["posts"] > 1 else 0.11, 10, 2)
        place(fb["name"], g, "SIGNS", [fb["material"], fb.get("frame_material", "crossing_paint_black"), "utility_pole_rust"], uv="mixed",
              props={"source": fb["source"], "status": "PROVISIONAL position (photo)",
                     "night_emissive": bool(fb.get("night_emissive")), "ac_wall_box": fb.get("posts", 0) > 0})
        obstacles.append((fb["name"], (cx, cy)))

    # fences: white pillars + low wall + iron bars + hedge, along the sidewalk back edge
    fs = DET["fence_style"]
    for fe in DET["fences"]:
        side = 1 if fe["side"] == "west" else -1
        lat = lambda s, side=side, o=fe["offset_from_sidewalk_m"]: side * (base_width(s) / 2 + sw_width(s, side) + o)
        sa = bisect(lambda s: cl.at(s)[1] - fe["y"][0], 0, cl.length)
        sb = bisect(lambda s: cl.at(s)[1] - fe["y"][1], 0, cl.length)
        g = new_geo()
        s = sa
        pillar_w, pillar_h = fs["pillar"]
        while s < sb - 0.5:
            s1 = min(sb, s + fs["pillar_every_m"])
            ym = cl.at((s + s1) / 2)[1]
            gap = any(g0 <= ym <= g1 for g0, g1 in fe["gaps_y"])
            p0 = cl.offset_point(s, lat(s))
            p1 = cl.offset_point(s1, lat(s1))
            d = (p1[0] - p0[0], p1[1] - p0[1])
            L = math.hypot(*d)
            ang = math.atan2(d[1], d[0])
            c, s_ = math.cos(ang), math.sin(ang)
            to_w = lambda q, p0=p0, c=c, s_=s_: (p0[0] + q[0] * c - q[1] * s_, p0[1] + q[0] * s_ + q[1] * c, q[2])
            box(g, -pillar_w / 2, pillar_w / 2, -pillar_w / 2, pillar_w / 2, ZG, Z0 + kh + pillar_h, 0, xf=to_w)
            box(g, -pillar_w / 2 - 0.05, pillar_w / 2 + 0.05, -pillar_w / 2 - 0.05, pillar_w / 2 + 0.05,
                Z0 + kh + pillar_h, Z0 + kh + pillar_h + 0.1, 0, xf=to_w)                                      # cap
            if not gap:
                box(g, pillar_w / 2, L - pillar_w / 2, -0.1, 0.1, ZG, Z0 + kh + fs["wall_h"], 0, xf=to_w)      # low wall
                z_a, z_b = Z0 + kh + fs["wall_h"], Z0 + kh + fs["bars_top"]
                q = [to_w((pillar_w / 2, 0, z_a)), to_w((L - pillar_w / 2, 0, z_a)), to_w((L - pillar_w / 2, 0, z_b)),
                     to_w((pillar_w / 2, 0, z_b))]
                add(g, q, [(0, 1, 2, 3)], 1)
                g["uvs"][-4:] = [(0.0, 0.0), (L - pillar_w, 0.0), (L - pillar_w, 1.0), (0.0, 1.0)]
                hw_, hh = fs["hedge"]
                box(g, pillar_w / 2, L - pillar_w / 2, side * 0.0 + 0.15, 0.15 + hw_, ZG, Z0 + kh + hh, 3,
                    xf=lambda q, f=to_w, side=side: f((q[0], q[1] if side > 0 else -q[1], q[2])))             # hedge core
                box(g, pillar_w / 2, L - pillar_w / 2, 0.12, 0.18 + hw_, Z0 + kh + 0.2, Z0 + kh + hh + 0.08, 2,
                    xf=lambda q, f=to_w, side=side: f((q[0], q[1] if side > 0 else -q[1], q[2])))             # leaves shell
            s = s1
        place(fe["name"], g, "STREET_FURNITURE",
              [fs["materials"]["pillar"], fs["materials"]["bars"], fs["materials"]["hedge"], fs["materials"]["hedge_core"]],
              uv="mixed", props={"source": fe["source"], "status": "PATTERN along the sidewalk back edge (PROVISIONAL)",
                                "ac_wall_box": True})

    # clipped hedges on a low planter kerb
    for hd in DET.get("hedges", []):
        g = new_geo()
        for (xa, ya), (xb, yb) in hd["segments"]:
            L = math.hypot(xb - xa, yb - ya)
            c, s_ = (xb - xa) / L, (yb - ya) / L
            to_w = lambda q, xa=xa, ya=ya, c=c, s_=s_: (xa + q[0] * c - q[1] * s_, ya + q[0] * s_ + q[1] * c, q[2])
            box(g, 0.0, L, -hd["d"] / 2 - 0.08, hd["d"] / 2 + 0.08, ZG, Z0 + kh + hd["kerb"], 0, xf=to_w)
            box(g, 0.05, L - 0.05, -hd["d"] / 2 + 0.08, hd["d"] / 2 - 0.08, Z0 + kh + hd["kerb"], Z0 + kh + hd["h"] - 0.1, 2, xf=to_w)
            box(g, 0.0, L, -hd["d"] / 2, hd["d"] / 2, Z0 + kh + hd["kerb"] + 0.1, Z0 + kh + hd["h"], 1, xf=to_w)
        place(hd["name"], g, "STREET_FURNITURE", ["concrete", "hedge_leaves", "hedge_core"],
              props={"source": hd["source"], "status": "PROVISIONAL", "ac_wall_box": True})

    # flagpoles with a (static, folded) red-white flag
    for fl in DET.get("flags", []):
        g = new_geo()
        x0, y0 = fl["xy"]
        top = ZG + fl["pole_h"]
        cylinder(g, x0, y0, ZG, top, 0.07, 10, 0, r_top=0.04)
        cylinder(g, x0, y0, top, top + 0.15, 0.09, 8, 0)
        fw, fh = fl["flag"]
        L = math.hypot(*fl["fly_dir"])
        dx, dy = fl["fly_dir"][0] / L, fl["fly_dir"][1] / L
        n = 8
        for half, (za, zb) in ((1, (top - fh / 2, top)), (2, (top - fh, top - fh / 2))):
            for k in range(n):
                pts = []
                for u in (k / n, (k + 1) / n):
                    wob = 0.12 * u * math.sin(u * math.pi * 3)          # folds grow towards the free end
                    pts.append((x0 + dx * fw * u - dy * wob, y0 + dy * fw * u + dx * wob))
                (ax_, ay_), (bx_, by_) = pts
                add(g, [(ax_, ay_, za), (bx_, by_, za), (bx_, by_, zb), (ax_, ay_, zb)], [(0, 1, 2, 3), (3, 2, 1, 0)], half)
        place(fl["name"], g, "STREET_FURNITURE", ["metal_lamp_paint", "flag_red", "flag_white"],
              props={"source": fl["source"], "status": "ESTIMATED height"})
        obstacles.append((fl["name"], (x0, y0)))

    # zebra crossing(s)
    g = new_geo()
    for zb_ in DET["zebra"]:
        sz = bisect(lambda s: cl.at(s)[1] - zb_["y"], 0, cl.length)
        w_ = width(sz)
        lat = -w_ / 2 + 0.3
        while lat + zb_["stripe"] <= w_ / 2 - 0.3:
            strip(g, lambda u, l=lat: l + zb_["stripe"], lambda u, l=lat: l, Z0 + 0.005,
                  sz - zb_["length"] / 2, sz + zb_["length"] / 2, 0, n=1)
            lat += zb_["stripe"] + zb_["gap"]
    place("ROAD_ZEBRA", g, "ROAD", ["road_paint_white"], props={"source": DET["zebra"][0]["source"], "status": "PROVISIONAL position"})

    # bike symbols in the green lane (north: west side, south: east side), not on the crossing
    bs_cfg = DET["bike_symbols"]
    g = new_geo()
    bw_, bl_ = bs_cfg["size"]
    s = 8.0
    while s < cl.length - 4:
        y = cl.at(s)[1]
        north = s > s_plate_n
        if (north and s > s_stop + 4) or (not north and s < s_plate_s - 6):
            bs_side = 1 if (P("road", "BIKE_LANE_SIDE_NORTH") if north else P("road", "BIKE_LANE_SIDE_SOUTH")) == "west" else -1
            lat = bs_side * (width(s) / 2 - bike / 2)
            p = cl.offset_point(s, lat)
            t_ = cl.tangent(s)
            fwd = (t_[0], t_[1], 0.0) if not north else (-t_[0], -t_[1], 0.0)    # symbol upright for oncoming riders
            right = (fwd[1], -fwd[0], 0.0)
            photo_quad(g, (p[0], p[1], Z0 + 0.006), right, fwd, bw_, bl_, 0)
        s += bs_cfg["every_m"]
    place("ROAD_BIKE_SYMBOLS", g, "ROAD", [bs_cfg["material"]], uv="mixed", props={"source": bs_cfg["source"]})

    # street vendors (carts, blue tarp stalls)
    for sv in DET["street_vendors"]:
        g = new_geo()
        yaw = math.radians(sv["yaw_deg"])
        c, s_ = math.cos(yaw), math.sin(yaw)
        x0, y0 = sv["xy"]
        to_w = lambda q, c=c, s_=s_, x0=x0, y0=y0: (x0 + q[0] * c - q[1] * s_, y0 + q[0] * s_ + q[1] * c, q[2] + Z0 + kh)
        if sv["kind"] == "cart":
            from braga_geo import gerobak                              # phase D 2026-10-10: real push cart
            gerobak(g, to_w, {"wood": 0, "paint": 5, "alu": 3, "glass": 1, "roof": 6, "tyre": 4, "steel": 7})
            slots = ["vendor_cart_wood", "glass_clear", "tarp_blue", "metal_box_grey", "train_rubber", "paint_teal", "zinc_corrugated",
                     "cafe_steel_black"]
        else:
            a_, b_ = sv["size"]
            for px in (-a_ / 2, a_ / 2):
                for py in (-b_ / 2, b_ / 2):
                    cylinder(g, 0, 0, 0, 2.3 if py > 0 else 2.0, 0.025, 6, 1,
                             xf=lambda q, px=px, py=py, f=to_w: f((q[0] + px, q[1] + py, q[2])))
            q = [to_w((-a_ / 2 - 0.2, -b_ / 2 - 0.3, 1.95)), to_w((a_ / 2 + 0.2, -b_ / 2 - 0.3, 1.95)),
                 to_w((a_ / 2 + 0.2, b_ / 2 + 0.2, 2.35)), to_w((-a_ / 2 - 0.2, b_ / 2 + 0.2, 2.35))]
            add(g, q, [(0, 1, 2, 3)], 0)                                                             # tarp roof
            q = [to_w((-a_ / 2, b_ / 2 + 0.2, 0.9)), to_w((a_ / 2, b_ / 2 + 0.2, 0.9)), to_w((a_ / 2, b_ / 2 + 0.2, 2.3)),
                 to_w((-a_ / 2, b_ / 2 + 0.2, 2.3))]
            add(g, q, [(0, 1, 2, 3)], 0)                                                             # back tarp
            box(g, -a_ / 2 + 0.2, a_ / 2 - 0.2, -b_ / 2 + 0.3, b_ / 2 - 0.4, 0.0, 0.8, 2, xf=to_w)  # table / stock
            slots = ["tarp_blue", "mechanism_grey", "vendor_cart_wood"]
        place(sv["name"], g, "STREET_FURNITURE", slots, props={"source": sv["source"], "status": "PROVISIONAL position (photo)"})
        obstacles.append((sv["name"], (x0, y0)))

    # ---- SPBU Pertamina Naripan x Tamblong (data/braga_crossing/spbu_naripan.json; stands in the Asia Afrika map area,
    # heights from the AA top surface in aa_ground_naripan.json) ----
    from mesh_primitives import tube
    from braga_geo import extend
    SP = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "spbu_naripan.json"), encoding="utf-8"))
    AG = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "aa_ground_naripan.json"), encoding="utf-8"))

    def z_aa(x, y):
        """Bilinear AA ground height (terrain / road / sidewalk top)."""
        fx = min(max((x - AG["x0"]) / AG["step"], 0.0), AG["nx"] - 1.001)
        fy = min(max((y - AG["y0"]) / AG["step"], 0.0), AG["ny"] - 1.001)
        i, j = int(fx), int(fy)
        a, b = fx - i, fy - j
        Zg = AG["z"]
        return (Zg[j][i] * (1 - a) * (1 - b) + Zg[j][i + 1] * a * (1 - b) + Zg[j + 1][i] * (1 - a) * b + Zg[j + 1][i + 1] * a * b)

    lot = SP["lot"]
    LO = lot["origin"]
    Lu = math.dist(LO, lot["u_end"])
    LU = ((lot["u_end"][0] - LO[0]) / Lu, (lot["u_end"][1] - LO[1]) / Lu)
    LV = (-LU[1], LU[0])
    Lv = lot["v_len"]

    def lw(u, v):
        return (LO[0] + LU[0] * u + LV[0] * v, LO[1] + LU[1] * u + LV[1] * v)

    def LF(p):                                              # lot frame (u, v, z) -> world
        x, y = lw(p[0], p[1])
        return (x, y, p[2])

    def zp(u, v):                                           # pad surface
        return z_aa(*lw(u, v)) + SP["pad"]["lift_m"]

    def ubox(g, u0, u1, v0, v1, z0, z1, m):
        box(g, u0, u1, v0, v1, z0, z1, m, xf=LF)

    spbu_walls = []                                         # [ring, z0, z1] -> 1WALL in the exporter

    def wall_ring(u0, u1, v0, v1, z0, z1):
        spbu_walls.append([[list(lw(u0, v0)), list(lw(u1, v0)), list(lw(u1, v1)), list(lw(u0, v1))], z0, z1])

    # pad: 1 m grid following the AA ground (+4 cm), red paint around the islands
    g = new_geo()
    nu, nv = int(math.ceil(Lu)), int(math.ceil(Lv))
    for i in range(nu):
        for j in range(nv):
            u0, u1 = Lu * i / nu, Lu * (i + 1) / nu
            v0, v1 = Lv * j / nv, Lv * (j + 1) / nv
            quad_facing(g, (*lw(u0, v0), zp(u0, v0)), (*lw(u1, v0), zp(u1, v0)), (*lw(u1, v1), zp(u1, v1)),
                        (*lw(u0, v1), zp(u0, v1)), (0, 0, 1), 0)
    for u0, v0, u1, v1 in SP["pad"]["paint"]["rects_uv"]:
        quad_facing(g, (*lw(u0, v0), zp(u0, v0) + 0.02), (*lw(u1, v0), zp(u1, v0) + 0.02), (*lw(u1, v1), zp(u1, v1) + 0.02),
                    (*lw(u0, v1), zp(u0, v1) + 0.02), (0, 0, 1), 1)
    er = SP["exit_ramp"]                                    # driveway over the AA Naripan kerb at the motorbike exit
    kl = er["kerb_line"]                                    # [x, kerb front y, road z, kerb top z] at both ends (probed on the AA map)

    def kerb_at(x):
        f = (x - kl[0][0]) / (kl[1][0] - kl[0][0])
        return [a + (b - a) * f for a, b in zip(kl[0][1:], kl[1][1:])]

    def ramp_prof(x):                                       # (y, z): road -> up to the kerb top -> flat over the sidewalk -> pad
        ky, zr, zk = kerb_at(x)
        yp = ky + er["walk_m"]
        ue = (x - LO[0]) / LU[0]                            # lot south edge (v = 0) at this x: run on until the pad starts
        ye = LO[1] + LU[1] * ue + 0.25
        pr = [(ky - er["run_m"], zr - 0.005), (ky - 0.05, zk + 0.015), (yp, max(zk + 0.015, z_aa(x, yp) + SP["pad"]["lift_m"] + 0.003))]
        if ye > yp + 0.05:
            pr.append((ye, zp(ue, 0.25) + 0.003))
        return pr

    def ramp_z(x, y):
        pr = ramp_prof(x)
        for (y0, z0), (y1, z1) in zip(pr, pr[1:]):
            if y <= y1:
                return z0 + (z1 - z0) * max(0.0, (y - y0) / (y1 - y0))
        return pr[-1][1]

    xs = [er["x"][0] + (er["x"][1] - er["x"][0]) * k / 8 for k in range(9)]
    for x0_, x1_ in zip(xs, xs[1:]):
        p0, p1 = ramp_prof(x0_), ramp_prof(x1_)
        if len(p0) != len(p1):                               # pad edge reached on one side only: repeat the end point
            p0, p1 = (p0 + p0[-1:] * (len(p1) - len(p0)), p1) if len(p0) < len(p1) else (p0, p1 + p1[-1:] * (len(p0) - len(p1)))
        for j in range(len(p0) - 1):
            quad_facing(g, (x0_, *p0[j]), (x1_, *p1[j]), (x1_, *p1[j + 1]), (x0_, *p0[j + 1]), (0, 0, 1), 0)
    for xe, sgn in ((xs[0], -1.0), (xs[-1], 1.0)):          # side skirts (cover the cut AA kerb ends)
        pr = ramp_prof(xe)
        pr = pr[:3]
        for (y0, z0), (y1, z1) in zip(pr, pr[1:]):
            quad_facing(g, (xe, y0, z0 - 0.2), (xe, y1, z1 - 0.2), (xe, y1, z1), (xe, y0, z0), (sgn, 0, 0), 0)
    for (gx0, gx1, d0, d1) in er["gratings"]:              # flush steel drain gratings on the ramp, before the kerb line
        n_ = max(1, int(math.ceil((gx1 - gx0) / 0.5)))
        for k in range(n_):
            xa, xb = gx0 + (gx1 - gx0) * k / n_, gx0 + (gx1 - gx0) * (k + 1) / n_
            pts = [(xx, kerb_at(xx)[0] - dd) for xx, dd in ((xa, d0), (xb, d0), (xb, d1), (xa, d1))]
            quad_facing(g, *[(x_, y_, ramp_z(x_, y_) + 0.006) for x_, y_ in pts], (0, 0, 1), 2)
    place("SPBU_PAD", g, "ROAD", [SP["pad"]["material"], SP["pad"]["paint"]["material"], "steel_grating"],
          props={"source": "OSM way 426568894 + SV screenshots", "status": "pad follows the AA ground (+4 cm)"})

    # south wall, planter strip, bollards, small trees, flagpoles
    ws_ = SP["wall_south"]
    g = new_geo()
    segs, u = [], ws_["u"][0]
    for a_, b_ in sorted(ws_["gaps_u"]) + [(ws_["u"][1], ws_["u"][1])]:
        if a_ > u:
            segs.append((u, a_))
        u = max(u, b_)
    for a_, b_ in segs:
        zb = min(zp(a_, ws_["v"]), zp(b_, ws_["v"]))
        ubox(g, a_, b_, ws_["v"] - 0.12, ws_["v"] + 0.12, zb - 0.3, zb + ws_["h"], 0)
        k = a_
        while k <= b_ + 1e-6:                               # small piers
            ubox(g, k - 0.15, k + 0.15, ws_["v"] - 0.15, ws_["v"] + 0.15, zb - 0.3, zb + ws_["h"] + 0.15, 0)
            k += 3.0
        ubox(g, a_, b_, ws_["planter_v"][0], ws_["planter_v"][1], zb - 0.3, zb + 0.25, 1)
        wall_ring(a_, b_, ws_["v"] - 0.15, ws_["planter_v"][1], zb - 0.3, zb + 1.2)
        k = a_ + 1.0
        while k < b_ - 0.5:                                 # red bollards on the pad edge
            zk = zp(k, ws_["bollards_v"])
            cylinder(g, *lw(k, ws_["bollards_v"]), zk, zk + 0.75, 0.07, 8, 2)
            k += ws_["bollard_every_m"]
    fl = SP["flagpoles"]
    for k, u in enumerate(fl["u"]):
        zk = zp(u, fl["v"])
        cylinder(g, *lw(u, fl["v"]), zk, zk + fl["h"], 0.05, 8, 3 + k, r_top=0.03)
    place("SPBU_FRONT_WALL", g, "STREET_FURNITURE",
          [ws_["material"], ws_["planter_material"], "barrier_paint_red"] + fl["materials"],
          props={"source": "sv2024_spbu_naripan_22/31.webp", "status": "ESTIMATED"})
    for k, (u, v, h) in enumerate(SP["trees_uv"]):
        x, y = lw(u, v)
        preset = tree_cfg["presets"]["shade_round"]
        key = (preset["name"], k % 3)
        if key not in tree_meshes:
            tg = tree_generator.build_tree(preset, "LOD0", k % 3)
            tree_meshes[key] = create_shared_mesh(f"TREE_{preset['name'].upper()}_{k % 3}_MESH", tg,
                                                  [mat(m) for m in tg["material_slots"]])
        tobj = place(f"TREE_SPBU_{k:02d}", None, "VEGETATION", [], loc=(x, y, zp(u, v) + 0.25), mesh=tree_meshes[key],
                     props={"status": "PROVISIONAL (SV)", "preset": preset["name"], "tree_height_m": h})
        sc_ = h / preset["ref_height_m"]
        tobj.scale = (sc_ * 0.6, sc_ * 0.6, sc_)

    # 3D shrubs (leaf by leaf, AA vegetation_generator) for pots / beds / planters (user: 'tanaman masih 2d')
    from vegetation_generator import shrub as _shrub
    _SF = json.load(open(os.path.join(ROOT, "data", "props", "street_furniture.json"), encoding="utf-8"))
    SHRUB = dict(_SF["assets"]["bowl_planter"]["plants"]["green_shrub"])
    SHRUB.update(height_m=[0.45, 0.8], stems=28, leaves_per_stem=[14, 18], leaf_length_m=[0.18, 0.26])   # 2026-10-07 fuller, bigger leaves (user: kering)
    _shrub_seed = [500]

    def shrub_at(g, x, y, z, r, leaf_slot, stem_slot, lod="LOD0"):
        _shrub_seed[0] += 1
        extend(g, _shrub((x, y, z), r, SHRUB, lod, seed=_shrub_seed[0], slots={"stem": stem_slot, "leaf": leaf_slot}))

    if ROW_SHRUBS:                                                         # cafe planters of the Braga row (3D, not 2D cards)
        g_rs = new_geo()
        for (px_, py_, pz_), r_ in ROW_SHRUBS:
            shrub_at(g_rs, px_, py_, pz_, r_, 0, 1, "LOD0")
        place("BRAGA_ROW_PLANTS", g_rs, "VEGETATION", ["leaf_green", "plant_stem"], uv="mixed",
              props={"status": "vegetation_generator shrubs in the Braga row planters"})

    def shrub_row(g, u0, u1, v0, v1, z, leaf_slot, stem_slot):
        n_ = max(1, int(max(u1 - u0, v1 - v0) / 0.6))
        r_ = min(u1 - u0, v1 - v0) * 0.5
        for k in range(n_):
            f = (k + 0.5) / n_
            uu, vv = (u0 + (u1 - u0) * f, (v0 + v1) / 2) if u1 - u0 >= v1 - v0 else ((u0 + u1) / 2, v0 + (v1 - v0) * f)
            shrub_at(g, *lw(uu, vv), z, r_, leaf_slot, stem_slot)

    # canopies + pump islands (user photos 2026-10-04, data/references/photos/braga/user_spbu_*): red fascia with a white LED
    # strip under it, white slatted soffit with downlights + vents, stainless columns with red rings, island sign boxes,
    # detailed dispensers (photo face: tera sticker, displays, keypad; 'Hak Konsumen' plate, product label, pump number)
    iw = SP["island_width_m"]
    CS = {n: i for i, n in enumerate([
        "speaker_white", "barrier_paint_red", "braga_spbu_fascia", "spbu_soffit", "spbu_downlight", "concrete",
        "spbu_led_white", "train_stainless", "braga_spbu_disp_face", "braga_spbu_konsumen", "braga_spbu_label_pmx",
        "braga_spbu_label_ptl", "braga_spbu_label_dex", "braga_spbu_num_1", "braga_spbu_num_2", "braga_spbu_num_3",
        "braga_spbu_num_4", "braga_spbu_num_5", "crossing_paint_black", "braga_spbu_island1", "braga_spbu_island2",
        "braga_spbu_island3", "braga_spbu_sidelabel", "braga_spbu_nosmoke", "metal_lamp_paint", "metal_box_grey",
        "paint_green_aged", "zinc_corrugated", "sign_blue", "paint_orange"])}

    def canopy_geo(g, C, face_slots):
        cu0, cu1 = C["u"]
        cv0, cv1 = C["v"]
        zc = max(zp(u, v) for u in C["u"] for v in C["v"]) + C["z_bottom"]
        fh = C["fascia_h"]
        ubox(g, cu0, cu1, cv0, cv1, zc + 0.15, zc + fh - 0.05, CS["zinc_corrugated"])         # roof deck (zinc, 2026-10-08)
        for (a_, b_, n_, face) in (((cu0, cv0), (cu1, cv0), (0, -1), "S"), ((cu1, cv0), (cu1, cv1), (1, 0), "E"),
                                   ((cu1, cv1), (cu0, cv1), (0, 1), "N"), ((cu0, cv1), (cu0, cv0), (-1, 0), "W")):
            if face == "N" and C.get("joins_wall"):
                continue                                                               # merges with the back wall
            (ua, va), (ub, vb) = a_, b_
            mid = lw((ua + ub) / 2 + n_[0] * 0.156, (va + vb) / 2 + n_[1] * 0.156)
            nw = (LU[0] * n_[0] + LV[0] * n_[1], LU[1] * n_[0] + LV[1] * n_[1])
            if face in face_slots:                                                     # lettered red face above the LED band
                ln = face_slots[face][1] or math.dist((ua, va), (ub, vb)) - 0.6
                photo_quad(g, (mid[0], mid[1], zc + 0.22 + (fh - 0.38) / 2), (-nw[1], nw[0], 0.0), (0, 0, 1), ln, fh - 0.38,
                           face_slots[face][0])
        # fascia (2026-12-18, user: 'pom belum detail'): one swept profile with rounded plan corners (r 0.4), a rounded top
        # edge, the white LED light band along the bottom of the face (user_spbu_66 night) and a soffit return underneath
        ring_ = [((cu0 + cu1) / 2, cv1), (cu1, cv1), (cu1, cv0), (cu0, cv0), (cu0, cv1), ((cu0 + cu1) / 2, cv1)]
        if C.get("joins_wall"):
            ring_ = ring_[1:-1]
        rr_ = 0.14
        prof_ = [(0.15, -0.06), (0.15, 0.2), (0.15, fh - rr_)] + [
            (0.15 - rr_ + rr_ * math.cos(math.radians(a_)), fh - rr_ + rr_ * math.sin(math.radians(a_))) for a_ in (30, 60, 90)] + [
            (-0.45, fh), (-0.45, -0.06)]
        mats_ = [CS["spbu_led_white"]] + [CS["barrier_paint_red"]] * 6 + [CS["spbu_soffit"]]
        sweep_miter(g, round_corners(ring_, 0.4, 5), [(l_, zc + z_) for l_, z_ in prof_], mats_, xf=LF)
        quad_facing(g, LF((cu0, cv0, zc - 0.01)), LF((cu1, cv0, zc - 0.01)), LF((cu1, cv1, zc - 0.01)), LF((cu0, cv1, zc - 0.01)),
                    (0, 0, -1), CS["spbu_soffit"])
        k = 0                                                                          # slat lines of the soffit
        while cu0 + k * 0.5 < cu1:
            uu = cu0 + k * 0.5
            ubox(g, uu - 0.015, uu + 0.015, cv0, cv1, zc - 0.03, zc - 0.01, CS["metal_box_grey"])
            k += 1
        nu_, nv_ = max(2, int((cu1 - cu0) / 2.6)), max(2, int((cv1 - cv0) / 2.6))
        for i in range(nu_):
            for j in range(nv_):
                uc = cu0 + (cu1 - cu0) * (i + 0.5) / nu_
                vc = cv0 + (cv1 - cv0) * (j + 0.5) / nv_
                if (i + j) % 3 == 2:                                                   # square vents
                    ubox(g, uc - 0.3, uc + 0.3, vc - 0.3, vc + 0.3, zc - 0.05, zc - 0.02, CS["metal_box_grey"])
                else:
                    cylinder(g, *lw(uc, vc), zc - 0.05, zc - 0.02, 0.2, 12, CS["spbu_downlight"])
        return zc

    def island(g, isl, zc, along_v=False):
        A, Cr = ((0, 1), (1, 0)) if along_v else ((1, 0), (0, 1))
        a0, a1 = isl["range"]
        c0 = isl["at"]
        dl = lambda a, c: (A[0] * a + Cr[0] * c + (c0 if along_v else 0), A[1] * a + Cr[1] * c + (0 if along_v else c0))

        def ib(a_lo, a_hi, c_lo, c_hi, z0, z1, m):
            p0, p1 = dl(a_lo, c_lo), dl(a_hi, c_hi)
            ubox(g, min(p0[0], p1[0]), max(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[1], p1[1]), z0, z1, m)

        def face_n(s):                                                                 # world normal of the across side s
            return (LU[0] * Cr[0] * s + LV[0] * Cr[1] * s, LU[1] * Cr[0] * s + LV[1] * Cr[1] * s)

        def along_n(s):
            return (LU[0] * A[0] * s + LV[0] * A[1] * s, LU[1] * A[0] * s + LV[1] * A[1] * s)

        def quad(a, c, z, n, w, h, m):
            x, y = lw(*dl(a, c))
            photo_quad(g, (x, y, z), (-n[1], n[0], 0.0), (0, 0, 1), w, h, m)
        zi = zp(*dl((a0 + a1) / 2, 0))
        ib(a0, a1, -iw / 2, iw / 2, zi - 0.25, zi + 0.18, CS["concrete"])                   # island + rounded ends
        for ae in (a0, a1):
            cylinder(g, *lw(*dl(ae, 0)), zi - 0.25, zi + 0.18, iw / 2, 14, CS["concrete"])
        cols = isl["columns_at"]                                                       # 2 pillars, red rings + stickers
        for ac in cols:
            cx_, cy_ = lw(*dl(ac, 0))
            cylinder(g, cx_, cy_, zi + 0.18, zi + 0.55, 0.27, 18, CS["barrier_paint_red"])
            cylinder(g, cx_, cy_, zi + 0.55, zc, 0.26, 18, CS["train_stainless"])
            zr_ = zi + 1.2
            while zr_ < zc - 0.4:
                cylinder(g, cx_, cy_, zr_, zr_ + 0.05, 0.265, 18, CS["barrier_paint_red"])
                zr_ += 0.75
            for s in (-1, 1):
                n = face_n(s)
                for dz in (1.45, 1.8):
                    x, y = cx_ + n[0] * 0.27, cy_ + n[1] * 0.27
                    photo_quad(g, (x, y, zi + dz), (-n[1], n[0], 0.0), (0, 0, 1), 0.22, 0.3, CS["braga_spbu_nosmoke"])
        sa0, sa1 = min(cols) + 0.24, max(cols) - 0.24                                   # red sign box spanning the pillars
        ib(sa0, sa1, -0.14, 0.14, zc - 1.0, zc - 0.02, CS["barrier_paint_red"])
        ib(sa0, sa1, -0.15, 0.15, zc - 1.06, zc - 1.0, CS["spbu_led_white"])            # lit lower edge
        for s in (-1, 1):                                                              # lettered panel over the whole span
            quad((sa0 + sa1) / 2, s * 0.145, zc - 0.51, face_n(s), sa1 - sa0 - 0.02, 0.96, CS[isl["sign"]])
        lo, hi = dl(a0 - iw / 2, -iw / 2), dl(a1 + iw / 2, iw / 2)
        wall_ring(min(lo[0], hi[0]), max(lo[0], hi[0]), min(lo[1], hi[1]), max(lo[1], hi[1]), zi - 0.3, zi + 2.4)
        dm_ = {"steel": CS["train_stainless"], "white": CS["speaker_white"], "red": CS["barrier_paint_red"],
               "dark": CS["metal_lamp_paint"], "grey": CS["metal_box_grey"], "rubber": CS["crossing_paint_black"],
               "green": CS["paint_green_aged"], "face": CS["braga_spbu_disp_face"], "konsumen": CS["braga_spbu_konsumen"],
               "side": CS["braga_spbu_sidelabel"]}
        cs_ = -1 if along_v else 1                                                     # keep the local frame right-handed
        for k, ad in enumerate(isl["dispensers"]):                                     # Tatsuno dispensers (2026-12-18)
            pump, label = isl["pumps"][k], isl["labels"][k]
            z_ = zi + 0.18
            dispenser_tatsuno(g, lambda q, ad=ad, z_=z_: LF((*dl(ad + q[0], cs_ * q[1]), z_ + q[2])), dm_,
                              CS["braga_spbu_label_" + label], CS["braga_spbu_num_%d" % pump],
                              nozzle_green=(0,) if label == "dex" else ())
        # island kit (user_spbu_56 / 59 / 65): stainless bin with a swing lid, red APAR on the first pillar, squeegee
        # bucket with its stick, orange plastic stool for the attendant
        zt_ = zi + 0.18
        bx_, by_ = lw(*dl(a0 + 0.05, 0))
        cylinder(g, bx_, by_, zt_, zt_ + 0.62, 0.17, 16, CS["train_stainless"])
        cylinder(g, bx_, by_, zt_ + 0.62, zt_ + 0.7, 0.18, 16, CS["train_stainless"], r_top=0.12)
        cylinder(g, bx_, by_, zt_ + 0.7, zt_ + 0.72, 0.07, 12, CS["crossing_paint_black"])
        ax_, ay_ = lw(*dl(cols[0], 0.33 * cs_))
        cylinder(g, ax_, ay_, zi + 0.75, zi + 1.25, 0.075, 14, CS["barrier_paint_red"])     # APAR body + valve + hose
        cylinder(g, ax_, ay_, zi + 1.25, zi + 1.33, 0.03, 8, CS["metal_lamp_paint"])
        extend(g, tube([(ax_, ay_, zi + 1.3), (*lw(*dl(cols[0] + 0.08, 0.36 * cs_)), zi + 1.2),
                        (*lw(*dl(cols[0] + 0.1, 0.37 * cs_)), zi + 0.9)], 0.012, 5, 0), CS["crossing_paint_black"])
        qx_, qy_ = lw(*dl(a1 + 0.25, 0.85))
        bucket_plastic(g, lambda q, qx_=qx_, qy_=qy_: (qx_ + q[0], qy_ + q[1], zp(a1 + 0.25, 0.85) + q[2]), CS["sign_blue"])
        extend(g, tube([(qx_, qy_, zp(a1 + 0.25, 0.85) + 0.1), (qx_ + 0.15, qy_ + 0.1, zp(a1 + 0.25, 0.85) + 1.1)], 0.012, 5, 0),
               CS["metal_box_grey"])
        if isl is SP["islands"][0]:
            sx_, sy_ = lw(*dl(isl["dispensers"][0] - 0.9, 0.95))
            stool_plastic(g, lambda q, sx_=sx_, sy_=sy_, zz=zp(*dl(isl["dispensers"][0] - 0.9, 0.95)): (sx_ + q[0], sy_ + q[1], zz + q[2]),
                          CS["paint_orange"])

    g = new_geo()
    C = SP["canopy"]
    zc = canopy_geo(g, C, {"E": (CS["braga_spbu_fascia"], None), "S": (CS["braga_spbu_fascia"], None)})
    for isl in SP["islands"]:
        island(g, isl, zc)
    M2 = SP["motor_canopy"]
    zc2 = canopy_geo(g, M2, {"S": (CS["braga_spbu_island3"], 2.6)})
    for isl in M2["islands"]:
        island(g, isl, zc2, along_v=True)
    place("SPBU_CANOPY", g, "LANDMARKS", list(CS.keys()),
          uv="mixed", props={"source": "user_spbu_*.webp/png (2026-10-04) + SV", "status": C["status"],
                             "wall_rings": json.dumps(spbu_walls[-(len(SP["islands"]) + len(M2["islands"])):])})
    canopy_lights = [[*lw(u, v), zc - 0.15] for u, v in SP["lights_uv"]] + [[*lw(u, v), zc2 - 0.15] for u, v in M2["lights_uv"]]

    # office / shop at the west end (2 storeys: glass shop fronts under a red canopy band, glass upper floor, red roof band)
    OF = SP["office"]
    (ou0, ou1), (ov0, ov1) = OF["u"], OF["v"]
    zo = min(zp(u, v) for u in OF["u"] for v in OF["v"])
    g = new_geo()
    # ground floor (user 2026-10-04): real interior behind transparent glass; east front in bays from the photo
    # (WC door, poster wall, plain glass, glass with oil shelves ...); south face solid (ATM in front of it)
    fi, fo = ou0 + 0.25, ou1 - 0.22                                                    # interior u range
    zf, zt_ = zo + 0.03, zo + 2.95
    quad_facing(g, LF((fi, ov0 + 0.25, zf)), LF((fo, ov0 + 0.25, zf)), LF((fo, ov1 - 0.1, zf)), LF((fi, ov1 - 0.1, zf)), (0, 0, 1), 7)
    quad_facing(g, LF((fi, ov0 + 0.25, zt_)), LF((fo, ov0 + 0.25, zt_)), LF((fo, ov1 - 0.1, zt_)), LF((fi, ov1 - 0.1, zt_)), (0, 0, -1), 0)
    quad_facing(g, LF((fi, ov0 + 0.25, zf)), LF((fi, ov1 - 0.1, zf)), LF((fi, ov1 - 0.1, zt_)), LF((fi, ov0 + 0.25, zt_)),
                (LU[0], LU[1], 0), 10)                                                 # back wall (faces the glass)
    for vv, sgn in ((ov0 + 0.25, 1), (ov1 - 0.1, -1)):
        quad_facing(g, LF((fi, vv, zf)), LF((fo, vv, zf)), LF((fo, vv, zt_)), LF((fi, vv, zt_)), (LV[0] * sgn, LV[1] * sgn, 0), 10)
    ubox(g, ou0, ou0 + 0.25, ov0, ov1, zo - 0.3, zo + 3.3, 0)                           # outer back + south walls
    ubox(g, ou0, ou1, ov0, ov0 + 0.25, zo - 0.3, zo + 3.3, 0)
    ubox(g, ou0, ou1, ov1 - 0.1, ov1, zo - 0.3, zo + 3.3, 0)
    ubox(g, fi, ou1, ov0, ov1, zo + 2.95, zo + 3.3, 0)                                  # ceiling slab
    for k in range(3):                                                                 # ceiling lamps inside
        vv = ov0 + (ov1 - ov0) * (k + 0.5) / 3
        ubox(g, fi + 1.0, fo - 1.0, vv - 0.15, vv + 0.15, zt_ - 0.03, zt_ - 0.005, 9)
    bays = OF["bays"]
    bw = (ov1 - ov0 - 0.25) / len(bays)
    gg = new_geo()                                                                     # transparent glass (own object)
    shelf_props = []
    for k, kind in enumerate(bays):
        va, vb = ov0 + 0.25 + k * bw, ov0 + 0.25 + (k + 1) * bw
        ubox(g, ou1 - 0.24, ou1 - 0.06, vb - 0.08, vb + 0.08, zo - 0.3, zo + 3.0, 4)    # mullion / column
        ubox(g, ou1 - 0.24, ou1 - 0.06, va, vb, zo - 0.3, zo + 0.12, 4)                  # sill
        if kind in ("posters", "door_wc"):                                             # solid bay
            ubox(g, ou1 - 0.2, ou1 - 0.1, va + 0.08, vb - 0.08, zo + 0.12, zo + 3.0, 0)
            if kind == "posters":
                for j, (pz, ph, m) in enumerate(((1.85, 0.75, 12), (1.0, 0.6, 13))):
                    x, y = lw(ou1 - 0.09, (va + vb) / 2)
                    photo_quad(g, (x, y, zo + pz), (LV[0], LV[1], 0.0), (0, 0, 1), bw - 0.4, ph, m + (k % 2) * 2)
            else:
                ubox(g, ou1 - 0.1, ou1 - 0.04, va + 0.25, vb - 0.25, zo + 0.12, zo + 2.25, 1)   # red door frame
                ubox(g, ou1 - 0.09, ou1 - 0.03, va + 0.33, vb - 0.33, zo + 0.15, zo + 2.15, 3)  # door panel (dark glass)
                x, y = lw(ou1 - 0.02, (va + vb) / 2)
                photo_quad(g, (x, y, zo + 2.55), (LV[0], LV[1], 0.0), (0, 0, 1), 0.6, 0.35, 16)
            continue
        for (z0, z1) in ((zo + 0.12, zo + 2.95),):
            ubox(gg, ou1 - 0.14, ou1 - 0.12, va + 0.08, vb - 0.08, z0, z1, 0)   # thin glass slab, both faces (as the marts)
        if kind == "glass_oil":                                                        # shelves of oil products
            ru0, ru1 = ou1 - 0.85, ou1 - 0.35
            for j in range(5):
                zs = zo + 0.12 + j * 0.5
                ubox(g, ru0, ru1, va + 0.1, vb - 0.1, zs, zs + 0.03, 11)
                if j == 4:
                    break
                n_ = int((vb - va - 0.3) / 0.27)
                for i in range(n_):
                    pv = va + 0.2 + i * 0.27 + 0.12
                    prod = OF["products"][(k * 3 + j * 2 + i) % len(OF["products"])]
                    w_, h_ = prod["w"], prod["h"]
                    ubox(g, ru1 - 0.24, ru1 - 0.02, pv - w_ / 2, pv + w_ / 2, zs + 0.03, zs + 0.03 + h_, prod["body_slot"])
                    x, y = lw(ru1 - 0.005, pv)
                    photo_quad(g, (x, y, zs + 0.03 + h_ / 2), (LV[0], LV[1], 0.0), (0, 0, 1), w_ * 1.15, h_ * 1.05, prod["slot"])
            ubox(g, ru0 - 0.05, ru0, va + 0.1, vb - 0.1, zo, zo + 2.2, 11)                # rack back
        elif kind == "glass":                                                          # counter / chairs / fridge seen inside
            if k % 2:
                ubox(g, fi + 0.2, fi + 0.9, va + 0.2, vb - 0.2, zo, zo + 1.9, 0)          # drinks fridge (white)
                ubox(g, fi + 0.88, fi + 0.92, va + 0.3, vb - 0.3, zo + 0.2, zo + 1.8, 3)
            else:
                ubox(g, fo - 1.6, fo - 1.0, va + 0.1, vb - 0.1, zo, zo + 1.0, 1)          # red counter
                ubox(g, fo - 1.62, fo - 0.98, va + 0.08, vb - 0.08, zo + 1.0, zo + 1.05, 0)
    place("SPBU_OFFICE_GLASS", gg, "BUILDINGS_HIGH", ["glass_clear"], uv="mixed",
          props={"status": "transparent shop glass (alpha blend)"})
    pj = OF["canopy_proj"]

    def red_band(path_, z0_, depth_, z_red, z_top, slope_):
        """Office fascia as built (user_spbu_55 / 62, 2026-12-18): grey aluminium louvre band, white trim line, then a red
        mansard band whose upper face slopes back; swept along path_ (u, v) with the outside on the left."""
        pth = round_corners(path_, 0.05, 1)
        sweep_miter(g, pth, [(-0.1, z0_ - 0.02), (-0.1, z_red - 0.06), (-depth_, z_red - 0.06), (-depth_, z0_ - 0.02)], 4, xf=LF)
        zz_ = z0_
        while zz_ + 0.045 < z_red - 0.06:                                               # angled louvre slats
            sweep_miter(g, pth, [(0.0, zz_), (0.0, zz_ + 0.02), (-0.08, zz_ + 0.045), (-0.08, zz_ + 0.025)], 11, xf=LF)
            zz_ += 0.065
        sweep_miter(g, pth, [(0.03, z_red - 0.06), (0.03, z_red), (-0.25, z_red), (-0.25, z_red - 0.06)], 0, xf=LF)
        sweep_miter(g, pth, [(0.04, z_red), (0.04, z_red + 0.16), (0.04 - slope_, z_top), (-depth_, z_top), (-depth_, z_red)],
                    [1, 1, 1, 1, 5], xf=LF)

    red_band([(ou1 + pj, ov1), (ou1 + pj, ov0 - pj), (ou0, ov0 - pj)], zo + 3.0, pj, zo + 3.38, zo + 3.92, 0.42)
    quad_facing(g, LF((ou0, ov0 - pj, zo + 2.99)), LF((ou1 + pj, ov0 - pj, zo + 2.99)), LF((ou1 + pj, ov0, zo + 2.99)),
                LF((ou0, ov0, zo + 2.99)), (0, 0, -1), 5)
    quad_facing(g, LF((ou1, ov0, zo + 2.99)), LF((ou1 + pj, ov0, zo + 2.99)), LF((ou1 + pj, ov1, zo + 2.99)),
                LF((ou1, ov1, zo + 2.99)), (0, 0, -1), 5)
    uo0, uo1, vo0 = ou0 + 0.6, ou1 - 0.5, max(ov0 + 0.7, OF.get("upper_v0", 0.0))      # upper floor glass box
    ubox(g, uo0, uo1, vo0, ov1, zo + 3.55, zo + 6.5, 3)
    for k in range(int((uo1 - uo0) / 1.3) + 1):
        uu = uo0 + k * (uo1 - uo0) / int((uo1 - uo0) / 1.3)
        ubox(g, uu - 0.05, uu + 0.05, vo0 - 0.06, vo0, zo + 3.55, zo + 6.5, 4)
    for k in range(int((ov1 - vo0) / 1.3) + 1):
        vv = vo0 + k * (ov1 - vo0) / int((ov1 - vo0) / 1.3)
        ubox(g, uo1, uo1 + 0.06, vv - 0.05, vv + 0.05, zo + 3.55, zo + 6.5, 4)
    for zt_ in (zo + 3.95, zo + 4.95, zo + 5.95):                                       # transoms
        ubox(g, uo0, uo1 + 0.06, vo0 - 0.06, ov1, zt_, zt_ + 0.08, 4)
    ubox(g, uo0, uo1 + 0.08, vo0 - 0.08, ov1, zo + 3.55, zo + 3.75, 0)                  # sill band
    ubox(g, uo0 - 0.7, uo1 + 0.7, vo0 - 0.7, ov1, zo + 6.48, zo + 6.5, 5)                # roof overhang soffit
    ubox(g, uo0, uo1, vo0, ov1, zo + 6.5, zo + 7.3, 0)                                  # roof slab behind the mansard
    red_band([(uo1 + 0.7, ov1), (uo1 + 0.7, vo0 - 0.7), (uo0 - 0.7, vo0 - 0.7), (uo0 - 0.7, ov1)], zo + 6.5, 0.7,
             zo + 6.88, zo + 7.62, 0.5)
    for (pu_, pv_) in ((uo1 + 0.12, vo0 + 0.3), (uo0 - 0.12, vo0 + 0.3)):               # rain downpipes
        cylinder(g, *lw(pu_, pv_), zo + 3.9, zo + 6.5, 0.05, 10, 11)
    for (pu, pv) in OF["planters_uv"]:                                                # planter boxes with shrubs
        zq = zp(pu, pv)
        ubox(g, pu - 0.9, pu + 0.9, pv - 0.35, pv + 0.35, zq, zq + 0.45, 7)
        shrub_row(g, pu - 0.85, pu + 0.85, pv - 0.3, pv + 0.3, zq + 0.43, 6, 6)
    for k, (bu, bv, bw, bh, bm) in enumerate(OF["banners"]):
        x, y = lw(bu, bv - 0.2)
        photo_quad(g, (x, y, zo + 2.1), (LU[0], LU[1], 0.0), (0, 0, 1), bw, bh, 17 + len(OF["products"]) + k)
    wall_ring(ou0, ou1, ov0, ov1, zo - 0.3, zo + 6.5)
    place("SPBU_OFFICE", g, "BUILDINGS_HIGH",
          ["plaster_white_aged", "barrier_paint_red", "window_glass", "window_glass", "metal_lamp_paint", "speaker_white",
           "leaf_green", "concrete", "plaster_grey", "spbu_led_white", "plaster_white_aged", "metal_box_grey",
           "braga_spbu_poster_red", "braga_spbu_notice", "braga_spbu_poster_yellow", "braga_spbu_poster_blue", "braga_spbu_wc"]
          + [p_["material"] for p_ in OF["products"]] + [b[4] for b in OF["banners"]],
          uv="mixed", props={"source": OF["source"], "status": "ESTIMATED", "wall_rings": json.dumps(spbu_walls[-1:])})
    canopy_lights += [[*lw(u, v), zo + 2.9] for u, v in OF["lights_uv"]]

    # Naripan poles + wiring at the SPBU (user: 'jangan lupakan kabel kabel di dekat spbu'); the AA map has none here
    NW = SP["naripan_wiring"]
    w_before = len(wires)
    np_ = []
    for (pu, kind) in NW["poles_u"]:
        x, y = lw(pu, NW["v"])
        k_ = add_pole((x, y), math.atan2(LU[1], LU[0]), kind, "NARIPAN", gz=z_aa(x, y) - 0.05)
        np_.append(poles[k_])
    for pa, pb in zip(np_, np_[1:]):
        bundle(pa, pb, rnd.randint(*NW["bundle_wires"]), 0.4, 1.4)
    for k_, pa in enumerate(np_):                                              # spans across Naripan + drops
        if k_ % 2 == 0:
            x, y = lw(NW["poles_u"][k_][0] + 3.0, NW["v_across"])
            bundle(pa, {"xy": (x, y), "yaw": pa["yaw"], "top": z_aa(x, y) + 7.5}, rnd.randint(3, 6), 0.3, 0.9, 0.2, 1.2)
    for (du, dv, dz) in NW["drops_uvz"]:
        x, y = lw(du, dv)
        pa = min(np_, key=lambda p: math.dist(p["xy"], (x, y)))
        for _ in range(rnd.randint(2, 4)):
            a_ = attach(pa, rnd.uniform(-0.3, 0.3), rnd.uniform(0.6, 2.5))
            wires.append({"pts": xing.catenary(a_, (x, y, z_aa(x, y) + dz + rnd.uniform(-0.3, 0.3)), rnd.uniform(0.15, 0.5), 8),
                          "r": rnd.choice((0.006, 0.008, 0.01)), "slot": rnd.choice(slots_w)})
    cg, cslots = xing.cable_bundle_geo(wires[w_before:])
    place("UTILITY_CABLES_NARIPAN", cg, "UTILITY", cslots, props={"status": "PROCEDURAL tangle at the SPBU (seeded)"})

    # office front details (user photos 2026-10-04): BNI ATM booth at the south end, Berkah Energi banner, oil display
    # rack, blue notice boards, WC sign, hedge boxes along the shop front
    OX = SP["office_front"]
    g = new_geo()
    au0, au1 = OX["atm"]["u"]
    av0, av1 = OX["atm"]["v"]
    za = zp((au0 + au1) / 2, (av0 + av1) / 2)
    ubox(g, au0, au1, av0, av1, za - 0.3, za + 3.0, 0)                                  # booth body (white)
    ubox(g, au0 - 0.05, au1 + 0.05, av0 - 0.05, av1 + 0.05, za + 3.0, za + 3.45, 1)    # blue BNI band
    ubox(g, au1, au1 + 1.1, av0 + 0.4, av0 + 1.6, za + 2.3, za + 2.38, 9)              # small red awning (east door)
    for vv in (av0 + 0.45, av0 + 1.55):
        ubox(g, au1 + 1.05, au1 + 1.1, vv - 0.025, vv + 0.025, za, za + 2.3, 9)
    dx_, dy_ = lw((au0 + au1) / 2, (av0 + av1) / 2)                                  # satellite dish on the roof
    cylinder(g, dx_, dy_, za + 3.45, za + 4.2, 0.04, 6, 6)
    from braga_geo import disc
    disc(g, (dx_, dy_ - 0.3, za + 4.5), 0.75, 18, "y", 5, thickness=0.04)
    E_ = (LU[0], LU[1])                                                                # east face normal
    def eq(v_, z_, w_, h_, m_, d_=0.02):                                               # quad on the east face
        x_, y_ = lw(au1 + d_, v_)
        photo_quad(g, (x_, y_, za + z_), (LV[0], LV[1], 0.0), (0, 0, 1), w_, h_, m_)
    eq((av0 + av1) / 2, 3.22, av1 - av0 + 0.1, 0.4, 3, 0.07)                          # BNI band (east)
    x, y = lw((au0 + au1) / 2, av0 - 0.07)                                             # BNI band (Naripan)
    photo_quad(g, (x, y, za + 3.22), (LU[0], LU[1], 0.0), (0, 0, 1), au1 - au0 + 0.1, 0.4, 3)
    ubox(g, au1, au1 + 0.04, av0 + 0.35, av0 + 1.65, za, za + 2.3, 6)                 # door frame (dark)
    eq(av0 + 1.0, 1.15, 1.2, 2.2, 2, 0.045)                                           # glass door
    ubox(g, au1, au1 + 0.14, av0 + 2.05, av0 + 2.85, za, za + 1.75, 6)                # through-wall ATM machine
    eq(av0 + 2.45, 1.1, 0.74, 1.25, 11, 0.145)                                        # machine face (screen, keypad)
    eq(av0 + 2.45, 2.25, 0.9, 0.35, 4, 0.03)                                          # ATM sign above it
    wall_ring(au0, au1, av0, av1, za - 0.3, za + 3.0)
    ou1_ = SP["office"]["u"][1]
    bn = OX["banner"]                                                                  # long banner under the canopy band
    x, y = lw(ou1_ + 0.03, bn["v"])
    photo_quad(g, (x, y, zo + bn["z"]), (LV[0], LV[1], 0.0), (0, 0, 1), bn["w"], bn["h"], 7)
    for dv in (-bn["w"] / 2, bn["w"] / 2):                                             # rope ties to the mullions
        ubox(g, ou1_ - 0.02, ou1_ + 0.03, bn["v"] + dv - 0.02, bn["v"] + dv + 0.02, zo + bn["z"] - bn["h"] / 2, zo + bn["z"] + bn["h"] / 2, 6)
    for (bv, m) in OX["boards"]:                                                       # blue notice boards on posts
        zb = zp(ou1_ + 0.9, bv)
        for dv in (-0.45, 0.45):
            cylinder(g, *lw(ou1_ + 0.9, bv + dv), zb, zb + 1.6, 0.025, 6, 6)
        x, y = lw(ou1_ + 0.93, bv)
        photo_quad(g, (x, y, zb + 1.1), (LV[0], LV[1], 0.0), (0, 0, 1), 1.0, 0.8, 13 if m == "notice" else 14)
    for (u0, u1, v0, v1) in OX["hedges"]:
        zh = zp((u0 + u1) / 2, (v0 + v1) / 2)
        ubox(g, u0, u1, v0, v1, zh, zh + 0.45, 15)
        shrub_row(g, u0, u1, v0, v1, zh + 0.43, 16, 17)
        wall_ring(u0, u1, v0, v1, zh - 0.3, zh + 1.1)
    place("SPBU_OFFICE_FRONT", g, "BUILDINGS_HIGH",
          ["plaster_white_aged", "sign_blue", "spbu_office_glass", "braga_spbu_bni", "braga_spbu_atm", "speaker_white",
           "metal_lamp_paint", "braga_spbu_banner", "metal_box_grey", "barrier_paint_red", "crossing_paint_yellow", "braga_spbu_atm_face",
           "braga_spbu_oil_sign", "braga_spbu_notice", "braga_spbu_wc", "plaster_grey", "leaf_green", "plant_stem"],
          uv="mixed", props={"source": "user photos 2026-10-04 (office, ATM, banner)", "status": "ESTIMATED",
                             "wall_rings": json.dumps(spbu_walls[-(1 + len(OX["hedges"])):])})

    # back boundary wall (not a building): rough weathered concrete bays in a white column / beam frame, canopy roof on it
    BW = SP["back_wall"]
    g = new_geo()
    v0w = Lv + BW["v_offset"]
    nb = max(1, round(Lu / BW["bay_m"]))
    for k in range(nb):
        ua, ub = Lu * k / nb, Lu * (k + 1) / nb
        za, zb = zp(ua, v0w) - 0.3, zp(ub, v0w) - 0.3
        zt = max(za, zb) + 0.3 + BW["h"]
        ubox(g, ua, ub, v0w, v0w + BW["t"], min(za, zb), zt, 1)                          # wall body (back side plain)
        mid = lw((ua + ub) / 2, v0w - 0.01)
        zbot = min(za, zb) + 0.3
        photo_quad(g, (mid[0], mid[1], (zbot + zt) / 2), (LU[0], LU[1], 0.0),
                   (0, 0, 1), ub - ua, zt - zbot, 0)
        for uu in (ua, ub):                                                              # white columns
            ubox(g, uu - 0.18, uu + 0.18, v0w - 0.12, v0w + BW["t"], zbot - 0.3, zt + 0.1, 2)
        ubox(g, ua, ub, v0w - 0.1, v0w + BW["t"], zt - 0.18, zt + 0.1, 2)              # top beam
        ubox(g, ua, ub, v0w - 0.1, v0w + BW["t"], zbot + BW["beam_z"] - 0.12, zbot + BW["beam_z"] + 0.06, 2)
    wall_ring(0.0, Lu, v0w - 0.12, v0w + BW["t"], zp(0, v0w) - 0.5, zp(0, v0w) + BW["h"])
    # Dex tank, LPG cage (red top, white bars), kiosk, blue signs, lane sign on a striped pole, info board, Bright Gas post
    dt = SP["dex_tank"]
    zt_ = zp(*dt["uv"])
    p0, p1 = LF((dt["uv"][0] - dt["len"] / 2, dt["uv"][1], zt_ + 0.4 + dt["r"])), LF((dt["uv"][0] + dt["len"] / 2, dt["uv"][1], zt_ + 0.4 + dt["r"]))
    extend(g, tube([p0, p1], dt["r"], 20, 0), 3)
    for su in (-0.3, 0.3):
        ubox(g, dt["uv"][0] + su * dt["len"] - 0.1, dt["uv"][0] + su * dt["len"] + 0.1, dt["uv"][1] - 0.4, dt["uv"][1] + 0.4,
             zt_, zt_ + 0.45, 4)
    tm = lw(dt["uv"][0], dt["uv"][1] - dt["r"] - 0.01)
    photo_quad(g, (tm[0], tm[1], zt_ + 0.4 + dt["r"]), (LU[0], LU[1], 0.0), (0, 0, 1), dt["len"] * 0.8, dt["r"] * 1.1, 5)
    ubox(g, dt["uv"][0] + dt["len"] / 2 - 0.5, dt["uv"][0] + dt["len"] / 2, dt["uv"][1] - 0.25, dt["uv"][1] + 0.25,
         zt_ + 0.4 + 2 * dt["r"], zt_ + 0.75 + 2 * dt["r"], 3)                                 # pump box on top
    wall_ring(dt["uv"][0] - dt["len"] / 2, dt["uv"][0] + dt["len"] / 2, dt["uv"][1] - dt["r"], dt["uv"][1] + dt["r"],
              zt_ - 0.3, zt_ + 2.0)
    lc = SP["lpg_cage"]
    zl = zp(sum(lc["u"]) / 2, sum(lc["v"]) / 2)
    ubox(g, lc["u"][0], lc["u"][1], lc["v"][0], lc["v"][1], zl, zl + 0.08, 3)
    ubox(g, lc["u"][0] - 0.05, lc["u"][1] + 0.05, lc["v"][0] - 0.05, lc["v"][1] + 0.05, zl + lc["h"], zl + lc["h"] + 0.3, 6)
    k = 0
    while lc["u"][0] + k * 0.12 <= lc["u"][1]:                                           # white bars (front + back)
        uu = lc["u"][0] + k * 0.12
        for vv in lc["v"]:
            ubox(g, uu - 0.015, uu + 0.015, vv - 0.015, vv + 0.015, zl, zl + lc["h"], 3)
        k += 1
    for zz in (0.75, 1.5):
        ubox(g, lc["u"][0], lc["u"][1], lc["v"][0], lc["v"][1], zl + zz, zl + zz + 0.04, 3)
    for zr_ in (0.08, 0.83):                                                             # pink Bright Gas cylinders
        for k in range(8):
            uu = lc["u"][0] + 0.25 + (lc["u"][1] - lc["u"][0] - 0.5) * k / 7
            cylinder(g, *lw(uu, sum(lc["v"]) / 2), zl + zr_, zl + zr_ + 0.6, 0.15, 10, 7)
    for k, mt in enumerate(lc["panels"]):                                                # Bright Gas panels on the front
        uu = lc["u"][0] + (lc["u"][1] - lc["u"][0]) * (k + 0.5) / len(lc["panels"])
        pp = lw(uu, lc["v"][0] - 0.03)
        photo_quad(g, (pp[0], pp[1], zl + 1.35), (LU[0], LU[1], 0.0), (0, 0, 1), (lc["u"][1] - lc["u"][0]) / len(lc["panels"]) - 0.1,
                   0.45, 9 + k)
    wall_ring(lc["u"][0], lc["u"][1], lc["v"][0], lc["v"][1], zl - 0.3, zl + 2.0)
    sign_slots = []
    for sg in SP["signs"]:                                                               # post signs (blue)
        x, y = lw(*sg["uv"])
        zz = zp(*sg["uv"])
        n_ = (LU[0] * sg["facing"][0] + LV[0] * sg["facing"][1], LU[1] * sg["facing"][0] + LV[1] * sg["facing"][1])
        pole_m = 14 if sg.get("striped_pole") else 13
        cylinder(g, x - n_[0] * 0.05, y - n_[1] * 0.05, zz, zz + sg["z"] + sg["h"] / 2, 0.045 if sg.get("striped_pole") else 0.035,
                 8, pole_m)
        sign_slots.append(sg["material"])
        photo_quad(g, (x, y, zz + sg["z"]), (-n_[1], n_[0], 0.0), (0, 0, 1), sg["w"], sg["h"], 15 + len(sign_slots) - 1)
        photo_quad(g, (x - n_[0] * 0.02, y - n_[1] * 0.02, zz + sg["z"]), (n_[1], -n_[0], 0.0), (0, 0, 1), sg["w"], sg["h"], 13)
    place("SPBU_YARD", g, "BUILDINGS_HIGH",
          [BW["photo_material"], BW["material"], "plaster_white_aged", "speaker_white", "metal_lamp_paint", SP["dex_tank"]["material"],
           "barrier_paint_red", "lpg_pink", "sign_blue"] + lc["panels"] + ["shutter_metal", "metal_lamp_paint", "curb_painted"]
          + sign_slots,
          uv="mixed", props={"source": "user_spbu_back_wall.webp + SV screenshots", "status": "ESTIMATED",
                             "wall_rings": json.dumps(spbu_walls[-3:])})

    # Pertamina Enduro Express booth (user photo 2026-10-04): open-front white booth, red / blue bands, top sign,
    # red menu column + nitrogen machine on the left pillar, compressor inside, blue chevron floor, 2 standing boards
    ko = SP["kiosk"]
    (ku0, ku1), (kv0, kv1) = ko["u"], ko["v"]
    zk = zp((ku0 + ku1) / 2, (kv0 + kv1) / 2)
    h_ = ko["h"]
    pw = ko["pillar_w"]
    g = new_geo()
    ubox(g, ku0, ku1, kv0, kv1, zk - 0.3, zk + 0.12, 0)                                 # floor slab (white tiles)
    ubox(g, ku0, ku1, kv1 - 0.12, kv1, zk, zk + h_, 0)                                  # back wall
    for (a_, b_) in ((ku0, ku0 + pw), (ku1 - pw, ku1)):                                 # side pillars
        ubox(g, a_, b_, kv0, kv1, zk, zk + h_, 0)
        for (z0, z1, m) in ((0.55, 0.68, 1), (0.68, 0.8, 2)):                          # red + blue bands
            ubox(g, a_ - 0.01, b_ + 0.01, kv0 - 0.01, kv1 + 0.01, zk + z0, zk + z1, m)
    ubox(g, ku0 - 0.12, ku1 + 0.12, kv0 - 0.25, kv1 + 0.1, zk + h_, zk + h_ + 0.12, 0)   # roof slab
    ubox(g, ku0, ku1, kv0 - 0.02, kv0 + 0.12, zk + h_ - 0.55, zk + h_, 0)                # fascia
    for (z0, z1, m) in ((h_ - 0.55, h_ - 0.42, 2), (h_ - 0.18, h_ - 0.02, 1)):
        ubox(g, ku0, ku1, kv0 - 0.03, kv0, zk + z0, zk + z1, m)

    def fq(u_, z_, w_, hh, m_, d_=0.04):                                               # quad on the front (faces -v)
        x_, y_ = lw(u_, kv0 - d_)
        photo_quad(g, (x_, y_, zk + z_), (LU[0], LU[1], 0.0), (0, 0, 1), w_, hh, m_)
    fq((ku0 + ku1) / 2, h_ - 0.3, 1.25, 0.5, 3, 0.05)                                   # top sign
    fq(ku0 + pw / 2, h_ - 0.95, pw - 0.1, 0.85, 4)                                      # menu column
    fq(ku0 + pw / 2, 1.2, pw - 0.25, 0.55, 5)                                           # nitrogen machine face
    ubox(g, ku0 + 0.12, ku0 + pw - 0.12, kv0 - 0.18, kv0, zk + 0.9, zk + 1.5, 6)        # machine box
    fq(ku1 - pw / 2, h_ - 0.95, pw - 0.25, 0.5, 7)                                      # small Enduro poster
    x_, y_ = lw((ku0 + ku1) / 2, kv1 - 0.13)                                           # poster on the back wall
    photo_quad(g, (x_, y_, zk + 1.7), (LU[0], LU[1], 0.0), (0, 0, 1), 1.0, 0.5, 4)
    cylinder(g, *lw(ku0 + pw + 0.35, kv1 - 0.45), zk + 0.12, zk + 0.65, 0.17, 12, 8)     # compressor tank
    ubox(g, ku0 + pw + 0.15, ku0 + pw + 0.6, kv1 - 0.7, kv1 - 0.2, zk + 0.65, zk + 0.9, 8)
    cl = ko["chevron"]                                                                 # blue chevron floor marking
    zc_ = zp((ku0 + ku1) / 2, kv0 - cl[1] / 2) + 0.012
    quad_facing(g, LF(((ku0 + ku1) / 2 - cl[0] / 2, kv0 - cl[1], zc_)), LF(((ku0 + ku1) / 2 + cl[0] / 2, kv0 - cl[1], zc_)),
                LF(((ku0 + ku1) / 2 + cl[0] / 2, kv0 - 0.05, zc_)), LF(((ku0 + ku1) / 2 - cl[0] / 2, kv0 - 0.05, zc_)), (0, 0, 1), 9)
    g["uvs"][-4:] = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for k, bd in enumerate(ko["boards"]):                                              # standing boards
        bu, bv, bwid, bh, kind = bd
        zb = zp(bu, bv)
        if kind == "aframe":
            ubox(g, bu - bwid / 2, bu + bwid / 2, bv - 0.04, bv + 0.04, zb + 0.15, zb + 0.15 + bh, 11)
            for su in (-1, 1):
                ubox(g, bu + su * bwid / 2 - 0.03, bu + su * bwid / 2 + 0.03, bv - 0.25, bv + 0.25, zb, zb + 0.15 + bh, 12)
        else:
            for su in (-1, 1):
                ubox(g, bu + su * (bwid / 2 - 0.05) - 0.025, bu + su * (bwid / 2 - 0.05) + 0.025, bv - 0.02, bv + 0.02, zb, zb + 0.3 + bh, 12)
            ubox(g, bu - bwid / 2, bu + bwid / 2, bv - 0.02, bv + 0.02, zb + 0.3, zb + 0.3 + bh, 11)
        x_, y_ = lw(bu, bv - 0.05)
        photo_quad(g, (x_, y_, zb + (0.15 if kind == "aframe" else 0.3) + bh / 2), (LU[0], LU[1], 0.0), (0, 0, 1), bwid - 0.04, bh - 0.04,
                   13 + k)
    place("SPBU_ENDURO_KIOSK", g, "BUILDINGS_HIGH",
          ["speaker_white", "barrier_paint_red", "sign_blue", "braga_spbu_enduro_top", "braga_spbu_enduro_menu",
           "braga_spbu_enduro_nitro", "metal_box_grey", "braga_spbu_enduro_poster", "crossing_paint_black", "spbu_chevron_blue",
           "concrete", "speaker_white", "metal_lamp_paint", "braga_spbu_board_nitro1", "braga_spbu_board_nitro2"],
          uv="mixed", props={"source": "user photo 2026-10-04 (Pertamina Enduro Express booth)", "status": "ESTIMATED size"})
    for (a_, b_) in ((ku0, ku0 + pw), (ku1 - pw, ku1)):
        wall_ring(a_, b_, kv0, kv1, zk - 0.3, zk + h_)
    wall_ring(ku0, ku1, kv1 - 0.12, kv1, zk - 0.3, zk + h_)

    # yard clutter + greenery (user night / day photos): parking bays along the wall, potted plants at the island ends,
    # shrub beds, red fire-extinguisher trolleys, cones, red plastic chairs, parked motorbike stand-ins
    YD = SP["yard"]
    g = new_geo()
    for (u0, u1, v0, v1) in YD["parking_rows"]:                                      # white bay lines
        k = 0
        while u0 + k * YD["bay_w"] <= u1 + 1e-6:
            uu = u0 + k * YD["bay_w"]
            zz = zp(uu, (v0 + v1) / 2) + 0.007
            quad_facing(g, LF((uu - 0.06, v0, zz)), LF((uu + 0.06, v0, zz)), LF((uu + 0.06, v1, zz)), LF((uu - 0.06, v1, zz)), (0, 0, 1), 0)
            k += 1
        zz = zp((u0 + u1) / 2, v0) + 0.007
        quad_facing(g, LF((u0, v0 - 0.06, zz)), LF((u1, v0 - 0.06, zz)), LF((u1, v0 + 0.06, zz)), LF((u0, v0 + 0.06, zz)), (0, 0, 1), 0)
    for (pu, pv, r_) in YD["pots"]:                                                  # potted plants
        zz = zp(pu, pv)
        cylinder(g, *lw(pu, pv), zz, zz + 0.35, r_, 10, 1, r_top=r_ * 1.15)
        shrub_at(g, *lw(pu, pv), zz + 0.33, r_ * 1.1, 2, 8)
    for (u0, u1, v0, v1) in YD["shrub_beds"]:                                         # brick-edged beds with shrubs
        zz = zp((u0 + u1) / 2, (v0 + v1) / 2)
        ubox(g, u0, u1, v0, v1, zz - 0.2, zz + 0.4, 3)
        shrub_row(g, u0, u1, v0, v1, zz + 0.38, 2, 8)
        wall_ring(u0, u1, v0, v1, zz - 0.3, zz + 1.0)
    for (pu, pv) in YD["extinguishers"]:                                              # APAR trolley
        zz = zp(pu, pv)
        cylinder(g, *lw(pu, pv), zz + 0.15, zz + 0.95, 0.16, 10, 4)
        ubox(g, pu - 0.2, pu + 0.2, pv - 0.25, pv + 0.25, zz, zz + 0.12, 5)
    for (pu, pv) in YD["cones"]:
        zz = zp(pu, pv)
        ubox(g, pu - 0.18, pu + 0.18, pv - 0.18, pv + 0.18, zz, zz + 0.03, 6)
        cylinder(g, *lw(pu, pv), zz + 0.03, zz + 0.7, 0.13, 10, 7, r_top=0.02)
    for (pu, pv) in YD["chairs"]:                                                    # red plastic stool + chair back
        zz = zp(pu, pv)
        ubox(g, pu - 0.2, pu + 0.2, pv - 0.2, pv + 0.2, zz + 0.4, zz + 0.45, 4)
        for su in (-0.17, 0.17):
            for sv in (-0.17, 0.17):
                ubox(g, pu + su - 0.02, pu + su + 0.02, pv + sv - 0.02, pv + sv + 0.02, zz, zz + 0.4, 4)
    for (pu, pv, yaw) in YD["motorbikes"]:                                            # parked scooter stand-ins
        zz = zp(pu, pv)
        c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        to_m = lambda q, pu=pu, pv=pv, c_=c_, s_=s_, zz=zz: LF((pu + q[0] * c_ - q[1] * s_, pv + q[0] * s_ + q[1] * c_, zz + q[2]))
        body_ = (4, 6, 5, 1)[int(abs(pu * 7 + pv * 3)) % 4]                    # red / white / black / grey
        scooter(g, to_m, body_, 5, 1)
    for (pu, pv, yaw) in YD.get("queue_bikes", []):                               # queue at the pumps (SV 2026 inside)
        zz = zp(pu, pv)
        c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        to_m = lambda q, pu=pu, pv=pv, c_=c_, s_=s_, zz=zz: LF((pu + q[0] * c_ - q[1] * s_, pv + q[0] * s_ + q[1] * c_, zz + q[2]))
        scooter(g, to_m, (5, 4, 6, 1)[int(abs(pu * 5 + pv)) % 4], 5, 1)
    for (pu, pv) in YD.get("queue_posts", []):                                     # red queue posts + chain
        zz = zp(pu, pv)
        cylinder(g, *lw(pu, pv), zz, zz + 0.05, 0.2, 12, 4)
        cylinder(g, *lw(pu, pv), zz + 0.05, zz + 0.95, 0.03, 8, 4)
    place("SPBU_YARD_PROPS", g, "STREET_FURNITURE",
          ["road_paint_white", "plaster_grey", "leaf_green", "plinth_brick", "barrier_paint_red", "crossing_paint_black",
           "speaker_white", "crossing_paint_yellow", "plant_stem"], uv="mixed",
          props={"source": "user photos 2026-10-04 (SPBU day + night)", "status": "PATTERN (positions ESTIMATED)",
                 "wall_rings": json.dumps(spbu_walls[-(len(YD["shrub_beds"]) + 1):])})

    # price pylon: the user's photo of the whole face (logo, 34-40127, price panel, banner) on both sides
    py = SP["pylon"]                                        # modelled price pylon (user photos 97-99)
    px, py_ = lw(*py["uv"])
    zpy = zp(*py["uv"])
    nx_, ny_ = -LV[0], -LV[1]                               # faces Naripan (south) and the lot (north)
    rx_, ry_ = -ny_, nx_
    to_p = lambda q: (px + rx_ * q[0] + nx_ * q[1], py_ + ry_ * q[0] + ny_ * q[1], zpy + q[2])
    W_, D_, H_ = py["w"], py["d"], py["h"]
    zr0, zr1 = py["red_z"]
    PSL = ["speaker_white", "crossing_paint_black", "sign_red", "pertamina_logo_red", "pertamina_logo_blue", "pertamina_logo_green",
           "braga_spbu_pyl_name", "braga_spbu_masuk", "concrete"]
    PSL += [f"braga_spbu_pyl_lbl_{k}" for k in py["rows"]] + [f"braga_spbu_pyl_price_{k}" for k in py["rows"]]
    PSL += ["spbu_pylon_white", "spbu_pylon_red"]                # own (back-lit at night) panel materials
    g, gt = new_geo(), new_geo()

    def pyl_quad(gg, u, z, w, h, slot, sd, d):              # panel on face sd (+1 south, -1 north), reads correctly from that side
        c = to_p((u * sd, d * sd, z))
        photo_quad(gg, c, (rx_ * sd, ry_ * sd, 0.0), (0, 0, 1), w, h, slot)

    box(g, -W_ / 2, W_ / 2, -D_ / 2, D_ / 2, -0.3, H_, 0, xf=to_p)                                   # white column
    box(g, -W_ / 2 - 0.06, W_ / 2 + 0.06, -D_ / 2 - 0.06, D_ / 2 + 0.06, -0.3, 0.35, 8, xf=to_p)     # grey base
    box(g, -W_ / 2 + 0.08, W_ / 2 - 0.08, -D_ / 2 - 0.03, D_ / 2 + 0.03, zr0, zr1, PSL.index("spbu_pylon_red"), xf=to_p)
    box(g, -W_ / 2 + 0.08, W_ / 2 - 0.08, -D_ / 2 - 0.03, D_ / 2 + 0.03, zr1 + 0.1, H_ - 0.1, PSL.index("spbu_pylon_white"), xf=to_p)
    box(g, -W_ / 2 + 0.16, W_ / 2 - 0.16, -D_ / 2 - 0.06, D_ / 2 + 0.06, zr0 + 0.1, zr0 + 0.54, 1, xf=to_p)  # running text band
    f0 = D_ / 2 + 0.035
    zl = H_ - 0.95                                          # logo centre; shapes measured on the photo (px, y down)
    logo = ((3, ((130, 28), (197, 28), (217, 77), (150, 77))), (4, ((80, 95), (140, 95), (90, 168), (30, 168))),
            (5, ((142, 97), (217, 97), (205, 145), (130, 145))))
    for sd in (1, -1):
        for slot, pts in logo:
            q = [to_p((((x - 123.5) / 187.0 * 1.4) * sd, (f0 + 0.004) * sd, zl + (99.0 - y) / 142.0 * 1.05)) for x, y in pts]
            quad_facing(g, *q, (nx_ * sd, ny_ * sd, 0.0), slot)
        pyl_quad(g, 0.0, zr1 + 0.75, 1.8, 0.9, 6, sd, f0 + 0.002)
        for k in range(len(py["rows"])):                    # label + black LED price box per fuel
            zc = zr1 - 0.46 - k * 0.72
            pyl_quad(g, -0.42, zc, 1.16, 0.58, 9 + k, sd, f0 + 0.002)
            ua, ub = sorted((0.24 * sd, 0.96 * sd))               # price box on this face only (right side seen from it)
            da, db = sorted(((D_ / 2 - 0.02) * sd, (D_ / 2 + 0.06) * sd))
            box(g, ua, ub, da, db, zc - 0.24, zc + 0.24, 1, xf=to_p)
            pyl_quad(g, 0.6, zc, 0.68, 0.42, 9 + len(py["rows"]) + k, sd, D_ / 2 + 0.062)
        pyl_quad(gt, 0.0, zr0 + 0.32, W_ - 0.4, 0.38, 0, sd, D_ / 2 + 0.062)
    pyl_quad(g, 0.35, 0.62, 1.0, 0.42, 7, 1, D_ / 2 + 0.065)   # MASUK sign at the base (south face)
    place("SPBU_PYLON", g, "SIGNS", PSL, uv="mixed", props={"source": py["source"], "status": "MODELLED, size ESTIMATED", "ac_wall_box": True})
    place("SPBU_PYLON_TICKER", gt, "SIGNS", ["braga_spbu_ticker"], uv="mixed",
          props={"note": "running text: braga_crossing.lua draws a scrolling canvas onto this mesh (txDiffuse)"})

    # Jl. Tamblong stub (not in the AA map): road, sidewalks (entrance gap with rubber humps), lamps
    TB = SP["tamblong"]
    tp = [(nodes[n][0] + TB["x_shift_m"], nodes[n][1]) for n in ways[TB["osm_way"]]["nodes"] if n in nodes]
    tp = sorted(tp, key=lambda q: q[1])
    tl = Line(tp)
    s0 = bisect(lambda s: tl.at(s)[1] - TB["y"][0], 0, tl.length)
    s1 = bisect(lambda s: tl.at(s)[1] - TB["y"][1], 0, tl.length)
    hw = TB["width_m"] / 2
    ent0, ent1 = (lw(Lu, TB["entrance_v"][0])[1], lw(Lu, TB["entrance_v"][1])[1])

    def pad_edge(p):                                                  # nearest point on the lot's Tamblong edge (u = Lu) + pad z
        e = lw(Lu, 0.0)
        v = min(Lv, max(0.0, (p[0] - e[0]) * LV[0] + (p[1] - e[1]) * LV[1]))
        return (*lw(Lu, v), zp(Lu, v) + 0.003)
    g, gs = new_geo(), new_geo()
    n_ = int((s1 - s0) / 2.0)
    for i in range(n_):
        sa, sb = s0 + (s1 - s0) * i / n_, s0 + (s1 - s0) * (i + 1) / n_
        pa, pb = tl.at(sa), tl.at(sb)
        A0, A1 = tl.offset_point(sa, hw), tl.offset_point(sb, hw)
        B0, B1 = tl.offset_point(sa, -hw), tl.offset_point(sb, -hw)
        za = z_aa(*pa) + 0.012                                         # flush with the AA road (5 cm + kerb max made a step, in-game 2026-10-10)
        zb = z_aa(*pb) + 0.012
        lift_ = lambda q: z_aa(*q) + (0.012 if q[1] < TB["y"][0] + 6.0 else 0.035)   # per vertex: AA pavers poked through the
        quad_facing(g, (*A0, lift_(A0)), (*B0, lift_(B0)), (*B1, lift_(B1)), (*A1, lift_(A1)), (0, 0, 1), 0)   # edges (user 2026-12-18)
        for sd in (1, -1):
            if sd < 0 and (pa[1] + pb[1]) / 2 < TB.get("east_walk_from_y", -1e9):
                continue                                              # NE corner: the rounded corner walk (corner_arc) takes over
            o0, o1 = tl.offset_point(sa, sd * hw), tl.offset_point(sb, sd * hw)
            q0, q1 = tl.offset_point(sa, sd * (hw + TB["sidewalk_m"])), tl.offset_point(sb, sd * (hw + TB["sidewalk_m"]))
            gap = sd > 0 and ent0 - 1 < (pa[1] + pb[1]) / 2 < ent1 + 1      # west side (left of travel north) = lot
            if gap:                                                   # driveway: asphalt ramp from the road edge up to the pad edge
                e0, e1 = pad_edge(o0), pad_edge(o1)                   # (no bare-terrain dip between the stub and the lot)
                quad_facing(gs, (*o0, lift_(o0)), (*e0[:2], e0[2]), (*e1[:2], e1[2]), (*o1, lift_(o1)), (0, 0, 1), 3)
                for (g0, g1) in TB["grating_lats"]:                      # flush steel gratings across the ramp
                    if not any(a_ <= (pa[1] + pb[1]) / 2 <= b_ for a_, b_ in TB["grating_y"]):
                        continue

                    def on(o_, zo, e_, lat):
                        f = lat / max(0.5, math.dist(o_, e_[:2]))
                        return (o_[0] + (e_[0] - o_[0]) * f, o_[1] + (e_[1] - o_[1]) * f, zo + (e_[2] - zo) * f + 0.006)
                    quad_facing(gs, on(o0, lift_(o0), e0, g0), on(o0, lift_(o0), e0, g1), on(o1, lift_(o1), e1, g1),
                                on(o1, lift_(o1), e1, g0), (0, 0, 1), 4)
                continue
            zt = kh
            quad_facing(gs, (*o0, za + zt), (*q0, za + zt), (*q1, zb + zt), (*o1, zb + zt), (0, 0, 1), 0)
            if not gap:
                quad_facing(gs, (*o0, za), (*o1, zb), (*o1, zb + kh), (*o0, za + kh), (pa[0] - o0[0], pa[1] - o0[1], 0), 1)
    se0 = bisect(lambda s: tl.at(s)[1] - ent0, 0, tl.length)
    se1 = bisect(lambda s: tl.at(s)[1] - ent1, 0, tl.length)
    for lat in TB.get("hump_lats", []):
        n_ = max(2, int(abs(se1 - se0) / 1.0))
        for i in range(n_):
            sa, sb = se0 + (se1 - se0) * i / n_, se0 + (se1 - se0) * (i + 1) / n_
            p0, p1 = tl.offset_point(sa, hw + lat - 0.15), tl.offset_point(sa, hw + lat + 0.15)
            q0, q1 = tl.offset_point(sb, hw + lat - 0.15), tl.offset_point(sb, hw + lat + 0.15)
            zz = max(z_aa(*p0), z_aa(*q1)) + 0.07
            quad_facing(gs, (*p0, zz + 0.04), (*p1, zz + 0.04), (*q1, zz + 0.04), (*q0, zz + 0.04), (0, 0, 1), 2)
            quad_facing(gs, (*p0, zz - 0.03), (*q0, zz - 0.03), (*q0, zz + 0.04), (*p0, zz + 0.04), (p0[0] - p1[0], p0[1] - p1[1], 0), 2)
            quad_facing(gs, (*p1, zz - 0.03), (*q1, zz - 0.03), (*q1, zz + 0.04), (*p1, zz + 0.04), (p1[0] - p0[0], p1[1] - p0[1], 0), 2)
    place("ROAD_TAMBLONG_STUB", g, "ROAD", ["ROAD_PLACEHOLDER"], props={"source": "OSM " + TB["osm_way"], "status": TB["status"]})
    place("SIDEWALK_TAMBLONG_STUB", gs, "SIDEWALK", ["SIDEWALK_PLACEHOLDER", "KERB_PLACEHOLDER", "crossing_paint_black", "ROAD_PLACEHOLDER",
                                                    "steel_grating"],
          props={"status": TB["status"]})
    sidewalk_geo["SIDEWALK_TAMBLONG_STUB"] = gs
    junction_roads.extend(["SPBU_PAD", "ROAD_TAMBLONG_STUB"])
    s = s0 + 8.0
    k = 0
    while s < s1 - 4:
        for sd in (1, -1):
            q = tl.offset_point(s, sd * (hw + 0.6))
            k += 1
            nrm = tl.normal(s)
            o = create_instance(f"STREET_LAMP_BRAGA_TAMBLONG_{k:02d}", lamp_mesh, COLL["STREET_FURNITURE"],
                                (q[0], q[1], z_aa(*q) + kh), yaw_from_direction(-nrm[0] * sd, -nrm[1] * sd),
                                {"status": "PATTERN (Tamblong stub)"})
            REPORT["objects"][o.name] = {"collection": "STREET_FURNITURE", "triangles": lamp_geo["triangles"]}
        s += TB["lamp_every_m"]
    # fill lights in the aisles (vertical faces: dispenser stickers / signs readable at night, no emissive blow-out)
    fill = []
    for (fu, fv) in SP["fill_lights_uv"]:
        fill.append([*lw(fu, fv), zp(fu, fv) + 2.7])
    fl_ = bpy.data.objects.new("SPBU_FILL_LIGHTS", None)
    COLL["STREET_FURNITURE"].objects.link(fl_)
    fl_["csp_lights"] = json.dumps(fill)
    fl_["csp_light_cfg"] = json.dumps(SP["fill_light"])

    # ---- NARIPAN FRONT: Tamblong east row (photo facades), Hotel New Naripan cover, billboards, palm ----
    NF = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "naripan_front.json"), encoding="utf-8"))
    g = new_geo()
    row_walls, row_mats = [], ["plaster_grey", "roof_flat"]
    off_ = -(hw + TB["sidewalk_m"] + 0.15)                           # east side of the stub (lat < 0)
    import zlib as _zlib
    SHOP_SLOTS = ["wall", "accent", "shutter", "window_glass", "window_lit_warm", "metal_dark", "concrete", "roof", "speaker_white",
                  "paint_green_aged", "graffiti_tags", "sign_red", "plaster_white_aged"]
    for f in NF["tamblong_row"]:
        # modelled shophouse (user 2026-10-05: real 3D, worn, lit windows at night - not photo panels)
        sa_ = bisect(lambda s: tl.at(s)[1] - f["y"][0], 0, tl.length)
        sb_ = bisect(lambda s: tl.at(s)[1] - f["y"][1], 0, tl.length)
        of_ = off_ + f.get("out_m", 0.0)                              # out_m: face stands forward (covers the AA box w513238301)
        A0, A1 = tl.offset_point(sa_, of_), tl.offset_point(sb_, of_)
        B0, B1 = tl.offset_point(sa_, of_ - f["depth"]), tl.offset_point(sb_, of_ - f["depth"])
        gz = min(z_aa(*A0), z_aa(*A1)) - 0.05
        L = math.dist(A0, A1)
        ux, uy = (A1[0] - A0[0]) / L, (A1[1] - A0[1]) / L             # u: south -> north along the face
        nx_, ny_ = -uy, ux
        if nx_ > 0:
            nx_, ny_ = -nx_, -ny_                                      # d: outward = west (toward the road)
        xf = lambda q, A0=A0, ux=ux, uy=uy, nx_=nx_, ny_=ny_, gz=gz: (A0[0] + ux * q[0] + nx_ * q[1], A0[1] + uy * q[0] + ny_ * q[1], gz + q[2])
        g = new_geo()
        S_ = {n: i for i, n in enumerate(SHOP_SLOTS)}
        H = f["h"]
        st = f["style"]

        def bx(u0, u1, d0, d1, z0, z1, slot):
            box(g, u0, u1, d0, d1, z0, z1, S_[slot], xf=xf)

        def window(u0, u1, z0, z1, hood=0.0, key=""):
            lit = (_zlib.crc32(f"{f['name']}{key}{u0:.1f}{z0:.1f}".encode()) % 100) < f.get("lit_pct", 30)
            bx(u0, u1, 0.0, 0.03, z0, z1, "window_lit_warm" if lit else "window_glass")
            for (a, b_, c, d) in ((u0 - 0.06, u1 + 0.06, z1, z1 + 0.06), (u0 - 0.06, u1 + 0.06, z0 - 0.06, z0),
                                  (u0 - 0.06, u0, z0, z1), (u1, u1 + 0.06, z0, z1)):
                bx(a, b_, 0.0, 0.07, c, d, "metal_dark")
            n_ = max(1, int((u1 - u0) / 0.55))
            for k in range(1, n_):                                     # mullions / grille bars
                um = u0 + (u1 - u0) * k / n_
                bx(um - 0.02, um + 0.02, 0.0, 0.06, z0, z1, "metal_dark")
            if hood:                                                   # brutalist box hood round the window
                bx(u0 - 0.18, u1 + 0.18, 0.0, hood, z1 + 0.05, z1 + 0.25, "accent")
                bx(u0 - 0.18, u0 - 0.04, 0.0, hood, z0 - 0.2, z1 + 0.05, "accent")
                bx(u1 + 0.04, u1 + 0.18, 0.0, hood, z0 - 0.2, z1 + 0.05, "accent")
                bx(u0 - 0.18, u1 + 0.18, 0.0, hood, z0 - 0.35, z0 - 0.2, "accent")

        def shutter(u0, u1, z1, slot="shutter"):
            bx(u0, u1, 0.0, 0.05, 0.0, z1, slot)
            bx(u0 - 0.05, u1 + 0.05, 0.0, 0.28, z1, z1 + 0.38, "wall")      # roller housing
            for uu in (u0, u1):
                bx(uu - 0.04, uu + 0.04, 0.0, 0.09, 0.0, z1, "metal_dark")   # guide rails

        def win_row(n, z0, z1, w, hood, margin=0.5, key=""):
            for k in range(n):
                uc = margin + (L - 2 * margin) * (k + 0.5) / n
                window(uc - w / 2, uc + w / 2, z0, z1, hood, key)

        bx(0.0, L, -f["depth"], 0.0, -0.5, H, "wall")                  # body
        bx(-0.02, L + 0.02, -0.25, 0.12, H, H + 0.55, "wall")         # parapet / roof edge
        if st in ("hooded_corner", "hooded_dark", "hooded_stained"):
            gfh = 4.1
            if st == "hooded_corner":                                  # 1994 stage 3 (SV 2024 x356 / x366): warteg + boarded doors
                bx(0.3, L - 0.3, 0.0, 0.04, 0.0, 3.6, "wall")
                for k_ in range(2):                                    # white boarded panel doors (south half)
                    u_ = 0.5 + k_ * 1.6
                    bx(u_, u_ + 1.5, 0.0, 0.07, 0.0, 3.3, "plaster_white_aged")
                    bx(u_ + 0.74, u_ + 0.76, 0.0, 0.08, 0.0, 3.3, "metal_dark")
                w0_, w1_ = 3.9, L - 0.6                                # green warteg front: frame, glass, open door, sign board
                bx(w0_, w1_, 0.0, 0.1, 0.0, 0.9, "paint_green_aged")
                for u_ in (w0_, (w0_ + w1_) / 2, w1_ - 0.12):
                    bx(u_, u_ + 0.12, 0.0, 0.12, 0.0, 3.5, "paint_green_aged")
                bx(w0_, w1_, 0.0, 0.12, 3.38, 3.5, "paint_green_aged")
                window(w0_ + 0.15, (w0_ + w1_) / 2 - 0.05, 0.9, 3.3, 0, "g")
                bx((w0_ + w1_) / 2 + 0.15, w1_ - 0.15, -0.6, -0.55, 0.0, 3.3, "window_lit_warm")   # lit room through the door
                bx(w0_ + 0.3, (w0_ + w1_) / 2 - 0.2, 0.0, 0.16, 2.2, 3.1, "sign_red")             # WARTEG board
                tv_, tf_ = txt3d("WARTEG", 0.42, 0.03, None)
                uc_ = (w0_ + (w0_ + w1_) / 2) / 2 + 0.95
                for flip_ in (False, True):                            # letters, both windings
                    add(g, [xf((uc_ - v[0], 0.16 + v[2], 2.45 + v[1])) for v in tv_],
                        [tuple(reversed(fc)) if flip_ else tuple(fc) for fc in tf_], S_["plaster_white_aged"])
                for k_, (u_, z_, w_, h_) in enumerate(((1.0, 5.4, 2.6, 1.6), (L - 3.2, 5.6, 2.4, 1.4), (L * 0.45, 8.9, 2.2, 1.2))):
                    bx(u_, u_ + w_, 0.0, 0.012, z_, z_ + h_, "graffiti_tags")   # spray murals on the upper wall
            else:
                shutter(0.35, L - 0.35, 3.5)
            bx(-0.02, L + 0.02, 0.0, 0.75, gfh - 0.25, gfh + 0.15, "accent")      # canopy band
            for k, z0 in enumerate((gfh + 1.0, gfh + 4.4)):
                if z0 + 1.5 < H - 0.3:
                    win_row(f.get("windows", 3), z0, z0 + 1.5, 0.9, 0.6, 0.6, f"f{k}")
                    if st == "hooded_corner":                          # jalousie louvres in front of the glass (abandoned block)
                        nw_ = f.get("windows", 3)
                        for kw_ in range(nw_):
                            uc_ = 0.6 + (L - 1.2) * (kw_ + 0.5) / nw_
                            zz_ = z0 + 0.06
                            while zz_ < z0 + 1.45:
                                bx(uc_ - 0.43, uc_ + 0.43, 0.08, 0.14, zz_, zz_ + 0.07, "concrete")
                                zz_ += 0.13
            if st == "hooded_dark":
                nw_ = f.get("windows", 3)
                for k in (1, 2):                                        # AC units between the 1st floor window hoods
                    uu = 0.6 + (L - 1.2) * k / nw_
                    bx(uu - 0.38, uu + 0.38, 0.0, 0.3, gfh + 1.35, gfh + 1.85, "speaker_white")
                    bx(uu - 0.3, uu + 0.3, 0.3, 0.32, gfh + 1.42, gfh + 1.78, "metal_dark")     # fan grille
        elif st == "balcony":
            shutter(0.35, L - 0.35, 3.4)
            bx(-0.02, L + 0.02, 0.0, 0.6, 3.7, 4.0, "concrete")
            for k, zf in enumerate((4.0, 7.4)):
                bx(0.0, L, 0.0, 0.95, zf, zf + 0.18, "concrete")          # balcony slab
                bx(0.0, L, 0.8, 0.95, zf + 0.18, zf + 1.15, "accent")     # solid parapet
                window(0.5, L - 0.5, zf + 1.25, zf + 2.85, 0, f"b{k}")
            win_row(2, 10.9, 11.8 if H > 12 else 11.5, 2.4, 0.0, 0.6, "t")
        elif st == "roofed":
            shutter(0.3, L - 0.3, 3.1, "shutter")
            for uu in (L * 0.25, L * 0.5, L * 0.75):
                window(uu - 0.5, uu + 0.5, 3.45, 3.9, 0, "s")
            bx(0.0, L, 0.0, 0.7, 4.1, 4.3, "concrete")                   # 1st floor balcony
            for k in range(int(L / 0.18)):
                uu = 0.1 + k * 0.18
                bx(uu - 0.02, uu + 0.02, 0.62, 0.66, 4.3, 5.25, "speaker_white")
            bx(0.0, L, 0.6, 0.68, 5.2, 5.28, "speaker_white")
            win_row(3, 5.0, 6.7, 1.3, 0.0, 0.5, "1")
            win_row(3, 7.4, 8.6, 1.3, 0.0, 0.5, "2")
            r0, r1 = (H - 0.6, -0.5), (H - 1.5, 1.6)                  # brown tin roof sloping to the street
            add(g, [xf((-0.1, r0[1], r0[0])), xf((L + 0.1, r0[1], r0[0])), xf((L + 0.1, r1[1], r1[0])), xf((-0.1, r1[1], r1[0]))],
                [(0, 1, 2, 3), (3, 2, 1, 0)], S_["roof"])
        elif st == "green_ribbon":
            bx(0.3, L * 0.52, 0.0, 0.03, 0.0, 3.4, "metal_dark")         # open carport (dark)
            for uu in (0.15, L * 0.52 + 0.1, L - 0.25):
                bx(uu - 0.2, uu + 0.2, 0.0, 0.3, 0.0, 3.6, "paint_green_aged")
            for k in range(int((L * 0.45 - 0.6) / 0.12)):               # green gate bars
                uu = L * 0.52 + 0.4 + k * 0.12
                bx(uu - 0.02, uu + 0.02, 0.0, 0.06, 0.1, 2.6, "paint_green_aged")
            bx(L * 0.52 + 0.3, L - 0.45, 0.0, 0.06, 2.55, 2.65, "paint_green_aged")
            bx(-0.05, L + 0.05, 0.0, 0.6, 3.6, 3.95, "paint_green_aged")  # green canopy band
            for k, zf in enumerate((4.6, 8.2)):
                for (u0, u1) in ((0.4, L / 2 - 0.2), (L / 2 + 0.2, L - 0.4)):
                    window(u0, u1, zf + 0.9, zf + 2.9, 0, f"r{k}")
                bx(-0.02, L + 0.02, 0.0, 0.35, zf + 0.45, zf + 0.85, "accent")   # spandrel band
            win_row(2, 12.6, 13.6, 2.6, 0.0, 0.5, "t")
            for (u0, u1) in ((0.6, L / 2 - 0.4), (L / 2 + 0.4, L - 0.6)):     # roof skylight frames
                bx(u0, u1, -1.5, -0.2, H + 0.55, H + 1.0, "metal_dark")
        slots = [f["wall"], f["accent"], f["shutter"], "window_glass", "window_lit_warm", "metal_dark", "concrete",
                 f.get("roof", "roof_flat"), "speaker_white", "paint_green_aged", "graffiti_tags", "sign_red", "plaster_white_aged"]
        place("NARIPAN_FRONT_" + f["name"], g, "BUILDINGS_HIGH", slots,
              props={"source": "user SV screenshots (36 / 38 Jl. Tamblong, front photos 2026-10-05)", "status": "MODELLED, sizes ESTIMATED"})
        ring = [A0, B0, B1, A1] if signed_area([A0, B0, B1, A1]) > 0 else [A1, B1, B0, A0]
        wspec = {"bearing_range": [0, 360], "min_edge_m": 2.0, "bay_m": 99, "floors": [], "pilaster": None,
                 "cornices_z": [4.1, 7.5, 10.9]}
        dec = facade_generator.weathering_geometry(ring, gz, H, wspec, {"base_m": 1.3, "streaks_m": 1.8, "sill_streaks_m": 0.6,
                                                                         "soot_m": 1.4, "blotches_per_10m": 3.0},
                                                   seed=_zlib.crc32(f["name"].encode()) % 997)
        if dec:
            dslots = list(facade_generator.SLOTS)
            place("NARIPAN_FRONT_" + f["name"] + "_GRIME", merge(dec), "BUILDINGS_HIGH", dslots, uv="keep",
                  props={"note": "alpha-blended grime decals"})
        row_walls.append([[list(A0), list(B0), list(B1), list(A1)], gz - 0.5, gz + 6.0])
    # ---- Naripan x Tamblong NE corner: rounded corner (user 2026-10-10: "harusnya melengkung", don't eat the walk).
    # Bezier from the west end of NRP_CORNER_A_SIDE (Naripan face) to the south end of TAMBLONG_A_CORNER (Tamblong face) ----
    CA = NF.get("corner_arc")
    if CA:
        import braga_row_buildings as brb_c
        side_ = next(b for b in json.load(open(os.path.join(ROOT, "data", "braga_crossing", "braga_row.json"), encoding="utf-8"))["buildings"]
                     if b["name"] == CA["naripan_lot"])
        Nn_ = (side_["N"][0] / math.hypot(*side_["N"]), side_["N"][1] / math.hypot(*side_["N"]))
        Un_ = (Nn_[1], -Nn_[0])                                        # runs west along the Naripan face
        W_ = (side_["A"][0] + Un_[0] * side_["length"], side_["A"][1] + Un_[1] * side_["length"])
        sT_ = bisect(lambda s: tl.at(s)[1] - NF["tamblong_row"][0]["y"][0], 0, tl.length)
        T_ = tl.offset_point(sT_, off_ + NF["tamblong_row"][0].get("out_m", 0.0))
        T2_ = tl.offset_point(sT_ + 1.0, off_ + NF["tamblong_row"][0].get("out_m", 0.0))
        tT_ = ((T2_[0] - T_[0]) / math.dist(T_, T2_), (T2_[1] - T_[1]) / math.dist(T_, T2_))   # north along Tamblong
        k_ = 0.55 * math.dist(W_, T_)
        P_ = [W_, (W_[0] + Un_[0] * k_, W_[1] + Un_[1] * k_), (T_[0] - tT_[0] * k_, T_[1] - tT_[1] * k_), T_]
        bez = lambda t: tuple((1 - t) ** 3 * P_[0][i] + 3 * (1 - t) ** 2 * t * P_[1][i] + 3 * (1 - t) * t ** 2 * P_[2][i] + t ** 3 * P_[3][i]
                              for i in range(2))
        nseg = CA.get("segments", 9)
        pts = [bez(i / nseg) for i in range(nseg + 1)]
        H_ = CA["h"]
        gzc = min(z_aa(*p) for p in pts) - 0.05
        F0 = None
        for i in range(nseg):
            a_, b_ = pts[i], pts[i + 1]
            Ls_ = math.dist(a_, b_)
            t_ = ((b_[0] - a_[0]) / Ls_, (b_[1] - a_[1]) / Ls_)
            Fs = brb_c.Fac(a_, (-t_[1], t_[0]), gzc, g=F0.g if F0 else None, slots=F0.slots if F0 else None,
                           name="NRP_CORNER_ARC", lit_pct=40)
            F0 = F0 or Fs
            assert abs(Fs.U[0] - t_[0]) < 1e-6                         # U runs along the curve, d = outward (street)
            Fs.bx(-0.06, Ls_ + 0.06, -0.3, 0.0, -0.5, H_, CA["wall"])                       # wall
            Fs.bx(-0.06, Ls_ + 0.06, -0.25, 0.12, H_, H_ + 0.55, CA["wall"])                # parapet
            Fs.bx(-0.04, Ls_ + 0.04, 0.0, 0.1, 0.0, 0.45, "paint_green_aged")              # warteg front: base, glass, frames
            Fs.bx(0.04, Ls_ - 0.04, -0.02, 0.02, 0.45, 3.3, "window_lit_warm" if i % 3 else "window_glass")
            Fs.bx(-0.05, 0.05, 0.0, 0.1, 0.0, 3.5, "paint_green_aged")
            Fs.bx(-0.04, Ls_ + 0.04, 0.0, 0.1, 3.3, 3.5, "paint_green_aged")
            if 2 <= i <= nseg - 3:
                Fs.bx(-0.02, Ls_ + 0.02, 0.1, 0.16, 2.45, 3.15, "sign_red")                 # sign board band round the corner
            Fs.bx(-0.08, Ls_ + 0.08, 0.0, 0.75, 3.7, 4.1, "concrete_stained")              # canopy band (follows the curve)
            for f_ in range(int((H_ - 4.6) / 3.2)):                                         # upper floors: window + jalousie
                z0_ = 5.0 + f_ * 3.2
                Fs.bx(0.15, Ls_ - 0.15, -0.02, 0.02, z0_, z0_ + 1.5, "window_glass")
                zz_ = z0_ + 0.06
                while zz_ < z0_ + 1.45:
                    Fs.bx(0.15, Ls_ - 0.15, 0.05, 0.1, zz_, zz_ + 0.06, "concrete")
                    zz_ += 0.13
                Fs.bx(-0.06, Ls_ + 0.06, 0.0, 0.2, z0_ - 0.25, z0_ - 0.1, "concrete_stained")   # sill band
        wk_ = CA.get("walk_m", 2.6)                                    # sidewalk round the corner (the AA junction fillet is road)
        gsw_ = new_geo()
        # walk path runs on past both ends (2 m along Naripan, 4 m along Tamblong) so it overlaps the straight walks: no hole
        wpts = ([(W_[0] - Un_[0] * k, W_[1] - Un_[1] * k) for k in (2.0, 1.0)] + pts +
                [(T_[0] + tT_[0] * k, T_[1] + tT_[1] * k) for k in (1.0, 2.0, 3.0, 4.0)])
        nw_ = len(wpts) - 1
        nrm_ = []
        for i in range(nw_ + 1):
            a_, b_ = wpts[max(0, i - 1)], wpts[min(nw_, i + 1)]
            t_ = ((b_[0] - a_[0]) / math.dist(a_, b_), (b_[1] - a_[1]) / math.dist(a_, b_))
            nrm_.append((-t_[1], t_[0]))
        wkt_ = TB["sidewalk_m"] + 0.15                                  # Tamblong walk: building face to the stub kerb
        wks_ = [wk_ if i <= 2 + nseg // 2 else wkt_ + (wk_ - wkt_) * max(0.0, 1.0 - (i - 2 - nseg // 2) / (nseg / 2))
                for i in range(nw_ + 1)]
        ring_in = [(p[0] - n[0] * 0.3, p[1] - n[1] * 0.3) for p, n in zip(wpts, nrm_)]           # under the wall foot
        ring_out = [(p[0] + n[0] * w, p[1] + n[1] * w) for p, n, w in zip(wpts, nrm_, wks_)]
        ztop_ = [max(z_aa(*o) + 0.15, z_aa(*p) + 0.02) for p, o in zip(wpts, ring_out)]
        for i_, sgn_ in ((0, -1), (nw_, 1)):                           # end caps down into the ground
            tn_ = (nrm_[i_][1], -nrm_[i_][0])
            quad_facing(gsw_, (*ring_in[i_], z_aa(*ring_in[i_]) - 0.3), (*ring_out[i_], z_aa(*ring_out[i_]) - 0.3),
                        (*ring_out[i_], ztop_[i_]), (*ring_in[i_], ztop_[i_]), (-sgn_ * tn_[0], -sgn_ * tn_[1], 0.0), 1)
        for i in range(nw_):
            quad_facing(gsw_, (*ring_in[i], ztop_[i]), (*ring_out[i], ztop_[i]), (*ring_out[i + 1], ztop_[i + 1]),
                        (*ring_in[i + 1], ztop_[i + 1]), (0, 0, 1), 0)
            quad_facing(gsw_, (*ring_out[i], z_aa(*ring_out[i]) - 0.08), (*ring_out[i + 1], z_aa(*ring_out[i + 1]) - 0.08),
                        (*ring_out[i + 1], ztop_[i + 1]), (*ring_out[i], ztop_[i]), (*nrm_[i], 0.0), 1)     # kerb face
        place("SIDEWALK_CORNER_ARC", gsw_, "SIDEWALK", ["SIDEWALK_PLACEHOLDER", "KERB_PLACEHOLDER"], props={"status": "rounded NE corner walk"})
        sidewalk_geo["SIDEWALK_CORNER_ARC"] = gsw_
        inw_ = (-Nn_[0], -Nn_[1])                                      # roof cap: fan from a point inside the block
        Q_ = (W_[0] + inw_[0] * 6.0 - Un_[0] * 2.0, W_[1] + inw_[1] * 6.0 - Un_[1] * 2.0)
        ring_ = [Q_] + pts
        add(F0.g, [(p[0], p[1], gzc + H_) for p in ring_], [tuple(range(len(ring_))), tuple(reversed(range(len(ring_))))],
            F0.S(CA["wall"]))
        place("NARIPAN_FRONT_CORNER_ARC", F0.g, "BUILDINGS_HIGH", F0.slots, uv="mixed",
              props={"source": "SV 2024 x356 / x366 + user 2026-10-10 (rounded corner)", "status": "MODELLED, sizes ESTIMATED"})
        row_walls.append([[list(p) for p in pts] + [list(Q_)], gzc - 0.5, gzc + 6.0])
    if NF.get("signals"):                                            # traffic signals, Naripan junctions (in-game 2026-10-10)
        from braga_geo import traffic_signal
        gsg = new_geo()
        SGS = ["pole_metal", "crossing_paint_black", "signal_lens_red", "signal_lens_amber", "signal_lens_green",
               "signal_lens_off", "speaker_white", "signal_lens_red"]
        msg = dict(zip(("pole", "dark", "red", "amber", "green", "off", "white", "timer"), range(len(SGS))))
        for k_, sg in enumerate(NF["signals"]):
            ax_ = (math.cos(math.radians(sg["arm_deg"])), math.sin(math.radians(sg["arm_deg"])))
            fy_ = (-ax_[1] * sg["face"], ax_[0] * sg["face"])          # head front: arm turned +-90 deg
            z0_ = z_aa(*sg["xy"]) + 0.15
            xf_ = lambda q, P=sg["xy"], ax_=ax_, fy_=fy_, z0_=z0_: (P[0] + ax_[0] * q[0] + fy_[0] * q[1], P[1] + ax_[1] * q[0] + fy_[1] * q[1], z0_ + q[2])
            traffic_signal(gsg, xf_, sg.get("arm_m", 4.5), msg)
        place("TRAFFIC_SIGNALS_NARIPAN", gsg, "STREET_FURNITURE", SGS, uv="mixed", props={"source": "in-game test 2026-10-10 + SV 2024"})
    if row_walls:
        bpy.data.objects["NARIPAN_FRONT_" + NF["tamblong_row"][0]["name"]]["wall_rings"] = json.dumps(row_walls)
    HT = NF["hotel"]
    ring = [nodes[n] for n in ways[HT["osm_way"]]["nodes"][:-1]]
    ring = ring if signed_area(ring) > 0 else ring[::-1]
    ring = facade_generator.inset_ring(ring, -HT["grow_m"])
    gzh = min(z_aa(*p_) for p_ in ring) - 0.1
    hspec = {"bearing_range": [320, 120], "plinth_m": 0.3, "bay_m": 3.4, "min_edge_m": 3.0, "pilaster": None,
             "floors": [{"z": [0.3, 3.8], "window": {"w": 2.6, "h": 2.3, "sill_m": 0.6, "lights": 3}},
                        {"z": [3.8, 7.4], "window": {"w": 2.8, "h": 1.5, "sill_m": 1.1, "lights": 3}},
                        {"z": [7.4, 10.9], "window": {"w": 2.8, "h": 1.5, "sill_m": 1.1, "lights": 3}}],
             "cornices_z": [3.8, 7.4], "cornice_depth_m": 0.35, "cornice_height_m": 0.25}
    facade_generator._LIT = {"fraction": 0.3, "slot": "extra_3", "min_z_m": 3.5}
    geo = facade_generator.part_geometry(ring, gzh, HT["height"], hspec,
                                         roof={"type": "hip", "rise_m": 0.5, "overhang_m": 1.4, "top_inset_m": 4.0})
    facade_generator._LIT = None
    slots = list(facade_generator.SLOTS)
    slots[0] = "plaster_white_aged"
    slots[facade_generator.FRAME] = "metal_dark"
    slots[facade_generator.TILE] = "roof_flat"
    slots[facade_generator.EXTRA3] = "window_lit_warm"
    place("NARIPAN_FRONT_HOTEL", geo, "BUILDINGS_HIGH", slots, uv="keep", props={"source": HT["source"], "status": "ESTIMATED"})
    hd = HT["hedge"]                                                   # low white wall + 3D hedge on the Naripan side
    g = new_geo()
    n_e = max(range(len(ring)), key=lambda i: (ring[i][1] + ring[(i + 1) % len(ring)][1]) / 2)
    pa_, pb_ = ring[n_e], ring[(n_e + 1) % len(ring)]
    ex_, ey_ = pb_[0] - pa_[0], pb_[1] - pa_[1]
    Le_ = math.hypot(ex_, ey_)
    ux_, uy_ = ex_ / Le_, ey_ / Le_
    nx_, ny_ = uy_, -ux_                                               # outward (CCW ring: right of travel)
    k = 0.0
    while k < Le_ - 0.5:
        x_, y_ = pa_[0] + ux_ * k + nx_ * hd["depth"] / 2, pa_[1] + uy_ * k + ny_ * hd["depth"] / 2
        if hd["x"][0] <= x_ <= hd["x"][1]:
            zz = z_aa(x_, y_)
            box(g, -0.6, 0.6, -hd["depth"] / 2, hd["depth"] / 2, 0, hd["wall_h"], 0,
                xf=lambda q, x_=x_, y_=y_, zz=zz: (x_ + q[0] * ux_ + q[1] * nx_, y_ + q[0] * uy_ + q[1] * ny_, zz + q[2]))
            _shrub_seed[0] += 1                                      # LOD1 shrubs: hedge is long (triangle budget)
            extend(g, _shrub((x_, y_, zz + hd["wall_h"] - 0.02), 0.6, SHRUB, "LOD1", seed=_shrub_seed[0], slots={"stem": 2, "leaf": 1}))
        k += 0.9
    place("NARIPAN_FRONT_HOTEL_HEDGE", g, "STREET_FURNITURE", ["plaster_white_aged", "leaf_green", "plant_stem"], uv="mixed",
          props={"source": HT["source"], "status": "PATTERN"})
    g = new_geo()                                                      # Naripan face: vertical sun fins + floor bands
    xfh = lambda q: (pa_[0] + ux_ * q[0] + nx_ * q[1], pa_[1] + uy_ * q[0] + ny_ * q[1], gzh + q[2])   # (sv2024_naripan31)
    u_ = 0.9
    while u_ < Le_ - 0.9:
        box(g, u_ - 0.07, u_ + 0.07, 0.0, 0.55, 3.8, 10.6, 0, xf=xfh)
        u_ += 1.7
    for zb_ in (3.65, 7.25):
        box(g, -0.3, Le_ + 0.3, 0.0, 0.6, zb_, zb_ + 0.3, 0, xf=xfh)
    box(g, -0.3, Le_ + 0.3, 0.0, 0.35, 0.0, 0.35, 1, xf=xfh)                                     # dark plinth
    place("NARIPAN_FRONT_HOTEL_FINS", g, "BUILDINGS_HIGH", ["plaster_white_aged", "concrete_stained"], uv="mixed",
          props={"source": HT["source"], "status": "MODELLED, spacing ESTIMATED"})
    TN = NF.get("the_naripan")
    if TN:
        # THE NARIPAN hotel (OSM w513238293, west of the SPBU; covers the AA box): cream 4-storey, red-tile pent roofs over
        # the ground and 1st floors, white balconies, blue glass bay on the SE corner, deep white roof fascia, ACs; low
        # stone garden wall with the maroon logo + 'THE NARIPAN' letters and cacti (SV x276 / x300 2024; user 2026-12-18)
        ring = [nodes[n] for n in ways[TN["osm_way"]]["nodes"][:-1]]
        ring = ring if signed_area(ring) > 0 else ring[::-1]
        ring = facade_generator.inset_ring(ring, -TN["grow_m"])
        gz = min(z_aa(*p_) for p_ in ring) - 0.1
        HS = ["plaster_cream_aged", "roof_tile_red", "window_frame_dark_wood", "window_glass", "window_lit_warm",
              "glass_curtain_blue", "paint_white_iron", "speaker_white", "metal_dark", "stone_batukali", "awning_maroon",
              "leaf_green", "roof_flat", "turf_green"]
        S = {n_: i for i, n_ in enumerate(HS)}
        g = new_geo()
        FZ = TN["floors_z"]
        Ht = FZ[-1]
        n_ = len(ring)
        add(g, [(x, y, gz - 0.5) for x, y in ring] + [(x, y, gz + Ht) for x, y in ring],
            [(i, (i + 1) % n_, n_ + (i + 1) % n_, n_ + i) for i in range(n_)] + [tuple(range(n_, 2 * n_))], S["plaster_cream_aged"])
        mid_ = ((ring[0][0] + ring[1][0]) / 2, (ring[0][1] + ring[1][1]) / 2)
        loop_ = [mid_] + ring[1:] + [ring[0], mid_]                     # closed path for the swept bands (CCW: left = in)
        sweep_miter(g, loop_, [(0.1, gz + FZ[1] - 0.15), (-1.3, gz + FZ[1] - 0.15), (-1.3, gz + FZ[1] + 1.0), (-1.1, gz + FZ[1] + 1.0),
                               (-1.1, gz + FZ[1] + 0.1), (0.1, gz + FZ[1] + 0.1)], S["paint_white_iron"])   # wrap balcony, solid parapet
        for zp_ in FZ[2:4]:                                            # steep red-tile skirts, brown fascia, white soffit
            sweep_miter(g, loop_, [(0.1, gz + zp_ + 2.0), (-1.7, gz + zp_ + 0.55), (-1.7, gz + zp_ + 0.2), (0.1, gz + zp_ + 0.2)],
                        [S["roof_tile_red"], S["window_frame_dark_wood"], S["paint_white_iron"], S["plaster_cream_aged"]])
        sweep_miter(g, loop_, [(0.1, gz + Ht - 0.4), (-1.1, gz + Ht - 0.4), (-1.1, gz + Ht + 0.6), (0.4, gz + Ht + 0.6),
                               (0.4, gz + Ht + 0.3), (0.1, gz + Ht + 0.3)], S["paint_white_iron"])   # deep roof fascia
        lit_ = lambda key: (zlib.crc32(key.encode()) % 100) < 30
        front_ = min(range(n_), key=lambda i: (ring[i][1] + ring[(i + 1) % n_][1]) / 2)   # Naripan face (south)
        for e in range(n_):
            A_, B_ = ring[e], ring[(e + 1) % n_]
            L_ = math.dist(A_, B_)
            if L_ < 3.0:
                continue
            t_ = ((B_[0] - A_[0]) / L_, (B_[1] - A_[1]) / L_)
            o_ = (t_[1], -t_[0])                                       # outward (CCW: right of travel)
            xf = lambda q, A_=A_, t_=t_, o_=o_: (A_[0] + t_[0] * q[0] + o_[0] * q[1], A_[1] + t_[1] * q[0] + o_[1] * q[1], gz + q[2])
            bx = lambda u0, u1, d0, d1, z0, z1, m, xf=xf: box(g, u0, u1, d0, d1, z0, z1, S[m], xf=xf)
            is_front = e == front_
            bay_u1 = L_ - 0.4 if is_front else L_                      # glass bay: east end of the front
            bay_u0 = bay_u1 - TN["glass_bay_m"] if is_front else L_
            nb_ = max(1, int((bay_u0 - 1.0) / 3.1))
            for k in range(1, len(FZ) - 1):                            # upper floors: framed windows, sills, ACs
                z0_ = FZ[k] + (1.05 if k < 3 else 0.9)
                for b in range(nb_):
                    uc = 1.0 + (bay_u0 - 2.0) * (b + 0.5) / nb_
                    w2 = 0.85
                    bx(uc - w2, uc + w2, -0.02, 0.02, z0_, z0_ + 1.5, "window_lit_warm" if lit_(f"TN{e}{k}{b}") else "window_glass")
                    for (a0, a1, c0, c1) in ((uc - w2 - 0.08, uc + w2 + 0.08, z0_ + 1.5, z0_ + 1.58), (uc - w2 - 0.08, uc - w2, z0_, z0_ + 1.5),
                                             (uc + w2, uc + w2 + 0.08, z0_, z0_ + 1.5), (uc - 0.03, uc + 0.03, z0_, z0_ + 1.5),
                                             (uc - w2, uc + w2, z0_ + 1.05, z0_ + 1.1)):
                        bx(a0, a1, 0.0, 0.08, c0, c1, "window_frame_dark_wood")
                    bx(uc - w2 - 0.12, uc + w2 + 0.12, 0.0, 0.16, z0_ - 0.1, z0_, "paint_white_iron")       # sill
                    if not is_front and (b + k + e) % 3 == 0:          # split AC under the window
                        bx(uc - 0.4, uc + 0.4, 0.0, 0.3, z0_ - 0.75, z0_ - 0.2, "speaker_white")
                        bx(uc - 0.3, uc + 0.15, 0.3, 0.32, z0_ - 0.68, z0_ - 0.27, "metal_dark")
            if is_front:                                               # ground floor: lobby glass + piers
                for b in range(nb_):
                    uc = 1.0 + (bay_u0 - 2.0) * (b + 0.5) / nb_
                    bx(uc - 1.2, uc + 1.2, -0.02, 0.02, 0.3, 3.4, "window_lit_warm" if b % 2 else "window_glass")
                    for uu in (uc - 1.2, uc, uc + 1.2):
                        bx(uu - 0.05, uu + 0.05, 0.0, 0.08, 0.3, 3.4, "window_frame_dark_wood")
                    bx(uc - 1.25, uc + 1.25, 0.0, 0.08, 3.4, 3.5, "window_frame_dark_wood")
                bx(-0.3, bay_u0, 0.0, 0.25, -0.3, 0.3, "stone_batukali")       # plinth
                bx(bay_u0, bay_u1 + 0.4, 0.0, 0.9, FZ[1] + 1.0, Ht - 0.5, "glass_curtain_blue")   # glass bay + mullions
                for j in range(int(TN["glass_bay_m"] / 0.9) + 1):
                    uu = bay_u0 + j * 0.9
                    bx(uu - 0.03, uu + 0.03, 0.9, 0.95, FZ[1] + 1.0, Ht - 0.5, "metal_dark")
                for zz in FZ[2:] + [FZ[1] + 1.0]:
                    bx(bay_u0, bay_u1 + 0.4, 0.9, 0.97, zz - 0.06, zz + 0.06, "metal_dark")
        # garden wall + letters + logo + cacti (parallel to the front face, on the property line)
        A_, B_ = ring[front_], ring[(front_ + 1) % n_]
        L_ = math.dist(A_, B_)
        t_ = ((B_[0] - A_[0]) / L_, (B_[1] - A_[1]) / L_)
        o_ = (t_[1], -t_[0])
        dW = TN["garden_wall_d"]
        u0w, u1w = TN["garden_wall_u"]
        def xg(q):
            x_, y_ = A_[0] + t_[0] * q[0] + o_[0] * q[1], A_[1] + t_[1] * q[0] + o_[1] * q[1]
            return (x_, y_, z_aa(x_, y_) + q[2])
        gg = new_geo()
        for u in range(int(u0w), int(u1w)):                            # wall in 1 m pieces (follows the ground)
            x_, y_, zz = xg((u + 0.5, dW, 0.0))
            box(gg, -0.52, 0.52, -0.25, 0.25, -0.3, 0.75, S["stone_batukali"],
                xf=lambda q, x_=x_, y_=y_, zz=zz: (x_ + t_[0] * q[0] + o_[0] * q[1], y_ + t_[1] * q[0] + o_[1] * q[1], zz + q[2]))
        xl_, yl_, zl_ = xg((u0w + 1.4, dW, 0.75))
        box(gg, -0.65, 0.65, -0.12, 0.12, 0.0, 1.6, S["awning_maroon"],
            xf=lambda q: (xl_ + t_[0] * q[0] + o_[0] * q[1], yl_ + t_[1] * q[0] + o_[1] * q[1], zl_ + q[2]))      # 'N' logo block
        tv_, tf_ = txt3d(TN.get("letters", "THE NARIPAN"), 0.85, 0.12, None)
        xm_, ym_, zm_ = xg(((u0w + u1w) / 2 + 1.0, dW, 0.75))
        for flip_ in (False, True):
            add(gg, [(xm_ + t_[0] * v[0] + o_[0] * v[2], ym_ + t_[1] * v[0] + o_[1] * v[2], zm_ + v[1]) for v in tv_],
                [tuple(reversed(fc)) if flip_ else tuple(fc) for fc in tf_], S["paint_white_iron"])
        for k, (u, d) in enumerate(TN.get("cacti", [])):                 # columnar cacti (photo: tall clumps behind the wall)
            cx_, cy_, cz_ = xg((u, d, 0.0))
            for j in range(5):
                a_ = j * 2.4
                ox_, oy_ = 0.18 * math.cos(a_) * (j > 0), 0.18 * math.sin(a_) * (j > 0)
                cylinder(gg, cx_ + ox_, cy_ + oy_, cz_, cz_ + 2.6 - 0.35 * j, 0.09, 8, S["leaf_green"])
        for k in range(int(u0w) + 1, int(u1w) - 1):                    # shrubs behind the wall (photo: clipped hedge)
            _shrub_seed[0] += 1
            extend(gg, _shrub(xg((k + 0.5, dW - 0.6, 0.6)), 0.7, SHRUB, "LOD1", seed=_shrub_seed[0], slots={"stem": S["window_frame_dark_wood"], "leaf": S["leaf_green"]}))
        zl0_ = TN.get("lawn_z", 0.55)                                   # raised lawn behind the wall, up to the facade
        ul_ = [u0w + 0.0 + i for i in range(int(u1w - u0w) + 1)]
        dl_ = [dW - 0.2 - j * (dW - 0.6) / 4 for j in range(5)]
        lv_ = [xg((u, d, zl0_ + 0.25 * j / 4)) for u in ul_ for j, d in enumerate(dl_)]
        nd_ = len(dl_)
        add(gg, lv_, [(i * nd_ + j, (i + 1) * nd_ + j, (i + 1) * nd_ + j + 1, i * nd_ + j + 1)
                      for i in range(len(ul_) - 1) for j in range(nd_ - 1)], S["turf_green"])
        pp_ = tree_cfg["presets"]["palm"]                               # garden palms (meshes, like NF["trees"])
        for k, (u, d) in enumerate(TN.get("palms", [])):
            key = (pp_["name"], k % 3)
            if key not in tree_meshes:
                tg = tree_generator.build_tree(pp_, "LOD0", k % 3)
                tree_meshes[key] = create_shared_mesh(f"TREE_{pp_['name'].upper()}_{k % 3}_MESH", tg, [mat(m) for m in tg["material_slots"]])
            px_, py_, pz_ = xg((u, d, zl0_))
            tobj = place(f"TREE_THE_NARIPAN_{k:02d}", None, "VEGETATION", [], loc=(px_, py_, pz_), mesh=tree_meshes[key],
                         props={"status": "garden palm (SV 2024 x300)", "preset": pp_["name"], "tree_height_m": 6.5 + k})
            sc_ = (6.5 + k) / pp_["ref_height_m"]
            tobj.scale = (sc_, sc_, sc_)
        place("NARIPAN_THE_NARIPAN_HOTEL", g, "BUILDINGS_HIGH", HS, uv="mixed",
              props={"source": TN["source"], "status": "MODELLED, sizes ESTIMATED", "ac_wall_box": True})
        place("NARIPAN_THE_NARIPAN_GARDEN", gg, "STREET_FURNITURE", HS, uv="mixed", props={"source": TN["source"]})
    TNR = NF.get("tamblong_north")
    if TNR:
        # Jl. Tamblong north of the SPBU (behind the water barriers at y 151): the view up the street must not be empty
        # (user 2026-12-18). SV 2024 x358..x369 / y135..y215: west = Dutch bungalows (cream, tiled hip roofs) behind grey
        # graffiti walls, an office with a gate; east = KYMCO showroom, shop blocks, side street, fenced car parks with
        # setback offices. Shade trees both sides. Simple worn shells: seen from behind the barrier, not driven past.
        TS = ["plaster_cream_aged", "roof_tile_red", "paint_white_iron", "window_glass", "window_lit_warm", "metal_dark",
              "plaster_grey", "graffiti_tags", "awning_maroon", "glass_curtain_blue", "shutter_grey", "iron_fence",
              "concrete_stained", "speaker_white", "sign_red", "sign_blue", "plaster_white_aged", "floor_tiles_cream",
              "plaster_peeling_white", "zinc_corrugated", "shutter_brown", "sign_board_yellow", "leaf_green", "plant_stem",
              "planter_black", "lamp_glass", "sandstone_tan", "window_stained_dark"]
        for b_ in TNR["lots"] + NF.get("tamblong_south", {}).get("lots", []):                                         # per-lot wall / shutter / sign materials
            for m_ in (b_.get("wall"), b_.get("shutter"), b_.get("sign") if b_["type"] == "block" else None):   # showroom sign = text
                if m_ and m_ not in TS:
                    TS.append(m_)
        S = {n_: i for i, n_ in enumerate(TS)}
        g = new_geo()

        def street_lots(line_, face_, lots_, tag_):                    # lots along a street line (also Tamblong south)
            for k_, b in enumerate(lots_):
                sd = 1 if b["side"] == "W" else -1
                ya, yb = (b["y"][1], b["y"][0]) if sd > 0 else (b["y"][0], b["y"][1])   # u runs so (u, d, z) stays right-handed
                sa_ = bisect(lambda s_: line_.at(s_)[1] - ya, 0, line_.length)
                sb_ = bisect(lambda s_: line_.at(s_)[1] - yb, 0, line_.length)
                A0, A1 = line_.offset_point(sa_, sd * face_[b["side"]]), line_.offset_point(sb_, sd * face_[b["side"]])
                L = math.dist(A0, A1)
                ux, uy = (A1[0] - A0[0]) / L, (A1[1] - A0[1]) / L
                nx_, ny_ = -uy, ux                                         # d: toward the road
                c_ = line_.at((sa_ + sb_) / 2)
                if nx_ * (c_[0] - A0[0]) + ny_ * (c_[1] - A0[1]) < 0:
                    nx_, ny_ = -nx_, -ny_
                gz = min(z_aa(*A0), z_aa(*A1)) - 0.05
                xf = lambda q, A0=A0, ux=ux, uy=uy, nx_=nx_, ny_=ny_, gz=gz: (A0[0] + ux * q[0] + nx_ * q[1], A0[1] + uy * q[0] + ny_ * q[1], gz + q[2])
                assert ux * ny_ - uy * nx_ > 0                             # right-handed
                bx = lambda u0, u1, d0, d1, z0, z1, m, xf=xf: box(g, u0, u1, d0, d1, z0, z1, S[m], xf=xf)
                t_, H, sb = b["type"], b.get("h", 4.5), b.get("setback", 0.0)
                lit = lambda key, k_=k_: (zlib.crc32(f"TNR{tag_}{k_}{key}".encode()) % 100) < 35

                def win(u0, u1, d, z0, z1, key, frame="paint_white_iron"):
                    bx(u0, u1, d - 0.02, d + 0.02, z0, z1, "window_lit_warm" if lit(key) else "window_glass")
                    for (a0, a1, c0, c1) in ((u0 - 0.07, u1 + 0.07, z1, z1 + 0.07), (u0 - 0.07, u1 + 0.07, z0 - 0.1, z0),
                                             (u0 - 0.07, u0, z0, z1), (u1, u1 + 0.07, z0, z1), ((u0 + u1) / 2 - 0.03, (u0 + u1) / 2 + 0.03, z0, z1)):
                        bx(a0, a1, d, d + 0.07, c0, c1, frame)

                def hip(u0, u1, d0, d1, z0, rise, m="roof_tile_red"):
                    dm, r = (d0 + d1) / 2, min((d1 - d0) / 2, (u1 - u0) / 2 - 0.01)
                    e = [xf((u0, d0, z0)), xf((u1, d0, z0)), xf((u1, d1, z0)), xf((u0, d1, z0))]
                    R = [xf((u0 + r, dm, z0 + rise)), xf((u1 - r, dm, z0 + rise))]
                    add(g, e + R, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)], S[m])

                def wall_fence(u0, u1, gate=None, graffiti=True, h=1.7):    # grey street wall, graffiti, steel gate
                    for (p0, p1) in ([(u0, gate[0]), (gate[1], u1)] if gate else [(u0, u1)]):
                        if p1 - p0 < 0.2:
                            continue
                        bx(p0, p1, -0.2, 0.0, -0.3, h, "plaster_grey")
                        bx(p0 - 0.03, p1 + 0.03, -0.24, 0.04, h, h + 0.08, "concrete_stained")
                        if graffiti and p1 - p0 > 2.0:
                            bx(p0 + 0.3, min(p1 - 0.3, p0 + 3.2), 0.0, 0.01, 0.2, h - 0.2, "graffiti_tags")
                    if gate:
                        bx(gate[0], gate[1], -0.12, -0.06, 0.0, h + 0.1, "metal_dark")

                if t_ == "house":                                          # Dutch bungalow behind its wall (SV y157 / y176 W)
                    wall_fence(0.0, L, gate=b.get("gate"), graffiti=b.get("graffiti", True))
                    u0, u1, d1, d0 = 1.0, L - 1.0, -sb, -sb - b.get("depth", 9.0)
                    bx(u0, u1, d0, d1, -0.3, H, b.get("wall", "plaster_cream_aged"))
                    bx(u0 - 0.05, u1 + 0.05, d1 - 0.02, d1 + 0.05, -0.3, 0.5, "concrete_stained")       # plinth
                    nw = max(2, int((u1 - u0) / 2.2))
                    for j in range(nw):
                        uc = u0 + (u1 - u0) * (j + 0.5) / nw
                        if j == nw // 2 and b.get("door", True):
                            bx(uc - 0.55, uc + 0.55, d1, d1 + 0.04, 0.3, 2.6, "metal_dark")
                        else:
                            win(uc - 0.45, uc + 0.45, d1, 1.0, 2.6, f"h{j}")
                    hip(u0 - 0.7, u1 + 0.7, d0 - 0.7, d1 + 0.8, H, b.get("rise", 2.6))
                    if b.get("porch"):                                     # front porch roof on two posts
                        pu0, pu1 = b["porch"]
                        hip(pu0, pu1, d1, d1 + 2.2, 2.9, 0.7)
                        for pu in (pu0 + 0.2, pu1 - 0.2):
                            bx(pu - 0.08, pu + 0.08, d1 + 1.9, d1 + 2.06, 0.0, 2.9, "paint_white_iron")
                elif t_ == "showroom":                                     # KYMCO / car showroom (SV y157 E)
                    bx(0.0, L, -14.0, 0.0, 3.6, H, "awning_maroon")                  # upper floors
                    bx(0.0, L, -14.0, -6.0, -0.3, 3.6, "awning_maroon")              # behind the open showroom
                    for uu in (0.0, L - 0.4):
                        bx(uu, uu + 0.4, -6.0, 0.0, -0.3, 3.6, "awning_maroon")      # side piers
                    bx(0.4, L - 0.4, -6.0, -5.96, 0.0, 3.6, "plaster_white_aged")    # lit back wall, tiled floor, counter,
                    bx(0.4, L - 0.4, -6.0, 0.0, -0.3, 0.03, "floor_tiles_cream")     # poster panel (no glass: a 10 m mirror
                    bx(L * 0.15, L * 0.15 + 2.2, -5.0, -4.3, 0.0, 1.05, "awning_maroon")   # pane read as stripes, user 2026-12-18)
                    bx(L * 0.15, L * 0.15 + 2.2, -5.05, -4.25, 1.05, 1.1, "paint_white_iron")
                    bx(L * 0.45, L * 0.45 + 3.0, -5.95, -5.9, 1.2, 2.9, "sign_red")
                    bx(0.6, L - 0.6, 0.0, 0.03, 4.4, H - 1.6, "glass_curtain_blue")
                    for j in range(int((L - 1.2) / 1.5) + 1):
                        uu = 0.6 + j * 1.5
                        bx(uu - 0.04, uu + 0.04, 0.0, 0.06, 0.0, H - 1.6, "metal_dark")
                    bx(-0.05, L + 0.05, 0.0, 0.6, 3.6, 4.4, "awning_maroon")
                    tv_, tf_ = txt3d(b.get("sign", "KYMCO"), 0.9, 0.08, None)
                    for flip_ in (False, True):
                        add(g, [xf((L / 2 - v[0], 0.1 + v[2], H - 1.3 + v[1])) for v in tv_],
                            [tuple(reversed(fc)) if flip_ else tuple(fc) for fc in tf_], S["paint_white_iron"])
                    bx(L - 1.2, L - 0.2, 0.0, 0.3, 4.6, 8.2, "paint_white_iron")       # vertical blade sign
                elif t_ == "block":                                        # 2-4 storey shop block, shutters, window rows, ACs
                    bx(0.0, L, -12.0, -sb, -0.3, H, b.get("wall", "plaster_white_aged"))
                    d1 = -sb
                    bx(0.3, L - 0.3, d1, d1 + 0.05, 0.0, 3.3, b.get("shutter", "shutter_grey"))
                    bx(-0.05, L + 0.05, d1, d1 + 0.7, 3.4, 3.7, "concrete_stained")
                    fz = 4.2
                    while fz + 1.6 < H - 0.4:
                        nw = max(1, int(L / 2.6))
                        for j in range(nw):
                            uc = (j + 0.5) * L / nw
                            win(uc - 0.7, uc + 0.7, d1, fz + 0.6, fz + 2.0, f"b{fz}{j}", "metal_dark")
                            if (j + int(fz)) % 3 == 0:
                                bx(uc - 0.38, uc + 0.38, d1, d1 + 0.3, fz + 0.05, fz + 0.5, "speaker_white")
                        fz += 3.3
                    bx(-0.05, L + 0.05, d1 - 0.2, d1 + 0.12, H, H + 0.5, b.get("wall", "plaster_white_aged"))
                    if b.get("sign"):
                        bx(0.4, L - 0.4, d1, d1 + 0.12, 3.75, 4.15, b["sign"])
                elif t_ == "carpark":                                      # iron fence on concrete posts + setback office
                    for j in range(int(L / 2.4) + 1):
                        uu = min(L, j * 2.4)
                        bx(uu - 0.15, uu + 0.15, -0.15, 0.15, -0.2, 1.5, "plaster_white_aged")
                    for j in range(int(L / 0.14)):
                        uu = j * 0.14
                        if b.get("gate") and b["gate"][0] < uu < b["gate"][1]:
                            continue
                        bx(uu - 0.015, uu + 0.015, -0.05, -0.02, 0.3, 1.4, "iron_fence")
                    bx(0.0, L, -0.08, 0.0, 0.0, 0.3, "plaster_white_aged")
                    bx(0.0, L, -0.07, -0.0, 1.35, 1.42, "iron_fence")
                    if b.get("guard"):
                        gu = b["guard"]
                        bx(gu, gu + 2.4, -3.2, -1.0, 0.0, 2.5, "plaster_white_aged")
                        win(gu + 0.3, gu + 2.1, -1.0, 1.0, 2.1, "g", "metal_dark")
                        bx(gu - 0.4, gu + 2.8, -3.6, -0.6, 2.5, 2.7, "concrete_stained")
                    if b.get("office_h"):
                        oh, od = b["office_h"], b.get("office_setback", 14.0)
                        bx(0.5, L - 0.5, -od - 14.0, -od, -0.3, oh, b.get("wall", "plaster_grey"))
                        fz = 0.6
                        while fz + 1.8 < oh:
                            bx(0.8, L - 0.8, -od, -od + 0.04, fz + 0.9, fz + 2.3, "glass_curtain_blue")
                            fz += 3.4
                        if b.get("tower"):
                            bx(L * 0.6, L * 0.6 + 1.6, -od + 0.2, -od + 1.0, 0.0, oh + 4.0, "sign_red")
                            bx(L * 0.6 + 1.6, L * 0.6 + 2.6, -od + 0.2, -od + 1.0, 0.0, oh + 3.0, "sign_blue")

                elif t_ == "colonial":                                 # derelict colonial shophouse (SV x350 y63 / x347 y43 E)
                    wl, dp = b.get("wall", "plaster_peeling_white"), b.get("depth", 10.0)
                    bx(0.0, L, -dp, 0.0, -0.3, H, wl)
                    bx(-0.05, L + 0.05, -0.1, 0.12, -0.3, 0.35, "concrete_stained")             # plinth
                    bx(-0.05, L + 0.05, -0.1, 0.16, H - 1.0, H - 0.85, "concrete_stained")      # cornice line
                    bx(-0.05, L + 0.05, -0.2, 0.1, H, H + 0.4, wl)                              # parapet
                    bays = b.get("bays", ["boarded", "door", "window"])
                    w_ = L / len(bays)
                    for j, kind in enumerate(bays):
                        u0, u1 = j * w_ + 0.3, (j + 1) * w_ - 0.3
                        uc = (u0 + u1) / 2
                        if kind == "boarded":                          # big opening shut with zinc sheets
                            bx(u0, u1, -0.05, 0.03, 0.0, H - 1.5, "zinc_corrugated")
                            bx(u0 - 0.08, u1 + 0.08, 0.0, 0.07, H - 1.5, H - 1.4, "metal_dark")
                        elif kind == "door":                           # tall teak double door
                            bx(uc - 0.75, uc + 0.75, -0.06, 0.02, 0.0, 3.1, "shutter_brown")
                            bx(uc - 0.02, uc + 0.02, 0.0, 0.04, 0.0, 3.1, "metal_dark")
                            bx(uc - 0.85, uc + 0.85, 0.0, 0.08, 3.1, 3.22, "paint_white_iron")
                        elif kind == "window":
                            win(uc - 0.45, uc + 0.45, 0.0, 1.3, 2.7, f"c{j}")
                        elif kind == "kiosk":                          # small warung window + counter + tin awning
                            bx(u0 + 0.2, u1 - 0.2, -0.04, 0.02, 1.0, 2.3, "window_lit_warm")
                            bx(u0 + 0.1, u1 - 0.1, 0.0, 0.45, 0.0, 0.95, "plaster_white_aged")
                            bx(u0 - 0.1, u1 + 0.1, 0.0, 1.0, 2.55, 2.62, "zinc_corrugated")
                        if kind != "boarded":                          # high vent / transom
                            bx(uc - 0.35, uc + 0.35, -0.03, 0.01, H - 1.65, H - 1.2, "window_stained_dark")
                    if b.get("pediment"):                              # stepped art-deco gable over the parapet
                        for lv, (fw, hh) in enumerate(((0.55, 0.5), (0.38, 0.5), (0.2, 0.45))):
                            z0p = H + 0.4 + lv * 0.5
                            bx(L * (0.5 - fw / 2), L * (0.5 + fw / 2), -0.25, 0.05, z0p, z0p + hh, wl)
                    hip(-0.2, L + 0.2, -dp - 0.3, -0.5, H - 0.2, b.get("rise", 2.4))
                    for a_ in b.get("ac", []):
                        bx(a_ - 0.4, a_ + 0.4, 0.0, 0.3, H - 2.4, H - 1.85, "speaker_white")
                    if b.get("banner"):
                        bx(L - 2.6, L - 0.5, 0.0, 0.03, 1.4, 2.5, b["banner"])
                    for j in range(b.get("roof_plants", 0)):            # weeds / saplings on the parapet
                        _shrub_seed[0] += 1
                        extend(g, _shrub(xf((L * (j + 0.5) / b["roof_plants"], -0.1, H + 0.35)), 0.6, SHRUB, "LOD1",
                                         seed=_shrub_seed[0], slots={"stem": S["plant_stem"], "leaf": S["leaf_green"]}))
                elif t_ == "planter_front":                            # Grand Preanger car entrance (SV x347 y43 W)
                    gt = b.get("gate", (L, L))
                    for (p0, p1) in ((0.0, gt[0]), (gt[1], L)):
                        if p1 - p0 > 0.5:
                            bx(p0, p1, -1.4, 0.0, -0.2, 1.25, "planter_black")
                            for j in range(int((p1 - p0) / 1.1)):
                                _shrub_seed[0] += 1
                                extend(g, _shrub(xf((p0 + 0.55 + j * 1.1, -0.7, 1.2)), 0.65, SHRUB, "LOD1", seed=_shrub_seed[0],
                                                 slots={"stem": S["plant_stem"], "leaf": S["leaf_green"]}))
                    if b.get("billboard"):
                        b0, b1 = b["billboard"]
                        bx(b0, b1, -0.35, -0.15, 1.25, 3.6, "metal_dark")
                        bx(b0 + 0.1, b1 - 0.1, -0.15, -0.12, 1.35, 3.5, b.get("billboard_mat", "sign_blue"))
                    if b.get("awning"):                                 # red entrance canopy deeper in
                        a0, a1 = b["awning"]
                        bx(a0, a1, -16.0, -10.0, 3.0, 3.25, "awning_maroon")
                        for uu in (a0 + 0.3, a1 - 0.3):
                            bx(uu - 0.1, uu + 0.1, -10.4, -10.2, 0.0, 3.0, "metal_dark")
                elif t_ == "hedge_front":                              # white low wall + hedge + globe lamps (SV x350 y63 W)
                    bx(0.0, L, -0.9, 0.0, -0.2, 0.6, "plaster_white_aged")
                    for j in range(int(L / 1.0)):
                        _shrub_seed[0] += 1
                        extend(g, _shrub(xf((0.5 + j, -0.5, 0.58)), 0.75, SHRUB, "LOD1", seed=_shrub_seed[0],
                                         slots={"stem": S["plant_stem"], "leaf": S["leaf_green"]}))
                    for j in range(int(L / 6.0)):
                        uu = 3.0 + j * 6.0
                        cylinder(g, *xf((uu, -0.45, 0.0))[:2], xf((uu, 0, 0))[2] + 0.6, xf((uu, 0, 0))[2] + 1.6, 0.04, 8, S["metal_dark"])
                        ellipsoid(g, xf((uu, -0.45, 1.75)), 0.17, 0.17, 5, 10, S["lamp_glass"])
                for (pu, pd) in b.get("palms", []):                    # palms for any lot (tree meshes)
                    pp_ = tree_cfg["presets"]["palm"]
                    key = (pp_["name"], int(pu) % 3)
                    if key not in tree_meshes:
                        tg = tree_generator.build_tree(pp_, "LOD0", int(pu) % 3)
                        tree_meshes[key] = create_shared_mesh(f"TREE_{pp_['name'].upper()}_{int(pu) % 3}_MESH", tg, [mat(m) for m in tg["material_slots"]])
                    px_, py_, pz_ = xf((pu, pd, 0.0))
                    h_ = 9.0 + (zlib.crc32(f"palm{tag_}{k_}{pu}".encode()) % 60) / 10.0
                    tobj = place(f"TREE_TB_{tag_}_{k_:02d}_{int(pu * 10)}", None, "VEGETATION", [], loc=(px_, py_, pz_), mesh=tree_meshes[key],
                                 props={"status": "SV 2024 palm (PATTERN)", "preset": pp_["name"], "tree_height_m": h_})
                    tobj.scale = (h_ / pp_["ref_height_m"],) * 3

        street_lots(tl, {"W": hw + TB["sidewalk_m"] + 0.15, "E": hw + TB["sidewalk_m"] + 0.15}, TNR["lots"], "N")
        place("TAMBLONG_NORTH_BUILDINGS", g, "BUILDINGS_HIGH", TS, uv="mixed",
              props={"source": "SV 2024 x358..x369 y135..y215 (Jl. Tamblong north)", "status": "MODELLED shells, sizes ESTIMATED"})
        tp_ = tree_cfg["presets"][TNR.get("tree_preset", "shade_spreading")]
        yy_ = TNR["trees_y"][0]
        k_ = 0
        while yy_ < TNR["trees_y"][1]:
            for sd in (1, -1):
                st_ = bisect(lambda s_: tl.at(s_)[1] - (yy_ + (3.0 if sd < 0 else 0.0)), 0, tl.length)
                q_ = tl.offset_point(st_, sd * (hw + 1.0))
                key = (tp_["name"], k_ % 3)
                if key not in tree_meshes:
                    tg = tree_generator.build_tree(tp_, "LOD0", k_ % 3)
                    tree_meshes[key] = create_shared_mesh(f"TREE_{tp_['name'].upper()}_{k_ % 3}_MESH", tg, [mat(m) for m in tg["material_slots"]])
                h_ = 9.0 + (zlib.crc32(f"tt{k_}".encode()) % 50) / 10.0
                tobj = place(f"TREE_TAMBLONG_N_{k_:02d}", None, "VEGETATION", [], loc=(q_[0], q_[1], z_aa(*q_)), mesh=tree_meshes[key],
                             props={"status": "SV 2024 Tamblong shade trees (PATTERN)", "preset": tp_["name"], "tree_height_m": h_})
                sc_ = h_ / tp_["ref_height_m"]
                tobj.scale = (sc_, sc_, sc_)
                k_ += 1
            yy_ += TNR.get("tree_every_m", 12.0)
        TSO = NF.get("tamblong_south")
        if TSO:
            # Jl. Tamblong south of Naripan toward Asia Afrika / Lengkong (behind the water barriers at y 78; user 2026-12-18
            # "coba liat arah asia afrika lengkong" -> "Kerjakan"). AA map: plain boxes. SV 2024 x347..x353 y43..y85:
            # E = derelict colonial shophouses (peeling white, tile roofs, zinc-boarded openings, ACs, weeds), W = Hotel New
            # Naripan hedge, Grand Preanger car entrance (black planters, billboard, palms) and its tower; stone spheres + lamps.
            tsp_ = sorted([nodes[n] for n in ways[TSO["osm_way"]]["nodes"] if n in nodes], key=lambda q: q[1])
            ts_ = Line(tsp_)
            g = new_geo()
            street_lots(ts_, {"W": TSO["face_w"], "E": TSO["face_e"]}, TSO["lots"], "S")
            TW = TSO.get("tower")
            if TW and TW["osm_way"] in ways:                             # Grand Preanger tower (AA box is 8 m)
                rg_ = [nodes[n] for n in ways[TW["osm_way"]]["nodes"][:-1] if n in nodes]
                rg_ = rg_ if signed_area(rg_) > 0 else rg_[::-1]
                rg_ = facade_generator.inset_ring(rg_, TW["inset_m"])
                gzt = min(z_aa(*q) for q in rg_) - 0.3
                nr_ = len(rg_)
                add(g, [(x, y, gzt) for x, y in rg_] + [(x, y, gzt + TW["h"]) for x, y in rg_],
                    [(i, (i + 1) % nr_, nr_ + (i + 1) % nr_, nr_ + i) for i in range(nr_)] + [tuple(range(nr_, 2 * nr_))], S["sandstone_tan"])
                mid_ = ((rg_[0][0] + rg_[1][0]) / 2, (rg_[0][1] + rg_[1][1]) / 2)
                lp_ = [mid_] + rg_[1:] + [rg_[0], mid_]
                zf_ = TW.get("first_floor_m", 6.0)
                while zf_ + 2.0 < TW["h"] - 1.0:                         # bronze ribbon windows (slightly proud)
                    sweep_miter(g, lp_, [(0.05, gzt + zf_), (-0.08, gzt + zf_), (-0.08, gzt + zf_ + 1.9), (0.05, gzt + zf_ + 1.9)],
                                S["window_stained_dark"])
                    zf_ += 3.3
                sweep_miter(g, lp_, [(0.05, gzt + TW["h"]), (-0.5, gzt + TW["h"]), (-0.5, gzt + TW["h"] + 1.2), (0.05, gzt + TW["h"] + 1.2)],
                            S["sandstone_tan"])                         # crown band
            place("TAMBLONG_SOUTH_BUILDINGS", g, "BUILDINGS_HIGH", TS, uv="mixed",
                  props={"source": "SV 2024 sv_1994/004..006 (Jl. Tamblong south)", "status": "MODELLED shells, sizes ESTIMATED"})
            hws_ = TSO["road_half_m"]
            ss_ = bisect(lambda s_: ts_.at(s_)[1] - TSO["y"][0], 0, ts_.length)
            se_ = bisect(lambda s_: ts_.at(s_)[1] - TSO["y"][1], 0, ts_.length)
            kk_ = 0
            st_ = ss_ + 2.0
            while st_ < se_ - 1.0:                                       # stone spheres behind both kerbs, lamps every 5th
                for sd in (1, -1):
                    q_ = ts_.offset_point(st_, sd * (hws_["W" if sd > 0 else "E"] + 0.35))
                    kk_ += 1
                    o = create_instance(f"STONE_SPHERE_TB_S_{kk_:03d}", sph_mesh, COLL["STREET_FURNITURE"], (q_[0], q_[1], z_aa(*q_)), 0.0,
                                        {"status": "PATTERN (SV 2024 Tamblong south)"})
                    if kk_ % 10 in (1, 2):
                        q_ = ts_.offset_point(st_ + 1.2, sd * (hws_["W" if sd > 0 else "E"] + 0.6))
                        nrm = ts_.normal(st_)
                        create_instance(f"STREET_LAMP_BRAGA_TB_S_{kk_:03d}", lamp_mesh, COLL["STREET_FURNITURE"],
                                        (q_[0], q_[1], z_aa(*q_)), yaw_from_direction(-nrm[0] * sd, -nrm[1] * sd),
                                        {"status": "PATTERN (Tamblong south)"})
                st_ += TSO.get("sphere_every_m", 5.5)
    for bd in NF["boards"]:                                            # billboards on posts
        g = new_geo()
        if "posts" in bd:                                              # gantry over the road: a post on each sidewalk
            (ax_, ay_), (bx_, by_) = bd["posts"]
            cx_, cy_ = (ax_ + bx_) / 2, (ay_ + by_) / 2
            facing_ = (by_ - ay_, -(bx_ - ax_))                       # board faces east, across the post line
            zb = max(z_aa(ax_, ay_), z_aa(bx_, by_))
            (fnx, fny), right, up = facing_frame(facing_)
            board(g, {"frame": 1, bd["material"]: 0}, cx_, cy_, facing_, bd["width"], bd["height"], zb + bd["z_bottom"],
                  bd["material"], depth=0.3, frame=0.15)
            for (qx, qy) in bd["posts"]:
                cylinder(g, qx, qy, z_aa(qx, qy) - 0.2, zb + bd["z_bottom"] + bd["height"] * 0.6, 0.28, 14, 1)
            place(bd["name"], g, "SIGNS", [bd["material"], "crossing_paint_black", "utility_pole_rust"], uv="mixed",
                  props={"source": bd["source"], "status": "posts from probed kerbs", "ac_wall_box": True})
            continue
        cx_, cy_ = bd["xy"]
        zb = z_aa(cx_, cy_)
        (fnx, fny), right, up = facing_frame(bd["facing"])
        board(g, {"frame": 1, bd["material"]: 0}, cx_, cy_, bd["facing"], bd["width"], bd["height"], zb + bd["z_bottom"],
              bd["material"], depth=0.25, frame=0.12)
        if bd["width"] > 4.5:
            for su in (-0.35, 0.35):
                cylinder(g, cx_ + right[0] * bd["width"] * su - fnx * 0.3, cy_ + right[1] * bd["width"] * su - fny * 0.3,
                         zb, zb + bd["post_height"], 0.12, 10, 2)
        else:
            cylinder(g, cx_ - fnx * 0.3, cy_ - fny * 0.3, zb, zb + bd["post_height"], 0.2, 12, 2)
        place(bd["name"], g, "SIGNS", [bd["material"], "crossing_paint_black", "utility_pole_rust"], uv="mixed",
              props={"source": bd["source"], "status": "PROVISIONAL", "ac_wall_box": True})
    # rusty poles + messy wiring along the Tamblong row (user: 'tiang listrik semrawut, karat kyk di perlintasan')
    TW = NF["tamblong_wiring"]
    w_before = len(wires)
    tps = []
    for (py_, kind) in TW["poles_y"]:
        sp_ = bisect(lambda s: tl.at(s)[1] - py_, 0, tl.length)
        q = tl.offset_point(sp_, -(hw + TW["kerb_offset_m"]))
        tn = tl.tangent(sp_)
        k_ = add_pole(q, math.atan2(tn[1], tn[0]), kind, "TAMBLONG", gz=z_aa(*q) - 0.05)
        tps.append(poles[k_])
    for pa, pb in zip(tps, tps[1:]):
        bundle(pa, pb, rnd.randint(*TW["bundle_wires"]), 0.4, 1.5)
    if np_:                                                            # tie into the Naripan line at the corner
        bundle(np_[-1], tps[0], rnd.randint(8, 14), 0.5, 1.2)
    for f in NF["tamblong_row"]:                                       # service drops to every facade, + coils
        sm_ = bisect(lambda s: tl.at(s)[1] - (f["y"][0] + f["y"][1]) / 2, 0, tl.length)
        q = tl.offset_point(sm_, off_ - 0.05)
        pa = min(tps, key=lambda p: math.dist(p["xy"], q))
        for _ in range(rnd.randint(3, 6)):
            a_ = attach(pa, rnd.uniform(-0.4, 0.4), rnd.uniform(0.5, 2.8))
            qq = tl.offset_point(sm_ + rnd.uniform(-2.5, 2.5), off_ - 0.05)
            wires.append({"pts": xing.catenary(a_, (qq[0], qq[1], z_aa(*qq) + rnd.uniform(3.6, 7.5)), rnd.uniform(0.2, 0.7), 8),
                          "r": rnd.choice((0.006, 0.008, 0.01, 0.014)), "slot": rnd.choice(slots_w)})
    for pa in tps:                                                     # cross-street spans to the SPBU side
        if rnd.random() < 0.7:
            q = (pa["xy"][0] - 10.5, pa["xy"][1] + rnd.uniform(-3, 3))
            bundle(pa, {"xy": q, "yaw": pa["yaw"], "top": z_aa(*q) + 7.0}, rnd.randint(3, 7), 0.3, 0.8, 0.2, 1.4)
    cg, cslots = xing.cable_bundle_geo(wires[w_before:])
    place("UTILITY_CABLES_TAMBLONG", cg, "UTILITY", cslots, props={"status": "PROCEDURAL tangle (seeded)"})

    for k, tr in enumerate(NF["trees"]):
        preset = tree_cfg["presets"][tr["preset"]]
        key = (preset["name"], k % 3)
        if key not in tree_meshes:
            tg = tree_generator.build_tree(preset, "LOD0", k % 3)
            tree_meshes[key] = create_shared_mesh(f"TREE_{preset['name'].upper()}_{k % 3}_MESH", tg,
                                                  [mat(m) for m in tg["material_slots"]])
        x_, y_ = tr["xy"]
        tobj = place(f"TREE_NARIPAN_{k:02d}", None, "VEGETATION", [], loc=(x_, y_, z_aa(x_, y_)), mesh=tree_meshes[key],
                     props={"status": "PROVISIONAL (SV)", "preset": preset["name"], "tree_height_m": tr["height"]})
        sc_ = tr["height"] / preset["ref_height_m"]
        tobj.scale = (sc_, sc_, sc_)

    # ---- 1994 COFFEE (Jl. Naripan 59): deep open forecourt, bar block (FOOD - DRINK - TALKS), set-back storefront with a lit
    # room behind the glass, glass gable roof on a steel grid with hanging bulbs (user photos user_1994_*, 2026-10-05) ----
    CF = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "cafe_1994.json"), encoding="utf-8"))
    import zlib as _zl
    cU = CF["u_dir"]
    cN = (-cU[1], cU[0])                                               # inward (north)
    cO = CF["origin_xy"]
    cW, cD, cB = CF["width"], CF["depth"], CF["back_d"]
    bU, bD, bH = CF["block"]["u"], CF["block"]["d"], CF["block"]["h"]  # bar block: u 0..bU, d bD..cD
    tD = CF["terrace_d"]
    cxy = lambda u, d: (cO[0] + cU[0] * u + cN[0] * d, cO[1] + cU[1] * u + cN[1] * d)
    cgz = max(z_aa(*cxy(u, 0.0)) for u in (-5.0, 0.0, cW / 2, cW)) + 0.03
    # the AA ground rises ~0.3 m toward the back: the whole cafe follows it (floor never under the terrain, user: car sank)
    csl = max((max(z_aa(*cxy(u, d)) for u in (0.0, cW / 4, cW / 2, 3 * cW / 4, cW)) + 0.04 - cgz) / d
              for d in (3.0, 6.0, 9.0, 12.0, 15.0, cD))
    csl = max(0.0, csl)
    cxf = lambda q: (*cxy(q[0], q[1]), cgz + q[2] + csl * max(q[1], 0.0))
    CSL = ["cafe_hex_paver", "concrete", "cafe_wall_beige", "plaster_white_aged", "cafe_steel_black", "glass_clear", "cafe_bulb_warm",
           "cafe_letters", "cafe_logo_gold", "cafe_yellow_line", "cafe_fabric_black", "cafe_interior_dark", "cafe_sign_fdt", "cafe_mural",
           "cafe_rug", "cafe_interior_wall", "speaker_white", "cafe_warung_nasi", "cafe_warung_cakue", "tarp_blue", "vendor_cart_wood",
           "iron_fence", "helmet_black", "helmet_white", "helmet_grey", "helmet_orange", "helmet_teal", "helmet_brown",
           "crossing_paint_black", "concrete_stained", "spbu_shop_interior", "cafe_visor", "cafe_tv", "leaf_green", "plant_stem",
           "cafe_wood_top", "cafe_roof_glass", "ac_unit_white", "ac_fan_grille", "copper_insulated", "puddle_water", "oil_stain",
           "zinc_corrugated", "train_rubber", "metal_box_grey", "paint_teal", "cafe_halo", "ballast_stone"]
    CI = {n: i for i, n in enumerate(CSL)}
    gC, gR, gF, gB, gG = new_geo(), new_geo(), new_geo(), new_geo(), new_geo()   # structure / glass / furniture / bulbs / floor
    gRF, gW = new_geo(), new_geo()                                       # roof glass / wet decals (puddles, oil)
    blights_extra = []                                                   # CSP lights added before the bulb list exists

    def cbx(gg, u0, u1, d0, d1, z0, z1, slot):
        box(gg, min(u0, u1), max(u0, u1), min(d0, d1), max(d0, d1), z0, z1, CI[slot], xf=cxf)

    def cquad(gg, a, b, c, d, n, slot):                                # quad in local (u, d, z), facing local n
        nn = (cU[0] * n[0] + cN[0] * n[1], cU[1] * n[0] + cN[1] * n[1], n[2])
        quad_facing(gg, cxf(a), cxf(b), cxf(c), cxf(d), nn, CI[slot])

    _ez, _rz = CF["roof"]["z"]
    rzf0 = lambda u: _ez + (_rz - _ez) * (1.0 - abs(u - cW / 2) / (cW / 2))   # canopy glass line (gable, ridge at cW / 2)

    def sbx(gg, u0, u1, d0, d1, z0, slot, off=-0.16, slab=None):
        """Box whose top follows the canopy pitch (user 2026-12-17: buildings under the roof are not flat boxes).
        z0 = bottom (or, with slab = thickness, a sloped slab hanging under the line)."""
        cuts = [u0] + ([cW / 2] if u0 < cW / 2 < u1 else []) + [u1]
        for ua, ub in zip(cuts, cuts[1:]):
            ta, tb = rzf0(ua) + off, rzf0(ub) + off
            ba, bb = (ta - slab, tb - slab) if slab else (z0, z0)
            P = {(0, 0, 0): (ua, d0, ba), (1, 0, 0): (ub, d0, bb), (1, 1, 0): (ub, d1, bb), (0, 1, 0): (ua, d1, ba),
                 (0, 0, 1): (ua, d0, ta), (1, 0, 1): (ub, d0, tb), (1, 1, 1): (ub, d1, tb), (0, 1, 1): (ua, d1, ta)}
            q = lambda *ks: [P[k] for k in ks]
            cquad(gg, *q((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), (0, 0, 1), slot)
            cquad(gg, *q((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), (0, 0, -1), slot)
            cquad(gg, *q((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), (0, -1, 0), slot)
            cquad(gg, *q((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)), (0, 1, 0), slot)
            cquad(gg, *q((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), (-1, 0, 0), slot)
            cquad(gg, *q((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)), (1, 0, 0), slot)

    def cpanel(gg, u, d, z, w, h, slot, n):                            # photo panel on a wall facing local direction n
        rw = (cU[0] * -n[1] + cN[0] * n[0], cU[1] * -n[1] + cN[1] * n[0], 0.0)
        photo_quad(gg, cxf((u, d, z)), rw, (0, 0, 1), w, h, CI[slot])

    # ---- floor (own object, part of the road physics: cars drive in and park on the rug) ----
    kd, run = CF["kerb_d"], CF["ramp_run"]
    ns = 16
    for k in range(ns):                                                # concrete apron from the road edge up the cut walk, no step
        ua, ub = -5.2 + (cW + 5.4) * k / ns, -5.2 + (cW + 5.4) * (k + 1) / ns
        za, zb = (z_aa(*cxy(uu_, kd - run - 1.0)) - cgz - 0.004 for uu_ in (ua, ub))   # road level 1 m out (grid cell holds the kerb)
        cquad(gG, (ua, kd - run, za), (ub, kd - run, zb), (ub, kd, 0.0), (ua, kd, 0.0), (0, 0, 1), "concrete")   # apron in the kerb cut
        cquad(gG, (ua, kd, 0.0), (ub, kd, 0.0), (ub, 2.4, 0.0), (ua, 2.4, 0.0), (0, 0, 1), "cafe_hex_paver")
    cbx(gG, -5.2, cW + 0.2, kd, 2.4, -0.6, -0.02, "concrete")             # 2 cm under the pavers: no z-fight in AC
    F = CF["floor"]
    cbx(gG, 0.0, cW, 2.4, F["band_d"], -0.6, 0.0, "concrete")          # light concrete band
    cbx(gG, 0.0, cW, F["band_d"], cD, -0.6, 0.0, "concrete_stained")  # car bay + courtyard slabs
    cbx(gG, bU, cW - 0.3, tD, cB, 0.0, 0.12, "concrete")               # seating terrace before the storefront
    cbx(gC, 0.0, cW, F["band_d"] - 0.05, F["band_d"] + 0.05, 0.0, 0.008, "cafe_yellow_line")
    cbx(gC, bU, cW - 0.3, tD - 0.05, tD + 0.05, 0.12, 0.126, "cafe_yellow_line")
    cbx(gC, cW - 0.5, cW - 0.4, F["band_d"], tD, 0.0, 0.008, "cafe_yellow_line")
    for uj in F["joints_u"]:                                           # slab joints
        cbx(gC, uj - 0.012, uj + 0.012, F["band_d"] + 0.05, bD if uj < bU else tD, -0.01, 0.008, "crossing_paint_black")
    for dj in F["joints_d"]:
        cbx(gC, 0.0, cW - 0.5, dj - 0.012, dj + 0.012, -0.01, 0.008, "crossing_paint_black")
    planters = []
    PR_ = CF.get("planter_r", 0.95)                                    # planter radius (trunk must fit, in-game 2026-10-10)
    # round planters (user 2026-12-17: 'jangan kotak bulat'): revolved cast ring with a bullnose lip, painted yellow / black
    # blocks outside + on the lip (photo user_1994_116_kerb), raw concrete inside, crushed-stone bed mounded to the trunk
    PRF = [(0.0, -0.05), (0.0, 0.26), (-0.012, 0.3), (-0.04, 0.325), (-0.085, 0.332), (-0.13, 0.325), (-0.158, 0.3),
           (-0.17, 0.26), (-0.17, 0.19)]                               # (dr from the outer face, z)
    for (tu, td) in CF["trees"]:
        seg, nstripe = 48, 14
        for s in range(seg):
            a0, a1 = 2 * math.pi * s / seg, 2 * math.pi * (s + 1) / seg
            am = (a0 + a1) / 2
            paint = "cafe_yellow_line" if (s * nstripe // seg) % 2 else "crossing_paint_black"
            PQ_ = lambda a, pr: (tu + (PR_ + pr[0]) * math.cos(a), td + (PR_ + pr[0]) * math.sin(a), pr[1])
            for i_ in range(len(PRF) - 1):
                (r0, z0), (r1, z1) = PRF[i_], PRF[i_ + 1]
                nr, nz = z1 - z0, -(r1 - r0)                           # outward / upward profile normal
                cquad(gC, PQ_(a0, PRF[i_]), PQ_(a1, PRF[i_]), PQ_(a1, PRF[i_ + 1]), PQ_(a0, PRF[i_ + 1]),
                      (nr * math.cos(am), nr * math.sin(am), nz), paint if i_ < 6 else "concrete_stained")
            ri_ = PR_ - 0.17
            for (ra, za, rb, zb) in ((ri_, 0.19, ri_ * 0.6, 0.235), (ri_ * 0.6, 0.235, 0.0, 0.25)):   # gravel mound
                cquad(gC, (tu + ra * math.cos(a0), td + ra * math.sin(a0), za), (tu + ra * math.cos(a1), td + ra * math.sin(a1), za),
                      (tu + rb * math.cos(a1), td + rb * math.sin(a1), zb), (tu + rb * math.cos(a0), td + rb * math.sin(a0), zb),
                      (0, 0, 1), "ballast_stone")
        planters.append([[list(cxy(tu + PR_ * math.cos(a), td + PR_ * math.sin(a))) for a in [2 * math.pi * i / 8 for i in range(8)]],
                         cgz - 0.3, cgz + 0.3])

    # ---- walls: white slab at the street, beige side walls, hollow bar block, hollow storefront building ----
    cbx(gC, -0.35, 0.0, 0.2, 2.6, -0.3, 4.4, "plaster_white_aged")
    cbx(gC, -0.3, 0.0, 2.6, cD, -0.3, 5.05, "cafe_wall_beige")       # side walls stop at the eave
    cbx(gC, cW, cW + 0.3, 1.2, cD, -0.3, 5.05, "cafe_wall_beige")
    t_ = 0.25
    dr0, dr1 = 1.3, 3.9                                                # bar door (opening into the lit bar)
    sbx(gC, 0.0, dr0, bD, bD + t_, -0.3, "cafe_wall_beige")         # bar block = gable house under the canopy pitch
    sbx(gC, dr1, bU, bD, bD + t_, -0.3, "cafe_wall_beige")
    sbx(gC, dr0, dr1, bD, bD + t_, 2.75, "cafe_wall_beige")
    # east side of the bar block = one wide open bar front (user photo 2026-10-10): black fascia band, cashier counter
    # with a lit house-logo panel in the opening, pendant lamps, lit menu boards on the back wall, neon house logo above
    SD_ = CF.get("side_open", {"d": [0.45, 8.6], "h": 2.75})
    sd0, sd1, oh_ = bD + SD_["d"][0], bD + SD_["d"][1], SD_["h"]
    sbx(gC, bU - t_, bU, bD, sd0, -0.3, "cafe_wall_beige")
    sbx(gC, bU - t_, bU, sd1, cD, -0.3, "cafe_wall_beige")
    sbx(gC, bU - t_, bU, sd0, sd1, oh_ + 0.45, "cafe_wall_beige")
    cbx(gC, bU - t_ - 0.02, bU + 0.06, sd0 - 0.1, sd1 + 0.1, oh_, oh_ + 0.45, "cafe_steel_black")   # black fascia band
    for d_ in (sd0 - 0.1, sd1):                                         # black jambs
        cbx(gC, bU - t_ - 0.02, bU + 0.06, d_, d_ + 0.1, 0.0, oh_, "cafe_steel_black")
    cbx(gC, bU - t_, bU + 0.02, sd0, sd1, -0.02, 0.02, "cafe_steel_black")                        # sill strip
    cx0, cx1, cd0, cd1 = bU - 1.15, bU - 0.2, sd0 + 0.25, sd0 + 1.35   # cashier counter (front corner of the opening)
    cbx(gC, cx0, cx1, cd0, cd1, 0.0, 1.05, "cafe_steel_black")
    cbx(gC, cx0 - 0.03, cx1 + 0.03, cd0 - 0.03, cd1 + 0.03, 1.05, 1.1, "cafe_wood_top")
    cbx(gC, cx1, cx1 + 0.01, cd0 + 0.18, cd1 - 0.18, 0.2, 0.9, "cafe_halo")                       # lit panel facing out
    hp_ = [(0.0, 0.0), (0.5, 0.0), (0.56, 0.42), (0.25, 0.66), (-0.06, 0.42)]                    # house logo on the panel
    for (a_, b_) in zip(hp_, hp_[1:] + hp_[:1]):
        cquad(gC, (cx1 + 0.015, cd0 + 0.3 + a_[0], 0.28 + a_[1]), (cx1 + 0.015, cd0 + 0.3 + b_[0], 0.28 + b_[1]),
              (cx1 + 0.015, cd0 + 0.3 + b_[0], 0.31 + b_[1]), (cx1 + 0.015, cd0 + 0.3 + a_[0], 0.31 + a_[1]), (1, 0, 0), "cafe_steel_black")
    cbx(gF, cx0 + 0.2, cx0 + 0.5, cd0 + 0.3, cd0 + 0.7, 1.1, 1.45, "cafe_tv")                     # POS screen
    cbx(gF, cx0 + 0.55, cx0 + 0.75, cd0 + 0.9, cd1 - 0.05, 1.1, 1.18, "metal_box_grey")           # register
    for k_ in range(4):                                                 # back bar: shelving + lit menu boards
        d_ = sd0 + 2.0 + k_ * 1.6
        cbx(gC, 0.25, 0.75, d_, d_ + 1.3, 0.0, 0.95, "cafe_steel_black")
        cbx(gC, 0.22, 0.78, d_ - 0.02, d_ + 1.32, 0.95, 1.0, "cafe_wood_top")
        for z_ in (1.5, 1.95):
            cbx(gC, 0.25, 0.55, d_, d_ + 1.3, z_, z_ + 0.03, "cafe_wood_top")
        if k_ in (1, 2):
            cbx(gC, 0.26, 0.28, d_ + 0.15, d_ + 1.15, 2.2, 2.85, "cafe_halo")                     # menu board
    for k_ in range(5):                                                 # pendant lamps over the bar
        d_ = sd0 + 1.4 + k_ * 1.5
        box(gB, bU / 2 - 0.004, bU / 2 + 0.004, d_ - 0.004, d_ + 0.004, 2.45, 3.2, 0, xf=cxf)
        cylinder(gB, 0, 0, 0.0, 0.18, 0.16, 16, 0, xf=lambda q, d_=d_: cxf((bU / 2 + q[0], d_ + q[1], 2.3 + q[2])), r_top=0.05)
        blights_extra.append(list(cxf((bU / 2, d_, 2.2))))
    sbx(gC, 0.0, bU, cD - t_, cD, -0.3, "cafe_wall_beige")             # block back
    sbx(gC, -0.3, bU, bD, cD, None, "cafe_wall_beige", off=-0.18, slab=0.2)   # sloped block roof slab
    sbx(gC, -0.3, bU, max(bD, CF["roof"]["d"][1] + 0.1), cD + 0.15, None, "zinc_corrugated", off=-0.16, slab=0.02)   # roof sheet behind the canopy
    cbx(gC, 0.0, bU, bD + t_, cD - t_, 3.2, 3.3, "cafe_interior_dark")  # bar ceiling
    for (u0_, u1_) in ((dr0 - 0.1, dr0), (dr1, dr1 + 0.1)):            # black door frame
        cbx(gC, u0_, u1_, bD - 0.05, bD + t_, 0.0, 2.85, "cafe_steel_black")
    cbx(gC, dr0 - 0.1, dr1 + 0.1, bD - 0.05, bD + t_, 2.75, 2.85, "cafe_steel_black")
    cbx(gC, 0.0, bU, bD - 0.06, bD, 0.0, 0.4, "cafe_steel_black")      # black skirting on the bar front
    cbx(gC, dr0 - 0.1, dr1 + 0.1, bD - 0.12, bD - 0.02, 3.0, 3.4, "speaker_white")
    cpanel(gC, (dr0 + dr1) / 2, bD - 0.13, 3.2, dr1 - dr0 + 0.2, 0.38, "cafe_sign_fdt", (0, -1))   # FOOD . DRINK . TALKS (lit)
    cbx(gC, bU - 0.12, bU + 0.12, bD - 0.12, bD + 0.12, 0.0, CF["roof"]["z"][0], "cafe_steel_black")   # corner column
    # bar interior: lit back wall with bottle shelves, counter with a wood top, pendant bulbs
    cbx(gC, 0.0, bU, bD + t_, cD - t_, -0.3, 0.0, "cafe_wood_top")
    cbx(gC, 0.25, bU - t_ - 0.02, cD - t_ - 0.02, cD - t_, 0.0, 3.2, "cafe_interior_wall")
    cpanel(gC, 2.4, cD - t_ - 0.04, 1.6, 3.2, 1.6, "spbu_shop_interior", (0, -1))
    cbx(gC, 0.6, 4.6, bD + 2.6, bD + 3.2, 0.0, 1.0, "cafe_steel_black")
    cbx(gC, 0.5, 4.7, bD + 2.55, bD + 3.25, 1.0, 1.06, "cafe_wood_top")
    for uu in (1.3, 2.6, 3.9):
        box(gB, *(lambda c: (c[0] - 0.004, c[0] + 0.004, c[1] - 0.004, c[1] + 0.004))((uu, bD + 2.9)), 2.4, 3.2, 0, xf=cxf)
        ellipsoid(gB, cxf((uu, bD + 2.9, 2.35)), 0.07, 0.09, 3, 8, 0)
    # storefront building: front wall above / beside the glass, lit room behind (tables, counter, TV)
    sbx(gC, bU, cW, cB, cB + t_, 3.0, "cafe_wall_beige")              # storefront front wall up to the canopy pitch
    cbx(gC, cW - 0.2, cW, cB, cB + t_, -0.3, 3.0, "cafe_wall_beige")
    sbx(gC, bU, cW, cD - t_, cD, -0.3, "cafe_wall_beige")
    cbx(gC, bU, cW, cB, cD, 3.3, 3.4, "cafe_interior_dark")            # ceiling
    sbx(gC, bU, cW + 0.3, cB, cD, None, "cafe_wall_beige", off=-0.18, slab=0.2)   # sloped roof slab
    sbx(gC, bU, cW + 0.3, CF["roof"]["d"][1] + 0.1, cD + 0.15, None, "zinc_corrugated", off=-0.16, slab=0.02)
    cbx(gC, bU, cW, cB + t_, cD - t_, -0.3, 0.0, "cafe_wood_top")      # room floor
    cbx(gC, bU + 0.1, cW - 0.3, cD - t_ - 0.02, cD - t_, 0.0, 3.3, "cafe_interior_wall")
    cbx(gC, cW - 0.3, cW - 0.28, cB + t_, cD - t_, 0.0, 3.3, "cafe_interior_wall")
    cbx(gR, bU + 0.3, cW - 0.2, cB + 0.1, cB + 0.11, 0.12, 3.0, "glass_clear")       # storefront glass (see-through)
    for k in range(6):
        uk = bU + 0.3 + (cW - 0.5 - bU) * k / 5
        cbx(gC, uk - 0.05, uk + 0.05, cB, cB + 0.14, 0.0, 3.0, "cafe_steel_black")
    cbx(gC, bU, cW, cB - 0.1, cB + 0.14, 3.0, 3.45, "cafe_steel_black")
    cbx(gC, bU + 0.3, cW - 0.2, cB, cB + 0.14, 0.0, 0.12, "cafe_steel_black")
    cbx(gC, bU + 0.3, cW - 0.2, cB - 0.02, cB + 0.14, 2.38, 2.46, "cafe_steel_black")               # transom bar
    for k in (2, 3):                                                   # pull handles on the middle doors
        uk = bU + 0.3 + (cW - 0.5 - bU) * k / 5
        for s_ in (-0.12, 0.12):
            cbx(gC, uk + s_ - 0.015, uk + s_ + 0.015, cB - 0.09, cB - 0.06, 0.8, 1.6, "metal_box_grey")
            cbx(gC, uk + s_ - 0.012, uk + s_ + 0.012, cB - 0.06, cB, 0.86, 0.9, "metal_box_grey")
            cbx(gC, uk + s_ - 0.012, uk + s_ + 0.012, cB - 0.06, cB, 1.5, 1.54, "metal_box_grey")
    # corners / edges: black skirting along both courtyard walls, steel coping on the wall tops, black edge on the street slab
    cbx(gC, 0.0, 0.025, 2.6, cD, 0.0, 0.32, "cafe_steel_black")
    cbx(gC, cW - 0.025, cW, 1.2, cB, 0.0, 0.32, "cafe_steel_black")
    cbx(gC, cW - 0.2, cW - 0.18, cB - 0.025, cB, 0.0, 0.32, "cafe_steel_black")
    cbx(gC, -0.34, 0.02, 2.58, cD, 5.05, 5.1, "cafe_steel_black")
    cbx(gC, cW - 0.02, cW + 0.32, 1.18, cD, 5.05, 5.1, "cafe_steel_black")
    cbx(gC, -0.37, 0.02, 0.18, 2.62, 4.4, 4.45, "cafe_steel_black")
    for (eu0, eu1, ed0, ed1, ez1) in ((-0.37, -0.31, 0.16, 0.22, 4.45), (-0.03, 0.02, 0.16, 0.22, 4.45),
                                      (cW - 0.03, cW + 0.33, 1.15, 1.21, 5.1)):   # rolled steel edge angles on the exposed wall ends
        cbx(gC, eu0, eu1, ed0, ed1, -0.02, ez1, "cafe_steel_black")
    cbx(gC, cW - 3.6, cW - 0.6, cD - t_ - 0.7, cD - t_, 0.0, 1.05, "cafe_steel_black")   # counter
    cbx(gC, cW - 3.65, cW - 0.55, cD - t_ - 0.75, cD - t_, 1.05, 1.1, "cafe_wood_top")
    cbx(gC, bU + 1.0, bU + 2.6, cD - t_ - 0.05, cD - t_ - 0.02, 1.6, 2.5, "cafe_tv")
    for (iu, idd) in ((bU + 1.2, cB + 1.4), (bU + 3.2, cB + 1.6), (bU + 5.0, cB + 1.3), (bU + 2.2, cB + 3.2)):
        box(gB, iu - 0.004, iu + 0.004, idd - 0.004, idd + 0.004, 2.55, 3.3, 0, xf=cxf)
        ellipsoid(gB, cxf((iu, idd, 2.5)), 0.08, 0.1, 3, 8, 0)
    # wall lamps, speaker, "1994 COFFEE" letters, house logo
    lamps = ((0.8, 1.7, bD, (0, -1)), (bU - 1.0, 1.7, bD, (0, -1)), (0.0, 3.0, 2.5, (1, 0)), (cW, 2.6, 10.0, (-1, 0)),
             (bU + 0.6, 2.2, cB, (0, -1)), (cW - 0.8, 2.2, cB, (0, -1)))
    for (lu, lz, ld, n) in lamps:
        cu_, cd_ = lu + n[0] * 0.08, ld + n[1] * 0.08
        lx_ = lambda q, cu_=cu_, cd_=cd_: cxf((cu_ + q[0], cd_ + q[1], q[2]))
        cylinder(gC, 0, 0, lz, lz + 0.26, 0.055, 16, CI["cafe_steel_black"], xf=lx_)           # up/down wall tube
        cylinder(gC, 0, 0, lz - 0.012, lz, 0.045, 16, CI["cafe_bulb_warm"], xf=lx_)
        cylinder(gC, 0, 0, lz + 0.26, lz + 0.272, 0.045, 16, CI["cafe_bulb_warm"], xf=lx_)
        cbx(gC, lu - n[0] * 0.0, lu + n[0] * 0.03 + (0.02 if n[0] == 0 else 0), ld + n[1] * 0.03 - (0.02 if n[1] == 0 else 0),
            ld + n[1] * 0.0 + (0.02 if n[1] == 0 else 0), lz + 0.1, lz + 0.16, "cafe_steel_black")   # wall arm
    cbx(gC, bU, bU + 0.3, bD + 0.2, bD + 0.55, 3.15, 3.55, "cafe_steel_black")   # speaker box

    def text_geo(gg, text, size, u0, z0, d_wall, slot, out=0.04, extrude=0.02, grow=1.0):
        cu = bpy.data.curves.new("TMP_TXT", "FONT")
        cu.body, cu.size, cu.extrude = text, size, extrude
        cu.space_character = 1.15
        ob = bpy.data.objects.new("TMP_TXT", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        oe = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = oe.to_mesh()
        xs_ = [v.co.x for v in me.vertices] or [0.0]; ys_ = [v.co.y for v in me.vertices] or [0.0]
        cx_, cy_ = (min(xs_) + max(xs_)) / 2, (min(ys_) + max(ys_)) / 2       # grow: scale about the text centre (halo)
        gx_ = lambda x: cx_ + (x - cx_) * grow
        gy_ = lambda y: cy_ + (y - cy_) * (1 + (grow - 1) * 3.0)              # halo spreads more vertically (thin text)
        add(gg, [cxf((u0 + gx_(v.co.x), d_wall - out - v.co.z, z0 + gy_(v.co.y))) for v in me.vertices],
            [tuple(p.vertices) for p in me.polygons], CI[slot])
        oe.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    text_geo(gC, "1994", 0.62, bU + 1.2, 4.05, cB, "cafe_letters", out=0.07)          # halo letters: stand 7 cm off the wall
    text_geo(gC, "COFFEE", 0.62, bU + 3.0, 4.05, cB, "cafe_letters", out=0.07)
    # warm back-lit halo on the wall behind the letters (user photo 2026-10-10 'agak nyala'): bigger flat copy, emissive
    for (tx_, u_) in (("1994", bU + 1.2), ("COFFEE", bU + 3.0)):
        for k_, sc_ in enumerate((1.03, 1.07)):
            text_geo(gW, tx_, 0.62, u_, 4.05, cB, "cafe_halo", grow=sc_,
                     out=0.004 + 0.002 * k_, extrude=0.001)          # both faces (one-sided decals cull)
    hd0, hz0 = bD + 3.6, 3.55                                          # neon house logo on the block's east side (above the bar opening)
    house = [(x * 1.7, y * 1.7) for x, y in [(-0.28, 0.0), (0.28, 0.0), (0.32, 0.55), (0.0, 0.85), (-0.32, 0.55)]]   # neon, photo size
    hp = [(hd0 + x, hz0 + y) for x, y in house]
    for (a_, b_) in list(zip(hp, hp[1:] + hp[:1])) + [(hp[4], hp[2]), (hp[3], (hd0, hz0))]:
        dd_, dz_ = b_[0] - a_[0], b_[1] - a_[1]
        L_ = math.hypot(dd_, dz_)
        od, oz = -dz_ / L_ * 0.022, dd_ / L_ * 0.022
        uu = bU + 0.005
        cquad(gC, (uu, a_[0] + od, a_[1] + oz), (uu, b_[0] + od, b_[1] + oz), (uu, b_[0] - od, b_[1] - oz), (uu, a_[0] - od, a_[1] - oz),
              (1, 0, 0), "cafe_logo_gold")
    # mural (whole figure + 1994) on the east wall, two AC units up at the back corner
    cpanel(gC, cW - 0.02, CF["mural"]["d"], CF["mural"]["z"], CF["mural"]["w"], CF["mural"]["h"], "cafe_mural", (-1, 0))
    from braga_geo import ac_outdoor                                   # phase B 2026-10-10: real AC units (fan grille, brackets, pipes)
    for d_ac in (cB - 1.75, cB - 0.85):                                # on the east wall (local u = cW, facing -u)
        ac_outdoor(gC, lambda q, d_ac=d_ac: cxf((cW - q[1], d_ac - 0.39 + q[0], 4.2 + q[2])),
                   {"casing": CI["ac_unit_white"], "grille": CI["ac_fan_grille"], "pipe": CI["copper_insulated"],
                    "bracket": CI["cafe_steel_black"]}, pipe_up=1.6)

    # ---- helmets on hooks (west wall): shell with an open face / dark visor, inner liner, chin strap ----
    def helmet(c, shell, full, yaw_out=(1, 0)):
        R_, H_ = 0.15, 0.16
        rings, seg = 7, 14
        P_ = {}
        for i in range(rings + 1):
            th = math.radians(-35 + (125 * i / rings))                 # from below the equator up to the crown
            for j in range(seg):
                ph = 2 * math.pi * j / seg
                x_, y_ = math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph)
                P_[(i, j)] = (c[0] + R_ * 1.08 * x_, c[1] + R_ * 0.95 * y_, c[2] + H_ * math.sin(th))
        for i in range(rings):
            for j in range(seg):
                a, b, cc, d = P_[(i, j)], P_[(i, (j + 1) % seg)], P_[(i + 1, (j + 1) % seg)], P_[(i + 1, j)]
                ph = 2 * math.pi * (j + 0.5) / seg
                front = math.cos(ph) > 0.55 and 1 <= i <= 4            # face opening toward the room (+u)
                slot = ("cafe_visor" if full else "cafe_interior_dark") if front else shell
                if front and not full:
                    k_ = 0.82                                          # open face: recessed liner
                    a, b, cc, d = ((c[0] + (p[0] - c[0]) * k_, p[1], p[2]) for p in (a, b, cc, d))
                n_ = (math.cos(ph), math.sin(ph), 0.3)
                cquad(gF, a, b, cc, d, n_, slot)
        cbx(gF, c[0] - 0.01, c[0] + 0.01, c[1] - 0.12, c[1] - 0.11, c[2] - 0.32, c[2] - 0.05, "crossing_paint_black")   # strap
        cbx(gF, c[0] - 0.01, c[0] + 0.01, c[1] + 0.11, c[1] + 0.12, c[2] - 0.32, c[2] - 0.05, "crossing_paint_black")
        cbx(gF, -0.05 + 0.0, 0.0 + 0.02, c[1] - 0.01, c[1] + 0.01, c[2] + 0.12, c[2] + 0.15, "cafe_steel_black")       # hook
    hcols = ["helmet_black", "helmet_black", "helmet_white", "helmet_grey", "helmet_orange", "helmet_teal", "helmet_brown",
             "helmet_black", "helmet_white"]
    HM = CF["helmets"]
    for r_, hz_ in enumerate(HM["rows_z"]):
        cbx(gF, 0.0, 0.05, HM["d"][0] - 0.2, HM["d"][1] + 0.2, hz_ + 0.15, hz_ + 0.19, "cafe_steel_black")   # rail
        n_h = int((HM["d"][1] - HM["d"][0]) / HM["pitch"]) + 1
        for k in range(n_h):
            hd_ = HM["d"][0] + k * HM["pitch"] + (HM["pitch"] / 2 if r_ % 2 else 0.0)
            if hd_ > HM["d"][1]:
                continue
            key = _zl.crc32(f"h{r_}{k}".encode())
            helmet((0.2, hd_, hz_), hcols[key % len(hcols)], full=(key >> 4) % 3 == 0)

    # ---- glass gable roof: straight rafters + purlins, glass on both slopes, warm bulbs at the grid nodes ----
    RF = CF["roof"]
    d0r, d1r = RF["d"]
    ez, rz = RF["z"]
    um = cW / 2
    rzf = lambda u: ez + (rz - ez) * (1.0 - abs(u - um) / um)
    for (u_a, u_b) in ((0.0, um), (cW, um)):
        for nz_ in (1, -1):                                            # dirty roof glass, seen from above AND below
            cquad(gRF, (u_a, d0r, ez + 0.02), (u_b, d0r, rz + 0.02), (u_b, d1r, rz + 0.02), (u_a, d1r, ez + 0.02), (0, 0, nz_),
                  "cafe_roof_glass")

    def beam(a, b, w, h):                                              # straight steel beam, a / b = top centre points (u, d, z)
        du, dd = b[0] - a[0], b[1] - a[1]
        L_ = math.hypot(du, dd)
        pu, pd = -dd / L_ * w / 2, du / L_ * w / 2
        A = lambda p, s, z_: (p[0] + s * pu, p[1] + s * pd, p[2] + z_)
        cquad(gC, A(a, -1, 0), A(b, -1, 0), A(b, 1, 0), A(a, 1, 0), (0, 0, 1), "cafe_steel_black")
        cquad(gC, A(a, -1, -h), A(a, 1, -h), A(b, 1, -h), A(b, -1, -h), (0, 0, -1), "cafe_steel_black")
        for s in (-1, 1):
            cquad(gC, A(a, s, -h), A(b, s, -h), A(b, s, 0), A(a, s, 0), (s * pu, s * pd, 0), "cafe_steel_black")
    nd_ = int(round((d1r - d0r) / RF["grid_d"]))
    for j in range(nd_ + 1):
        dj = d0r + (d1r - d0r) * j / nd_
        w_, h_ = (0.16, 0.32) if j in (0, nd_) else (0.08, 0.16)         # gable ends = heavy RHS frame (photos)
        for u_a in (0.0, cW):
            beam((u_a, dj, ez), (um, dj, rz), w_, h_)
    pf = [k / (RF["purlins"] + 1) for k in range(1, RF["purlins"] + 1)]
    pus = [um * f for f in pf] + [cW - um * f for f in pf]
    for uu in pus:
        beam((uu, d0r, rzf(uu)), (uu, d1r, rzf(uu)), 0.06, 0.1)
    for sg_ in (-1, 1):                                                # folded ridge cap over the glass
        cquad(gC, (um, d0r - 0.08, rz + 0.06), (um, d1r + 0.08, rz + 0.06), (um + sg_ * 0.22, d1r + 0.08, rzf(um + sg_ * 0.22) + 0.04),
              (um + sg_ * 0.22, d0r - 0.08, rzf(um + sg_ * 0.22) + 0.04), (0, 0, 1), "cafe_steel_black")
        cquad(gC, (um, d0r - 0.08, rz + 0.055), (um + sg_ * 0.22, d0r - 0.08, rzf(um + sg_ * 0.22) + 0.035),
              (um + sg_ * 0.22, d1r + 0.08, rzf(um + sg_ * 0.22) + 0.035), (um, d1r + 0.08, rz + 0.055), (0, 0, -1), "cafe_steel_black")
    for (uu, dj_) in ((0.0, d0r), (cW, d0r)):                          # knee braces at the front gable corners
        sg_ = 1 if uu == 0.0 else -1
        beam((uu, dj_, ez - 1.1), (uu + sg_ * 1.1, dj_, rzf(uu + sg_ * 1.1) - 0.3), 0.08, 0.08)
    for uu, w_, h_ in ((0.0, 0.16, 0.24), (cW, 0.16, 0.24), (um, 0.14, 0.22)):
        beam((uu, d0r, rzf(uu)), (uu, d1r, rzf(uu)), w_, h_)
    for uu in (0.12, cW - 0.12):
        cbx(gC, uu - 0.11, uu + 0.11, d0r - 0.11, d0r + 0.11, 0.0, ez, "cafe_steel_black")
        cbx(gC, uu - 0.17, uu + 0.17, d0r - 0.17, d0r + 0.17, 0.0, 0.012, "cafe_steel_black")   # base plate
        for (bx_, by_) in ((-0.13, -0.13), (0.13, -0.13), (-0.13, 0.13), (0.13, 0.13)):        # anchor bolts
            cylinder(gC, 0, 0, 0.012, 0.05, 0.012, 6, CI["metal_box_grey"], xf=lambda q, uu=uu, bx_=bx_, by_=by_: cxf((uu + bx_ + q[0], d0r + by_ + q[1], q[2])))
    blights = []
    bus_ = [um * k / 4 for k in (1, 2, 3)] + [cW - um * k / 4 for k in (1, 2, 3)]   # bulb lines (sparser than the purlins)
    for uu in bus_ + [um]:
        for j in range(nd_ + 1):
            dj = d0r + (d1r - d0r) * j / nd_
            if uu < bU and dj > bD:
                continue
            zb_ = rzf(uu) - 0.5
            box(gB, uu - 0.004, uu + 0.004, dj - 0.004, dj + 0.004, zb_ + 0.06, rzf(uu) - 0.14, 0, xf=cxf)
            ellipsoid(gB, cxf((uu, dj, zb_)), 0.06, 0.075, 3, 8, 0)
            if (j + int(uu)) % 3 == 0:
                blights.append(list(cxf((uu, dj, zb_ - 0.15))))
    blights += [list(cxf((2.6, bD + 2.0, 2.3))), list(cxf((bU + 3.4, cB + 2.0, 2.6)))] + blights_extra   # bar + storefront room

    # ---- rug (car bay, car-sized, portrait), camping chairs + small round tables ----
    RG = CF["rug"]
    photo_quad(gF, cxf((RG["u"], RG["d"], 0.012)), (cU[0], cU[1], 0.0), (cN[0], cN[1], 0.0), RG["w"], RG["l"], CI["cafe_rug"])

    def chair(u, d, a, z=0.0):                                         # black folding camping chair (sling seat / back, arms)
        ca, sa = math.cos(a), math.sin(a)
        fx = lambda q: cxf((u + ca * q[0] - sa * q[1], d + sa * q[0] + ca * q[1], z + q[2]))
        quad_facing(gF, fx((-0.25, -0.2, 0.44)), fx((0.25, -0.2, 0.44)), fx((0.25, 0.18, 0.38)), fx((-0.25, 0.18, 0.38)),
                    (0, 0, 1), CI["cafe_fabric_black"])
        quad_facing(gF, fx((-0.25, 0.18, 0.38)), fx((0.25, 0.18, 0.38)), fx((0.25, 0.3, 0.92)), fx((-0.25, 0.3, 0.92)),
                    (-sa * 0 + 0, 0, 0.3), CI["cafe_fabric_black"])
        quad_facing(gF, fx((-0.25, 0.3, 0.92)), fx((0.25, 0.3, 0.92)), fx((0.25, 0.18, 0.38)), fx((-0.25, 0.18, 0.38)),
                    (0, 0, -0.3), CI["cafe_fabric_black"])
        for sx in (-0.27, 0.27):
            box(gF, sx - 0.015, sx + 0.015, -0.24, 0.2, 0.0, 0.03, CI["cafe_steel_black"], xf=fx)      # skid
            for sy in (-0.21, 0.17):
                box(gF, sx - 0.012, sx + 0.012, sy - 0.012, sy + 0.012, 0.0, 0.64, CI["cafe_steel_black"], xf=fx)
            box(gF, sx - 0.03, sx + 0.03, -0.24, 0.2, 0.62, 0.66, CI["cafe_fabric_black"], xf=fx)    # armrest
            box(gF, sx - 0.012, sx + 0.012, 0.26, 0.3, 0.38, 0.95, CI["cafe_steel_black"], xf=fx)    # back post

    def table(u, d, z=0.0, r=0.3, h=0.55):
        cylinder(gF, 0, 0, h - 0.03, h, r, 16, CI["cafe_steel_black"], xf=lambda q: cxf((u + q[0], d + q[1], z + q[2])))
        cylinder(gF, 0, 0, 0.0, h - 0.03, 0.025, 6, CI["cafe_steel_black"], xf=lambda q: cxf((u + q[0], d + q[1], z + q[2])))
        cylinder(gF, 0, 0, 0.0, 0.02, 0.22, 12, CI["cafe_steel_black"], xf=lambda q: cxf((u + q[0], d + q[1], z + q[2])))
    for (tu, td, tz, n_c) in CF["seating"]:
        table(tu, td, tz)
        for k in range(n_c):
            a_ = 2 * math.pi * k / n_c + (_zl.crc32(f"{tu}{td}{k}".encode()) % 40 - 20) / 100.0
            cu_, cd_ = tu + 0.72 * math.sin(a_), td - 0.72 * math.cos(a_)
            chair(cu_, cd_, a_, tz)
    # small extras: teal bin, A-board, potted plants at the terrace
    cylinder(gF, 0, 0, 0.0, 0.75, 0.22, 12, CI["helmet_teal"], xf=lambda q: cxf((0.5 + q[0], 2.9 + q[1], q[2])))
    cbx(gF, bU + 0.45, bU + 1.05, tD - 0.6, tD - 0.55, 0.0, 1.1, "cafe_steel_black")
    cpanel(gF, bU + 0.75, tD - 0.62, 0.65, 0.5, 0.75, "cafe_warung_nasi", (0, -1))
    for (pu, pd_) in ((cW - 0.9, tD + 0.4), (bU + 0.6, cB - 0.4)):
        cylinder(gF, 0, 0, 0.12, 0.55, 0.25, 12, CI["crossing_paint_black"], xf=lambda q, pu=pu, pd_=pd_: cxf((pu + q[0], pd_ + q[1], q[2])))
        shrub_at(gF, *cxy(pu, pd_), cgz + 0.55, 0.32, CI["leaf_green"], CI["plant_stem"])

    # ---- warung next door: two carts, banners, blue tarp ----
    wu0, wu1 = CF["warung_u"]
    cbx(gF, wu0, wu1, 0.9, 1.0, 0.0, 2.9, "vendor_cart_wood")
    cpanel(gF, wu0 + 1.4, 0.88, 2.1, 2.6, 1.1, "cafe_warung_nasi", (0, -1))
    cpanel(gF, wu0 + 3.6, 0.88, 2.1, 2.2, 1.1, "cafe_warung_cakue", (0, -1))
    from braga_geo import gerobak                                      # phase D: real push carts (spoked wheels, glass case)
    for (cu_, paint_) in ((wu0 + 1.25, "speaker_white"), (wu0 + 3.55, "paint_teal")):
        gerobak(gF, lambda q, cu_=cu_: cxf((cu_ + q[0], 0.5 + q[1], q[2])),
                {"wood": CI["vendor_cart_wood"], "paint": CI[paint_], "alu": CI["metal_box_grey"], "glass": CI["glass_clear"],
                 "roof": CI["zinc_corrugated"], "tyre": CI["train_rubber"], "steel": CI["cafe_steel_black"]}, L=1.7, D=0.6, roof=False)
    cquad(gF, (wu0 - 0.2, -0.4, 2.7), (wu1, -0.4, 2.7), (wu1, 1.0, 3.1), (wu0 - 0.2, 1.0, 3.1), (0, 0, 1), "tarp_blue")
    cquad(gF, (wu0 - 0.2, -0.4, 2.69), (wu0 - 0.2, 1.0, 3.09), (wu1, 1.0, 3.09), (wu1, -0.4, 2.69), (0, 0, -1), "tarp_blue")
    for uu in (wu0 - 0.1, wu1 - 0.1):
        cbx(gF, uu - 0.04, uu + 0.04, -0.44, -0.36, 0.0, 2.7, "vendor_cart_wood")
    # east neighbour: black iron fence + white pillar
    fu0, fu1 = CF["fence_u"]
    cbx(gC, fu0, fu0 + 0.5, 0.2, 0.7, 0.0, 2.2, "plaster_white_aged")
    photo_quad(gC, cxf(((fu0 + 0.5 + fu1) / 2, 0.45, 0.95)), (cU[0], cU[1], 0.0), (0, 0, 1), fu1 - fu0 - 0.5, 1.9, CI["iron_fence"])
    photo_quad(gC, cxf(((fu0 + 0.5 + fu1) / 2, 0.46, 0.95)), (-cU[0], -cU[1], 0.0), (0, 0, 1), fu1 - fu0 - 0.5, 1.9, CI["iron_fence"])

    cprops = {"source": "user photos user_1994_* (2026-10-05)", "status": CF["status"]}
    rings = list(planters)
    for (a0, a1, b0, b1) in ((-0.35, 0.0, 0.2, cD), (cW, cW + 0.3, 1.2, cD), (0.0, dr0, bD, bD + t_), (dr1, bU, bD, bD + t_),
                             (bU - t_, bU, bD, cD), (bU, cW, cB, cB + 0.15)):
        rings.append([[list(cxy(a0, b0)), list(cxy(a1, b0)), list(cxy(a1, b1)), list(cxy(a0, b1))], cgz - 0.5, cgz + 4.0])
    place("CAFE1994_FLOOR", gG, "ROAD", CSL, props=dict(cprops, note="physics: joins COLLISION_ROAD"))
    junction_roads.append("CAFE1994_FLOOR")
    for ug_ in (0.0, cW):                                              # gutters along both low roof edges + downpipes
        sg_ = 1 if ug_ == 0.0 else -1
        cbx(gC, ug_ - sg_ * 0.02, ug_ + sg_ * 0.16, d0r - 0.1, d1r + 0.1, ez - 0.14, ez - 0.02, "cafe_steel_black")
        cbx(gC, ug_ + sg_ * 0.14, ug_ + sg_ * 0.16, d0r - 0.1, d1r + 0.1, ez - 0.02, ez + 0.04, "cafe_steel_black")
        for dp_ in (d0r + 0.2, d1r - 0.2):
            cbx(gC, ug_ + sg_ * 0.03, ug_ + sg_ * 0.11, dp_ - 0.04, dp_ + 0.04, 0.05, ez - 0.14, "copper_insulated")
            cbx(gC, ug_ + sg_ * 0.02, ug_ + sg_ * 0.22, dp_ - 0.06, dp_ + 0.06, 0.0, 0.08, "copper_insulated")    # shoe
    stn_ = CF.get("stanchions", [])
    for (sa_, sb_) in zip(stn_, stn_[1:]):                             # black stanchions + yellow / black chain (car display)
        for (su_, sd_) in (sa_, sb_):
            cbx(gF, su_ - 0.16, su_ + 0.16, sd_ - 0.16, sd_ + 0.16, 0.0, 0.03, "cafe_steel_black")
            cbx(gF, su_ - 0.025, su_ + 0.025, sd_ - 0.025, sd_ + 0.025, 0.03, 0.92, "cafe_steel_black")
            cbx(gF, su_ - 0.04, su_ + 0.04, sd_ - 0.04, sd_ + 0.04, 0.92, 0.97, "cafe_steel_black")
        L_ = math.dist(sa_, sb_)
        nseg_ = max(2, int(L_ / 0.12))
        for k in range(nseg_):                                         # sagging chain, alternate links yellow / black
            t0, t1 = k / nseg_, (k + 1) / nseg_
            sag = lambda t: 0.85 - 0.22 * 4 * t * (1 - t)
            p0 = (sa_[0] + (sb_[0] - sa_[0]) * t0, sa_[1] + (sb_[1] - sa_[1]) * t0)
            p1 = (sa_[0] + (sb_[0] - sa_[0]) * t1, sa_[1] + (sb_[1] - sa_[1]) * t1)
            cquad(gF, (p0[0], p0[1], sag(t0) - 0.02), (p1[0], p1[1], sag(t1) - 0.02), (p1[0], p1[1], sag(t1) + 0.02),
                  (p0[0], p0[1], sag(t0) + 0.02), (-(p1[1] - p0[1]), p1[0] - p0[0], 0), "cafe_yellow_line" if k % 2 else "crossing_paint_black")
            cquad(gF, (p0[0], p0[1], sag(t0) + 0.02), (p1[0], p1[1], sag(t1) + 0.02), (p1[0], p1[1], sag(t1) - 0.02),
                  (p0[0], p0[1], sag(t0) - 0.02), ((p1[1] - p0[1]), -(p1[0] - p0[0]), 0), "cafe_yellow_line" if k % 2 else "crossing_paint_black")
    for (pu_, pd_, pw_, ph_, rot_, sl_) in CF.get("wet_decals", []):  # puddles + oil stains (phase B, rain city)
        c_, s_ = math.cos(math.radians(rot_)), math.sin(math.radians(rot_))
        crn = [(pu_ + (x * c_ - y * s_), pd_ + (x * s_ + y * c_)) for x, y in ((-pw_ / 2, -ph_ / 2), (pw_ / 2, -ph_ / 2), (pw_ / 2, ph_ / 2), (-pw_ / 2, ph_ / 2))]
        add(gW, [cxf((u_, d_, 0.008)) for u_, d_ in crn], [(0, 1, 2, 3)], CI[sl_])
        gW["uvs"][-4:] = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    place("CAFE1994_BUILDING", gC, "BUILDINGS_HIGH", CSL, uv="mixed", props=dict(cprops, wall_rings=json.dumps(rings)))
    place("CAFE1994_GLASS", gR, "BUILDINGS_HIGH", ["glass_clear"], props=cprops).visible_shadow = False
    rf_ = place("CAFE1994_ROOF_GLASS", gRF, "BUILDINGS_HIGH", CSL, uv="mixed", props=cprops)
    rf_.visible_shadow = False
    rf_["ac_alpha_blend"] = True
    wd_ = place("CAFE1994_WET_DECALS", gW, "STREET_FURNITURE", CSL, uv="keep", props=dict(cprops, note="alpha-blended puddles / oil"))
    wd_.visible_shadow = False
    wd_["ac_alpha_blend"] = True
    place("CAFE1994_FURNITURE", gF, "STREET_FURNITURE", CSL, uv="mixed", props=cprops)
    bl_ = place("CAFE1994_BULBS", gB, "STREET_FURNITURE", ["cafe_bulb_warm"], props=cprops)
    bl_.visible_shadow = False                                         # hundreds of tiny bulbs + wires: dotted shadows in game
    bl_["csp_lights"] = json.dumps(blights)
    bl_["csp_light_cfg"] = json.dumps(CF["lights"])
    cpreset = tree_cfg["presets"]["shade_spreading"]
    for k, (tu, td) in enumerate(CF["trees"]):
        if CF.get("tree_shapes"):                                      # hand-shaped from the photos (user 2026-12-17: 'sama persis')
            sp_ = CF["tree_shapes"][k]
            txf_ = lambda q: (cU[0] * q[0] + cN[0] * q[1], cU[1] * q[0] + cN[1] * q[1], q[2])
            tg = tree_generator.build_custom(sp_, 1994 + k, cpreset["bark_material"], cpreset["leaf_material"], xf=txf_)
            tme_ = create_shared_mesh(f"TREE_CAFE1994_{k:02d}_MESH", tg, [mat(m) for m in tg["material_slots"]])
            place(f"TREE_CAFE1994_{k:02d}", None, "VEGETATION", [], loc=cxf((tu, td, 0.24)), mesh=tme_,
                  props={"status": "1994 Coffee planter tree, hand-shaped from SV 2023 + user photos", "name": sp_.get("name", "")})
            continue
        key = (cpreset["name"], k % 3)
        if key not in tree_meshes:
            tg = tree_generator.build_tree(cpreset, "LOD0", k % 3)
            tree_meshes[key] = create_shared_mesh(f"TREE_{cpreset['name'].upper()}_{k % 3}_MESH", tg,
                                                  [mat(m) for m in tg["material_slots"]])
        tobj = place(f"TREE_CAFE1994_{k:02d}", None, "VEGETATION", [], loc=cxf((tu, td, 0.27)), mesh=tree_meshes[key],
                     props={"status": "1994 Coffee planter tree", "preset": cpreset["name"], "tree_height_m": CF["tree_height"]})
        s_ = CF["tree_height"] / cpreset["ref_height_m"]
        tobj.scale = (s_, s_, s_)

    REPORT["spbu"] = {"lights": canopy_lights}
    bpy.data.objects["SPBU_CANOPY"]["csp_lights"] = json.dumps(canopy_lights)
    bpy.data.objects["SPBU_CANOPY"]["csp_light_cfg"] = json.dumps(SP["light"])

    # ---- VIADUCT LOOP (2026-10-06): Cikapundung valley terrain, river channel, Viaduk railway bridge, rail embankment.
    # data/braga_crossing/viaduct_loop.json; roads = junction legs VIADUCT / PERINTIS_* / KEBON_JUKUT (blockout params) ----
    VT, VR, VB, VE = VL["terrain"], VL["river"], VL["bridge"], VL["embankment"]
    riv = [q for q in chain(ways, nodes, VR["osm_ways"]) if VR["clip_y"][0] <= q[1] <= VR["clip_y"][1]]
    if riv[0][1] > riv[-1][1]:
        riv = riv[::-1]
    riv = densify(riv, 2.0)
    rhw = VR["width_m"] / 2

    def on_any_road(q, margin):
        return in_other_road(q, "", margin)

    g = new_geo()                                                          # valley terrain grid (hole over the river)
    cm_ = VT["cell_m"]
    nx_c = int((VT["x"][1] - VT["x"][0]) / cm_)
    ny_c = int((VT["y"][1] - VT["y"][0]) / cm_)
    for ix in range(nx_c):
        for iy in range(ny_c):
            xa, ya = VT["x"][0] + ix * cm_, VT["y"][0] + iy * cm_
            xb, yb = xa + cm_, ya + cm_
            c_ = ((xa + xb) / 2, (ya + yb) / 2)
            if dist_poly(c_, riv) < rhw + VR["wall_thickness_m"] + cm_ * 0.5 and not on_any_road(c_, 0.5):
                continue
            quad_facing(g, (xa, ya, z_road(ya, xa) - 0.2), (xb, ya, z_road(ya, xb) - 0.2), (xb, yb, z_road(yb, xb) - 0.2),
                        (xa, yb, z_road(yb, xa) - 0.2), (0, 0, 1), 0)
    place("GROUND_VALLEY_CIKAPUNDUNG", g, "GROUND", [VT["material"]], props={"status": VL["valley"]["status"]})

    g = new_geo()                                                          # river: bed, water, stone walls (open channel)
    gw = new_geo()
    for i in range(len(riv) - 1):
        a_, b_ = riv[i], riv[i + 1]
        mid = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
        covered = on_any_road(mid, 1.0)
        dx_, dy_ = b_[0] - a_[0], b_[1] - a_[1]
        L = math.hypot(dx_, dy_) or 1.0
        nx_, ny_ = -dy_ / L, dx_ / L
        za, zb = z_road(a_[1], a_[0]), z_road(b_[1], b_[0])

        def P_(q, d, z, nx_=nx_, ny_=ny_):
            return (q[0] + nx_ * d, q[1] + ny_ * d, z)
        zbed_a, zbed_b = za - VR["bed_below_road_m"], zb - VR["bed_below_road_m"]
        quad_facing(g, P_(a_, -rhw, zbed_a), P_(b_, -rhw, zbed_b), P_(b_, rhw, zbed_b), P_(a_, rhw, zbed_a), (0, 0, 1), 1)
        quad_facing(gw, P_(a_, -rhw, za - VR["water_below_road_m"]), P_(b_, -rhw, zb - VR["water_below_road_m"]),
                    P_(b_, rhw, zb - VR["water_below_road_m"]), P_(a_, rhw, za - VR["water_below_road_m"]), (0, 0, 1), 0)
        top = -0.25 if covered else VR["wall_top_above_road_m"]
        for sd in (1, -1):
            d0, d1 = sd * rhw, sd * (rhw + VR["wall_thickness_m"])
            quad_facing(g, P_(a_, d0, zbed_a), P_(b_, d0, zbed_b), P_(b_, d0, zb + top), P_(a_, d0, za + top),
                        (-nx_ * sd, -ny_ * sd, 0), 0)                                                    # inner face
            quad_facing(g, P_(a_, d0, za + top), P_(b_, d0, zb + top), P_(b_, d1, zb + top), P_(a_, d1, za + top), (0, 0, 1), 0)
            if not covered:
                quad_facing(g, P_(a_, d1, za - 0.25), P_(b_, d1, zb - 0.25), P_(b_, d1, zb + top), P_(a_, d1, za + top),
                            (nx_ * sd, ny_ * sd, 0), 0)                                                   # parapet outer face
    place("RIVER_CIKAPUNDUNG_CHANNEL", g, "GROUND", [VE["material"], "soil"], props={"source": VR["source"], "status": "ESTIMATED depth"})
    place("RIVER_CIKAPUNDUNG_WATER", gw, "GROUND", ["river_water"], props={"source": VR["source"]})

    # railway structures (round 2, user photos sv2024_viaduk_perintis / sv2024_viaduct_river_east: 'khas Belanda'):
    # white-painted concrete deck with a deep fascia + cornice, bents of chamfered square columns, batu kali
    # abutments with wing walls, low parapet rail, HAVANA + spray tags, rust / soot run-off; embankments in batu kali
    def s_at_x(x_):
        return bisect(lambda s: track1.at(s)[0] - x_, 0, track1.length)

    def tq(s_, l_):
        return track1.offset_point(s_, l_)
    sA, sB = s_at_x(VB["x"][0]), s_at_x(VB["x"][1])
    latN, latS = VB["deck_extra_m"] + 1.5, -(d12 + VB["deck_extra_m"] + 1.5)   # deck edges (track_01 lateral, + = north)
    BS = ["plaster_white_aged", "concrete_stained", "stone_batukali", "metal_dark", "graffiti_tags", "braga_havana",
          "sign_board_yellow", "utility_rust_heavy"]
    g = new_geo()
    zt_ = ZG - 0.02
    zd = zt_ - VB["deck_thickness_m"]                                       # soffit
    n_ = max(2, int((sB - sA) / 1.5))

    def sbox(u0, u1, la, lb, z0, z1, m_):
        """Box between laterals la < lb along the track (top, bottom, both long faces; ends are hidden)."""
        a0, a1, b0, b1 = tq(u0, la), tq(u1, la), tq(u0, lb), tq(u1, lb)
        tn_ = track1.normal(u0)
        quad_facing(g, (*a0, z1), (*a1, z1), (*b1, z1), (*b0, z1), (0, 0, 1), m_)
        quad_facing(g, (*a0, z0), (*b0, z0), (*b1, z0), (*a1, z0), (0, 0, -1), m_)
        quad_facing(g, (*a0, z0), (*a1, z0), (*a1, z1), (*a0, z1), (-tn_[0], -tn_[1], 0), m_)
        quad_facing(g, (*b0, z0), (*b1, z0), (*b1, z1), (*b0, z1), (tn_[0], tn_[1], 0), m_)
    for i in range(n_):
        u0, u1 = sA + (sB - sA) * i / n_, sA + (sB - sA) * (i + 1) / n_
        tn = track1.normal(u0)
        sbox(u0, u1, latS + 0.3, latN - 0.3, zd + 0.15, zt_, 1)                     # deck slab
        sbox(u0, u1, latN - 0.3, latN + 0.05, zd, zt_ + 0.12, 0)                    # fascia N: band, cornice, drip
        sbox(u0, u1, latN - 0.3, latN + 0.18, zt_ + 0.12, zt_ + 0.45, 0)
        sbox(u0, u1, latN - 0.3, latN + 0.12, zd - 0.05, zd + 0.18, 0)
        sbox(u0, u1, latS - 0.05, latS + 0.3, zd, zt_ + 0.12, 0)                    # fascia S
        sbox(u0, u1, latS - 0.18, latS + 0.3, zt_ + 0.12, zt_ + 0.45, 0)
        sbox(u0, u1, latS - 0.12, latS + 0.3, zd - 0.05, zd + 0.18, 0)
        if i % 3 == 0:                                                            # parapet rail posts + 2 rails
            for l_ in (latN - 0.05, latS + 0.05):
                c0 = tq(u0, l_)
                box(g, c0[0] - 0.04, c0[0] + 0.04, c0[1] - 0.04, c0[1] + 0.04, zt_ + 0.45, zt_ + 1.15, 3)
        for l_ in (latN - 0.05, latS + 0.05):
            for zr_ in (zt_ + 0.8, zt_ + 1.12):
                tn = track1.normal(u0)
                a_, b_ = tq(u0, l_), tq(u1, l_)
                quad_facing(g, (*a_, zr_), (*b_, zr_), (*b_, zr_ + 0.05), (*a_, zr_ + 0.05), (tn[0], tn[1], 0), 3)
                quad_facing(g, (*a_, zr_), (*b_, zr_), (*b_, zr_ + 0.05), (*a_, zr_ + 0.05), (-tn[0], -tn[1], 0), 3)
    for k in range(int((sB - sA) / 4.0) + 1):                                     # transverse soffit beams
        u = sA + k * 4.0
        if u > sB - 0.5:
            break
        a_, b_ = tq(u, latS + 0.2), tq(u + 0.4, latN - 0.2)
        c_, t_, n__ = track1.at(u + 0.2), track1.tangent(u + 0.2), track1.normal(u + 0.2)
        ring = [(c_[0] + t_[0] * a + n__[0] * b, c_[1] + t_[1] * a + n__[1] * b)
                for a, b in ((-0.2, latS + 0.2), (0.2, latS + 0.2), (0.2, latN - 0.2), (-0.2, latN - 0.2))]
        prism(g, ring if signed_area(ring) > 0 else ring[::-1], zd - 0.35, zd, 1)
    for px_ in VB["piers_x"]:                                                     # bents of chamfered square columns
        sp_ = s_at_x(px_)
        c_, tn, tt = track1.at(sp_), track1.normal(sp_), track1.tangent(sp_)
        for lc in [latS + 0.9 + (latN - latS - 1.8) * k / (VB["columns_per_bent"] - 1) for k in range(VB["columns_per_bent"])]:
            cc = (c_[0] + tn[0] * lc, c_[1] + tn[1] * lc)
            zg_ = z_road(cc[1], cc[0]) - 0.4
            hw_, ch_ = VB["column_m"] / 2, 0.07
            oct_ = [(-hw_ + ch_, -hw_), (hw_ - ch_, -hw_), (hw_, -hw_ + ch_), (hw_, hw_ - ch_), (hw_ - ch_, hw_), (-hw_ + ch_, hw_),
                    (-hw_, hw_ - ch_), (-hw_, -hw_ + ch_)]
            ring = [(cc[0] + tt[0] * a + tn[0] * b, cc[1] + tt[1] * a + tn[1] * b) for a, b in oct_]
            ring = ring if signed_area(ring) > 0 else ring[::-1]
            prism(g, ring, zg_, zd - 0.35, 0)
            base_ = [(cc[0] + tt[0] * a * 1.25 + tn[0] * b * 1.25, cc[1] + tt[1] * a * 1.25 + tn[1] * b * 1.25) for a, b in oct_]
            prism(g, base_ if signed_area(base_) > 0 else base_[::-1], zg_, zg_ + 0.75, 1)       # dirty plinth
        cap = [(c_[0] + tt[0] * a + tn[0] * b, c_[1] + tt[1] * a + tn[1] * b)
               for a, b in ((-0.5, latS + 0.4), (0.5, latS + 0.4), (0.5, latN - 0.4), (-0.5, latN - 0.4))]
        prism(g, cap if signed_area(cap) > 0 else cap[::-1], zd - 0.5, zd - 0.3, 0)
    for k_, xa_ in enumerate(VB["x"]):                                            # batu kali abutments + wing walls
        sp_ = s_at_x(xa_)
        tt, tn = track1.tangent(sp_), track1.normal(sp_)
        sd = 1 if k_ == 0 else -1                                                 # +1: faces +s (east) from the west end
        a_, b_ = tq(sp_, latS - 0.3), tq(sp_, latN + 0.3)
        zg_a, zg_b = z_road(a_[1], a_[0]) - 0.5, z_road(b_[1], b_[0]) - 0.5
        quad_facing(g, (*a_, zg_a), (*b_, zg_b), (*b_, zd), (*a_, zd), (tt[0] * sd, tt[1] * sd, 0), 2)
        for lw_, wsd in ((latS - 0.3, -1), (latN + 0.3, 1)):                       # wing walls sloping down outward
            p0 = tq(sp_, lw_)
            p1 = (p0[0] + tn[0] * wsd * 4.5 - tt[0] * sd * 1.5, p0[1] + tn[1] * wsd * 4.5 - tt[1] * sd * 1.5)
            z0a, z1a = z_road(p0[1], p0[0]) - 0.5, z_road(p1[1], p1[0]) - 0.5
            quad_facing(g, (*p0, z0a), (*p1, z1a), (*p1, z1a + 1.2), (*p0, zt_ + 0.3), (tt[0] * sd, tt[1] * sd, 0), 2)
            quad_facing(g, (*p0, zt_ + 0.3), (*p1, z1a + 1.2), (p1[0] - tt[0] * sd * 0.5, p1[1] - tt[1] * sd * 0.5, z1a + 1.2),
                        (p0[0] - tt[0] * sd * 0.5, p0[1] - tt[1] * sd * 0.5, zt_ + 0.3), (0, 0, 1), 0)    # white coping
    gd = new_geo()                                                                # decals: HAVANA, tags, plaque, run-off
    sH = s_at_x(VB["havana_x"])
    tnH = track1.normal(sH)
    pH = tq(sH, latS - 0.06)
    right = (track1.tangent(sH)[0], track1.tangent(sH)[1], 0.0)                     # viewer on the south side looks north
    # HAVANA: sprayed letters modelled as thin paint relief, hand-placed look (user 2026-10-06: 'jangan ditempel, dibuat')
    BS.append("crossing_paint_black")
    rgh = _rnd_havana = __import__("random").Random(1994)
    out_n = (-tnH[0], -tnH[1])                                                      # fascia face looks south (-normal)
    font_h = "C:/Windows/Fonts/segoeprb.ttf"
    x_pen = -1.45
    for ch_ in "HAVANA":
        tcu = bpy.data.curves.new("TMP_HAV", "FONT")
        tcu.body = ch_
        tcu.size = 0.78 * rgh.uniform(0.92, 1.08)
        tcu.extrude = 0.003
        if os.path.isfile(font_h):
            tcu.font = bpy.data.fonts.load(font_h, check_existing=True)
        tob = bpy.data.objects.new("TMP_HAV", tcu)
        bpy.context.scene.collection.objects.link(tob)
        me_ = tob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        tv = [tuple(v.co) for v in me_.vertices]
        tfc = [tuple(p.vertices) for p in me_.polygons]
        tob.to_mesh_clear()
        bpy.data.objects.remove(tob)
        bpy.data.curves.remove(tcu)
        if not tv:
            continue
        w_ = max(v[0] for v in tv) - min(v[0] for v in tv)
        rot_, dz_ = math.radians(rgh.uniform(-7, 7)), rgh.uniform(-0.05, 0.05)
        cr, sr = math.cos(rot_), math.sin(rot_)
        mapped = []
        for vx, vy, vz in tv:
            u_, v_ = vx * cr - vy * sr + x_pen, vx * sr + vy * cr + dz_
            mapped.append((pH[0] + right[0] * u_ + out_n[0] * (0.004 + vz), pH[1] + right[1] * u_ + out_n[1] * (0.004 + vz),
                           zd + 0.45 + v_))
        add(gd, mapped, tfc, len(BS) - 1)
        if rgh.random() < 0.6:                                                      # paint drips under the stroke
            for _ in range(rgh.randint(1, 3)):
                u_ = x_pen + rgh.uniform(0.05, max(0.1, w_ - 0.05))
                L_ = rgh.uniform(0.06, 0.25)
                q0 = (pH[0] + right[0] * u_ + out_n[0] * 0.005, pH[1] + right[1] * u_ + out_n[1] * 0.005)
                quad_facing(gd, (q0[0], q0[1], zd + 0.47 + dz_), (q0[0] + right[0] * 0.012, q0[1] + right[1] * 0.012, zd + 0.47 + dz_),
                            (q0[0] + right[0] * 0.012, q0[1] + right[1] * 0.012, zd + 0.47 + dz_ - L_), (q0[0], q0[1], zd + 0.47 + dz_ - L_),
                            (out_n[0], out_n[1], 0), len(BS) - 1)
        x_pen += w_ + rgh.uniform(0.02, 0.09)
    pP = tq(s_at_x(VB["plaque_x"]), latS - 0.06)
    photo_quad(gd, (pP[0], pP[1], zd + 0.75), right, (0, 0, 1), 1.4, 0.45, 6)
    import random as _rnd
    rg_ = _rnd.Random(66)

    def tag_quad(center, rvec, w_, h_):
        photo_quad(gd, center, rvec, (0, 0, 1), w_, h_, 4)
        k_ = rg_.randrange(4)
        gd["uvs"][-4:] = [(0.0, k_ / 4), (1.0, k_ / 4), (1.0, (k_ + 1) / 4), (0.0, (k_ + 1) / 4)]
    for xx_ in VB["tag_x"]:                                                       # tags on the fascias
        for l_, sgn in ((latS - 0.065, 1), (latN + 0.065, -1)):
            p_ = tq(s_at_x(xx_), l_)
            tg = track1.tangent(s_at_x(xx_))
            tag_quad((p_[0], p_[1], zd + rg_.uniform(0.5, 0.9)), (tg[0] * sgn, tg[1] * sgn, 0.0), rg_.uniform(2.0, 3.5), 0.8)
    for px_ in VB["piers_x"]:                                                     # tags on the column plinths
        sp_ = s_at_x(px_)
        c_, tn, tt = track1.at(sp_), track1.normal(sp_), track1.tangent(sp_)
        for lc in (latS + 0.9, latN - 0.9):
            for sgn in (1, -1):
                if rg_.random() < 0.6:
                    cc = (c_[0] + tn[0] * lc + tt[0] * sgn * (VB["column_m"] / 2 * 1.25 + 0.01),
                          c_[1] + tn[1] * lc + tt[1] * sgn * (VB["column_m"] / 2 * 1.25 + 0.01))
                    tag_quad((cc[0], cc[1], z_road(cc[1], cc[0]) + 0.35), (tn[0] * -sgn, tn[1] * -sgn, 0.0), 0.85, 0.5)
    place("VIADUK_CIKAPUNDUNG", g, "LANDMARKS", BS[:4],
          props={"source": VB["source"], "status": "MODELLED from user SV 2024 (sizes ESTIMATED)"})
    place("VIADUK_CIKAPUNDUNG_DECALS", gd, "LANDMARKS", BS, uv="mixed", props={"note": "graffiti / plaque decals"})
    REPORT["warnings"].append(f"Viaduk clearance {zd - 0.35 - (Z0 + valley_dz(-175.0)):.2f} m over Perintis Kemerdekaan")
    ge = new_geo()                                                         # embankments: stone walls + fill top
    wo = VE["wall_offset_m"]
    wl = {1: latN - 1.0 + wo, -1: latS + 1.0 - wo}
    zd = ZG - 0.02 - VB["deck_thickness_m"]
    for xr in (VE["x_west"], VE["x_east"]):
        s0_, s1_ = s_at_x(xr[0]), s_at_x(xr[1])
        n_ = max(2, int((s1_ - s0_) / 2.0))
        for i in range(n_):
            u0, u1 = s0_ + (s1_ - s0_) * i / n_, s0_ + (s1_ - s0_) * (i + 1) / n_
            tn = track1.normal(u0)
            ok_ = False
            for sd in (1, -1):
                l_ = wl[sd]
                pa, pb = tq(u0, l_), tq(u1, l_)
                ga, gb = z_road(pa[1], pa[0]) - 0.45, z_road(pb[1], pb[0]) - 0.45
                if max(ga, gb) > ZG - 0.25:
                    continue
                ok_ = True
                pa2, pb2 = tq(u0, l_ + sd * 0.4), tq(u1, l_ + sd * 0.4)
                quad_facing(ge, (*pa2, ga), (*pb2, gb), (*pb2, ZG + 0.3), (*pa2, ZG + 0.3), (tn[0] * sd, tn[1] * sd, 0), 0)
                quad_facing(ge, (*pa, ZG + 0.3), (*pb, ZG + 0.3), (*pb2, ZG + 0.3), (*pa2, ZG + 0.3), (0, 0, 1), 0)
                quad_facing(ge, (*pa, ZG - 0.25), (*pb, ZG - 0.25), (*pb, ZG + 0.3), (*pa, ZG + 0.3), (-tn[0] * sd, -tn[1] * sd, 0), 0)
            if ok_:
                a0, b0, a1, b1 = tq(u0, wl[-1]), tq(u0, wl[1]), tq(u1, wl[-1]), tq(u1, wl[1])
                quad_facing(ge, (*a0, ZG - 0.03), (*a1, ZG - 0.03), (*b1, ZG - 0.03), (*b0, ZG - 0.03), (0, 0, 1), 1)
    place("RAIL_EMBANKMENT_VIADUCT", ge, "TRACK", [VE["material"], "ground_dirt_grass"], props={"note": VE["note"], "status": "ESTIMATED"})

    # ---- VIADUK SURROUNDINGS (round 2, sv2024_viaduct_river_east / sv2024_viaduk_perintis): yellow pipe railings + yellow
    # concrete blocks on the river walls, roadside plants, tyre stall with tarps under the east end ----
    gr, gp = new_geo(), new_geo()
    RS = ["paint_yellow", "concrete_stained", "leaf_green", "plant_stem"]
    acc_ = 0.0
    for i in range(len(riv) - 1):
        a_, b_ = riv[i], riv[i + 1]
        mid = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2)
        if on_any_road(mid, 1.5):
            acc_ = 0.0
            continue
        seg = math.dist(a_, b_)
        ux_, uy_ = (b_[0] - a_[0]) / seg, (b_[1] - a_[1]) / seg
        nx_, ny_ = -uy_, ux_
        for sd in (1, -1):
            off = sd * (rhw + VR["wall_thickness_m"] / 2)
            pa = (a_[0] + nx_ * off, a_[1] + ny_ * off)
            pb = (b_[0] + nx_ * off, b_[1] + ny_ * off)
            zt = z_road(pa[1], pa[0]) + VR["wall_top_above_road_m"]
            zt2 = z_road(pb[1], pb[0]) + VR["wall_top_above_road_m"]
            for zr_ in (0.45, 0.85):                                                   # two yellow pipe rails
                quad_facing(gr, (*pa, zt + zr_), (*pb, zt2 + zr_), (*pb, zt2 + zr_ + 0.05), (*pa, zt + zr_ + 0.05), (nx_, ny_, 0), 0)
                quad_facing(gr, (*pa, zt + zr_), (*pb, zt2 + zr_), (*pb, zt2 + zr_ + 0.05), (*pa, zt + zr_ + 0.05), (-nx_, -ny_, 0), 0)
                quad_facing(gr, (*pa, zt + zr_ + 0.05), (*pb, zt2 + zr_ + 0.05), (pb[0] + nx_ * 0.05, pb[1] + ny_ * 0.05, zt2 + zr_ + 0.05),
                            (pa[0] + nx_ * 0.05, pa[1] + ny_ * 0.05, zt + zr_ + 0.05), (0, 0, 1), 0)
            t_ = 0.0
            while t_ < seg:
                q = (pa[0] + ux_ * t_, pa[1] + uy_ * t_)
                zq = z_road(q[1], q[0]) + VR["wall_top_above_road_m"]
                k_ = int((acc_ + t_) / 2.4)
                if k_ % 4 == 0:                                                         # yellow-capped concrete block
                    box(gr, q[0] - 0.6, q[0] + 0.6, q[1] - 0.22, q[1] + 0.22, zq, zq + 0.55, 1)
                    box(gr, q[0] - 0.62, q[0] + 0.62, q[1] - 0.24, q[1] + 0.24, zq + 0.55, zq + 0.68, 0)
                else:
                    box(gr, q[0] - 0.05, q[0] + 0.05, q[1] - 0.05, q[1] + 0.05, zq, zq + 0.95, 0)
                if (k_ * 7 + sd) % 9 == 0:                                              # plants hanging over the rail
                    pq = (q[0] - nx_ * sd * 0.6, q[1] - ny_ * sd * 0.6)
                    shrub_at(gp, pq[0], pq[1], z_road(pq[1], pq[0]) - 0.05, 0.55, 2, 3, "LOD1")
                t_ += 2.4
        acc_ += seg
    for xy_ in VL["roadside_plants"]:                                                    # beds at the abutments / roadside
        shrub_at(gp, xy_[0], xy_[1], z_road(xy_[1], xy_[0]) - 0.15, xy_[2], 2, 3, "LOD1")
    place("VIADUK_RIVER_RAILINGS", gr, "STREET_FURNITURE", RS, props={"source": "sv2024_viaduct_river_east", "status": "PATTERN"})
    place("VIADUK_PLANTS", gp, "VEGETATION", RS, uv="mixed", props={"status": "PATTERN (roadside plants under / near the Viaduk)"})
    TS = VL["tyre_stall"]                                                                # tyre stall (east sidewalk under the deck)
    gt = new_geo()
    TSL = ["train_rubber", "tarp_blue", "zinc_corrugated", "wood_slats", "metal_dark"]
    rgt = __import__("random").Random(77)
    for (sx_, sy_, n_t) in TS["stacks"]:
        zb_ = z_road(sy_, sx_) - 0.05
        for k in range(n_t):
            jx, jy = rgt.uniform(-0.05, 0.05), rgt.uniform(-0.05, 0.05)
            r_ = rgt.choice((0.29, 0.31, 0.33, 0.36))
            cylinder(gt, sx_ + jx, sy_ + jy, zb_ + k * 0.21, zb_ + k * 0.21 + 0.2, r_, 14, 0)
            cylinder(gt, sx_ + jx, sy_ + jy, zb_ + k * 0.21 + 0.2, zb_ + k * 0.21 + 0.205, r_ * 0.55, 10, 4)   # rim hole (dark)
    for (x0_, y0_, x1_, y1_, h0_, h1_) in TS["tarps"]:                                     # sloping blue tarps on poles
        za_, zb2 = z_road(y0_, x0_), z_road(y1_, x1_)
        quad_facing(gt, (x0_, y0_, za_ + h0_), (x0_, y1_, za_ + h0_), (x1_, y1_, zb2 + h1_), (x1_, y0_, zb2 + h1_), (0, 0, 1), 1)
        quad_facing(gt, (x0_, y0_, za_ + h0_), (x0_, y1_, za_ + h0_), (x1_, y1_, zb2 + h1_), (x1_, y0_, zb2 + h1_), (0, 0, -1), 1)
        for (px_, py_) in ((x1_, y0_), (x1_, y1_)):
            cylinder(gt, px_, py_, z_road(py_, px_) - 0.05, z_road(py_, px_) + h1_, 0.03, 6, 4)
    for (x0_, y0_, x1_, y1_, h_) in TS["sheds"]:                                          # zinc shed + plank counter
        zb_ = min(z_road(y0_, x0_), z_road(y1_, x1_)) - 0.05
        for (ax_, ay_, bx_, by_) in ((x0_, y0_, x0_, y1_), (x0_, y1_, x1_, y1_), (x0_, y0_, x1_, y0_)):
            quad_facing(gt, (ax_, ay_, zb_), (bx_, by_, zb_), (bx_, by_, zb_ + h_), (ax_, ay_, zb_ + h_),
                        ((x0_ + x1_) / 2 - (ax_ + bx_) / 2 or 0.01, (y0_ + y1_) / 2 - (ay_ + by_) / 2 or 0.01, 0), 2)
        box(gt, x0_, x1_, y0_, y1_, zb_ + h_, zb_ + h_ + 0.04, 2)
        box(gt, x1_ - 0.05, x1_ + 0.45, y0_ + 0.2, y1_ - 0.2, zb_ + 0.95, zb_ + 1.0, 3)
    place("VIADUK_TYRE_STALL", gt, "STREET_FURNITURE", TSL, props={"source": "sv2024_viaduk_perintis (tyre stall under the east end)",
                                                                     "status": "PROVISIONAL positions"})

    # ---- STREET ROWS (2026-10-06, user: Suniaraja to the Viaduk 'semirip mungkin', Era shop near the velg shops):
    # data/braga_crossing/street_rows.json - buildings laid one after another along a junction leg frontage (where OSM has no
    # footprints), s measured along the leg from its junction end; items are shoprow specs, gaps or a user FBX. ----
    import braga_row_buildings as brb_s
    import suni_frontages as suni_fr
    ROW_SHRUBS2 = []                                                   # shrubs of the street rows (ROW_SHRUBS is placed earlier)
    ROW_SHRUBS_LUSH = []                                               # dense full-detail beds (BNI front, user 2026-10-07)
    SR = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "street_rows.json"), encoding="utf-8"))
    LEGS_BY_NAME = {lg_["name"]: (jn_, lg_, lp_) for jn_ in JUNCTIONS for lg_, lp_ in jn_["legs"]}
    n_rows = 0
    ROW_FLOORS = []
    for row in SR["rows"]:
        jn_, lg_, lp_raw = LEGS_BY_NAME[row["leg"]]
        lp_, hws_ = leg_geom(lg_, lp_raw)
        sws = lg_.get("sidewalk_lr", [jn_["cfg"]["sidewalk_width_m"]] * 2)
        sd = row.get("side", 1)
        s0_row = row.get("s0", 0.0)
        if row.get("near"):                                             # side + s0 from a world point (row centred on it)
            best_ = None
            for sd_c in (1, -1):
                fr_c = offset_var(lp_, [h + sws[0 if sd_c > 0 else 1] + row.get("back_of_walk_m", 0.3) for h in hws_], sd_c)
                acc_ = 0.0
                for a_, b_ in zip(fr_c, fr_c[1:]):
                    sg_ = math.dist(a_, b_) or 1e-9
                    t_ = max(0.0, min(1.0, ((row["near"][0] - a_[0]) * (b_[0] - a_[0]) + (row["near"][1] - a_[1]) * (b_[1] - a_[1])) / sg_ ** 2))
                    dq_ = math.dist((a_[0] + (b_[0] - a_[0]) * t_, a_[1] + (b_[1] - a_[1]) * t_), row["near"])
                    if best_ is None or dq_ < best_[0]:
                        best_ = (dq_, sd_c, acc_ + sg_ * t_)
                    acc_ += sg_
            sd = best_[1]
            s0_row = best_[2] - sum(it_["w"] for it_ in row["items"]) / 2
            REPORT["checks"].append({"check": f"street row {row['leg']} near {row['near']}", "side": sd, "s0": round(s0_row, 1),
                                     "dist_m": round(best_[0], 1), "result": "OK"})
        front = offset_var(lp_, [h + sws[0 if sd > 0 else 1] + row.get("back_of_walk_m", 0.3) for h in hws_], sd)
        Ls = [0.0]
        for a_, b_ in zip(front, front[1:]):
            Ls.append(Ls[-1] + math.dist(a_, b_))

        def at_r(s_q, front=front, Ls=Ls):
            s_q = max(0.0, min(Ls[-1], s_q))
            for i_ in range(len(front) - 1):
                if Ls[i_ + 1] >= s_q:
                    t_ = (s_q - Ls[i_]) / max(1e-6, Ls[i_ + 1] - Ls[i_])
                    return (front[i_][0] + (front[i_ + 1][0] - front[i_][0]) * t_, front[i_][1] + (front[i_ + 1][1] - front[i_][1]) * t_)
            return front[-1]
        s_ = s0_row
        prev_nr = None
        prev_w_ = 0.0
        for it in row["items"]:
            w_ = it["w"]
            if it.get("same_slot"):                                     # track variant sharing the previous lot (2026-10-11)
                s_ -= prev_w_
            prev_w_ = w_
            objs_before_ = set(bpy.data.objects.keys())
            if it.get("gap"):
                s_ += w_
                continue
            pa, pb = at_r(s_), at_r(s_ + w_)
            L_ = math.dist(pa, pb)
            ux_, uy_ = (pb[0] - pa[0]) / L_, (pb[1] - pa[1]) / L_
            nr = (-uy_ * sd, ux_ * sd)                                  # into the lot (away from the road)
            if it.get("align_prev") and prev_nr is not None:            # parallel to the previous lot (no overlap behind)
                nr = prev_nr
            if in_other_road((((pa[0] + pb[0]) / 2) + nr[0] * 2, ((pa[1] + pb[1]) / 2) + nr[1] * 2), "", 0.0):
                nr = (-nr[0], -nr[1])
            sb = it.get("setback", 0.0)
            pa_s, pb_s = (pa[0] + nr[0] * sb, pa[1] + nr[1] * sb), (pb[0] + nr[0] * sb, pb[1] + nr[1] * sb)
            N_ = (-nr[0], -nr[1])
            U_ = (N_[1], -N_[0])
            A_ = pa_s if (pb_s[0] - pa_s[0]) * U_[0] + (pb_s[1] - pa_s[1]) * U_[1] > 0 else pb_s
            dep_ = it.get("depth", 14.0)
            fp_ = [pa_s, pb_s, (pb_s[0] + nr[0] * dep_, pb_s[1] + nr[1] * dep_), (pa_s[0] + nr[0] * dep_, pa_s[1] + nr[1] * dep_)]
            gz_ = (z_road(pa[1], pa[0]) + z_road(pb[1], pb[0])) / 2 + kh - 0.2   # floor = sidewalk level at the front (flush);
            mid_s = ((pa_s[0] + pb_s[0]) / 2, (pa_s[1] + pb_s[1]) / 2)
            B_ = pb_s if A_ is pa_s else pa_s
            slope_u = (z_road(B_[1], B_[0]) - z_road(A_[1], A_[0])) / max(1e-6, L_) if it.get("tilt_to_road") else 0.0

            def zslope(q_):                                             # floor height offset along the frontage (tilted model)
                return slope_u * ((q_[0] - mid_s[0]) * U_[0] + (q_[1] - mid_s[1]) * U_[1])
            ROW_FLOORS.append((fp_, gz_ + 0.2 - abs(slope_u) * L_ / 2))   # terrain under the lot is pushed down below it later
            nm_ = "ROW_" + it["name"]
            if any(in_other_road(q_, row["leg"], 0.3) for q_ in fp_):        # never into a crossing road (junction mouth)
                REPORT["warnings"].append(f"street row item {it['name']} skipped: on another road")
                s_ += w_
                continue
            if sb > 0:                                                  # paved forecourt / parking in front of a set-back shop
                gfc = new_geo()
                ring_fc = [pa, pb, pb_s, pa_s]
                ring_fc = ring_fc if signed_area(ring_fc) > 0 else ring_fc[::-1]
                for i_ in range(len(ring_fc)):                            # flush with the sidewalk (per-vertex height)
                    pass
                add(gfc, [(q_[0], q_[1], z_road(q_[1], q_[0]) + kh) for q_ in ring_fc], [tuple(range(len(ring_fc)))], 0)
                place(nm_ + "_FORECOURT", gfc, "SIDEWALK", ["concrete"], props={"status": "forecourt (SV 2024)"})
                sidewalk_geo[nm_ + "_FORECOURT"] = gfc
            if it.get("fbx"):                                           # user model (front = +Y, origin centre)
                before = set(bpy.data.objects)
                bpy.ops.import_scene.fbx(filepath=os.path.join(ROOT, it["fbx"]))
                new_ = [o_ for o_ in bpy.data.objects if o_ not in before]
                for o_ in new_:
                    for c_ in list(o_.users_collection):
                        c_.objects.unlink(o_)
                    COLL["BUILDINGS_HIGH"].objects.link(o_)
                for o_ in new_:
                    if o_.type == "MESH" and o_.data.materials and any(m_ and m_.name in it.get("hide_materials", []) for m_ in o_.data.materials):
                        bpy.data.objects.remove(o_, do_unlink=True)        # e.g. closed shutters -> open shop
                for o_ in new_:                                         # parts the user wants gone (unused folding gate)
                    if o_.name in bpy.data.objects and o_.name in it.get("hide_objects", []):
                        bpy.data.objects.remove(o_, do_unlink=True)
                new_ = [o_ for o_ in bpy.data.objects if o_ not in before]
                exf_ = it.get("extra_floor")
                if exf_:                                                # floor + front ramp where the removed gate stood (same
                    pr_ = exf_["profile"]                               # profile as the user's slab Plane.015)
                    me_ = bpy.data.meshes.new("FLOORX")                 # [[y, z], ...] from the back to the ramp foot
                    vv_, ff_ = [], []
                    for x0_, x1_ in exf_["x"]:                          # x ranges (model space) not covered by the slab
                        b0_ = len(vv_)
                        vv_ += [(x_, y_, z_) for y_, z_ in pr_ for x_ in (x0_, x1_)]
                        ff_ += [(b0_ + 2 * k_, b0_ + 2 * k_ + 1, b0_ + 2 * k_ + 3, b0_ + 2 * k_ + 2) for k_ in range(len(pr_) - 1)]
                    me_.from_pydata(vv_, [], ff_)
                    me_.materials.append(mat(exf_.get("material", "concrete_stained")))
                    fo_ = bpy.data.objects.new("FLOORX", me_)
                    COLL["BUILDINGS_HIGH"].objects.link(fo_)
                    box_uv(me_)
                    new_ = [o_ for o_ in bpy.data.objects if o_ not in before]
                ne_ = it.get("neon")
                neon_pts = []
                if ne_ and ne_["object"] in bpy.data.objects:           # user's long neon tube, repeated under the zinc roof
                    src_ = bpy.data.objects[ne_["object"]]
                    src_.data.materials.clear()
                    src_.data.materials.append(mat("spbu_led_white"))
                    bpy.context.view_layer.update()
                    c0_ = sum((src_.matrix_world @ mathutils.Vector(b_) for b_ in src_.bound_box), mathutils.Vector()) / 8
                    k_n = 0
                    for yy_ in ne_["ys"]:
                        zz_ = ne_["z0"] - ne_["slope"] * (yy_ - ne_["y0"])
                        if ne_.get("roof"):                                 # stick the tube to the canopy (first hit straight up:
                            dg_ = bpy.context.evaluated_depsgraph_get()     # truss chord or zinc sheet), model still at the origin
                            hz_ = []
                            for xr_ in ne_["xs"]:
                                hit_ = bpy.context.scene.ray_cast(dg_, mathutils.Vector((xr_, yy_, 2.5)), mathutils.Vector((0, 0, 1)))
                                if hit_[0] and hit_[1].z < 7.0:
                                    hz_.append(hit_[1].z)
                            if hz_:
                                zz_ = min(hz_) - ne_.get("gap", 0.04)
                        for xx_ in ne_["xs"]:
                            dv_ = mathutils.Vector((xx_, yy_, zz_)) - c0_
                            cp_ = src_.copy()
                            cp_.data = src_.data.copy()
                            cp_.name = f"NEON_{k_n:02d}"
                            k_n += 1
                            cp_.matrix_world = mathutils.Matrix.Translation(dv_) @ src_.matrix_world
                            COLL["BUILDINGS_HIGH"].objects.link(cp_)
                            neon_pts.append(mathutils.Vector((xx_, yy_, zz_)))
                    bpy.data.objects.remove(src_, do_unlink=True)          # the template tube itself -> replaced by the grid
                    new_ = [o_ for o_ in bpy.data.objects if o_ not in before]
                for m_ in {m_ for o_ in new_ if o_.type == "MESH" for m_ in o_.data.materials if m_}:
                    tex_ = it.get("textures", {}).get(m_.name)
                    if m_.node_tree:                                    # also map by the missing image's file name
                        for n_ in m_.node_tree.nodes:
                            if n_.type == "TEX_IMAGE" and n_.image and n_.image.name in it.get("images", {}):
                                n_.image = bpy.data.images.load(os.path.join(ROOT, it["images"][n_.image.name]), check_existing=True)
                    if tex_ and m_.node_tree:                           # missing PNGs of the user model -> our own signs
                        tn_ = next((n_ for n_ in m_.node_tree.nodes if n_.type == "TEX_IMAGE"), None)
                        if tn_ is None:
                            tn_ = m_.node_tree.nodes.new("ShaderNodeTexImage")
                            bsdf_ = next((n_ for n_ in m_.node_tree.nodes if n_.type == "BSDF_PRINCIPLED"), None)
                            if bsdf_:
                                m_.node_tree.links.new(tn_.outputs["Color"], bsdf_.inputs["Base Color"])
                        tn_.image = bpy.data.images.load(os.path.join(ROOT, tex_), check_existing=True)
                    if not m_.name.startswith("ERA_") and m_ not in MAT.values():   # never rename shared catalog materials
                        m_.name = "ERA_" + m_.name
                if it.get("pad_depth"):                                 # paved forecourt + shop floor under the user model
                    pd_ = it["pad_depth"]
                    p0_ = 0.3 if it.get("cut_sidewalk") else 0.0              # the drive apron covers the first 0.3 m
                    ring_p = [(pa[0] + nr[0] * p0_, pa[1] + nr[1] * p0_), (pb[0] + nr[0] * p0_, pb[1] + nr[1] * p0_),
                              (pb[0] + nr[0] * pd_, pb[1] + nr[1] * pd_), (pa[0] + nr[0] * pd_, pa[1] + nr[1] * pd_)]
                    ring_p = ring_p if signed_area(ring_p) > 0 else ring_p[::-1]
                    gpd = new_geo()
                    add(gpd, [(q_[0], q_[1], gz_ + 0.2 + it.get("pad_dz", -0.01)) for q_ in ring_p], [tuple(range(len(ring_p)))], 0)   # flat physics floor
                    place(nm_ + "_PAD", gpd, "SIDEWALK", ["concrete_stained"], props={"status": "forecourt under the user model"})
                    sidewalk_geo[nm_ + "_PAD"] = gpd
                root_ = bpy.data.objects.new(nm_ + "_ROOT", None)
                COLL["BUILDINGS_HIGH"].objects.link(root_)
                cu_m = it.get("centre_u_m", 0.0)                          # model x of the lot centre (model +x -> U_)
                mid_ = ((pa_s[0] + pb_s[0]) / 2 + nr[0] * it.get("centre_back_m", 8.9) - U_[0] * cu_m,
                        (pa_s[1] + pb_s[1]) / 2 + nr[1] * it.get("centre_back_m", 8.9) - U_[1] * cu_m)
                root_.location = (mid_[0], mid_[1], gz_ + 0.2 + it.get("z_offset", 0.0) + zslope(mid_))
                root_.rotation_euler = (0.0, 0.0, math.atan2(N_[1], N_[0]) - math.pi / 2)      # model +Y -> street normal
                root_.scale = (it.get("scale", 1.0),) * 3

                def shear_(q_):                                         # follow the road grade along U_ by shearing z only:
                    return (q_[0], q_[1], q_[2] + slope_u * ((q_[0] - mid_[0]) * U_[0] + (q_[1] - mid_[1]) * U_[1]))   # rotation leaned the roof 0.35 m into the neighbour
                for o_ in new_:
                    if o_.parent is None:
                        o_.parent = root_
                bpy.context.view_layer.update()
                neon_w = [list(shear_(root_.matrix_world @ (q_ - mathutils.Vector((0, 0, 0.12))))) for q_ in neon_pts]   # light under each tube
                fill_w = [list(shear_(root_.matrix_world @ mathutils.Vector(q_))) for q_ in it.get("extra_lights", [])]   # invisible fill lights
                for o_ in new_:                                         # bake into plain world-space meshes (exporter wants no empties)
                    if o_.type == "MESH":
                        mw_ = o_.matrix_world.copy()
                        o_.parent = None
                        o_.data = o_.data.copy()
                        o_.data.transform(mw_)                          # world-space vertices, then the grade shear
                        o_.matrix_world = mathutils.Matrix.Identity(4)
                        for v_ in o_.data.vertices:
                            v_.co = shear_(v_.co)
                        o_.data.update()
                        o_.name = f"{nm_}_{o_.name}"
                        o_["bam_generated"] = True
                for o_ in new_:
                    if o_.type != "MESH" and o_.name in bpy.data.objects:
                        bpy.data.objects.remove(o_, do_unlink=True)
                bpy.data.objects.remove(root_, do_unlink=True)
                for on_, mn_ in it.get("material_override", {}).items():   # untextured user parts -> catalog PBR (zinc, steel)
                    ob_ = bpy.data.objects.get(f"{nm_}_{on_}")
                    if ob_ is None:
                        continue
                    ob_.data.transform(ob_.matrix_world)                  # metre box UVs need unscaled vertices
                    ob_.matrix_world = mathutils.Matrix.Identity(4)
                    ob_.data.materials.clear()
                    ob_.data.materials.append(mat(mn_))
                    box_uv(ob_.data)
                for on_, (mt_top, mt_side) in it.get("roof_faces", {}).items():    # block: up faces = roof, rest = walls
                    ob_ = bpy.data.objects.get(f"{nm_}_{on_}")
                    if ob_ is None:
                        continue
                    ob_.data.transform(ob_.matrix_world)
                    ob_.matrix_world = mathutils.Matrix.Identity(4)
                    ob_.data.materials.clear()
                    ob_.data.materials.append(mat(mt_side))
                    ob_.data.materials.append(mat(mt_top))
                    for pg_ in ob_.data.polygons:
                        pg_.material_index = 1 if pg_.normal.z > 0.7 else 0
                    box_uv(ob_.data)
                for on_ in it.get("floor_physics", []):                 # the model's own slab + ramp is the drive surface
                    ob_ = bpy.data.objects.get(f"{nm_}_{on_}")
                    if ob_ is None:
                        continue
                    gfl_ = new_geo()
                    mw_ = ob_.matrix_world
                    add(gfl_, [tuple(mw_ @ v_.co) for v_ in ob_.data.vertices],
                        [tuple(pg_.vertices) for pg_ in ob_.data.polygons if (mw_.to_3x3() @ pg_.normal).normalized().z > 0.3])
                    sidewalk_geo[f"{nm_}_{on_}_FLOOR"] = gfl_
                if fill_w:                                              # banner / shutter fill lights (night only)
                    empty(nm_ + "_FILL_LIGHTS", "BUILDINGS_HIGH", loc=tuple(fill_w[0]),
                          props={"csp_lights": json.dumps([[round(c_, 3) for c_ in q_] for q_ in fill_w]),
                                 "csp_light_cfg": json.dumps(it.get("fill_light_cfg", {"color": "1, 0.97, 0.9, 3.0", "range": 10, "fade_at": 200}))})
                for on_, tex_n in it.get("as_sign", {}).items():        # replace a user plane by a street-facing photo quad
                    ob_ = bpy.data.objects.get(f"{nm_}_{on_}")
                    if ob_ is None:
                        continue
                    me_ = ob_.data
                    fpol_ = max(me_.polygons, key=lambda p_: p_.normal.x * N_[0] + p_.normal.y * N_[1])
                    vs_ = [me_.vertices[i_].co for i_ in fpol_.vertices]
                    cxy_ = fpol_.center
                    w_s = max(abs((a_.x - cxy_.x) * U_[0] + (a_.y - cxy_.y) * U_[1]) for a_ in vs_) * 2
                    h_s = max(a_.z for a_ in vs_) - min(a_.z for a_ in vs_)
                    g_sg = new_geo()
                    photo_quad(g_sg, (cxy_.x + N_[0] * 0.01, cxy_.y + N_[1] * 0.01, cxy_.z), (-U_[0], -U_[1], 0.0), (0, 0, 1), w_s, h_s, 0)
                    uvs_ = [l_.uv[:] for l_ in me_.uv_layers[0].data] if me_.uv_layers else []
                    if uvs_:                                            # keep the user's UV window on the texture
                        u0_, u1_ = min(t_[0] for t_ in uvs_), max(t_[0] for t_ in uvs_)
                        v0_, v1_ = min(t_[1] for t_ in uvs_), max(t_[1] for t_ in uvs_)
                        g_sg["uvs"] = [(u0_ + (u1_ - u0_) * t_[0], v0_ + (v1_ - v0_) * t_[1]) for t_ in g_sg["uvs"]]
                    place(f"{nm_}_SIGN_{on_.replace('.', '_')}", g_sg, "BUILDINGS_HIGH", [tex_n], uv="keep", props={"status": "user board as photo quad"})
                    bpy.data.objects.remove(ob_, do_unlink=True)
                nob_ = next((o_ for o_ in bpy.data.objects if o_.name.startswith(nm_ + "_NEON_")), None)
                if nob_ is not None and neon_w:                         # CSP lights: one per tube (night)
                    nob_["csp_lights"] = json.dumps([[round(c_, 3) for c_ in q_] for q_ in neon_w])
                    nob_["csp_light_cfg"] = json.dumps({"color": "0.95, 0.98, 1, 1.6", "range": 7, "fade_at": 200})
            if it.get("fbx") and it.get("interior"):
                # interior behind the (removed) shutters: shelves with products, glass display counters, tube lights.
                # 2026-10-07 the user wants the model as is, shutters closed -> Era has no "interior" any more.
                F_ = brb_s.Fac(A_, N_, gz_, name=nm_ + "_INT", lit_pct=70)
                L2 = math.dist(pa_s, pb_s)
                ic = it.get("interior", {})
                d_front, d_back = -ic.get("front_m", 3.4), -ic.get("back_m", 12.0)
                u_a, u_b = ic.get("u", [L2 / 2 - 5.4, L2 / 2 + 5.4])
                F_.bx(u_a, u_b, d_back, d_back + 0.1, 0.0, 3.2, "spbu_interior_wall")
                F_.bx(u_a, u_b, d_back, d_front, -0.02, 0.02, "floor_tiles_cream")
                F_.bx(u_a, u_b, d_back, d_front, 3.15, 3.2, "plaster_white_aged")
                for zz in (0.4, 0.9, 1.4, 1.9, 2.4):                    # wall shelves full of boxed audio / accessories
                    F_.bx(u_a + 0.1, u_b - 0.1, d_back + 0.1, d_back + 0.55, zz - 0.03, zz, "metal_box_grey")
                    u = u_a + 0.15
                    while u < u_b - 0.3:
                        ww = F_.rnd.choice((0.25, 0.35, 0.45))
                        F_.product(u, u + ww - 0.02, d_back + 0.12, d_back + 0.5, zz, zz + F_.rnd.uniform(0.2, 0.42), 1)
                        u += ww
                for k_ in range(3):                                     # glass display counters
                    uu = u_a + 1.5 + k_ * (u_b - u_a - 3.0) / 2
                    F_.bx(uu - 1.2, uu + 1.2, d_back + 3.2, d_back + 3.8, 0.0, 0.25, "metal_dark")
                    F_.bx(uu - 1.2, uu + 1.2, d_back + 3.2, d_back + 3.8, 0.25, 1.0, "glass_clear")
                    u = uu - 1.1
                    while u < uu + 1.0:
                        F_.product(u, u + 0.18, d_back + 3.3, d_back + 3.7, 0.3, 0.42, 1)
                        F_.product(u, u + 0.18, d_back + 3.3, d_back + 3.7, 0.6, 0.72, 1)
                        u += 0.22
                for k_ in range(int((u_b - u_a) / 2.2)):                # fluorescent tubes
                    uu = u_a + 1.1 + k_ * 2.2
                    F_.bx(uu - 0.6, uu + 0.6, (d_back + d_front) / 2 - 0.04, (d_back + d_front) / 2 + 0.04, 3.05, 3.13, "spbu_led_white")
                for k_ in range(2):                                     # window film display stand + seat covers rack
                    uu = u_a + 0.8 + k_ * 1.4
                    F_.bx(uu - 0.4, uu + 0.4, d_front - 1.2, d_front - 0.9, 0.0, 1.9, "barrier_paint_red")
                place(nm_ + "_INTERIOR", F_.g, "BUILDINGS_HIGH", F_.slots, uv="mixed",
                      props={"status": "interior added to the user's Era model (photos 45 / 46)",
                             "csp_lights": json.dumps([list(F_.xf((u_a + (u_b - u_a) * f, (d_back + d_front) / 2, 2.9))) for f in (0.25, 0.75)]),
                             "csp_light_cfg": json.dumps({"color": "1, 0.98, 0.94, 2.0", "range": 9, "fade_at": 200})})
            elif not it.get("fbx"):
                spec_ = dict(it["spec"], length=L_, depth=dep_)
                F_ = brb_s.Fac(A_, N_, gz_, name=nm_, lit_pct=it.get("lit_pct", 30))
                F_.uplights_on = bool(row.get("uplights"))
                style_ = spec_.pop("style", "shoprow")
                top_ = getattr(brb_s, style_, None) or getattr(suni_fr, style_)
                top_ = top_(F_, spec_)
                lp_props = {"csp_lights": json.dumps([[round(c_, 3) for c_ in q_] for q_ in F_.lights]),
                            "csp_light_cfg": json.dumps(SR.get("uplight_cfg"))} if F_.lights else {}
                if F_.int_lights:                                       # shop interior lights (own object, own colour)
                    empty(nm_ + "_SHOP_LIGHTS", "BUILDINGS_HIGH", loc=tuple(F_.int_lights[0]),
                          props={"csp_lights": json.dumps([[round(c_, 3) for c_ in q_] for q_ in F_.int_lights]),
                                 "csp_light_cfg": json.dumps(SR.get("shop_light_cfg"))})
                place(nm_, F_.g, "BUILDINGS_HIGH", F_.slots, uv="mixed",
                      props={"source": it.get("source", SR["source"]), "status": "MODELLED from SV 2024, sizes ESTIMATED",
                             "height_m": round(top_, 1), **lp_props})
                (ROW_SHRUBS_LUSH if it.get("lush") else ROW_SHRUBS2).extend(F_.shrubs)
                for k_, (tp_, preset_, th_) in enumerate(F_.trees):
                    empty(f"TREE_{nm_}_{k_:02d}", "VEGETATION", loc=tp_, props={"preset": preset_, "tree_height_m": th_, "status": "street row tree (2026-10-07)"})
                for k_, (txt_, lp_q, nf_, sz_, dp_, mt_, fo_) in enumerate(F_.letters):
                    tv_, tf_ = txt3d(txt_, sz_, dp_, fo_)
                    rx_, ry_ = -nf_[1], nf_[0]
                    gl_ = new_geo()
                    add(gl_, [(lp_q[0] + rx_ * v[0] + nf_[0] * (v[2] + dp_ / 2), lp_q[1] + ry_ * v[0] + nf_[1] * (v[2] + dp_ / 2), lp_q[2] + v[1])
                              for v in tv_], tf_, 0)
                    place(f"{nm_}_LETTERS_{k_}", gl_, "BUILDINGS_HIGH", [mt_], uv="mixed", props={"status": "3D letters (2026-10-07)"})
            if it.get("cut_sidewalk"):                                  # the shop has its own drive: no sidewalk / lamp in front,
                sw_tot = sws[0 if sd > 0 else 1] + row.get("back_of_walk_m", 0.3)   # an asphalt apron joins it to the road
                zone_ = [(pa[0] + nr[0] * 0.5, pa[1] + nr[1] * 0.5), (pb[0] + nr[0] * 0.5, pb[1] + nr[1] * 0.5),
                         (pb[0] - nr[0] * (sw_tot + 0.3), pb[1] - nr[1] * (sw_tot + 0.3)), (pa[0] - nr[0] * (sw_tot + 0.3), pa[1] - nr[1] * (sw_tot + 0.3))]
                zone_ = zone_ if signed_area(zone_) > 0 else zone_[::-1]
                for swn_ in [k_ for k_ in sidewalk_geo if k_.startswith("SIDEWALK_JUNCTION") or k_ == "SIDEWALK_CORNERS"]:
                    gg_ = sidewalk_geo[swn_]
                    kp_ = [not point_in_poly((sum(gg_["verts"][i_][0] for i_ in f_) / len(f_), sum(gg_["verts"][i_][1] for i_ in f_) / len(f_)), zone_)
                           for f_ in gg_["faces"]]
                    gg_["faces"][:] = [f_ for f_, k2_ in zip(gg_["faces"], kp_) if k2_]
                    gg_["material_indices"][:] = [m2_ for m2_, k2_ in zip(gg_["material_indices"], kp_) if k2_]
                    so_ = bpy.data.objects.get(swn_)
                    if so_ is not None:
                        import bmesh
                        bm_ = bmesh.new()
                        bm_.from_mesh(so_.data)
                        dead_ = [f_ for f_ in bm_.faces if point_in_poly(tuple(f_.calc_center_median())[:2], zone_)]
                        bmesh.ops.delete(bm_, geom=dead_, context="FACES")
                        bm_.to_mesh(so_.data)
                        bm_.free()
                zf_ = gz_ + 0.2 + it.get("z_offset", 0.0) + it.get("apron_floor_dz", -0.25)
                ga_ = new_geo()
                n_ap = max(1, int(L_ / 2.0))
                ex_ = 1.0 / L_                                          # 1 m past each end: no ground slit where the cut
                for k_ in range(n_ap):                                  # sidewalk faces stop
                    t0_, t1_ = -ex_ + (1 + 2 * ex_) * k_ / n_ap, -ex_ + (1 + 2 * ex_) * (k_ + 1) / n_ap
                    q0_ = (pa[0] + (pb[0] - pa[0]) * t0_, pa[1] + (pb[1] - pa[1]) * t0_)
                    q1_ = (pa[0] + (pb[0] - pa[0]) * t1_, pa[1] + (pb[1] - pa[1]) * t1_)
                    ai_ = it.get("apron_inner_m", 0.3)                  # inner edge, metres into the lot from the front line
                    i0_ = (q0_[0] + nr[0] * ai_, q0_[1] + nr[1] * ai_)
                    i1_ = (q1_[0] + nr[0] * ai_, q1_[1] + nr[1] * ai_)
                    o0_ = (q0_[0] - nr[0] * (sw_tot + 0.05), q0_[1] - nr[1] * (sw_tot + 0.05))
                    o1_ = (q1_[0] - nr[0] * (sw_tot + 0.05), q1_[1] - nr[1] * (sw_tot + 0.05))
                    quad_facing(ga_, (*o0_, z_road(o0_[1], o0_[0]) + 0.006), (*o1_, z_road(o1_[1], o1_[0]) + 0.006),
                                (*i1_, zf_ - 0.01 + zslope(i1_)), (*i0_, zf_ - 0.01 + zslope(i0_)), (0, 0, 1), 0)
                    if it.get("apron_lip", True):
                        j0_ = (i0_[0] + nr[0] * 0.4, i0_[1] + nr[1] * 0.4)       # flat lip over the pad seam (no slit)
                        j1_ = (i1_[0] + nr[0] * 0.4, i1_[1] + nr[1] * 0.4)
                        quad_facing(ga_, (*i0_, zf_ - 0.01), (*i1_, zf_ - 0.01), (*j1_, zf_ - 0.01), (*j0_, zf_ - 0.01), (0, 0, 1), 0)
                ob_ap = place(f"ROAD_{it['name']}_APRON", ga_, "ROAD", ["asphalt"], props={"status": "drive apron into the shop (user 2026-10-07)"})
                import bmesh
                bm_ = bmesh.new()
                bm_.from_mesh(ob_ap.data)
                bmesh.ops.remove_doubles(bm_, verts=bm_.verts, dist=0.01)
                bmesh.ops.subdivide_edges(bm_, edges=bm_.edges[:], cuts=2, use_grid_fill=True)
                for f_ in bm_.faces:
                    f_.smooth = True
                bm_.to_mesh(ob_ap.data)
                bm_.free()
                if it.get("skirt_depth"):                               # concrete plinth under a level model on a sloping
                    sk_d = it["skirt_depth"]                            # street: no open gap under the floor / slab edges
                    ring_k = [pa, pb, (pb[0] + nr[0] * sk_d, pb[1] + nr[1] * sk_d), (pa[0] + nr[0] * sk_d, pa[1] + nr[1] * sk_d)]
                    g_sk = new_geo()
                    prism(g_sk, ring_k, min(z_road(q_[1], q_[0]) for q_ in ring_k) - 1.2, zf_ - 0.03, 0)
                    place(f"ROW_{it['name']}_PLINTH", g_sk, "BUILDINGS_HIGH", ["concrete_stained"], props={"status": "plinth under the level model"})
                junction_roads.append(f"ROAD_{it['name']}_APRON")
                zone_l = facade_generator.inset_ring(zone_, -1.0)
                for o_ in [o_ for o_ in bpy.data.objects if o_.name.startswith("STREET_LAMP_BRAGA_")]:
                    if point_in_poly((o_.location.x, o_.location.y), zone_l):
                        REPORT["warnings"].append(f"lamp {o_.name} removed (in front of {it['name']})")
                        bpy.data.objects.remove(o_, do_unlink=True)
            prev_nr = nr
            if it.get("variant"):                                       # ERA (backup) / NKA (real): one KN5, the pack drops
                tag_ = "VAR_" + it["variant"].upper() + "_"            # the other variant by node name (clip_kn5 drop_names)
                for k_ in set(bpy.data.objects.keys()) - objs_before_:
                    o_ = bpy.data.objects.get(k_)
                    if o_ is not None and not o_.name.startswith(tag_) and not o_.name.startswith(("ROAD_", "SIDEWALK")):
                        o_.name = tag_ + o_.name
                        o_["track_variant"] = it["variant"]
            fp_ccw = fp_ if signed_area(fp_) > 0 else fp_[::-1]
            obstacles.append((nm_, None, fp_ccw))
            n_rows += 1
            s_ += w_
    tg_ = bpy.data.objects.get("GROUND_VALLEY_CIKAPUNDUNG")             # sink the valley terrain under the row lots (no grass
    if tg_ is not None:                                                 # through floors, no ledges at the sidewalk)
        lowered = 0
        rings_ = [(facade_generator.inset_ring(f_ if signed_area(f_) > 0 else f_[::-1], -2.5), z_) for f_, z_ in ROW_FLOORS]
        for v_ in tg_.data.vertices:
            for r_, z_ in rings_:
                if point_in_poly((v_.co.x, v_.co.y), r_) and v_.co.z > z_ - 0.35:
                    v_.co.z = z_ - 0.35
                    lowered += 1
                    break
        tg_.data.update()
        REPORT["checks"].append({"check": "terrain lowered under street rows", "vertices": lowered, "result": "OK"})
    REPORT["checks"].append({"check": "street rows", "buildings": n_rows, "result": "OK"})
    ROW_SHRUBS_LATE = []
    # ---- SUNIARAJA / PERINTIS EXTRAS (2026-10-06): BNI joglo entrance canopy + royal palms + roof letters, Kedaton hedge
    # wall + gate + roof letters + palms (street_rows.json "extras") ----
    for ex in SR.get("extras", []):
        g = new_geo()
        SL = []

        def sl(n_):
            if n_ not in SL:
                SL.append(n_)
            return SL.index(n_)
        if ex["type"] == "joglo":                                       # two-tier red tile canopy on 4 posts
            cx_, cy_ = ex["xy"]
            nx_, ny_ = ex["facing"]
            Ln = math.hypot(nx_, ny_)
            nx_, ny_ = nx_ / Ln, ny_ / Ln
            rx_, ry_ = ny_, -nx_
            gz_ = z_road(cy_, cx_) - 0.05
            w2, d2 = ex.get("w", 7.0) / 2, ex.get("d", 5.0) / 2

            def R_(a, b):
                return (cx_ + rx_ * a + nx_ * b, cy_ + ry_ * a + ny_ * b)
            for a, b in ((-w2 + 0.4, -d2 + 0.4), (w2 - 0.4, -d2 + 0.4), (w2 - 0.4, d2 - 0.4), (-w2 + 0.4, d2 - 0.4)):
                q_ = R_(a, b)
                box(g, q_[0] - 0.18, q_[0] + 0.18, q_[1] - 0.18, q_[1] + 0.18, gz_, gz_ + 3.4, sl("wood_slats"))
            ring1 = [R_(a, b) for a, b in ((-w2, -d2), (w2, -d2), (w2, d2), (-w2, d2))]
            ring1 = ring1 if signed_area(ring1) > 0 else ring1[::-1]
            prism(g, ring1, gz_ + 3.4, gz_ + 3.7, sl("wood_slats"))
            frustum(g, facade_generator.inset_ring(ring1, -0.6), gz_ + 3.7, gz_ + 4.9, 1.6, sl("plaster_terracotta"))
            ring2 = facade_generator.inset_ring(ring1, 1.5)
            prism(g, ring2, gz_ + 4.9, gz_ + 5.4, sl("wood_slats"))
            frustum(g, facade_generator.inset_ring(ring2, -0.4), gz_ + 5.4, gz_ + 7.0, 0.3, sl("plaster_terracotta"))
            box(g, cx_ - 0.4, cx_ + 0.4, cy_ - 0.4, cy_ + 0.4, gz_ - 0.05, gz_ + 0.1, sl("stone_batukali"))
        elif ex["type"] == "hedge_wall":                                 # low stone wall with a clipped hedge on top
            pts_ = [tuple(p_) for p_ in ex["line"]]
            for (ax_, ay_), (bx_, by_) in zip(pts_, pts_[1:]):
                n_seg = max(1, int(math.dist((ax_, ay_), (bx_, by_)) / 2.0))
                for k_ in range(n_seg):
                    t0, t1 = k_ / n_seg, (k_ + 1) / n_seg
                    p0 = (ax_ + (bx_ - ax_) * t0, ay_ + (by_ - ay_) * t0)
                    p1 = (ax_ + (bx_ - ax_) * t1, ay_ + (by_ - ay_) * t1)
                    if any(math.dist(p0, gt_) < ex.get("gate_w", 4.0) / 2 for gt_ in ex.get("gates", [])):
                        continue
                    dx_, dy_ = p1[0] - p0[0], p1[1] - p0[1]
                    L_ = math.hypot(dx_, dy_)
                    nx_, ny_ = -dy_ / L_ * 0.3, dx_ / L_ * 0.3
                    z0_ = min(z_road(p0[1], p0[0]), z_road(p1[1], p1[0])) - 0.1
                    rg = [(p0[0] - nx_, p0[1] - ny_), (p1[0] - nx_, p1[1] - ny_), (p1[0] + nx_, p1[1] + ny_), (p0[0] + nx_, p0[1] + ny_)]
                    rg = rg if signed_area(rg) > 0 else rg[::-1]
                    prism(g, rg, z0_, z0_ + 0.7, sl("stone_batukali"))
                    rh_ = [(p0[0] - nx_ * 1.15, p0[1] - ny_ * 1.15), (p1[0] - nx_ * 1.15, p1[1] - ny_ * 1.15),
                           (p1[0] + nx_ * 1.15, p1[1] + ny_ * 1.15), (p0[0] + nx_ * 1.15, p0[1] + ny_ * 1.15)]
                    prism(g, rh_ if signed_area(rh_) > 0 else rh_[::-1], z0_ + 0.7, z0_ + 1.45, sl("hedge_leaves"))   # clipped hedge
                    for t3 in (0.15, 0.5, 0.85):                       # hedge on the wall, 3 per 2 m
                        ROW_SHRUBS_LATE.append((p0[0] + (p1[0] - p0[0]) * t3, p0[1] + (p1[1] - p0[1]) * t3, z0_ + 0.7))
                    sgn_in = ex.get("inside", 1)                         # planted bed 1.6 m inside the wall
                    for t3 in (0.25, 0.75):
                        q3 = (p0[0] + (p1[0] - p0[0]) * t3 - nx_ / 0.3 * 1.6 * sgn_in, p0[1] + (p1[1] - p0[1]) * t3 - ny_ / 0.3 * 1.6 * sgn_in)
                        ROW_SHRUBS_LATE.append((q3[0], q3[1], z_road(q3[1], q3[0]) - 0.05))
            for gt_ in ex.get("gates", []):                              # steel gate posts + bars
                z0_ = z_road(gt_[1], gt_[0]) - 0.1
                cylinder(g, gt_[0], gt_[1], z0_, z0_ + 2.0, 0.08, 8, sl("metal_dark"))
        elif ex["type"] == "letters":
            nx_, ny_ = ex["facing"]
            Ln = math.hypot(nx_, ny_)
            nx_, ny_ = nx_ / Ln, ny_ / Ln
            rx_, ry_ = ny_, -nx_                                         # viewer's right when looking at the face
            rx_, ry_ = -rx_, -ry_
            tv_, tf_ = txt3d(ex["text"], ex["size"], ex.get("depth", 0.25), ex.get("font", "C:/Windows/Fonts/bahnschrift.ttf"))
            cx_, cy_ = ex["xy"]
            zb_ = z_road(cy_, cx_) - 0.2 + ex["z"]
            add(g, [(cx_ + rx_ * v[0] + nx_ * (v[2] + 0.15), cy_ + ry_ * v[0] + ny_ * (v[2] + 0.15), zb_ + v[1]) for v in tv_], tf_, sl(ex["material"]))
        elif ex["type"] == "board":                                     # road sign / name plate / banner on posts
            lp_b, hws_b = leg_geom(LEGS_BY_NAME[ex["leg"]][1], LEGS_BY_NAME[ex["leg"]][2])
            qn_ = ex["near"]
            i_b = min(range(len(lp_b) - 1), key=lambda i_: math.dist(((lp_b[i_][0] + lp_b[i_ + 1][0]) / 2, (lp_b[i_][1] + lp_b[i_ + 1][1]) / 2), qn_))
            a_, b_ = lp_b[i_b], lp_b[i_b + 1]
            Lb_ = math.dist(a_, b_) or 1e-9
            tx_, ty_ = (b_[0] - a_[0]) / Lb_, (b_[1] - a_[1]) / Lb_
            sgn_ = 1 if tx_ * (qn_[1] - a_[1]) - ty_ * (qn_[0] - a_[0]) > 0 else -1
            nx_, ny_ = -ty_ * sgn_, tx_ * sgn_                           # from the road centre toward the near point's side
            t_ = max(0.0, min(1.0, ((qn_[0] - a_[0]) * tx_ + (qn_[1] - a_[1]) * ty_) / Lb_))
            off_ = hws_b[i_b] + ex.get("off", 0.5)
            cx_, cy_ = a_[0] + (b_[0] - a_[0]) * t_ + nx_ * off_, a_[1] + (b_[1] - a_[1]) * t_ + ny_ * off_
            fx_, fy_ = {"back": (-tx_, -ty_), "fwd": (tx_, ty_), "road": (-nx_, -ny_), "out": (nx_, ny_)}[ex.get("face", "road")]
            rx_, ry_ = fy_, -fx_                                         # viewer's right when looking at the face... (photo_quad right)
            rx_, ry_ = -rx_, -ry_
            gz_ = z_road(cy_, cx_) - 0.05 + kh
            w_, h_, zc_ = ex["w"], ex["h"], ex["z"]
            arm_ = ex.get("arm", 0.0)
            if arm_:                                                    # overhead: one pole on the kerb, arm over the road
                px_, py_ = cx_ - fx_ * 0.3, cy_ - fy_ * 0.3
                cylinder(g, px_, py_, gz_ - 0.3, gz_ + zc_ + h_ / 2 + 0.4, 0.13, 12, sl("metal_box_grey"))
                cx_, cy_ = cx_ - nx_ * arm_, cy_ - ny_ * arm_
                for dz_ in (h_ / 2 - 0.15, -h_ / 2 + 0.25):
                    ra_ = [(px_ + a3 * (cx_ - px_) / arm_ + (-ny_) * b3, py_ + a3 * (cy_ - py_) / arm_ + nx_ * b3)
                           for a3, b3 in ((0, -0.05), (arm_ + w_ / 2 * 0, -0.05), (arm_, 0.05), (0, 0.05))]
                    prism(g, ra_, gz_ + zc_ + dz_ - 0.05, gz_ + zc_ + dz_ + 0.05, sl("metal_box_grey"))
                posts_ = []
            else:
                posts_ = [0.0] if ex.get("posts", 1) == 1 else [-w_ / 2 + 0.15, w_ / 2 - 0.15]
            for pu_ in posts_:
                cylinder(g, cx_ + rx_ * pu_ - fx_ * 0.06, cy_ + ry_ * pu_ - fy_ * 0.06, gz_ - 0.3, gz_ + zc_ + h_ / 2, 0.045, 8, sl("metal_box_grey"))
            ring_b = [(cx_ + rx_ * a2 + fx_ * b2, cy_ + ry_ * a2 + fy_ * b2) for a2, b2 in ((-w_ / 2, -0.04), (w_ / 2, -0.04), (w_ / 2, 0.0), (-w_ / 2, 0.0))]
            prism(g, ring_b, gz_ + zc_ - h_ / 2 - 0.02, gz_ + zc_ + h_ / 2 + 0.02, sl(ex.get("back_slot", "metal_box_grey")))
            photo_quad(g, (cx_ + fx_ * 0.005, cy_ + fy_ * 0.005, gz_ + zc_), (rx_, ry_, 0.0), (0, 0, 1), w_, h_, sl(ex["mat"]))
            if ex.get("both"):
                photo_quad(g, (cx_ - fx_ * 0.045, cy_ - fy_ * 0.045, gz_ + zc_), (-rx_, -ry_, 0.0), (0, 0, 1), w_, h_, sl(ex["mat"]))
            REPORT["checks"].append({"check": f"board {ex['name']}", "xy": [round(cx_, 1), round(cy_, 1)], "result": "OK"})
        elif ex["type"] == "lights":                                    # invisible CSP lights (signs / screens at night)
            empty("LIGHTS_" + ex["name"], "STREET_FURNITURE", loc=tuple(ex["pts"][0]),
                  props={"csp_lights": json.dumps(ex["pts"]), "csp_light_cfg": json.dumps(ex["cfg"]), "status": ex.get("note", "")})
            continue
        elif ex["type"] == "palms":
            for k_, (px_, py_) in enumerate(ex["pts"]):
                empty(f"TREE_{ex['name']}_{k_:02d}", "VEGETATION", loc=(px_, py_, z_road(py_, px_) - 0.2),
                      props={"preset": "palm", "tree_height_m": ex.get("h", 14.0), "status": "royal palm (SV 2024)"})
            continue
        if g["verts"]:
            place("EXTRA_" + ex["name"], g, "STREET_FURNITURE", SL, uv="mixed", props={"source": ex.get("source", ""), "status": "MODELLED (round 4)"})
    if ROW_SHRUBS_LUSH:
        g_rl = new_geo()
        for (px_, py_, pz_), r_ in ROW_SHRUBS_LUSH:
            shrub_at(g_rl, px_, py_, pz_, r_ * 1.1, 0, 1, "LOD1")
        place("STREET_ROW_PLANTS_LUSH", g_rl, "VEGETATION", ["leaf_green", "plant_stem"], uv="mixed",
              props={"status": "dense beds (BNI front)"})
    if ROW_SHRUBS2:
        g_r2 = new_geo()
        for (px_, py_, pz_), r_ in ROW_SHRUBS2:
            shrub_at(g_r2, px_, py_, pz_, r_, 0, 1, "LOD1")
        place("STREET_ROW_PLANTS", g_r2, "VEGETATION", ["leaf_green", "plant_stem"], uv="mixed",
              props={"status": "vegetation_generator shrubs of the street rows (2026-10-07)"})
    if ROW_SHRUBS_LATE:
        g_h = new_geo()
        for (hx_, hy_, hz_) in ROW_SHRUBS_LATE:
            shrub_at(g_h, hx_, hy_, hz_, 0.95, 0, 1, "LOD1")
        place("EXTRA_HEDGES", g_h, "VEGETATION", ["hedge_leaves", "plant_stem"], uv="mixed", props={"status": "hedge on walls"})


    # ---- FRONTAGE FILL + STREET TREES (2026-10-06 round 3, user: bangun bangunan sepanjang jalan yang terlihat dari mobil;
    # tanam pohon). Empty frontage along every junction leg gets procedural Bandung shophouses / houses (braga_row_buildings
    # .shoprow, seeded), never on roads, the river, the railway or existing buildings; CSP trees in the gaps. ----
    import braga_row_buildings as brb_f
    rf = random.Random(20261006)
    WALLS_F = ["plaster_white_aged", "plaster_stained_white", "plaster_cream_aged", "plaster_yellow_aged", "plaster_pink_aged",
               "plaster_grey", "plaster_lightblue_aged", "plaster_green_light"]
    SHUT_F = ["shutter_braga_grey", "shutter_braga_cream", "shutter_braga_red", "shutter_brown"]
    fill_fp = [o_[2] for o_ in obstacles if len(o_) == 3 and o_[2]]

    def road_near(q, m):
        return in_other_road(q, "", m) or dist_poly(q, cl_pts) < max(ws, wn) / 2 + 3.6

    def lot_ok(fp_):
        cx_, cy_ = sum(p_[0] for p_ in fp_) / 4, sum(p_[1] for p_ in fp_) / 4
        pts_ = fp_ + [(cx_, cy_)] + [((fp_[i_][0] + fp_[(i_ + 1) % 4][0]) / 2, (fp_[i_][1] + fp_[(i_ + 1) % 4][1]) / 2) for i_ in range(4)]
        if not all(bx0 + 2 < p_[0] < bx1 - 2 and by0 + 2 < p_[1] < by1 - 2 for p_ in pts_):
            return False
        if any(road_near(p_, 0.4) for p_ in pts_):
            return False
        if any(dist_poly(p_, riv) < rhw + 2.0 for p_ in pts_) or any(track1.distance(p_) < 7.0 or track2.distance(p_) < 7.0 for p_ in pts_):
            return False
        if any(point_in_poly(p_, jn_["plaza"]) for jn_ in JUNCTIONS for p_ in pts_):
            return False
        for f_ in fill_fp:
            if any(point_in_poly(p_, f_) for p_ in pts_) or any(point_in_poly(q_, fp_) for q_ in f_):
                return False
        return True
    n_fill, n_tree = 0, 0
    # Sidewalk fill in front of every Braga lot (2026-10-16, user: 'trotoar ada yang ga nyambung / bolong'): a paved strip
    # from the facade to the kerb (first carriageway point), 2 cm under the leg sidewalk so it only shows where that walk
    # is missing (set-back fronts, alley mouths, lot gaps); runs 1.5 m past both lot ends to close the gaps between lots.
    gw_ = new_geo()
    for nm_, A_, U_, N_, L_ in ROW_FRONTS:
        if not (150.0 < A_[1] < 560.0 and -60.0 < A_[0] < 130.0):
            continue
        cols_ = []
        u_ = -1.5
        while u_ <= L_ + 1.5 + 1e-6:
            q_ = (A_[0] + U_[0] * u_, A_[1] + U_[1] * u_)
            t_ = 0.3
            while t_ < 9.0 and not in_other_road((q_[0] + N_[0] * t_, q_[1] + N_[1] * t_), "", 0.0):
                t_ += 0.1
            if t_ < 9.0:
                cols_.append([(q_[0] + N_[0] * d_, q_[1] + N_[1] * d_) for d_ in (-0.05, t_)])
            else:
                cols_.append(None)
            u_ += 1.0
        for c0_, c1_ in zip(cols_, cols_[1:]):
            if c0_ and c1_:
                vs_ = [c0_[0], c1_[0], c1_[1], c0_[1]]
                add(gw_, [(x_, y_, z_road(y_, x_) + kh - 0.02) for x_, y_ in vs_], [(0, 1, 2, 3)], 0)
    if gw_["faces"]:
        for i_, f_ in enumerate(gw_["faces"]):                              # make every quad face up
            a_, b_, c_ = (gw_["verts"][j_] for j_ in f_[:3])
            if (b_[0] - a_[0]) * (c_[1] - a_[1]) - (b_[1] - a_[1]) * (c_[0] - a_[0]) < 0:
                gw_["faces"][i_] = tuple(reversed(f_))
        place("SIDEWALK_BRAGA_ROW_FILL", gw_, "SIDEWALK", ["sidewalk_braga_striped"],
              props={"note": "fills sidewalk holes in front of the Braga lots (2026-10-16)"})
    # Braga lots' lamps / trees (2026-10-16, user: lamps + trees where they really are): march out of the facade to the
    # kerb (first carriageway point), place the lamp 0.7 m / the tree 1.0 m behind it.
    for k_, (kind_, q_, n_, op_) in enumerate(STREET_REQ):
        t_ = 0.6
        while t_ < 9.0 and not in_other_road((q_[0] + n_[0] * t_, q_[1] + n_[1] * t_), "", 0.0):
            t_ += 0.1
        t_ = 3.0 if t_ >= 9.0 else t_
        back_ = 0.7 if kind_ == "lamp" else 1.0
        px_, py_ = q_[0] + n_[0] * (t_ - back_), q_[1] + n_[1] * (t_ - back_)
        if kind_ == "lamp":
            o_ = create_instance(f"STREET_LAMP_BRAGA_ROW_{k_:03d}", lamp_mesh, COLL["STREET_FURNITURE"], (px_, py_, z_road(py_, px_) + 0.15),
                                 yaw_from_direction(n_[0], n_[1]), {"status": "Street View 2024/25 position (Braga lots)"})
            REPORT["objects"][o_.name] = {"collection": "STREET_FURNITURE", "triangles": lamp_geo["triangles"]}
            obstacles.append((o_.name, (px_, py_)))
        else:
            empty(f"TREE_BRAGA_SV_{k_:03d}", "VEGETATION", loc=(px_, py_, z_road(py_, px_) + 0.15),
                  props={"preset": op_["preset"], "tree_height_m": op_["h"], "status": "Street View 2024/25 position (Braga lots)"})
    fill_trees = []
    for jn_ in JUNCTIONS:
        for lg_, lp_raw in jn_["legs"]:
            if lg_.get("no_fill"):                                      # user 2026-10-07: no filler houses on this road
                continue
            lp_, hws_ = leg_geom(lg_, lp_raw)
            sws = lg_.get("sidewalk_lr", [jn_["cfg"]["sidewalk_width_m"]] * 2)
            for sd in (1, -1):
                front = offset_var(lp_, [h + sws[0 if sd > 0 else 1] + 0.4 for h in hws_], sd)
                Ls = [0.0]
                for a_, b_ in zip(front, front[1:]):
                    Ls.append(Ls[-1] + math.dist(a_, b_))

                def at_(s_q, front=front, Ls=Ls):
                    s_q = max(0.0, min(Ls[-1], s_q))
                    for i_ in range(len(front) - 1):
                        if Ls[i_ + 1] >= s_q:
                            t_ = (s_q - Ls[i_]) / max(1e-6, Ls[i_ + 1] - Ls[i_])
                            return (front[i_][0] + (front[i_ + 1][0] - front[i_][0]) * t_, front[i_][1] + (front[i_ + 1][1] - front[i_][1]) * t_)
                    return front[-1]
                s_ = 4.0
                while s_ < Ls[-1] - 6.0:
                    w_ = rf.uniform(5.5, 10.5)
                    pa, pb = at_(s_), at_(s_ + w_)
                    ux_, uy_ = pb[0] - pa[0], pb[1] - pa[1]
                    L_ = math.hypot(ux_, uy_)
                    if L_ < 4.0:
                        s_ += 2.0
                        continue
                    ux_, uy_ = ux_ / L_, uy_ / L_
                    nr = (-uy_, ux_)
                    mid_ = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
                    if road_near((mid_[0] + nr[0] * 2, mid_[1] + nr[1] * 2), 0.0):
                        nr = (-nr[0], -nr[1])                              # nr points AWAY from the road (into the lot)
                    N_ = (-nr[0], -nr[1])                                  # facade normal = toward the road
                    dep_ = rf.uniform(9.0, 14.0)
                    fp_ = [pa, pb, (pb[0] + nr[0] * dep_, pb[1] + nr[1] * dep_), (pa[0] + nr[0] * dep_, pa[1] + nr[1] * dep_)]
                    if not lot_ok(fp_):
                        if rf.random() < 0.35 and not road_near(mid_, 0.6) and not any(point_in_poly(mid_, f_) for f_ in fill_fp):
                            fill_trees.append((mid_[0] + nr[0] * 1.5, mid_[1] + nr[1] * 1.5))
                        s_ += 3.0
                        continue
                    U_ = (N_[1], -N_[0])
                    A_ = pa if (pb[0] - pa[0]) * U_[0] + (pb[1] - pa[1]) * U_[1] > 0 else pb
                    floors = rf.choice((1, 2, 2, 2, 3))
                    gf_ = 3.4
                    H_ = gf_ + (floors - 1) * 3.2 + 0.7 if floors > 1 else 4.3
                    kinds = rf.choice((["shutter"], ["shutter", "shutter"], ["glass", "shutter"], ["doors"], ["open", "shutter"], ["gate"]))
                    units = []
                    for kd in kinds:
                        un = {"w": 1.0, "kind": kd, "slot": rf.choice(SHUT_F), "rust": rf.uniform(0.2, 0.7), "tags": rf.random() < 0.3,
                              "shelves": rf.random() < 0.5}
                        if rf.random() < 0.35:
                            un["awning"] = {"kind": rf.choice(("fabric", "slab", "metal")), "slot": rf.choice(("awning_maroon", "tarp_blue",
                                            "cafe_fabric_black", "zinc_corrugated")), "depth": rf.uniform(0.9, 1.6)}
                        units.append(un)
                    spec_ = {"length": L_, "height": H_, "depth": dep_, "gf": gf_, "floors": floors, "wall": rf.choice(WALLS_F),
                             "units": units, "parapet": 0.7,
                             "upper": {"kind": "windows" if floors > 1 else "none", "n": max(1, int(L_ / rf.uniform(2.4, 3.4))),
                                       "frame": rf.choice(("window_frame_white", "window_frame_dark_wood", "metal_dark")),
                                       "cols": rf.choice((2, 2, 3)), "broken": rf.uniform(0.0, 0.25),
                                       "balconette": rf.random() < 0.15, "rail": rf.random() < 0.15},
                             "ac": [L_ * rf.uniform(0.2, 0.8)] if rf.random() < 0.4 else [], "pipe": rf.random() < 0.5}
                    gz_ = min(z_road(q_[1], q_[0]) for q_ in fp_) - 0.2
                    F_ = brb_f.Fac(A_, N_, gz_, name=f"FILL_{lg_['name']}_{n_fill}", lit_pct=20)
                    try:
                        top_ = brb_f.shoprow(F_, spec_)
                    except Exception as ex_:                               # never let one lot stop the build
                        REPORT["warnings"].append(f"fill lot skipped: {ex_}")
                        s_ += 3.0
                        continue
                    if rf.random() < 0.55:                                 # pitched zinc / tile roof on houses
                        rs_ = rf.choice(("zinc_corrugated", "roof_tile_red", "tin_roof_brown"))
                        F_.quad((-0.3, 0.6, top_), (L_ + 0.3, 0.6, top_), (L_ + 0.3, -dep_ / 2, top_ + 1.6), (-0.3, -dep_ / 2, top_ + 1.6),
                                (0, 0.6, 1), rs_, both=True)
                        F_.quad((-0.3, -dep_ - 0.3, top_), (L_ + 0.3, -dep_ - 0.3, top_), (L_ + 0.3, -dep_ / 2, top_ + 1.6),
                                (-0.3, -dep_ / 2, top_ + 1.6), (0, -0.6, 1), rs_, both=True)
                        for ug_ in (-0.3, L_ + 0.3):                       # gable ends (open gables read as 'atap bolong')
                            brb_f.tri(F_, (ug_, 0.6, top_), (ug_, -dep_ - 0.3, top_), (ug_, -dep_ / 2, top_ + 1.6), WALLS_F[0])
                    place(f"FILL_{lg_['name']}_{n_fill:03d}", F_.g, "BUILDINGS_LOW", F_.slots, uv="mixed",
                          props={"status": "PROCEDURAL frontage fill (seeded); not a surveyed building", "height_m": round(H_, 1)})
                    fp_ccw = fp_ if signed_area(fp_) > 0 else fp_[::-1]
                    fill_fp.append(fp_ccw)
                    obstacles.append((f"FILL_{n_fill}", None, fp_ccw))
                    n_fill += 1
                    s_ += w_ + rf.choice((0.0, 0.0, 0.3, 1.2))
    # ---- BRAGA GAP FILL (2026-10-07, user: 'banyak bangunan bolong di Braga, tambal oleh bangunan lain'): walk the Braga
    # frontage every 0.5 m; any open run >= 1.5 m between buildings gets an infill shophouse of exactly that width, as deep
    # as the lot allows (14 / 10 / 7 / 4.5 m). Asia Afrika map part (y < 245) is left to the AA build. ----
    n_gap = 0
    for jn_ in JUNCTIONS:
        for lg_, lp_raw in jn_["legs"]:
            if lg_["name"] != "BRAGA_S":
                continue
            lp_, hws_ = leg_geom(lg_, lp_raw)
            sws = lg_.get("sidewalk_lr", [jn_["cfg"]["sidewalk_width_m"]] * 2)
            for sd in (1, -1):
                front = offset_var(lp_, [h + sws[0 if sd > 0 else 1] + 0.4 for h in hws_], sd)
                Ls = [0.0]
                for a_, b_ in zip(front, front[1:]):
                    Ls.append(Ls[-1] + math.dist(a_, b_))

                def at_g(s_q, front=front, Ls=Ls):
                    s_q = max(0.0, min(Ls[-1], s_q))
                    for i_ in range(len(front) - 1):
                        if Ls[i_ + 1] >= s_q:
                            t_ = (s_q - Ls[i_]) / max(1e-6, Ls[i_ + 1] - Ls[i_])
                            return (front[i_][0] + (front[i_ + 1][0] - front[i_][0]) * t_, front[i_][1] + (front[i_ + 1][1] - front[i_][1]) * t_)
                    return front[-1]

                def into(s_q):                                              # unit normal into the lot at s
                    pa_, pb_ = at_g(s_q - 0.5), at_g(s_q + 0.5)
                    L_ = math.dist(pa_, pb_) or 1e-9
                    nr_ = (-(pb_[1] - pa_[1]) / L_, (pb_[0] - pa_[0]) / L_)
                    m_ = at_g(s_q)
                    return nr_ if not road_near((m_[0] + nr_[0] * 2, m_[1] + nr_[1] * 2), 0.0) else (-nr_[0], -nr_[1])

                def covered(s_q):
                    p_ = at_g(s_q)
                    if p_[1] < 245.0 or in_other_road(p_, "BRAGA_S", 1.0):
                        return True
                    nr_ = into(s_q)
                    return any(point_in_poly((p_[0] + nr_[0] * dd_, p_[1] + nr_[1] * dd_), f_) for dd_ in (1.0, 2.5, 4.5) for f_ in fill_fp)
                ss_ = [k_ * 0.5 for k_ in range(int(Ls[-1] / 0.5) + 1)]
                cov_ = [covered(q_) for q_ in ss_]
                runs, st_ = [], None
                for q_, c_ in zip(ss_, cov_ + [True]):
                    if not c_ and st_ is None:
                        st_ = q_
                    elif c_ and st_ is not None:
                        runs.append((st_, q_))
                        st_ = None
                if st_ is not None:
                    runs.append((st_, ss_[-1]))
                for sa_, sb_ in runs:
                    if sb_ - sa_ < 1.5:
                        continue
                    sa_, sb_ = sa_ - 0.25, sb_ + 0.25                          # close the half-sample slits
                    pa, pb = at_g(sa_), at_g(sb_)
                    L_ = math.dist(pa, pb)
                    nr = into((sa_ + sb_) / 2)
                    N_ = (-nr[0], -nr[1])
                    U_ = (N_[1], -N_[0])
                    A_ = pa if (pb[0] - pa[0]) * U_[0] + (pb[1] - pa[1]) * U_[1] > 0 else pb
                    dep_ = None
                    for dtry in (14.0, 10.0, 7.0, 4.5):
                        fp_ = [pa, pb, (pb[0] + nr[0] * dtry, pb[1] + nr[1] * dtry), (pa[0] + nr[0] * dtry, pa[1] + nr[1] * dtry)]
                        shr = facade_generator.inset_ring(fp_ if signed_area(fp_) > 0 else fp_[::-1], 0.3)
                        mids_ = shr + [(sum(q_[0] for q_ in shr) / 4, sum(q_[1] for q_ in shr) / 4)]
                        if any(point_in_poly(q_, f_) for q_ in mids_ for f_ in fill_fp) or any(road_near(q_, 0.2) for q_ in mids_[2:]):
                            continue
                        dep_ = dtry
                        break
                    if dep_ is None:
                        continue
                    floors = rf.choice((2, 2, 3))
                    H_ = 3.6 + (floors - 1) * 3.3 + 0.8
                    spec_ = {"length": L_, "height": H_, "depth": dep_, "gf": 3.6, "floors": floors, "wall": rf.choice(WALLS_F),
                             "units": [{"w": 1.0, "kind": rf.choice(("shutter", "shutter", "glass", "doors")) if L_ > 2.4 else "doors",
                                        "slot": rf.choice(SHUT_F), "rust": rf.uniform(0.2, 0.6), "tags": rf.random() < 0.4, "shelves": True}],
                             "parapet": 0.8, "upper": {"kind": "windows", "n": max(1, int(L_ / 2.6)), "cols": 2, "broken": 0.1,
                                                       "frame": rf.choice(("window_frame_white", "window_frame_dark_wood", "metal_dark"))},
                             "pipe": rf.random() < 0.5}
                    gz_ = min(z_road(q_[1], q_[0]) for q_ in (pa, pb)) - 0.2
                    F_ = brb_f.Fac(A_, N_, gz_, name=f"GAP_BRAGA_{n_gap}", lit_pct=25)
                    brb_f.shoprow(F_, spec_)
                    place(f"GAP_BRAGA_{n_gap:03d}", F_.g, "BUILDINGS_HIGH", F_.slots, uv="mixed",
                          props={"status": "PROCEDURAL Braga gap infill (user 2026-10-07)", "height_m": round(H_, 1)})
                    fp_ = [pa, pb, (pb[0] + nr[0] * dep_, pb[1] + nr[1] * dep_), (pa[0] + nr[0] * dep_, pa[1] + nr[1] * dep_)]
                    fill_fp.append(fp_ if signed_area(fp_) > 0 else fp_[::-1])
                    n_gap += 1
    REPORT["checks"].append({"check": "Braga gap fill", "buildings": n_gap, "result": "OK"})
    tree_xy = [(t_[1][0], t_[1][1]) for t_ in trees]
    for k_, (tx_, ty_) in enumerate(fill_trees):                            # CSP trees (the exporter turns these empties into trees)
        if any(math.dist((tx_, ty_), p_) < 6.0 for p_ in tree_xy) or any(point_in_poly((tx_, ty_), f_) for f_ in fill_fp):
            continue
        preset_ = rf.choice(("shade_round", "shade_round", "shade_spreading", "tall_slender", "palm"))
        h_ = rf.uniform(7.0, 14.0)
        empty(f"TREE_FILL_{k_:03d}", "VEGETATION", loc=(tx_, ty_, z_road(ty_, tx_) - 0.2),
              props={"preset": preset_, "tree_height_m": round(h_, 1), "status": "PROCEDURAL street tree (round 3)"})
        tree_xy.append((tx_, ty_))
        n_tree += 1
    REPORT["checks"].append({"check": "frontage fill", "buildings": n_fill, "trees": n_tree, "result": "OK"})

    # ---- GROUND ----
    g = new_geo()
    yf = max(by0, CN["y1"])
    box(g, max(bx0, VT["x"][1]), bx1, yf, by1, ZG - 0.3, ZG, 0)          # flat part (the valley grid covers x < VT.x1)
    y = max(by0, CN["ground_from_y"])
    while y < yf - 1e-6:                                   # connector ramp: 4 m strips following zr
        y2 = min(yf, y + 4.0)
        quad_facing(g, (bx0, y, z_road(y) - 0.2), (bx1 + 45, y, z_road(y) - 0.2), (bx1 + 45, y2, z_road(y2) - 0.2), (bx0, y2, z_road(y2) - 0.2),
                    (0, 0, 1), 0)                          # +45 m: buildings east of the connector reach past bx1
        y = y2
    ys = [p[1] for p in track1.p + track2.p]
    hwc = P("slice", "RAIL_CORRIDOR_HALF_WIDTH_M")
    if VT["x"][0] > cx0:                                      # west strip only where the valley grid does not reach
        box(g, cx0, VT["x"][0], min(ys) - hwc, max(ys) + hwc, ZG - 0.3, ZG - 0.002, 0)
    box(g, bx1, cx1, min(ys) - hwc, max(ys) + hwc, ZG - 0.3, ZG - 0.002, 0)
    place("GROUND_TERRAIN", g, "GROUND", ["GROUND_PLACEHOLDER"], props={"status": "FLAT at BASE_ELEVATION - 0.2 m (PROVISIONAL)"})

    # ---- TRAIN (modular; R4 LOD0 detail from asset_kai_train, LOD1 = R3 envelope) ----
    vdefs = P("train", "VEHICLES")
    fz, uz = P("train", "BODY_FLOOR_Z"), P("train", "UNDERFRAME_BOTTOM_Z")

    def vehicle_geo(kind):
        d = vdefs[kind]
        Lv, W, H = d["length"], d["width"], d["height"]
        Lb = Lv - (0.8 if kind == "CC206" else 0.92)          # body length (coupler gaps)
        g = new_geo()
        if kind == "CC206":
            box(g, -Lb / 2, Lb / 2, -W / 2, W / 2, uz + 0.25, 1.25, 1)                               # frame / walkway
            box(g, Lb / 2 - 1.6, Lb / 2, -1.2, 1.2, 1.25, 2.6, 0)                                    # short hood
            box(g, Lb / 2 - 4.0, Lb / 2 - 1.6, -W / 2, W / 2, 1.25, H, 0)                            # cab
            box(g, Lb / 2 - 3.95, Lb / 2 - 1.55, -W / 2 + 0.25, W / 2 - 0.25, 2.55, 3.25, 2)         # cab windows
            box(g, -Lb / 2, Lb / 2 - 4.0, -1.1, 1.1, 1.25, 3.3, 0)                                   # long hood
            box(g, Lb / 2 - 0.2, Lb / 2 + 0.2, -1.3, 1.3, uz + 0.25, 1.25, 1)                        # red pilot
            for x in (-Lb / 2 + 2.6, Lb / 2 - 2.6):
                box(g, x - 1.9, x + 1.9, -1.2, 1.2, uz, uz + 1.0, 3)                                 # bogie envelope
            return g, ["TRAIN_LOCO_PLACEHOLDER", "TRAIN_LOCO_RED_PLACEHOLDER", "TRAIN_GLASS_PLACEHOLDER", "METAL_PLACEHOLDER"]
        box(g, -Lb / 2 + 1.0, Lb / 2 - 1.0, -1.25, 1.25, uz, fz, 3)                                  # underframe / bogies
        box(g, -Lb / 2, Lb / 2, -W / 2, W / 2, fz, H - 0.25, 0)                                      # body
        box(g, -Lb / 2 + 0.5, Lb / 2 - 0.5, -W / 2 + 0.3, W / 2 - 0.3, H - 0.25, H, 0)               # roof / AC units
        if kind == "PANORAMIC":
            box(g, -Lb / 2 + 3.0, Lb / 2 - 3.0, -W / 2 - 0.01, W / 2 + 0.01, 1.8, 2.95, 2)           # big side glazing
            box(g, -Lb / 2 + 3.0, Lb / 2 - 3.0, -0.6, 0.6, H - 0.25, H + 0.005, 2)                   # roof glass strip
        else:
            box(g, -Lb / 2 + 3.2, Lb / 2 - 3.2, -W / 2 - 0.01, W / 2 + 0.01, 1.95, 2.75, 2)          # window band
        return g, [("TRAIN_PANORAMIC_PLACEHOLDER" if kind == "PANORAMIC" else "TRAIN_PLACEHOLDER"),
                   "TRAIN_LOCO_RED_PLACEHOLDER", "TRAIN_GLASS_PLACEHOLDER", "METAL_PLACEHOLDER"]

    consist = P("train", "CONSIST")
    total = sum(vdefs[k]["length"] for k in consist)
    track = track1 if P("train", "TRACK") == "RAIL_TRACK_01" else track2
    s_tr_cross = s_cross if track is track1 else bisect(lambda s: side_of(cl.at(cl.length / 2), cl.tangent(cl.length / 2), track.at(s)),
                                                        0, track.length)
    root = empty("TRAIN_ROOT", "TRAIN", loc=(cross_pt[0], cross_pt[1], zr),
                 props={"consist": ",".join(consist), "total_length_m": round(total, 3),
                        "total_length_status": "PROVISIONAL (sum of vehicle lengths; executive count CONSIST_REFERENCE_REQUIRED)",
                        "reference": P("train", "REFERENCE_COMBINATION"), "direction": "EASTBOUND", "track": P("train", "TRACK"),
                        "blockout_pose": "panoramic centre on the road centreline",
                        "s_cross_on_track": round(s_tr_cross, 3)})
    shared = {}
    s_front = s_tr_cross + P("train", "BLOCKOUT_FRONT_S_FROM_CROSSING")
    acc = 0.0
    exec_n = 0
    REPORT["train"] = {"consist": consist, "total_length_m": round(total, 3), "vehicles": []}
    train_boxes = []
    bpy.context.view_layer.update()
    for idx, kind in enumerate(consist):
        d = vdefs[kind]
        sc = s_front - acc - d["length"] / 2
        acc += d["length"]
        a, b = track.at(sc - 7.0), track.at(sc + 7.0)
        cxy = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        head = math.atan2(b[1] - a[1], b[0] - a[0])
        if kind == "EXECUTIVE":
            exec_n += 1
            name, coll = f"TRAIN_EXECUTIVE_{exec_n:02d}", "EXECUTIVE_CARS"
        else:
            name = {"CC206": "TRAIN_CC206", "POWER_CAR": "TRAIN_POWER_CAR", "PANORAMIC": "TRAIN_PANORAMIC"}[kind]
            coll = {"CC206": "LOCOMOTIVE", "POWER_CAR": "POWER_CAR", "PANORAMIC": "PANORAMIC"}[kind]
        lv_ = train_assets.VEHICLES[kind].get("liveries")
        skey = kind if not lv_ else f"{kind}_{lv_[(exec_n - 1) % len(lv_)]}"   # one mesh per livery (photo wraps)
        if skey not in shared:
            g, slots = train_assets.VEHICLES[kind]["geo"](lv_[(exec_n - 1) % len(lv_)]) if lv_ else train_assets.VEHICLES[kind]["geo"]()
            m0 = create_shared_mesh(f"TRAIN_{skey}_LOD0_MESH", g, [mat(m) for m in slots])
            box_uv(m0, skip_explicit=True)                              # livery decals keep their 0..1 UVs
            gl, ml = vehicle_geo(kind)
            m1 = create_shared_mesh(f"TRAIN_{kind}_LOD1_MESH", gl, [mat(m) for m in ml])
            box_uv(m1)
            bk = train_assets.VEHICLES[kind]["bogie"]
            if bk not in shared:
                bg, bslots = train_assets.BOGIES[bk]()
                bm = create_shared_mesh(f"TRAIN_BOGIE_{bk}_MESH", bg, [mat(m) for m in bslots])
                box_uv(bm)
                shared[bk] = (bm, sum(len(f) - 2 for f in bg["faces"]))
            shared[skey] = (m0, sum(len(f) - 2 for f in g["faces"]), m1)
        mesh, tris, mesh_lod1 = shared[skey]
        obj = bpy.data.objects.new(name, mesh)
        COLL[coll].objects.link(obj)
        obj.location = (cxy[0], cxy[1], zr)
        obj.rotation_euler = (0, 0, head)
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()
        obj["vehicle_type"] = kind
        obj["consist_index"] = idx
        obj["length_m"] = d["length"]
        obj["dimension_status"] = d["status"]
        if name == "TRAIN_EXECUTIVE_04":
            obj["note"] = "slot may be the M1 dining car (secondary source); CONSIST_REFERENCE_REQUIRED"
        REPORT["objects"][name] = {"collection": coll, "triangles": tris}
        bmesh_, btris = shared[train_assets.VEHICLES[kind]["bogie"]]
        bx_ = train_assets.VEHICLES[kind]["bogie_x"]
        for tag, sx in (("F", bx_), ("R", -bx_)):
            bo = bpy.data.objects.new(f"{name}_BOGIE_{tag}", bmesh_)
            COLL[coll].objects.link(bo)
            bo.parent = obj
            bo.location = (sx, 0.0, 0.0)
            bo["pivot"] = "bogie centre on the rail top"
            REPORT["objects"][bo.name] = {"collection": coll, "triangles": btris}
        lo = bpy.data.objects.new(f"{name}_LOD1", mesh_lod1)
        COLL["LOD"].objects.link(lo)
        lo.parent = obj
        lo.hide_render = True
        lo.hide_viewport = True
        lo["lod"] = "LOD1 (R3 blockout envelope); distances in R5"
        REPORT["objects"][lo.name] = {"collection": "LOD", "triangles": len(mesh_lod1.polygons) * 2}
        REPORT["train"]["vehicles"].append({"name": name, "type": kind, "s_centre_from_crossing": round(sc - s_tr_cross, 2)})
        cs, sn = math.cos(head), math.sin(head)
        hl, hwid = (d["length"] - 0.8) / 2, d["width"] / 2
        train_boxes.append((name, [(cxy[0] + cs * u - sn * v, cxy[1] + sn * u + cs * v) for u, v in
                                   ((-hl, -hwid), (hl, -hwid), (hl, hwid), (-hl, hwid))]))
    REPORT["checks"].append({"check": "train total length vs provisional", "sum_of_vehicles_m": round(total, 2),
                             "provisional_m": P("train", "TRAIN_TOTAL_LENGTH_PROVISIONAL"),
                             "result": "OK" if abs(total - P("train", "TRAIN_TOTAL_LENGTH_PROVISIONAL")) < 2 else "DIFFERS"})
    REPORT["checks"].append({"check": "panoramic position", "index": consist.index("PANORAMIC"),
                             "result": "OK (front: CC206, POWER_CAR, PANORAMIC)" if consist[:3] == ["CC206", "POWER_CAR", "PANORAMIC"] else "WRONG ORDER"})

    # ---- NARIPAN NIGHT (2026-12-17, user: 'bangunan sekitarnya tidak ada lampu jadi jalannya kelihatan gelap'):
    # galvanised single-arm LED PJU poles staggered on both walks (kerb 2.6 m in front of the property line, probed on the AA
    # build) + warm gate / porch lamps on the property line wherever a lot has no light within 7 m. ----
    sys.path.insert(0, os.path.join(ROOT, "scripts", "tools"))
    import naripan_1994_lots as N94
    gP, pju_l, gate_l = new_geo(), [], []
    have_ = []
    for o_ in bpy.data.objects:
        if o_.get("csp_lights"):
            have_ += [tuple(q_[:2]) for q_ in json.loads(o_["csp_lights"])]
    obst_xy = [tuple(o_[1][:2]) for o_ in obstacles if len(o_) >= 2 and o_[1] is not None and len(o_[1]) >= 2]
    PJU_SLOTS = ["metal_box_grey", "lamp_glass", "cafe_steel_black"]
    no_pju = [(552.0, 590.0, 1)]                                       # 1994 Coffee driveway (north)

    def walk_frame(x, side):
        y0 = N94.interp(N94.NB if side > 0 else N94.SB, x)
        y1 = N94.interp(N94.NB if side > 0 else N94.SB, x + 1.0)
        tx, ty = 1.0, y1 - y0
        L_ = math.hypot(tx, ty)
        tx, ty = tx / L_, ty / L_
        rd = (ty, -tx) if side > 0 else (-ty, tx)                     # unit vector from the property line toward the road
        return (x, y0), rd
    for side, xs_ in ((1, range(372, 968, 64)), (-1, range(404, 968, 64))):
        for x in xs_:
            if any(a_ <= x <= b_ and sd_ == side for a_, b_, sd_ in no_pju):
                continue
            for dx_ in (0.0, 3.0, -3.0, 6.0, -6.0):
                (bx, by), rd = walk_frame(x + dx_, side)
                px, py = bx + rd[0] * 2.2, by + rd[1] * 2.2
                if all(math.dist((px, py), q_) > 2.0 for q_ in obst_xy):
                    break
            else:
                continue
            gz_ = z_aa(px, py)
            cylinder(gP, px, py, gz_ - 0.3, gz_ + 0.4, 0.14, 10, 0)                    # cast base
            cylinder(gP, px, py, gz_ + 0.4, gz_ + 8.0, 0.085, 10, 0, r_top=0.05)       # tapered galvanised shaft
            ax_, ay_ = rd
            arm = [(px, py, gz_ + 7.6), (px + ax_ * 0.6, py + ay_ * 0.6, gz_ + 7.95), (px + ax_ * 1.7, py + ay_ * 1.7, gz_ + 8.15)]
            from mesh_primitives import tube as _tube
            from braga_geo import extend as _extend
            _extend(gP, _tube(arm, 0.04, 6, 0, radius_end=0.035))
            hx, hy, hz = px + ax_ * 1.95, py + ay_ * 1.95, gz_ + 8.12                 # flat LED head
            nx_, ny_ = -ay_, ax_
            P_ = lambda a, b, z: (hx + ax_ * a + nx_ * b, hy + ay_ * a + ny_ * b, z)
            for (za, zb, sl) in ((hz, hz + 0.09, 0),):
                quad_facing(gP, P_(-0.32, -0.14, zb), P_(0.32, -0.14, zb), P_(0.32, 0.14, zb), P_(-0.32, 0.14, zb), (0, 0, 1), 0)
                for (a0, b0, a1, b1) in ((-0.32, -0.14, 0.32, -0.14), (0.32, -0.14, 0.32, 0.14), (0.32, 0.14, -0.32, 0.14), (-0.32, 0.14, -0.32, -0.14)):
                    quad_facing(gP, P_(a0, b0, za), P_(a1, b1, za), P_(a1, b1, zb), P_(a0, b0, zb), (a0 + a1, b0 + b1, 0), 0)
            quad_facing(gP, P_(-0.28, -0.11, hz - 0.005), P_(-0.28, 0.11, hz - 0.005), P_(0.28, 0.11, hz - 0.005),
                        P_(0.28, -0.11, hz - 0.005), (0, 0, -1), 1)                       # LED lens (night emissive)
            pju_l.append([round(hx, 3), round(hy, 3), round(hz - 0.15, 3)])
            obstacles.append((f"NARIPAN_PJU_{len(pju_l):02d}", (px, py)))
    gG2 = new_geo()
    for side in (1, -1):                                                  # gate / porch lamps where it is dark
        for x in range(366, 968, 11):
            (bx, by), rd = walk_frame(x, side)
            if any(math.dist((bx, by), q_) < 7.0 for q_ in have_ + [tuple(q_[:2]) for q_ in pju_l]):
                continue
            if any(a_ <= x <= b_ and sd_ == side for a_, b_, sd_ in no_pju):
                continue
            lx, ly = bx + rd[0] * 0.12, by + rd[1] * 0.12
            gz_ = z_aa(bx, by)
            box(gG2, -0.07, 0.07, -0.07, 0.07, 2.35, 2.62, 2, xf=lambda q, lx=lx, ly=ly, gz_=gz_: (lx + q[0], ly + q[1], gz_ + q[2]))
            box(gG2, -0.055, 0.055, -0.055, 0.055, 2.38, 2.58, 1, xf=lambda q, lx=lx, ly=ly, gz_=gz_: (lx + rd[0] * 0.003 + q[0], ly + rd[1] * 0.003 + q[1], gz_ + q[2]))
            gate_l.append([round(lx + rd[0] * 0.3, 3), round(ly + rd[1] * 0.3, 3), round(gz_ + 2.4, 3)])
            have_.append((bx, by))
    if pju_l:
        place("NARIPAN_PJU", gP, "STREET_FURNITURE", PJU_SLOTS, uv="mixed",
              props={"status": "PATTERN: LED PJU every 64 m per side, staggered (positions ESTIMATED, user 2026-12-17)"})
        o_ = bpy.data.objects.new("NARIPAN_PJU_LIGHTS", None)
        COLL["STREET_FURNITURE"].objects.link(o_)
        o_["csp_lights"] = json.dumps(pju_l)
        o_["csp_light_cfg"] = json.dumps({"color": "1, 0.95, 0.86, 7", "range": 24, "fade_at": 450, "spec": 0.8,
                                          "spot": 130, "sharp": 0.25, "dir": "0, -1, 0"})
    if gate_l:
        place("NARIPAN_GATE_LAMPS", gG2, "STREET_FURNITURE", PJU_SLOTS, uv="mixed",
              props={"status": "gate / porch lamps on dark lots (PATTERN, user 2026-12-17)"})
        o_ = bpy.data.objects.new("NARIPAN_GATE_LIGHTS", None)
        COLL["STREET_FURNITURE"].objects.link(o_)
        o_["csp_lights"] = json.dumps(gate_l)
        o_["csp_light_cfg"] = json.dumps({"color": "1, 0.82, 0.58, 2.2", "range": 7, "fade_at": 250, "spec": 0.6})
    REPORT.setdefault("checks", []).append({"check": "naripan night lights", "result": f"{len(pju_l)} PJU, {len(gate_l)} gate lamps"})

    # ---- SIGN LIGHTS (2026-10-08, user: semua tempelan pakai lampu halus kalau malam): every photo-textured sign / board /
    # banner / screen that has no CSP light within 4 m gets a soft light 1.2 m in front of it (two for wide boards). ----
    sign_skip = {"braga_spbu_wall_bay", "frieze_meander", "cafe_rug", "braga_tugu_window"}
    lights_have = []
    for o_ in bpy.data.objects:
        if o_.get("csp_lights"):
            lights_have += [mathutils.Vector(q_) for q_ in json.loads(o_["csp_lights"])]
        if o_.name.startswith("STREET_LAMP_BRAGA"):
            lights_have.append(o_.location + mathutils.Vector((0, 0, 5)))
    new_l, n_sign = [], 0
    for o_ in list(bpy.data.objects):
        if o_.type != "MESH" or o_.name.startswith(("COLLISION", "TRAIN")):
            continue
        me_, mw_ = o_.data, o_.matrix_world
        for pg_ in me_.polygons:
            if pg_.material_index >= len(me_.materials) or me_.materials[pg_.material_index] is None:
                continue
            key_ = me_.materials[pg_.material_index].name
            key_ = key_[4:] if key_.startswith("MAT_") else key_
            if CATALOG.get(key_, {}).get("generator") != "photo" or key_ in sign_skip or pg_.area < 0.15:
                continue
            c_ = mw_ @ pg_.center
            n_ = (mw_.to_3x3() @ pg_.normal).normalized()
            if abs(n_.z) > 0.7:                                         # floor / roof decals
                continue
            if any((c_ - l_).length < 4.0 for l_ in lights_have + new_l):
                continue
            n_sign += 1
            h_ = mathutils.Vector((n_.x, n_.y, 0)).normalized()
            span_ = max((mw_ @ me_.vertices[i_].co - c_).length for i_ in pg_.vertices)
            side_ = mathutils.Vector((-h_.y, h_.x, 0))
            offs_ = [0.0] if span_ < 2.5 else [-span_ * 0.45, span_ * 0.45]
            for of_ in offs_:
                new_l.append(c_ + h_ * 1.2 + side_ * of_ + mathutils.Vector((0, 0, -0.3)))
    if new_l:
        empty("SIGN_SOFT_LIGHTS", "STREET_FURNITURE", loc=tuple(new_l[0]),
              props={"csp_lights": json.dumps([[round(c_, 3) for c_ in q_] for q_ in new_l]),
                     "csp_light_cfg": json.dumps({"color": "1, 0.96, 0.88, 2.2", "range": 4.5, "fade_at": 200, "spec": 0.5}),
                     "status": "soft night light on signs without one (2026-10-08)"})
    REPORT["checks"].append({"check": "sign soft lights", "signs_lit": n_sign, "lights": len(new_l), "result": "OK"})

    # ---- CAMERAS ----
    cams = []
    for cdef in P("cameras", "LIST"):
        cam = bpy.data.cameras.new(cdef["name"] + "_DATA")
        cam.sensor_fit = "HORIZONTAL"
        cam.sensor_width = 36.0
        cam.lens = 18.0 / math.tan(math.radians(cdef["hfov_deg"]) / 2)
        cam.clip_end = 3000.0
        obj = bpy.data.objects.new(cdef["name"], cam)
        COLL["CINEMATIC_CAMERAS"].objects.link(obj)
        px, py, pz = cdef["pos"]
        lx, ly, lz_ = cdef["look_at"]
        obj.location = (px, py, Z0 + pz)
        dx, dy, dz = lx - px, ly - py, (Z0 + lz_) - (Z0 + pz)
        obj.rotation_euler = (math.atan2(math.hypot(dx, dy), -dz), 0.0, math.atan2(dy, dx) - math.pi / 2)
        obj["hfov_deg"] = cdef["hfov_deg"]
        obj["status"] = "PROVISIONAL (R2 plan)"
        REPORT["objects"][cdef["name"]] = {"collection": "CINEMATIC_CAMERAS", "triangles": 0}
        cams.append((cdef["name"], (px, py, Z0 + pz)))

    # ---- COLLISION (basic blockout copies) ----
    road_g = new_geo()
    for nm in ("ROAD_BRAGA_SOUTH", "ROAD_BRAGA_NORTH", "CROSSING_SURFACE_JPL162", "ROAD_VIADUCT_MOUTH", *junction_roads):
        if nm not in bpy.data.objects:
            continue
        m = bpy.data.objects[nm].data
        add(road_g, [tuple(v.co) for v in m.vertices], [tuple(p.vertices) for p in m.polygons])
    place("COLLISION_ROAD", road_g, "COLLISION", ["COLLISION_PLACEHOLDER"], props={"ac_prefix_later": "1ROAD"})
    sw_g = new_geo()
    for gg in sidewalk_geo.values():
        add(sw_g, gg["verts"], gg["faces"])
    place("COLLISION_SIDEWALK", sw_g, "COLLISION", ["COLLISION_PLACEHOLDER"], props={"ac_prefix_later": "1SIDEWALK"})
    rl_g = new_geo()
    for gg in ballast_geo.values():
        add(rl_g, gg["verts"], gg["faces"])
    place("COLLISION_RAILWAY", rl_g, "COLLISION", ["COLLISION_PLACEHOLDER"], props={"ac_prefix_later": "1GRASS (ballast)"})
    COLL["COLLISION"].hide_viewport = True
    COLL["COLLISION"].hide_render = True
    for lc in bpy.context.view_layer.layer_collection.children["BANDUNG_BRAGA_CROSSING"].children:
        if lc.name == "COLLISION":
            lc.exclude = False
            lc.hide_viewport = True

    validate(track1, track2, obstacles, cams, trees, train_boxes, Z0)
    return cams


# ----------------------------------------------------------------------------- validation


def validate(track1, track2, obstacles, cams, trees, train_boxes, Z0):
    clear = P("crossing", "TRAIN_CLEARANCE_HALF_WIDTH")
    cmin = P("cameras", "MIN_CLEARANCE_M")
    fails = []
    for ob in obstacles:
        name, p = ob[0], ob[1]
        pts = [p] if p is not None else ob[2]
        for tname, tr in (("RAIL_TRACK_01", track1), ("RAIL_TRACK_02", track2)):
            d = min(tr.distance(q) for q in pts)
            if d < clear:
                fails.append({"object": name, "track": tname, "distance_m": round(d, 2), "required_m": clear})
    REPORT["checks"].append({"check": "static objects vs train envelope (both tracks)", "half_width_m": clear,
                             "result": "OK" if not fails else "FAIL", "failures": fails})
    cam_issues = []
    polys = [ob for ob in obstacles if ob[1] is None]
    for cname, (x, y, z) in cams:
        for tname, tr in (("RAIL_TRACK_01", track1), ("RAIL_TRACK_02", track2)):
            if tr.distance((x, y)) < clear + cmin:
                cam_issues.append(f"{cname} within {clear + cmin} m of {tname}")
        for name, _, poly in polys:
            if point_in_poly((x, y), poly):
                cam_issues.append(f"{cname} inside {name}")
        for name, p in [ob[:2] for ob in obstacles if ob[1] is not None]:
            if math.hypot(x - p[0], y - p[1]) < cmin:
                cam_issues.append(f"{cname} within {cmin} m of {name}")
        for tid, c, r, rz in trees:
            if ((x - c[0]) / r) ** 2 + ((y - c[1]) / r) ** 2 + ((z - c[2]) / rz) ** 2 < 1:
                cam_issues.append(f"{cname} inside canopy of {tid}")
        if z < Z0 + 0.3:
            cam_issues.append(f"{cname} below road + 0.3 m")
        for tn, box_ in train_boxes:
            if point_in_poly((x, y), box_):
                cam_issues.append(f"{cname} inside {tn} (blockout pose)")
    REPORT["checks"].append({"check": "camera clearance", "result": "OK" if not cam_issues else "FAIL", "issues": cam_issues})
    # train vs buildings / poles in blockout pose (polygon overlap by vertex test)
    clips = []
    for tn, box_ in train_boxes:
        for ob in obstacles:
            pts = [ob[1]] if ob[1] is not None else ob[2]
            if any(point_in_poly(q, box_) for q in pts):
                clips.append(f"{tn} x {ob[0]}")
    REPORT["checks"].append({"check": "train blockout pose clipping (2D)", "result": "OK" if not clips else "FAIL", "issues": clips})
    names = [o.name for o in bpy.data.objects]
    generic = [n for n in names if re.match(r"^(Cube|Plane|Cylinder|Sphere|Cone|Torus|Empty|Camera|Light|Text|Mesh)(\.\d+)?$", n)]
    dup = [n for n in names if re.search(r"\.\d{3}$", n)]
    REPORT["checks"].append({"check": "naming", "objects": len(names), "generic_names": generic, "suffix_duplicates": dup,
                             "result": "OK" if not generic and not dup else "FAIL"})
    expected = ["ROAD_BRAGA_NORTH", "ROAD_BRAGA_SOUTH", "CROSSING_SURFACE_JPL162", "RAIL_TRACK_01", "RAIL_TRACK_02",
                "CROSSING_POLE_WEST", "CROSSING_POLE_EAST", "CROSSING_BARRIER_WEST", "CROSSING_BARRIER_EAST",
                "SIGN_STOP_WEST", "SIGN_WARNING_BOARD_WEST", "CROSSING_GUARD_HOUSE", "SIDEWALK_NORTH", "SIDEWALK_SOUTH",
                "TRAIN_CC206", "TRAIN_POWER_CAR", "TRAIN_PANORAMIC", "TRAIN_EXECUTIVE_01",
                "CAMERA_01_PLAYER_APPROACH", "CAMERA_02_CROSSING_STATIC", "CAMERA_03_TRAIN_SIDE", "CAMERA_04_TRAIN_REAR",
                "CAMERA_05_BRAGA_ESTABLISHING"]
    missing = [n for n in expected if n not in names]
    REPORT["checks"].append({"check": "required objects", "missing": missing, "result": "OK" if not missing else "FAIL"})
    proj_ok = (PROJECT["origin"]["lat"], PROJECT["origin"]["lon"], PROJECT["origin"]["ele"]) == (-6.921, 107.609, 700.0)
    REPORT["checks"].append({"check": "origin = bandung_asia_afrika data/project.json", "result": "OK" if proj_ok else "FAIL"})
    tris = sum(v["triangles"] for v in REPORT["objects"].values())
    REPORT["stats"] = {"objects": len(names), "triangles_total": tris,
                       "triangles_train": sum(v["triangles"] for k, v in REPORT["objects"].items() if k.startswith("TRAIN_")),
                       "triangles_buildings": sum(v["triangles"] for k, v in REPORT["objects"].items() if k.startswith("BUILDING_")),
                       "materials": len(bpy.data.materials)}
    REPORT["provisional"] = [f"{grp}.{k} = {v['value']} ({v['status']})" for grp, d in PARAMS.items() if isinstance(d, dict)
                             for k, v in d.items() if isinstance(v, dict) and "status" in v and v["status"] != "VERIFIED"]


def _setup_preview_lighting(sc):
    """Render-only: sky world + sun for the given preview time. Removed again after rendering."""
    rp = P("r4", "RENDER")
    world = sc.world or bpy.data.worlds.new("WORLD_PREVIEW")
    sc.world = world
    if world.node_tree is None and hasattr(world, "use_nodes"):
        world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_WORLD":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    for attr, val in (("sun_disc", False), ("sun_elevation", math.radians(rp["sun_elevation_deg"])),
                      ("sun_rotation", math.radians(90 - rp["sun_azimuth_deg"]))):
        if hasattr(sky, attr):
            setattr(sky, attr, val)
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = rp.get("sky_strength", 0.35)
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    sun_data = bpy.data.lights.new("PREVIEW_SUN_DATA", "SUN")
    sun_data.energy = rp["sun_strength"]
    sun_data.angle = math.radians(0.6)
    sun = bpy.data.objects.new("PREVIEW_SUN", sun_data)
    sc.collection.objects.link(sun)
    el, az = math.radians(rp["sun_elevation_deg"]), math.radians(rp["sun_azimuth_deg"])
    d = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))   # towards the sun (x=E, y=N)
    sun.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), d[2]), 0.0, math.atan2(d[1], d[0]) + math.pi / 2)
    return [sun]


def _proportion_proxies(sc):
    """Render-only scale references: a 4.4 m car stopped at the stop line, a 1.7 m person on the west sidewalk."""
    objs = []
    z0 = P("terrain", "BASE_ELEVATION_M") - PROJECT["origin"]["ele"]
    ys = REPORT["stop_line_y"]
    g = new_geo()
    box(g, -0.88, 0.88, -2.2, 2.2, 0.18, 0.95, 0)
    box(g, -0.8, 0.8, -1.2, 1.0, 0.95, 1.5, 1)
    m = create_shared_mesh("PROXY_CAR_MESH", g, [mat("loco_paint_red"), mat("train_window_glass")])
    car = bpy.data.objects.new("PROXY_CAR", m)
    car.location = (1.4, ys + 2.6, z0)
    sc.collection.objects.link(car)
    objs.append(car)
    g = new_geo()
    cylinder(g, 0, 0, 0, 1.45, 0.17, 10, 0)
    ellipsoid(g, (0, 0, 1.58), 0.12, 0.13, 5, 8, 0)
    m = create_shared_mesh("PROXY_PERSON_MESH", g, [mat("train_rubber")])
    person = bpy.data.objects.new("PROXY_PERSON", m)
    person.location = (-6.0, ys + 1.5, z0 + P("road", "KERB_HEIGHT"))
    sc.collection.objects.link(person)
    objs.append(person)
    return objs


def render_previews(cams):
    sc = bpy.context.scene
    rp = P("r4", "RENDER")
    sc.render.engine = rp["engine"]
    for attr, val in (("taa_render_samples", rp["samples"]), ("use_raytracing", True), ("use_shadows", True)):
        if hasattr(sc.eevee, attr):
            setattr(sc.eevee, attr, val)
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    sc.render.resolution_x, sc.render.resolution_y = rp["resolution"]
    temp = _setup_preview_lighting(sc)
    proxies = _proportion_proxies(sc)
    g = new_geo()                                            # preview-only far ground (the slice ends at its boundary)
    zg = P("terrain", "BASE_ELEVATION_M") - PROJECT["origin"]["ele"] - 0.25
    box(g, -1500, 1500, -900, 2200, zg - 0.1, zg, 0)
    far = bpy.data.objects.new("PREVIEW_FAR_GROUND", create_shared_mesh("PREVIEW_FAR_GROUND_MESH", g, [mat("ground_dirt_grass")]))
    box_uv(far.data)
    sc.collection.objects.link(far)
    temp += proxies + [far]
    os.makedirs(os.path.join(OUT, "previews"), exist_ok=True)
    for cname, _ in cams:
        for o in proxies:                                    # scale proxies only where they do not block the view
            o.hide_render = cname not in ("CAMERA_01_PLAYER_APPROACH", "CAMERA_05_BRAGA_ESTABLISHING", "CAMERA_06_BRAGA_DIRECTION")
        sc.camera = bpy.data.objects[cname]
        sc.render.filepath = os.path.join(OUT, "previews", cname + ".png")
        bpy.ops.render.render(write_still=True)
    for o in temp:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
        elif data is not None:
            bpy.data.lights.remove(data)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cameras = build()
    if "--no-render" not in sys.argv:
        render_previews(cameras)
    bpy.context.scene.camera = bpy.data.objects["CAMERA_02_CROSSING_STATIC"]
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "bandung_braga_crossing_R4.blend"))
    with open(os.path.join(OUT, "r4_validation.json"), "w", encoding="utf-8") as fh:
        json.dump(REPORT, fh, indent=1, default=str)
    for c in REPORT["checks"]:
        print("CHECK", c["check"], "->", c["result"])
    print("STATS", REPORT["stats"])
    for w in REPORT["warnings"]:
        print("WARN", w)
