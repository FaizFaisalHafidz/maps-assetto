"""
preview_scene.py: look at the built Braga / SPBU scene in Blender (day or night) without exporting to AC.

Approximates what Assetto Corsa + CSP will show:
  - CSP point / spot lights (street lamps, SPBU canopy spots + aisle fills, tugu uplights) become Blender lights,
  - night emissives from data/braga_crossing/ac_track_braga.json become material emission,
  - optional: the Asia Afrika map (output/phase5_test.blend) is LINKED in as context (roads, terrain, buildings, trees),
  - preset cameras PREVIEW_CAM_* (SPBU, Tamblong row, hotel, crossing, tugu).
Nothing is saved; run it again to switch day / night.

GUI (recommended):
    1. Open output/braga_crossing/bandung_braga_crossing_R4.blend
    2. Scripting tab > Text > Open > scripts/tools/preview_scene.py, set MODE below, Run Script (Alt+P)
    3. 3D viewport: Z > Rendered (live preview), or Numpad 0 for the active camera, F12 for a still
Command line (stills of every preset camera -> output/preview_renders/<cam>_<mode>.png):
    D:\\Blender\\blender.exe -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/preview_scene.py -- night render
"""
import json
import math
import os
import sys

import bpy
import mathutils

MODE = "night"            # "day" or "night" (command line: -- day / -- night)
WITH_AA = True            # link the Asia Afrika map in as context (slower viewport)
SUN_ELEVATION_DEG = 55.0  # day only
EMISSION_SCALE = 12.0     # AC ksEmissive value -> Blender emission strength
POINT_W, SPOT_W = 120.0, 220.0   # CSP light intensity -> Blender watts (approximation)

CAMS = {  # name: ((x, y, eye_m), (look_x, look_y, look_up_m), hfov_deg)
    "SPBU_STREET": ((352.0, 104.0, 1.6), (326.0, 124.0, 1.2), 75),
    "SPBU_PUMPS": ((320.5, 121.2, 1.4), (326.0, 123.5, 1.0), 70),
    "SPBU_OFFICE": ((322.0, 113.0, 1.6), (305.0, 128.0, 2.0), 75),
    "SPBU_ENDURO": ((337.9, 116.0, 1.6), (338.0, 124.0, 1.4), 60),
    "TAMBLONG_ROW": ((338.0, 118.0, 1.6), (366.0, 128.0, 3.5), 80),
    "TAMBLONG_FACADES": ((347.0, 112.0, 1.6), (362.0, 121.0, 5.5), 75),
    "TAMBLONG_B_CLOSE": ((354.0, 113.0, 4.0), (361.0, 116.0, 5.8), 50),
    "SPBU_PYLON": ((345.0, 98.0, 1.6), (342.7, 111.4, 5.2), 55),
    "SPBU_PYLON_LOT": ((337.0, 124.0, 1.6), (342.7, 111.4, 4.8), 55),
    "NARIPAN_EXIT_LOW": ((316.5, 104.8, 1.0), (316.0, 116.0, 0.6), 75),
    "SPACE_BILLBOARD": ((330.0, 99.0, 1.6), (290.0, 108.0, 6.0), 60),
    "CAFE1994_STREET": ((393.0, 87.0, 1.6), (396.0, 105.0, 3.2), 70),
    "CAFE1994_INSIDE": ((396.1, 99.5, 1.6), (396.9, 109.5, 2.4), 80),
    "CAFE1994_HELMETS": ((394.5, 101.9, 1.5), (390.0, 104.7, 1.6), 75),
    "SPBU_ENTRANCE": ((353.0, 109.0, 1.6), (343.0, 118.5, 0.6), 70),
    "NARIPAN_EXIT": ((319.0, 101.8, 1.5), (316.0, 111.0, 0.4), 70),
    "HOTEL_NARIPAN": ((352.0, 104.0, 1.6), (318.0, 88.0, 4.0), 75),
    "CROSSING_N": ((1.0, 700.0, 1.6), (0.0, 640.0, 3.0), 55),
    "TUGU_SOUTH": ((-6.9, 553.6, 1.6), (15.0, 520.0, 5.0), 60),
    "VIADUCT_FROM_BRAGA": ((-11.0, 641.5, 1.6), (-90.0, 650.0, 0.0), 70),
    "VIADUCT_MID": ((-95.0, 647.0, 1.6), (-175.0, 656.0, -3.0), 70),
    "VIADUK_UNDER": ((-171.0, 632.0, 1.6), (-168.0, 700.0, 1.5), 70),
    "VIADUK_SIDE": ((-150.0, 752.0, 1.6), (-180.0, 672.0, 1.0), 60),
    "PERINTIS_BEND": ((-100.0, 779.0, 1.6), (-165.0, 740.0, -2.0), 70),
    "AERIAL_VIADUCT": ((-60.0, 560.0, 90.0), (-160.0, 700.0, 0.0), 60),
    "ROW_YELLOW_WIDE": ((-8.0, 640.0, 1.6), (12.0, 610.0, 7.0), 70),
    "ROW_YELLOW_FRONT": ((-6.0, 616.0, 1.6), (7.0, 615.0, 7.5), 85),
    "ROW_CCB_VENETIAN": ((-8.0, 589.0, 1.6), (7.0, 587.0, 10.0), 85),
    "ROW_MOMOYO_CK": ((-7.0, 563.0, 1.6), (7.0, 560.0, 4.0), 85),
    "ROW_HERITAGE": ((6.0, 576.0, 1.6), (-11.0, 568.0, 5.0), 80),
    "ROW_INDISCHE": ((2.0, 541.0, 1.6), (-8.0, 508.0, 5.0), 60),
    "CK_TERRACE": ((1.0, 553.0, 1.6), (7.5, 558.0, 1.4), 80),
    "JUNCTION_SOUTH_VIEW": ((1.0, 556.0, 1.6), (-4.0, 505.0, 4.5), 78),
    "INDISCHE_CORNER": ((9.0, 523.0, 1.6), (-4.0, 507.0, 4.2), 65),
    "TUGU_TENT": ((-8.0, 533.0, 1.6), (12.0, 524.0, 3.0), 62),
    "TENT_CLOSE": ((-6.0, 543.0, 1.7), (2.9, 536.6, 2.3), 58),
    "VIADUK_RIVER": ((-183.0, 640.0, 1.7), (-186.0, 690.0, 0.5), 75),
    # 2026-10-06 Braga Culture checks
    "SUNIARAJA_TURN": ((-12.0, 532.0, 1.6), (-60.0, 542.0, 0.0), 70),
    "SUNIARAJA_VALLEY": ((-90.0, 552.0, 1.6), (-150.0, 590.0, -3.0), 70),
    "SUNIARAJA_PERINTIS": ((-138.0, 578.0, 1.6), (-165.0, 625.0, 0.0), 70),
    "PERINTIS_E_LEFT": ((-125.0, 768.0, 1.6), (-60.0, 788.0, 0.0), 70),
    "CK_FRONT": ((-5.0, 556.0, 1.6), (5.9, 556.5, 1.6), 75),
    "CK_GLASS": ((1.5, 552.0, 1.5), (9.0, 556.0, 1.2), 70),
    "HAVANA": ((-170.0, 641.0, 1.6), (-168.5, 650.0, 1.4), 55),
    "BRAGA_CULTURE": ((-4.0, 600.0, 1.6), (2.0, 545.0, 4.0), 70),
    "BRAGA_S_FROM_LEMBONG": ((12.0, 502.0, 1.6), (40.0, 390.0, 3.0), 70),
    "BRAGA_S_PERMAI": ((32.0, 410.0, 1.6), (48.0, 385.0, 2.5), 75),
    "BRAGA_S_WEST_ROW": ((30.0, 420.0, 1.6), (16.0, 460.0, 3.0), 75),
    "BRAGA_S_SUKI": ((20.0, 432.0, 1.6), (31.0, 446.0, 3.0), 75),
}


def _script_path():
    f = os.path.abspath(__file__)
    if os.path.isfile(f):
        return f
    for t in bpy.data.texts:
        p = bpy.path.abspath(t.filepath) if t.filepath else ""
        if p and os.path.basename(p) == os.path.basename(__file__) and os.path.isfile(p):
            return p
    raise RuntimeError("open this script from disk in the Text Editor (Text > Open)")


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_script_path())))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if "day" in ARGS or "night" in ARGS:
    MODE = "day" if "day" in ARGS else "night"
if "noaa" in ARGS:
    WITH_AA = False
CFG = json.load(open(os.path.join(ROOT, "data", "braga_crossing", "ac_track_braga.json"), encoding="utf-8"))
sc = bpy.context.scene


def coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
    return c


def clear(name):
    c = bpy.data.collections.get(name)
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)


def link_aa():
    c = coll("PREVIEW_AA_MAP")
    if c.objects:
        return
    path = os.path.join(ROOT, "output", "phase5_test.blend")
    skip = ("DEBUG", "COLLISION", "1WALL", "PREVIEW")
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.objects = [n for n in src.objects if not n.startswith(skip) and not n.endswith(("_LOD1", "_LOD2"))]
    for o in dst.objects:
        if o is not None and o.type in ("MESH", "CURVE", "FONT"):
            c.objects.link(o)
    print(f"PREVIEW linked {len(c.objects)} Asia Afrika objects")


def rgbi(s):
    v = [float(x) for x in s.split(",")]
    return v[:3], (v[3] if len(v) > 3 else 1.0)


def add_light(c, name, xyz, color, intensity, rng, spot=0.0):
    kind = "SPOT" if spot else "POINT"
    ld = bpy.data.lights.new(name, kind)
    ld.color = color
    ld.energy = intensity * (SPOT_W if spot else POINT_W)
    ld.shadow_soft_size = 0.15
    if hasattr(ld, "use_shadow"):
        ld.use_shadow = spot > 0                # point lamps without shadows: EEVEE shadow pool stays small
    if hasattr(ld, "use_custom_distance"):
        ld.use_custom_distance = True
        ld.cutoff_distance = rng * 1.5
    if spot:
        ld.spot_size = math.radians(min(spot, 175.0))
        ld.spot_blend = 0.75
    o = bpy.data.objects.new(name, ld)
    o.location = xyz
    c.objects.link(o)                       # spots point down (-Z) by default, like the CSP DIRECTION 0,-1,0


def night_lights():
    c = coll("PREVIEW_LIGHTS")
    lamp = CFG["ext"]["lights"]["lamp"]
    lc, li = rgbi(lamp["color"])
    n = 0
    for o in list(sc.objects):              # every lamp head (Braga + linked AA): centre of its lamp-glass faces
        if o.type != "MESH" or not o.data.materials:
            continue
        glass = [i for i, m in enumerate(o.data.materials) if m and m.name in ("MAT_lamp_glass", "MAT_lantern_glass_warm")]
        if not glass or o.name.startswith(("TRAIN", "XING")):
            continue
        cs = [o.matrix_world @ p.center for p in o.data.polygons if p.material_index in glass]
        if not cs:
            continue
        ctr = sum(cs, mathutils.Vector()) / len(cs)
        add_light(c, f"PREVIEW_LAMP_{n:03d}", ctr + mathutils.Vector((0, 0, lamp.get("offset_z", 0.0))), lc, li, lamp["range"])
        n += 1
    flood = CFG["ext"]["lights"].get("flood", {"color": "1, 0.93, 0.8, 4", "range": 9, "fade_at": 250})
    for o in list(sc.objects):
        if not o.get("csp_lights"):
            continue
        cf = json.loads(o["csp_light_cfg"]) if o.get("csp_light_cfg") else flood
        col, it = rgbi(cf["color"])
        for k, p in enumerate(json.loads(o["csp_lights"])):
            add_light(c, f"PREVIEW_{o.name}_{k}", p, col, it, cf["range"], cf.get("spot", 0))
            n += 1
    print(f"PREVIEW night lights: {n}")


def set_emission(on):
    for adj in CFG["ext"]["night_emissive"]:
        col, val = rgbi(adj["value"])
        for mn in adj["materials"]:
            m = bpy.data.materials.get(mn)
            if m is None or m.library is not None or not m.node_tree:
                continue
            bsdf = next((nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            ec = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
            es = bsdf.inputs.get("Emission Strength")
            if es is None:
                continue
            base = bsdf.inputs["Base Color"]
            for l in list(ec.links):
                m.node_tree.links.remove(l)
            if on:
                if base.is_linked:                       # emissive x texture (signs keep their lettering)
                    m.node_tree.links.new(base.links[0].from_socket, ec)
                else:
                    ec.default_value = (*[c / 255.0 for c in col], 1.0)
                es.default_value = val * EMISSION_SCALE
            else:
                es.default_value = 0.0


def world(night):
    w = sc.world or bpy.data.worlds.new("PREVIEW_WORLD")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_WORLD":
            nt.nodes.remove(nd)
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_WORLD")
    bg = nt.nodes.new("ShaderNodeBackground")
    if night:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.028, 1.0)
        bg.inputs["Strength"].default_value = 1.0
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        if hasattr(sky, "sun_disc"):
            sky.sun_disc = False
        if hasattr(sky, "sun_elevation"):
            sky.sun_elevation = math.radians(SUN_ELEVATION_DEG)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.12
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    c = coll("PREVIEW_LIGHTS")
    sd = bpy.data.lights.new("PREVIEW_SUN", "SUN")
    sd.energy = 0.03 if night else 4.5
    sd.color = (0.6, 0.7, 1.0) if night else (1.0, 0.97, 0.92)
    sd.angle = math.radians(0.6)
    so = bpy.data.objects.new("PREVIEW_SUN", sd)
    el, az = math.radians(SUN_ELEVATION_DEG if not night else 40.0), math.radians(110.0)
    d = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
    so.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), d[2]), 0.0, math.atan2(d[1], d[0]) + math.pi / 2)
    c.objects.link(so)


def ground_z(x, y, dg):
    """Lowest surface under (x, y): skips canopies / roofs above the ground."""
    z, low = 300.0, None
    for _ in range(80):                                     # trees have many leaf layers
        hit = sc.ray_cast(dg, mathutils.Vector((x, y, z)), mathutils.Vector((0, 0, -1)))
        if not hit[0]:
            break
        low = hit[1].z
        z = low - 0.05
    return low if low is not None else 3.0


def cameras():
    c = coll("PREVIEW_CAMS")
    dg = bpy.context.evaluated_depsgraph_get()
    first = None
    for name, ((x, y, eye), (lx, ly, lz), fov) in CAMS.items():
        cd = bpy.data.cameras.new("PREVIEW_CAM_" + name)
        cd.lens = 18.0 / math.tan(math.radians(fov) / 2)
        cd.clip_end = 3000.0
        o = bpy.data.objects.new("PREVIEW_CAM_" + name, cd)
        c.objects.link(o)
        z = ground_z(x, y, dg) + eye
        zl = ground_z(lx, ly, dg) + lz
        dx, dy, dz = lx - x, ly - y, zl - z
        o.location = (x, y, z)
        o.rotation_euler = (math.atan2(math.hypot(dx, dy), -dz), 0.0, math.atan2(dy, dx) - math.pi / 2)
        first = first or o
    sc.camera = first


def render_settings():
    sc.render.engine = "BLENDER_EEVEE"
    for attr, val in (("taa_render_samples", 48), ("taa_samples", 16), ("use_raytracing", True), ("use_shadows", True)):
        if hasattr(sc.eevee, attr):
            setattr(sc.eevee, attr, val)
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    sc.view_settings.exposure = 1.0 if MODE == "night" else 0.0
    try:
        sc.eevee.shadow_pool_size = "1024"      # many SPBU lamps: avoids "Shadow buffer full"
    except (AttributeError, TypeError):
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900


def shrink_textures(px):
    """EEVEE (RTX 2060, 6 GB) crashes in MaterialModule::end_sync once ~100 textured materials are on screen
    (2026-10-06). Downscale images in memory only (the blend is never saved by this script)."""
    n = 0
    for im in bpy.data.images:
        w, h = im.size[:]
        if max(w, h) > px:
            f = px / max(w, h)
            im.scale(max(1, int(w * f)), max(1, int(h * f)))
            n += 1
    print(f"PREVIEW textures > {px} px downscaled: {n}")


def main():
    tex = [int(x.split("=", 1)[1]) for x in ARGS if x.startswith("tex=")]
    shrink_textures(tex[0] if tex else 1024)
    for name in ("PREVIEW_LIGHTS", "PREVIEW_CAMS"):
        clear(name)
    for o in list(sc.objects):                 # build-time preview helpers would double the light
        if o.name.startswith(("PREVIEW_SUN", "PROXY_")):
            bpy.data.objects.remove(o, do_unlink=True)
    if WITH_AA:
        link_aa()
    world(MODE == "night")
    set_emission(MODE == "night")
    if MODE == "night":
        night_lights()
    cameras()
    render_settings()
    print(f"PREVIEW ready: mode={MODE}, cameras: " + ", ".join("PREVIEW_CAM_" + k for k in CAMS))
    if "render" in ARGS:
        out = os.path.join(ROOT, "output", "preview_renders")
        os.makedirs(out, exist_ok=True)
        only = [x.split("=", 1)[1].split(",") for x in ARGS if x.startswith("cams=")]
        for name in (only[0] if only else CAMS):
            sc.camera = bpy.data.objects["PREVIEW_CAM_" + name]
            sc.render.filepath = os.path.join(out, f"{name}_{MODE}.png")
            bpy.ops.render.render(write_still=True)
        print(f"PREVIEW renders in {out}")


main()
