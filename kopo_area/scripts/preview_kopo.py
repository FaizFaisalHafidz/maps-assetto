"""
preview_kopo.py: day / night stills of the Kopo build from cameras placed like the Street View references
(data/streetview/gt/*.jpg). Night = toll_gate.NIGHT_EMISSIVE on the materials + toll_gate.lights() as Blender lamps,
the same data the CSP ext_config uses. Nothing is saved.

    blender -b output/kopo_area.blend --python scripts/preview_kopo.py -- day|night [CAM ...] [tex=512]
-> output/preview/<CAM>_<mode>.png
Without -b (GUI) it only sets up the sky / lights / cameras PREVIEW_CAM_*: viewport Z > Rendered, Numpad 0 = camera,
Ctrl+Numpad 0 on another PREVIEW_CAM_* to switch. Do not save the blend (a rebuild overwrites it anyway).
"""
import math
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import toll_gate as tg  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = "night" if "night" in ARGS else "day"
EMISSION_SCALE = 12.0                # AC ksEmissive value -> Blender emission strength (as Braga preview_scene.py)
LIGHT_W = 150.0                      # CSP intensity 1 at range 10 m -> Blender W (approximation, tune by eye)
# gate frame (a = right of travel, s = along travel from the booth line, z): eye, look-at, horizontal fov
CAMS = {
    "GT_A": ((-5.0, -68.0, 1.6), (0.0, 0.0, 4.0), 75),         # a.jpg: approach, plaza + canopy ahead
    "GT_Z1": ((1.5, -40.0, 1.6), (0.0, 0.0, 5.0), 50),        # z1.jpg: canopy front, lane signals, frames right
    "GT_Z3": ((-1.6, -14.0, 1.6), (-1.6, 0.0, 4.5), 80),      # z3.jpg: lane mouth, islands, ISI ULANG, soffit
    "GT_Z4": ((-1.6, -1.0, 1.4), (-1.6, 30.0, 1.6), 80),      # z4.jpg: in the lane under the canopy, looking out
    "GT_Z5": ((4.0, 14.0, 2.2), (4.0, -30.0, 3.0), 80),       # z5.jpg: downstream, looking back at the frames
    "GT1_26F": ((-2.0, -40.0, 1.8), (0.0, 0.0, 5.5), 70),       # gt1_2026/front_40: canopy front 2026
    "GT1_26B": ((-4.0, 30.0, 2.0), (0.0, 0.0, 6.0), 75),        # g.jpg / back.jpg: downstream face, INFO TOL panel
    # GT Kopo 2 (entry) frame, SV 2026 data/streetview/gt2
    "GT2_P07": ((-1.5, -38.0, 2.0), (0.0, 0.0, 4.5), 75, "GT2"),   # p07_ahead: entry link, canopy ahead, fence right
    "GT2_P12": ((0.0, -28.0, 2.0), (0.0, 0.0, 5.5), 70, "GT2"),    # p12_canopy: canopy front
    "GT2_P13": ((-1.0, 36.0, 2.2), (0.0, 0.0, 3.5), 80, "GT2"),    # p13_back: past the gate looking back
}


def gate_frame(name="GT1"):
    o = next(x for x in bpy.data.objects if x.get("gate_cfg") == name)
    c, t = tuple(o["gate_c"]), tuple(o["gate_t"])
    n = (t[1], -t[0])
    return lambda a, s, z: (c[0] + n[0] * a + t[0] * s, c[1] + n[1] * a + t[1] * s, z)


def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def world(night):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("PREVIEW_WORLD")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_WORLD":
            nt.nodes.remove(nd)
    bg = nt.nodes.new("ShaderNodeBackground")
    if night:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.028, 1.0)
    else:                                                        # hazy Bandung sky (references: grey-white overcast)
        bg.inputs["Color"].default_value = (0.62, 0.66, 0.72, 1.0)
        bg.inputs["Strength"].default_value = 0.9
    nt.links.new(bg.outputs["Background"], next(nd for nd in nt.nodes if nd.type == "OUTPUT_WORLD").inputs["Surface"])
    sd = bpy.data.lights.new("PREVIEW_SUN", "SUN")
    sd.energy, sd.color, sd.angle = (0.03, (0.6, 0.7, 1.0), 0.01) if night else (3.0, (1.0, 0.97, 0.92), math.radians(3))
    so = bpy.data.objects.new("PREVIEW_SUN", sd)
    so.rotation_euler = (math.radians(35), 0.0, math.radians(40))
    coll("PREVIEW_LIGHTS").objects.link(so)


def set_emission():
    for mn, (col, val) in tg.NIGHT_EMISSIVE.items():
        m = bpy.data.materials.get(mn)
        if not m or not m.node_tree:
            continue
        b = next((nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if b is None:
            continue
        ec = b.inputs.get("Emission Color")
        base = b.inputs["Base Color"]
        if base.is_linked:                                       # emissive x texture (signs keep their faces)
            m.node_tree.links.new(base.links[0].from_socket, ec)
        else:
            ec.default_value = (*[x / 255.0 for x in col], 1.0)
        b.inputs["Emission Strength"].default_value = val * EMISSION_SCALE


def lamps(P):
    c = coll("PREVIEW_LIGHTS")
    lights = [(gate_frame(o["gate_cfg"]), L) for o in bpy.data.objects if "gate_cfg" in o
              for L in tg.lights(getattr(tg, o["gate_cfg"]))]
    for k, (P, L) in enumerate(lights):
        ld = bpy.data.lights.new(f"L{k}", "SPOT" if L["spot"] else "POINT")
        ld.color = L["color"][:3]
        ld.energy = L["color"][3] * LIGHT_W * (L["range"] / 10.0) ** 2
        ld.shadow_soft_size = 0.1
        ld.use_shadow = L["range"] > 15                             # street lamps only: keeps the EEVEE shadow pool small
        if L["spot"]:
            ld.spot_size, ld.spot_blend = math.radians(L["spot"]), 0.8
        o = bpy.data.objects.new(f"L{k}", ld)
        o.location = P(*L["p"])
        c.objects.link(o)                                        # spots point down (-Z), like CSP DIRECTION 0,-1,0


def render(P):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    for attr, val in (("taa_render_samples", 32), ("use_raytracing", True), ("use_shadows", True)):
        if hasattr(sc.eevee, attr):
            setattr(sc.eevee, attr, val)
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = 1.0 if MODE == "night" else 0.0
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    out = os.path.join(ROOT, "output", "preview")
    os.makedirs(out, exist_ok=True)
    names = [a for a in ARGS if a in CAMS] or list(CAMS)
    for name in names:
        (a, s, z), (la, ls, lz), fov, *gn = CAMS[name]
        P = gate_frame(*gn)
        cd = bpy.data.cameras.new("PREVIEW_CAM_" + name)
        cd.sensor_width, cd.clip_end = 36.0, 3000.0
        cd.lens = 18.0 / math.tan(math.radians(fov) / 2)
        o = bpy.data.objects.new("PREVIEW_CAM_" + name, cd)
        coll("PREVIEW_CAMS").objects.link(o)
        p, q = P(a, s, z), P(la, ls, lz)
        dx, dy, dz = q[0] - p[0], q[1] - p[1], q[2] - p[2]
        o.location = p
        o.rotation_euler = (math.atan2(math.hypot(dx, dy), -dz), 0.0, math.atan2(dy, dx) - math.pi / 2)
        sc.camera = o
        if not bpy.app.background:                               # GUI: cameras only, the user looks around
            continue
        sc.render.filepath = os.path.join(out, f"{name}_{MODE}.png")
        bpy.ops.render.render(write_still=True)
        print("PREVIEW", sc.render.filepath)
    if not bpy.app.background:
        sc.camera = bpy.data.objects["PREVIEW_CAM_" + names[0]]


def main():
    px = next((int(a[4:]) for a in ARGS if a.startswith("tex=")), 1024)
    for im in bpy.data.images:
        w, h = im.size[:]
        if max(w, h) > px:
            im.scale(max(1, w * px // max(w, h)), max(1, h * px // max(w, h)))
    P = gate_frame()
    world(MODE == "night")
    if MODE == "night":
        set_emission()
        lamps(P)
    render(P)


main()
