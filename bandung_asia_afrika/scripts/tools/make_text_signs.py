"""
make_text_signs.py: flat lettered sign textures rendered with Blender text (for shop signs without a usable photo).

Config: data/materials/text_signs.json  {name: {lines: [[text, size_frac, rgb]], bg_rgb, size: [w, h], roughness}}
Writes assets/textures/<name>_albedo / _normal (flat) / _roughness PNGs (same set as make_photo_textures).

    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/make_text_signs.py [-- name ...]
"""
import json
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from texture_generator import write_png  # noqa: E402

TEX = os.path.join(ROOT, "assets", "textures")


def flat_mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*[(c / 255.0) ** 2.2 for c in rgb], 1.0)
    return m


def render_sign(cfg, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    w, h = cfg["size"]
    aspect = w / h
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    bg = bpy.context.object
    bg.scale = (aspect, 1.0, 1.0)
    bg.data.materials.append(flat_mat("bg", cfg["bg_rgb"]))
    if cfg.get("transparent"):                                    # lettering only (alpha clip), e.g. train livery decals
        bg.hide_render = True
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = "RGBA"
    for (bx_, by_, bw_, bh_, rgb_) in cfg.get("bars", []):        # solid bars (logo arrows, stripes), centre-relative
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(bx_ * aspect, by_, 0.005))
        o_ = bpy.context.object
        o_.scale = (bw_ * aspect, bh_, 1.0)
        o_.data.materials.append(flat_mat(f"bar{len(sc.objects)}", rgb_))
    lines = cfg["lines"]
    y = 0.5 - 0.5 * (1.0 - sum(s for _, s, _ in lines)) / 1.0
    for k, (text, size, rgb) in enumerate(lines):
        cu = bpy.data.curves.new(f"t{k}", "FONT")
        cu.body = text
        cu.align_x, cu.align_y = "CENTER", "CENTER"
        cu.size = size * 0.8
        if cfg.get("font") and os.path.isfile(cfg["font"]):          # optional real typeface (2026-10-06)
            cu.font = bpy.data.fonts.load(cfg["font"], check_existing=True)
        o = bpy.data.objects.new(f"t{k}", cu)
        sc.collection.objects.link(o)
        y -= size / 2
        o.location = (0.0, y, 0.01)
        y -= size / 2
        o.data.materials.append(flat_mat(f"m{k}", rgb))
        bpy.context.view_layer.update()
        dims = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).dimensions   # text size only exists after evaluation
        if dims.x > aspect * 0.92:                          # fit long text into the width
            f = aspect * 0.92 / dims.x
            o.scale = (f, f, 1.0)
    cam_d = bpy.data.cameras.new("c")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = max(aspect, 1.0)                     # ortho scale spans the larger image side
    cam = bpy.data.objects.new("c", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0.0, 0.0, 5.0)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)


def main():
    cfg = json.load(open(os.path.join(ROOT, "data", "materials", "text_signs.json"), encoding="utf-8"))["signs"]
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name, c in cfg.items():
        if only and name not in only:
            continue
        out = os.path.join(TEX, f"{name}_albedo.png")
        render_sign(c, out)
        write_png(os.path.join(TEX, f"{name}_normal.png"), np.ones((8, 8, 3)) * np.array([0.5, 0.5, 1.0]))
        write_png(os.path.join(TEX, f"{name}_roughness.png"), np.full((8, 8), c.get("roughness", 0.5)))
        print("SIGN", name, out)


main()
