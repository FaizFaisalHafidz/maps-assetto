"""
make_banners.py: layered, print-quality banner / sign textures (user 2026-10-15: banners 'sedetail mungkin', not
Street View crops). Each banner is a stack of layers composited in numpy at full resolution:

    grad    {c0, c1, dir: "v"|"h"|"r"}                         background gradient (sRGB 0..255)
    rect    {box: [x0, y0, x1, y1] (0..1, y down), color, radius (px), alpha}
    circle  {c: [x, y], r (0..1 of height), color, ring (px, optional ring colour ring_color)}
    stripes {box, color, w (px), gap (px), angle (deg)}
    noise   {amount}                                           print grain / fabric weave
    text    {text, font, size (0..1 of height), color, x, y (anchor 0..1), align: l|c|r, outline (px), outline_color,
             shadow (px), shadow_color, tracking}
Text is rasterised with Blender (FONT curve -> orthographic Workbench render, white on black = coverage), so any TTF works.

Config: data/materials/banners.json {name: {size: [w, h], roughness, layers: [...]}}.
Writes assets/textures/<name>_albedo / _normal (flat) / _roughness PNGs like make_text_signs.py.

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/make_banners.py [-- name ...]
"""
import json
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from texture_generator import write_png  # noqa: E402

TEX = os.path.join(ROOT, "assets", "textures")
TMP = bpy.app.tempdir


def text_mask(L, W, H):
    """Coverage mask (H, W) of one text layer, rendered by Blender."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = L["text"]
    cu.align_x = {"l": "LEFT", "c": "CENTER", "r": "RIGHT"}[L.get("align", "c")]
    cu.align_y = "CENTER"
    cu.space_character = L.get("tracking", 1.0)
    if L.get("font") and os.path.isfile(L["font"]):
        cu.font = bpy.data.fonts.load(L["font"], check_existing=True)
    cu.size = L["size"] * H * 1.25 / H                                   # in units of the image height (= 1.0)
    if L.get("italic_shear"):
        cu.shear = L["italic_shear"]
    o = bpy.data.objects.new("t", cu)
    sc.collection.objects.link(o)
    m = bpy.data.materials.new("w")
    m.diffuse_color = (1, 1, 1, 1)
    o.data.materials.append(m)
    asp = W / H
    o.location = ((L.get("x", 0.5) - 0.5) * asp, (0.5 - L.get("y", 0.5)), 0.0)
    bpy.context.view_layer.update()
    dims = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).dimensions
    if L.get("max_w") and dims.x > L["max_w"] * asp:                      # fit width
        f = L["max_w"] * asp / dims.x
        o.scale = (f, f, 1)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(asp, 1.0)
    cam.location = (0, 0, 5)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x, sc.render.resolution_y = W, H
    f = os.path.join(TMP, "txt.png")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(f)
    a = np.array(im.pixels[:]).reshape(H, W, 4)[::-1, :, 3]
    bpy.data.images.remove(im)
    return a


def dilate(m, r):
    if r <= 0:
        return m
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out = np.maximum(out, np.roll(np.roll(m, dy, 0), dx, 1))
    return out


def over(img, rgb, a):
    a = np.clip(a, 0, 1)[..., None]
    img[:] = img * (1 - a) + np.array(rgb, float)[None, None, :] / 255.0 * a


def render_banner(spec):
    W, H = spec["size"]
    img = np.zeros((H, W, 3))
    yy, xx = np.mgrid[0:H, 0:W]
    fx, fy = xx / W, yy / H
    for L in spec["layers"]:
        t = L["type"]
        if t == "grad":
            k = {"v": fy, "h": fx, "r": np.clip(np.hypot(fx - 0.5, (fy - 0.5) * H / W) * 2, 0, 1)}[L.get("dir", "v")]
            c0, c1 = np.array(L["c0"]) / 255.0, np.array(L["c1"]) / 255.0
            img[:] = c0 * (1 - k[..., None]) + c1 * k[..., None]
        elif t == "rect":
            x0, y0, x1, y1 = L["box"]
            r = L.get("radius", 0)
            px0, py0, px1, py1 = x0 * W, y0 * H, x1 * W, y1 * H
            dx = np.maximum(np.maximum(px0 + r - xx, xx - (px1 - r)), 0)
            dy = np.maximum(np.maximum(py0 + r - yy, yy - (py1 - r)), 0)
            inside = (xx >= px0) & (xx <= px1) & (yy >= py0) & (yy <= py1) & (np.hypot(dx, dy) <= r + 0.5)
            over(img, L["color"], inside * L.get("alpha", 1.0))
        elif t == "circle":
            cx, cy = L["c"][0] * W, L["c"][1] * H
            d = np.hypot(xx - cx, yy - cy)
            R = L["r"] * H
            over(img, L["color"], np.clip(R - d + 0.5, 0, 1) * L.get("alpha", 1.0))
            if L.get("ring"):
                over(img, L.get("ring_color", [255, 255, 255]), np.clip(L["ring"] / 2 - np.abs(d - R) + 0.5, 0, 1))
        elif t == "stripes":
            x0, y0, x1, y1 = L.get("box", [0, 0, 1, 1])
            a = math.radians(L.get("angle", 45))
            pr = xx * math.cos(a) + yy * math.sin(a)
            m = ((pr % (L["w"] + L["gap"])) < L["w"]) & (fx >= x0) & (fx <= x1) & (fy >= y0) & (fy <= y1)
            over(img, L["color"], m * L.get("alpha", 1.0))
        elif t == "noise":
            rng = np.random.default_rng(L.get("seed", 1))
            img += (rng.random((H, W, 1)) - 0.5) * L.get("amount", 0.04)
        elif t == "text":
            m = text_mask(L, W, H)
            if L.get("shadow"):
                s = L["shadow"]
                over(img, L.get("shadow_color", [0, 0, 0]), np.roll(np.roll(dilate(m, L.get("outline", 0)), s, 0), s, 1) * 0.55)
            if L.get("outline"):
                over(img, L.get("outline_color", [255, 255, 255]), dilate(m, L["outline"]))
            over(img, L["color"], m)
    return np.clip(img, 0, 1)


def main():
    cfg = json.load(open(os.path.join(ROOT, "data", "materials", "banners.json"), encoding="utf-8"))
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name, spec in cfg.items():
        if name.startswith("_") or (only and name not in only):
            continue
        img = render_banner(spec)
        write_png(os.path.join(TEX, f"{name}_albedo.png"), img)
        write_png(os.path.join(TEX, f"{name}_normal.png"), np.ones((8, 8, 3)) * np.array([0.5, 0.5, 1.0]))
        write_png(os.path.join(TEX, f"{name}_roughness.png"), np.full((8, 8), spec.get("roughness", 0.5)))
        print("BANNER", name, img.shape[1], "x", img.shape[0], flush=True)


main()
