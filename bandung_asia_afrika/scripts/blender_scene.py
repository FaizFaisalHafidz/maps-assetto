"""
blender_scene.py — Scene setup shared by every phase.

    - metric units, 1 Blender unit = 1 metre
    - BANDUNG_MAP collection hierarchy
    - safe cleanup: only removes objects this pipeline generated
      (tagged with the custom property "bam_generated"), never manual work
    - placeholder materials
    - viewport clip distance large enough for a multi-km map
"""

import bpy

ROOT_COLLECTION = "BANDUNG_MAP"
CHILD_COLLECTIONS = (
    "TERRAIN", "ROAD", "SIDEWALK", "BUILDINGS", "LANDMARKS", "SIGNAGE",
    "STREET_LIGHTS", "VEGETATION", "PROPS", "COLLISION", "DEBUG",
)
# Sub-collections of DEBUG. Toggle their visibility to switch debug layers.
DEBUG_COLLECTIONS = (
    "DEBUG_ROAD", "DEBUG_COORDINATES", "DEBUG_BUILDINGS",
    "DEBUG_TERRAIN", "DEBUG_COLLISION", "DEBUG_SIGNAGE", "DEBUG_PROPS",
)


def setup_units(scene=None):
    """Metric, metres, scale 1.0 -> 1 Blender unit is exactly 1 m."""
    scene = scene or bpy.context.scene
    us = scene.unit_settings
    us.system = "METRIC"
    us.scale_length = 1.0
    us.length_unit = "METERS"


def setup_viewport(clip_end_m=20000.0):
    """Increase 3D viewport clip distance (default 1000 m hides distant parts)."""
    screen = bpy.context.screen
    if screen is None:  # background mode
        return
    for area in screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.clip_end = clip_end_m
                    space.clip_start = 0.05


def _get_or_create_collection(name, parent):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    if coll.name not in parent.children:
        parent.children.link(coll)
    return coll


def ensure_collections(scene=None):
    """Create BANDUNG_MAP and its children. Returns {name: collection}."""
    scene = scene or bpy.context.scene
    root = _get_or_create_collection(ROOT_COLLECTION, scene.collection)
    result = {ROOT_COLLECTION: root}
    for name in CHILD_COLLECTIONS:
        result[name] = _get_or_create_collection(name, root)
    for name in DEBUG_COLLECTIONS:
        result[name] = _get_or_create_collection(name, result["DEBUG"])
    return result


def ensure_child_collection(parent, name):
    """Sub-collection (e.g. STREET_LIGHTS_LOD for far LOD variants)."""
    return _get_or_create_collection(name, parent)


def set_collection_visible(name, visible, scene=None):
    """Show/hide a collection in the view layer (eye icon + exclude checkbox)."""
    scene = scene or bpy.context.scene

    def find(layer_coll):
        if layer_coll.collection.name == name:
            return layer_coll
        for child in layer_coll.children:
            hit = find(child)
            if hit:
                return hit
        return None

    layer_coll = find(bpy.context.view_layer.layer_collection)
    if layer_coll is not None:
        layer_coll.exclude = not visible


def clear_generated(collections):
    """Delete objects tagged bam_generated inside the given collections
    (including their sub-collections), then purge their orphan meshes."""
    removed = 0
    for coll in collections:
        for obj in list(coll.all_objects):
            if obj.get("bam_generated"):
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0 and mesh.get("bam_generated"):
            bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        if curve.users == 0 and curve.get("bam_generated"):
            bpy.data.curves.remove(curve)
    return removed


def select_and_frame(objects):
    """Select `objects`, make the first one active and zoom every 3D viewport
    to them. Re-running the pipeline recreates objects, so without this the
    previous selection is lost and the N panel shows some other object."""
    view_layer = bpy.context.view_layer
    for obj in view_layer.objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    if objects:
        view_layer.objects.active = objects[0]

    screen = bpy.context.screen
    if screen is None or not objects:  # background mode
        return
    for area in screen.areas:
        if area.type != "VIEW_3D":
            continue
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        if region is None:
            continue
        try:
            with bpy.context.temp_override(area=area, region=region):
                bpy.ops.view3d.view_selected()
        except RuntimeError:
            pass  # framing is a convenience only


def hex_to_rgba(value, fallback=(0.5, 0.5, 0.5, 1.0)):
    """'#RRGGBB' -> linear-ish RGBA tuple; anything else -> fallback."""
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return fallback
    try:
        return tuple(int(value[i:i + 2], 16) / 255.0 for i in (1, 3, 5)) + (1.0,)
    except ValueError:
        return fallback


def get_image_material(name, image_path):
    """Material showing an image (e.g. a sign photo texture) on UV 0..1."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None and hasattr(mat, "use_nodes"):
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path, check_existing=True)
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat["bam_generated"] = True
    return mat


def get_placeholder_material(name, rgba, roughness=0.9):
    """Simple Principled BSDF material. Real PBR materials come in Phase 5."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgba  # Solid-view colour
    mat.roughness = roughness
    if mat.node_tree is None and hasattr(mat, "use_nodes"):
        mat.use_nodes = True  # Blender < 5 only; 5.x always has a node tree
    if mat.node_tree is not None:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = roughness
    return mat
