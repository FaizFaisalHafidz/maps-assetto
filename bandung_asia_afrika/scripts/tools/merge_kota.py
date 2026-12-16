"""
merge_kota.py: one map for Asia Afrika + Braga (user 2026-10-16: 'satukan jalan Braga dan Asia Afrika, satu folder /
satu FBX, jalan dan trotoar tersambung sempurna'; Naripan closed with water barriers; 1994 track stays separate).

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/merge_kota.py [-- --dry]

Opens the Asia Afrika build (output/phase5_test.blend), appends every object of the Braga Culture build
(output/braga_crossing/bandung_braga_crossing_R4.blend) into the same collections, then:
  1. tags every object  kota_src = "aa" | "braga"  (the exporter runs each side's preparation on its own objects)
  2. drops duplicates: AA buildings / lamps / trees / props standing inside Braga building footprints or within
     1.5 m of a Braga lamp / tree (Braga lots were modelled from Street View and replace the OSM boxes)
  3. merges duplicate materials (MAT_x.001 -> MAT_x)
  4. seam: Jl. Braga south (AA way 4569034, y 142..202) meets the Braga ROAD_NETWORK at y ~200. The AA road /
     sidewalks / kerbs / markings are cut back to y < SEAM_Y and the Braga carriageway + sidewalk vertices within
     STITCH_M of the seam are snapped (x, y, z) onto the AA cut edge, so asphalt, kerb and walk run through without a
     step or a gap. The AA terrain is trimmed under the Braga ground.
Writes output/kota/bandung_kota.blend (and a seam report). Never touches the two source blends.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AA_BLEND = os.path.join(ROOT, "output", "phase5_test.blend")
BR_BLEND = os.path.join(ROOT, "output", "braga_crossing", "bandung_braga_crossing_R4.blend")
OUT = os.path.join(ROOT, "output", "kota", "bandung_kota.blend")
DRY = "--dry" in sys.argv
SEAM_Y = 199.0                       # Braga S: AA geometry kept below, Braga above
STITCH_M = 2.5
REPORT = {"dropped": [], "seam": {}}


def bbox(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (min(v.x for v in bb), max(v.x for v in bb), min(v.y for v in bb), max(v.y for v in bb),
            min(v.z for v in bb), max(v.z for v in bb))


def main():
    bpy.ops.wm.open_mainfile(filepath=AA_BLEND)
    for o in bpy.data.objects:
        o["kota_src"] = "aa"
    aa_names = {o.name for o in bpy.data.objects}
    # ---- append Braga (objects keep their collections: create / reuse by name) --------------------------------
    with bpy.data.libraries.load(BR_BLEND, link=False) as (src, dst):
        dst.objects = list(src.objects)
        dst.collections = list(src.collections)
    root = bpy.context.scene.collection
    br_objs = [o for o in dst.objects if o is not None]
    for c in dst.collections:
        if c is None:
            continue
        base = c.name.split(".")[0]
        tgt = bpy.data.collections.get(base) if base != c.name else None
        if tgt is None:
            if c.name not in [ch.name for ch in root.children_recursive]:
                root.children.link(c)
            continue
        for o in list(c.objects):                                   # same-named collection: move objects across
            if o.name not in tgt.objects:
                tgt.objects.link(o)
            c.objects.unlink(o)
    for o in br_objs:
        o["kota_src"] = "braga"
        if not o.users_collection:
            root.objects.link(o)
    print("MERGE aa", len(aa_names), "braga", len(br_objs))
    # ---- duplicate materials ------------------------------------------------------------------------------------
    n_mat = 0
    for m in list(bpy.data.materials):
        if "." in m.name and m.name.rsplit(".", 1)[1].isdigit():
            base = bpy.data.materials.get(m.name.rsplit(".", 1)[0])
            if base:
                m.user_remap(base)
                bpy.data.materials.remove(m)
                n_mat += 1
    print("MERGE materials deduped", n_mat)
    # ---- duplicates: AA things inside Braga building footprints / near Braga lamps & trees ----------------------
    br_fp = []
    for o in br_objs:                                                # single buildings only (merged batches span the map)
        if o.type == "MESH" and o.users_collection and o.users_collection[0].name.startswith(("BUILDINGS", "LANDMARKS"))                 and not o.name.endswith("_GRIME"):
            b_ = bbox(o)
            if b_[1] - b_[0] < 60 and b_[3] - b_[2] < 60:
                br_fp.append((b_[0] + 0.5, b_[1] - 0.5, b_[2] + 0.5, b_[3] - 0.5))
    print("MERGE braga footprints", len(br_fp))
    br_pts = [(o.matrix_world.translation.x, o.matrix_world.translation.y) for o in br_objs
              if o.name.startswith(("STREET_LAMP", "TREE_"))]
    drop = []
    for o in bpy.data.objects:
        if o.get("kota_src") != "aa" or o.type not in ("MESH", "EMPTY"):
            continue
        cname = o.users_collection[0].name if o.users_collection else ""
        if not cname.startswith(("BUILDINGS", "LANDMARKS", "PROPS", "STREET_LIGHTS", "VEGETATION", "SIGNAGE")):
            continue
        x0, x1, y0, y1, *_ = bbox(o) if o.type == "MESH" else (o.location.x,) * 2 + (o.location.y,) * 2 + (0, 0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if (x1 - x0) > 120 or (y1 - y0) > 120:                       # merged far-LOD / batch objects: never drop whole
            continue
        small = cname.startswith(("STREET_LIGHTS", "VEGETATION", "PROPS"))   # on the walk: only real clashes
        fp_ = br_fp if not small else [(a + 2.0, b - 2.0, c + 2.0, d - 2.0) for a, b, c, d in br_fp]
        if any(a <= cx <= b and c <= cy <= d for a, b, c, d in fp_) or \
                (small and any(math.hypot(cx - px, cy - py) < 1.5 for px, py in br_pts)):
            drop.append(o)
    for o in drop:
        REPORT["dropped"].append(o.name)
        bpy.data.objects.remove(o, do_unlink=True)
    print("MERGE aa duplicates dropped", len(drop))
    # ---- seam on Braga south --------------------------------------------------------------------------------------
    seam_aa = [o for o in bpy.data.objects if o.get("kota_src") == "aa" and o.type == "MESH" and
               "OSM_4569034" in o.name and o.name.startswith(("ROAD_", "SIDEWALK_", "CURB_", "DECAL_", "MARKING_"))]
    cut = 0
    for o in seam_aa:                                               # cut AA Braga S geometry back to y < SEAM_Y
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        mw = o.matrix_world
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=mw.inverted() @ Vector((0, SEAM_Y, 0)),
                                     plane_no=(mw.inverted().to_3x3() @ Vector((0, 1, 0))).normalized(), clear_outer=True)
        bm.to_mesh(me)
        bm.free()
        cut += 1
    REPORT["seam"]["aa_cut"] = [o.name for o in seam_aa]
    # AA cut-edge points (x, y, z) per surface class, for snapping the Braga side
    edge = {"road": [], "walk": []}
    for o in seam_aa:
        cls = "road" if o.name.startswith(("ROAD_", "DECAL_", "MARKING_")) else "walk"
        mw = o.matrix_world
        for v in o.data.vertices:
            w = mw @ v.co
            if abs(w.y - SEAM_Y) < 0.05:
                edge[cls].append(w.copy())
    REPORT["seam"]["edge_pts"] = {k: len(v) for k, v in edge.items()}
    snapped = 0
    for name, cls in (("ROAD_NETWORK", "road"), ("ROAD_NETWORK_MARKINGS", "road"), ("SIDEWALK_JUNCTION_NET", "walk"),
                      ("SIDEWALK_BRAGA_ROW_FILL", "walk"), ("COLLISION_ROAD", "road"), ("COLLISION_SIDEWALK", "walk")):
        o = bpy.data.objects.get(name)
        if o is None or not edge[cls]:
            continue
        mw, mi = o.matrix_world, o.matrix_world.inverted()
        bm = bmesh.new()
        bm.from_mesh(o.data)
        # drop Braga faces south of the seam (they overlap the AA road)
        kill = [f for f in bm.faces if all((mw @ v.co).y < SEAM_Y - 0.05 for v in f.verts) and
                all(85 < (mw @ v.co).x < 112 for v in f.verts)]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        for v in bm.verts:
            w = mw @ v.co
            if 80 < w.x < 115 and SEAM_Y - 0.5 < w.y < SEAM_Y + STITCH_M:
                near = min(edge[cls], key=lambda p: (p.x - w.x) ** 2 + (p.y - SEAM_Y) ** 2)
                t = (w.y - SEAM_Y) / STITCH_M                        # 0 at the seam -> 1 at the stitch end
                t = max(0.0, min(1.0, t))
                if w.y < SEAM_Y + 0.3:                               # seam row: exactly onto the AA edge
                    w = Vector((w.x, SEAM_Y, near.z))
                else:                                                # ramp the height over STITCH_M
                    w = Vector((w.x, w.y, near.z * (1 - t) + w.z * t))
                v.co = mi @ w
                snapped += 1
        bm.to_mesh(o.data)
        bm.free()
    REPORT["seam"]["braga_verts_snapped"] = snapped
    # AA terrain under the Braga ground: drop AA terrain faces fully inside the Braga GROUND_TERRAIN footprint
    g = bpy.data.objects.get("GROUND_TERRAIN")
    t = bpy.data.objects.get("TERRAIN_main")
    if g and t:
        gb = bbox(g)
        bvh = BVHTree.FromPolygons([g.matrix_world @ v.co for v in g.data.vertices], [tuple(p.vertices) for p in g.data.polygons])
        bm = bmesh.new()
        bm.from_mesh(t.data)
        mw = t.matrix_world
        kill = []
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            if gb[0] < c.x < gb[1] and gb[2] < c.y < gb[3]:
                hit = bvh.ray_cast(Vector((c.x, c.y, 500.0)), Vector((0, 0, -1)))
                if hit[0] is not None:
                    kill.append(f)
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(t.data)
        bm.free()
        REPORT["seam"]["aa_terrain_faces_removed"] = len(kill)
    print("MERGE seam", json.dumps(REPORT["seam"]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(REPORT, open(OUT.replace(".blend", "_merge_report.json"), "w"), indent=1)
    if not DRY:
        bpy.ops.wm.save_as_mainfile(filepath=OUT)
        print("MERGE saved", OUT)


main()
