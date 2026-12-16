"""
render_braga_survey.py: render the CURRENT Braga Culture blend from the same Street View stations as sv_braga_survey.py
(same camera position / heading / fov), so model and photo can be compared side by side; also a top-down sidewalk
check strip (holes / gaps in the walk show as background colour).

    blender -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/render_braga_survey.py -- SURVEY_DIR
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

src = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
out = os.path.join(src, "model_now")
os.makedirs(out, exist_ok=True)
rows = json.load(open(os.path.join(src, "survey.json")))
HEAD = 346.0

for o in bpy.data.objects:                                   # real version: ERA lot hidden, render-only proxies off
    if o.name.startswith("VAR_ERA_"):
        o.hide_render = True
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "TEXTURE"
sc.display.shading.show_shadows = True
sc.display.shading.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 800, 500
sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes["Background"]
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.3
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN"))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(40), 0, math.radians(150))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM"))
sc.collection.objects.link(cam)
sc.camera = cam
dg = bpy.context.evaluated_depsgraph_get()


from mathutils.bvhtree import BVHTree  # noqa: E402
_co = bpy.data.objects.get("COLLISION_ROAD")             # excluded collection: no evaluated mesh, build a BVH from its data
ROAD_BVH = BVHTree.FromPolygons([_co.matrix_world @ v.co for v in _co.data.vertices],
                                [tuple(p.vertices) for p in _co.data.polygons]) if _co else None


ROW_BASES = []                                            # (centre x, centre y, min z) of every Braga row building
for _o in bpy.data.objects:
    if _o.name.startswith("BRAGA_ROW_") and _o.type == "MESH":
        _bb = [_o.matrix_world @ Vector(c) for c in _o.bound_box]
        ROW_BASES.append((sum(v.x for v in _bb) / 8, sum(v.y for v in _bb) / 8, min(v.z for v in _bb)))


def ground(x, y):
    """Lowest surface under (x, y): keep casting below each hit (lamp arms, trees, awnings sit above the road)."""
    z, best = 200.0, None
    for _ in range(12):
        hit, loc, *_ = sc.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not hit:
            break
        best, z = loc.z, loc.z - 0.01
    if best is None:                                          # south Braga road lives in the AA map: use the collision road
        loc, *_ = ROAD_BVH.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1))) if ROAD_BVH else (None,)
        if loc is not None:
            best = loc.z
    if best is None:                                          # last resort: sidewalk level of the nearest Braga row lots
        near = sorted((math.hypot(cx - x, cy - y), z0) for cx, cy, z0 in ROW_BASES)[:3]
        best = min(z0 for _, z0 in near) + 0.6 - 0.15 if near else 9.0   # lot base is gz - 0.6; road ~15 cm below walk
    return best


def aim(heading_deg, pitch_deg):
    h, p = math.radians(heading_deg), math.radians(pitch_deg)
    return Vector((math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), math.sin(p)))


for r in rows:
    x, y = r["x"], r["y"]
    z = ground(x, y) + 2.4                                   # Street View camera ~2.4 m above the road
    print("CAM", r["station"], round(z, 2))
    cam.location = (x, y, z)
    for side, yaw0 in (("E", HEAD + 90), ("W", HEAD - 90)):
        for view, dy, fov, pitch in (("front", 0, 75, -5), ("up", 0, 75, 28)):   # SV pitch +5 = down
            d = aim(yaw0 + dy, pitch)
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            cam.data.angle = math.radians(fov)
            sc.render.filepath = os.path.join(out, f"{r['station']}_{side}_{view}.png")
            bpy.ops.render.render(write_still=True)
# sidewalk check: straight down, 60 m strips along Braga
cam.data.type = "ORTHO"
cam.data.ortho_scale = 60.0
sc.render.resolution_x, sc.render.resolution_y = 1000, 1000
for k, (x, y) in enumerate([(95, 175), (85, 225), (72, 275), (60, 325), (45, 375), (33, 425), (20, 475), (5, 520)]):
    cam.location = (x, y, 120.0)
    cam.rotation_euler = (0.0, 0.0, math.radians(-HEAD))
    sc.render.filepath = os.path.join(out, f"top_{k}_y{y}.png")
    bpy.ops.render.render(write_still=True)
print("DONE", len(rows))
