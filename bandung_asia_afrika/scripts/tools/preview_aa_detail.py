"""
Preview a Braga-pipeline building inside the Asia Afrika scene (AA detail stages, 2026-10-08).

    blender -b output/phase5_test.blend --python scripts/tools/preview_aa_detail.py -- <braga_row name> <hide prefix> <out dir>
        [views json]

Hides the old AA landmark objects (name prefix), builds the building with build_braga_crossing.build_aa_corner, renders
day + night views (night: Blender point / spot lights at the CSP light positions) and saves <out dir>/<name>_preview.blend
for the user to inspect before any FBX export.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import build_braga_crossing as bbc  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
NAME, HIDE, OUT = args[0], args[1], os.path.abspath(args[2])
VIEWS = json.loads(args[3]) if len(args) > 3 else []
TAG = NAME if "," not in NAME else os.path.basename(OUT)          # several buildings: files named after the out dir
os.makedirs(OUT, exist_ok=True)
for o in bpy.data.objects:
    if o.name.startswith(HIDE):
        o.hide_render = True
        o.hide_viewport = True
bbc.make_collections()
rows = json.load(open(os.path.join(bbc.ROOT, "data", "braga_crossing", "braga_row.json"), encoding="utf-8"))["buildings"]
import braga_row_buildings as brb  # noqa: E402
import suni_frontages  # noqa: E402


class _All:                                                  # lights of every previewed building
    lights, int_lights = [], []


F = _All()
for nmk in NAME.split(","):                                  # several braga_row names, comma separated
    bd = next(b for b in rows if b["name"] == nmk)
    nm = "BRAGA_ROW_" + nmk
    if bd["style"] == "aa_corner":
        Fb, fp, top = bbc.build_aa_corner(bd, nm)
    else:                                                    # generic A / N lot (same as the build's else branch)
        Fb = brb.Fac(tuple(bd["A"]), tuple(bd["N"]), bd["gz"], name=nm, lit_pct=bd["lit_pct"])
        Fb.uplights_on = bool(bd.get("uplights"))
        (getattr(brb, bd["style"], None) or getattr(suni_frontages, bd["style"]))(Fb, bd)
        for (txt_, q_, nf_, sz_, dp_, mt_, fo_) in Fb.letters:     # 3D shop letters (same as the build)
            tv_, tf_ = bbc.txt3d(txt_, sz_, dp_, fo_)
            bbc.add(Fb.g, [(q_[0] - nf_[1] * v[0] + nf_[0] * (v[2] + dp_ / 2), q_[1] + nf_[0] * v[0] + nf_[1] * (v[2] + dp_ / 2),
                            q_[2] + v[1]) for v in tv_], tf_, Fb.S(mt_))
    bbc.place(nm, Fb.g, "BUILDINGS_HIGH", Fb.slots, uv="mixed")
    F.lights += Fb.lights
    F.int_lights += Fb.int_lights
    for k, (q, r) in enumerate(getattr(Fb, "shrubs", [])):   # shrubs: simple spheres in the preview
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=q, segments=8, ring_count=6)
        so = bpy.context.active_object
        so.name = f"{nm}_SHRUB_{k}"
        so.data.materials.append(bbc.mat("leaf_green"))
    for k, (q, preset, h) in enumerate(getattr(Fb, "trees", [])):
        bpy.ops.mesh.primitive_cone_add(radius1=h * 0.35, depth=h * 0.6, location=(q[0], q[1], q[2] + h * 0.6))
        to = bpy.context.active_object
        to.name = f"{nm}_TREE_{k}"
        to.data.materials.append(bbc.mat("leaf_green"))
night = bpy.data.collections.new("PREVIEW_NIGHT_LIGHTS")
bpy.context.scene.collection.children.link(night)
for k, q in enumerate(F.int_lights):
    L = bpy.data.lights.new(f"int_{k}", "POINT"); L.energy = 60; L.color = (1.0, 0.8, 0.55); L.shadow_soft_size = 0.3
    o = bpy.data.objects.new(f"int_{k}", L); o.location = q; night.objects.link(o)
for k, q in enumerate(F.lights):
    L = bpy.data.lights.new(f"up_{k}", "SPOT"); L.energy = 250; L.color = (1.0, 0.92, 0.8); L.spot_size = math.radians(80)
    o = bpy.data.objects.new(f"up_{k}", L); o.location = q; o.rotation_euler = (0, 0, 0)        # spot points -Z: flip up
    o.rotation_euler = (math.pi, 0, 0); night.objects.link(o)
print(f"PREVIEW {NAME}: {len(F.int_lights)} shop / lantern lights, {len(F.lights)} uplights")
n_aa = 0                                                     # AA lights: facade floodlights + street lamp globes
for o in list(bpy.data.objects):
    if o.get("bam_type") == "light_marker":
        L = bpy.data.lights.new(o.name + "_L", "SPOT"); L.energy = 300; L.color = (1.0, 0.84, 0.62)
        L.spot_size = math.radians(float(o.get("spot_deg", 100)))
        lo = bpy.data.objects.new(o.name + "_L", L); lo.location = o.matrix_world.translation
        lo.rotation_euler = (-Vector(tuple(o["direction"]))).to_track_quat("Z", "Y").to_euler()
        night.objects.link(lo); n_aa += 1
    elif o.name.startswith(("STREET_LAMP_ASIA_AFRIKA_", "STREET_LAMP_BRAGA_")) and o.type == "MESH":
        L = bpy.data.lights.new(o.name + "_L", "POINT"); L.energy = 400; L.color = (1.0, 0.86, 0.66)
        lo = bpy.data.objects.new(o.name + "_L", L); lo.location = o.matrix_world.translation + Vector((0, 0, 4.8))
        night.objects.link(lo); n_aa += 1
print(f"PREVIEW AA night lights: {n_aa}")

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
w = sc.world or bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
sun = bpy.data.objects.new("PREVIEW_SUN", bpy.data.lights.new("PREVIEW_SUN", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(45), 0, math.radians(160))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("PREVIEW_CAM", bpy.data.cameras.new("PREVIEW_CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
dg = bpy.context.evaluated_depsgraph_get()


def ground(x, y):
    h = sc.ray_cast(dg, Vector((x, y, 300)), Vector((0, 0, -1)))
    return h[1].z if h[0] else 3.0


for v in VIEWS:                                    # [name, [x, y], [tx, ty, tz_above_ground], lens]
    vname, (x, y), (tx, ty, tz), lens = v
    cam.location = (x, y, ground(x, y) + 1.7)
    cam.data.lens = lens
    d = Vector((tx, ty, cam.location.z - 1.7 + tz)) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    for mode in ("day", "night"):
        is_n = mode == "night"
        night.hide_render = not is_n
        sun.hide_render = is_n
        bg.inputs["Strength"].default_value = 0.02 if is_n else 0.45
        sc.render.filepath = os.path.join(OUT, f"{TAG}_{vname}_{mode}.png")
        bpy.ops.render.render(write_still=True)
        print("wrote", sc.render.filepath)
night.hide_render = False
sun.hide_render = False
bg.inputs["Strength"].default_value = 0.45
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{TAG}_preview.blend"))
print("saved", os.path.join(OUT, f"{TAG}_preview.blend"))
