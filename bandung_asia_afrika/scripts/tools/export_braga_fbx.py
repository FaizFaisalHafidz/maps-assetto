"""
export_braga_fbx.py: R5 export of the bandung_braga_crossing slice for ksEditor (the user saves the KN5).

    D:\\Blender\\blender.exe --background output/braga_crossing/bandung_braga_crossing_R4.blend \\
        --python scripts/tools/export_braga_fbx.py

Never saves the .blend. Writes:
  output/ac_export_braga/bandung_braga_crossing.fbx (+ .fbx.ini ksEditor persistence, texture/)
  output/ac_track/bandung_braga_crossing/  (data/surfaces.ini, ui/, map.png, extension/ext_config.ini,
                                            extension/lua/braga_crossing.lua) - KN5 goes here, saved from ksEditor
and copies the track folder into the AC tracks folder (without overwriting a KN5 that is already there).

Scene preparation (on the in-memory copy):
  - physics names: COLLISION_* / GROUND_TERRAIN -> 1ROAD_ / 1SIDEWALK_ / 1GRASS_ (config), invisible 1WALL prisms
  - animated parts become empties (FBX nulls -> KN5 dummies) with identity rotation and baked child meshes:
      TRAIN_<vehicle>  (body + bogies + loco lamps; vehicle forward baked to AC +Z = Blender -Y)
      XING_GATE_WEST/EAST (hinge; boom baked in its raised rest pose)
    the Lua script moves / rotates these dummies (setPosition / setOrientation / setRotation)
  - crossing lamp lenses split into XING_LAMP_<side>_<L|R> meshes with their own material (blinking)
  - static meshes merged per physics prefix / flags / 80 m cell (export_ksedit.merge_by_cell)
AC coordinates = (x, z, -y) of Blender; FBX axes as in export_ksedit (Y up, -Z forward).
"""

import json
import math
import os
import shutil
import sys

import bmesh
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


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_script_path())))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "tools"))
from texture_generator import write_png  # noqa: E402
import export_ksedit as ks  # noqa: E402  (AA exporter; main() is guarded)

CFG = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "ac_track_braga.json"), encoding="utf-8"))
PARAMS = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "blockout_params.json"), encoding="utf-8"))
CATALOG = json.load(open(os.path.join(ROOT, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
TRACK_ID = CFG["track_id"]
OUT = os.path.join(ROOT, "output", "ac_export_braga")
TEX = os.path.join(OUT, "texture")
TRACK_DIR = os.path.join(ROOT, "output", "ac_track", TRACK_ID)
FBX = os.path.join(OUT, TRACK_ID + ".fbx")
LOG = []


def log(*a):
    msg = " ".join(str(x) for x in a)
    LOG.append(msg)
    print("EXPORT", msg)


def to_ac(v):
    return (v[0], v[2], -v[1])


def lib_material(name):
    mat = bpy.data.materials.get("MAT_" + name)
    if mat is None:
        import material_generator
        mat = material_generator.build_material(name, CATALOG[name], os.path.join(ROOT, "assets", "textures"))
    return mat


def mesh_object(name, verts, faces, mat, coll):
    me = bpy.data.meshes.new(name + "_MESH")
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name="UVMap")
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def unparent_keep(o):
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw


def bake_into(o, empty, extra=None):
    """Give o its own mesh with vertices in the empty's space (empty has identity rotation),
    then parent it to the empty with an identity local transform."""
    o.data = o.data.copy()
    m = empty.matrix_world.inverted() @ o.matrix_world
    if extra is not None:
        m = extra @ m
    o.data.transform(m)
    o.parent = None
    o.matrix_world = mathutils.Matrix.Identity(4)
    o.parent = empty
    o.matrix_parent_inverse = mathutils.Matrix.Identity(4)
    o.matrix_basis = mathutils.Matrix.Identity(4)


def write_train_kn5(parts, path, catalog):
    """The train as its own KN5 (loaded by the Lua with loadKN5): one dummy per vehicle (BRT_<vehicle>, origin = vehicle
    centre at rail height, forward = AC +Z), one mesh per part x material. Track KN5 meshes are static for CSP (culled by
    their load-time bounds), so a moved train never showed in game."""
    import kn5_io
    mats, mat_index, textures = [], {}, {}
    by_vehicle = {}
    for o in parts:
        by_vehicle.setdefault(o.parent.name if o.parent else "XING_LAMPS", []).append(o)
    vnodes = []
    for vname, objs in by_vehicle.items():
        meshes = []
        for o in objs:
            mloc = (o.parent.matrix_world.inverted() @ o.matrix_world) if o.parent else o.matrix_world
            me = o.data = o.data.copy()
            me.transform(mloc)                                  # vehicle-local (train) / world (lamp lenses)
            me.calc_loop_triangles()
            uvl = me.uv_layers.active.data if me.uv_layers else None
            cn = me.corner_normals
            by_mat = {}
            for tri in me.loop_triangles:
                by_mat.setdefault(tri.material_index, []).append(tri)
            for mi, tris in sorted(by_mat.items()):
                mat = me.materials[mi] if mi < len(me.materials) else None
                if mat is None:
                    continue
                if mat.name not in mat_index:
                    key = mat.name[4:] if mat.name.startswith("MAT_") else mat.name
                    shader, blend, test, depth, variables, res = ks.material_setup(mat, catalog.get(key, {}))
                    props = {n: (f1, (0.0, 0.0), tuple(f3 or (0.0, 0.0, 0.0)), (0.0, 0.0, 0.0, 0.0))
                             for n, (f1, f3) in variables.items()}
                    if "Reflection" in shader:
                        props.setdefault("isAdditive", 0.0)
                    maps = []
                    for slot, tex in res:
                        if tex and tex != "NULL" and os.path.isfile(os.path.join(TEX, tex)):
                            textures.setdefault(tex, open(os.path.join(TEX, tex), "rb").read())
                            maps.append((slot, len(maps), tex))
                    mat_index[mat.name] = len(mats)
                    mats.append({"name": mat.name, "shader": shader, "blend": blend, "alphatest": bool(test), "depth": depth,
                                 "props": props, "maps": maps})
                chunk, verts, idx, remap = 0, [], [], {}

                def flush():
                    if not idx:
                        return
                    xs = [v[0] for v in verts]
                    ys = [v[1] for v in verts]
                    zs = [v[2] for v in verts]
                    c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
                    r = max(math.dist(c, v[:3]) for v in verts)
                    meshes.append({"class": 2, "name": f"BRT_{o.name}_M{mi}_{chunk}", "active": True, "shadows": True,
                                   "visible": True, "transparent": mats[mat_index[mat.name]]["blend"] == 1,
                                   "verts": list(verts), "indices": list(idx), "material": mat_index[mat.name],
                                   "sphere": (c, r), "children": []})
                for tri in tris:
                    if len(verts) > 65000:
                        flush()
                        chunk, verts, idx, remap = chunk + 1, [], [], {}
                    for li, vi in zip(tri.loops, tri.vertices):
                        p = me.vertices[vi].co
                        n = cn[li].vector if len(cn) else tri.normal
                        u, v = (uvl[li].uv if uvl else (0.0, 0.0))
                        key = (vi, round(u, 4), round(v, 4), round(n.x, 3), round(n.y, 3), round(n.z, 3))
                        if key not in remap:
                            remap[key] = len(verts)
                            verts.append((p.x, p.z, -p.y, n.x, n.z, -n.y, u, -v, 1.0, 0.0, 0.0))
                        idx.append(remap[key])
                flush()
        vnodes.append({"class": 1, "name": "BRT_" + vname, "active": True, "children": meshes,
                       "matrix": (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)})
    root = {"class": 1, "name": "braga_train", "active": True, "children": vnodes,
            "matrix": (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    kn5_io.write_kn5(path, list(textures.items()), mats, root)
    return sum(len(v["children"]) for v in vnodes), len(mats), len(textures)


def split_by_material(o, mat_name, new_name):
    """Move the faces using material MAT_<mat_name> into a new object (same transform / parent)."""
    me = o.data
    idx = [i for i, m in enumerate(me.materials) if m and m.name == "MAT_" + mat_name]
    if not idx:
        return None
    me = o.data = me.copy()
    part = me.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in idx], context="FACES")
    bm.to_mesh(me)
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(part)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in idx], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(part)
    bm.free()
    p = bpy.data.objects.new(new_name, part)
    for c in o.users_collection:
        c.objects.link(p)
    p.parent = o.parent
    p.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    p.matrix_basis = o.matrix_basis.copy()
    return p


def main():
    os.makedirs(TEX, exist_ok=True)
    for c in bpy.data.collections:                              # joins / exports need every object enabled
        c.hide_viewport = False
        c.hide_render = False

    def unhide(lc):
        lc.exclude = False
        lc.hide_viewport = False
        for ch in lc.children:
            unhide(ch)
    unhide(bpy.context.view_layer.layer_collection)
    for o in bpy.data.objects:
        o.hide_viewport = False
        o.hide_set(False)
    work = bpy.data.collections.new("AC_EXPORT")
    bpy.context.scene.collection.children.link(work)
    z0 = PARAMS["terrain"]["BASE_ELEVATION_M"]["value"] - 700.0

    # ---------------------------------------------------------------- drop what AC does not get
    trees = []                                                  # R5: CSP trees instead of mesh trees (as Asia Afrika)
    for o in list(bpy.data.collections["VEGETATION"].objects):
        if o.get("preset") is None:                             # shrub meshes (planters, Viaduk) stay meshes: only real
            continue                                            # trees become CSP trees (they used to vanish into one tree)
        trees.append({"id": o.name, "xyz": tuple(o.matrix_world.translation), "preset": o.get("preset", "shade_round"),
                      "height": o.get("tree_height_m")})
        bpy.data.objects.remove(o, do_unlink=True)
    for coll_name in ("LOD", "CINEMATIC_CAMERAS"):
        for o in list(bpy.data.collections[coll_name].objects):
            bpy.data.objects.remove(o, do_unlink=True)
    track_data = {k: bpy.data.objects[k] for k in ("RAIL_TRACK_01", "TRAIN_ROOT")}
    path_xy = json.loads(track_data["RAIL_TRACK_01"]["centerline_json"])
    rail_y = float(track_data["RAIL_TRACK_01"]["rail_top_z"])
    s_cross = float(track_data["TRAIN_ROOT"]["s_cross_on_track"])

    # ---------------------------------------------------------------- animated: train vehicles
    import asset_kai_train as ta
    vehicles = sorted([o for o in bpy.data.objects if o.get("vehicle_type")], key=lambda o: o["consist_index"])
    acc = 0.0
    veh_data = []
    turn = mathutils.Matrix.Rotation(-math.pi / 2, 4, "Z")      # vehicle forward +X -> Blender -Y (= AC +Z, 'look')
    park = mathutils.Vector((-900.0, 0.0, 0.0))                   # parked far west until the script places it
    animated = []
    for o in vehicles:
        name = o.name
        o.name = name + "_BODY"
        e = bpy.data.objects.new(name, None)
        work.objects.link(e)
        e.location = o.matrix_world.translation + park
        bpy.context.view_layer.update()
        kids = [c for c in bpy.data.objects if c.parent == o]
        lamps = split_by_material(o, "train_lamp_lens", name + "_LAMPS") if o["vehicle_type"] == "CC206" else None
        bpy.context.view_layer.update()                             # new LAMPS object needs a valid matrix_world
        parts = [o] + kids + ([lamps] if lamps else [])
        local_of = {p.name: o.matrix_world.inverted() @ p.matrix_world for p in parts}   # before the body moves (its
        for part in parts:                                                                # bogies follow it -> stale)
            local = local_of[part.name]                             # geometry in vehicle space
            part.data = part.data.copy()
            part.data.transform(turn @ local)
            part.parent = None
            part.matrix_world = mathutils.Matrix.Identity(4)
            part.parent = e
            part.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            part.matrix_basis = mathutils.Matrix.Identity(4)
            part.location = (0.0, 0.0, 0.0)
            animated.append(part)
        e.location = (e.location.x, e.location.y, rail_y)
        kind = o["vehicle_type"]
        bx = ta.VEHICLES[kind]["bogie_x"]
        axle_offsets = (-1.85, 0.0, 1.85) if kind == "CC206" else (-1.2, 1.2)
        meshes = [name + "_BODY"] + [f"{name}_BODY_SUB{i}" for i in range(14)]
        for part in ("BOGIE_F", "BOGIE_R", "LAMPS"):
            meshes += [f"{name}_{part}"] + [f"{name}_{part}_SUB{i}" for i in range(4)]
        veh_data.append({"name": name, "length": float(o["length_m"]), "offset": round(acc, 3), "bogie_half": bx,
                         "park": [round(c, 4) for c in to_ac(e.location)], "meshes": meshes,
                         "axles": sorted(round(sb * bx + a, 3) for sb in (1, -1) for a in axle_offsets)})
        acc += float(o["length_m"])
    headlight_mesh = "BRT_TRAIN_CC206_LAMPS_M0_0"                      # in braga_train.kn5 (write_train_kn5 naming)
    log(f"train: {len(veh_data)} vehicle dummies, consist length {acc:.2f} m")

    # ---------------------------------------------------------------- animated: gates, lamps
    gates = []
    for side in ("WEST", "EAST"):
        arm = bpy.data.objects[f"CROSSING_BARRIER_{side}"]
        hinge = arm.matrix_world.translation.copy()
        axis_b = (arm.matrix_world.to_3x3() @ mathutils.Vector((0, 1, 0))).normalized()   # lowering: +90 deg about local Y
        lowered_dir = (arm.matrix_world.to_3x3() @ mathutils.Vector((1, 0, 0))).normalized()
        e = bpy.data.objects.new(f"XING_GATE_{side}", None)
        work.objects.link(e)
        e.location = hinge
        bpy.context.view_layer.update()
        arm.name = f"XING_GATE_{side}_ARM"
        bake_into(arm, e)
        animated.append(arm)
        gates.append({"name": e.name, "meshes": [f"{arm.name}"] + [f"{arm.name}_SUB{i}" for i in range(6)],
                      "hinge": [round(c, 4) for c in to_ac(hinge)],
                      "axis": [round(c, 5) for c in to_ac(axis_b)],
                      "dir": [round(to_ac(lowered_dir)[0], 5), round(to_ac(lowered_dir)[2], 5)],
                      "length": PARAMS["crossing"]["BARRIER_LENGTH"]["value"]})
    bells = []                                                  # crossing speakers (before static merging renames the posts)
    for side in ("WEST", "EAST"):
        mw = bpy.data.objects[f"CROSSING_POLE_{side}"].matrix_world
        bells.append([round(c, 3) for c in to_ac(mw @ mathutils.Vector((0, 0.3, PARAMS["crossing"]["SPEAKER_Z"]["value"])))])
    street_lights = []                                          # CSP night lights, one per lamp pole (as Asia Afrika)
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith("STREET_LAMP_BRAGA_"):
            continue
        glass = [i for i, m in enumerate(o.data.materials) if m and m.name == "MAT_lamp_glass"]
        cs = [o.matrix_world @ p.center for p in o.data.polygons if p.material_index in glass]
        if cs:
            street_lights.append([round(c, 3) for c in to_ac(sum(cs, mathutils.Vector()) / len(cs))])
    flood_lights = []                                           # objects carrying csp_lights (e.g. tugu uplights)
    for o in bpy.data.objects:
        if o.get("csp_lights"):
            cfg_ = json.loads(o["csp_light_cfg"]) if o.get("csp_light_cfg") else None
            flood_lights += [([round(c, 3) for c in to_ac(mathutils.Vector(p))], cfg_) for p in json.loads(o["csp_lights"])]
    log(f"street lights: {len(street_lights)}, flood lights: {len(flood_lights)}")
    lamps = []
    base_lens = lib_material("signal_lens_red")
    for side in ("WEST", "EAST"):
        for k, lr in enumerate(("L", "R")):
            o = bpy.data.objects[f"CROSSING_WARNING_LIGHT_{side}_{lr}"]
            lens = split_by_material(o, "signal_lens_red", f"XING_LAMP_{side}_{lr}")
            m = base_lens.copy()
            m.name = f"MAT_signal_lens_red_{side}_{lr}"
            lens.data.materials.clear()
            lens.data.materials.append(m)
            bpy.context.view_layer.update()
            c_ = lens.matrix_world @ (sum((v.co for v in lens.data.vertices), mathutils.Vector()) / len(lens.data.vertices))
            lamps.append({"name": lens.name, "phase": k, "mesh": f"BRT_{lens.name}_M0_0",
                          "pos": [round(x, 3) for x in to_ac(c_)]})
    log(f"crossing: {len(gates)} gate dummies, {len(lamps)} lamp meshes")

    # ---------------------------------------------------------------- physics names + walls
    phys = CFG["physics"]
    for src, dst in phys.items():
        o = bpy.data.objects.get(src)
        if o is not None:
            o.name = dst
            if src.startswith("COLLISION"):
                o["ac_invisible"] = True
    wall_v, wall_f = [], []
    h = CFG["walls"]["height_m"]

    def prism(ring, zb, zt):
        b = len(wall_v)
        for x, y in ring:
            wall_v.append((x, y, zb))
        for x, y in ring:
            wall_v.append((x, y, zt))
        n = len(ring)
        for i in range(n):
            j = (i + 1) % n
            wall_f.append((b + i, b + j, b + n + j, b + n + i))
    for o in bpy.data.objects:
        if o.get("osm_way") and o.name.startswith(("BUILDING_", "CROSSING_GUARD_HOUSE", "CROSSING_BOX")) \
                and not o.name.endswith(("_GRIME", "_ROOF")):
            me = o.data
            mw = o.matrix_world
            zs = [(mw @ v.co).z for v in me.vertices]
            zmin = min(zs)
            ring = [((mw @ v.co).x, (mw @ v.co).y) for v in me.vertices if (mw @ v.co).z < zmin + 0.05]
            if len(ring) >= 3:
                cx = sum(p[0] for p in ring) / len(ring)
                cy = sum(p[1] for p in ring) / len(ring)
                ring = sorted(set(ring), key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
                hull = []                                         # convex hull (monotone chain)
                pts = sorted(set(ring))
                for seq in (pts, pts[::-1]):
                    part = []
                    for p in seq:
                        while len(part) >= 2 and ((part[-1][0] - part[-2][0]) * (p[1] - part[-2][1]) -
                                                  (part[-1][1] - part[-2][1]) * (p[0] - part[-2][0])) <= 0:
                            part.pop()
                        part.append(p)
                    hull += part[:-1]
                prism(hull, zmin - 0.5, z0 + h)
    pl = PARAMS["crossing"]["PLINTH"]["value"]
    for side in ("WEST", "EAST"):
        po = bpy.data.objects[f"CROSSING_POLE_{side}"]
        mw = po.matrix_world
        ring = [tuple((mw @ mathutils.Vector((sx * pl[0] / 2, sy * pl[1] / 2, 0))).xy)
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        prism(ring, z0 - 0.3, z0 + 1.2)
    for o in bpy.data.objects:                                  # R6 boards / fences / sign boxes: oriented bbox prism
        if o.type == "MESH" and o.get("ac_wall_box"):
            bb = [o.matrix_world @ mathutils.Vector(o.bound_box[i]) for i in (0, 4, 7, 3)]
            zs_ = [(o.matrix_world @ mathutils.Vector(c)).z for c in o.bound_box]
            prism([tuple(c.xy) for c in bb], min(zs_) - 0.3, max(max(zs_), min(zs_) + 2.0))   # own height (SPBU: AA ground)
        if o.type == "MESH" and o.get("wall_rings"):         # explicit rings (canopy islands, shops: drive under the canopy)
            for ring_, za_, zb_ in json.loads(o["wall_rings"]):
                prism([tuple(p) for p in ring_], za_, zb_)
    wall = mesh_object("1WALL_BUILDINGS", wall_v, wall_f, lib_material("collision_invisible"), work)
    wall["ac_invisible"] = True
    log(f"walls: {len(wall_f)} faces")

    # ---------------------------------------------------------------- spawn dummies (local -Y = forward = south)
    def dummy(name, x, y):
        d = bpy.data.objects.new(name, None)
        work.objects.link(d)
        d.location = (x, y, z0 + 0.3)
        return d
    sp = CFG["spawn"]
    for i, (x, y) in enumerate(sp["start"]):
        dummy(f"AC_START_{i}", x, y)
    for i, (x, y) in enumerate(sp["pit"]):
        dummy(f"AC_PIT_{i}", x, y)
    dummy("AC_HOTLAP_START_0", *sp["hotlap"])

    # ---------------------------------------------------------------- static meshes: unparent, merge
    for o in list(bpy.data.objects):
        if o.type == "EMPTY" and o.name in ("TRAIN_ROOT", "RAIL_TRACK_01", "RAIL_TRACK_02"):
            for c in [c for c in bpy.data.objects if c.parent == o]:
                unparent_keep(c)
            bpy.data.objects.remove(o, do_unlink=True)
    keep_static, keep_anim = [], []
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            continue
        if o in animated or (o.parent and o.parent.name.startswith(("TRAIN_", "XING_GATE_"))):
            keep_anim.append(o)
            continue
        if o.get("door_hinge") is not None:                     # Naripan shop doors: own name, swung by naripan_stores.lua
            o["ac_alpha_blend"] = True                          # glass leaf (per-material TRANSPARENT in the .fbx.ini)
            keep_anim.append(o)
            continue
        if o.parent is not None:
            unparent_keep(o)
        if o.name.startswith(("XING_LAMP_", "SPBU_PYLON_TICKER", "VAR_")):   # VAR_: track variants keep their names
            keep_anim.append(o)                                  # own material, keep the name (Lua finds it)
            continue
        keep_static.append(o)
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.parent is None and o.users_collection
              and not o.name.startswith(("TRAIN_", "XING_GATE_", "AC_"))]:
        bpy.data.objects.remove(o, do_unlink=True)              # CROSSING_* parents were meshes; nothing else left
    for o in keep_static:                                       # alpha only if a USED slot is alpha (facade objects carry
        used_slots = {p.material_index for p in o.data.polygons}  # an unused grime_decals slot -> walls went see-through)
        if o.get("ac_invisible") is None and any(
                i < len(o.data.materials) and o.data.materials[i] and
                CATALOG.get(o.data.materials[i].name[4:], {}).get("alpha_blend") for i in used_slots):
            o["ac_alpha_blend"] = True
    keep_static = ks.merge_by_cell(keep_static)
    keep = keep_static + keep_anim

    # ---------------------------------------------------------------- meshes: own copy, slots, triangulate, UV tiles
    big = []
    for o in keep:
        me = o.data = o.data.copy()
        ks.compact_slots(me)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        uv = me.uv_layers.active.data
        for poly in me.polygons:
            mat = me.materials[poly.material_index] if poly.material_index < len(me.materials) else None
            if mat is None:
                continue
            su = 1.0 / float(mat.get("uv_tile_u_m", 1.0) or 1.0)
            sv = 1.0 / float(mat.get("uv_tile_v_m", 1.0) or 1.0)
            if su == 1.0 and sv == 1.0:
                continue
            for li in poly.loop_indices:
                u, v = uv[li].uv
                uv[li].uv = (u * su, v * sv)
        if len(me.loops) > ks.MAX_CORNERS and o.parent is None:
            big.append(o)
    for o in big:
        parts = ks.split_mesh_object(o)
        keep.remove(o)
        keep.extend(parts)
        bpy.data.objects.remove(o)
    # everything else out of the scene
    keep_set = set(keep)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in keep_set:
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type not in ("MESH", "EMPTY"):
            bpy.data.objects.remove(o, do_unlink=True)

    # ---------------------------------------------------------------- materials: solid textures, copy images
    used = {s.material for o in keep for s in o.material_slots if s.material}
    for mat in used:
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
        if bsdf is None or bsdf.inputs["Base Color"].is_linked:
            continue
        r, g, b, _ = bsdf.inputs["Base Color"].default_value
        to_srgb = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        key = mat.name[4:]
        base_key = key if key in CATALOG else key.rsplit("_", 2)[0]
        alpha = 0.0 if CATALOG.get(base_key, {}).get("invisible") else 1.0
        path = os.path.join(TEX, f"{mat.name}_solid.png")
        write_png(path, [[[to_srgb(r), to_srgb(g), to_srgb(b), alpha]] * 4] * 4)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(path, check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    copied = 0
    for img in bpy.data.images:
        src = bpy.path.abspath(img.filepath) if img.filepath else ""
        if not src or not os.path.isfile(src):
            continue
        dst = os.path.join(TEX, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)
            copied += 1
        img.filepath = dst
    log(f"materials: {len(used)}, textures copied: {copied}")

    # ---------------------------------------------------------------- train -> its own KN5 (not in the track FBX)
    train_parts = [o for o in keep if (o.parent is not None and o.parent.name.startswith("TRAIN_"))
                   or o.name.startswith("XING_LAMP_")]                   # lamp lenses: track meshes ignore emissive changes
    kn5_path = os.path.join(TRACK_DIR, "extension", "lua", "braga_train.kn5")
    cat_dyn = dict(CATALOG)
    for lamp in lamps:
        cat_dyn["signal_lens_red_" + lamp["name"][len("XING_LAMP_"):]] = CATALOG["signal_lens_red"]
    n_m, n_mat, n_tex = write_train_kn5(train_parts, kn5_path, cat_dyn)
    log(f"train KN5 {kn5_path}: {n_m} meshes, {n_mat} materials, {n_tex} textures ({os.path.getsize(kn5_path) / 1e6:.1f} MB)")
    for o in train_parts:
        keep.remove(o)
        bpy.data.objects.remove(o, do_unlink=True)
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith("TRAIN_")]:
        bpy.data.objects.remove(o, do_unlink=True)

    # ---------------------------------------------------------------- FBX + ksEditor persistence
    bpy.ops.export_scene.fbx(filepath=FBX, use_selection=False, object_types={"MESH", "EMPTY"},
                             global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=True,
                             path_mode="RELATIVE", embed_textures=False, add_leaf_bones=False)
    catalog = dict(CATALOG)
    for lamp in lamps:                                          # per-lamp lens materials share the base spec
        catalog["signal_lens_red_" + lamp["name"][len("XING_LAMP_"):]] = CATALOG["signal_lens_red"]
    n_mat = ks.write_persistence(FBX + ".ini", FBX, keep, catalog)
    log(f"FBX {FBX} ({os.path.getsize(FBX) / 1e6:.1f} MB), {len(keep)} mesh objects, persistence {n_mat} materials")

    # ---------------------------------------------------------------- track folder
    write_track_folder(path_xy, rail_y, s_cross, veh_data, gates, lamps, headlight_mesh, trees, bells, street_lights, flood_lights)


def lua_value(v, ind=""):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(round(v, 4)) if isinstance(v, float) else str(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "{" + ", ".join(lua_value(x) for x in v) + "}"
    return "{" + ", ".join(f"{k} = {lua_value(x)}" for k, x in v.items()) + "}"


def write_stores_lua():
    """naripan_stores.lua: door leaves (objects with door_hinge, naripan_1994_styles.mart_door) grouped per shop."""
    stores = {}
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.get("door_hinge") is None:
            continue
        h, f, n = list(o["door_hinge"]), list(o["door_free"]), list(o["door_in"])
        r = (f[0] - h[0], f[1] - h[1])
        sign = 1 if (-r[1]) * n[0] + r[0] * n[1] > 0 else -1     # CCW about Blender +Z = about AC +Y (proper axis map)
        lot = o.name.rsplit("_DOOR", 1)[0]
        st = stores.setdefault(lot, {"name": lot, "voice": f"welcome_{o['door_store']}.wav", "till": [round(c, 3) for c in to_ac(list(o["door_till"]))],
                                     "inward": [round(n[0], 4), round(-n[1], 4)], "leaves": [], "_c": []})
        st["_c"] += [h, f]
        n_mat = len(o.data.materials)
        st["leaves"].append({"name": o.name, "hinge": [round(c, 3) for c in to_ac(h)], "sign": sign,
                             "meshes": [o.name] + [f"{o.name}_SUB{k}" for k in range(max(n_mat, 6))]})
    for st in stores.values():
        c = st.pop("_c")
        st["centre"] = [round(v, 3) for v in to_ac([sum(p[i] for p in c) / len(c) for i in range(3)])]
        st["centre"][1] += 1.0                                  # doorway centre at chest height
    data = {"track_id": TRACK_ID, "stores": list(stores.values()), "chime_volume": 0.6, "voice_volume": 0.9}
    tpl = open(os.path.join(ROOT, "scripts", "lua", "naripan_stores.lua"), encoding="utf-8").read()
    assert "__DATA__" in tpl
    open(os.path.join(TRACK_DIR, "extension", "lua", "naripan_stores.lua"), "w", encoding="utf-8", newline="\n").write(
        tpl.replace("__DATA__", lua_value(data)))
    log(f"naripan_stores.lua: {len(stores)} shop(s), {sum(len(s['leaves']) for s in stores.values())} door leaves")


def write_track_folder(path_xy, rail_y, s_cross, vehicles, gates, lamps, headlight_mesh, trees, bells, street_lights, flood_lights):
    for sub in ("data", "ui", os.path.join("extension", "lua")):
        os.makedirs(os.path.join(TRACK_DIR, sub), exist_ok=True)
    aa = json.load(open(os.path.join(ROOT, CFG["surfaces_from"]), encoding="utf-8"))
    lines = []
    for i, s in enumerate(aa["surfaces"]):
        lines += [f"[SURFACE_{i}]", f"KEY={s['KEY']}", f"FRICTION={s['FRICTION']}", "DAMPING=0", f"WAV={s['WAV']}",
                  f"WAV_PITCH={s['WAV_PITCH']}", "FF_EFFECT=NULL", f"DIRT_ADDITIVE={s['DIRT_ADDITIVE']}",
                  "BLACK_FLAG_TIME=0", f"IS_VALID_TRACK={s['IS_VALID_TRACK']}", f"SIN_HEIGHT={s['SIN_HEIGHT']}",
                  f"SIN_LENGTH={s['SIN_LENGTH']}", "IS_PITLANE=0", f"VIBRATION_GAIN={s['VIBRATION_GAIN']}",
                  f"VIBRATION_LENGTH={s['VIBRATION_LENGTH']}", ""]
    open(os.path.join(TRACK_DIR, "data", "surfaces.ini"), "w", newline="\r\n").write("\n".join(lines))

    ui = CFG["ui"]
    json.dump({"name": ui["name"], "description": ui["description"], "tags": ui["tags"], "country": ui["country"],
               "city": ui["city"], "length": "230m", "width": "6-14m", "pitboxes": str(len(CFG["spawn"]["pit"])),
               "run": ui["run"], "author": ui["author"], "version": ui["version"], "year": ui["year"],
               "geotags": ["6° 54′ 54″ S", "107° 36′ 32″ E"]},
              open(os.path.join(TRACK_DIR, "ui", "ui_track.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    prev = os.path.join(ROOT, "output", "braga_crossing", "previews", "CAMERA_05_BRAGA_ESTABLISHING.png")
    if os.path.isfile(prev):
        shutil.copyfile(prev, os.path.join(TRACK_DIR, "ui", "preview.png"))

    # map / outline: road surface (1ROAD) drawn top-down, 2 px per metre, AC x / z axes
    import numpy as np
    road = next(o for o in bpy.data.objects if o.name.startswith("1ROAD_"))
    pts = [to_ac(road.matrix_world @ v.co) for v in road.data.vertices]
    xs, zs = [p[0] for p in pts], [p[2] for p in pts]
    margin, scale = 10, 2.0
    x0, zmin = min(xs) - margin, min(zs) - margin
    W, H = int((max(xs) - x0 + margin) * scale), int((max(zs) - zmin + margin) * scale)
    img = np.zeros((H, W, 4))
    me = road.data
    for poly in me.polygons:
        vs = [to_ac(road.matrix_world @ me.vertices[i].co) for i in poly.vertices]
        for a in range(1, len(vs) - 1):
            tri = (vs[0], vs[a], vs[a + 1])
            for i in range(9):
                for j in range(9 - i):
                    u, v = i / 8, j / 8
                    px = tri[0][0] + (tri[1][0] - tri[0][0]) * u + (tri[2][0] - tri[0][0]) * v
                    pz = tri[0][2] + (tri[1][2] - tri[0][2]) * u + (tri[2][2] - tri[0][2]) * v
                    cx, cz = int((px - x0) * scale), int((pz - zmin) * scale)
                    img[max(cz - 2, 0):cz + 3, max(cx - 2, 0):cx + 3] = (1, 1, 1, 1)
    write_png(os.path.join(TRACK_DIR, "map.png"), img)
    write_png(os.path.join(TRACK_DIR, "ui", "outline.png"), img)
    open(os.path.join(TRACK_DIR, "data", "map.ini"), "w", newline="\r\n").write(
        f"[PARAMETERS]\nWIDTH={W}\nHEIGHT={H}\nX_OFFSET={-x0:.3f}\nZ_OFFSET={-zmin:.3f}\nMARGIN={margin}\n"
        f"SCALE_FACTOR={1 / scale}\nDRAWING_SIZE=10\n")

    # Lua track script (data injected into the template)
    t = CFG["train"]
    path = [[round(x, 3), round(-y, 3)] for x, y in path_xy]      # AC x, z
    ps = [0.0]
    for a, b in zip(path, path[1:]):
        ps.append(ps[-1] + math.dist(a, b))
    # crossing plate joints along the track (plate = carriageway + kerb strips, crossed at ~83 deg)
    xangle = math.radians(t["crossing_angle_deg"])
    joint = (PARAMS["road"]["ROAD_WIDTH_AT_CROSSING"]["value"] / 2
             + PARAMS["rail"]["CROSSING_SURFACE_EXTRA_EACH_SIDE"]["value"]) / math.sin(xangle)
    sfx_dst = os.path.join(TRACK_DIR, "extension", "sfx")
    os.makedirs(sfx_dst, exist_ok=True)
    for sfx_src in (os.path.join(ROOT, "assets", "sfx_braga"), os.path.join(ROOT, "assets", "sfx_naripan")):
        for f in os.listdir(sfx_src):
            shutil.copyfile(os.path.join(sfx_src, f), os.path.join(sfx_dst, f))
    write_stores_lua()
    sched = []
    for e in CFG["schedule"]["entries"]:
        if e["enabled"]:
            hh, mm, ss = (int(x) for x in e["time"].split(":"))
            sched.append(hh * 3600 + mm * 60 + ss)
    data = {"path": path, "path_s": [round(s, 3) for s in ps], "s_cross": round(s_cross, 3), "rail_y": round(rail_y, 3),
            "vehicles": vehicles, "gates": gates, "lamps": lamps, "headlight_mesh": headlight_mesh,
            "speed_kmh": t["speed_kmh"], "corridor_s": t["corridor_s"], "warning_lead_s": t["warning_lead_s"],
            "barrier_close_start_s": t["barrier_close_start_s"], "barrier_move_s": t["barrier_move_s"],
            "clear_margin_m": t["clear_margin_m"], "reopen_delay_s": t["reopen_delay_s"], "lamp_period_s": t["lamp_period_s"],
            "lamp_emissive": t["lamp_emissive"], "headlight_emissive": t["headlight_emissive"],
            "trigger_lead_s": t["trigger_lead_s"], "schedule": sched, "look_sign": 1, "gate_angle_sign": 1,
            "track_id": TRACK_ID, "bell_positions": bells, "horn_tau": t["horn_tau_s"],
            "joints_s": [round(-joint, 3), round(joint, 3)],
            "bell_len_s": round(__import__("wave").open(os.path.join(ROOT, "assets", "sfx_braga", "crossing_bell.wav")).getnframes() / 44100.0, 3),
            "bell_volume": t["volumes"]["bell"], "engine_volume": t["volumes"]["engine"],
            "rumble_volume": t["volumes"]["rumble"], "clack_volume": t["volumes"]["clack"], "horn_volume": t["volumes"]["horn"]}
    tpl = open(os.path.join(ROOT, "scripts", "lua", "braga_crossing.lua"), encoding="utf-8").read()
    assert "__DATA__" in tpl
    open(os.path.join(TRACK_DIR, "extension", "lua", "braga_crossing.lua"), "w", encoding="utf-8", newline="\n").write(
        tpl.replace("__DATA__", lua_value(data)))

    import zlib
    ct = aa["csp_trees"]
    heights = {t["id"]: t["height"] for t in PARAMS["vegetation"]["TREES"]["value"]}
    tdir = os.path.join(TRACK_DIR, "extension", "trees")
    os.makedirs(tdir, exist_ok=True)
    out, used = ["configure: size variance = 0.900000,1.100000", "configure: width variance = 0.900000,1.150000",
                 "configure: angle variance = 0.000000,360.000000", "configure: brightness variance = 0.700000,1.000000",
                 ""], set()
    for t in trees:
        x, y, z = t["xyz"]
        models = ct["models"].get(t["preset"]) or ct["models"]["shade_round"]
        model = models[zlib.crc32(t["id"].encode()) % len(models)]
        used.add(model)
        size = max(ct["size_range"][0], min(ct["size_range"][1], (heights.get(t["id"]) or t.get("height") or 12.0) / ct["model_height_m"]))
        out.append(f"tree:{model}; {x:.3f},{z:.3f},{-y:.3f};size={size:.3f};angle={zlib.crc32((t['id'] + 'a').encode()) % 360}")
    open(os.path.join(tdir, "trees.txt"), "w", newline="\r\n").write("\n".join(out) + "\n")
    copied = 0
    for m in sorted(used):
        src = os.path.join(ct["models_dir"], m)
        if os.path.isfile(src):
            shutil.copyfile(src, os.path.join(tdir, m))
            copied += 1
    log(f"CSP trees: {len(trees)} listed, {copied} model file(s) copied from {ct['models_dir']} (local test only)")

    e = CFG["ext"]
    j = lambda k: ", ".join(e[k])
    ext = ["[ABOUT]", "AUTHOR = Bandung AC map project", "VERSION = 0.5", "",
           "[INCLUDE]", "INCLUDE = common/conditions.ini, common/materials_track.ini, common/materials_glass.ini", "",
           "[MISCELLANEOUS]", "USE_DISTANT_EMISSIVES_GLOW = 1", "USE_DISTANT_EMISSIVES_FOG_GLOW = 1", "",
           "[LIGHT_POLLUTION]", f"RELATIVE_POSITION = {e.get('light_pollution', {}).get('pos', '0, 0, -400')}",
           f"DENSITY = {e.get('light_pollution', {}).get('density', 3.0)}", f"RADIUS_KM = {e.get('light_pollution', {}).get('radius_km', 2)}",
           f"COLOR = {e.get('light_pollution', {}).get('color', '255, 214, 170, 2')}", "",
           "[VAO]", f"OPACITY = {e.get('vao', {}).get('opacity', 1.0)}", f"MULTIPLIER = {e.get('vao', {}).get('multiplier', 1.0)}", "",
           "[Material_Glass]", f"Materials = {', '.join(e.get('glass', ['MAT_glass_clear']))}", "MaskPass = 0", "ThicknessMult = 0",
           "Desaturate = 0", "FilmIOR = 7.5", "",
           "[BASIC]", "IGNORE_OTHER_CONFIGS = 1", "",
           "[LIGHTING]", f"LIT_MULT = {e['lit_mult']}", "CAR_LIGHTS_LIT_MULT = 1.0", "SPECULAR_MULT = 1.0", "",
           "[RAIN_FX]", f"PUDDLES_MATERIALS = {j('puddles')}", f"SOAKING_MATERIALS = {j('soaking')}",
           f"SMOOTH_MATERIALS = {j('smooth')}", f"LINES_MATERIALS = {j('lines')}", "",
           "[BOUNCED_LIGHT]", "SUPPORTED = 1", f"SURFACE_MATERIALS = {j('bounce')}", "",
           "[TREES]", "ACTIVE = 1", "LIST_1 = trees\\trees.txt", "",
           "[SCRIPT_...]", "SCRIPT = lua/braga_crossing.lua", "",
           "[SCRIPT_...]", "SCRIPT = lua/naripan_stores.lua", ""]
    for k, adj in enumerate(e["night_emissive"]):               # same blocks as ac_track_package.ext_config_text
        ext += [f"[MATERIAL_ADJUSTMENT_{k}]", "ACTIVE = 1", f"VISIBILITY_LEVEL = {adj.get('visibility', 8)}",
                f"MATERIALS = {', '.join(adj['materials'])}", "KEY_0 = ksEmissive", f"VALUE_0 = {adj['value']}",
                "VALUE_0_OFF = 0, 0, 0", "CONDITION = NIGHT_SMOOTH", ""]
    lc = e["lights"]["lamp"]
    sh = e["lights"].get("shadows", {"max": 0, "centers": [], "radius": 0})   # 2026-10-06: shadows near the hero spots
    def near(x, z):
        return min([math.hypot(x - cx, -z - cy) for cx, cy in sh["centers"]] + [1e9])
    all_l = [(x, y, z) for x, y, z in street_lights] + [p_ for p_, _ in flood_lights]
    shadowed = set(sorted(range(len(all_l)), key=lambda i: near(all_l[i][0], all_l[i][2]))[:sh["max"]])
    shadowed = {i for i in shadowed if near(all_l[i][0], all_l[i][2]) < sh["radius"]}
    log(f"CSP lights: {len(shadowed)} with SHADOWS = 1 (max {sh['max']}, within {sh['radius']} m of the hero spots)")
    for k, (x, y, z) in enumerate(street_lights):               # already AC coordinates (x, up, -north)
        ext += [f"[LIGHT_{k}]", f"POSITION = {x:.3f}, {y + lc.get('offset_z', 0.0):.3f}, {z:.3f}", f"COLOR = {lc['color']}",
                f"RANGE = {lc['range']}", "RANGE_GRADIENT_OFFSET = 0.2", "DIFFUSE_CONCENTRATION = 0.85",
                "SPECULAR_MULT = 1.0", "SPOT = 0", f"FADE_AT = {lc['fade_at']}", "FADE_SMOOTH = 80",
                f"SHADOWS = {1 if k in shadowed else 0}", "SHADOWS_EXP_FACTOR = 10", "CONDITION = NIGHT_SMOOTH", ""]
    fl = e["lights"].get("flood", {"color": "1, 0.93, 0.8, 4", "range": 9, "fade_at": 250})
    for k, ((x, y, z), cf_) in enumerate(flood_lights, len(street_lights)):
        cf_ = cf_ or fl
        ext += [f"[LIGHT_{k}]", f"POSITION = {x:.3f}, {y:.3f}, {z:.3f}", f"COLOR = {cf_['color']}", f"RANGE = {cf_['range']}",
                "RANGE_GRADIENT_OFFSET = 0.2", "DIFFUSE_CONCENTRATION = 0.85", f"SPECULAR_MULT = {cf_.get('spec', 1.0)}",
                f"SPOT = {cf_.get('spot', 0)}"] + ([f"SPOT_SHARPNESS = {cf_.get('sharp', 0.25)}", f"DIRECTION = {cf_.get('dir', '0, -1, 0')}"] if cf_.get("spot") else []) + [
                f"FADE_AT = {cf_['fade_at']}", "FADE_SMOOTH = 60", f"SHADOWS = {1 if k in shadowed else 0}",
                "CONDITION = NIGHT_SMOOTH", ""]
    open(os.path.join(TRACK_DIR, "extension", "ext_config.ini"), "w", newline="\r\n").write("\n".join(ext))
    open(os.path.join(TRACK_DIR, "README_R5.txt"), "w", encoding="utf-8").write(
        "bandung_braga_crossing (R5)\n\n"
        "1. ksEditor: open output/ac_export_braga/bandung_braga_crossing.fbx (the .fbx.ini persistence loads with it).\n"
        "2. Save Project As KN5 -> bandung_braga_crossing.kn5 into this folder.\n"
        "3. CSP required for the train / crossing (extension/lua/braga_crossing.lua). Ctrl+B = call a test train.\n"
        "   Test schedule (fictional, CINEMATIC_TEST_SCHEDULE): " + ", ".join(x["time"] for x in CFG["schedule"]["entries"]) + "\n"
        "   Set the session time a minute before one of these, time multiplier 1x.\n")
    log(f"track folder {TRACK_DIR}")

    game = os.path.join(CFG["game_tracks_dir"], TRACK_ID)
    if os.path.isdir(os.path.dirname(game)):
        for dirpath, _, files in os.walk(TRACK_DIR):
            rel = os.path.relpath(dirpath, TRACK_DIR)
            os.makedirs(os.path.join(game, rel), exist_ok=True)
            for f in files:
                shutil.copyfile(os.path.join(dirpath, f), os.path.join(game, rel, f))
        log(f"copied to {game} (KN5 not touched)")
    with open(os.path.join(OUT, "export_log.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LOG) + "\n")


main()
