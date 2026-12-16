"""
build_landmarks.py: add the detailed landmarks (R4) to the blockout blend, render day / night previews, save the blend.

    blender -b output/r3_blockout.blend --python scripts/tools/build_landmarks.py -- OUT_DIR [noviews]

Removes the OSM boxes the landmarks replace (BLD_<osm id>*), builds into collection LANDMARKS_DETAIL, saves
OUT_DIR/r4_landmarks.blend. Tree / shrub spots show as simple cones / spheres (CSP trees in the game).
"""
import json
import zlib
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import build_braga_crossing as bbc  # noqa: E402
import braga_row_buildings as brb  # noqa: E402
import gedung_sate  # noqa: E402
import sekitar  # noqa: E402
from braga_geo import new_geo  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(args[0])
os.makedirs(OUT, exist_ok=True)
REPLACED = ["w634270768", "w125174070", "w119762183", "w1062636867", "w1062641403", "w548114601", "w174042249", "w320596674", "w547922940", "w548114607", "w548114629", "w548114630", "w548114641", "w548114638", "w547922943", "w547922944", "w547922956", "w547922957", "w548332169", "w548332170"]   # Gedung Sate, Museum Geologi, Museum Pos, police post
for o in list(bpy.data.objects):
    if any(o.name.startswith((f"BLD_{w}", f"LMK_{w}")) for w in REPLACED):
        bpy.data.objects.remove(o, do_unlink=True)
bbc.make_collections()
# Pass A (2026-10-09): materials re-textured with CC0 photo scans -> rebuild the MAT_ datablocks the blockout made
_cc0 = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "materials", "cc0_map.json"), encoding="utf-8"))
for _nm in _cc0:
    _old = bpy.data.materials.get("MAT_" + _nm)
    if _old is None or _nm not in bbc.CATALOG:
        continue
    _new = bbc.build_material(_nm, bbc.CATALOG[_nm], bbc.TEXTURE_DIR)
    if _new is not _old:
        _old.user_remap(_new)
        bpy.data.materials.remove(_old)
        _new.name = "MAT_" + _nm
    bbc.MAT[_nm] = _new
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
import corridor  # noqa: E402

DRIVE_SPANS = [(276.0, 292.0, -1), (322.0, 374.0, -1), (-11.0, 27.0, -1)]   # + Gedung Sate plaza apron   # public lots (see DRIVEWAYS below)


def old_ground(x, y):
    """z of the blockout road / walk / terrain at (x, y), before the corridor replaces them."""
    o_, z_t = Vector((x, y, 300)), None
    for _ in range(14):
        h = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
        if not h[0]:
            break
        nm = h[4].name
        if nm.startswith("ROAD"):
            return h[1].z
        if nm.startswith(("SIDEWALK", "CURB")):
            return h[1].z - 0.15
        if nm.startswith("TERRAIN"):
            z_t = h[1].z
            break
        o_ = h[1] - Vector((0, 0, 0.02))
    return z_t if z_t is not None else 0.0


CORR = corridor.build(os.path.dirname(os.path.dirname(HERE)), old_ground, DRIVE_SPANS)
for o in list(bpy.data.objects):                                  # remove the patched per-way blockout roads
    if o.name.startswith(("ROAD_", "SIDEWALK_", "CURB_", "MARKING_")):
        bpy.data.objects.remove(o, do_unlink=True)
for nm_, coll_ in (("ROAD_DIPONEGORO", "ROAD"), ("SIDEWALK_DIPONEGORO", "ROAD"), ("CURB_DIPONEGORO", "ROAD"),
                   ("MEDIAN_DIPONEGORO", "ROAD")):
    g_ = CORR[nm_]
    bbc.place(nm_, g_.dict(), coll_ if coll_ in bpy.data.collections else "BUILDINGS_HIGH", g_.slot_names, uv="keep",
              props={"note": "corridor.py continuous Jl. Diponegoro (one mesh, no patches)"})
print(f"CORRIDOR mouths {len(CORR['mouths'])}: " + ", ".join(f"{m['name']}@{m['x']:.0f}{'N' if m['side'] > 0 else 'S'}"
                                                         for m in CORR["mouths"]) + f"; median openings {CORR['corridor'].median_open}")
RD = corridor.details(CORR)                                           # Pass B: manholes, drains, patches, stains
for nm_, g_ in RD.items():
    bbc.place(nm_, g_.dict(), "ROAD" if "ROAD" in bpy.data.collections else "BUILDINGS_HIGH", g_.slot_names, uv="keep",
              props={"note": "corridor.details road dressing"})
dg = bpy.context.evaluated_depsgraph_get()


def ground(x, y):
    o, z = Vector((x, y, 500)), None
    for _ in range(10):
        h = sc.ray_cast(dg, o, Vector((0, 0, -1)))
        if not h[0]:
            break
        if h[4].name.startswith(("TERRAIN", "ROAD", "SIDEWALK")):
            z = h[1].z
            break
        o = h[1] - Vector((0, 0, 0.02))
    return z if z is not None else 0.0


_gcache = {}


def ground_c(x, y):
    k = (round(x * 2), round(y * 2))
    if k not in _gcache:
        _gcache[k] = ground(x, y)
    return _gcache[k]


def frame_levels(A, N, L, D=8.0):
    """(max, min) ground z over the front strip of a lot (u 0..L, d -D..+2)."""
    U = (N[1], -N[0])
    zs = [ground_c(A[0] + U[0] * u + N[0] * d, A[1] + U[1] * u + N[1] * d) for u in [L * k / 8 for k in range(9)] for d in (-D, 0.0, 2.0)]
    return max(zs), min(zs)


gz = ground(8.0, 40.0)
F = brb.Fac((-48.0, 14.0), (0.0, 1.0), gz, name="LMK_GEDUNG_SATE", lit_pct=35)
F.uplights_on = True
zmx_, zmn_ = frame_levels((-48.0, 14.0), (0.0, 1.0), 112.0, 85.0)
F.base_drop = (zmn_ - F.gz) - 0.4                                      # wall feet down to the lowest ground
top = gedung_sate.build(F)
F.zf = ground_c                                                       # forecourt: fence / lawn / paths follow the ground
FENCE_D = CORR['corridor'].kerb_s(8.0) - corridor.WALK_W - 0.35 - 14.0          # fence right behind the walk
gedung_sate.forecourt(F, fence_d=FENCE_D)
gedung_sate.forecourt_extras(F, fence_d=FENCE_D)
for (txt_, q_, nf_, sz_, dp_, mt_, fo_) in F.letters:                 # 3D letters (same transform as the Braga build)
    tv_, tf_ = bbc.txt3d(txt_, sz_, dp_, fo_)
    bbc.add(F.g, [(q_[0] - nf_[1] * v[0] + nf_[0] * (v[2] + dp_ / 2), q_[1] + nf_[0] * v[0] + nf_[1] * (v[2] + dp_ / 2),
                   q_[2] + v[1]) for v in tv_], tf_, F.S(mt_))
bbc.place("LMK_GEDUNG_SATE", F.g, "BUILDINGS_HIGH", F.slots, uv="mixed",
          props={"source": "R2 survey 2026-10-09 (ortho + Street View)", "status": "MODELLED, heights ESTIMATED", "height_m": top})
bbc.place("LMK_GEDUNG_SATE_GRIME", F.grime_g, "BUILDINGS_HIGH", ["grime_decals"], uv="keep",
          props={"note": "alpha-blended grime decals"})
FONT_SU = os.path.join(bbc.ROOT if hasattr(bbc, "ROOT") else "", "assets_local", "fonts", "NotoSansSundanese-Bold.ttf")
FONT_SU = os.path.join(os.path.dirname(os.path.dirname(HERE)), "assets_local", "fonts", "NotoSansSundanese-Bold.ttf")
NEIGHBOURS = [   # name, A, N, ground probe (x, y), builder, spec
    ("LMK_MUSEUM_GEOLOGI", (372.0, 182.5), (0.0, -1.0), (315.0, 170.0), sekitar.museum_geologi,
     {"length": 114.0, "depth": 20.0, "fence_d": 25.5}),
    ("LMK_MUSEUM_POS", (52.0, 110.5), (0.0, 1.0), (75.0, 118.0), sekitar.museum_pos, {"length": 47.0, "fence_d": 14.6}),
    ("LMK_KIOS_POS_SENTOT", (86.0, 128.9), (0.0, 1.0), (89.0, 127.0), sekitar.kios_pos_polisi, {}),
    ("LMK_MCD_DIPONEGORO", (263.0, 120.0), (0.0, 1.0), (278.0, 125.0), sekitar.mcd_diponegoro, {"length": 30.0, "fence_d": 11.0}),
    ("LMK_KAS_NEGARA", (526.0, 155.5), (0.0, -1.0), (468.0, 160.0), sekitar.kas_negara,
     {"length": 117.0, "house_d": [37.5, 70.5]}),
    ("LMK_RRI_BANDUNG", (660.0, 174.0), (0.0, -1.0), (611.0, 160.0), sekitar.rri_bandung,
     {"length": 98.0, "fence_d": 18.0, "mast": (30.0, -55.0), "mast_h": 60.0}),
    ("LMK_FO_CARGO", (319.0, 115.0), (0.0, 1.0), (347.0, 128.0), sekitar.fo_cargo, {"length": 57.0, "fence_d": 16.5}),
    ("LMK_PTUN_BANDUNG", (400.0, 112.0), (0.0, 1.0), (420.0, 129.0), sekitar.ptun_bandung, {"length": 40.0, "fence_d": 19.0}),
    ("LMK_HEDGE_530", (528.0, 131.0), (0.0, 1.0), (545.0, 129.0), sekitar.hedge_front, {"length": 36.0}),
    ("LMK_OFFICE_BLUE", (590.0, 112.0), (0.0, 1.0), (605.0, 129.0), sekitar.office_blue, {"length": 34.0, "fence_d": 19.0}),
    ("LMK_PUSDAI", (802.5, 192.0), (-0.447, -0.894), (790.0, 185.0), sekitar.pusdai, {"length": 86.0, "depth": 73.0}),
    ("LMK_PUSDAI_FRONT", (850.0, 168.0), (0.0, -1.0), (790.0, 168.0), sekitar.pusdai_frontage,
     {"length": 150.0, "gate_u": [3.0, 19.0], "stalls": []}),   # user 2026-10-09: no club merch stalls (players from every region)
    ("LMK_DINKES_FRONT", (700.0, 143.2), (0.0, 1.0), (760.0, 142.0), sekitar.dinkes_front, {"length": 128.0, "board_u": 70.0}),
    ("LMK_WARUNG_FINISH", (930.0, 167.0), (0.0, -1.0), (900.0, 165.0), brb.warung_row,
     {"length": 44.0, "depth": 4.0, "eave": 2.4, "ridge": 3.0, "banners": [], "trees": [[6.0, "palm"], [30.0, "shade_spreading"]]}),
    ("LMK_ALFAMART", (896.0, 99.0), (-1.0, 0.0), (889.0, 110.0), sekitar.alfamart_supratman, {"length": 22.0, "lot_d": 14.0}),
    ("LMK_GASIBU_EDGE", (35.0, 152.0), (0.0, -1.0), (-5.0, 147.0), sekitar.gasibu_edge,
     {"length": 85.0, "plaza_d": 7.2, "sign_u": 70.0, "tree_rings": [30.0, 55.0], "font_sundanese": FONT_SU}),
]
ALL_TREES = list(F.trees)
GZ = {}
for nm_, A_, N_, gp_, fn_, sp_ in NEIGHBOURS:
    zmax_, zmin_ = frame_levels(A_, N_, sp_.get("length", 20.0), sp_.get("depth", 10.0))
    Fn = brb.Fac(A_, N_, zmax_, name=nm_, lit_pct=30)                 # floor at the highest ground: never sunk
    Fn.zf = ground_c
    Fn.base_drop = (zmin_ - zmax_) - 0.4                               # wall feet reach the lowest ground
    Fn.follow_all = nm_ in ("LMK_PUSDAI_FRONT", "LMK_DINKES_FRONT", "LMK_HEDGE_530", "LMK_WARUNG_FINISH", "LMK_KAS_NEGARA",
                            "LMK_KIOS_POS_SENTOT", "LMK_GASIBU_EDGE")   # frames on the fence / walk line
    Fn.uplights_on = True
    Fn.grime_g = new_geo()
    top_n = fn_(Fn, sp_)
    GZ[nm_] = Fn.gz
    Fn.letters = [(t_, (q_[0], q_[1], q_[2] - Fn.gz + ground_c(q_[0], q_[1])) if q_[2] - Fn.gz < 3.5 else q_, n_, s_, d_, m_, f_)
                  for (t_, q_, n_, s_, d_, m_, f_) in Fn.letters]
    for (txt_, q_, nf_, sz_, dp_, mt_, fo_) in Fn.letters:
        tv_, tf_ = bbc.txt3d(txt_, sz_, dp_, fo_)
        bbc.add(Fn.g, [(q_[0] - nf_[1] * v[0] + nf_[0] * (v[2] + dp_ / 2), q_[1] + nf_[0] * v[0] + nf_[1] * (v[2] + dp_ / 2),
                        q_[2] + v[1]) for v in tv_], tf_, Fn.S(mt_))
    bbc.place(nm_, Fn.g, "BUILDINGS_HIGH", Fn.slots, uv="mixed", props={"source": "R4 survey 2026-10-09", "status": "MODELLED, ESTIMATED",
                                                                        "height_m": top_n})
    if Fn.grime_g["faces"]:
        bbc.place(nm_ + "_GRIME", Fn.grime_g, "BUILDINGS_HIGH", ["grime_decals"], uv="keep", props={"note": "grime decals"})
    F.lights += Fn.lights
    F.int_lights += Fn.int_lights
    ALL_TREES += Fn.trees
    print(f"{nm_}: gz {Fn.gz:.2f}, top {top_n:.1f}, letters {len(Fn.letters)}, trees {len(Fn.trees)}")
def median_span(x):
    """(y0, y1, z) of the paved median strip between the two carriageways at x, found by ray casting the built roads."""
    hits, y = [], 122.0
    while y < 168.0:
        o_, h, nm = Vector((x, y, 300)), None, ""
        for _ in range(12):                                          # skip trees / lamps / signs above the ground
            h = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
            if not h[0]:
                break
            nm = h[4].name
            if nm.startswith(("ROAD", "SIDEWALK", "CURB", "TERRAIN")):
                break
            o_ = h[1] - Vector((0, 0, 0.02))
        hits.append((y, "R" if nm.startswith("ROAD") else ("S" if nm.startswith(("SIDEWALK", "CURB")) else "-"), h[1].z if h[0] else 0))
        y += 0.25
    road = [i for i, (_, k, _) in enumerate(hits) if k == "R"]
    for i0, i1 in zip(road, road[1:]):
        if i1 - i0 > 2 and (i1 - i0) * 0.25 < 14.0:                       # any non-road gap between two carriageways
            return hits[i0][0] + 0.12, hits[i1][0] - 0.12, max(hits[i0][2], hits[i1][2]) + 0.15     # raised kerbed median
    return None


spans = [(x, median_span(x)) for x in range(130, 866, 4)]
spans = [(x, sp_) for x, sp_ in spans if sp_ and sp_[1] - sp_[0] > 0.6]
print(f"MEDIAN spans {len(spans)}, width {min(sp_[1] - sp_[0] for _, sp_ in spans):.1f}..{max(sp_[1] - sp_[0] for _, sp_ in spans):.1f} m")
Fm = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="MEDIAN_PALMS")
n_rm = 0
for o in list(bpy.data.objects):                                # detected shade trees standing in the median: not real
    if o.name.startswith("TREE_"):
        lx, ly = o.matrix_world.translation.x, o.matrix_world.translation.y
        for x_, (y0_, y1_, _) in spans:
            if abs(x_ - lx) <= 2.0 and y0_ - 0.5 <= ly <= y1_ + 0.5:
                bpy.data.objects.remove(o, do_unlink=True)
                n_rm += 1
                break
print(f"MEDIAN detected trees removed {n_rm}")
last_palm = -1e9
for k, (x, (y0, y1, z)) in enumerate(spans):                   # user 2026-10-09: palms sparse, ~25 m apart, not packed
    if x - last_palm >= 25.0 and y1 - y0 > 0.9:
        last_palm = x
        Fm.trees.append(((x, (y0 + y1) / 2, z), "palm", 8.0 + (k // 2) % 3))
ALL_TREES += Fm.trees
print(f"MEDIAN palms {len(Fm.trees)}")
# ---- street dressing (jalan.py): lamps, utility poles + cables, signs, markings, zebras, halte, barriers, houses
import jalan  # noqa: E402


def cast_ground(x, y):
    o_ = Vector((x, y, 300))
    for _ in range(14):
        h = sc.ray_cast(dg, o_, Vector((0, 0, -1)))
        if not h[0]:
            return "", 0.0
        if h[4].name.startswith(("ROAD", "SIDEWALK", "CURB", "TERRAIN", "MEDIAN")):
            return h[4].name, h[1].z
        o_ = h[1] - Vector((0, 0, 0.02))
    return "", 0.0


Fj = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="JALAN")
Fj.gz_at = lambda p_: cast_ground(p_[0], p_[1])[1]
prof = {}
for x in range(-252, 936):
    pr_ = jalan.profile(cast_ground, float(x))
    if pr_:
        prof[x] = pr_
n_lamp = n_pole = n_sign = 0
for x in range(-246, 930, 32):                                           # lamps
    for side_, off in ((-1, 0), (1, 16)):
        xx = x + off
        p_ = prof.get(xx)
        if not p_:
            continue
        if side_ < 0 and p_["walk_s"]:
            y_, z_ = p_["south"] - 0.6, p_["z_s"]
        elif side_ > 0 and p_["walk_n"]:
            y_, z_ = p_["north"] + 0.6, p_["z_n"]
        else:
            continue
        if -70 < xx < 125:
            jalan.lamp_classic(Fj, xx, y_ + side_ * 0.4, z_)
        else:
            jalan.lamp_modern(Fj, xx, y_, z_, -side_)
        n_lamp += 1
poles_s, poles_n = [], []
for x in range(-240, 930, 38):                                           # utility poles + cables
    p_ = prof.get(x)
    if p_ and p_["walk_s"] and not (-60 < x < 70):
        jalan.utility_pole(Fj, x, p_["south"] - 3.2, p_["z_s"])
        poles_s.append((x, p_["south"] - 3.2, p_["z_s"]))
    p2 = prof.get(x + 19)
    if p2 and p2["walk_n"] and (x // 38) % 2 == 0 and not (-90 < x < 70):
        jalan.utility_pole(Fj, x + 19, p2["north"] + 3.2, p2["z_n"])
        poles_n.append((x + 19, p2["north"] + 3.2, p2["z_n"]))
for poles in (poles_s, poles_n):
    for a_, b_ in zip(poles, poles[1:]):
        if b_[0] - a_[0] < 80:
            for k, hz in enumerate((8.4, 7.6, 7.0)):
                jalan.cable(Fj, (a_[0], a_[1] + 0.1 * k, a_[2] + hz), (b_[0], b_[1] + 0.1 * k, b_[2] + hz), sag=0.5 + 0.15 * k)
            n_pole += 1
for a_ in poles_s[::3]:                                                  # cross-road drops to the nearest north pole
    b_ = min(poles_n, key=lambda q: abs(q[0] - a_[0])) if poles_n else None
    if b_ and abs(b_[0] - a_[0]) < 30:
        jalan.cable(Fj, (a_[0], a_[1], a_[2] + 8.0), (b_[0], b_[1], b_[2] + 8.0), sag=0.9)
for x in range(-230, 930, 80):                                           # no-parking plates
    for side_ in (-1, 1):
        p_ = prof.get(x + (0 if side_ < 0 else 40))
        if p_ and (p_["walk_s"] if side_ < 0 else p_["walk_n"]):
            yy = p_["south"] - 0.4 if side_ < 0 else p_["north"] + 0.4
            jalan.round_plate(Fj, p_["x"], yy, p_["z_s"] if side_ < 0 else p_["z_n"], 1.0 if side_ < 0 else -1.0)
            n_sign += 1
n_mark = 0
for x in range(-250, 934):                                               # lane / edge markings, dashes 3 m on 5 m off
    p_, q_ = prof.get(x), prof.get(x + 1)
    if not p_ or not q_ or len(p_["runs"]) != len(q_["runs"]):
        continue
    for ra, rb in zip(p_["runs"], q_["runs"]):
        wa = ra[1] - ra[0]
        if wa > 16.0 or abs(wa - (rb[1] - rb[0])) > 0.6:
            continue
        za = ra[2] + 0.012
        lines = [(0.3, True), (wa - 0.3, True)]
        if wa > 10.0:
            lines += [(wa / 2, False), (wa / 4, False), (wa * 3 / 4, False)]
        elif wa > 5.0:
            lines += [(wa / 2, False)]
        for off, solid in lines:
            if solid or (x % 8) < 3:
                t = off / wa
                y0m = ra[0] + (ra[1] - ra[0]) * t
                y1m = rb[0] + (rb[1] - rb[0]) * t
                jalan.marking_quad(Fj, x, y0m, x + 1, y1m, 0.15 if solid else 0.12, za)
                n_mark += 1
for zx in (-214, -180, -20, 31, 115, 239, 317, 549, 725, 763):         # zebra crossings (OSM crossing nodes)
    p_ = prof.get(zx)
    if not p_:
        continue
    for r_ in p_["runs"]:
        y_ = r_[0] + 0.5
        while y_ < r_[1] - 0.6:
            jalan.marking_quad(Fj, zx - 1.5, y_ + 0.25, zx + 1.5, y_ + 0.25, 0.5, r_[2] + 0.013)
            y_ += 1.0
    for side_ in (-1, 1):
        if p_["walk_s"] if side_ < 0 else p_["walk_n"]:
            jalan.round_plate(Fj, zx + 2.2, (p_["south"] - 0.4) if side_ < 0 else (p_["north"] + 0.4),
                              p_["z_s"] if side_ < 0 else p_["z_n"], 1.0 if side_ < 0 else -1.0, kind="crossing")
for (hx_, hy_) in ((136, 148), (160, 126), (266, 132), (606, 161), (604, 140), (-149, 112), (-127, 141)):   # halte
    p_ = prof.get(hx_)
    if not p_:
        continue
    north_ = hy_ > jalan.road_y(hx_)
    if north_ and p_["walk_n"]:
        jalan.halte(Fj, hx_, p_["north"] + 1.2, p_["z_n"], -1)
    elif not north_ and p_["walk_s"]:
        jalan.halte(Fj, hx_, p_["south"] - 1.2, p_["z_s"], 1)
SIDE = json.load(open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "roads", "side_streets_osm.geojson"), encoding="utf-8"))
KX_, KY_ = 111320 * math.cos(math.radians(-6.9024715)), 110574.0
n_bar = 0
for f_ in SIDE["features"]:                                              # water barriers ~14 m into every side street
    if f_["properties"]["id"] == "OSM_318490797":                       # Jl. Pusdai along the mosque: open (mosque access)
        continue
    pts_ = [((lo - 107.6187018) * KX_, (la + 6.9024715) * KY_) for lo, la in f_["geometry"]["coordinates"]]
    if abs(pts_[0][1] - jalan.road_y(pts_[0][0])) > abs(pts_[-1][1] - jalan.road_y(pts_[-1][0])):
        pts_ = pts_[::-1]
    acc, tgt = 0.0, (66.0 if f_["properties"].get("name") == "Jalan Supratman" else 14.0)   # Supratman: past Alfamart
    for a_, b_ in zip(pts_, pts_[1:]):
        L_ = math.dist(a_, b_)
        if acc + L_ >= tgt:
            t_ = (tgt - acc) / L_
            cx_, cy_ = a_[0] + (b_[0] - a_[0]) * t_, a_[1] + (b_[1] - a_[1]) * t_
            ang_ = math.atan2(b_[1] - a_[1], b_[0] - a_[0]) + math.pi / 2
            for k in range(-4, 5):
                px_, py_ = cx_ + math.cos(ang_) * k * 1.25, cy_ + math.sin(ang_) * k * 1.25
                nm_, z_ = cast_ground(px_, py_)
                if nm_.startswith(("ROAD", "SIDEWALK", "CURB")):
                    jalan.water_barrier(Fj, px_, py_, z_, ang_, "paint_orange" if k % 2 else "barrier_paint_white")
                    n_bar += 1
            break
        acc += L_
# ---- drivable forecourts (user 2026-10-09: public places a car can enter - McD, shops, the mosque - not government
# buildings): kerb + sidewalk cut, a ramp from the road to the lot, and the lot itself as PAVED_ physics (1PAVED_ in AC)
import bmesh  # noqa: E402

DRIVEWAYS = [   # id, x0, x1, side (-1 south / +1 north of the road), lot inner edge y, landmark for the lot level, material
    ("MCD", 276.0, 292.0, -1, 120.5, "LMK_MCD_DIPONEGORO", "asphalt"),
    ("FO_CARGO", 322.0, 374.0, -1, 115.5, "LMK_FO_CARGO", "sidewalk_andesite"),
]


def cut_walk(x0, x1, ya, yb):
    """Delete sidewalk / kerb faces whose centre lies in the box (driveway mouth)."""
    n = 0
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.startswith(("SIDEWALK", "CURB")):
            continue
        mw = o.matrix_world
        bm = bmesh.new()
        bm.from_mesh(o.data)
        dead = [f for f in bm.faces if x0 <= (mw @ f.calc_center_median()).x <= x1 and ya <= (mw @ f.calc_center_median()).y <= yb]
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="FACES")
            bm.to_mesh(o.data)
            o.data.update()
            n += len(dead)
        bm.free()
    return n


for did, x0, x1, side_, y_in, lmk, mat_ in DRIVEWAYS:
    pm = prof.get(int((x0 + x1) / 2))
    if not pm:
        print("DRIVEWAY", did, "no road profile")
        continue
    kerb = pm["south"] if side_ < 0 else pm["north"]
    z_road = pm["z"]
    z_lot = GZ.get(lmk, z_road) + 0.06
    ya, yb = (y_in, kerb + 0.05) if side_ < 0 else (kerb - 0.05, y_in)
    n_cut = 0
    Fd = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="DRIVE_" + did)
    g = Fd.g
    ramp = 3.5                                                                   # ramp length from the kerb line
    back = kerb + side_ * corridor.WALK_W
    ys = [back, back + side_ * ramp, y_in]
    zs = [z_road + corridor.KERB_H, z_lot, z_lot]
    for (ya_, za_), (yb_, zb_) in zip(zip(ys, zs), zip(ys[1:], zs[1:])):
        b0 = len(g["verts"])
        g["verts"] += [(x0, ya_, za_), (x1, ya_, za_), (x1, yb_, zb_), (x0, yb_, zb_)]
        g["uvs"] += [(x0 / 2, ya_ / 2), (x1 / 2, ya_ / 2), (x1 / 2, yb_ / 2), (x0 / 2, yb_ / 2)]
        g["faces"].append((b0, b0 + 1, b0 + 2, b0 + 3) if side_ > 0 else (b0 + 3, b0 + 2, b0 + 1, b0))
        g["material_indices"].append(Fd.S(mat_))
    bbc.place("PAVED_DRIVE_" + did, g, "BUILDINGS_HIGH", Fd.slots, uv="keep",
              props={"note": "drivable forecourt (AC physics 1PAVED_)", "status": "ESTIMATED from Street View 2024"})
    print(f"DRIVEWAY {did}: kerb y {kerb:.1f}, road z {z_road:.2f} -> lot z {z_lot:.2f}, {n_cut} walk faces cut")
# Alfamart lot = drivable (user: public places a car can enter)
ga_ = GZ.get("LMK_ALFAMART", 0.0)
Fa = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="DRIVE_ALFAMART")
b0_ = len(Fa.g["verts"])
Fa.g["verts"] += [(881.0, 98.0, ga_ + 0.04), (896.0, 98.0, ga_ + 0.04), (896.0, 122.0, ga_ + 0.04), (881.0, 122.0, ga_ + 0.04)]
Fa.g["uvs"] += [(0, 0), (1, 0), (1, 1), (0, 1)]
Fa.g["faces"].append((b0_, b0_ + 1, b0_ + 2, b0_ + 3))
Fa.g["material_indices"].append(Fa.S("sidewalk_andesite"))
bbc.place("PAVED_DRIVE_ALFAMART", Fa.g, "BUILDINGS_HIGH", Fa.slots, uv="keep", props={"note": "drivable Alfamart lot"})
# Gedung Sate plaza apron: drivable asphalt from the walk to the steps (one grid, follows the ground)
Fgs = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="DRIVE_GEDUNG_SATE")
ys_ = [14.0 + FENCE_D - 7.0 + k * 1.0 for k in range(9)]                            # steps -> fence line
xs_ = [-11.0 + k * 2.0 for k in range(20)]
for y0_, y1_ in zip(ys_, ys_[1:]):
    for x0_, x1_ in zip(xs_, xs_[1:]):
        b0_ = len(Fgs.g["verts"])
        Fgs.g["verts"] += [(x0_, y0_, ground_c(x0_, y0_) + 0.06), (x1_, y0_, ground_c(x1_, y0_) + 0.06),
                           (x1_, y1_, ground_c(x1_, y1_) + 0.06), (x0_, y1_, ground_c(x0_, y1_) + 0.06)]
        Fgs.g["uvs"] += [(x0_ / 3, y0_ / 3), (x1_ / 3, y0_ / 3), (x1_ / 3, y1_ / 3), (x0_ / 3, y1_ / 3)]
        Fgs.g["faces"].append((b0_, b0_ + 1, b0_ + 2, b0_ + 3))
        Fgs.g["material_indices"].append(Fgs.S("asphalt"))
bbc.place("PAVED_DRIVE_GEDUNG_SATE", Fgs.g, "BUILDINGS_HIGH", Fgs.slots, uv="keep", props={"note": "Gedung Sate plaza apron"})
bbc.place("JALAN_DRESSING", Fj.g, "BUILDINGS_HIGH", Fj.slots, uv="mixed", props={"note": "jalan.py street dressing"})


def _cross(o_, a_, b_):
    return (a_[0] - o_[0]) * (b_[1] - o_[1]) - (a_[1] - o_[1]) * (b_[0] - o_[0])


Fh = brb.Fac((0.0, 0.0), (0.0, 1.0), 0.0, name="HOUSES")
Fh.gz_at = lambda p_: cast_ground(p_[0], p_[1])[1]
n_house = 0
for o in list(bpy.data.objects):                                          # generic upgrade of the remaining OSM boxes
    if o.name not in bpy.data.objects or not (o.type == "MESH" and o.name.startswith("BLD_") and "grime" not in o.name.lower()):
        continue
    vs_ = [o.matrix_world @ v.co for v in o.data.vertices]
    if not vs_:
        continue
    cx_, cy_ = sum(v.x for v in vs_) / len(vs_), sum(v.y for v in vs_) / len(vs_)
    if abs(cy_ - jalan.road_y(cx_)) > 75 or not (-300 < cx_ < 960):
        continue
    xy_ = sorted({(round(v.x, 2), round(v.y, 2)) for v in vs_})
    lo_, hi_ = [], []
    for p_ in xy_:
        while len(lo_) >= 2 and _cross(lo_[-2], lo_[-1], p_) <= 0:
            lo_.pop()
        lo_.append(p_)
    for p_ in reversed(xy_):
        while len(hi_) >= 2 and _cross(hi_[-2], hi_[-1], p_) <= 0:
            hi_.pop()
        hi_.append(p_)
    hull_ = lo_[:-1] + hi_[:-1]
    h_ = max(v.z for v in vs_) - min(v.z for v in vs_)
    jalan.generic_house(Fh, hull_, h_, zlib.crc32(o.name.encode()) % 97)
    base_ = o.name.split(".")[0]
    for o2 in [x_ for x_ in bpy.data.objects if x_.name.startswith(base_)]:
        bpy.data.objects.remove(o2, do_unlink=True)
    n_house += 1
bbc.place("HOUSES_GENERIC", Fh.g, "BUILDINGS_HIGH", Fh.slots, uv="mixed", props={"note": "generic houses replacing OSM boxes"})
print(f"JALAN lamps {n_lamp}, cable spans {n_pole}, signs {n_sign}, marking pieces {n_mark}, barriers {n_bar}, houses {n_house}")
# ---- trees: never on the carriageway (user 2026-10-09). Trees whose trunk stands on the road band are moved onto the
# nearest walk (1.3 m behind the kerb); trees on a side-street road are dropped; every tree sits on the real ground.
CC_ = CORR["corridor"]


def tree_fix(x, y):
    """(x, y) or None (drop)."""
    if corridor.X0 < x < corridor.X1:
        ks_, kn_ = CC_.kerb_s(x), CC_.kerb_n(x)
        m_ = CC_.median(x)
        c_ = CC_.centre(x)
        if ks_ - 0.6 < y < kn_ + 0.6:
            if m_ > 1.2 and abs(y - c_) < m_ / 2 - 0.4:
                return (x, y)                                          # inside the grass median: allowed (palms)
            return (x, ks_ - 1.3) if (y - ks_) < (kn_ - y) else (x, kn_ + 1.3)
    nm_, _ = cast_ground(x, y)
    if nm_.startswith("ROAD"):
        return None
    return (x, y)


n_mv = n_drop = 0
groups = {}
for o in list(bpy.data.objects):
    if o.name.startswith("TREE_T"):
        groups.setdefault("_".join(o.name.split("_")[:2]), []).append(o)
for key_, objs in groups.items():
    lx, ly = objs[0].matrix_world.translation.x, objs[0].matrix_world.translation.y
    r_ = tree_fix(lx, ly)
    if r_ is None:
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
        n_drop += 1
        continue
    if r_ != (lx, ly):
        n_mv += 1
    gz_ = cast_ground(r_[0], r_[1])[1]
    for o in objs:
        o.location.x, o.location.y = r_[0], r_[1]
        o.location.z = gz_
fixed = []
for (q_, preset_, h_) in ALL_TREES:
    r_ = tree_fix(q_[0], q_[1])
    if r_ is None:
        n_drop += 1
        continue
    if r_ != (q_[0], q_[1]):
        n_mv += 1
    gq = cast_ground(r_[0], r_[1])[1]
    fixed.append(((r_[0], r_[1], gq if abs(q_[2] - gq) < 2.0 or r_ != (q_[0], q_[1]) else q_[2]), preset_, h_))
ALL_TREES = fixed
print(f"TREES moved off the road {n_mv}, dropped {n_drop}")
json.dump([{"xyz": list(q_), "preset": p_, "h": h_} for (q_, p_, h_) in ALL_TREES],
          open(os.path.join(OUT, "trees.json"), "w"), indent=0)                 # CSP trees for export_sate.py
F.trees = ALL_TREES
print(f"GEDUNG SATE gz {gz:.2f}, top {top:.1f} m, {len(F.lights)} floodlights, {len(F.int_lights)} point lights, "
      f"{len(F.trees)} palms, {len(F.shrubs)} shrubs")
prev = bpy.data.collections.new("PREVIEW_HELPERS")
sc.collection.children.link(prev)
for k, (q, preset, h) in enumerate(F.trees):                     # palms: trunk + crown cone (preview only)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=h, location=(q[0], q[1], q[2] + h / 2))
    t = bpy.context.active_object
    t.name = f"PREVIEW_PALM_{k}"
    bpy.ops.mesh.primitive_cone_add(radius1=3.5, depth=2.5, location=(q[0], q[1], q[2] + h))
    c = bpy.context.active_object
    c.name = f"PREVIEW_PALM_CROWN_{k}"
    c.data.materials.append(bbc.mat("leaf_green"))
    for o in (t, c):
        for cl in o.users_collection:
            cl.objects.unlink(o)
        prev.objects.link(o)
night = bpy.data.collections.new("PREVIEW_NIGHT_LIGHTS")
sc.collection.children.link(night)
for k, q in enumerate(F.int_lights):
    L = bpy.data.lights.new(f"gs_int_{k}", "POINT"); L.energy = 120; L.color = (1.0, 0.85, 0.6)
    o = bpy.data.objects.new(f"gs_int_{k}", L); o.location = q; night.objects.link(o)
for k, q in enumerate(F.lights):                                  # floodlights aimed at the front (south)
    L = bpy.data.lights.new(f"gs_flood_{k}", "SPOT"); L.energy = 6000; L.color = (1.0, 0.9, 0.75); L.spot_size = math.radians(70)
    o = bpy.data.objects.new(f"gs_flood_{k}", L); o.location = q
    o.rotation_euler = (Vector((0, -1.0, 0.75))).to_track_quat("-Z", "Y").to_euler()
    night.objects.link(o)

if "noviews" not in args:
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
    sun = bpy.data.objects.new("PREVIEW_SUN", bpy.data.lights.new("PREVIEW_SUN", "SUN"))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(42), 0, math.radians(200))
    sc.collection.objects.link(sun)
    for o in bpy.data.objects:
        if o.name.startswith("DEBUG"):
            o.hide_render = True
    cam = bpy.data.objects.new("PREVIEW_CAM", bpy.data.cameras.new("PREVIEW_CAM"))
    cam.data.clip_end = 3000
    sc.collection.objects.link(cam)
    sc.camera = cam
    VIEWS = [("gs_gate", (8, 126), (8, 20, 12), 1.6, 26), ("gs_front_close", (-20, 60), (20, 14, 9), 1.7, 28),
             ("gs_loggia", (-6, 32), (-14, 14, 6), 1.7, 30), ("gs_porch", (21, 40), (14, 18, 5), 1.7, 30),
             ("gs_letters", (-12, 120), (-22, 108, 1.5), 1.6, 30), ("gs_path", (8, 96), (8, 20, 8), 1.7, 26), ("gs_flag", (14, 52), (-2, 36, 15), 1.7, 34),
             ("gs_tower", (8, 45), (8, 8, 26), 1.7, 30), ("gs_road_west", (-120, 125), (10, 60, 10), 1.6, 32),
             ("gs_bird", (95, 160), (8, 0, 0), 55.0, 26),
             ("nb_geologi", (300, 146), (318, 185, 6), 1.6, 26), ("nb_geologi_sign", (300, 150.5), (303, 157, 1.6), 1.6, 30), ("nb_geologi_door", (315, 158), (315, 182, 4), 1.6, 28),
             ("nb_pos", (78, 132), (72, 108, 6), 1.6, 26), ("nb_kios", (100, 136), (89, 127, 2), 1.6, 30),
             ("md_mcd", (270, 137), (282, 118, 4), 1.6, 28), ("dr_mcd", (284, 136), (284, 112, 1), 1.6, 30), ("alfamart", (874, 104), (900, 112, 2.5), 1.6, 28), ("dr_pusdai", (839, 158), (839, 200, 2), 1.6, 30), ("md_kas", (470, 149), (468, 195, 5), 1.6, 26),
             ("sr_ptun", (420, 139), (420, 128, 2), 1.6, 28), ("sr_cargo", (345, 138), (347, 115, 5), 1.6, 26),
             ("sr_office", (606, 140), (606, 112, 8), 1.6, 26),
             ("pd_front", (760, 150), (790, 210, 8), 1.6, 26), ("pd_finish", (830, 152), (900, 175, 6), 1.6, 26),
             ("pd_stalls", (785, 163.5), (760, 167, 1.2), 1.6, 26), ("pd_dinkes", (745, 147), (770, 143, 1.5), 1.6, 26),
             ("st_cables", (380, 139), (470, 143, 7), 1.6, 28), ("st_zebra", (705, 150), (725, 148, 0.5), 1.6, 28),
             ("st_start", (-230, 125), (-120, 128, 2), 1.6, 28), ("st_barrier", (60, 130), (66, 160, 1), 1.6, 28),
             ("st_houses", (900, 158), (930, 130, 4), 1.6, 26),
             ("md_rri", (600, 151), (615, 175, 6), 1.6, 26), ("md_median", (300, 146), (420, 148, 3), 1.6, 30),
             ("nb_gasibu", (-30, 132), (-36, 152, 1.5), 1.6, 24), ("nb_road_east", (40, 131), (200, 140, 3), 1.6, 30)]
    for name, (x, y), (tx, ty, tz), hgt, lens in VIEWS:
        gzc = ground(x, y)
        cam.location = (x, y, gzc + hgt)
        cam.data.lens = lens
        d = Vector((tx, ty, gz + tz)) - cam.location
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        for mode in ("day", "night") if name in ("gs_gate", "gs_tower", "gs_road_west", "gs_letters", "nb_geologi", "nb_gasibu") else ("day",):
            n = mode == "night"
            night.hide_render = not n
            sun.hide_render = n
            bg.inputs["Strength"].default_value = 0.015 if n else 0.45
            sc.render.filepath = os.path.join(OUT, f"{name}_{mode}.png")
            bpy.ops.render.render(write_still=True)
            print("wrote", name, mode)
    night.hide_render = False
    sun.hide_render = False
    bg.inputs["Strength"].default_value = 0.45
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "r4_landmarks.blend"))
print("saved", os.path.join(OUT, "r4_landmarks.blend"))
