"""
export_sate.py: FBX export of the Gedung Sate track from the R4 blend (preview helpers removed, CSP tree empties and
landmark collision tags added), then the normal export_ksedit pipeline (FBX + ksEditor persistence + track folder).

    blender -b output/r4_gedung_sate/r4_landmarks.blend --python scripts/tools/export_sate.py -- --lod0-only
Never saves the .blend.
"""
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# preview-only things: helper palms / shrubs, night preview lights, sun, cameras
for o in list(bpy.data.objects):
    if o.name.startswith(("PREVIEW_", "gs_int_", "gs_flood_", "topcam")) or o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name.startswith("PREVIEW_"):
        bpy.data.collections.remove(c)

# CSP trees for the landmark / median trees (trees.json from build_landmarks; the blockout trees already carry tags)
veg = bpy.data.collections.get("VEGETATION") or bpy.data.collections.new("VEGETATION")
if veg.name not in bpy.context.scene.collection.children:
    try:
        bpy.context.scene.collection.children.link(veg)
    except RuntimeError:
        pass
tj = os.path.join(ROOT, "output", "r4_gedung_sate", "trees.json")
n_t = 0
if os.path.isfile(tj):
    for k, t in enumerate(json.load(open(tj))):
        e = bpy.data.objects.new(f"TREE_LMK_{k:04d}", None)
        e.location = t["xyz"]
        e["bam_type"], e["lod_level"] = "tree", "LOD0"
        e["tree_preset"], e["height_m"], e["crown_radius_m"] = t["preset"], float(t["h"]), float(t["h"]) * 0.3
        veg.objects.link(e)
        n_t += 1
print(f"SATE export: {n_t} landmark trees as CSP tree empties")

# collision walls round the modelled landmarks / houses (export_ksedit builds 1WALL prisms from bam_type objects)
for o in bpy.data.objects:
    if o.type == "MESH" and (o.name.startswith("LMK_") or o.name == "HOUSES_GENERIC") and "GRIME" not in o.name \
            and not o.name.endswith(("_FRONT", "_EDGE")) and o.name not in ("LMK_HEDGE_530", "LMK_WARUNG_FINISH"):
        o["bam_type"] = "landmark"

sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import export_ksedit  # noqa: E402

export_ksedit.main()
