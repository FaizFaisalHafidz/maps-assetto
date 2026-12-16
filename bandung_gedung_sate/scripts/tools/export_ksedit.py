"""
export_ksedit.py — Export the built map as FBX for Assetto Corsa's ksEditor.

Run on a built .blend (never saves it):
    blender --background output/phase5_test.blend --python scripts/tools/export_ksedit.py -- [--lod0-only]

What it does on the in-memory copy:
  * drops DEBUG collections, the default "Collection" (and with --lod0-only the *_FAR_LODS collections)
  * triangulates every mesh
  * bakes the material tile size into the UVs (AC has no mapping node; meshes carry metre UVs,
    materials store uv_tile_u_m / uv_tile_v_m)
  * gives untextured materials a tiny solid-colour texture (AC shaders need txDiffuse)
  * copies all textures to output/ac_export/texture/ and exports output/ac_export/bandung_asia_afrika.fbx
    (Y up, -Z forward, metres) with relative texture paths
  * writes output/ac_export/ksedit_materials.txt: suggested AC shader / flags per material
"""

import json
import os
import shutil
import sys

import bmesh
import bpy
import mathutils

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from texture_generator import write_png  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(ROOT, "output", "ac_export")
TEX = os.path.join(OUT, "texture")
FBX_NAME = TRACK_CFG["track_id"] + ".fbx" if "TRACK_CFG" in globals() else "bandung_gedung_sate.fbx"
TRACK_CFG = json.load(open(os.path.join(ROOT, "data", "ac_track.json"), encoding="utf-8"))
TRACK_DIR = os.path.join(ROOT, "output", "ac_track", TRACK_CFG["track_id"])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ac_track_package as pkg  # noqa: E402


def skip_collection(name):
    if name.startswith("DEBUG") or name == "Collection":
        return True
    if name.startswith("VEGETATION") and TRACK_CFG["csp_trees"]["enabled"]:   # CSP draws the trees
        return True
    return name.endswith("_FAR_LODS") and "--lod0-only" in ARGS


MAX_CORNERS = 60000     # ksEditor refuses meshes > 65536 vertices; FBX gives ~1 vertex per face corner


def compact_slots(me):
    """Keep only the material slots used by faces (persistence SUBn = slot order)."""
    used_idx = sorted({p.material_index for p in me.polygons})
    if used_idx and used_idx != list(range(len(me.materials))):
        mats_used = [me.materials[i] if i < len(me.materials) else None for i in used_idx]
        remap = {old: new for new, old in enumerate(used_idx)}
        idx = [remap[p.material_index] for p in me.polygons]
        me.materials.clear()
        for mt in mats_used:
            me.materials.append(mt)
        me.polygons.foreach_set("material_index", idx)


def split_mesh_object(o):
    """Split a triangulated mesh into spatially compact parts of <= MAX_CORNERS face corners.
    Parts keep the transform, collections, materials and custom properties; named <name>_P<n>."""
    me = o.data
    tris = sorted(range(len(me.polygons)), key=lambda i: tuple(me.polygons[i].center)[:2])
    per = MAX_CORNERS // 3
    parts = []
    for k in range(0, len(tris), per):
        chunk = set(tris[k:k + per])
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in chunk], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        part_me = me.copy()
        bm.to_mesh(part_me)
        bm.free()
        compact_slots(part_me)
        p = bpy.data.objects.new(f"{o.name}_P{len(parts)}", part_me)
        p.matrix_world = o.matrix_world.copy()
        for key in o.keys():
            p[key] = o[key]
        for c in o.users_collection:
            c.objects.link(p)
        parts.append(p)
    return parts


METAL = {"pole_metal", "gold", "copper_lantern", "metal_dark", "metal_lamp_paint"}
GLASS = {"window_glass", "glass_curtain_blue", "lamp_glass", "lantern_glass_warm"}


def material_setup(mat, spec):
    """(shader, alphablend, alphatest, depthmode, vars {name: (float1, float3)}, resources [(name, file)])."""
    key = mat.name[4:] if mat.name.startswith("MAT_") else mat.name
    nt = mat.node_tree
    albedo = normal = None
    for n in nt.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            links = [l for s in n.outputs for l in s.links]
            if any(l.to_node.type == "NORMAL_MAP" for l in links):
                normal = os.path.basename(n.image.filepath)
            elif any(l.to_node.type == "BSDF_PRINCIPLED" and l.to_socket.name == "Base Color" for l in links):
                albedo = os.path.basename(n.image.filepath)
    amb, dif, spe, exp = 0.45, 0.4, 0.05, 10.0
    if key in METAL:
        spe, exp = 0.35, 40.0
    if key in GLASS:
        amb, dif, spe, exp = 0.3, 0.2, 0.7, 80.0
    if spec.get("ac_light"):                                      # per-material override [amb, dif, spec, exp]
        amb, dif, spe, exp = spec["ac_light"]
    emissive = (0.0, 0.0, 0.0)
    if spec.get("emission_strength"):
        rgb = [c / 255.0 for c in spec.get("base_rgb", (255, 255, 255))]
        emissive = tuple(round(c * 0.4, 3) for c in rgb)            # faint daytime glow
    blend, test, depth, shader = 0, 0, 0, "ksPerPixel"
    res = [("txDiffuse", albedo or "NULL")]
    if spec.get("invisible"):                                     # collision only: never drawn
        blend, depth, amb, dif, spe = 1, 2, 0.0, 0.0, 0.0
    elif spec.get("alpha_clip"):
        shader, test, spe = "ksPerPixelAT", 1, 0.0
        amb, dif = 0.5, 0.35
    elif spec.get("alpha_blend"):
        blend, depth, spe = 1, 1, 0.0                                 # decal: blend, no depth write
    elif normal:
        shader = "ksPerPixelNM"
        res.append(("txNormal", normal))
    variables = {"ksAmbient": (amb, None), "ksDiffuse": (dif, None), "ksSpecular": (spe, None),
                 "ksSpecularEXP": (exp, None), "ksEmissive": (0.0, emissive), "ksAlphaRef": (0.0, None)}
    if spec.get("ac_shader"):                                     # e.g. reflective glass, ksFlags (waving cloth)
        shader = spec["ac_shader"]
    for k_, v_ in spec.get("ac_vars", {}).items():                # extra shader variables, e.g. ksFlags frequency / distortion
        variables[k_] = (float(v_), None)
    if spec.get("ac_fresnel"):
        fc, fe, fm = spec["ac_fresnel"]
        variables.update({"fresnelC": (fc, None), "fresnelEXP": (fe, None), "fresnelMaxLevel": (fm, None)})
    return shader, blend, test, depth, variables, res


def write_persistence(path, fbx_path, keep, catalog):
    """ksEditor persistence (<model>.fbx.ini): material shaders / values / textures and per-node flags.
    Format read from a file saved by ksEditor itself (VERSION=4)."""
    import datetime
    import hashlib
    fbx_name = os.path.basename(fbx_path)
    mats = sorted({s.material for o in keep for s in o.material_slots if s.material}, key=lambda m: m.name)
    lines = ["[HEADER]", "VERSION=4", "DLC_KEY=0", "USERNAME=",
             "DATE=" + datetime.datetime.now().strftime("%m/%d/%Y %I:%M:%S %p").lstrip("0"),
             "MD5_HASH=" + hashlib.md5(open(fbx_path, "rb").read()).hexdigest(), "",
             "[MATERIAL_LIST]", f"COUNT={len(mats)}", ""]
    for i, mat in enumerate(mats):
        key = mat.name[4:] if mat.name.startswith("MAT_") else mat.name
        shader, blend, test, depth, variables, res = material_setup(mat, catalog.get(key, {}))
        lines += [f"[MATERIAL_{i}]", f"NAME={mat.name}", f"SHADER={shader}", f"ALPHABLEND={blend}",
                  f"ALPHATEST={test}", f"DEPTHMODE={depth}", f"VARCOUNT={len(variables)}"]
        for k, (name, (f1, f3)) in enumerate(variables.items()):
            f3 = f3 or (0, 0, 0)
            lines += [f"VAR_{k}_NAME={name}", f"VAR_{k}_FLOAT1={f1:g}", f"VAR_{k}_FLOAT2=0,0",
                      f"VAR_{k}_FLOAT3={f3[0]:g},{f3[1]:g},{f3[2]:g}", f"VAR_{k}_FLOAT4=0,0,0,0"]
        lines.append(f"RESCOUNT={len(res)}")
        for k, (name, tex) in enumerate(res):
            lines += [f"RES_{k}_NAME={name}", f"RES_{k}_SLOT={k}", f"RES_{k}_TEXTURE={tex}"]
        lines.append("")
    base = f"model_FBX: {fbx_name}"
    lines += [f"[{base}]", "ACTIVE=1", "PRIORITY=0", ""]
    for o in keep:
        hidden = bool(o.get("ac_invisible"))                # collision only
        lod_in, lod_out = float(o.get("lod_in_m", 0.0)), float(o.get("lod_out_m", 0.0))
        if "--lod0-only" in ARGS:                         # no far LODs exported: LOD0 never fades in, but small
            lod_in = 0.0                                  # props / lamps are still culled far away (FPS)
            lod_out = max(lod_out, 120.0) if lod_out > 0 else 0.0
        lines += [f"[{base}_{o.name}]", "ACTIVE=1", "PRIORITY=0", ""]
        n_mat = len(o.data.materials)
        subs = [f"{o.name}_{o.name}"] if n_mat <= 1 else [f"{o.name}_{o.name}_SUB{k}" for k in range(n_mat)]
        for k, sub in enumerate(subs):
            # transparency per sub-mesh (= per material): one glass slot used to flag the whole object, so walls,
            # shelves and roofs sharing an object with glass were drawn see-through and without shadows
            m_ = o.data.materials[k] if k < n_mat else None
            key_ = m_.name[4:] if m_ and m_.name.startswith("MAT_") else (m_.name if m_ else "")
            decal = bool(o.get("ac_alpha_blend")) and bool(catalog.get(key_, {}).get("alpha_blend") or catalog.get(key_, {}).get("decal"))
            lines += [f"[{base}_{sub}]", "ACTIVE=1", "PRIORITY=0", "VISIBLE=1",
                      f"TRANSPARENT={1 if decal else 0}", f"CAST_SHADOWS={0 if decal or hidden else 1}",
                      f"LOD_IN={lod_in:g}", f"LOD_OUT={lod_out:g}", f"RENDERABLE={0 if hidden else 1}", ""]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    return len(mats)


MERGE_CELL_M = 80.0


def merge_by_cell(keep):
    """Fewer draw calls: join meshes that share physics prefix, render flags and an 80 m grid cell.
    Physics prefixes (1ROAD_, 1WALL_ ...) and the per-node flags written to the persistence file stay valid."""
    groups = {}
    for o in keep:
        phys = o.name.split("_")[0] if o.name[:1] == "1" else "VIS"
        c = sum((o.matrix_world @ mathutils.Vector(v) for v in o.bound_box), mathutils.Vector()) / 8.0
        key = (phys, bool(o.get("ac_alpha_blend")), bool(o.get("ac_invisible")), bool(o.visible_shadow),
               round(float(o.get("lod_out_m", 0.0))), int(c.x // MERGE_CELL_M), int(c.y // MERGE_CELL_M))
        groups.setdefault(key, []).append(o)
    out = []
    for n, (key, objs) in enumerate(sorted(groups.items(), key=lambda kv: str(kv[0]))):
        if len(objs) == 1:
            out.append(objs[0])
            continue
        act = objs[0]
        act.data = act.data.copy()                         # never join into a shared (instanced) mesh
        with bpy.context.temp_override(active_object=act, object=act, selected_objects=objs,
                                       selected_editable_objects=objs):
            bpy.ops.object.join()
        phys = key[0]
        act.name = (f"{phys}_M{n:04d}" if phys != "VIS" else f"M{n:04d}")
        out.append(act)
    print(f"EXPORT merged {len(keep)} objects into {len(out)} ({MERGE_CELL_M:.0f} m cells)")
    return out


def main():
    catalog_all = json.load(open(os.path.join(ROOT, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
    os.makedirs(TEX, exist_ok=True)
    inputs = pkg.collect_inputs(TRACK_CFG)
    keep, removed = [], 0
    for o in list(bpy.data.objects):
        colls = [c.name for c in o.users_collection]
        if o.type != "MESH" or not colls or any(skip_collection(c) for c in colls):
            bpy.data.objects.remove(o)
            removed += 1
        else:
            keep.append(o)
    print(f"EXPORT objects kept {len(keep)}, removed {removed}")
    library = {m.name[4:]: m for m in bpy.data.materials if m.name.startswith("MAT_")}
    for name in ("collision_invisible",):                     # unused materials are not saved in the .blend
        if name not in library:
            import material_generator
            library[name] = material_generator.build_material(name, catalog_all[name], os.path.join(ROOT, "assets", "textures"))
    keep += pkg.add_track_objects(TRACK_CFG, inputs, keep, library, print)
    if "--no-merge" not in ARGS:
        keep = merge_by_cell(keep)

    # --- meshes: own copy per object (instanced meshes lose their materials in ksEditor),
    #     only the material slots really used, triangulated, tile size baked into the UVs ---
    big = []
    for o in keep:
        me = o.data = o.data.copy()
        compact_slots(me)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        uv = me.uv_layers.active.data
        for poly in me.polygons:
            mat = me.materials[poly.material_index] if poly.material_index < len(me.materials) else None
            if mat is None:
                continue
            su = 1.0 / float(mat.get("uv_tile_u_m", 1.0) or 1.0)
            sv = 1.0 / float(mat.get("uv_tile_v_m", 1.0) or 1.0)
            if su == 1.0 and sv == 1.0:
                continue
            for li in poly.loop_indices:
                u, v = uv[li].uv
                uv[li].uv = (u * su, v * sv)
        if len(me.loops) > MAX_CORNERS:                    # FBX splits vertices per face corner
            big.append(o)
    for o in big:
        parts = split_mesh_object(o)
        keep.remove(o)
        keep.extend(parts)
        print(f"EXPORT split {o.name if o.name else '?'} into {len(parts)} part(s)")
        bpy.data.objects.remove(o)

    # --- materials: solid textures for untextured ones, copy every image ---
    notes = []
    catalog = json.load(open(os.path.join(ROOT, "data", "materials", "material_catalog.json"), encoding="utf-8"))["materials"]
    used = {s.material for o in keep for s in o.material_slots if s.material}
    for mat in sorted(used, key=lambda m: m.name):
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None) if nt else None
        if bsdf is None:
            continue
        base = bsdf.inputs["Base Color"]
        if not base.is_linked:                              # untextured -> 4 x 4 solid texture
            r, g, b, _ = base.default_value
            to_srgb = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
            path = os.path.join(TEX, f"{mat.name}_solid.png")
            key0 = mat.name[4:] if mat.name.startswith("MAT_") else mat.name
            alpha = 0.0 if catalog.get(key0, {}).get("invisible") else 1.0
            write_png(path, [[[to_srgb(r), to_srgb(g), to_srgb(b), alpha]] * 4] * 4)
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(path, check_existing=True)
            nt.links.new(tex.outputs["Color"], base)
        key = mat.name[4:] if mat.name.startswith("MAT_") else mat.name
        spec = catalog.get(key, {})
        has_normal = any(n.type == "NORMAL_MAP" for n in nt.nodes)
        if spec.get("alpha_clip"):
            shader = "ksPerPixelAT (alpha test), double sided" if spec.get("double_sided") else "ksPerPixelAT (alpha test)"
        elif spec.get("alpha_blend"):
            shader = "ksPerPixel, Alpha Blend ON, depth mode 'read only' (decal), no shadow casting"
        elif spec.get("emission_strength"):
            shader = "ksPerPixel + ksEmissive (night lighting later)"
        elif has_normal:
            shader = "ksPerPixelNM (txDiffuse + txNormal)"
        else:
            shader = "ksPerPixel (txDiffuse)"
        notes.append(f"{mat.name:34s} {shader}")
    copied = 0
    for img in bpy.data.images:
        src = bpy.path.abspath(img.filepath) if img.filepath else ""
        if not src or not os.path.isfile(src):
            continue
        dst = os.path.join(TEX, os.path.basename(src))
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)
            copied += 1
        img.filepath = dst
    print(f"EXPORT textures copied {copied}")

    fbx = os.path.join(OUT, FBX_NAME)
    bpy.ops.export_scene.fbx(filepath=fbx, use_selection=False, object_types={"MESH", "EMPTY"},
                             global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=True,
                             path_mode="RELATIVE", embed_textures=False, add_leaf_bones=False)
    with open(os.path.join(OUT, "ksedit_materials.txt"), "w", encoding="utf-8") as fh:
        fh.write("Suggested ksEditor shaders per material (set in ksEditor > Materials after loading the FBX).\n"
                 "Textures are in texture/ next to the FBX. Generated by scripts/tools/export_ksedit.py.\n\n")
        fh.write("\n".join(notes) + "\n")
    ini = fbx + ".ini"
    if os.path.isfile(ini) and not os.path.isfile(ini + ".ksedit_saved.bak"):   # keep the first ksEditor save
        shutil.copyfile(ini, ini + ".ksedit_saved.bak")
    n_ini = write_persistence(ini, fbx, keep, catalog)
    print(f"EXPORT persistence {ini} ({n_ini} materials)")
    print(f"EXPORT done: {fbx} ({os.path.getsize(fbx) / 1e6:.1f} MB), {len(used)} materials, {len(keep)} objects")
    pkg.write_track_folder(TRACK_CFG, inputs, TRACK_DIR,
                           os.path.join(ROOT, "output", "renders", "trees_photo_pose.png"), write_png, print)


if __name__ == "__main__":
    main()
