"""
preview_braga_building.py: build ONE braga_row.json lot on its own (local frame, street = +Y) and render day + night
EEVEE shots, without building the whole map (user 2026-10-15: per-building realism pass, 'view siang dan malam').

    blender -b --python scripts/tools/preview_braga_building.py -- BUILDING_NAME [OUT_DIR]

Shots: front (straight across the street, eye height), 3/4 from both sides, close-up of the ground floor;
each in day (sun + sky) and night (dark sky, emissive lamps, CSP point / spot lights as Blender lights).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import braga_row_buildings as brb  # noqa: E402
from blender_mesh import create_shared_mesh  # noqa: E402
from braga_geo import add  # noqa: E402
from material_generator import build_material  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
NAME = args[0]
OUT = args[1] if len(args) > 1 else os.path.join(ROOT, "output", "preview_buildings", NAME.lower())
os.makedirs(OUT, exist_ok=True)
CAT = json.load(open(os.path.join(ROOT, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
TEX = os.path.join(ROOT, "assets", "textures")
bd = next(b for b in json.load(open(os.path.join(ROOT, "data", "braga_crossing", "braga_row.json"), encoding="utf-8"))["buildings"]
          if b["name"] == NAME)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def txt3d(txt, size, depth, font):
    """Same as build_braga_crossing.txt3d (that module builds the map on import)."""
    cu_ = bpy.data.curves.new("T", "FONT")
    cu_.body, cu_.size, cu_.extrude = txt, size, depth / 2
    if font and os.path.isfile(font):
        cu_.font = bpy.data.fonts.load(font, check_existing=True)
    ob_ = bpy.data.objects.new("T", cu_)
    sc.collection.objects.link(ob_)
    me_ = ob_.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    tv_, tf_ = [tuple(v.co) for v in me_.vertices], [tuple(p.vertices) for p in me_.polygons]
    ob_.to_mesh_clear()
    bpy.data.objects.remove(ob_)
    if tv_:
        mx_ = (min(v[0] for v in tv_) + max(v[0] for v in tv_)) / 2
        tv_ = [(v[0] - mx_, v[1], v[2]) for v in tv_]
    return tv_, tf_


F = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name=NAME, lit_pct=bd.get("lit_pct", 25))
F.uplights_on = bool(bd.get("uplights"))
top_h = getattr(brb, bd["style"])(F, bd) or bd.get("height", 8.0)
if bd.get("photo") and not getattr(F, "photo_done", False):             # same post-pass as build_braga_crossing.py
    brb.photo_skin(F, bd)
    top_h = max(top_h, bd["height"])
for (txt_, q, nf_, sz_, dp_, mt_, fo_) in F.letters:
    tv_, tf_ = txt3d(txt_, sz_, dp_, fo_)
    rx_, ry_ = -nf_[1], nf_[0]
    add(F.g, [(q[0] + rx_ * v[0] + nf_[0] * (v[2] + dp_ / 2), q[1] + ry_ * v[0] + nf_[1] * (v[2] + dp_ / 2), q[2] + v[1])
              for v in tv_], tf_, F.S(mt_))
MAT = {n: build_material(n, CAT[n], TEX) for n in F.slots}
me = create_shared_mesh(NAME, F.g, [MAT[n] for n in F.slots])
keep = {i for i, n in enumerate(F.slots) if CAT[n].get("generator") == "photo"}
uv = me.uv_layers[0].data
for p in me.polygons:                                                  # metre box UVs, photo decals keep 0..1
    if p.material_index in keep:
        continue
    nx, ny, nz = (abs(c) for c in p.normal)
    for li in p.loop_indices:
        co = me.vertices[me.loops[li].vertex_index].co
        uv[li].uv = (co.x, co.y) if nz >= nx and nz >= ny else ((co.y, co.z) if nx >= ny else (co.x, co.z))
sc.collection.objects.link(bpy.data.objects.new(NAME, me))
print("BUILDING", NAME, "tris", sum(len(f) - 2 for f in F.g["faces"]), "slots", len(F.slots), "top", round(top_h, 2))

L = bd["length"]
ground = bpy.data.meshes.new("G")                                     # sidewalk (0..5) + road (5..17) strips
ground.from_pydata([(-30, -40, -0.02), (L + 30, -40, -0.02), (L + 30, 5, -0.02), (-30, 5, -0.02),
                    (-30, 5, -0.17), (L + 30, 5, -0.17), (L + 30, 30, -0.17), (-30, 30, -0.17)], [],
                   [(0, 1, 2, 3), (4, 5, 6, 7)])
ground.uv_layers.new(name="UVMap")
go = bpy.data.objects.new("G", ground)
sc.collection.objects.link(go)
for i, n in enumerate(("sidewalk_braga_striped", "asphalt")):
    if n in CAT:
        go.data.materials.append(build_material(n, CAT[n], TEX))
go.data.polygons[1].material_index = min(1, len(go.data.materials) - 1)
for p in go.data.polygons:
    for li in p.loop_indices:
        co = go.data.vertices[go.data.loops[li].vertex_index].co
        go.data.uv_layers[0].data[li].uv = (co.x, co.y)

sc.render.engine = "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
sc.view_settings.exposure = -0.4
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bgn = w.node_tree.nodes["Background"]
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs["Color"], bgn.inputs["Color"])
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN"))
sun.rotation_euler = (math.radians(55), 0, math.radians(200))
sc.collection.objects.link(sun)
night_lights = []
for q in F.int_lights:
    ld = bpy.data.lights.new("P", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = 40.0, (1.0, 0.72, 0.42), 0.15
    o = bpy.data.objects.new("P", ld)
    o.location = q
    sc.collection.objects.link(o)
    night_lights.append(o)
for q in F.lights:
    ld = bpy.data.lights.new("S", "SPOT")
    ld.energy, ld.color, ld.spot_size, ld.spot_blend = 70.0, (1.0, 0.85, 0.65), math.radians(95), 0.8
    o = bpy.data.objects.new("S", ld)
    o.location = q
    o.rotation_euler = (math.radians(-160), 0.0, 0.0)          # -Z aimed up and in at the facade
    sc.collection.objects.link(o)
    night_lights.append(o)
for k in range(int(L // 14) + 2):                                       # Braga heritage street lamps (night)
    ld = bpy.data.lights.new("L", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = 180.0, (1.0, 0.78, 0.5), 0.3
    o = bpy.data.objects.new("L", ld)
    o.location = (k * 14.0 - 4.0, 3.6, 4.0)
    sc.collection.objects.link(o)
    night_lights.append(o)
emissive = {}
NIGHT = {}                                                             # the game's CSP night emissives (ac_track_braga.json)
for adj in json.load(open(os.path.join(ROOT, "data", "braga_crossing", "ac_track_braga.json"), encoding="utf-8"))["ext"]["night_emissive"]:
    r_, g_, b_, k_ = [float(v) for v in adj["value"].split(",")]
    for mn in adj["materials"]:
        NIGHT[mn[4:]] = ((r_ / 255, g_ / 255, b_ / 255), k_)
for n, m in MAT.items():                                               # remember base emission to boost at night
    b = next((nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
    if b and n in NIGHT:
        col, k_ = NIGHT[n]
        tex = next((nd for nd in m.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.outputs["Color"].links
                    and nd.outputs["Color"].links[0].to_socket.name == "Base Color"), None)
        if tex:                                                        # ksEmissive x diffuse, like CSP
            m.node_tree.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        else:
            b.inputs["Emission Color"].default_value = (*col, 1.0)
        emissive[n] = (b, k_ * 6.0)
    elif b and CAT[n].get("emission_strength"):
        emissive[n] = (b, CAT[n]["emission_strength"])

cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
uc = (bd["entrance_u"][0] + bd["entrance_u"][1]) / 2 if "entrance_u" in bd else L / 2
H = top_h
shots = [("front", (uc, 17.0, 1.7), (uc, 0.0, H * 0.5), 24),
         ("3q_left", (uc + 14.0, 13.0, 1.7), (uc, 0.0, H * 0.45), 26),
         ("3q_right", (uc - 14.0, 13.0, 1.7), (uc, 0.0, H * 0.45), 26),
         ("ground", (uc - 3.0, 6.5, 1.6), (uc, 0.0, 2.6), 20)]
for mode in ("day", "night"):
    night = mode == "night"
    sun.hide_render = night
    sun.data.energy = 4.0
    sky.sun_elevation = math.radians(-8 if night else 50)
    bgn.inputs["Strength"].default_value = 0.07 if night else 0.35
    for o in night_lights:
        o.hide_render = not night
    for n, (b, e) in emissive.items():
        b.inputs["Emission Strength"].default_value = e * (8.0 if night else 0.2)
    for nm, loc, tgt, lens in shots:
        cam.location = Vector(loc)
        cam.data.lens = lens
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"{mode}_{nm}.png")
        bpy.ops.render.render(write_still=True)
