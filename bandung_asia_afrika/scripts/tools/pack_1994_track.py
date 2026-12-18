"""
pack_1994_track.py: the '1994 Creative Space Bandung' track (content/tracks/bandung_1994_creative_space).

Same scenery as bandung_kota (Asia Afrika KN5 + Braga KN5, both saved by the user from ksEditor), but:
  * pits / starts in the SPBU Pertamina 34-40127 lot (Naripan x Tamblong), hotlap start on Naripan;
  * the drivable area SPBU -> Naripan -> 1994 Coffee is closed with water barriers + cones (+ invisible 1WALL) at the cut
    lines in data/braga_crossing/track_1994.json;
  * all spawn dummies of the two big KN5s are renamed AC_ -> XC_, the new ones live in an extra KN5 written here
    (bandung_1994_extras.kn5: spawns, barriers, cones, walls), so no ksEditor step is needed for this layer.

Run AFTER saving both KN5s (it opens the Braga blend for ground heights and links the Asia Afrika blend):
    D:\\Blender\\blender.exe -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/pack_1994_track.py
Other layouts of the same scenery (2026-10-06): pass the layout json after '--', e.g. the Viaduct loop:
    ... --python scripts/tools/pack_1994_track.py -- data/braga_crossing/track_viaduct_loop.json
  (pits_xy + pit_dir instead of the SPBU pits_uv; extras_name, length, width, tags optional)
"""
import json
import math
import os
import shutil
import sys

import bpy
import mathutils

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "tools"))
import kn5_io  # noqa: E402
import pack_combined_track as pc  # noqa: E402
from texture_generator import write_png  # noqa: E402

_ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CFG = json.load(open(os.path.join(ROOT, _ARGS[0] if _ARGS else os.path.join("data", "braga_crossing", "track_1994.json")),
                     encoding="utf-8"))
SP = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "spbu_naripan.json"), encoding="utf-8"))
DST = os.path.join(pc.TRACKS, CFG["track_id"])
EXTRA = CFG.get("extras_name", "bandung_1994_extras")


# ----------------------------------------------------------------------------- ground heights (Braga blend + AA linked)

VEG_MATS = {"MAT_leaf_green", "MAT_plant_stem"}
TREE_H = 9.0          # ponytail: GenericV1 height at size 1 is a guess (~9 m); tune if pot plants come out too big / small


def veg_trees(veg, cell=0.6):
    """Flat shrub meshes -> CSP tree lines (they sway in the wind): one tree per plant clump, every other cell on long beds."""
    import numpy as np
    P = np.concatenate(veg)
    key = {}
    for (x, y, z) in P:
        key.setdefault((int(x // cell), int(z // cell)), []).append((x, y, z))
    seen, out = set(), []
    for k0 in key:
        if k0 in seen:
            continue
        comp, stack = [], [k0]
        seen.add(k0)
        while stack:
            k = stack.pop()
            comp.append(k)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (k[0] + dx, k[1] + dz)
                    if n in key and n not in seen:
                        seen.add(n)
                        stack.append(n)
        pts = np.array([q for k in comp for q in key[k]])
        span = np.ptp(pts[:, [0, 2]], axis=0).max()
        groups = [pts] if span < 2.0 else [np.array(key[k]) for k in comp[::2]]
        for g in groups:
            h = max(0.5, np.ptp(g[:, 1]))
            ang = int(abs(g[0, 0] * 137.0 + g[0, 2] * 59.0)) % 360
            out.append(f"tree:GenericV1.bin; {g[:, 0].mean():.3f},{g[:, 1].min():.3f},{g[:, 2].mean():.3f};"
                       f"size={max(0.06, h / TREE_H):.3f};angle={ang}")
    return out


def link_aa():
    path = os.path.join(ROOT, "output", "phase5_test.blend")
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(("TERRAIN", "ROAD", "SIDEWALK", "CURB")) and not n.endswith(("_LOD1", "_LOD2"))]
    for o in dst.objects:
        if o is not None and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)


SKIP = ("TREE", "UTILITY", "CAFE1994_BULBS", "CAFE1994_GLASS", "STREET_LAMP", "SPBU_CANOPY", "NARIPAN_FRONT", "BILLBOARD")


def ground(x, y):
    """Top drivable surface z at (x, y); under a building / hole, the nearest point within 1.5 m that has one."""
    for r in (0.0, 0.5, 1.0, 1.5):
        for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)) if r else ((0, 0),):
            z = _ground(x + dx, y + dy)
            if z is not None:
                return z
    raise RuntimeError(f"no ground at {x:.1f}, {y:.1f}")


def _ground(x, y):
    """Highest hit below 8 m that is not a roof / tree / cable (None if nothing)."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    z = 60.0
    for _ in range(60):
        h = sc.ray_cast(dg, mathutils.Vector((x, y, z)), mathutils.Vector((0, 0, -1)))
        if not h[0]:
            break
        if not h[4].name.startswith(SKIP) and h[1].z < CFG.get("ground_max_z", 8.0):
            return h[1].z
        z = h[1].z - 0.02
    return None


# ----------------------------------------------------------------------------- KN5 pieces
def ac(p):
    return (p[0], p[2], -p[1])


class Mesh:
    """Flat-shaded triangle soup per material, in Blender world coordinates."""

    def __init__(self):
        self.tris = {}

    def quad(self, mat, a, b, c, d, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        n = mathutils.Vector(b) - mathutils.Vector(a)
        n = n.cross(mathutils.Vector(d) - mathutils.Vector(a))
        if n.length < 1e-9:
            n = mathutils.Vector(c) - mathutils.Vector(b)
            n = n.cross(mathutils.Vector(a) - mathutils.Vector(b))
        n.normalize()
        t = self.tris.setdefault(mat, [])
        t.append(((a, uv[0]), (b, uv[1]), (c, uv[2]), n))
        t.append(((a, uv[0]), (c, uv[2]), (d, uv[3]), n))

    def prism(self, mat, ring, z0, z1, cap=True):
        """Vertical prism over a CCW ring (top cap only)."""
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            self.quad(mat, (x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1))
        if cap:
            for i in range(1, len(ring) - 1):
                self.tri(mat, (*ring[0], z1), (*ring[i], z1), (*ring[i + 1], z1))

    def tri(self, mat, a, b, c):
        n = (mathutils.Vector(b) - mathutils.Vector(a)).cross(mathutils.Vector(c) - mathutils.Vector(a)).normalized()
        self.tris.setdefault(mat, []).append(((a, (0, 0)), (b, (1, 0)), (c, (1, 1)), n))

    def nodes(self, name, mat_index, visible=True):
        out = []
        for mat, tris in self.tris.items():
            verts, idx = [], []
            for tr in tris:
                n = tr[3]
                for p, uv in tr[:3]:
                    idx.append(len(verts))
                    verts.append((*ac(p), *ac(n), uv[0], -uv[1], 1.0, 0.0, 0.0))
            ps = [v[:3] for v in verts]
            c = tuple((min(p[i] for p in ps) + max(p[i] for p in ps)) / 2 for i in range(3))
            r = max(math.dist(c, p) for p in ps)
            out.append({"class": 2, "name": f"{name}_{mat}", "active": True, "shadows": visible, "visible": visible,
                        "transparent": False, "verts": verts, "indices": idx, "material": mat_index[mat],
                        "sphere": (c, r), "renderable": visible, "children": []})
        return out


def solid_png(rgb, alpha=1.0):
    import numpy as np
    p = os.path.join(bpy.app.tempdir, f"c_{'_'.join(str(c) for c in rgb)}_{alpha}.png")
    write_png(p, np.concatenate([np.ones((8, 8, 3)) * [c / 255.0 for c in rgb], np.full((8, 8, 1), alpha)], axis=2))
    return open(p, "rb").read()


MATS = {"barrier_orange": (236, 104, 24), "barrier_white": (236, 236, 230), "cone_orange": (244, 92, 20),
        "cone_white": (240, 240, 240), "rubber_black": (24, 24, 24), "wall_invisible": (0, 0, 0)}


def kn5_materials():
    textures, mats, index = [], [], {}
    for name, rgb in MATS.items():
        inv = name == "wall_invisible"
        tex = f"{EXTRA}_{name}.png"
        textures.append((tex, solid_png(rgb, 0.0 if inv else 1.0)))
        props = {"ksAmbient": 0.0 if inv else 0.45, "ksDiffuse": 0.0 if inv else 0.4, "ksSpecular": 0.0 if inv else 0.12,
                 "ksSpecularEXP": 20.0, "ksEmissive": (0.0, (0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0)), "ksAlphaRef": 0.0}
        index[name] = len(mats)
        mats.append({"name": "MAT_" + name, "shader": "ksPerPixel", "blend": 1 if inv else 0, "alphatest": False,
                     "depth": 2 if inv else 0, "props": props, "maps": [("txDiffuse", 0, tex)]})
    return textures, mats, index


# ----------------------------------------------------------------------------- props
PROFILE = [(-0.23, 0.0), (0.23, 0.0), (0.21, 0.24), (0.13, 0.32), (0.13, 0.72), (0.09, 0.8), (-0.09, 0.8), (-0.13, 0.72),
           (-0.13, 0.32), (-0.21, 0.24)]                      # plastic water barrier cross-section (width, height)


def water_barrier(m, mat, c, along, z):
    ux, uy = along
    nx, ny = -uy, ux
    hl = 0.58
    P = lambda s, w, h: (c[0] + ux * s + nx * w, c[1] + uy * s + ny * w, z + h)
    for (w0, h0), (w1, h1) in zip(PROFILE, PROFILE[1:] + PROFILE[:1]):
        m.quad(mat, P(-hl, w1, h1), P(hl, w1, h1), P(hl, w0, h0), P(-hl, w0, h0))   # outward winding (was inside-out)
    for s, sgn in ((-hl, -1), (hl, 1)):                        # end caps
        pts = [P(s, w, h) for w, h in PROFILE]
        if sgn < 0:
            pts = pts[::-1]
        for i in range(1, len(pts) - 1):
            m.tri(mat, pts[0], pts[i], pts[i + 1])


def cone(m, c, z, seg=12):
    sq = [(c[0] + dx, c[1] + dy) for dx, dy in ((-0.19, -0.19), (0.19, -0.19), (0.19, 0.19), (-0.19, 0.19))]
    m.prism("rubber_black", sq, z, z + 0.04)
    bands = [(0.04, 0.16, "cone_orange"), (0.3, 0.13, "cone_orange"), (0.42, 0.095, "cone_white"), (0.52, 0.07, "cone_orange"),
             (0.72, 0.02, "cone_orange")]
    for (h0, r0, mt), (h1, r1, _) in zip(bands, bands[1:]):
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            p = lambda a, h, r: (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z + h)
            m.quad(mt, p(a0, h0, r0), p(a1, h0, r0), p(a1, h1, r1), p(a0, h1, r1))


def dummy(name, p, fwd):
    """Spawn dummy: AC position, car faces fwd (Blender xy) = dummy +Z in AC (as in export_braga_fbx: local -Y = forward)."""
    fx, fz = fwd[0], -fwd[1]
    L = math.hypot(fx, fz)
    fx, fz = fx / L, fz / L
    x, y, z = ac(p)
    return {"class": 1, "name": name, "active": True, "children": [],
            "matrix": (fz, 0, -fx, 0, 0, 1, 0, 0, fx, 0, fz, 0, x, y, z, 1)}


def build_extras():
    link_aa()
    lot = SP["lot"]
    LO = lot["origin"]
    Lu = math.dist(LO, lot["u_end"])
    LU = ((lot["u_end"][0] - LO[0]) / Lu, (lot["u_end"][1] - LO[1]) / Lu)
    LV = (-LU[1], LU[0])
    lw = lambda u, v: (LO[0] + LU[0] * u + LV[0] * v, LO[1] + LU[1] * u + LV[1] * v)
    nodes = []
    pits = [(tuple(q), tuple(CFG["pit_dir"])) for q in CFG["pits_xy"]] if "pits_xy" in CFG else         [(lw(u, v), LU) for u, v in CFG["pits_uv"]]
    for i, (q, fwd) in enumerate(pits):
        p = (*q, ground(*q) + 0.3)
        nodes += [dummy(f"AC_PIT_{i}", p, fwd), dummy(f"AC_START_{i}", p, fwd)]
    hx, hy, hdx, hdy = CFG["hotlap"]
    nodes.append(dummy("AC_HOTLAP_START_0", (hx, hy, ground(hx, hy) + 0.3), (hdx, hdy)))
    vis, wall = Mesh(), Mesh()
    nb = nc = 0
    for cut in CFG["cuts"]:
        (x0, y0), (x1, y1) = cut["line"]
        L = math.dist((x0, y0), (x1, y1))
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        n = max(1, int(L / 1.2))
        for k in range(n):
            f = (k + 0.5) / n
            c = (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
            water_barrier(vis, "barrier_orange" if k % 2 == 0 else "barrier_white", c, (ux, uy), ground(*c) - 0.01)
            nb += 1
        side = cut.get("cones_side", 1.0)                       # cones on the open-road side, staggered
        for k in range(0, n, 2):
            f = (k + 1.0) / n
            c = (x0 + (x1 - x0) * f - uy * 0.9 * side, y0 + (y1 - y0) * f + ux * 0.9 * side)
            cone(vis, c, ground(*c) - 0.005)
            nc += 1
        nx, ny = -uy * 0.25, ux * 0.25
        za = min(ground(x0, y0), ground(x1, y1)) - 1.0
        zb = max(ground(x0, y0), ground(x1, y1)) + 2.5
        wall.prism("wall_invisible", [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)], za, zb)
    textures, mats, index = kn5_materials()
    nodes += vis.nodes("BARRIERS_1994", index)
    nodes += wall.nodes("1WALL_BARRIERS_1994", index, visible=False)
    root = {"class": 1, "name": EXTRA, "active": True, "children": nodes,
            "matrix": (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)}
    kn5_io.write_kn5(os.path.join(DST, EXTRA + ".kn5"), textures, mats, root)
    print(f"PACK1994 extras: {len(pits)} pits, {nb} water barriers, {nc} cones, {len(CFG['cuts'])} wall cuts")


# ----------------------------------------------------------------------------- minimap + preview (this layout only)
MAP_SURF = {"ROAD": 1.0, "CAFE1994_FLOOR": 1.0, "SPBU_PAD": 1.0, "SIDEWALK": 0.45, "CURB": 0.45}


def make_map():
    """map.png / ui/outline.png / data/map.ini from the drivable surfaces inside map_box (top-down ray casts)."""
    import numpy as np
    x0, y0, x1, y1 = CFG["map_box"]
    ppm = CFG["map_px_per_m"]
    W, H = int((x1 - x0) * ppm), int((y1 - y0) * ppm)
    img = np.zeros((H, W, 4))
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    for r in range(H):
        y = y1 - (r + 0.5) / ppm                              # row 0 = north (AC z min)
        for c in range(W):
            x = x0 + (c + 0.5) / ppm
            z = CFG.get("ground_max_z", 8.0) - 0.5            # below roofs / tree crowns
            for _ in range(40):
                h = sc.ray_cast(dg, mathutils.Vector((x, y, z)), mathutils.Vector((0, 0, -1)))
                if not h[0]:
                    break
                n = h[4].name
                if n.startswith(SKIP) or h[1].z > CFG.get("ground_max_z", 8.0) or (n.startswith(("CAFE1994", "SPBU_")) and n not in ("CAFE1994_FLOOR", "SPBU_PAD")):
                    z = h[1].z - 0.02
                    continue
                a = next((v for k, v in MAP_SURF.items() if n.startswith(k) or n.startswith(k, n.find("_") + 1)), 0.0)
                img[r, c] = (1.0, 1.0, 1.0, a)
                break
    from texture_generator import write_png
    write_png(os.path.join(DST, "map.png"), img)
    write_png(os.path.join(DST, "ui", "outline.png"), np.zeros((8, 8, 4)))   # blank: the user wants a clean preview in CM
    open(os.path.join(DST, "data", "map.ini"), "w", newline="\r\n").write(   # pixel = (AC x + X_OFFSET) / SCALE_FACTOR
        f"[PARAMETERS]\nWIDTH={W}\nHEIGHT={H}\nX_OFFSET={-x0:.3f}\nZ_OFFSET={y1:.3f}\nMARGIN=0\n"
        f"SCALE_FACTOR={1.0 / ppm}\nDRAWING_SIZE=10\n")
    print(f"PACK1994 minimap: {W} x {H} px (SPBU -> 1994 Coffee only)")


def make_preview():
    src = os.path.join(ROOT, CFG["preview"])
    im = bpy.data.images.load(src)
    im.scale(1024, 576)
    im.filepath_raw = os.path.join(DST, "ui", "preview.png")
    im.file_format = "PNG"
    im.save()
    print("PACK1994 preview:", CFG["preview"])



def drop_variant_lights(text, boxes):
    """Remove [LIGHT_n] sections whose POSITION (AC x, y, z; local y = -z) is inside one of boxes [x0, x1, y0, y1]."""
    import re
    if not boxes:
        return text
    secs, cur = [], None
    for line in text.splitlines():
        if re.match(r"^\[(.+)\]\s*$", line):
            cur = [line]
            secs.append(cur)
        elif cur is not None:
            cur.append(line)
        else:
            secs.append([line])
    keep = []
    for sec in secs:
        if sec[0].startswith("[LIGHT_") and sec[0] != "[LIGHT_POLLUTION]":
            pos = next((l.split("=", 1)[1] for l in sec if l.strip().startswith("POSITION")), None)
            if pos:
                try:
                    x_, _y, z_ = (float(v) for v in pos.split(",")[:3])
                    if any(b[0] <= x_ <= b[1] and b[2] <= -z_ <= b[3] for b in boxes):
                        continue
                except ValueError:
                    pass
        keep.append(sec)
    return "\n".join(l for sec in keep for l in sec) + "\n"

# ----------------------------------------------------------------------------- track folder
def main():
    for src, kn5 in ((pc.SRC_AA, pc.AA), (pc.SRC_BR, pc.BR)):
        if not os.path.isfile(os.path.join(src, kn5 + ".kn5")):
            raise SystemExit(f"missing {src}/{kn5}.kn5 - save it from ksEditor first")
    os.makedirs(DST, exist_ok=True)
    box = CFG.get("clip_box")                                       # 2026-10-08: own light map (area KN5s only)
    names, veg = [], []
    for src, kn5 in ((pc.SRC_AA, pc.AA), (pc.SRC_BR, pc.BR)):     # spawns come from the extras KN5 only
        out_name = CFG.get("clip_names", {}).get(kn5, kn5) if box else kn5
        for old in os.listdir(DST):                                 # stale KN5 / VAO of the full maps
            if box and old.startswith(kn5 + ".") and old.endswith((".kn5", ".vao-patch")):
                os.remove(os.path.join(DST, old))
        drop_ = CFG.get("drop_names", [])                           # track variant (2026-10-11): VAR_ERA_ / VAR_REAL_ objects
        if box or drop_:
            import clip_kn5
            tmp = os.path.join(DST, out_name + ".tmp")
            veg += clip_kn5.clip(os.path.join(src, kn5 + ".kn5"), tmp, tuple(box or (-1e6, 1e6, -1e6, 1e6)),
                                 drop_mats=VEG_MATS if box else (), drop_names=drop_)   # flat plants -> CSP trees
            data, n = pc.rename_spawns(open(tmp, "rb").read())
            os.remove(tmp)
        else:
            data, n = pc.rename_spawns(open(os.path.join(src, kn5 + ".kn5"), "rb").read())
        open(os.path.join(DST, out_name + ".kn5"), "wb").write(data)
        names.append(out_name)
        print(f"PACK1994 {out_name}.kn5: {n} spawn node name(s) renamed AC_ -> XC_")
        vao = os.path.join(ROOT, "output", "vao", out_name + ".vao-patch")       # scripts/tools/bake_vao.py (2026-10-06)
        if os.path.isfile(vao):
            shutil.copyfile(vao, os.path.join(DST, out_name + ".vao-patch"))
            print(f"PACK1994 {out_name}.vao-patch copied")
        elif box:
            print(f"PACK1994 {out_name}: no VAO yet - bake output/vao/{out_name}.vao-patch from {DST}/{out_name}.kn5")
    build_extras()
    models = []
    for i, f in enumerate(tuple(names) + (EXTRA,)):
        models += [f"[MODEL_{i}]", f"FILE={f}.kn5", "POSITION=0,0,0", "ROTATION=0,0,0", ""]
    open(os.path.join(DST, "models.ini"), "w", newline="\r\n").write("\n".join(models))
    os.makedirs(os.path.join(DST, "data"), exist_ok=True)
    os.makedirs(os.path.join(DST, "ui"), exist_ok=True)
    shutil.copyfile(os.path.join(pc.SRC_AA, "data", "surfaces.ini"), os.path.join(DST, "data", "surfaces.ini"))
    ext = os.path.join(DST, "extension")
    os.makedirs(ext, exist_ok=True)
    copies = [(os.path.join(pc.SRC_AA, "extension", "trees"), os.path.join(ext, "trees")),
              (os.path.join(pc.SRC_BR, "extension", "trees"), os.path.join(ext, "trees_braga"))]
    if not box:                                                     # the train / crossing script is not in the area map
        copies += [(os.path.join(pc.SRC_BR, "extension", "lua"), os.path.join(ext, "lua")),
                   (os.path.join(pc.SRC_BR, "extension", "sfx"), os.path.join(ext, "sfx"))]
    else:                                                           # area map: only the Naripan shop doors script
        if os.path.isdir(os.path.join(ext, "lua")):
            shutil.rmtree(os.path.join(ext, "lua"))
        if os.path.isfile(os.path.join(pc.SRC_BR, "extension", "lua", "naripan_stores.lua")):
            os.makedirs(os.path.join(ext, "lua"), exist_ok=True)
            shutil.copyfile(os.path.join(pc.SRC_BR, "extension", "lua", "naripan_stores.lua"), os.path.join(ext, "lua", "naripan_stores.lua"))
            copies.append((os.path.join(pc.SRC_BR, "extension", "sfx"), os.path.join(ext, "sfx")))
    for src, dst in copies:
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
    if box:                                                         # trees outside the area: gone
        import re
        for tdir in ("trees", "trees_braga"):
            tt_ = os.path.join(ext, tdir, "trees.txt")
            if os.path.isfile(tt_):
                keep_ = []
                for line in open(tt_, encoding="utf-8").read().splitlines():
                    mm = re.match(r"^tree:[^;]*;\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)", line)
                    if mm and not (box[0] <= float(mm.group(1)) <= box[1] and box[2] <= -float(mm.group(3)) <= box[3]):
                        continue
                    keep_.append(line)
                open(tt_, "w", newline="\r\n").write("\n".join(keep_) + "\n")
    if veg:
        lines_ = veg_trees(veg)
        with open(os.path.join(ext, "trees_braga", "trees.txt"), "a", newline="\r\n") as f_:
            f_.write("\n".join(lines_) + "\n")
        print(f"PACK1994 {len(lines_)} CSP trees replace the flat pot / bed plants")
    tt = os.path.join(ext, "trees", "trees.txt")                     # AA trees standing on the SPBU lot / in the cafe
    if os.path.isfile(tt):
        import re
        keep = []
        boxes = [SP["clear_trees_box"]] + CFG.get("clear_trees_boxes", [])
        for line in open(tt, encoding="utf-8").read().splitlines():
            mm = re.match(r"^tree:[^;]*;\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)", line)
            if mm and any(pc.inside((float(mm.group(1)), -float(mm.group(3))), b) for b in boxes):
                continue
            keep.append(line)
        open(tt, "w", newline="\r\n").write("\n".join(keep) + "\n")
    make_map()
    for lua in (os.path.join(ext, "lua", "braga_crossing.lua"), os.path.join(ext, "lua", "naripan_stores.lua")):
        if os.path.isfile(lua):
            s = open(lua, encoding="utf-8").read().replace(f'track_id = "{pc.BR}"', f'track_id = "{CFG["track_id"]}"')
            open(lua, "w", encoding="utf-8", newline="\n").write(s)
    merged = pc.merge_ext(os.path.join(pc.SRC_AA, "extension", "ext_config.ini"), os.path.join(pc.SRC_BR, "extension", "ext_config.ini"))
    if box:                                                         # lights outside the area + the train script: dropped
        import re
        secs, cur = [], None
        for line in merged.splitlines():
            mm = re.match(r"^\[(.+)\]\s*$", line)
            if mm:
                cur = [mm.group(1), []]
                secs.append(cur)
            elif cur:
                cur[1].append(line)
        keep_, n_l = [], 0
        for name, lines in secs:
            if name.startswith("SCRIPT") and not any("naripan_stores" in l for l in lines):
                continue
            if name.startswith("LIGHT_") and name != "LIGHT_POLLUTION":
                pos = next((l.split("=", 1)[1] for l in lines if l.strip().startswith("POSITION")), None)
                if pos:
                    x_, _y, z_ = (float(v) for v in pos.split(",")[:3])
                    if not (box[0] - 20 <= x_ <= box[1] + 20 and box[2] - 20 <= -z_ <= box[3] + 20):
                        continue
                name = f"LIGHT_{n_l}"
                n_l += 1
            keep_.append((name, lines))
        merged = "\n".join(l for name, lines in keep_ for l in [f"[{name}]"] + lines) + "\n"
        merged = re.sub(r"(\[BOUNCED_LIGHT\]\s*\nSUPPORTED\s*=\s*)1", r"\g<1>0", merged)   # user 2026-10-08: purple / red cast at the pumps
        merged = re.sub(r"(?m)^(PUDDLES_MATERIALS\s*=.*)$", lambda m_: m_.group(1) if "MAT_spbu_slab" in m_.group(1) else m_.group(1) + ", MAT_spbu_slab", merged)   # puddles on the SPBU floor (user 2026-10-08)
    merged = drop_variant_lights(merged, CFG.get("drop_lights_boxes", []))
    open(os.path.join(ext, "ext_config.ini"), "w", newline="\r\n").write(merged)
    make_preview()
    ui = {"name": CFG["name"], "description": CFG["description"],
          "tags": CFG.get("tags", ["city", "street", "Indonesia", "Bandung", "cafe", "cruise"]),
          "country": "Indonesia", "city": "Bandung", "length": CFG.get("length", "250m"), "width": CFG.get("width", "9m"),
          "pitboxes": str(len(CFG.get("pits_xy", CFG.get("pits_uv", [])))),
          "run": "free roam", "author": "Bandung AC map project", "version": "0.1", "year": 2026,
          "geotags": ["6° 55′ 12″ S", "107° 36′ 42″ E"]}
    json.dump(ui, open(os.path.join(DST, "ui", "ui_track.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"PACK1994 {DST}: models.ini ({len(names) + 1} kn5), ext_config {merged.count('[LIGHT_')} lights")


main()
