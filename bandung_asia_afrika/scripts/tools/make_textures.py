"""
make_textures.py — Generate every procedural texture set listed in
data/materials/material_catalog.json into assets/textures/.

Usage:
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/make_textures.py
    ... -- asphalt curb_painted        (only these materials)

Deterministic: the same catalog entry always produces the same pixels
(seed derived from the material name), so textures can be regenerated.
"""

import json
import os
import sys
import time
import zlib

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
sys.path.insert(0, SCRIPTS_DIR)

import texture_generator  # noqa: E402

CATALOG = os.path.join(PROJECT_ROOT, "data", "materials", "material_catalog.json")
OUT_DIR = os.path.join(PROJECT_ROOT, "assets", "textures")


def main():
    with open(CATALOG, encoding="utf-8") as fh:
        catalog = json.load(fh)["materials"]
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT_DIR, exist_ok=True)
    index_path = os.path.join(OUT_DIR, "textures_index.json")
    report = {}
    if only and os.path.isfile(index_path):          # partial run: keep the other entries
        with open(index_path, encoding="utf-8") as fh:
            report = json.load(fh)
    for name, params in catalog.items():
        if params.get("untextured") or params.get("generator") in ("photo", "cc0") or (only and name not in only):
            continue
        t = time.time()
        seed = zlib.crc32(name.encode("utf-8"))
        result = texture_generator.generate_texture_set(name, params, OUT_DIR, seed)
        report[name] = {"pixels": result["pixels"], "files": {k: os.path.relpath(v, PROJECT_ROOT)
                                                              for k, v in result["files"].items()},
                        "status": params["status"]}
        print(f"  {name:20s} {result['pixels'][1]}x{result['pixels'][0]}  {time.time() - t:5.1f} s")
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"Index has {len(report)} texture set(s): {OUT_DIR}")


if __name__ == "__main__":
    main()
