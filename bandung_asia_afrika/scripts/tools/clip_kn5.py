"""
clip_kn5.py: cut a KN5 down to the meshes inside an area box (byte copy, no re-export / no ksEditor step).

The 1994 track (user 2026-10-08) only needs the SPBU / Naripan / 1994 Coffee area, not the whole Asia Afrika + Braga maps:
every mesh whose bounding sphere touches the box is kept (vertex buffers copied as they are), dummies on the way to a
kept mesh are kept, unused materials stay (indices must not change) but textures nobody uses any more are dropped.

    python clip_kn5.py IN.kn5 OUT.kn5 x0 x1 y0 y1        (box in Blender xy = AC x, -z)
"""
import struct
import sys

import numpy as np


class R:
    def __init__(self, d):
        self.d, self.p = d, 0

    def i(self):
        v = struct.unpack_from("<i", self.d, self.p)[0]
        self.p += 4
        return v

    def s(self):
        n = self.i()
        v = self.d[self.p:self.p + n].decode("utf-8", "replace")
        self.p += n
        return v

    def skip(self, n):
        self.p += n


def mat_mul(a, b):                                      # row-major 4x4 (KN5 / DirectX: row vectors)
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def clip(src, dst, box, margin=2.0, drop_mats=(), drop_names=()):
    """drop_mats: material names whose meshes are removed; returns their world vertices (AC x, y, z) as a list of arrays.
    drop_names: node-name substrings whose whole subtree is removed (track variants, e.g. "VAR_ERA_" 2026-10-11)."""
    d = open(src, "rb").read()
    r = R(d)
    assert d[:6] == b"sc6969"
    r.skip(6)
    ver = r.i()
    if ver > 5:
        r.i()
    head_end = r.p
    tex = []
    for _ in range(r.i()):
        st = r.p
        r.i()
        name = r.s()
        n = r.i()
        r.skip(n)
        tex.append((name, d[st:r.p]))
    mats_start = r.p
    mat_tex, mat_names, mat_raw = [], [], []
    for _ in range(r.i()):
        m0 = r.p
        mat_names.append(r.s()); r.s(); r.skip(1 + 1)
        if ver > 4:
            r.i()
        for _ in range(r.i()):
            r.s(); r.skip(4 + 8 + 12 + 16)
        maps = []
        for _ in range(r.i()):
            r.s(); r.i(); maps.append(r.s())
        mat_tex.append(maps)
        mat_raw.append(d[m0:r.p])
    x0, x1, y0, y1 = box
    used_mats = set()
    dropped = []
    stats = {"kept": 0, "dropped": 0}

    def node(M):
        st = r.p
        cls = r.i()
        name = r.s()
        nch = r.i()
        r.skip(1)
        if cls == 1:
            mat = list(struct.unpack_from("<16f", d, r.p))
            r.skip(64)
            M2 = mat_mul(mat, M)
            head = d[st:r.p]
            kids = [node(M2) for _ in range(nch)]
            if any(p_ in name for p_ in drop_names):        # variant object: drop the subtree (children already parsed)
                stats["dropped"] += 1
                return None
            kids = [k for k in kids if k is not None]
            if not kids and name not in ("",):
                return None if nch else None
            return ("dummy", head, kids, name)
        r.skip(3)
        nv = r.i()
        vpos = (r.p, nv)
        r.skip(nv * 44)
        ni = r.i()
        r.skip(ni * 2)
        mi_off = r.p - st
        mi = r.i()
        r.i()
        r.skip(8)
        cx, cy, cz, rad = struct.unpack_from("<4f", d, r.p)
        r.skip(16)
        r.skip(1)
        body = d[st:r.p]
        kids = [node(M) for _ in range(nch)]
        wx = cx * M[0] + cy * M[4] + cz * M[8] + M[12]          # sphere centre to world (row vectors)
        wz = cx * M[2] + cy * M[6] + cz * M[10] + M[14]
        bx, by = wx, -wz
        inside = (x0 - rad - margin <= bx <= x1 + rad + margin) and (y0 - rad - margin <= by <= y1 + rad + margin)
        if any(p_ in name for p_ in drop_names):
            inside = False
            kids = [None for _ in kids]
        if inside and mat_names[mi] in drop_mats:
            P = np.frombuffer(d, np.float32, vpos[1] * 11, vpos[0]).reshape(-1, 11)[:, :3]
            Mm = np.array(M).reshape(4, 4)
            dropped.append(np.c_[P, np.ones(len(P))] @ Mm)
            inside = False
        if inside:
            used_mats.add(mi)
            stats["kept"] += 1
        else:
            stats["dropped"] += 1
        kids = [k for k in kids if k is not None]
        if not inside and not kids:
            return None
        used_mats.add(mi)                                   # also meshes kept only for their children
        return ("mesh", body, kids, name, inside, nch, mi_off, mi)

    ident = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
    root = node(ident)
    used_tex = {t for mi in used_mats for t in mat_tex[mi]}
    out = bytearray(d[:head_end])
    keep_tex = [t for t in tex if t[0] in used_tex]
    out += struct.pack("<i", len(keep_tex))
    for _, raw in keep_tex:
        out += raw

    def emit(nd):
        kind = nd[0]
        if kind == "dummy":
            head = bytearray(nd[1])
            nl = struct.unpack_from("<i", head, 4)[0]
            struct.pack_into("<i", head, 8 + nl, len(nd[2]))     # children count after class + name
            out.extend(head)
        else:
            body = bytearray(nd[1])
            nl = struct.unpack_from("<i", body, 4)[0]
            struct.pack_into("<i", body, 8 + nl, len(nd[2]))
            struct.pack_into("<i", body, nd[6], remap[nd[7]])
            out.extend(body)
        for k in nd[2]:
            emit(k)
    # unused materials go too: CSP shares materials by name across a track's KN5s, so a leftover material whose
    # textures were dropped here replaced the good one in the other KN5 (purple / red SPBU in the 1994 map, 2026-10-08)
    keep_m = sorted(used_mats)
    remap = {old: new for new, old in enumerate(keep_m)}
    out += struct.pack("<i", len(keep_m))
    for mi_ in keep_m:
        out += mat_raw[mi_]
    if root is None:
        raise SystemExit("nothing inside the box")
    emit(root)
    open(dst, "wb").write(bytes(out))
    print(f"CLIP {src} -> {dst}: meshes kept {stats['kept']}, dropped {stats['dropped']}, textures {len(keep_tex)}/{len(tex)}, materials {len(keep_m)}/{len(mat_raw)}, "
          f"{len(out) / 1e6:.1f} MB, vegetation meshes dropped {len(dropped)}")
    return [v[:, :3] for v in dropped]


if __name__ == "__main__":
    a = sys.argv[1:]
    clip(a[0], a[1], tuple(float(v) for v in a[2:6]))
