"""
import_cc0.py: photo-scanned CC0 PBR sets (ambientCG, assets/cc0/<Asset>_2K-PNG.zip) -> catalog materials.

data/materials/cc0_map.json: {catalog_name: {"asset": "PavingStones070", "tile_m": 2.0, "target_rgb": [r, g, b] (optional)}}
Writes assets/textures/<catalog_name>_{albedo,normal,roughness}.png (max 2048 px: ksEditor is 32-bit) and sets the catalog
entry's generator to "cc0" (make_textures.py then leaves it alone). target_rgb rescales the albedo so its mean colour matches
(one white plaster scan -> cream / yellow / pink walls).

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/import_cc0.py [-- name ...]
"""
import json
import os
import sys
import zipfile

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CC0 = os.path.join(ROOT, "assets", "cc0")
TEX = os.path.join(ROOT, "assets", "textures")
CAT = os.path.join(ROOT, "data", "materials", "material_catalog.json")
MAP = json.load(open(os.path.join(ROOT, "data", "materials", "cc0_map.json"), encoding="utf-8"))
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MAX_PX = 2048


def member(z, asset, key):
    names = [n for n in z.namelist() if n.lower().endswith(".png") and f"_{key.lower()}." in n.lower()]
    if not names:
        raise FileNotFoundError(f"{asset}: no *_{key}.png in the zip")
    return names[0]


def convert(z, name_in, out_path, non_color, target=None, max_px=MAX_PX):
    """8-bit PNG (16-bit scans made 24 MB normal maps), max_px on the long side."""
    tmp = os.path.join(bpy.app.tempdir, os.path.basename(name_in))
    open(tmp, "wb").write(z.read(name_in))
    im = bpy.data.images.load(tmp)
    if non_color:
        im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    if max(w, h) > max_px:
        im.scale(min(w, max_px), min(h, max_px))
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    if not non_color:                                                       # colour: work in linear, store sRGB bytes
        to_lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        to_srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)
        lin = px[..., :3] if im.is_float else to_lin(px[..., :3])         # 8-bit sources come back as stored sRGB
        if target is not None:
            mean = lin.reshape(-1, 3).mean(0)
            lin = lin * to_lin(np.array(target, dtype=np.float32) / 255.0) / np.maximum(mean, 1e-4)
        px[..., :3] = to_srgb(np.clip(lin, 0, 1))
    out = bpy.data.images.new("cc0_out", w, h, alpha=False, float_buffer=False, is_data=non_color)
    out.pixels[:] = np.clip(px, 0, 1).ravel()
    out.filepath_raw = out_path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    bpy.data.images.remove(im)


def main():
    cat = json.load(open(CAT, encoding="utf-8"))
    done = 0
    for name, cfg in MAP.items():
        if name.startswith("_") or (ONLY and name not in ONLY):
            continue
        zp = os.path.join(CC0, cfg["asset"] + "_2K-PNG.zip")
        with zipfile.ZipFile(zp) as z:
            convert(z, member(z, cfg["asset"], "Color"), os.path.join(TEX, f"{name}_albedo.png"), False, cfg.get("target_rgb"))
            convert(z, member(z, cfg["asset"], "NormalGL"), os.path.join(TEX, f"{name}_normal.png"), True, max_px=1024)
            convert(z, member(z, cfg["asset"], "Roughness"), os.path.join(TEX, f"{name}_roughness.png"), True, max_px=1024)
        spec = cat["materials"].setdefault(name, {})
        spec.update({"generator": "cc0", "cc0_asset": cfg["asset"], "tile_m": cfg["tile_m"],
                     "status": f"ambientCG {cfg['asset']} (CC0 1.0, photo-scanned PBR), imported 2026-10-06"})
        spec.pop("resolution", None)
        done += 1
        print(f"CC0 {name} <- {cfg['asset']} (tile {cfg['tile_m']} m)", flush=True)
    json.dump(cat, open(CAT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"CC0 imported {done} material(s)")


main()
