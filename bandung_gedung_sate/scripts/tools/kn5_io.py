"""
kn5_io.py: minimal Assetto Corsa KN5 reader / writer (pure Python, no dependencies).

Layout (same as AcTools / Content Manager Kn5 reader):
  "sc6969", int32 version (5; version > 5 adds one int32)
  textures:  int32 count, then per texture: int32 active, string name, int32 size, bytes
  materials: int32 count, then per material: string name, string shader, uint8 blend mode, bool alpha tested,
             int32 depth mode (version > 4), int32 property count, per property: string name, float A,
             2 floats B, 3 floats C, 4 floats D; int32 mapping count, per mapping: string name, int32 slot,
             string texture
  node tree (recursive): int32 class (1 = dummy, 2 = mesh), string name, int32 children, bool active,
    dummy: 16 floats (row-major matrix, translation in the last row)
    mesh:  bool cast shadows, bool visible, bool transparent, int32 vertex count, per vertex
           position[3] normal[3] uv[2] tangent[3] (float32), int32 index count, uint16 indices,
           int32 material id, int32 layer, float lod in, float lod out, float[3] sphere centre,
           float sphere radius, bool renderable
  strings: int32 byte length + UTF-8 bytes.
"""

import struct


class Reader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def read(self, fmt):
        v = struct.unpack_from("<" + fmt, self.d, self.p)
        self.p += struct.calcsize("<" + fmt)
        return v if len(v) > 1 else v[0]

    def string(self):
        n = self.read("i")
        s = self.d[self.p:self.p + n].decode("utf-8", "replace")
        self.p += n
        return s

    def raw(self, n):
        b = self.d[self.p:self.p + n]
        self.p += n
        return b


def read_kn5(path, with_mesh_data=True, max_meshes=None):
    r = Reader(open(path, "rb").read())
    assert r.raw(6) == b"sc6969", "not a kn5"
    version = r.read("i")
    extra = r.read("i") if version > 5 else None
    textures = []
    for _ in range(r.read("i")):
        active = r.read("i")
        name = r.string()
        size = r.read("i")
        r.raw(size)
        textures.append((name, size, active))
    materials = []
    for _ in range(r.read("i")):
        m = {"name": r.string(), "shader": r.string(), "blend": r.read("B"), "alphatest": r.read("?")}
        m["depth"] = r.read("i") if version > 4 else 0
        m["props"] = {}
        for _ in range(r.read("i")):
            nm = r.string()
            m["props"][nm] = (r.read("f"), r.read("2f"), r.read("3f"), r.read("4f"))
        m["maps"] = []
        for _ in range(r.read("i")):
            m["maps"].append((r.string(), r.read("i"), r.string()))
        materials.append(m)
    meshes = []

    def node():
        cls = r.read("i")
        nd = {"class": cls, "name": r.string()}
        n_children = r.read("i")
        nd["active"] = r.read("?")
        if cls == 1:
            nd["matrix"] = r.read("16f")
        elif cls == 2:
            nd["shadows"], nd["visible"], nd["transparent"] = r.read("?"), r.read("?"), r.read("?")
            nv = r.read("i")
            vb = r.raw(nv * 44)
            ni = r.read("i")
            ib = r.raw(ni * 2)
            if with_mesh_data and (max_meshes is None or len(meshes) < max_meshes):
                nd["verts"] = [struct.unpack_from("<11f", vb, k * 44) for k in range(nv)]
                nd["indices"] = list(struct.unpack_from(f"<{ni}H", ib, 0))
            nd["nv"], nd["ni"] = nv, ni
            nd["material"], nd["layer"] = r.read("i"), r.read("i")
            nd["lod_in"], nd["lod_out"] = r.read("f"), r.read("f")
            nd["sphere"] = (r.read("3f"), r.read("f"))
            nd["renderable"] = r.read("?")
            meshes.append(nd)
        else:
            raise ValueError(f"unsupported node class {cls} at {r.p}")
        nd["children"] = [node() for _ in range(n_children)]
        return nd
    root = node()
    return {"version": version, "extra": extra, "textures": textures, "materials": materials, "root": root,
            "meshes": meshes, "bytes_left": len(r.d) - r.p}


class Writer:
    def __init__(self):
        self.parts = []

    def w(self, fmt, *v):
        self.parts.append(struct.pack("<" + fmt, *v))

    def string(self, s):
        b = s.encode("utf-8")
        self.w("i", len(b))
        self.parts.append(b)

    def raw(self, b):
        self.parts.append(b)

    def bytes(self):
        return b"".join(self.parts)


def write_kn5(path, textures, materials, root, version=6):
    """textures: [(name, bytes)]; materials: [{name, shader, blend, alphatest, depth, props{name: float or
    (A, (B2), (C3), (D4))}, maps[(name, slot, texture)]}]; root: node dict as produced for read_kn5
    (mesh nodes carry 'verts' [11 floats] and 'indices')."""
    wr = Writer()
    wr.raw(b"sc6969")
    wr.w("i", version)
    if version > 5:
        wr.w("i", 0)                                   # ksEditor writes 0 here
    wr.w("i", len(textures))
    for name, data in textures:
        wr.w("i", 1)
        wr.string(name)
        wr.w("i", len(data))
        wr.raw(data)
    wr.w("i", len(materials))
    for m in materials:
        wr.string(m["name"])
        wr.string(m["shader"])
        wr.w("B", m.get("blend", 0))
        wr.w("?", bool(m.get("alphatest", False)))
        wr.w("i", m.get("depth", 0))
        props = m.get("props", {})
        wr.w("i", len(props))
        for nm, val in props.items():
            if not isinstance(val, tuple):
                val = (float(val), (0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0))
            a, b, c, d = val
            wr.string(nm)
            wr.w("f", a)
            wr.w("2f", *b)
            wr.w("3f", *c)
            wr.w("4f", *d)
        maps = m.get("maps", [])
        wr.w("i", len(maps))
        for nm, slot, tex in maps:
            wr.string(nm)
            wr.w("i", slot)
            wr.string(tex)

    def node(nd):
        wr.w("i", nd["class"])
        wr.string(nd["name"])
        wr.w("i", len(nd.get("children", [])))
        wr.w("?", nd.get("active", True))
        if nd["class"] == 1:
            wr.w("16f", *nd["matrix"])
        else:
            wr.w("?", nd.get("shadows", True))
            wr.w("?", nd.get("visible", True))
            wr.w("?", nd.get("transparent", False))
            verts = nd["verts"]
            if len(verts) > 65535:
                raise ValueError(f"{nd['name']}: {len(verts)} vertices > 65535")
            wr.w("i", len(verts))
            wr.raw(b"".join(struct.pack("<11f", *v) for v in verts))
            wr.w("i", len(nd["indices"]))
            wr.raw(struct.pack(f"<{len(nd['indices'])}H", *nd["indices"]))
            wr.w("i", nd["material"])
            wr.w("i", nd.get("layer", 0))
            wr.w("f", nd.get("lod_in", 0.0))
            wr.w("f", nd.get("lod_out", 0.0))
            wr.w("3f", *nd["sphere"][0])
            wr.w("f", nd["sphere"][1])
            wr.w("?", nd.get("renderable", True))
        for ch in nd.get("children", []):
            node(ch)
    node(root)
    with open(path, "wb") as fh:
        fh.write(wr.bytes())
