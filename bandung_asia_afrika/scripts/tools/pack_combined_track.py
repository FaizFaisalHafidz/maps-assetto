"""
pack_combined_track.py: one drivable AC track from the two maps (same origin, so no offsets):
  content/tracks/bandung_asia_afrika      (Asia Afrika map, KN5 saved by the user from ksEditor)
+ content/tracks/bandung_braga_crossing   (Braga / JPL 162 slice, KN5 saved by the user + Lua train / crossing)
= content/tracks/bandung_kota             (models.ini with both KN5s, merged ext_config / trees / Lua / sfx)

Run AFTER saving both KN5s in ksEditor (any Python 3, e.g. Blender's):
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/pack_combined_track.py

Spawn points come from the Asia Afrika map; the Braga KN5's AC_* dummies are renamed XC_* in the copy
(same byte length, so the KN5 stays valid) to avoid two AC_START_0 / AC_PIT_0.
"""
import json
import os
import re
import shutil
import struct

TRACKS = r"D:/SteamLibrary/steamapps/common/assettocorsa/content/tracks"
AA, BR, OUT_ID = "bandung_asia_afrika", "bandung_braga_crossing", "bandung_kota"
SRC_AA, SRC_BR, DST = (os.path.join(TRACKS, t) for t in (AA, BR, OUT_ID))


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def inside(q, poly):
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > q[1]) != (y1 > q[1]) and q[0] < x0 + (q[1] - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def sections(path):
    """INI as [(name, [lines])] in file order (comments / blank lines kept inside sections)."""
    out = []
    for line in open(path, encoding="utf-8", errors="replace").read().splitlines():
        m = re.match(r"^\[(.+)\]\s*$", line)
        if m:
            out.append([m.group(1), []])
        elif out:
            out[-1][1].append(line)
    return out


def merge_ext(aa_path, br_path):
    aa, br = sections(aa_path), sections(br_path)
    top = {}
    for name, _ in aa:
        m = re.match(r"^(LIGHT|MATERIAL_ADJUSTMENT)_(\d+)$", name)
        if m:
            top[m.group(1)] = max(top.get(m.group(1), -1), int(m.group(2)))
    by_name = {name: lines for name, lines in aa}
    extra = []
    for name, lines in br:
        m = re.match(r"^(LIGHT|MATERIAL_ADJUSTMENT)_(\d+)$", name)
        if m:                                              # renumber after the Asia Afrika ones
            extra.append((f"{m.group(1)}_{top.get(m.group(1), -1) + 1 + int(m.group(2))}", lines))
        elif name.startswith("SCRIPT_"):
            extra.append((name, lines))
        elif name in ("RAIN_FX", "BOUNCED_LIGHT", "INCLUDE") and name in by_name:   # union of the lists (INCLUDE: glass template)
            keys = {l.split("=", 1)[0].strip(): i for i, l in enumerate(by_name[name]) if "=" in l}
            for l in lines:
                if "=" not in l:
                    continue
                k, v = (s.strip() for s in l.split("=", 1))
                if k in keys:
                    i = keys[k]
                    have = [x.strip() for x in by_name[name][i].split("=", 1)[1].split(",") if x.strip()]
                    have += [x.strip() for x in v.split(",") if x.strip() and x.strip() not in have]
                    by_name[name][i] = f"{k} = {', '.join(have)}"
                else:
                    by_name[name].append(l)
        elif name == "TREES" and "TREES" in by_name:
            by_name["TREES"] = [l for l in by_name["TREES"] if l.strip()] + ["LIST_2 = trees_braga\\trees.txt", ""]
        elif name not in by_name:                          # Braga-only sections (VAO, Material_Glass, LIGHT_POLLUTION ...)
            extra.append((name, lines))                    # were dropped before 2026-10-06 (glass shader / VAO missing)
        # other singletons (ABOUT, BASIC, INCLUDE, LIGHTING, ...): the Asia Afrika values win
    text = []
    for name, _ in aa:
        text += [f"[{name}]"] + by_name[name]
    for name, lines in extra:
        text += [f"[{name}]"] + lines
    return "\n".join(text) + "\n"


def rename_spawns(kn5_bytes):
    """AC_START_n / AC_PIT_n / AC_HOTLAP_START_n / AC_TIME_n -> XC_... (length-prefixed node names, same length)."""
    count = 0
    for m in sorted(set(re.findall(rb"AC_(?:START|PIT|HOTLAP_START|TIME)_\d+(?:_[LR])?", kn5_bytes))):
        old = struct.pack("<i", len(m)) + m
        n = kn5_bytes.count(old)
        kn5_bytes = kn5_bytes.replace(old, struct.pack("<i", len(m)) + b"XC" + m[2:])
        count += n
    return kn5_bytes, count


def combine_maps():
    """One minimap (map.png + ui/outline.png + data/map.ini) from both tracks' maps. map.ini: pixel = (AC x + X_OFFSET) /
    SCALE_FACTOR, same for z."""
    import sys
    import bpy
    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    from texture_generator import write_png
    maps = []
    for src in (SRC_AA, SRC_BR):
        ini = {k.strip(): float(v) for k, v in (l.split("=", 1) for l in open(os.path.join(src, "data", "map.ini")) if "=" in l)}
        im = bpy.data.images.load(os.path.join(src, "map.png"))
        w, h = im.size
        px = np.array(im.pixels[:]).reshape(h, w, 4)[::-1]          # row 0 = top
        maps.append((ini, px))
    x0 = min(-m["X_OFFSET"] for m, _ in maps)
    z0 = min(-m["Z_OFFSET"] for m, _ in maps)
    x1 = max(-m["X_OFFSET"] + m["WIDTH"] * m["SCALE_FACTOR"] for m, _ in maps)
    z1 = max(-m["Z_OFFSET"] + m["HEIGHT"] * m["SCALE_FACTOR"] for m, _ in maps)
    sf = 1.0
    W, H = int(x1 - x0) + 1, int(z1 - z0) + 1
    zz, xx = np.mgrid[0:H, 0:W]
    out = np.zeros((H, W, 4))
    for m, px in maps:
        u = ((xx * sf + x0 + m["X_OFFSET"]) / m["SCALE_FACTOR"]).astype(int)
        v = ((zz * sf + z0 + m["Z_OFFSET"]) / m["SCALE_FACTOR"]).astype(int)
        ok = (u >= 0) & (v >= 0) & (u < px.shape[1]) & (v < px.shape[0])
        samp = np.zeros_like(out)
        samp[ok] = px[v[ok], u[ok]]
        out = np.maximum(out, samp)
    write_png(os.path.join(DST, "map.png"), out)
    write_png(os.path.join(DST, "ui", "outline.png"), out)
    open(os.path.join(DST, "data", "map.ini"), "w", newline="\r\n").write(
        f"[PARAMETERS]\nWIDTH={W}\nHEIGHT={H}\nX_OFFSET={-x0:.3f}\nZ_OFFSET={-z0:.3f}\nMARGIN=0\n"
        f"SCALE_FACTOR={sf}\nDRAWING_SIZE=10\n")
    print(f"PACK minimap: {W} x {H} px (both maps)")


def main():
    for src, kn5 in ((SRC_AA, AA), (SRC_BR, BR)):
        if not os.path.isfile(os.path.join(src, kn5 + ".kn5")):
            raise SystemExit(f"missing {src}/{kn5}.kn5 - save it from ksEditor first")
    os.makedirs(DST, exist_ok=True)
    shutil.copyfile(os.path.join(SRC_AA, AA + ".kn5"), os.path.join(DST, AA + ".kn5"))
    data, n = rename_spawns(open(os.path.join(SRC_BR, BR + ".kn5"), "rb").read())
    open(os.path.join(DST, BR + ".kn5"), "wb").write(data)
    print(f"PACK braga kn5: {n} spawn node name(s) renamed AC_ -> XC_")
    models = []
    for i, f in enumerate((AA, BR)):
        models += [f"[MODEL_{i}]", f"FILE={f}.kn5", "POSITION=0,0,0", "ROTATION=0,0,0", ""]
    open(os.path.join(DST, "models.ini"), "w", newline="\r\n").write("\n".join(models))
    for sub in ("data", "ai", "ui"):                                  # Asia Afrika: surfaces, map, spawn UI
        if os.path.isdir(os.path.join(SRC_AA, sub)):
            shutil.copytree(os.path.join(SRC_AA, sub), os.path.join(DST, sub), dirs_exist_ok=True)
    if os.path.isfile(os.path.join(SRC_AA, "map.png")):
        shutil.copyfile(os.path.join(SRC_AA, "map.png"), os.path.join(DST, "map.png"))
    ui = os.path.join(DST, "ui", "ui_track.json")
    if os.path.isfile(ui):
        u = json.load(open(ui, encoding="utf-8"))
        u["name"] = "Bandung Kota"
        u["description"] = "Bandung city centre: Asia Afrika, Braga (JPL 162 level crossing, KAI train), Naripan, Jl. ABC, Cikapundung. CSP required."
        json.dump(u, open(ui, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    ext = os.path.join(DST, "extension")
    os.makedirs(ext, exist_ok=True)
    for src, dst in ((os.path.join(SRC_AA, "extension", "trees"), os.path.join(ext, "trees")),
                     (os.path.join(SRC_BR, "extension", "trees"), os.path.join(ext, "trees_braga")),
                     (os.path.join(SRC_BR, "extension", "lua"), os.path.join(ext, "lua")),
                     (os.path.join(SRC_BR, "extension", "sfx"), os.path.join(ext, "sfx"))):
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
    clear = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "spbu_naripan.json"), encoding="utf-8"))["clear_trees_box"]
    tt = os.path.join(ext, "trees", "trees.txt")                     # AA trees standing on the SPBU lot
    if os.path.isfile(tt):
        keep, dropped = [], 0
        for line in open(tt, encoding="utf-8").read().splitlines():
            m = re.match(r"^tree:[^;]*;\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)", line)
            if m and inside((float(m.group(1)), -float(m.group(3))), clear):
                dropped += 1
                continue
            keep.append(line)
        open(tt, "w", newline="\r\n").write("\n".join(keep) + "\n")
        print(f"PACK trees: {dropped} Asia Afrika tree(s) removed from the SPBU lot")
    combine_maps()
    for lua in (os.path.join(ext, "lua", "braga_crossing.lua"), os.path.join(ext, "lua", "naripan_stores.lua")):
        if os.path.isfile(lua):
            s = open(lua, encoding="utf-8").read().replace(f'track_id = "{BR}"', f'track_id = "{OUT_ID}"')
            open(lua, "w", encoding="utf-8", newline="\n").write(s)
    merged = merge_ext(os.path.join(SRC_AA, "extension", "ext_config.ini"), os.path.join(SRC_BR, "extension", "ext_config.ini"))
    open(os.path.join(ext, "ext_config.ini"), "w", newline="\r\n").write(merged)
    print(f"PACK {DST}: models.ini (2 kn5), ext_config {merged.count('[LIGHT_')} lights, "
          f"{merged.count('[MATERIAL_ADJUSTMENT_')} material adjustments, trees + trees_braga, lua + sfx")


if __name__ == "__main__":
    main()
