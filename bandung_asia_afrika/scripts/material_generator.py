"""
material_generator.py — Blender PBR materials from data/materials/material_catalog.json
and the textures in assets/textures/ (made by scripts/tools/make_textures.py).

Node setup per textured material:
    UV -> Mapping (scale = 1 / tile size in metres) -> albedo (sRGB),
    roughness (Non-Color), normal (Non-Color -> Normal Map) -> Principled BSDF

Meshes keep metre-based UVs; the tile size is stored on the material
("uv_tile_u_m", "uv_tile_v_m") so the Assetto Corsa export can bake the same
scale into the mesh UVs (AC has no mapping node).

Shared materials: one material per catalog entry, reused by every object.
"""

import os

import bpy


def _tile(spec):
    u = spec.get("tile_u_m", spec.get("tile_m", 1.0))
    v = spec.get("tile_v_m", spec.get("tile_m", 1.0))
    return u, v


def _srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _image(path, non_color):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def build_material(name, spec, texture_dir):
    mat_name = f"MAT_{name}"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    if mat.node_tree is None and hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for n in [n for n in nodes if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL")]:
        nodes.remove(n)                                   # rebuild cleanly on every run
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    rgb = tuple(_srgb_to_linear(c) for c in spec.get("base_rgb", (128, 128, 128))) + (1.0,)
    bsdf.inputs["Base Color"].default_value = rgb
    bsdf.inputs["Roughness"].default_value = spec.get("roughness", 0.8)
    bsdf.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
    mat.diffuse_color = rgb                               # solid-view colour
    if spec.get("emission_strength"):
        bsdf.inputs["Emission Color"].default_value = rgb
        bsdf.inputs["Emission Strength"].default_value = spec["emission_strength"]

    u, v = _tile(spec)
    if not spec.get("untextured"):
        files = {k: os.path.join(texture_dir, f"{name}_{k}.png") for k in ("albedo", "roughness", "normal")}
        missing = [f for f in files.values() if not os.path.isfile(f)]
        if missing:
            raise FileNotFoundError(f"{name}: textures missing ({missing[0]}). "
                                    f"Run scripts/tools/make_textures.py first.")
        uv = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1.0 / u, 1.0 / v, 1.0)
        links.new(uv.outputs["UV"], mapping.inputs["Vector"])
        albedo = nodes.new("ShaderNodeTexImage")
        albedo.image = _image(files["albedo"], non_color=False)
        rough = nodes.new("ShaderNodeTexImage")
        rough.image = _image(files["roughness"], non_color=True)
        normal_tex = nodes.new("ShaderNodeTexImage")
        normal_tex.image = _image(files["normal"], non_color=True)
        normal_map = nodes.new("ShaderNodeNormalMap")
        for tex in (albedo, rough, normal_tex):
            links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        links.new(albedo.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
        links.new(normal_tex.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])

        if spec.get("alpha_clip"):                        # foliage cards: cut-out alpha (AC: alpha test)
            links.new(albedo.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "DITHERED"
            elif hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
            mat["alpha_test"] = True
        if spec.get("alpha_blend"):                       # decals: albedo alpha = coverage
            links.new(albedo.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
            elif hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
            mat["alpha_blend"] = True                     # AC export: alpha-blended, no shadow casting

    if spec.get("double_sided"):                          # leaves are single faces
        mat.use_backface_culling = False
        mat["double_sided"] = True
    mat["bam_generated"] = True
    mat["uv_tile_u_m"] = u
    mat["uv_tile_v_m"] = v
    mat["material_status"] = spec.get("status", "UNKNOWN")
    return mat


def build_library(catalog_path, texture_dir):
    """All catalog materials as {name: bpy material}."""
    import json
    with open(catalog_path, encoding="utf-8") as fh:
        catalog = json.load(fh)["materials"]
    return {name: build_material(name, spec, texture_dir) for name, spec in catalog.items()}
