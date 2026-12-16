"""
render_braga_tour.py: EEVEE day + night tour of Jl. Braga (Tiramisu -> Suniaraja) from the built Braga Culture blend.
Objects outside the Braga corridor are deleted first, so EEVEE only compiles the shaders it needs.

    blender -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/render_braga_tour.py -- OUT_DIR
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

out = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
os.makedirs(out, exist_ok=True)
X0, X1, Y0, Y1 = -70.0, 140.0, 140.0, 570.0
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.name.startswith("VAR_ERA_") or (o.users_collection and o.users_collection[0].name in ("COLLISION", "CINEMATIC_CAMERAS")):
        bpy.data.objects.remove(o)
        continue
    if o.type == "MESH":
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        cx, cy = sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8
        big = max(v.x for v in bb) - min(v.x for v in bb) > 150 or max(v.y for v in bb) - min(v.y for v in bb) > 150
        if not big and not (X0 < cx < X1 and Y0 < cy < Y1):
            bpy.data.objects.remove(o)
print("objects left", len(bpy.data.objects), "materials used", len({m for o in bpy.data.objects if o.type == "MESH" for m in o.data.materials}))

# CSP light data -> Blender lights for the night shots
night = []
for o in bpy.data.objects:
    if o.get("csp_lights"):
        for p in json.loads(o["csp_lights"]):
            if X0 < p[0] < X1 and Y0 < p[1] < Y1:
                night.append(("P", Vector(p), 35.0))
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.startswith("STREET_LAMP_BRAGA"):
        gl = [i for i, m in enumerate(o.data.materials) if m and m.name == "MAT_lamp_glass"]
        cs = [o.matrix_world @ p.center for p in o.data.polygons if p.material_index in gl]
        if cs:
            night.append(("L", sum(cs, Vector()) / len(cs), 150.0))
lights = []
for kind, p, e in night:
    ld = bpy.data.lights.new("N", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = e, (1.0, 0.72, 0.45), 0.2
    ob = bpy.data.objects.new("N", ld)
    ob.location = p
    sc.collection.objects.link(ob)
    lights.append(ob)
print("night lights", len(lights))

sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes["Background"]
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN"))
sun.rotation_euler = (math.radians(50), 0, math.radians(110))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
dg = bpy.context.evaluated_depsgraph_get()


def ground(x, y):
    z, best = 200.0, None
    for _ in range(14):
        hit, loc, *_ = sc.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not hit:
            break
        best, z = loc.z, loc.z - 0.01
    return best if best is not None else 6.0


A, B = Vector((96.0, 175.0)), Vector((6.0, 520.0))                   # Braga axis (Tiramisu -> Suniaraja)
ax = (B - A).normalized()
nr = Vector((ax.y, -ax.x))                                           # points east
shots = []
for k, t in enumerate((0.0, 0.17, 0.34, 0.51, 0.68, 0.85, 1.0)):
    p = A + (B - A) * t
    shots.append((f"{k:02d}_street", p, p + ax * 30, 2.2, 28))           # down the street, road centre
    for side, sg in (("E", 1), ("W", -1)):
        q = p - nr * sg * 4.0                                          # other kerb, looking across at the facades
        shots.append((f"{k:02d}_{side}", q, p + nr * sg * 8.0 + ax * 4.0, 1.7, 20))
for mode in ("day", "night"):
    nt = mode == "night"
    sun.hide_render = nt
    sun.data.energy = 4.0
    sky.sun_elevation = math.radians(-6 if nt else 48)
    bg.inputs["Strength"].default_value = 0.05 if nt else 0.35
    for o in lights:
        o.hide_render = not nt
    for name, p, tgt, eye, lens in shots:
        z = ground(p.x, p.y) + eye
        cam.location = Vector((p.x, p.y, z))
        cam.data.lens = lens
        cam.rotation_euler = (Vector((tgt.x, tgt.y, z + 0.6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out, f"{mode}_{name}.png")
        bpy.ops.render.render(write_still=True)
        print("SHOT", mode, name, flush=True)
