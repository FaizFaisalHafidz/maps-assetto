"""
export_braga_bisect.py: test export of the Braga slice without some braga_row lots, to find what crashes ksEditor.

    blender -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/export_braga_bisect.py -- <tag> <lot,lot,...>

Deletes objects named BRAGA_ROW_<lot>* (and TREE_BRAGA_ROW_<lot>*), then runs export_braga_fbx into
output/ac_export_braga_<tag>/ (track folder output/ac_track_<tag>/, nothing copied to the game).
"""
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
TAG, LOTS = args[0], [x for x in args[1].split(",") if x]
pref = tuple("BRAGA_ROW_" + n for n in LOTS) + tuple("TREE_BRAGA_ROW_" + n for n in LOTS)
gone = [o for o in bpy.data.objects if o.name.startswith(pref)]
print(f"BISECT {TAG}: removing {len(gone)} objects of {len(LOTS)} lots")
for o in gone:
    bpy.data.objects.remove(o, do_unlink=True)

here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "export_braga_fbx.py"), encoding="utf-8").read()
src = src.rstrip()
assert src.endswith("main()")
src = src[: -len("main()")]
g = {"__name__": "export_braga_bisect", "__file__": os.path.join(here, "export_braga_fbx.py")}
exec(compile(src, "export_braga_fbx.py", "exec"), g)
root = os.path.dirname(os.path.dirname(here))
g["OUT"] = os.path.join(root, "output", "ac_export_braga_" + TAG)
g["TEX"] = os.path.join(g["OUT"], "texture")
g["FBX"] = os.path.join(g["OUT"], g["TRACK_ID"] + ".fbx")
g["TRACK_DIR"] = os.path.join(root, "output", "ac_track_" + TAG, g["TRACK_ID"])
g["CFG"]["game_tracks_dir"] = os.path.join(root, "output", "_no_game_copy", "x")
g["main"]()
