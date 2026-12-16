"""
signage_generator.py — Signs built from reference data (data/signage/signage.json).

Pure Python (no bpy). Every sign must carry reference_source; there is no
"generic sign" fallback, because a wrong sign is worse than a missing one.

Model (local frame, +Y = direction the sign face looks):
    plate : w x 0.03 x h box; front face has UV 0..1 so a photo-based
            texture maps onto it exactly; other faces use world-scale UVs
    pole  : behind the plate, from the ground to the plate top (mount=pole)
    wall  : plate only (its back is placed at the given position)
"""

import math

from props_generator import box, cylinder, _merge, _with_material

PLATE_THICKNESS_M = 0.03
REQUIRED = ("id", "facing_bearing_deg", "plate_size_m", "bottom_height_m", "mount", "reference_source")


def validate(sign):
    """List of problems (empty = OK)."""
    problems = [f"missing {k}" for k in REQUIRED if sign.get(k) in (None, "")]
    if sign.get("xy_local") is None and (sign.get("lat") is None or sign.get("lon") is None):
        problems.append("missing lat / lon (or xy_local)")
    if sign.get("mount") == "arm" and not sign.get("arm"):
        problems.append("mount arm needs arm {length_m, bearing_deg}")
    if sign.get("mount") not in (None, "pole", "wall", "none", "arm"):
        problems.append(f"unknown mount {sign.get('mount')!r}")
    size = sign.get("plate_size_m") or []
    if len(size) != 2 or min(size) <= 0:
        problems.append("plate_size_m must be [width, height] > 0")
    return problems


def bearing_to_direction(bearing_deg):
    """Compass bearing -> (east, north) unit vector."""
    b = math.radians(bearing_deg)
    return math.sin(b), math.cos(b)


def plate_geometry(width, height, bottom):
    """Plate box with a front (+Y) face mapped to UV 0..1."""
    t = PLATE_THICKNESS_M
    geo = box(0.0, 0.0, bottom, width, t, height)
    # box() face order: bottom, top, -Y, +X, +Y, -X  -> face 4 is the front (+Y)
    front = geo["faces"][4]
    for i in front:
        x, _, z = geo["verts"][i]
        # Seen from the front (looking towards -Y) +X is on the viewer's LEFT,
        # so U runs from +X to -X; otherwise text on the texture is mirrored.
        geo["uvs"][i] = ((width / 2 - x) / width, (z - bottom) / height)
    geo["material_indices"] = [1 if k == 4 else 0 for k in range(len(geo["faces"]))]
    return geo


def disc_geometry(diameter, bottom, segments=32, cx=0.0, cy=0.0):
    """Round plate: textured front disc (+Y), metal back and rim. UV 0..1 over the disc's square."""
    r, t = diameter / 2.0, PLATE_THICKNESS_M
    zc = bottom + r
    verts, faces, uvs, mats = [], [], [], []
    for side, y in ((1, cy + t / 2), (0, cy - t / 2)):
        c = len(verts)
        verts.append((cx, y, zc)); uvs.append((0.5, 0.5))
        for i in range(segments):
            a = 2 * math.pi * i / segments
            x, z = math.cos(a) * r, math.sin(a) * r
            verts.append((cx + x, y, zc + z)); uvs.append((0.5 - x / diameter, 0.5 + z / diameter))
        for i in range(segments):
            a, b = c + 1 + i, c + 1 + (i + 1) % segments
            faces.append((c, b, a) if side else (c, a, b))
            mats.append(1 if side else 0)
    for i in range(segments):                                  # rim
        a, b = 1 + i, 1 + (i + 1) % segments
        faces.append((a, b, segments + 2 + (i + 1) % segments, segments + 2 + i))
        mats.append(0)
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats}


def cartouche_outline(w, h, n=10):
    """Bandung heritage street-name plate (Google image search 2026-10-08: 'JL. ASIA AFRIKA' hanging signs): concave
    round notches at both ends and a low arched crest over the middle. (x, z) points CCW, z from 0; total height 1.25 h."""
    r, cw, ch = h * 0.32, w * 0.22, h * 0.25
    pts = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2, h / 2 - r)]
    pts += [(w / 2 - r * math.sin(math.pi * k / n), h / 2 - r * math.cos(math.pi * k / n)) for k in range(1, n)]
    pts += [(w / 2, h / 2 + r), (w / 2, h), (cw, h)]
    pts += [(cw * math.cos(math.pi * k / n), h + ch * math.sin(math.pi * k / n)) for k in range(1, n)]
    pts += [(-cw, h), (-w / 2, h), (-w / 2, h / 2 + r)]
    pts += [(-w / 2 + r * math.sin(math.pi * k / n), h / 2 + r * math.cos(math.pi * k / n)) for k in range(1, n)]
    pts += [(-w / 2, h / 2 - r)]
    return pts


def cartouche_geometry(width, height, bottom):
    """Double-sided textured cartouche plate (both faces read correctly) with a black metal rim."""
    t, H = PLATE_THICKNESS_M, height * 1.25
    out = cartouche_outline(width, height)
    verts, faces, uvs, mats = [], [], [], []
    for side, y in ((1, t / 2), (-1, -t / 2)):
        c = len(verts)
        verts.append((0.0, y, bottom + height / 2))
        uvs.append((0.5, (height / 2) / H))
        for x, z in out:
            verts.append((x, y, bottom + z))
            uvs.append(((width / 2 - x) / width if side > 0 else (x + width / 2) / width, z / H))
        n = len(out)
        for i in range(n):
            a, b = c + 1 + i, c + 1 + (i + 1) % n
            faces.append((c, b, a) if side > 0 else (c, a, b))
            mats.append(1)
    n = len(out)
    for i in range(n):                                         # rim
        a, b = 1 + i, 1 + (i + 1) % n
        faces.append((a, b, n + 2 + (i + 1) % n, n + 2 + i))
        mats.append(0)
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats}


def _offset(geo, dx, dy, dz=0.0):
    geo["verts"] = [(x + dx, y + dy, z + dz) for x, y, z in geo["verts"]]
    return geo


def sign_geometry(sign):
    width, height = sign["plate_size_m"]
    bottom = float(sign["bottom_height_m"])
    if sign.get("shape") == "circle":
        plate = disc_geometry(width, bottom)
    elif sign.get("shape") == "diamond":                     # warning sign: square turned 45 deg
        plate = disc_geometry(width, bottom, segments=4)
    elif sign.get("shape") == "cartouche":                   # heritage street-name plate, hangs from an arm
        plate = cartouche_geometry(width, height, bottom)
    else:
        plate = plate_geometry(width, height, bottom)
    if sign.get("offset_m"):                                 # e.g. back-to-back plates on one pole
        _offset(plate, 0.0, float(sign["offset_m"]))
    parts = [plate]
    if sign["mount"] == "arm":                               # Asia Afrika sign pole: cast-iron profile + maung
        return _merge(parts[:1] + _arm_pole(sign, plate, bottom, height))
    if sign["mount"] == "pole":
        r = float(sign.get("pole_radius_m") or 0.04)
        pole = _with_material(cylinder(0.0, -(PLATE_THICKNESS_M / 2 + r), 0.0, r, bottom + height), 0)
        parts.append(pole)
    return _merge(parts) if len(parts) > 1 else plate


def plan_signs(data):
    """Returns (valid_signs, rejected[(id, problems)])."""
    valid, rejected = [], []
    for sign in data.get("signs", []):
        if not sign.get("enabled", True):
            continue
        problems = validate(sign)
        if problems:
            rejected.append((sign.get("id", "?"), problems))
        else:
            valid.append(sign)
    return valid, rejected


POLE_PARAMS = None


def _pole_params():
    """Pole profile + maung finial of the Asia Afrika street lamp (data/props/lamp_asia_afrika.json)."""
    global POLE_PARAMS
    if POLE_PARAMS is None:
        import json, os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "data", "props", "lamp_asia_afrika.json"), encoding="utf-8") as fh:
            POLE_PARAMS = json.load(fh)
    return POLE_PARAMS


def _arm_pole(sign, plate, bottom, height):
    """Sign pole in the style of the street lamps (same profile, rings and maung finial on top) with one
    straight horizontal arm, a diagonal stay and a ball end; the plate hangs under the arm end
    (user Street View screenshots 2024-05: '112 Jl. Asia Afrika', '77 Jl. Asia Afrika')."""
    from asset_lamp_asia_afrika import LOD_SETTINGS, _finial
    from mesh_primitives import lathe, tube, uv_sphere
    prm = _pole_params()
    arm = sign["arm"]
    th = math.radians(arm["bearing_deg"] - sign["facing_bearing_deg"])
    L = arm["length_m"]
    dx, dy = math.sin(th), math.cos(th)
    arm_z = bottom + height + float(arm.get("hanger_m", 0.25))
    top = arm_z + float(arm.get("pole_above_arm_m", 0.6))
    prof = prm["pole_profile_r_z"]
    k = top / prof[-1][1]
    pole = lathe([(r, z * k) for r, z in prof], 16, 0)
    _offset(plate, dx * (L - 0.15), dy * (L - 0.15) - PLATE_THICKNESS_M)
    lod = LOD_SETTINGS["LOD0"]
    parts = [pole,
             tube([(0.0, 0.0, arm_z), (dx * L, dy * L, arm_z)], 0.035, 8, 0),                       # arm
             tube([(dx * 0.08, dy * 0.08, arm_z - 0.55), (dx * L * 0.45, dy * L * 0.45, arm_z - 0.02)], 0.018, 6, 0),
             uv_sphere((dx * (L + 0.04), dy * (L + 0.04), arm_z), 0.05, 6, 8, material=0),
             tube([(dx * (L - 0.15), dy * (L - 0.15), arm_z), (dx * (L - 0.15), dy * (L - 0.15), bottom + height - 0.02)],
                  0.012, 5, 0)]                                                                  # hanger
    parts += _finial(top, prm["finial"], lod, 0)
    out = []
    for g in parts:
        if "material_indices" not in g:
            g["material_indices"] = [0] * len(g["faces"])
        out.append(g)
    return out
