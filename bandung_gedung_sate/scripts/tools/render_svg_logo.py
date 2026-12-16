"""
render_svg_logo.py: rasterise an SVG logo (user supplied) to a transparent PNG with Blender (SVG import + Workbench ortho).

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/render_svg_logo.py -- IN.svg OUT.png [px]
"""
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
src, out = args[0], args[1]
px = int(args[2]) if len(args) > 2 else 1024
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_curve.svg(filepath=src)
objs = [o for o in bpy.data.objects if o.type == "CURVE"]
xs, ys = [], []
for o in objs:
    for c in o.bound_box:
        v = o.matrix_world @ __import__("mathutils").Vector(c)
        xs.append(v.x)
        ys.append(v.y)
sc = bpy.context.scene
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
w, h = max(xs) - min(xs), max(ys) - min(ys)
cam.ortho_scale = max(w, h) * 1.02
co = bpy.data.objects.new("c", cam)
sc.collection.objects.link(co)
co.location = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 10)
sc.camera = co
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "MATERIAL"
sc.render.film_transparent = True
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = int(px * (w / max(w, h)))
sc.render.resolution_y = int(px * (h / max(w, h)))
for i, o in enumerate(objs):                                      # SVG paint order: later paths on top
    o.location.z += i * 0.0005
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("SVG rendered", out, sc.render.resolution_x, sc.render.resolution_y)
