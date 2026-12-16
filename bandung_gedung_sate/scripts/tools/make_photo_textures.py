"""
make_photo_textures.py — Textures made from images the user supplied (data/references/photos/):
  * rectified crop of a photo (perspective quad -> rectangle), e.g. the PLN mural
  * resized raster logo (keeps alpha)
  * SVG logo rendered to PNG (Blender SVG import + orthographic render)
Config: data/materials/photo_textures.json. Writes <name>_albedo / _normal (flat) / _roughness PNGs
into assets/textures/ so material_generator can use them like procedural sets.

    blender --background --factory-startup --python scripts/tools/make_photo_textures.py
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


def load_rgba(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)[::-1]       # row 0 = top
    bpy.data.images.remove(img)
    return px


def bilinear(src, xs, ys):
    h, w = src.shape[:2]
    xs = np.clip(xs, 0, w - 1.001)
    ys = np.clip(ys, 0, h - 1.001)
    x0, y0 = xs.astype(int), ys.astype(int)
    fx, fy = (xs - x0)[..., None], (ys - y0)[..., None]
    return (src[y0, x0] * (1 - fx) * (1 - fy) + src[y0, x0 + 1] * fx * (1 - fy)
            + src[y0 + 1, x0] * (1 - fx) * fy + src[y0 + 1, x0 + 1] * fx * fy)


def homography(dst_pts, src_pts):
    """3x3 H mapping dst (unit square corners) -> src pixel corners."""
    A = []
    for (u, v), (x, y) in zip(dst_pts, src_pts):
        A.append([u, v, 1, 0, 0, 0, -u * x, -v * x, -x])
        A.append([0, 0, 0, u, v, 1, -u * y, -v * y, -y])
    _, _, vt = np.linalg.svd(np.array(A, dtype=float))
    return vt[-1].reshape(3, 3)


def rectify(src, corners, out_w, out_h):
    """corners: TL, TR, BR, BL in source pixels (x right, y down)."""
    H = homography([(0, 0), (1, 0), (1, 1), (0, 1)], corners)
    vv, uu = np.mgrid[0:out_h, 0:out_w]
    u, v = (uu + 0.5) / out_w, (vv + 0.5) / out_h
    den = H[2, 0] * u + H[2, 1] * v + H[2, 2]
    xs = (H[0, 0] * u + H[0, 1] * v + H[0, 2]) / den
    ys = (H[1, 0] * u + H[1, 1] * v + H[1, 2]) / den
    return bilinear(src, xs, ys)


def resize(src, out_w, out_h):
    h, w = src.shape[:2]
    vv, uu = np.mgrid[0:out_h, 0:out_w]
    return bilinear(src, (uu + 0.5) * w / out_w - 0.5, (vv + 0.5) * h / out_h - 0.5)


def inline_css(path):
    """Copy of an SVG with simple class rules (.st0{fill:#fff;}) turned into style attributes
    (Blender's SVG importer ignores <style> blocks)."""
    import re, tempfile
    txt = open(path, encoding="utf-8").read()
    rules = dict(re.findall(r"\.([\w-]+)\s*\{([^}]*)\}", txt))
    if not rules:
        return path
    txt = re.sub(r'class="([\w-]+)"', lambda m: f'style="{rules.get(m.group(1), "")}"', txt)
    out = os.path.join(tempfile.gettempdir(), "bam_" + os.path.basename(path))
    open(out, "w", encoding="utf-8").write(txt)
    return out


def render_svg(path, size, keep_aspect=False):
    """Import an SVG as curves and render it flat (material colours) with transparent background."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_curve.svg(filepath=inline_css(path))
    objs = [o for o in bpy.data.objects if o.type == "CURVE"]
    import re
    order = lambda o: int(re.search(r"\.(\d+)$", o.name).group(1)) if re.search(r"\.(\d+)$", o.name) else 0
    for k, o in enumerate(sorted(objs, key=order)):       # document order = paint order: later shapes on top
        o.location.z += k * 0.001
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ __import__("mathutils").Vector(c)
            xs.append(w.x); ys.append(w.y)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    cam_d = bpy.data.cameras.new("c"); cam_d.type = "ORTHO"; cam_d.ortho_scale = span * 1.02
    cam = bpy.data.objects.new("c", cam_d); bpy.context.scene.collection.objects.link(cam)
    cam.location = (cx, cy, 10.0)
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = size
    if keep_aspect:                                    # wide logos: no empty bands above / below
        w_, h_ = max(xs) - min(xs), max(ys) - min(ys)
        if w_ >= h_:
            sc.render.resolution_y = max(8, int(size * h_ / w_))
        else:
            sc.render.resolution_x = max(8, int(size * w_ / h_))
    out = os.path.join(bpy.app.tempdir, "svg_render.png")
    sc.render.filepath = out
    sc.render.image_settings.color_mode = "RGBA"
    bpy.ops.render.render(write_still=True)
    return load_rgba(out)


def save_set(name, rgba, roughness):
    h, w = rgba.shape[:2]
    write_png(os.path.join(TEX, f"{name}_albedo.png"), rgba if rgba.shape[2] == 4 else rgba[..., :3])
    write_png(os.path.join(TEX, f"{name}_normal.png"), np.ones((8, 8, 3)) * np.array([0.5, 0.5, 1.0]))
    write_png(os.path.join(TEX, f"{name}_roughness.png"), np.full((8, 8), roughness))
    print(f"PHOTO texture {name}: {w} x {h}")


def apply_mask(img, mask):
    """Alpha masks for cut-out signs: 'octagon' (STOP sign), 'key_logo' (keep dark or orange/red pixels,
    drop white wall / sky behind a logo)."""
    h, w = img.shape[:2]
    if mask == "octagon":
        yy, xx = np.mgrid[0:h, 0:w]
        u, v = (xx + 0.5) / w * 2 - 1, (yy + 0.5) / h * 2 - 1
        inside = (np.abs(u) <= 0.98) & (np.abs(v) <= 0.98) & (np.abs(u) + np.abs(v) <= 0.98 * 1.414)
        img[..., 3] = inside.astype(float)
    elif mask == "arch_top":                            # sign wall with a segmental arch on top
        yy, xx = np.mgrid[0:h, 0:w]
        u, v = (xx + 0.5) / w * 2 - 1, (yy + 0.5) / h
        img[..., 3] = (v >= 0.32 * (1 - np.sqrt(np.clip(1 - u * u, 0, 1)))).astype(float)
    elif mask == "key_white":                           # product photo on a white background
        img[..., 3] = (np.min(img[..., :3], axis=2) < 0.9).astype(float)
    elif mask == "key_logo":
        r, g, b = img[..., 0], img[..., 1], img[..., 2]
        dark = (np.maximum(np.maximum(r, g), b) < 0.55) & (b - r < 0.2)
        warm = (r - b > 0.25) & (r > g)
        img[..., 3] = (dark | warm).astype(float)
    return img


def main():
    cfg = json.load(open(os.path.join(ROOT, "data", "materials", "photo_textures.json"), encoding="utf-8"))
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name, t in cfg["textures"].items():
        if only and name not in only:
            continue
        src_path = os.path.join(ROOT, t["source"])
        if t["kind"] == "rectify":
            img = rectify(load_rgba(src_path), t["corners_px"], *t["size"])
            img[..., 3] = 1.0
        elif t["kind"] == "resize":
            img = resize(load_rgba(src_path), *t["size"])
        elif t["kind"] == "svg":
            img = render_svg(src_path, t["size"][0], t.get("keep_aspect", False))
            if t.get("logo_rgb"):                        # recolour the logo (white logo on a red board)
                img[..., :3] = np.array(t["logo_rgb"], dtype=float) / 255.0
            if t.get("rotate90"):                        # vertical pylon lettering
                img = np.ascontiguousarray(np.rot90(img, t["rotate90"]))
        elif t["kind"] == "fabric_logo":                 # 2026-10-06: tent roof panel = fabric colour + seams + logo
            W_, H_ = t["size"]
            rng_ = np.random.default_rng(5)
            base = np.ones((H_, W_, 4))
            base[..., :3] = np.array(t["base_rgb"], dtype=float) / 255.0
            base[..., :3] *= (0.93 + 0.07 * rng_.random((H_, W_)))[..., None]
            fold = 0.5 + 0.5 * np.sin(np.linspace(0, 9 * np.pi, W_))[None, :]          # stretch creases
            base[..., :3] *= (0.94 + 0.06 * fold)[..., None]
            for k in range(0, W_, max(1, W_ // 1)):
                pass
            base[:, :3, :3] *= 0.75
            base[:, -3:, :3] *= 0.75
            x0, y0, x1, y1 = t["logo_box"]
            lw_, lh_ = int((x1 - x0) * W_), int((y1 - y0) * H_)
            logo = resize(load_rgba(src_path), lw_, lh_)
            ox, oy = int(x0 * W_), int(y0 * H_)
            a_ = logo[..., 3:4]
            base[oy:oy + lh_, ox:ox + lw_, :3] = base[oy:oy + lh_, ox:ox + lw_, :3] * (1 - a_) + logo[..., :3] * a_
            img = base
        else:
            raise ValueError(t["kind"])
        if True:
            if t.get("background_rgb"):                  # flatten onto a sign board colour with a margin
                bg = np.array(t["background_rgb"], dtype=float) / 255.0
                m = t.get("margin", 0.1)
                h0, w0 = img.shape[:2]
                H, Wd = int(h0 + 2 * m * w0), int(w0 * (1 + 2 * m))
                canvas = np.ones((H, Wd, 4))
                canvas[..., :3] = bg
                oy, ox = (H - h0) // 2, (Wd - w0) // 2
                a = img[..., 3:4]
                canvas[oy:oy + h0, ox:ox + w0, :3] = img[..., :3] * a + bg * (1 - a)
                img = canvas
        if t.get("mask"):
            img = apply_mask(img, t["mask"])
        if t.get("cut_below_line"):                     # drop everything below a line given in (u, v), v down
            (u0, v0), (u1, v1) = t["cut_below_line"]
            h, w = img.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w]
            u, v = (xx + 0.5) / w, (yy + 0.5) / h
            img[..., 3] = np.where(v > v0 + (v1 - v0) * (u - u0) / (u1 - u0), 0.0, img[..., 3])
        if t.get("desaturate"):                         # photo taken in shade: toward neutral grey, then brighten
            grey = img[..., :3].mean(axis=2, keepdims=True)
            img[..., :3] = img[..., :3] * (1 - t["desaturate"]) + grey * t["desaturate"]
        if t.get("gain"):
            img[..., :3] = np.clip(img[..., :3] * t["gain"], 0.0, 1.0)
        ob = t.get("on_board")
        if ob:                                          # cut-out logo onto a sign board (white text on the blue mandiri box)
            dark = (np.max(img[..., :3], axis=2) < 0.55)[..., None]
            img[..., :3] = np.where(dark, np.array(ob["dark_to_rgb"]) / 255.0, img[..., :3])
            a = img[..., 3:4]
            img[..., :3] = img[..., :3] * a + np.array(ob["board_rgb"]) / 255.0 * (1 - a)
            img[..., 3] = 1.0
        save_set(name, img, t.get("roughness", 0.6))


main()
