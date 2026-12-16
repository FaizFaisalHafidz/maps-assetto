"""
facade_generator.py — Reference-based landmark buildings: massing parts cut
from the real OSM footprint + facade elements applied per wall edge.

Pure Python geometry. Spec format: data/buildings/landmarks/*.json.

    slice_ring()      cut a footprint between two lines across the frontage
    inset_ring()      shrink a footprint (set-back upper volumes)
    facade_elements() plinth, pilasters, cornices, string bands, windows
                      (frame + glass + sill), doors, parapet - on every edge
                      whose outward normal lies in the facade's bearing range
    canopy() / torches / flagpoles

Walls stay closed extrusions; facade elements are thin solids placed on the
wall surface, so windows read as recessed (dark glass inside a projecting
frame) without cutting holes. Material slots (see SLOTS).
"""

import math
import zlib

from building_generator import building_geometry
from mesh_primitives import lathe, merge, tube, uv_sphere
from props_generator import box

SLOTS = ["facade_plaster", "roof_flat", "plinth_black", "window_frame", "window_glass", "gold", "pole_metal",
         "roof_tile_red", "grime_decals", "concrete", "concrete", "concrete", "concrete"]
WALL, ROOF, PLINTH, FRAME, GLASS, GOLD, POLE, TILE, GRIME, EXTRA0, EXTRA1, EXTRA2, EXTRA3 = range(13)
_LIT = None               # spec['lit_windows'] while a landmark is built
SLOT_BY_NAME = {"wall": WALL, "roof": ROOF, "plinth": PLINTH, "frame": FRAME, "glass": GLASS, "gold": GOLD,
                "pole": POLE, "tile": TILE, "grime": GRIME, "extra_0": EXTRA0, "extra_1": EXTRA1, "extra_2": EXTRA2,
                "extra_3": EXTRA3}   # extra_n: per-spec materials (photo textures, logos)


# =============================================================================
# Footprint helpers (rings are counter-clockwise lists of (x, y), not closed)
# =============================================================================
def edge_frames(ring):
    """Per edge: dict(a, b, length, dir, normal (outward), bearing of the normal)."""
    out = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-6:
            out.append(None)
            continue
        d = (dx / L, dy / L)
        n = (d[1], -d[0])                                     # right of travel = outward for CCW
        out.append({"a": a, "b": b, "length": L, "dir": d, "normal": n,
                    "bearing": math.degrees(math.atan2(n[0], n[1])) % 360})
    return out


def _clip(ring, origin, axis, limit, keep_below):
    """Sutherland-Hodgman clip against the line u = limit (u = dot(p - origin, axis))."""
    def u(p):
        return (p[0] - origin[0]) * axis[0] + (p[1] - origin[1]) * axis[1]

    def inside(p):
        return u(p) <= limit if keep_below else u(p) >= limit

    out = []
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        if inside(p):
            out.append(p)
        if inside(p) != inside(q):
            t = (limit - u(p)) / (u(q) - u(p))
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def slice_ring(ring, origin, axis, u0, u1):
    """Part of the footprint between u0 and u1 along axis (from origin)."""
    part = _clip(ring, origin, axis, u0, keep_below=False)
    part = _clip(part, origin, axis, u1, keep_below=True) if part else []
    cleaned = []
    for p in part:                                          # drop duplicate points
        if not cleaned or math.dist(p, cleaned[-1]) > 0.02:
            cleaned.append(p)
    if len(cleaned) > 2 and math.dist(cleaned[0], cleaned[-1]) <= 0.02:
        cleaned.pop()
    return cleaned if len(cleaned) >= 3 else []


def inset_ring(ring, d, max_miter=2.5):
    """Move every edge inwards by d (mitred corners, clamped). d may also be a
    list with one distance per edge (edge i runs from ring[i] to ring[i+1])."""
    n = len(ring)
    out = []
    if isinstance(d, (list, tuple)):
        for i in range(n):
            p_prev, p, p_next = ring[i - 1], ring[i], ring[(i + 1) % n]
            e1 = (p[0] - p_prev[0], p[1] - p_prev[1])
            e2 = (p_next[0] - p[0], p_next[1] - p[1])
            l1, l2 = math.hypot(*e1) or 1.0, math.hypot(*e2) or 1.0
            n1 = (-e1[1] / l1, e1[0] / l1)
            n2 = (-e2[1] / l2, e2[0] / l2)
            d1, d2 = d[i - 1], d[i]
            det = n1[0] * n2[1] - n1[1] * n2[0]
            if abs(det) < 1e-6:                         # collinear edges
                out.append((p[0] + n2[0] * d2, p[1] + n2[1] * d2))
            else:                                       # q - p solves n1.v = d1, n2.v = d2
                out.append((p[0] + (d1 * n2[1] - d2 * n1[1]) / det, p[1] + (n1[0] * d2 - n2[0] * d1) / det))
        return out
    for i in range(n):
        p_prev, p, p_next = ring[i - 1], ring[i], ring[(i + 1) % n]
        e1 = (p[0] - p_prev[0], p[1] - p_prev[1])
        e2 = (p_next[0] - p[0], p_next[1] - p[1])
        l1, l2 = math.hypot(*e1) or 1.0, math.hypot(*e2) or 1.0
        n1 = (-e1[1] / l1, e1[0] / l1)                        # inward (left) normals
        n2 = (-e2[1] / l2, e2[0] / l2)
        m = (n1[0] + n2[0], n1[1] + n2[1])
        ml = math.hypot(*m) or 1.0
        m = (m[0] / ml, m[1] / ml)
        cos_half = max(m[0] * n1[0] + m[1] * n1[1], 1.0 / max_miter)
        out.append((p[0] + m[0] * d / cos_half, p[1] + m[1] * d / cos_half))
    return out


# =============================================================================
# Facade elements
# =============================================================================
def _edge_box(edge, z_base, u0, u1, z0, z1, d0, d1, material):
    """Solid on the wall surface: u along the edge, z height, d = distance in
    front of the wall (outward)."""
    if u1 - u0 < 1e-3 or z1 - z0 < 1e-3 or d1 - d0 < 1e-4:
        return None
    g = box((u0 + u1) / 2.0, -(d0 + d1) / 2.0, z0, u1 - u0, d1 - d0, z1 - z0)
    g["material_indices"] = [material] * len(g["faces"])
    yaw = math.atan2(edge["dir"][1], edge["dir"][0])
    c, s = math.cos(yaw), math.sin(yaw)
    ax, ay = edge["a"]
    g["verts"] = [(ax + x * c - y * s, ay + x * s + y * c, z + z_base) for x, y, z in g["verts"]]
    return g


def _in_range(bearing, rng):
    lo, hi = rng
    return lo <= bearing <= hi if lo <= hi else bearing >= lo or bearing <= hi


def _window(edge, z_base, uc, z_sill, w, h, parts, lights=2, bars_m=None):
    t, fd = 0.09, 0.1                                       # frame thickness / depth
    for u0, u1, z0, z1 in ((uc - w / 2, uc + w / 2, z_sill + h - t, z_sill + h),     # head
                           (uc - w / 2, uc + w / 2, z_sill, z_sill + t),             # bottom rail
                           (uc - w / 2, uc - w / 2 + t, z_sill, z_sill + h),         # jambs
                           (uc + w / 2 - t, uc + w / 2, z_sill, z_sill + h)):
        parts.append(_edge_box(edge, z_base, u0, u1, z0, z1, 0.0, fd, FRAME))
    for k in range(1, lights):                              # mullions between the lights
        um = uc - w / 2 + w * k / lights
        parts.append(_edge_box(edge, z_base, um - 0.03, um + 0.03, z_sill, z_sill + h, 0.0, fd, FRAME))
    if bars_m:                                              # iron grille in front of the glass
        n = max(2, round((w - 2 * t) / bars_m))
        for k in range(1, n):
            ub = uc - w / 2 + t + (w - 2 * t) * k / n
            parts.append(_edge_box(edge, z_base, ub - 0.012, ub + 0.012, z_sill + t, z_sill + h - t, 0.05, 0.075, FRAME))
        for zb in (z_sill + h * 0.35, z_sill + h * 0.7):
            parts.append(_edge_box(edge, z_base, uc - w / 2 + t, uc + w / 2 - t, zb, zb + 0.03, 0.05, 0.075, FRAME))
    if h > 1.6:                                             # transom
        parts.append(_edge_box(edge, z_base, uc - w / 2, uc + w / 2, z_sill + h * 0.72,
                               z_sill + h * 0.72 + 0.05, 0.0, fd, FRAME))
    glass = GLASS
    if _LIT and _LIT.get("fraction", 0) > 0:                 # some rooms lit at night (deterministic choice)
        key = f"{edge['a'][0]:.1f},{edge['a'][1]:.1f},{uc:.1f},{z_sill:.1f}".encode()
        if (zlib.crc32(key) % 1000) / 1000.0 < _LIT["fraction"] and z_sill >= _LIT.get("min_z_m", -99.0):
            glass = SLOT_BY_NAME[_LIT.get("slot", "extra_3")]
    parts.append(_edge_box(edge, z_base, uc - w / 2 + t, uc + w / 2 - t, z_sill + t, z_sill + h - t,
                           0.0, 0.02, glass))
    parts.append(_edge_box(edge, z_base, uc - w / 2 - 0.08, uc + w / 2 + 0.08, z_sill - 0.08, z_sill,
                           0.0, 0.16, WALL))                 # sill


def _bay_layout(spec, i, L):
    """(bay width, window centres, pilaster positions) along edge i."""
    centers = spec.get("bay_centers", {}).get(str(i))       # measured, non-uniform bays
    if centers:
        bay = min(b - a for a, b in zip(centers, centers[1:])) if len(centers) > 1 else L
        pil_us = ([centers[0] - bay / 2] + [(a + b) / 2 for a, b in zip(centers, centers[1:])]
                  + [centers[-1] + bay / 2])
    else:
        n_bays = max(1, round(L / spec["bay_m"]))
        bay = L / n_bays
        centers = [(k + 0.5) * bay for k in range(n_bays)]
        pil_us = [k * bay for k in range(n_bays + 1)]
    return bay, centers, pil_us


def _window_slots(spec, i, L):
    """Every regular window on edge i: (u centre, sill z, width, height, window spec)."""
    bay, centers, _ = _bay_layout(spec, i, L)
    pil = spec.get("pilaster")
    feats = [dict(f, u_m=f["u_frac"] * L) if "u_frac" in f else f
             for f in spec.get("features", []) if f["edge"] in (i, "*")]
    out = []
    for fi, floor in enumerate(spec.get("floors", [])):
        win = floor.get("window")
        if not win:
            continue
        w = min(win["w"], bay - (pil["w"] if pil else 0.0) - 0.3)
        if w < 0.3:
            continue
        cleared = [(f["u_m"] - f["w_m"] / 2 - 0.3, f["u_m"] + f["w_m"] / 2 + 0.3)
                   for f in feats if f.get("replaces_floor") == fi]
        wh = min(win["h"], floor["z"][1] - floor["z"][0] - win["sill_m"] - 0.2)
        for uc in centers:
            if not any(a < uc < b for a, b in cleared):
                out.append((uc, floor["z"][0] + win["sill_m"], w, wh, win))
    return out


def _facade_edges(ring, spec, edge_filter=None):
    for i, edge in enumerate(edge_frames(ring)):
        if edge is None or not _in_range(edge["bearing"], spec["bearing_range"]):
            continue
        if edge_filter and not edge_filter(i, edge):
            continue
        if edge["length"] >= spec.get("min_edge_m", 2.5):
            yield i, edge, edge["length"]


def facade_elements(ring, z_base, top_z, spec, edge_filter=None, z_start=0.0):
    """Facade geometry for every qualifying edge of ring. Heights relative to
    z_base; z_start = where this part's wall begins (upper volumes)."""
    parts = []
    for i, edge in enumerate(edge_frames(ring)):
        if edge is None or not _in_range(edge["bearing"], spec["bearing_range"]):
            continue
        if edge_filter and not edge_filter(i, edge):
            continue
        L = edge["length"]
        if L < spec.get("min_edge_m", 2.5):
            continue
        if spec.get("plinth_m") and z_start <= 0.0:
            parts.append(_edge_box(edge, z_base, 0.0, L, 0.0, spec["plinth_m"], 0.0, 0.06, PLINTH))
        for zc in spec.get("cornices_z", []):
            dep = spec.get("cornice_depth_m", 0.3)
            parts.append(_edge_box(edge, z_base, -0.05, L + 0.05, zc, zc + spec.get("cornice_height_m", 0.32), 0.0, dep, WALL))
        if spec.get("bands_every_m"):
            band_mat = SLOT_BY_NAME[spec.get("band_material", "wall")]
            band_h = spec.get("band_height_m", 0.07)
            z = max(spec.get("plinth_m", 0.0), z_start) + spec["bands_every_m"]
            while z < top_z - 0.5:
                bm = spec.get("band_margin_m", 0.05)
                parts.append(_edge_box(edge, z_base, bm, L - bm, z, z + band_h, 0.0, 0.05, band_mat))
                z += spec["bands_every_m"]
        ph = spec.get("portholes")
        if (ph and _in_range(edge["bearing"], ph["bearing_range"])
                and L >= max(ph.get("min_edge_m", 0.0), 2 * ph["radius_m"] + 0.6)):
            uc = (ph["u_from_start_m"] if ph.get("u_from_start_m") is not None else
                  L - ph["u_from_end_m"] if ph.get("u_from_end_m") is not None else L / 2.0)
            for k in range(ph["count"]):
                _circle_window(edge, z_base, uc, ph["z0_m"] + k * ph["dz_m"], ph["radius_m"], parts)
        if spec.get("parapet_m"):
            parts.append(_edge_box(edge, z_base, -0.05, L + 0.05, top_z, top_z + spec["parapet_m"], -0.25, 0.04, WALL))
            cren = spec.get("crenel_m")                    # battlement teeth on the parapet
            if cren:
                for k in range(int(L / (2 * cren))):
                    u = (L - (2 * int(L / (2 * cren)) - 1) * cren) / 2 + 2 * k * cren
                    parts.append(_edge_box(edge, z_base, u, u + cren, top_z + spec["parapet_m"],
                                           top_z + spec["parapet_m"] + cren * 0.6, -0.25, 0.04, WALL))
        bal = spec.get("balustrade")
        if bal:                                             # balcony railing in front of the wall
            z0, h, d = bal["z_m"], bal["h_m"], bal["d_m"]
            parts.append(_edge_box(edge, z_base, -0.05, L + 0.05, z0 + h - 0.08, z0 + h, d - 0.1, d, WALL))
            parts.append(_edge_box(edge, z_base, -0.05, L + 0.05, z0, z0 + 0.12, d - 0.1, d, WALL))
            if bal.get("panel_m"):                          # fretwork panels between square posts
                n = max(1, round(L / bal["panel_m"]))
                pw = L / n
                for k in range(n + 1):
                    parts.append(_edge_box(edge, z_base, k * pw - 0.05, k * pw + 0.05, z0, z0 + h, d - 0.11, d + 0.01, WALL))
                zs = [z0 + 0.12 + (h - 0.2) * f for f in (0.33, 0.66)]
                for k in range(n):
                    a = k * pw + 0.05
                    b = (k + 1) * pw - 0.05
                    for zb in zs:                           # two horizontal bars ...
                        parts.append(_edge_box(edge, z_base, a, b, zb - 0.015, zb + 0.015, d - 0.07, d - 0.03, WALL))
                    for j in range(1, 6):                   # ... and short verticals alternating rows (meander look)
                        u = a + (b - a) * j / 6
                        lo, hi = (z0 + 0.12, zs[1]) if j % 2 else (zs[0], z0 + h - 0.08)
                        parts.append(_edge_box(edge, z_base, u - 0.015, u + 0.015, lo, hi, d - 0.07, d - 0.03, WALL))
            else:
                n = int(L / bal["post_every_m"])
                for k in range(1, n):
                    u = L * k / n
                    parts.append(_edge_box(edge, z_base, u - 0.02, u + 0.02, z0 + 0.12, z0 + h - 0.08, d - 0.07, d - 0.03, WALL))

        bay, centers, pil_us = _bay_layout(spec, i, L)
        pil = spec.get("pilaster")
        if pil and bay > pil["w"] + 0.6:
            top = pil.get("top_m", (spec.get("cornices_z") or [top_z])[-1])
            for uc in pil_us:
                parts.append(_edge_box(edge, z_base, max(0.0, uc - pil["w"] / 2), min(L, uc + pil["w"] / 2),
                                       max(spec.get("plinth_m", 0.0), z_start), top, 0.0, pil["d"], WALL))
            if pil.get("grooves_every_m"):                  # horizontal rustication grooves on the strips
                z = max(spec.get("plinth_m", 0.0), z_start) + pil["grooves_every_m"]
                while z < top - 0.1:
                    for uc in pil_us:
                        parts.append(_edge_box(edge, z_base, max(0.0, uc - pil["w"] / 2 - 0.01),
                                               min(L, uc + pil["w"] / 2 + 0.01), z, z + 0.035,
                                               pil["d"], pil["d"] + 0.012, PLINTH))
                    z += pil["grooves_every_m"]
        feats = [dict(f, u_m=f["u_frac"] * L) if "u_frac" in f else f
             for f in spec.get("features", []) if f["edge"] in (i, "*")]
        for uc, z_sill, w, wh, win in _window_slots(spec, i, L):
            if win.get("arched"):                           # round-headed window
                _feature(edge, z_base, {"type": "arch_window", "u_m": uc, "z0_m": z_sill,
                                        "w_m": w, "h_m": wh, "lights": win.get("lights", 2)}, parts)
            else:
                _window(edge, z_base, uc, z_sill, w, wh, parts,
                        lights=win.get("lights", 2), bars_m=win.get("bars_m"))
                lun = win.get("lunette")
                if lun:                                     # semicircular panel above the window
                    zl = z_sill + wh + lun.get("gap_m", 0.12)
                    r = lun.get("r_m", w / 2)
                    parts.append(_edge_box(edge, z_base, uc - w / 2 - 0.12, uc + w / 2 + 0.12, zl - 0.1, zl,
                                           0.0, 0.14, WALL))
                    _outline_window(edge, z_base, _arch_outline(uc, zl, 2 * r, r), _arch_outline(uc, zl, 2 * r, r, 0.1),
                                    parts)
        for f in feats:
            _feature(edge, z_base, f, parts)
        orn = spec.get("pier_ornaments")
        if orn and i in orn["edges"]:
            for uc in pil_us[1:-1]:
                _fleur_rod(edge, z_base, uc, orn["z_top_m"], orn.get("rod_m", 1.5), parts, d0=pil["d"] if pil else 0.0)
        door = spec.get("door")
        if door and L > door["w"] + 1.0:
            uc = L - door["u_center_from_end_m"]
            parts.append(_edge_box(edge, z_base, uc - door["w"] / 2, uc + door["w"] / 2, spec.get("plinth_m", 0.0),
                                   spec.get("plinth_m", 0.0) + door["h"], 0.0, 0.05, FRAME))
            parts.append(_edge_box(edge, z_base, uc - door["w"] / 2 - 0.4, uc + door["w"] / 2 + 0.4,
                                   spec.get("plinth_m", 0.0) + door["h"] + 0.3,
                                   spec.get("plinth_m", 0.0) + door["h"] + 0.5, 0.0, 1.2, WALL))   # small canopy
    return [p for p in parts if p]


GRIME_BAND = {"base_damp": 0, "streaks": 1, "soot": 2, "blotch": 3}   # rows of the grime_decals atlas
DECAL_OFFSET_M = 0.012                                       # in front of the wall plane


def _decal_quad(edge, z_base, u0, u1, z0, z1, band, u_off, L):
    """Alpha decal on the wall surface; UV u in metres, v inside the atlas band."""
    u0, u1 = max(u0, 0.0), min(u1, L)
    if u1 - u0 < 0.05 or z1 - z0 < 0.05:
        return None
    c, s = edge["dir"]
    nx, ny = edge["normal"]
    ax, ay = edge["a"]

    def world(u, z):
        return (ax + c * u + nx * DECAL_OFFSET_M, ay + s * u + ny * DECAL_OFFSET_M, z_base + z)

    v0, v1 = band * 0.25 + 0.004, (band + 1) * 0.25 - 0.004
    verts = [world(u0, z0), world(u1, z0), world(u1, z1), world(u0, z1)]
    uvs = [(u0 + u_off, v0), (u1 + u_off, v0), (u1 + u_off, v1), (u0 + u_off, v1)]
    return {"verts": verts, "faces": [(0, 1, 2, 3)], "uvs": uvs, "material_indices": [GRIME]}


def weathering_geometry(ring, z_base, top_z, spec, cfg, z_start=0.0, seed=0):
    """Weathering decals for one facade spec (see GRIME_BAND):
      base_m          rising damp at the foot of walls standing on the ground
      streaks_m       run-off below every cornice / string course
      sill_streaks_m  run-off below every window sill
      soot_m          soiling under the eave / parapet
      blotches_per_10m  free stains on open wall
    The decals sit DECAL_OFFSET_M in front of the wall plane: projecting
    frames, sills and glass stay in front of them."""
    import random
    parts = []
    for i, edge, L in _facade_edges(ring, spec):
        rnd = random.Random(seed * 1009 + i)
        off = lambda: rnd.uniform(0.0, 40.0)
        if cfg.get("base_m") and z_start <= 0.0:
            h = cfg["base_m"] * rnd.uniform(0.85, 1.15)
            parts.append(_decal_quad(edge, z_base, 0.0, L, 0.0, h, GRIME_BAND["base_damp"], off(), L))
        if cfg.get("streaks_m"):
            for zc in spec.get("cornices_z", []):
                if zc - z_start > 0.6:
                    h = min(cfg["streaks_m"] * rnd.uniform(0.8, 1.3), zc - z_start - 0.1)
                    parts.append(_decal_quad(edge, z_base, 0.0, L, zc - h, zc, GRIME_BAND["streaks"], off(), L))
        if cfg.get("sill_streaks_m"):
            for uc, z_sill, w, wh, win in _window_slots(spec, i, L):
                if z_sill - z_start < 0.5:
                    continue
                h = min(cfg["sill_streaks_m"] * rnd.uniform(0.6, 1.4), z_sill - z_start - 0.1)
                top = z_sill - 0.06
                parts.append(_decal_quad(edge, z_base, uc - w / 2 - 0.05, uc + w / 2 + 0.05, top - h, top,
                                         GRIME_BAND["streaks"], off(), L))
        if cfg.get("soot_m"):
            h = cfg["soot_m"] * rnd.uniform(0.8, 1.2)
            parts.append(_decal_quad(edge, z_base, 0.0, L, top_z - h, top_z, GRIME_BAND["soot"], off(), L))
        n_blot = int(round(L / 10.0 * cfg.get("blotches_per_10m", 0.0) + rnd.random() * 0.5))
        for _ in range(n_blot):
            w, h = rnd.uniform(1.5, 4.5), rnd.uniform(1.0, 2.5)
            u = rnd.uniform(0.0, max(L - w, 0.0))
            z = rnd.uniform(z_start + 0.3, max(top_z - h - 0.3, z_start + 0.3))
            parts.append(_decal_quad(edge, z_base, u, u + w, z, z + h, GRIME_BAND["blotch"], off(), L))
    return [p for p in parts if p]


def rect_ring(center, size, direction):
    """Rectangle (CCW) centred on center, side size[0] along direction."""
    (cx, cy), (w, d) = center, size
    ux, uy = direction
    vx, vy = -uy, ux
    pts = [(cx + sx * ux * w / 2 + sy * vx * d / 2, cy + sx * uy * w / 2 + sy * vy * d / 2)
           for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def roof_geometry(ring, z_eave, cfg):
    """Pitched roof over a footprint: "hip" (sloped sides up to an inset flat
    top) or "pyramid" (to the centroid), with an eave overhang and soffit."""
    eave = inset_ring(ring, -cfg.get("overhang_m", 0.0))
    z_top = z_eave + cfg["rise_m"]
    verts, faces, uvs, mats = [], [], [], []

    def add_vert(p, z):
        verts.append((p[0], p[1], z))
        uvs.append((p[0] / 2.0, p[1] / 2.0 + z / 2.0))
        return len(verts) - 1

    n = len(ring)
    e_idx = [add_vert(p, z_eave) for p in eave]
    w_idx = [add_vert(p, z_eave) for p in ring]
    for i in range(n):                                     # soffit (faces down)
        j = (i + 1) % n
        faces.append((w_idx[i], w_idx[j], e_idx[j], e_idx[i]))
        mats.append(WALL)
    if cfg["type"] == "pyramid":
        cx = sum(p[0] for p in ring) / n
        cy = sum(p[1] for p in ring) / n
        apex = add_vert((cx, cy), z_top)
        for i in range(n):
            faces.append((e_idx[i], e_idx[(i + 1) % n], apex))
            mats.append(TILE)
        if cfg.get("finial_m"):                            # spike on the apex
            spike = tube([(cx, cy, z_top - 0.1), (cx, cy, z_top + cfg["finial_m"])], 0.05, 6, PLINTH, radius_end=0.015)
            base = len(verts)
            verts += spike["verts"]
            uvs += spike["uvs"]
            faces += [tuple(i + base for i in f) for f in spike["faces"]]
            mats += spike["material_indices"]
    else:
        ti = cfg["top_inset_m"]
        if cfg.get("top_inset_short_m") is not None:     # longer ridge: short (end) edges inset less
            lens = [math.dist(ring[i], ring[(i + 1) % n]) for i in range(n)]
            ti = [cfg["top_inset_short_m"] if l < 0.85 * max(lens) else cfg["top_inset_m"] for l in lens]
        top = [add_vert(p, z_top) for p in inset_ring(ring, ti)]
        for i in range(n):
            j = (i + 1) % n
            faces.append((e_idx[i], e_idx[j], top[j], top[i]))
            mats.append(TILE)
        faces.append(tuple(top))
        mats.append(TILE)
    return {"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats}


def dormer_geometry(ring, ground_z, wall_top, cfg):
    """Dormers on a hipped roof: a small walled volume whose front stands
    inset_m behind the wall line (its lower part is buried in the roof slope),
    a row of windows and its own little hipped roof.
    cfg["edges"] = {edge index: [u positions along that edge]}."""
    parts = []
    frames = edge_frames(ring)
    w, h, dep = cfg["w_m"], cfg["h_m"], cfg["depth_m"]
    z0 = wall_top + cfg["base_above_eave_m"]
    for idx, us in cfg["edges"].items():
        edge = frames[int(idx)]
        b = edge["bearing"]
        win = cfg["window"]
        facade = {"bearing_range": [(b - 15) % 360, (b + 15) % 360], "plinth_m": 0.0, "bay_m": 99.0,
                  "min_edge_m": 1.0, "pilaster": None, "cornices_z": [z0 + h - 0.2], "cornice_depth_m": 0.12,
                  "floors": [{"z": [z0, z0 + h], "window": win}]}
        for u in us:
            back = cfg["inset_m"] + dep / 2.0
            cx = edge["a"][0] + edge["dir"][0] * u - edge["normal"][0] * back
            cy = edge["a"][1] + edge["dir"][1] * u - edge["normal"][1] * back
            parts.append(part_geometry(rect_ring((cx, cy), (w, dep), edge["dir"]), ground_z, z0 + h, facade,
                                       base_m=z0, roof=cfg.get("roof")))
    return parts


def _circle_window(edge, z_base, uc, zc, r, parts, segments=16, frame_m=0.12):
    """Round window (porthole): glass disc and a frame ring on the wall."""
    ring_in = [(uc + r * math.cos(2 * math.pi * k / segments), zc + r * math.sin(2 * math.pi * k / segments))
               for k in range(segments)]
    ring_out = [(uc + (r + frame_m) * math.cos(2 * math.pi * k / segments),
                 zc + (r + frame_m) * math.sin(2 * math.pi * k / segments)) for k in range(segments)]
    _outline_window(edge, z_base, ring_in, ring_out, parts)


def _arch_outline(uc, z_sill, w, h, grow=0.0, segments=12):
    """Round-headed window outline (CCW in u, z); grow enlarges it (frame)."""
    r = w / 2 + grow
    z_spring = z_sill + h - w / 2
    pts = [(uc - r, z_sill - grow), (uc + r, z_sill - grow)]
    pts += [(uc + r * math.cos(math.pi * k / segments), z_spring + r * math.sin(math.pi * k / segments))
            for k in range(segments + 1)]
    return pts


def _feature(edge, z_base, f, parts):
    """One-off facade features at a position along an edge."""
    if f["type"] == "arch_window":                          # large round-headed window with mullions
        uc, z0, w, h = f["u_m"], f["z0_m"], f["w_m"], f["h_m"]
        _outline_window(edge, z_base, _arch_outline(uc, z0, w, h), _arch_outline(uc, z0, w, h, 0.14), parts)
        n = f.get("lights", 4)
        r, z_spring = w / 2, z0 + h - w / 2
        for k in range(1, n):
            um = uc - r + w * k / n
            top = z_spring + math.sqrt(max(r * r - (um - uc) ** 2, 0.0))
            parts.append(_edge_box(edge, z_base, um - 0.04, um + 0.04, z0, top, 0.0, 0.09, FRAME))
        parts.append(_edge_box(edge, z_base, uc - r, uc + r, z_spring - 0.04, z_spring + 0.04, 0.0, 0.09, FRAME))
        parts.append(_edge_box(edge, z_base, uc - r - 0.2, uc + r + 0.2, z0 - 0.22, z0 - 0.08, 0.0, 0.16, WALL))
    elif f["type"] == "round_cluster":                      # small arched window ringed by round windows
        uc, z0, w, h = f["u_m"], f["z0_m"], f.get("center_w_m", 0.6), f.get("center_h_m", 1.4)
        _outline_window(edge, z_base, _arch_outline(uc, z0, w, h), _arch_outline(uc, z0, w, h, 0.1), parts)
        zc, R, r = z0 + h - w / 2, f.get("ring_radius_m", 0.75), f.get("round_radius_m", 0.17)
        for a in f.get("angles_deg", [0, 30, 60, 90, 120, 150, 180]):
            _circle_window(edge, z_base, uc + R * math.cos(math.radians(a)), zc + R * math.sin(math.radians(a)),
                           r, parts, segments=10, frame_m=0.07)
        for side in (-1, 1):                                # lower round windows at the sides
            _circle_window(edge, z_base, uc + side * R, z0 + 0.35, r, parts, segments=10, frame_m=0.07)
    elif f["type"] == "image_panel":                        # flat quad with UV 0..1 (logo / photo texture)
        u0, u1, z0, z1, d = f["u_m"] - f["w_m"] / 2, f["u_m"] + f["w_m"] / 2, f["z0_m"], f["z1_m"], f.get("d_m", 0.02)
        c, s = edge["dir"]
        ax, ay = edge["a"]
        nx, ny = s, -c
        world = lambda u, z: (ax + c * u + nx * d, ay + s * u + ny * d, z_base + z)
        parts.append({"verts": [world(u0, z0), world(u1, z0), world(u1, z1), world(u0, z1)],
                      "faces": [(0, 1, 2, 3)], "uvs": [(0, 0), (1, 0), (1, 1), (0, 1)],
                      "material_indices": [SLOT_BY_NAME[f.get("slot", "extra_0")]]})
    elif f["type"] == "box":                                # plain block on the wall (recess strip, logo panel)
        parts.append(_edge_box(edge, z_base, f["u_m"] - f["w_m"] / 2, f["u_m"] + f["w_m"] / 2, f["z0_m"], f["z1_m"],
                               f.get("d0_m", 0.0), f.get("d1_m", 0.1), SLOT_BY_NAME[f.get("slot", "wall")]))
    elif f["type"] == "panel":                              # moulded frame round a frieze panel
        u0, u1, z0, z1, t = f["u_m"] - f["w_m"] / 2, f["u_m"] + f["w_m"] / 2, f["z0_m"], f["z1_m"], 0.07
        for a, b, c, d in ((u0, u1, z0, z0 + t), (u0, u1, z1 - t, z1), (u0, u0 + t, z0, z1), (u1 - t, u1, z0, z1)):
            parts.append(_edge_box(edge, z_base, a, b, c, d, 0.0, 0.05, WALL))


def _fleur_rod(edge, z_base, uc, z_top, rod, parts, d0=0.0):
    """Wrought-iron wall ornament: a fleur-de-lis on top of a thin rod that
    runs diagonally down the pier (simplified silhouette)."""
    def world(u, z, d):
        return (edge["a"][0] + edge["dir"][0] * u + edge["normal"][0] * d,
                edge["a"][1] + edge["dir"][1] * u + edge["normal"][1] * d, z_base + z)
    parts.append(tube([world(uc, z_top - 0.15, d0 + 0.06), world(uc - 0.35, z_top - rod, d0 + 0.04)], 0.02, 6, PLINTH))
    for u0, u1, z0, z1 in ((uc - 0.035, uc + 0.035, z_top - 0.3, z_top + 0.18),     # centre petal
                           (uc - 0.13, uc + 0.13, z_top - 0.12, z_top - 0.07),       # band
                           (uc - 0.17, uc - 0.1, z_top - 0.12, z_top + 0.06),        # side petals
                           (uc + 0.1, uc + 0.17, z_top - 0.12, z_top + 0.06)):
        parts.append(_edge_box(edge, z_base, u0, u1, z0, z1, d0 + 0.02, d0 + 0.08, PLINTH))


def _outline_window(edge, z_base, ring_in, ring_out, parts):
    """Glass face (ring_in, CCW in u/z) set in a frame band out to ring_out."""
    segments = len(ring_in)
    yaw = math.atan2(edge["dir"][1], edge["dir"][0])
    c, s = math.cos(yaw), math.sin(yaw)
    ax, ay = edge["a"]

    def world(u, z, d):
        y = -d
        return (ax + u * c - y * s, ay + u * s + y * c, z + z_base)

    verts, faces, uvs, mats = [], [], [], []
    glass = [len(verts) + k for k in range(segments)]
    verts += [world(u, z, 0.02) for u, z in ring_in]
    inner = [len(verts) + k for k in range(segments)]
    verts += [world(u, z, 0.07) for u, z in ring_in]
    outer = [len(verts) + k for k in range(segments)]
    verts += [world(u, z, 0.07) for u, z in ring_out]
    uvs += [(v[0], v[2]) for v in verts]
    faces.append(tuple(glass))                              # CCW in (u, z) -> faces outward
    mats.append(GLASS)
    for k in range(segments):
        j = (k + 1) % segments
        faces.append((inner[k], outer[k], outer[j], inner[j]))
        mats.append(FRAME)
    parts.append({"verts": verts, "faces": faces, "uvs": uvs, "material_indices": mats})


def part_geometry(ring, ground_z, height, facade_spec, base_m=0.0, foundation=1.0, roof=None):
    """Closed massing prism from ground_z + base_m (parts standing on the
    ground get a foundation below it) up to ground_z + height, plus facade
    elements and an optional pitched roof. Raised parts (base_m > 0, e.g. a
    bridge) also get a bottom face. Facade heights are metres above ground_z."""
    bottom = ground_z + base_m - (foundation if base_m == 0 else 0.0)
    prism = building_geometry(ring, [], bottom, ground_z + height)
    prism["material_indices"] = [WALL if m == 0 else ROOF for m in prism["material_indices"]]
    parts = [prism]
    if base_m > 0:                                          # underside of a raised volume
        under ={"verts": [(x, y, bottom) for x, y in ring], "uvs": [(x, y) for x, y in ring],
                 "faces": [tuple(range(len(ring) - 1, -1, -1))], "material_indices": [WALL]}
        parts.append(under)
    for spec in [facade_spec] + facade_spec.get("also", []):   # "also": extra specs for other edges
        parts += facade_elements(ring, ground_z, height, spec, z_start=base_m)
    if roof:
        parts.append(roof_geometry(ring, ground_z + height, roof))
        step = roof.get("rafters_every_m")
        if step:                                            # exposed rafter ends under the eave
            for edge in edge_frames(ring):
                if edge is None:
                    continue
                n = int(edge["length"] / step)
                for k in range(1, n):
                    u = edge["length"] * k / n
                    parts.append(_edge_box(edge, ground_z, u - 0.05, u + 0.05, height - 0.2, height - 0.01,
                                           0.0, roof["overhang_m"] - 0.05, WALL))
    return merge([p for p in parts if p])


def canopy_geometry(edge, z_base, cfg, text_cb=None):
    """Entrance canopy slab, pillars and gold torch ornaments on one edge."""
    u0, u1 = cfg["u_range"]
    z, th, dep = cfg["z_m"], cfg["thickness_m"], cfg["depth_m"]
    parts = [_edge_box(edge, z_base, u0, u1, z, z + th, 0.0, dep, WALL)]
    n = cfg["pillars"]
    torch = cfg.get("torches")
    pillar_us = [u0 + 0.6 + (u1 - u0 - 1.2) * k / max(n - 1, 1) for k in range(n)]
    for k, uc in enumerate(pillar_us):
        parts.append(_edge_box(edge, z_base, uc - cfg["pillar_w_m"] / 2, uc + cfg["pillar_w_m"] / 2,
                               0.0, z, dep - 0.9, dep - 0.9 + cfg["pillar_w_m"], WALL))
        if k + 1 < n:                                      # dark doorway / iron gate between pillars
            a, b = uc + cfg["pillar_w_m"] / 2 + 0.45, pillar_us[k + 1] - cfg["pillar_w_m"] / 2 - 0.45
            parts.append(_edge_box(edge, z_base, a, b, cfg.get("plinth_m", 0.9), z - 0.9, 0.0, 0.03, GLASS))
            parts.append(_edge_box(edge, z_base, a - 0.12, b + 0.12, z - 0.9, z - 0.75, 0.0, 0.08, FRAME))
        if torch:                                          # torch ornament against the wall above the pillar
            px = edge["a"][0] + edge["dir"][0] * uc + edge["normal"][0] * 0.45
            py = edge["a"][1] + edge["dir"][1] * uc + edge["normal"][1] * 0.45
            zt = z_base + z + th
            parts.append(lathe([(0.0, zt), (torch["radius_bottom_m"] * 0.8, zt), (torch["radius_bottom_m"], zt + 0.1),
                                (torch["radius_top_m"], zt + torch["height_m"]), (torch["radius_top_m"] * 0.85,
                                                                                  zt + torch["height_m"] + 0.03)],
                               14, GOLD, cap_top=True, cx=px, cy=py))
    return merge([p for p in parts if p])


def flagpole_positions(ring, edges, offset_m, spacing_m):
    """Points along a run of edges, offset outward (e.g. flag poles on a plaza)."""
    frames = edge_frames(ring)
    pts, carry = [], spacing_m / 2.0
    for i in range(edges[0], edges[1] + 1):
        e = frames[i % len(frames)]
        if e is None:
            continue
        s = carry
        while s < e["length"]:
            pts.append((e["a"][0] + e["dir"][0] * s + e["normal"][0] * offset_m,
                        e["a"][1] + e["dir"][1] * s + e["normal"][1] * offset_m))
            s += spacing_m
        carry = s - e["length"]
    return pts


# =============================================================================
# Round towers, statues, lanterns, weeds
# =============================================================================
def round_tower_geometry(cx, cy, gz, cfg):
    """Round tower: shaft, a lantern drum with a ring of windows, a cornice
    ring and tiered (pagoda-like) roofs, optional finial. Heights above gz."""
    seg = cfg.get("segments", 16)
    s, ln, cor = cfg["shaft"], cfg["lantern"], cfg["cornice"]
    parts = [lathe([(s["r"], gz + s["z0"]), (s["r"], gz + ln["z0"]), (ln["r"], gz + ln["z0"]),
                    (ln["r"], gz + ln["z1"]), (cor["r"], gz + ln["z1"]), (cor["r"], gz + ln["z1"] + cor["h"])],
                   seg, WALL, cap_top=True, cx=cx, cy=cy)]
    if s["z0"] > 0:                                         # underside if it does not reach the ground
        parts.append({"verts": [(cx + s["r"] * math.cos(-2 * math.pi * k / seg),
                                 cy + s["r"] * math.sin(-2 * math.pi * k / seg), gz + s["z0"]) for k in range(seg)],
                      "faces": [tuple(range(seg))], "uvs": [(0.0, 0.0)] * seg, "material_indices": [WALL]})
    n = ln.get("windows", 0)
    for k in range(n):                                      # windows around the lantern drum
        a = 2 * math.pi * (k + 0.5) / n
        edge = {"a": (cx + ln["r"] * math.cos(a), cy + ln["r"] * math.sin(a)), "dir": (-math.sin(a), math.cos(a))}
        z0 = (ln["z0"] + ln["z1"] - ln["win_h"]) / 2.0
        _window(edge, gz, 0.0, z0, ln["win_w"], ln["win_h"], parts, lights=1)
    z = gz + ln["z1"] + cor["h"]
    for j, (r_bot, r_top, h) in enumerate(cfg["tiers"]):    # pagoda roofs, each with a skirt underside
        prof = [(cor["r"] if j == 0 else cfg["tiers"][j - 1][1], z), (r_bot, z), (r_top, z + h)]
        parts.append(lathe(prof, seg, TILE, cap_top=r_top > 1e-6, cx=cx, cy=cy))
        z += h
        if j + 1 < len(cfg["tiers"]) and cfg.get("drum_m"):  # short drum between two tiers
            parts.append(lathe([(r_top, z), (r_top, z + cfg["drum_m"])], seg, WALL, cap_top=False, cx=cx, cy=cy))
            z += cfg["drum_m"]
    if cfg.get("finial_m"):
        parts.append(tube([(cx, cy, z - 0.05), (cx, cy, z + cfg["finial_m"])], 0.04, 6, PLINTH, radius_end=0.012))
        parts.append(uv_sphere((cx, cy, z + cfg["finial_m"] * 0.4), 0.07, 4, 8, PLINTH))
    return merge([p for p in parts if p])


def lathe_part_geometry(cx, cy, gz, cfg):
    """Revolved part (minarets, domes): cfg["sections"] = [{"slot", "profile":
    [[r, z], ...] bottom -> top, "cap"}], "segments" (8 = octagonal),
    optional "finial" = {"z0", "z1", "r", "slot", "balls": [z, ...]}. z above gz."""
    seg = cfg.get("segments", 16)
    parts = []
    for sec in cfg["sections"]:
        parts.append(lathe([(r, gz + z) for r, z in sec["profile"]], seg, SLOT_BY_NAME[sec.get("slot", "wall")],
                           cap_top=sec.get("cap", False), cx=cx, cy=cy))
    f = cfg.get("finial")
    if f:
        slot = SLOT_BY_NAME[f.get("slot", "plinth")]
        parts.append(tube([(cx, cy, gz + f["z0"]), (cx, cy, gz + f["z1"])], f.get("r", 0.08), 8, slot,
                          radius_end=f.get("r", 0.08) * 0.3))
        for zb in f.get("balls", []):
            parts.append(uv_sphere((cx, cy, gz + zb), f.get("ball_r", 0.25), 6, 10, slot))
    return merge(parts)


def _rotated(geo, yaw, pitch_x=0.0, roll_y=0.0, origin=(0.0, 0.0, 0.0)):
    """Rotate a local geometry (about X, then Y, then Z) and move it to origin."""
    cx_, sx_ = math.cos(pitch_x), math.sin(pitch_x)
    cy_, sy_ = math.cos(roll_y), math.sin(roll_y)
    cz_, sz_ = math.cos(yaw), math.sin(yaw)
    out = []
    for x, y, z in geo["verts"]:
        y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
        x, z = x * cy_ + z * sy_, -x * sy_ + z * cy_
        x, y = x * cz_ - y * sz_, x * sz_ + y * cz_
        out.append((x + origin[0], y + origin[1], z + origin[2]))
    return dict(geo, verts=out)


def _solid(g, material):
    g["material_indices"] = [material] * len(g["faces"])
    return g


def _ellipsoid(center, radii, rings=8, segments=12, material=WALL):
    g = uv_sphere((0.0, 0.0, 0.0), 1.0, rings, segments, material)
    cx, cy, cz = center
    rx, ry, rz = radii
    return dict(g, verts=[(cx + x * rx, cy + y * ry, cz + z * rz) for x, y, z in g["verts"]])


def statue_geometry(x, y, z, facing_deg, length):
    """Maung (tiger) statue in a pouncing pose on a small plinth, as on the JPO
    roof ridge (user photos 2026-10-02). Local +Y = the way the tiger faces.
    Proportions are a sculpted approximation (length = nose to rump)."""
    k = length / 1.2
    yaw = -math.radians(facing_deg)
    parts = [_solid(box(0.0, -0.05 * k, 0.0, 0.34 * k, 0.95 * k, 0.12 * k), WALL)]          # plinth on the ridge
    body = _ellipsoid((0.0, 0.0, 0.0), (0.17 * k, 0.48 * k, 0.19 * k), 8, 14)
    parts.append(_rotated(body, 0.0, pitch_x=math.radians(22), origin=(0.0, -0.02 * k, 0.5 * k)))   # rearing body
    parts.append(_ellipsoid((0.0, 0.38 * k, 0.74 * k), (0.15 * k, 0.15 * k, 0.17 * k), 8, 12))       # shoulders
    parts.append(_ellipsoid((0.0, 0.5 * k, 0.9 * k), (0.12 * k, 0.13 * k, 0.12 * k), 8, 12))         # head
    parts.append(_ellipsoid((0.0, 0.62 * k, 0.86 * k), (0.07 * k, 0.08 * k, 0.06 * k), 6, 10))       # muzzle
    for side in (-1, 1):
        parts.append(_ellipsoid((side * 0.075 * k, 0.47 * k, 1.01 * k), (0.035 * k, 0.025 * k, 0.045 * k), 4, 6))  # ears
        # front legs reaching forward and down (pounce), with paws
        parts.append(tube([(side * 0.1 * k, 0.4 * k, 0.68 * k), (side * 0.11 * k, 0.58 * k, 0.52 * k),
                           (side * 0.11 * k, 0.72 * k, 0.4 * k)], 0.06 * k, 8, WALL, radius_end=0.045 * k))
        parts.append(_ellipsoid((side * 0.11 * k, 0.76 * k, 0.38 * k), (0.055 * k, 0.07 * k, 0.04 * k), 4, 8))
        # hind legs folded on the plinth
        parts.append(tube([(side * 0.12 * k, -0.32 * k, 0.42 * k), (side * 0.13 * k, -0.22 * k, 0.22 * k),
                           (side * 0.12 * k, -0.34 * k, 0.12 * k)], 0.075 * k, 8, WALL, radius_end=0.05 * k))
    parts.append(tube([(0.0, -0.46 * k, 0.4 * k), (0.0, -0.66 * k, 0.42 * k), (0.0, -0.78 * k, 0.6 * k),
                       (0.0, -0.74 * k, 0.8 * k)], 0.035 * k, 6, WALL, radius_end=0.022 * k))      # tail curling up
    return _rotated(merge(parts), yaw, origin=(x, y, z))


def lantern_geometry(x, y, z, post_m=1.0):
    """Lantern on a square stone post (JPO): post WALL, frame FRAME, glass GLASS."""
    parts = [_solid(box(x, y, z, 0.38, 0.38, post_m), WALL),
             _solid(box(x, y, z + post_m, 0.48, 0.48, 0.08), WALL)]
    zb = z + post_m + 0.08
    parts.append(lathe([(0.0, zb), (0.12, zb), (0.12, zb + 0.06)], 4, FRAME, cap_top=False, cx=x, cy=y))
    parts.append(lathe([(0.12, zb + 0.06), (0.17, zb + 0.5)], 4, GLASS, cap_top=False, cx=x, cy=y))
    parts.append(lathe([(0.17, zb + 0.5), (0.22, zb + 0.52), (0.04, zb + 0.72)], 4, FRAME, cap_top=True, cx=x, cy=y))
    for k in range(4):                                      # corner bars
        a = math.pi / 2 * k
        parts.append(tube([(x + 0.12 * math.cos(a), y + 0.12 * math.sin(a), zb + 0.06),
                           (x + 0.17 * math.cos(a), y + 0.17 * math.sin(a), zb + 0.5)], 0.012, 4, FRAME))
    parts.append(uv_sphere((x, y, zb + 0.78), 0.05, 4, 8, FRAME))
    return merge(parts)


def _tuft(x, y, z, rnd, scale=1.0):
    """Clump of grass blades (single triangles, double-sided material)."""
    verts, faces = [], []
    for _ in range(rnd.randint(6, 11)):
        a = rnd.uniform(0, 2 * math.pi)
        lean = rnd.uniform(0.05, 0.25) * scale
        h = rnd.uniform(0.12, 0.35) * scale
        bx, by = x + math.cos(a) * 0.03, y + math.sin(a) * 0.03
        px, py = -math.sin(a) * 0.012 * scale, math.cos(a) * 0.012 * scale
        base = len(verts)
        verts += [(bx - px, by - py, z), (bx + px, by + py, z),
                  (bx + math.cos(a) * lean, by + math.sin(a) * lean, z + h)]
        faces.append((base, base + 1, base + 2))
    return {"verts": verts, "faces": faces, "uvs": [(0.0, 0.0), (1.0, 0.0), (0.5, 1.0)] * len(faces),
            "material_indices": [WALL] * len(faces)}


def weeds_geometry(ring, z_base, spec, z_start=0.0, seed=0):
    """Weeds on the balcony floor and on top of window lunettes (facade spec "weeds")."""
    import random
    cfg = spec.get("weeds")
    if not cfg:
        return []
    parts = []
    for i, edge, L in _facade_edges(ring, spec):
        rnd = random.Random(seed * 7919 + i)

        def at(u, d, z, scale=1.0):
            px = edge["a"][0] + edge["dir"][0] * u + edge["normal"][0] * d
            py = edge["a"][1] + edge["dir"][1] * u + edge["normal"][1] * d
            parts.append(_tuft(px, py, z_base + z, rnd, scale))

        bal = spec.get("balustrade")
        if bal and cfg.get("balcony"):
            u = rnd.uniform(0.0, cfg["every_m"])
            while u < L:
                if rnd.random() < cfg["prob"]:
                    at(u, rnd.uniform(0.35, bal["d_m"] - 0.1), bal["z_m"], rnd.uniform(0.7, 1.2))   # tips stay off the wall
                u += cfg["every_m"] * rnd.uniform(0.5, 1.5)
        if cfg.get("lunettes"):
            for uc, z_sill, w, wh, win in _window_slots(spec, i, L):
                lun = win.get("lunette")
                if lun and rnd.random() < cfg["prob"] + 0.3:
                    zl = z_sill + wh + lun.get("gap_m", 0.12)
                    for _ in range(rnd.randint(2, 4)):
                        at(uc + rnd.uniform(-0.5, 0.5) * w, 0.08, zl + lun.get("r_m", w / 2) * 0.6,
                           rnd.uniform(0.8, 1.6))
    return parts


def _edge_point(footprints, ground, ref):
    """Position + facing for an item placed relative to a footprint edge.
    ref: building_id, edge, u_m (along the edge), inset_m (inwards, default 0),
    offset_m (towards the facing, default 0.06), facing = "normal" (default,
    the wall of that edge) | "+u" / "-u" (a wall across the edge, e.g. the
    inner face of a pylon cut at u_m)."""
    edge = edge_frames(footprints[ref["building_id"]])[ref["edge"]]
    gz = ground[ref["building_id"]]
    facing = {"normal": edge["normal"], "+u": edge["dir"],
              "-u": (-edge["dir"][0], -edge["dir"][1])}[ref.get("facing", "normal")]
    off = ref.get("offset_m", 0.06)
    depth = ref.get("inset_m", 0.0)
    x = edge["a"][0] + edge["dir"][0] * ref["u_m"] - edge["normal"][0] * depth + facing[0] * off
    y = edge["a"][1] + edge["dir"][1] * ref["u_m"] - edge["normal"][1] * depth + facing[1] * off
    return x, y, gz, facing


def build_landmark(spec, footprints, ground):
    """Turn a landmark spec into geometry.

    footprints: {building_id: outer ring (CCW)}; ground: {building_id: ground z}
    Returns (objects [(name, geometry, {slot name: catalog material})], letterings [dict]).
    The object named "grime" holds the alpha-blended weathering decals."""
    global _LIT
    _LIT = spec.get("lit_windows")
    objects, decals = [], []
    base_weather = spec.get("weathering", {})
    for pi, part in enumerate(spec["parts"]):
        ring = footprints[part["building_id"]]
        gz = ground[part["building_id"]]
        mats = dict(part.get("materials", {}))
        if part.get("wall_material"):
            mats["wall"] = part["wall_material"]
        if "round" in part:                                 # round tower
            cx, cy = part["round"]["center"]
            objects.append((part["name"], round_tower_geometry(cx, cy, gz, part["round"]), mats))
            continue
        if "lathe" in part:                                 # minaret / dome
            cfg = dict(spec.get("lathe_templates", {}).get(part["lathe"].get("template"), {}), **part["lathe"])
            cx, cy = cfg["center"]
            objects.append((part["name"], lathe_part_geometry(cx, cy, gz, cfg), mats))
            continue
        if "rect" in part:                                  # e.g. a tower not in the OSM footprint
            r = part["rect"]
            ref = edge_frames(ring)[r["align_to_edge"]]
            ring = rect_ring(r["center"], r["size"], ref["dir"])
        if "u_range" in part:
            e = edge_frames(ring)[part["frontage_edge"]]
            ring = slice_ring(ring, e["a"], e["dir"], *part["u_range"])
            if not ring:
                continue
        if part.get("inset_m"):
            ring = inset_ring(ring, part["inset_m"])
        facade = spec["facades"][part["facade"]]
        base_m = part.get("base_m", 0.0)
        geo = part_geometry(ring, gz, part["height_m"], facade, base_m=base_m, roof=part.get("roof"))
        if part.get("dormers"):
            geo = merge([geo] + dormer_geometry(ring, gz, part["height_m"], part["dormers"]))
        objects.append((part["name"], geo, mats))
        for fi, fspec in enumerate([facade] + facade.get("also", [])):
            w = fspec.get("weathering", {})
            if w is not False and part.get("weathering") is not False:
                cfg = dict(base_weather, **w, **(part.get("weathering") or {}))
                if cfg:
                    decals += weathering_geometry(ring, gz, part["height_m"], fspec, cfg, z_start=base_m,
                                                  seed=pi * 31 + fi)
            weeds = weeds_geometry(ring, gz, fspec, z_start=base_m, seed=pi * 31 + fi)
            if weeds:
                objects.append((f"{part['name']}_weeds{fi}", merge(weeds), {"wall": "weeds"}))

    letterings = []
    c = spec.get("canopy")
    if c:
        edge = edge_frames(footprints[c["building_id"]])[c["frontage_edge"]]
        gz = ground[c["building_id"]]
        objects.append(("canopy", canopy_geometry(edge, gz, c), {}))
        if c.get("letters"):
            um = sum(c["u_range"]) / 2.0
            letterings.append(dict(c["letters"], material="gold",
                                   location=(edge["a"][0] + edge["dir"][0] * um + edge["normal"][0] * (c["depth_m"] - 0.12),
                                             edge["a"][1] + edge["dir"][1] * um + edge["normal"][1] * (c["depth_m"] - 0.12),
                                             gz + c["z_m"] + c["thickness_m"]),
                                   facing=edge["normal"]))
    for lt in spec.get("letterings", []):                   # lettering on a wall / frieze
        x, y, gz, facing = _edge_point(footprints, ground, lt)
        letterings.append(dict(lt, location=(x, y, gz + lt["z_m"]), facing=facing))

    statues = []
    for st in spec.get("statues", []):
        x, y, gz, facing = _edge_point(footprints, ground, st)
        statues.append(statue_geometry(x, y, gz + st["z_m"], math.degrees(math.atan2(facing[0], facing[1])),
                                       st.get("length_m", 1.2)))
    if statues:
        objects.append(("statues", merge(statues), {"wall": spec.get("statue_material", "statue_stone")}))
    lanterns = []
    for ln in spec.get("lanterns", []):
        x, y, gz, _ = _edge_point(footprints, ground, ln)
        lanterns.append(lantern_geometry(x, y, gz + ln.get("z_m", 0.0), ln.get("post_m", 1.0)))
    if lanterns:
        objects.append(("lanterns", merge(lanterns), spec.get("lantern_materials", {})))

    groups = spec.get("flagpoles") or []
    for k, f in enumerate(groups if isinstance(groups, list) else [groups]):
        ring = footprints[f["building_id"]]
        gz = ground[f["building_id"]]
        poles = [flagpole_geometry(p, gz, f["height_m"])
                 for p in flagpole_positions(ring, f["edges"], f["offset_m"], f["spacing_m"])]
        if poles:
            objects.append((f"flagpoles_{k}" if k else "flagpoles", merge(poles), {}))
    if decals:
        objects.append(("grime", merge(decals), {}))
    return objects, letterings


def flagpole_geometry(xy, z_base, height):
    x, y = xy
    return merge([tube([(x, y, z_base), (x, y, z_base + height)], 0.06, 8, POLE, radius_end=0.035),
                  uv_sphere((x, y, z_base + height + 0.06), 0.08, 4, 8, POLE)])
