"""
assemble_trasoft.py: Trasoft SS New Generation cars (Trasoft Production, used with the author's permission, credit in map +
Discord) -> Blender objects for the Braga train, EXTERIOR ONLY (user 2026-10-15: luarnya + roda-roda saja biar ringan):
body (ext.lm LOD0), side doors + bordes doors, gangway bellows, number plates, the Trasoft livery overlay asset and two K10
bogies. Interior, seats, under-shadow, sway, coronas skipped.

Source = the user's installed TRS22 copies (raw files in D:/trainz_content/backups/26-10-15/...).

    blender -b --factory-startup --python scripts/tools/assemble_trasoft.py -- OUT.blend
"""
import glob
import importlib.util
import os
import re
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tz", os.path.join(HERE, "import_trainzmesh.py"))
tz = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tz)

B = "D:/trainz_content/backups/26-10-15"
CARS = {                                    # object name: (car asset kuid, livery asset kuid)
    "TRASOFT_K1": ("122310125", "8877251"),      # K1 Eksekutif + livery Eksekutif penumpang
    "TRASOFT_K1_LUX": ("2304442025", "3877251"),  # K1 Luxury + livery Luxury
    "TRASOFT_M1": ("123012025", "1877251"),      # M1 kereta makan + livery Eksekutif makan
    "TRASOFT_P": ("230122025", "2877251"),       # P pembangkit + livery Eksekutif pembangkit
}
PARTS = ["ext/ext.lm.txt", "ext/nomorseri.lm.txt", "pintu/p_kanan.lm.txt", "pintu/p_kiri.lm.txt",
         "pintu/p_b_depan.lm.txt", "pintu/p_b_belakang.lm.txt", "komponen_anim/akordeon/akordeon.lm.txt"]
BOGIE_X = 7.0                               # half bogie centre distance along the car (K1: 14.0 m)


def asset_dir(kuid):
    return next(d for d in glob.glob(f"{B}/kuid 957292 {kuid} *") if os.path.isdir(d))


def lod0(lm_path):
    """First mesh named in a Trainz .lm.txt (LOD 0)."""
    names = re.findall(r'name\s*=\s*"([^"]+)"', open(lm_path, encoding="latin-1").read())
    return os.path.join(os.path.dirname(lm_path), names[0]) if names else None


def load(path):
    return tz.parse_im(path) if path.lower().endswith(".im") else tz.parse(path)


def build(name, parts):
    """parts: [(subs, tex_dir, (dx, dy, dz))] -> one object, materials TZ_<material> with albedo / normal textures."""
    verts, faces, fuv, fmat, mats, mtex = [], [], [], [], [], {}
    for subs, tdir, off in parts:
        for s in subs:
            base = len(verts)
            verts += [(x + off[0], y + off[1], z + off[2]) for x, y, z in s["verts"]]
            key = s["mat"] + "@" + os.path.basename(tdir)
            if key not in mats:
                mats.append(key)
                mtex[key] = (s["tex"], tdir)
            mi = mats.index(key)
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
    for key in mats:
        tex, tdir = mtex[key]
        m = bpy.data.materials.new("TZ_" + key.split("@")[0].replace(".m.", "_").replace("!", ""))
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        for slot, inp in (("txAlbedo", "Base Color"), ("txNormal", None)):
            t = tex.get(slot, "")
            if not t:
                continue
            stem = os.path.splitext(t)[0] if t.endswith(".texture") else t
            f = next((os.path.join(tdir, stem + e) for e in (".png", ".jpg", ".tga", ".bmp")
                      if os.path.isfile(os.path.join(tdir, stem + e))), None)
            if not f:
                continue
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(f, check_existing=True)
            if inp:
                nt.links.new(tn.outputs["Color"], bsdf.inputs[inp])
                nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
            else:
                tn.image.colorspace_settings.name = "Non-Color"
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        m["trainz_tex"] = str(tex)
        m["trainz_dir"] = tdir
        me.materials.append(m)
    me.validate()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    print("TRASOFT", name, "verts", len(verts), "tris", len(faces), "materials", len(mats))
    return ob


def main():
    out = sys.argv[sys.argv.index("--") + 1]
    bogie_dir = asset_dir("213310")
    bogie = load(os.path.join(bogie_dir, "k10.trainzmesh"))
    build("TRASOFT_BOGIE_K10", [(bogie, bogie_dir, (0, 0, 0))])
    for name, (car, liv) in CARS.items():
        cd, ld = asset_dir(car), asset_dir(liv)
        parts = []
        for rel in PARTS:
            lm = os.path.join(cd, rel)
            if os.path.isfile(lm):
                mp = lod0(lm)
                if mp and os.path.isfile(mp):
                    parts.append((load(mp), os.path.dirname(mp), (0, 0, 0)))
        lmp = lod0(os.path.join(ld, "livery.lm.txt"))
        if lmp:
            parts.append((load(lmp), ld, (0, 0, 0)))
        build(name, parts)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


main()
