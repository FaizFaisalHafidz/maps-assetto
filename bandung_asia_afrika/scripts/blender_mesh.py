"""
blender_mesh.py — Turn pure-Python geometry dicts (verts, faces, uvs) into
Blender objects. The only module besides blender_scene / debug_draw that
creates Blender data.

    create_mesh_object()  one object with its own mesh
    create_shared_mesh()  a mesh meant to be reused (instancing)
    create_instance()     an object that links a shared mesh; many instances
                          of a street lamp share ONE mesh -> less memory, and
                          the Assetto Corsa export can batch them later
"""

import math

import bpy


def _build_mesh(name, geometry, materials=(), keep_none=True):
    """Materials + per-face material indices go on BEFORE validate(): validate drops duplicate faces (e.g. a quad and
    its reverse on the same verts, spoked_wheel spokes) and keeps per-face data aligned only if it is already set;
    setting indices afterwards shifted every later face's material (2026-12-18: PKL bucket / stools wrong colours)."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(geometry["verts"], [], geometry["faces"])
    for mat in materials:
        if keep_none or mat is not None:
            mesh.materials.append(mat)
    if "material_indices" in geometry and len(mesh.materials) > (0 if keep_none else 1):
        mesh.polygons.foreach_set("material_index", geometry["material_indices"])
    uv_layer = mesh.uv_layers.new(name="UVMap")
    loop_vidx = [0] * len(mesh.loops)
    mesh.loops.foreach_get("vertex_index", loop_vidx)
    uvs = geometry["uvs"]
    uv_layer.data.foreach_set("uv", [c for vi in loop_vidx for c in uvs[vi]])
    mesh.validate()
    mesh.update()
    mesh["bam_generated"] = True
    return mesh


def create_mesh_object(name, geometry, collection, material=None, properties=None, smooth=False):
    """Object with its own mesh. Vertices are in world coordinates (object at
    the origin), so vertex positions == local metres."""
    mesh = _build_mesh(name + "_mesh", geometry, material if isinstance(material, (list, tuple)) else [material],
                       keep_none=False)
    if smooth:
        mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj["bam_generated"] = True
    for key, value in (properties or {}).items():
        obj[key] = value
    return obj


def create_shared_mesh(name, geometry, materials=(), smooth=False):
    """Mesh in local prop coordinates (origin at the base, +Y = facing).
    geometry may carry "material_indices" (one per face)."""
    mesh = _build_mesh(name, geometry, materials)
    if smooth:
        mesh.shade_smooth()
    return mesh


def create_instance(name, mesh, collection, location, yaw_rad, properties=None):
    """Object linking a shared mesh, placed at location and rotated about Z."""
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, yaw_rad)
    collection.objects.link(obj)
    obj["bam_generated"] = True
    for key, value in (properties or {}).items():
        obj[key] = value
    return obj


def create_text_mesh_object(name, text, letter_height_m, depth_m, location, facing, collection,
                            material=None, properties=None, width_m=None, offset_m=0.0, font_path=None):
    """3D letters (e.g. building lettering) as a real mesh: Blender's default
    font, standing upright, front face looking towards `facing` (x, y)."""
    curve = bpy.data.curves.new(name + "_text", type="FONT")
    curve.body = text
    curve.size = letter_height_m / 0.72          # cap height is ~0.72 of the font size
    curve.extrude = depth_m / 2.0
    curve.align_x = "CENTER"
    if offset_m:                                 # thinner (< 0) / bolder (> 0) strokes, in metres
        curve.offset = offset_m / curve.size
    if font_path:
        import os
        if os.path.isfile(font_path):
            curve.font = bpy.data.fonts.load(font_path, check_existing=True)
    tmp = bpy.data.objects.new(name + "_tmp", curve)
    collection.objects.link(tmp)
    tmp.rotation_euler = (math.radians(90.0), 0.0, math.atan2(facing[0], -facing[1]))
    tmp.location = location
    bpy.context.view_layer.update()
    if width_m and tmp.dimensions.x > 0:          # stretch to the measured text width
        tmp.scale.x = width_m / tmp.dimensions.x
        bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh["bam_generated"] = True
    obj = bpy.data.objects.new(name, mesh)
    obj.matrix_world = tmp.matrix_world.copy()
    collection.objects.link(obj)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(curve)
    if material is not None:
        mesh.materials.append(material)
    obj["bam_generated"] = True
    for key, value in (properties or {}).items():
        obj[key] = value
    return obj


def yaw_from_direction(dx, dy):
    """Rotation about Z that turns local +Y towards (dx, dy)."""
    return math.atan2(dy, dx) - math.pi / 2.0
