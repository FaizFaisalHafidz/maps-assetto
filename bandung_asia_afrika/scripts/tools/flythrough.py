"""Drive-through video of the 1994 route: SPBU pumps -> Tamblong exit -> Jl. Naripan east -> 1994 Coffee.

Run AFTER preview_scene.py in the same Blender call (it sets up the AA link, sky and render settings):
  Blender -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/preview_scene.py \
          --python scripts/tools/flythrough.py -- day [fps=24] [res=1280x720] [samples=16] [frames=a-b] [step=n]
Frames -> output/flythrough/f_####.png (join with ffmpeg). Camera: driver eye 1.35 m, looks ~14 m ahead.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in ARGS if "=" in a}
FPS = int(opt.get("fps", 24))
RX, RY = (int(v) for v in opt.get("res", "1280x720").split("x"))
sc = bpy.context.scene

SP = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "spbu_naripan.json"), encoding="utf-8"))
LO, UE = SP["lot"]["origin"], SP["lot"]["u_end"]
Lu = math.dist(LO, UE)
LU = ((UE[0] - LO[0]) / Lu, (UE[1] - LO[1]) / Lu)
LV = (-LU[1], LU[0])
lw = lambda u, v: (LO[0] + LU[0] * u + LV[0] * v, LO[1] + LU[1] * u + LV[1] * v)

# (x, y, speed m/s): pit -> lot exit (Tamblong, one-way south) -> left onto Naripan (eastbound lane) -> 1994 Coffee
NARIPAN = [(366, 96), (412, 88), (421, 86), (536, 62), (641, 43)]          # OSM w819699381 reversed (west -> east)


def lane(pts, off):
    out = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        L = math.dist(a, b)
        tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        out.append((p[0] + ty * off, p[1] - tx * off))                     # right of travel
    return out


KEY = ([(*lw(25.5, 12.5), 0.0), (*lw(31.0, 12.5), 3.5), (*lw(38.0, 12.3), 4.0), (*lw(42.5, 11.5), 4.0),
        (351.5, 117.5, 4.5), (353.2, 111.0, 5.5), (353.4, 104.5, 5.0), (357.0, 99.0, 5.0)]
       + [(x, y, 9.0) for x, y in lane(NARIPAN[:4], 2.6)[:3]]
       + [(500.0, 66.6, 9.0), (548.0, 56.5, 6.0), (560.0, 54.2, 2.5), (566.0, 53.0, 0.0)])
CAFE = (575.0, 66.0)                                                     # look at the 1994 Coffee front at the end


def catmull(P, n=24):
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in range(3)))
    out.append(P[-1])
    return out


dense = catmull(KEY)
dg = bpy.context.evaluated_depsgraph_get()
GROUND = ("ROAD", "SIDEWALK", "SPBU_PAD", "TERRAIN", "CURB", "JUNCTION", "CROSSING", "NARIPAN_ROAD", "AA_")


def ground(x, y):
    o = Vector((x, y, 60.0))
    for _ in range(20):
        h = sc.ray_cast(dg, o, Vector((0, 0, -1)))
        if not h[0]:
            return None
        n = h[4].name
        if any(g in n for g in GROUND) and h[2].z > 0.7:
            return h[1].z
        o = h[1] - Vector((0, 0, 0.002))
    return None


# arc length + per-frame positions from the speed profile (speeds eased between keys, v >= 0.6 m/s while moving)
pts = [(p[0], p[1]) for p in dense]
spd = [max(0.0, p[2]) for p in dense]
s_acc = [0.0]
for a, b in zip(pts, pts[1:]):
    s_acc.append(s_acc[-1] + math.dist(a, b))
total = s_acc[-1]
pos, s, i = [], 0.0, 0
dt = 1.0 / FPS
while s < total - 0.05:
    while i < len(s_acc) - 2 and s_acc[i + 1] < s:
        i += 1
    f = (s - s_acc[i]) / max(1e-6, s_acc[i + 1] - s_acc[i])
    v = max(0.8, spd[i] + (spd[i + 1] - spd[i]) * f)
    pos.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f, s))
    s += v * dt
hold = int(2.5 * FPS)                                                    # final pause, turning to the cafe
n_move = len(pos)


def at_s(sq):
    sq = min(total, sq)
    j = max(0, min(len(s_acc) - 2, next((k for k in range(len(s_acc) - 1) if s_acc[k + 1] >= sq), len(s_acc) - 2)))
    f = (sq - s_acc[j]) / max(1e-6, s_acc[j + 1] - s_acc[j])
    return (pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f)


cd = bpy.data.cameras.new("FLY_CAM")
cd.lens = 18.0 / math.tan(math.radians(72) / 2)
cd.clip_end = 3000.0
cam = bpy.data.objects.new("FLY_CAM", cd)
sc.collection.objects.link(cam)
sc.camera = cam
zprev = None
yaw_prev = None
for fr in range(n_move + hold):
    x, y, s_ = pos[min(fr, n_move - 1)]
    zg = ground(x, y)
    zg = zg if zg is not None else (zprev if zprev is not None else 2.5)
    zprev = zg if zprev is None else zprev + (zg - zprev) * 0.35             # damp kerb / pad steps
    ax, ay = at_s(s_ + 14.0)
    yaw = math.atan2(ay - y, ax - x)
    if fr >= n_move - 3 * FPS:                                           # last metres + hold: turn to the cafe
        w = min(1.0, (fr - (n_move - 3 * FPS)) / (3 * FPS + hold * 0.6))
        w = w * w * (3 - 2 * w)
        yc = math.atan2(CAFE[1] - y, CAFE[0] - x)
        d = (yc - yaw + math.pi) % (2 * math.pi) - math.pi
        yaw += d * w
    if yaw_prev is not None:                                             # smooth heading
        d = (yaw - yaw_prev + math.pi) % (2 * math.pi) - math.pi
        yaw = yaw_prev + d * 0.25
    yaw_prev = yaw
    cam.location = (x, y, zprev + 1.35)
    cam.rotation_euler = (math.radians(86.0), 0.0, yaw - math.pi / 2)
    cam.keyframe_insert("location", frame=fr + 1)
    cam.keyframe_insert("rotation_euler", frame=fr + 1)

sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y = RX, RY
if hasattr(sc.eevee, "taa_render_samples"):
    sc.eevee.taa_render_samples = int(opt.get("samples", 16))
sc.render.image_settings.file_format = "PNG"
out = os.path.join(ROOT, "output", "flythrough")
os.makedirs(out, exist_ok=True)
sc.render.filepath = os.path.join(out, "f_")
a_, b_ = (int(v) for v in opt.get("frames", f"1-{n_move + hold}").split("-"))
sc.frame_start, sc.frame_end = a_, b_
sc.frame_step = int(opt.get("step", 1))
print(f"FLY path {total:.0f} m, {n_move + hold} frames ({(n_move + hold) / FPS:.1f} s), rendering {a_}-{b_}")
if "norender" not in ARGS:
    bpy.ops.render.render(animation=True)
print("FLY done")
