"""
import_trainzmesh.py: read a Trainz .trainzmesh (tzMF v2) into Blender (reverse-engineered 2026-10-15 on the Trasoft K1 SS NG
coach, Trasoft Production - used with the author's permission, credit in the map + Discord).

Layout seen per sub-mesh (header fields big-endian, vertex / index data little-endian):
    ... u32le 18, "S0_P3fN3fTg3fT02f\\0"  (position 3f, normal 3f, tangent 3f, uv0 2f)
    u32be vertex_count, u32be index_count, u32be stride (44)
    vertices (stride bytes each, LE floats), indices (u16 LE, triangle list)
    material: u32le len + shader name ("pbrmetal"), u32le len + material name ("!atap.m.pbrmetal"), params,
              texture slots as (u32le len + slot name, u32le len + texture file) pairs: txAlbedo / txNormal / txParameters
Coordinates: x = lateral, y = along the car, z = up (metres), UV v flipped for Blender.

    blender -b --python scripts/tools/import_trainzmesh.py -- MESH.trainzmesh OUT.blend [object_name]
"""
import os
import re
import struct
import sys

import bpy

FMT = re.compile(rb"S0_P3f[A-Za-z0-9]*T0[12]f\x00")       # also skinned: P3f Wi4B Wg4f N3f Tg3f T02f (stride 64)


def lstr(d, p):
    n = struct.unpack_from("<I", d, p)[0]
    return d[p + 4:p + 4 + n].rstrip(b"\0").decode("latin-1"), p + 4 + n


def parse(path):
    d = open(path, "rb").read()
    hits = [m for m in FMT.finditer(d)]
    subs = []
    for k, m in enumerate(hits):
        p = m.end()
        nv, ni, st = struct.unpack_from(">III", d, p)
        p += 12
        vb = p
        p += nv * st
        idx = struct.unpack_from(f"<{ni}H", d, p)
        p += ni * 2
        end = hits[k + 1].start() if k + 1 < len(hits) else len(d)
        tail = d[p:end]
        tex = {}
        for slot in (b"txAlbedo", b"txNormal", b"txParameters"):
            q = tail.find(slot + b"\0")
            if q >= 0:
                name, _ = lstr(tail, q + len(slot) + 1)
                tex[slot.decode()] = name
        mm = re.search(rb"[ -~]+\.m\.[a-z]+", tail)
        mat = mm.group().decode() if mm else f"mat{k}"
        verts, uvs = [], []
        for i in range(nv):
            o = vb + i * st
            x, y, z = struct.unpack_from("<3f", d, o)
            u, v = struct.unpack_from("<2f", d, o + st - 8)                # uv0 = last 8 bytes
            verts.append((x, y, z))
            uvs.append((u, 1.0 - v))
        subs.append({"verts": verts, "uvs": uvs, "idx": idx, "mat": mat, "tex": tex})
    return subs


def build(path, name):
    subs = parse(path)
    tex_dir = os.path.dirname(path)
    verts, faces, fuv, fmat, mats = [], [], [], [], []
    for s in subs:
        base = len(verts)
        verts += s["verts"]
        if s["mat"] not in mats:
            mats.append(s["mat"])
        mi = mats.index(s["mat"])
        for t in range(0, len(s["idx"]) - 2, 3):
            a, b, c = s["idx"][t:t + 3]
            faces.append((base + a, base + b, base + c))
            fuv.append((s["uvs"][a], s["uvs"][b], s["uvs"][c]))
            fmat.append(mi)
    me = bpy.data.meshes.new(name + "_MESH")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for f, poly in enumerate(me.polygons):
        for j, li in enumerate(poly.loop_indices):
            uvl.data[li].uv = fuv[f][j]
        poly.material_index = fmat[f]
    texmap = {s["mat"]: s["tex"] for s in subs}
    for mname in mats:
        m = bpy.data.materials.get("TZ_" + mname) or bpy.data.materials.new("TZ_" + mname)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        alb = texmap[mname].get("txAlbedo", "")
        png = os.path.join(tex_dir, alb.replace(".texture", ".png"))
        if alb and os.path.isfile(png):
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(png, check_existing=True)
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
        m["trainz_textures"] = str(texmap[mname])
        me.materials.append(m)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    print("TZMESH", path, "submeshes", len(subs), "verts", len(verts), "tris", len(faces), "materials", len(mats))
    return ob


if __name__ == "__main__" and "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:]
    build(a[0], a[2] if len(a) > 2 else "TRAINZ_MESH")
    if len(a) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a[1]))


def parse_im(path):
    """Trainz .im (JIRF/IDXM): CHNK blocks, each = MATL (material name + texture path) + GEOM
    (10 dwords: ver, flags, n, f, vertex_count, tri_count, index_count, tri_count, 0, 0; then vertices pos3f+uv2f
    (stride found by checking that the u16 index block after the vertices is valid), then u16 indices)."""
    d = open(path, "rb").read()
    assert d[:4] == b"JIRF"
    subs, p = [], 12
    while p + 8 <= len(d):
        tag, sz = d[p:p + 4], struct.unpack_from("<I", d, p + 4)[0]
        if tag == b"CHNK":
            q, end = p + 16, p + 8 + sz
            mat, tex, geo = "im", "", None
            while q + 8 <= end:
                t2, s2 = d[q:q + 4], struct.unpack_from("<I", d, q + 4)[0]
                blk = d[q + 8:q + 8 + s2]
                if t2 == b"MATL":
                    mm = re.search(rb"[ -~]+\.m\.[a-z]+", blk)
                    mat = mm.group().decode() if mm else mat
                    tt = re.findall(rb"[ -~]+\.texture", blk)
                    tex = tt[0].decode().replace("\\", "/").split("/")[-1] if tt else ""
                elif t2 == b"GEOM":
                    geo = (q + 8, s2)
                q += 8 + s2
            if geo:
                g0, gs = geo
                nv, ntri, ni = struct.unpack_from("<3I", d, g0 + 16)
                vb = g0 + 40
                for stride in (20, 32, 44, 52, 56, 64):
                    ib = vb + nv * stride
                    if ib + ni * 2 > g0 + gs:
                        continue
                    idx = struct.unpack_from(f"<{ni}H", d, ib)
                    if max(idx) < nv:
                        break
                else:
                    raise ValueError(f"{path}: no vertex stride fits")
                verts, uvs = [], []
                for i in range(nv):
                    x, y, z = struct.unpack_from("<3f", d, vb + i * stride)
                    u, v = struct.unpack_from("<2f", d, vb + i * stride + stride - 8)
                    verts.append((x, y, z))
                    uvs.append((u, 1.0 - v))
                subs.append({"verts": verts, "uvs": uvs, "idx": idx, "mat": mat, "tex": {"txAlbedo": tex}})
        p += 8 + sz
    return subs
