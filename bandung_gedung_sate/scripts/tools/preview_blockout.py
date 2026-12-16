"""
preview_blockout.py: Eevee day renders of the blockout from road-level cameras + one top view.

    blender -b output/r3_blockout.blend --python scripts/tools/preview_blockout.py -- out_dir
Views: name, eye (x, y), target (x, y), eye height above ground, lens.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(out, exist_ok=True)
VIEWS = [
    ("01_start_cimandiri", (-210, 124), (-100, 128), 1.6, 28),
    ("02_gate_gedung_sate", (5, 140), (0, 20), 1.6, 24),
    ("03_front_gedung_sate_east", (-120, 124), (40, 128), 1.6, 30),
    ("04_gasibu_edge", (20, 124), (-30, 150), 1.6, 26),
    ("05_sentot_junction", (20, 134), (140, 140), 1.6, 30),
    ("06_museum_geologi", (230, 143), (300, 190), 1.6, 26),
    ("07_median_mid", (420, 152), (600, 152), 1.6, 30),
    ("08_rri_pusdai", (650, 156), (840, 158), 1.6, 30),
    ("09_finish_pusdai", (840, 150), (790, 240), 1.6, 26),
    ("10_bird_gedung_sate", (40, 230), (0, 0), 60.0, 24),
]
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
w = sc.world or bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.45
sun = bpy.data.objects.new("PREVIEW_SUN", bpy.data.lights.new("PREVIEW_SUN", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(40), 0, math.radians(200))
sc.collection.objects.link(sun)
for o in bpy.data.objects:                                       # hide debug helpers
    if o.name.startswith("DEBUG"):
        o.hide_render = True
cam = bpy.data.objects.new("PREVIEW_CAM", bpy.data.cameras.new("PREVIEW_CAM"))
cam.data.clip_end = 3000
sc.collection.objects.link(cam)
sc.camera = cam
dg = bpy.context.evaluated_depsgraph_get()


def ground(x, y):
    o, z = Vector((x, y, 500)), None
    for _ in range(8):                                           # lowest hit = ground under trees / roofs
        h = sc.ray_cast(dg, o, Vector((0, 0, -1)))
        if not h[0]:
            break
        z = h[1].z
        o = h[1] - Vector((0, 0, 0.02))
    return z if z is not None else 0.0


for name, (x, y), (tx, ty), hgt, lens in VIEWS:
    gz = ground(x, y)
    cam.location = (x, y, gz + hgt)
    cam.data.lens = lens
    d = Vector((tx, ty, ground(tx, ty) + (1.5 if hgt < 5 else 0))) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("wrote", name)
