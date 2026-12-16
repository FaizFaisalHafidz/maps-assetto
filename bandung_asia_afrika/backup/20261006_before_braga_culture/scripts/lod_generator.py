"""
lod_generator.py — Visibility distances (LOD in/out) and a performance report.

    apply_lod_distances()  sets "lod_in_m" / "lod_out_m" on every generated
                           object that does not have them yet (data/lod_config.json)
    performance_report()   objects, triangles, draw calls, materials and an
                           estimate of compressed texture memory

Assetto Corsa does not instance meshes: every object is a draw call per
material. The report therefore also counts what the export (Phase 6) will
have to merge.
"""

import json
import os


def apply_lod_distances(objects, config_path):
    with open(config_path, encoding="utf-8") as fh:
        by_type = json.load(fh)["by_type"]
    count = 0
    for obj in objects:
        if not obj.get("bam_generated") or "lod_out_m" in obj.keys():
            continue
        entry = by_type.get(obj.get("bam_type", ""))
        if isinstance(entry, dict):
            entry = entry.get(obj.get("detail_tier", ""), [0, 0])
        if entry is None:
            continue
        obj["lod_in_m"], obj["lod_out_m"] = float(entry[0]), float(entry[1])
        count += 1
    return count


def _triangles(obj):
    mesh = obj.data
    if mesh is None or not hasattr(mesh, "polygons"):
        return 0
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def performance_report(collections, texture_index_path, config_path):
    """collections: {name: bpy collection}. Returns report lines."""
    with open(config_path, encoding="utf-8") as fh:
        mem = json.load(fh)["texture_memory_bytes_per_pixel"]
    lines = ["", "PERFORMANCE (Blender scene, before export merging)"]
    total_obj = total_tris = total_calls = 0
    materials = set()
    for name, coll in collections.items():
        objs = [o for o in coll.all_objects if o.type == "MESH" and o.get("bam_generated")]
        if not objs:
            continue
        tris = sum(_triangles(o) for o in objs)
        calls = sum(max(1, len(o.data.materials)) for o in objs)
        shared = len({o.data.name for o in objs})
        for o in objs:
            materials.update(m.name for m in o.data.materials if m)
        total_obj += len(objs)
        total_tris += tris
        total_calls += calls
        lines.append(f"  {name:22s} objects {len(objs):5d} | unique meshes {shared:5d} | "
                     f"triangles {tris:9,d} | draw calls {calls:5d}")
    lines.append(f"  {'TOTAL':22s} objects {total_obj:5d} | triangles {total_tris:,d} | "
                 f"draw calls {total_calls} | materials {len(materials)}")

    if os.path.isfile(texture_index_path):
        with open(texture_index_path, encoding="utf-8") as fh:
            index = json.load(fh)
        total = 0.0
        for entry in index.values():
            px = entry["pixels"][0] * entry["pixels"][1]
            total += px * (mem["albedo"] + mem["normal"] + mem["roughness"]) * mem["mip_factor"]
        lines.append(f"  textures: {len(index)} PBR sets, ~{total / 2**20:.1f} MB compressed (estimate)")
    lines.append("  note: AC draws each object x material separately; Phase 6 merges static meshes per "
                 "area and material to cut draw calls.")
    return lines
