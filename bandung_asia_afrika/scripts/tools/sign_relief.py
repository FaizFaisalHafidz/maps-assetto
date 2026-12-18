"""
sign_relief.py: real normal + roughness maps for photo / generated signs (user 2026-12-17: "dibuat berteksture").
make_photo_textures.py writes a flat 4x4 normal; this replaces <name>_normal.png / _roughness.png at albedo size:
  - print relief: dark ink and letters stand ~0.3 mm proud (height from local luminance contrast),
  - substrate: vinyl weave (banners, kind "vinyl"), brushed sheet (boards, "board"), paper fibre (posters, "paper"),
  - vinyl banners: low-frequency sag folds between the grommets + a few diagonal creases,
  - roughness: substrate base, glossier ink, dirt / fade raises it.
Run AFTER make_photo_textures.py (it overwrites the normal):
    Blender -b --python scripts/tools/sign_relief.py -- n94g_rokok_kopi:vinyl n94_denso:board ...
"""
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "textures")


def load(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(im)
    return a


def save(path, rgb):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new("TMP_RELIEF", w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0.0, 1.0)
    im.pixels[:] = px.ravel()
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def blur(x, r):
    """Box blur (separable, cumulative sums), r in pixels."""
    if r < 1:
        return x
    k = 2 * r + 1
    p = np.pad(x, ((r + 1, r), (0, 0)), mode="edge")
    c = np.cumsum(p, axis=0)
    x = (c[k:] - c[:-k]) / k
    p = np.pad(x, ((0, 0), (r + 1, r)), mode="edge")
    c = np.cumsum(p, axis=1)
    return (c[:, k:] - c[:, :-k]) / k


def relief(name, kind, seed):
    a = load(os.path.join(TEX, f"{name}_albedo.png"))
    h, w = a.shape[:2]
    lum = a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ink = np.clip((blur(lum, max(2, w // 128)) - lum) * 4.0, -1.0, 1.0)            # letters / print edges
    height = 0.35 * ink
    if kind == "vinyl":
        height += 0.06 * (np.sin(xx * 2.1) * np.sin(yy * 2.1))                         # polyester scrim weave
        sag = np.zeros_like(lum)
        for gx in np.linspace(0, w, 7):                                                # sag between grommets
            sag += np.exp(-((xx - gx) / (w / 10)) ** 2)
        height += 0.9 * (1.0 - sag) * np.sin(np.pi * yy / h) * 0.6
        for _ in range(4):                                                             # diagonal creases
            x0, y0, ang = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(-0.6, 0.6)
            dist = (xx - x0) * np.sin(ang) - (yy - y0) * np.cos(ang)
            height += rng.uniform(0.3, 0.7) * np.exp(-(dist / rng.uniform(2.0, 5.0)) ** 2)
    elif kind == "board":
        height += 0.04 * blur(rng.standard_normal((h, w)).astype(np.float32), 1)
        height += 0.03 * np.sin(yy * 0.7)                                              # brushed sheet
        for x0, y0 in ((10, 10), (w - 10, 10), (10, h - 10), (w - 10, h - 10)):        # rivets / screws
            height += 1.2 * np.exp(-(((xx - x0) ** 2 + (yy - y0) ** 2) / 18.0))
    else:                                                                              # paper poster
        height += 0.12 * blur(rng.standard_normal((h, w)).astype(np.float32), 2)
        height += 0.4 * blur(rng.standard_normal((h, w)).astype(np.float32), w // 24)  # cockling (damp paper)
    height = blur(height, 1)
    gy, gx = np.gradient(height)
    s = 2.2
    n = np.dstack([-gx * s, -gy * s, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    save(os.path.join(TEX, f"{name}_normal.png"), n * 0.5 + 0.5)
    base = {"vinyl": 0.62, "board": 0.42, "paper": 0.78}[kind]
    dirt = blur(rng.random((h, w)).astype(np.float32), max(2, w // 64))
    r = base - 0.12 * np.clip(ink, 0, 1) + 0.18 * (dirt - 0.5) + 0.1 * (1.0 - lum)
    save(os.path.join(TEX, f"{name}_roughness.png"), np.dstack([r, r, r]))
    print(f"RELIEF {name} ({kind}) {w}x{h}")


args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for k, arg in enumerate(args):
    nm, _, kd = arg.partition(":")
    relief(nm, kd or "board", 1000 + k)
