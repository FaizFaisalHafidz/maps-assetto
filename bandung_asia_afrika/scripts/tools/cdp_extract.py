"""
cdp_extract.py: unpack a Trainz .cdp (ACS$ binary soup) into folders (config soup -> config.txt-ish dump, files -> raw files).
Used for the Trasoft K1 SS NG coach (Trasoft Production, permission given to the user 2026-10-15; credit in map + Discord).

    python scripts/tools/cdp_extract.py IN.cdp OUT_DIR

Soup entry: u32 len (bytes after this field), u8 name_len, name (incl. \\0), u8 type, value.
Types seen: 0 = sub-soup (entries fill the rest), 1 = int32 list, 2 = float32 list, 3 = string(\\0), 4 = file / binary,
13 = kuid (2 x int32). Unknown types are dumped raw.
"""
import mmap
import os
import struct
import sys


def walk(m, start, end, path, out, cfg_lines, depth=0):
    p = start
    while p + 5 <= end:
        ln = struct.unpack_from("<I", m, p)[0]
        nl = m[p + 4]
        name = m[p + 5:p + 5 + nl].rstrip(b"\0").decode("latin-1")
        tp = m[p + 5 + nl]
        v0, v1 = p + 6 + nl, p + 4 + ln
        if ln == 0 or v1 > end:
            break
        key = "  " * depth + name
        if tp == 0:
            cfg_lines.append(f"{key} {{")
            walk(m, v0, v1, path + [name], out, cfg_lines, depth + 1)
            cfg_lines.append("  " * depth + "}")
        elif tp == 3:
            cfg_lines.append(f'{key} "{bytes(m[v0:v1]).rstrip(b"\\0").decode("latin-1")}"')
        elif tp == 1:
            n = (v1 - v0) // 4
            cfg_lines.append(f"{key} " + ",".join(str(x) for x in struct.unpack_from(f"<{n}i", m, v0)))
        elif tp == 2:
            n = (v1 - v0) // 4
            cfg_lines.append(f"{key} " + ",".join(f"{x:g}" for x in struct.unpack_from(f"<{n}f", m, v0)))
        elif tp == 13:
            a, b = struct.unpack_from("<2i", m, v0)
            cfg_lines.append(f"{key} <kuid:{a}:{b}>")
        else:                                            # file / binary blob
            rel = [x.replace(":", "_").replace("<", "").replace(">", "") for x in path + [name]]
            fp = os.path.join(out, *rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "wb") as fh:
                fh.write(m[v0:v1])
            cfg_lines.append(f"{key} <file type {tp}, {v1 - v0} bytes>")
        p = v1


def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    with open(src, "rb") as fh:
        m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        assert m[:4] == b"ACS$", "not a CDP"
        total = struct.unpack_from("<I", m, 12)[0]
        lines = []
        walk(m, 16, min(len(m), 16 + total), [], out, lines)
    with open(os.path.join(out, "_soup.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("CDP", src, "->", out, len(lines), "lines")


if __name__ == "__main__":
    main()
