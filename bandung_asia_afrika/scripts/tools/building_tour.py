"""One still per building along the 1994 route (SPBU Naripan -> 1994 Coffee), from the opposite walk.

Run AFTER preview_scene.py in the same Blender call (AA link, sky / night lights, render settings):
  Blender -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/preview_scene.py \
          --python scripts/tools/building_tour.py -- day|night [res=1280x720] [only=IDX,IDX]
Out: output/preview_renders/tour/NN_<name>_<mode>.png
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in ARGS if "=" in a}
MODE = "night" if "night" in ARGS else "day"
sc = bpy.context.scene
NARIPAN = [(300, 108), (316, 105), (343, 101), (355, 99), (366, 96), (412, 88), (421, 86), (536, 62), (641, 43)]

# hand-placed shots: name -> (eye xy, target xyz, fov)
FIXED = {
    "SPBU_NARIPAN": ((314.0, 100.5), (330.0, 124.0, 4.0), 72),
    "SPBU_KANTOR": ((333.0, 118.0), (310.0, 127.0, 4.0), 72),
    "HOTEL_THE_NARIPAN": ((300.0, 104.0), (296.0, 130.0, 6.0), 75),
    "HOTEL_KOLONIAL_NARIPAN": ((322.0, 107.0), (306.0, 90.0, 5.0), 75),
    "SUDUT_TAMBLONG": ((352.0, 101.0), (368.0, 112.0, 7.0), 75),
    "CAFE_1994": ((574.0, 52.0), (577.0, 70.0, 3.0), 75),
}
# street lots in route order: (shot name, object)
LOTS = [("TAMBLONG_IDP", "BRAGA_ROW_SRT_IDP"), ("SUDUT_A_UTARA", "BRAGA_ROW_NRP_CORNER_A_SIDE"),
        ("ACC", "BRAGA_ROW_SRT_ACC"), ("BIOTEST", "BRAGA_ROW_NRP_BIOTEST"), ("WARUNG_SELATAN", "BRAGA_ROW_SRT_WARUNG_W"),
        ("FRIGIA_AC", "BRAGA_ROW_NRP_FRIGIA_AC"), ("BARA", "BRAGA_ROW_SRT_BARA"), ("KOPI_KLEPON", "BRAGA_ROW_NRP_KOPI_KLEPON"),
        ("GEDUNG_PARKIR", "BRAGA_ROW_NRP_CARPARK"), ("RUMAH_MERAH", "BRAGA_ROW_SRT_HOUSE_RED"), ("N49", "BRAGA_ROW_NRP_N49"),
        ("DIETGO", "BRAGA_ROW_SRT_DIETGO"), ("RUMAH_PAGAR_ABU", "BRAGA_ROW_NRP_HOUSE_GREY_GATE"),
        ("LATTICE", "BRAGA_ROW_SRT_LATTICE"), ("KIOS_BENGKEL", "BRAGA_ROW_NRP_KIOSK_WORKSHOP"),
        ("RUMAH_GRAFITI", "BRAGA_ROW_SRT_HOUSE_GRAFFITI"), ("BARBER", "BRAGA_ROW_NRP_BARBER_STB"),
        ("CITRA_GRIYA", "BRAGA_ROW_SRT_CITRA_GRIYA"), ("KACA_GELAP", "BRAGA_ROW_SRT_GLASS_DARK"),
        ("RUMAH_PANGGUNG", "BRAGA_ROW_NRP_RAISED_HOUSE"), ("DUNIA", "BRAGA_ROW_SRT_DUNIA")]
ORDER = ["SPBU_NARIPAN", "SPBU_KANTOR", "HOTEL_THE_NARIPAN", "HOTEL_KOLONIAL_NARIPAN", "SUDUT_TAMBLONG"]

dg = bpy.context.evaluated_depsgraph_get()


def ground(x, y):
    o = Vector((x, y, 80.0))
    for _ in range(25):                        # first upward-facing hit below 30 m (skips canopies, trees)
        h = sc.ray_cast(dg, o, Vector((0, 0, -1)))
        if not h[0]:
            return 2.5
        if h[2].z > 0.7 and h[1].z < 30 and not h[4].name.startswith(("TREE", "SPBU_CANOPY", "CAFE1994_ROOF")):
            return h[1].z
        o = h[1] - Vector((0, 0, 0.01))
    return 2.5


def on_road(x, y):
    best = None
    for a, b in zip(NARIPAN, NARIPAN[1:]):
        L = math.dist(a, b)
        t = ((b[0] - a[0]), (b[1] - a[1]))
        s = max(0.0, min(1.0, ((x - a[0]) * t[0] + (y - a[1]) * t[1]) / (L * L)))
        p = (a[0] + t[0] * s, a[1] + t[1] * s)
        d = math.dist(p, (x, y))
        if best is None or d < best[0]:
            best = (d, p, (t[0] / L, t[1] / L))
    return best[1], best[2]


shots = []
for k in ORDER:
    shots.append((k,) + FIXED[k])
for name, obj in LOTS:
    o = bpy.data.objects[obj]
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    cx, cy = sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8
    w = max(v.x for v in bb) - min(v.x for v in bb)
    h = max(v.z for v in bb) - min(v.z for v in bb)
    p, t = on_road(cx, cy)
    n = (cx - p[0], cy - p[1])
    nl = math.hypot(*n) or 1.0
    n = (n[0] / nl, n[1] / nl)                 # road -> building
    back = 3.0 + 0.25 * w                      # step back along the road (east-going) for a 3/4 view
    eye = (p[0] - n[0] * 6.5 - t[0] * back, p[1] - n[1] * 6.5 - t[1] * back)
    tgt = (p[0] + n[0] * 9.0, p[1] + n[1] * 9.0, min(h, 14.0) * 0.42)
    shots.append((name, eye, tgt, 78 if w > 30 else 72))
shots.append(("CAFE_1994",) + FIXED["CAFE_1994"])

cd = bpy.data.cameras.new("TOUR_CAM")
cd.clip_end = 3000.0
cam = bpy.data.objects.new("TOUR_CAM", cd)
sc.collection.objects.link(cam)
sc.camera = cam
RX, RY = (int(v) for v in opt.get("res", "1280x720").split("x"))
sc.render.resolution_x, sc.render.resolution_y = RX, RY
sc.eevee.taa_render_samples = int(opt.get("samples", 24))
out = os.path.join(ROOT, "output", "preview_renders", "tour")
os.makedirs(out, exist_ok=True)
only = {int(v) for v in opt["only"].split(",")} if "only" in opt else None
todo = [(i, s_) for i, s_ in enumerate(shots, 1) if not only or i in only]
for f, (i, (name, (x, y), (lx, ly, lz), fov)) in enumerate(todo, 1):     # one animation render: a still render per
    z = ground(x, y) + 1.65                                              # shot re-syncs the whole scene (~2.5 min)
    zl = z - 1.65 + lz                                                   # target height above the EYE ground (roofs)
    dx, dy, dz = lx - x, ly - y, zl - z
    cd.lens = 18.0 / math.tan(math.radians(fov) / 2)
    cam.location = (x, y, z)
    cam.rotation_euler = (math.atan2(math.hypot(dx, dy), -dz), 0.0, math.atan2(dy, dx) - math.pi / 2)
    for d_, path in ((cd, "lens"), (cam, "location"), (cam, "rotation_euler")):
        d_.keyframe_insert(path, frame=f)
for fc in list(cam.animation_data.action.fcurves) + list(cd.animation_data.action.fcurves) if hasattr(cam.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points:
        kp.interpolation = "CONSTANT"
sc.frame_start, sc.frame_end = 1, len(todo)
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = os.path.join(out, "tmp_")
bpy.ops.render.render(animation=True)
for f, (i, s_) in enumerate(todo, 1):
    os.replace(os.path.join(out, f"tmp_{f:04d}.png"), os.path.join(out, f"{i:02d}_{s_[0]}_{MODE}.png"))
print(f"TOUR done: {len(todo)} shots")
