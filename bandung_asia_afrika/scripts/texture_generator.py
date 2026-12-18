"""
texture_generator.py — Procedural, tileable PBR texture sets (numpy only).

Every texture repeats seamlessly (periodic noise / periodic Voronoi), so it
can be tiled over long roads. Output per material:
    albedo.png     sRGB colour
    normal.png     tangent-space normal, OpenGL convention (+Y up, Blender)
    roughness.png  greyscale, 0 = mirror, 1 = fully rough

These are PROCEDURAL approximations of what references show (Street View
2024-05 and the user's Google Earth checks), not photographs. Pattern sizes
that were not measured are flagged in data/materials/material_catalog.json.
"""

import math
import struct
import zlib

import numpy as np


# =============================================================================
# PNG writer (no external libraries)
# =============================================================================
def write_png(path, image):
    """image: float array HxW (grey), HxWx3 (RGB) or HxWx4 (RGBA) in 0..1."""
    img = np.clip(np.asarray(image, dtype=np.float64), 0.0, 1.0)
    img = (img * 255.0 + 0.5).astype(np.uint8)
    if img.ndim == 2:
        color_type, channels = 0, 1
    elif img.shape[2] == 4:
        color_type, channels = 6, 4
    else:
        color_type, channels = 2, 3
    h, w = img.shape[:2]
    raw = b"".join(b"\x00" + img[r].reshape(-1).tobytes() for r in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        fh.write(chunk(b"IEND", b""))
    return channels


# =============================================================================
# Tileable building blocks
# =============================================================================
def fbm(shape, rng, beta=2.0, low_cut=1.0):
    """Periodic fractal noise via spectral synthesis (1/f^beta). Range 0..1."""
    h, w = shape
    fy = np.fft.fftfreq(h)[:, None] * h
    fx = np.fft.fftfreq(w)[None, :] * w
    f = np.sqrt(fx * fx + fy * fy)
    amp = np.where(f >= low_cut, 1.0 / np.maximum(f, 1e-9) ** (beta / 2.0), 0.0)
    spectrum = amp * np.exp(2j * np.pi * rng.random(shape))
    field = np.real(np.fft.ifft2(spectrum))
    field -= field.min()
    return field / max(field.max(), 1e-12)


def voronoi(shape, rng, cells):
    """Periodic Voronoi: (F1, F2, cell_id) per pixel, distances in pixels."""
    h, w = shape
    pts = rng.random((cells, 2)) * (h, w)
    yy, xx = np.mgrid[0:h, 0:w]
    f1 = np.full(shape, np.inf)
    f2 = np.full(shape, np.inf)
    cid = np.zeros(shape, dtype=np.int64)
    for i, (py, px) in enumerate(pts):
        dy = np.abs(yy - py)
        dx = np.abs(xx - px)
        dy = np.minimum(dy, h - dy)          # wrap-around -> tileable
        dx = np.minimum(dx, w - dx)
        d = np.sqrt(dx * dx + dy * dy)
        closer = d < f1
        f2 = np.where(closer, f1, np.minimum(f2, d))
        cid = np.where(closer, i, cid)
        f1 = np.where(closer, d, f1)
    return f1, f2, cid


def normal_from_height(height, strength, metres_per_pixel):
    """Tangent-space normal map (OpenGL, +Y) from a tileable height field (metres)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) / (2 * metres_per_pixel)
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) / (2 * metres_per_pixel)
    # image rows go down, texture V goes up -> flip dy for OpenGL convention
    nx, ny, nz = -dx * strength, dy * strength, np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / length, ny / length, nz / length], axis=-1) * 0.5 + 0.5


def srgb(rgb255):
    return np.array(rgb255, dtype=np.float64) / 255.0


def tint(base, field, amount):
    """Multiply a colour by (1 + amount*(field-0.5))."""
    return np.clip(base[None, None, :] * (1.0 + amount * (field[..., None] - 0.5)), 0, 1)


# =============================================================================
# Material generators. Each returns (albedo HxWx3, roughness HxW, height HxW metres)
# p = catalog parameters, size = (rows, cols) for one tile
# =============================================================================
def gen_asphalt(p, size, rng):
    h, w = size
    base = srgb(p["base_rgb"])
    grain = rng.random(size)                                   # fine speckle
    large = fbm(size, rng, beta=3.2, low_cut=1.0)              # stains / wear
    mid = fbm(size, rng, beta=2.2, low_cut=4.0)
    alb = tint(base, large, 0.45) * (0.88 + 0.24 * mid[..., None])
    # aggregate: blurred white noise -> stones of 2-4 px with their own grey / warm tone
    agg = rng.random(size)
    agg = (agg + np.roll(agg, 1, 0) + np.roll(agg, 1, 1) + np.roll(np.roll(agg, 1, 0), 1, 1)) / 4.0
    stone = np.clip((agg - p.get("aggregate_threshold", 0.62)) * 8.0, 0, 1)   # exposed stones
    tone = rng.random(size)
    stone_rgb = np.stack([0.55 + 0.25 * tone, 0.54 + 0.22 * tone, 0.52 + 0.2 * tone], -1)
    alb = alb * (1 - 0.5 * stone[..., None]) + stone_rgb * 0.5 * stone[..., None] * (0.6 + 0.5 * mid[..., None])
    alb = alb * (0.9 + 0.2 * grain[..., None])
    voids = agg < 0.32                                         # dark bitumen gaps between stones
    alb[voids] *= 0.72
    height = 0.0025 * stone - 0.0015 * voids + 0.004 * mid

    # repaired patches: newer, darker asphalt, elongated along the road (image
    # rows = V = road direction), ragged edges, dark sealant line around them
    yy, xx = np.mgrid[0:h, 0:w]
    jitter = fbm(size, rng, beta=1.8, low_cut=6.0)
    for _ in range(p.get("patches", 2)):
        cy, cx = rng.uniform(0, h), rng.uniform(0, w)
        hy, hx = h * rng.uniform(0.12, 0.3), w * rng.uniform(0.05, 0.14)
        dy = np.abs(yy - cy)
        dx = np.abs(xx - cx)
        dy, dx = np.minimum(dy, h - dy), np.minimum(dx, w - dx)          # wrap -> tileable
        d = np.maximum(dy / hy, dx / hx) + 0.12 * (jitter - 0.5)
        inside = d < 1.0
        seal = (d >= 0.97) & (d < 1.03)
        alb[inside] *= rng.uniform(0.7, 0.85)
        alb[seal] *= 0.55
        height[inside] += 0.002

    # cracks: thin Voronoi edges, only where a mask allows (sparse)
    f1, f2, _ = voronoi(size, rng, p.get("crack_cells", 18))
    edge = np.clip(1.0 - (f2 - f1) / 2.5, 0, 1) * (fbm(size, rng, beta=2.5) > p.get("crack_coverage", 0.62))
    alb *= (1.0 - 0.6 * edge)[..., None]
    height -= 0.006 * edge

    # oil / dirt blotches
    blot = np.clip((fbm(size, rng, beta=3.0, low_cut=2.0) - 0.7) * 4.0, 0, 1)
    alb *= (1.0 - 0.35 * blot)[..., None]
    rough = np.clip(p["roughness"] + 0.08 * (mid - 0.5) - 0.25 * blot, 0.3, 1.0)
    return alb, rough, height


def gen_pavers(p, size, rng):
    """Rectangular stone pavers in running bond (or "bond": "stack") with mortar joints."""
    h, w = size
    stone_w, stone_h = p["stone_size_m"]
    tile = p["tile_m"]
    # Whole stones per tile (rows even for the running bond) -> seamless repeat
    n_cols = max(1, round(tile / stone_w))
    n_rows = max(2, round(tile / stone_h) // 2 * 2)
    sw, sh = w / n_cols, h / n_rows                      # stone size in pixels (float)
    joint = max(1.0, p["joint_m"] * w / tile)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    row = np.floor(yy / sh).astype(int)
    offset = 0.0 if p.get("bond") == "stack" else (row % 2) * sw / 2.0   # stack: slab grid (rigid pavement, tiles)
    xs = (xx + offset) % w
    col = np.floor(xs / sw).astype(int)
    in_joint = ((yy % sh) < joint) | ((xs % sw) < joint)
    stone_id = (row * 9973 + col) % 997
    stone_tint = (np.sin(stone_id * 12.9898) * 43758.5453) % 1.0      # per-stone variation
    base = srgb(p["base_rgb"])
    grime = fbm(size, rng, beta=2.8, low_cut=1.0)
    gs = p.get("grime_strength", 0.35)
    alb = tint(base, stone_tint, p.get("stone_variation", 0.35)) * (1.0 - gs * 0.55 + gs * grime[..., None])
    alb *= (0.9 + 0.2 * rng.random(size))[..., None]
    for st in p.get("stripes", []):                         # bands of whole stone rows in another stone colour
        band = np.isin(row % n_rows, st["rows"])[..., None]
        alb = np.where(band, alb * srgb(st["rgb"]) / np.maximum(base, 1e-3), alb)
    # bevelled stone edges + per-stone height / tilt: real relief and ambient occlusion at the joints
    ex = np.minimum(xs % sw, sw - xs % sw)
    ey = np.minimum(yy % sh, sh - yy % sh)
    bevel_px = max(2.0, p.get("bevel_m", 0.012) * w / tile)
    bev = np.clip(np.minimum(ex, ey) / bevel_px, 0.0, 1.0)
    lift = 0.0025 * ((np.sin(stone_id * 78.233) * 12345.678) % 1.0)
    tilt = 0.002 * (((np.sin(stone_id * 3.7) * 999.1) % 1.0) - 0.5) * ((xs % sw) / sw - 0.5)
    ao = 0.62 + 0.38 * np.sqrt(bev)
    alb = alb * ao[..., None]
    chips = (fbm(size, rng, beta=1.8, low_cut=6.0) > p.get("chip_threshold", 0.82)) & (bev < 1.0)
    alb[chips] *= 0.75
    joint_rgb = srgb(p["joint_rgb"]) * (0.7 + 0.4 * grime[..., None])
    if p.get("moss_rgb"):                                     # dark moss / dirt in some joints
        moss = (fbm(size, rng, beta=2.4, low_cut=2.0) > 0.6)[..., None]
        joint_rgb = np.where(moss, srgb(p["moss_rgb"]) * np.ones(size + (3,)), joint_rgb)
    alb[in_joint] = joint_rgb[in_joint]
    height = np.where(in_joint, -0.006, 0.006 * np.sqrt(bev) + lift + tilt) \
        + 0.0012 * fbm(size, rng, beta=1.5, low_cut=8.0)
    height = height - 0.002 * chips
    rough = np.where(in_joint, 0.97, p["roughness"] + 0.12 * (grime - 0.5) + 0.05 * (1 - bev))
    if p.get("oil_spots"):                                    # SPBU forecourt: dark oil stains (soft, ragged, glossy),
        tile_px = w / tile                                    # drip clusters and faint tyre scuffs; wrapped -> tileable
        rag = fbm(size, rng, beta=2.2, low_cut=3.0)
        for _ in range(p["oil_spots"]):
            cx, cy = rng.uniform(0, w), rng.uniform(0, h)
            r = rng.uniform(*p.get("oil_r_m", (0.15, 0.7))) * tile_px
            dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
            dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
            d = np.sqrt(dx * dx + (dy * rng.uniform(0.6, 1.4)) ** 2) / r
            mask = np.clip((1.0 - d) * 1.6 + (rag - 0.5) * 1.2, 0, 1) ** 1.3 * rng.uniform(0.35, 0.8)
            alb = alb * (1.0 - mask[..., None]) + srgb(p.get("oil_rgb", [40, 38, 34])) * mask[..., None]
            rough = rough - 0.35 * mask
            for _k in range(rng.integers(3, 9)):              # drips around the stain
                ex_, ey_ = cx + rng.normal(0, r * 0.9), cy + rng.normal(0, r * 0.9)
                rr_ = rng.uniform(0.01, 0.04) * tile_px
                dd = np.sqrt(np.minimum(np.abs(xx - ex_) % w, w - np.abs(xx - ex_) % w) ** 2
                             + np.minimum(np.abs(yy - ey_) % h, h - np.abs(yy - ey_) % h) ** 2) / rr_
                dm = np.clip(1.0 - dd, 0, 1) * 0.6
                alb = alb * (1.0 - dm[..., None]) + srgb(p.get("oil_rgb", [40, 38, 34])) * dm[..., None]
                rough = rough - 0.3 * dm
        scuff = np.clip((fbm(size, rng, beta=3.2, low_cut=1.0) - 0.62) * 3.0, 0, 1) * p.get("scuff", 0.0)
        alb *= (1.0 - 0.25 * scuff)[..., None]
        rough = np.clip(rough, 0.25, 1.0)
    return alb, rough, height


def gen_curb(p, size, rng):
    """Painted curb: alternating colour blocks along V (the road direction),
    with chipped paint showing concrete and grime."""
    h, w = size                                     # rows = V (along road), cols = U (across profile)
    v_m = (np.arange(h)[:, None] + 0.5) / h * p["tile_v_m"]
    block = (np.floor(v_m / p["block_length_m"]) % 2).astype(bool)
    colors = [srgb(c) for c in p["paint_rgb"]]
    alb = np.where(block[..., None], colors[1], colors[0]) * np.ones((h, w, 3))
    wear = fbm(size, rng, beta=2.0, low_cut=2.0)
    chips = wear > p.get("chip_threshold", 0.72)
    concrete = srgb(p["concrete_rgb"]) * (0.85 + 0.3 * fbm(size, rng, beta=2.0)[..., None])
    alb = np.where(chips[..., None], concrete, alb)
    grime = fbm(size, rng, beta=3.0, low_cut=1.0)
    alb *= (0.75 + 0.3 * grime[..., None])
    height = 0.001 * rng.random(size) - 0.0008 * chips
    rough = np.where(chips, 0.95, p["roughness"])
    return alb, rough, height


def gen_plaster(p, size, rng):
    """Painted plaster wall with vertical rain streaks and stains."""
    h, w = size
    base = srgb(p["base_rgb"])
    blotch = fbm(size, rng, beta=3.0, low_cut=1.0)
    alb = tint(base, blotch, p.get("blotch_strength", 0.25))
    streak_noise = fbm((h, w), rng, beta=2.0, low_cut=1.0)
    streaks = np.clip((np.repeat(streak_noise[:1, :], h, axis=0) - 0.55) * 3.0, 0, 1)   # vertical
    streaks *= fbm(size, rng, beta=3.5, low_cut=1.0)
    alb *= (1.0 - p.get("streak_strength", 0.35) * streaks)[..., None]
    alb *= (0.94 + 0.12 * rng.random(size))[..., None]
    height = 0.001 * fbm(size, rng, beta=1.2, low_cut=16.0)
    rough = np.clip(p["roughness"] + 0.05 * (blotch - 0.5), 0, 1)
    return alb, rough, height


def gen_generic(p, size, rng):
    """Concrete / terrain / roof / metal: base colour + multi-scale grime."""
    base = srgb(p["base_rgb"])
    large = fbm(size, rng, beta=3.0, low_cut=1.0)
    fine = fbm(size, rng, beta=1.6, low_cut=8.0)
    alb = tint(base, large, p.get("variation", 0.4)) * (0.9 + 0.2 * fine[..., None])
    if p.get("second_rgb"):                                   # e.g. grass patches on soil, rust on paint
        mix = np.clip((fbm(size, rng, beta=2.6, low_cut=1.0) - p.get("second_threshold", 0.55)) * 5, 0, 1)
        alb = alb * (1 - mix[..., None]) + srgb(p["second_rgb"]) * mix[..., None] * (0.85 + 0.3 * fine[..., None])
    height = 0.002 * fine + 0.003 * large
    rough = np.clip(p["roughness"] + 0.1 * (large - 0.5), 0, 1)
    if p.get("rust_strength"):                               # rust patches + run-off streaks on painted metal
        rs = p["rust_strength"]
        blot = fbm(size, rng, beta=2.2, low_cut=3.0)
        patch = np.clip((blot - (1.0 - rs)) * 6.0, 0, 1)
        col = fbm((size[0], size[1]), rng, beta=1.8, low_cut=2.0)
        streak = np.clip((np.repeat(col[:1, :], size[0], axis=0) - 0.6) * 3.0, 0, 1) * \
            np.linspace(0.2, 1.0, size[0])[:, None]
        mask = np.clip(patch + 0.6 * streak * rs, 0, 1)
        rust = srgb(p.get("rust_rgb", [112, 58, 32])) * (0.7 + 0.5 * fine[..., None])
        alb = alb * (1 - mask[..., None]) + rust * mask[..., None]
        rough = np.clip(rough * (1 - mask) + 0.92 * mask, 0, 1)
        height = height + 0.002 * patch
    return alb, rough, height


def gen_paint(p, size, rng):
    """Worn road paint (white): grey wear and dirt."""
    wear = fbm(size, rng, beta=2.2, low_cut=2.0)
    alb = srgb(p["base_rgb"]) * (1.0 - 0.45 * np.clip((wear - 0.45) * 2, 0, 1))[..., None] * np.ones(size + (3,))
    if p.get("wear_rgb"):                                   # worn through: asphalt shows in patches and specks
        specks = fbm(size, rng, beta=1.2, low_cut=16.0)
        gone = np.clip((wear + 0.35 * specks - (1.0 - p.get("wear_strength", 0.5))) * 4.0, 0, 1)
        alb = alb * (1 - gone[..., None]) + srgb(p["wear_rgb"]) * (0.8 + 0.4 * specks[..., None]) * gone[..., None]
    alb *= (0.9 + 0.1 * rng.random(size))[..., None]
    return alb, np.clip(p["roughness"] + 0.1 * wear, 0, 1), 0.0005 * wear


def gen_wood(p, size, rng):
    """Varnished wood slats: grain streaks along U (the slat length)."""
    h, w = size
    noise = fbm(size, rng, beta=1.6, low_cut=2.0)
    grain = np.zeros(size)
    for k in range(-24, 25):                                  # wrap-around blur along U -> long streaks
        grain += np.roll(noise, k, axis=1)
    grain = (grain - grain.min()) / max(np.ptp(grain), 1e-9)
    rings = 0.5 + 0.5 * np.sin(grain * p.get("ring_count", 18) * math.pi)
    alb = srgb(p["base_rgb"])[None, None, :] * (0.78 + 0.3 * rings[..., None])
    wear = fbm(size, rng, beta=2.4, low_cut=2.0)
    alb *= (0.9 + 0.15 * wear[..., None])
    height = 0.0006 * rings
    rough = np.clip(p["roughness"] + 0.15 * (wear - 0.5), 0, 1)
    return alb, rough, height


def gen_leaf(p, size, rng):
    """One leaf on the whole texture (U across, V from base to tip): midrib,
    side veins, colour gradient base -> tip, optional lighter centre streak."""
    h, w = size
    v = 1.0 - (np.arange(h)[:, None] + 0.5) / h          # image row 0 = tip (V = 1)
    u = (np.arange(w)[None, :] + 0.5) / w
    across = np.abs(u - 0.5) * 2.0                         # 0 at the midrib, 1 at the edge
    base_c, tip_c = srgb(p["base_rgb"]), srgb(p["tip_rgb"])
    alb = base_c[None, None, :] * (1 - v[..., None]) + tip_c[None, None, :] * v[..., None]
    alb = alb * np.ones((h, w, 3))
    if p.get("streak_rgb"):                                # e.g. pink centre of the red leaves
        streak = np.clip(1.0 - across / p.get("streak_width", 0.35), 0, 1) ** 1.5
        alb = alb * (1 - streak[..., None] * 0.7) + srgb(p["streak_rgb"]) * streak[..., None] * 0.7
    midrib = np.clip(1.0 - across / 0.05, 0, 1)
    veins = np.clip(1.0 - np.abs(((v - across * 0.35) * p.get("vein_count", 7)) % 1.0 - 0.5) / 0.06, 0, 1) * (across < 0.9)
    alb = alb * (1 + 0.35 * midrib[..., None] + 0.12 * veins[..., None])
    alb *= (0.9 + 0.2 * fbm(size, rng, beta=2.0, low_cut=2.0))[..., None]
    alb *= (1.0 - 0.25 * across ** 3)[..., None]          # darker towards the edge
    height = 0.0004 * midrib + 0.0001 * veins
    rough = np.full(size, p["roughness"]) - 0.1 * midrib
    return alb, rough, height


def gen_roof_tiles(p, size, rng):
    """Clay roof tiles: staggered courses, each tile darker at its lower edge
    (overlap shadow), per-tile colour variation, dirt / moss."""
    h, w = size
    rows, cols = p["courses_per_tile"], p["tiles_per_course"]
    th, tw = h / rows, w / cols
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    row = np.floor(yy / th).astype(int)
    xs = (xx + (row % 2) * tw / 2.0) % w
    col = np.floor(xs / tw).astype(int)
    fy = (yy % th) / th                                     # 0 = top of the course, 1 = lower edge
    fx = (xs % tw) / tw
    tile_id = (row * 7919 + col * 104729) % 9973
    var = (np.sin(tile_id * 12.9898) * 43758.5453) % 1.0
    base = srgb(p["base_rgb"])
    alb = base[None, None, :] * (0.82 + 0.3 * var[..., None]) * np.ones((h, w, 3))
    shade = 0.75 + 0.35 * fy                                # lighter towards the exposed lower part
    shade *= np.where(fy > 0.9, 0.55, 1.0)                  # overlap shadow line
    shade *= 0.88 + 0.12 * np.sin(fx * math.pi)            # rounded tile profile
    alb *= shade[..., None]
    dirt = fbm(size, rng, beta=2.6, low_cut=1.0)
    ds = p.get("dirt_strength", 0.35)
    alb = alb * (1 - ds * dirt[..., None]) + srgb(p.get("dirt_rgb", [70, 70, 55])) * ds * dirt[..., None]
    if p.get("streak_strength"):                            # dark run-off streaks down the slope
        run = np.clip((np.repeat(fbm((h, w), rng, beta=2.0)[:1, :], h, axis=0) - 0.5) * 3.0, 0, 1)
        alb *= (1.0 - p["streak_strength"] * run * fbm(size, rng, beta=3.0))[..., None]
    height = 0.01 * fy * (np.sin(fx * math.pi)) - 0.006 * (fy > 0.9)
    rough = np.clip(p["roughness"] + 0.1 * (dirt - 0.5), 0, 1)
    return alb, rough, height


def gen_leaf_cluster(p, size, rng):
    """2 x 2 atlas of leaf clusters for tree crown cards (RGBA, alpha = leaf).
    Each cell: a few hundred small elliptic leaves inside a ragged blob, a few
    twigs, darker towards the cluster centre and bottom (fake self-shadowing)."""
    h, w = size
    rgba = np.zeros((h, w, 4))
    cell = h // 2
    base, light, dark = srgb(p["base_rgb"]), srgb(p["light_rgb"]), srgb(p["dark_rgb"])
    for ci in range(2):
        for cj in range(2):
            oy, ox = ci * cell, cj * cell
            c = cell / 2.0
            n_leaves = p.get("leaves_per_cluster", 260)
            # twigs
            for _ in range(5):
                a = rng.uniform(0, 2 * np.pi)
                L = rng.uniform(0.25, 0.42) * cell
                for t in np.linspace(0.0, 1.0, int(L)):
                    y = int(oy + c + np.sin(a) * L * t * 0.9 + cell * 0.12)
                    x = int(ox + c + np.cos(a) * L * t)
                    if 0 <= y < h and 0 <= x < w:
                        rgba[max(y - 1, 0):y + 1, max(x - 1, 0):x + 1] = [0.25, 0.2, 0.15, 1.0]
            for _ in range(n_leaves):
                r = np.sqrt(rng.random()) * 0.44 * cell                     # inside a disc ...
                a = rng.uniform(0, 2 * np.pi)
                if r > 0.3 * cell and rng.random() < 0.35:                   # ... with a ragged rim
                    continue
                cy, cx = oy + c + np.sin(a) * r, ox + c + np.cos(a) * r
                ll = rng.uniform(0.045, 0.075) * cell                       # leaf half-length
                lw = ll * rng.uniform(0.35, 0.5)
                th = rng.uniform(0, np.pi)
                y0, y1 = int(max(cy - ll, oy)), int(min(cy + ll + 1, oy + cell))
                x0, x1 = int(max(cx - ll, ox)), int(min(cx + ll + 1, ox + cell))
                if y0 >= y1 or x0 >= x1:
                    continue
                yy, xx = np.mgrid[y0:y1, x0:x1]
                u = (xx - cx) * np.cos(th) + (yy - cy) * np.sin(th)
                v = -(xx - cx) * np.sin(th) + (yy - cy) * np.cos(th)
                m = (u / ll) ** 2 + (v / lw) ** 2 <= 1.0
                depth = r / (0.44 * cell)                                  # 0 centre .. 1 rim
                below = (cy - oy) / cell                                    # image rows down = lower
                tone = 0.55 + 0.45 * depth - 0.2 * below + rng.uniform(-0.12, 0.12)
                col = base * (0.7 + 0.5 * tone)
                if rng.random() < 0.25:
                    col = col * 0.5 + light * 0.5
                if rng.random() < 0.15:
                    col = col * 0.5 + dark * 0.5
                shade = 0.85 + 0.15 * (u / ll)                               # midrib-ish gradient
                rgba[y0:y1, x0:x1][m] = np.concatenate([np.clip(col, 0, 1)[None, :] * shade[m][:, None],
                                                         np.ones((m.sum(), 1))], axis=1)
    rough = np.full(size, p["roughness"])
    height = np.zeros(size)
    return rgba, rough, height


def gen_road_wear(p, size, rng):
    """Road-wide wear decal (RGBA): U = across the whole carriageway (0..1), V = along
    the road (tileable). Dark polished wheel paths, oil drips between them, grit and
    dust along both kerbs, scattered stains."""
    h, w = size
    u = (np.arange(w)[None, :] + 0.5) / w
    along = fbm((h, 64), rng, beta=1.6, low_cut=1.0)
    along = np.repeat(along, w // 64 + 1, axis=1)[:, :w]     # strength varies along the road
    alpha = np.zeros(size)
    color = np.zeros((h, w, 3))
    def add(a, rgb):
        nonlocal alpha, color
        a = np.clip(a, 0, 1)
        color = color * (1 - a[..., None]) + np.array(rgb)[None, None, :] / 255.0 * a[..., None]
        alpha = np.maximum(alpha, a)
    hw = p["track_half_width"]
    for t in p["tracks_u"]:                                  # wheel paths
        d = np.abs(u - t) / hw
        add(np.clip(1 - d, 0, 1) ** 0.7 * (0.18 + 0.25 * along) * np.ones((h, 1)), p["track_rgb"])
    for t in p["oil_u"]:                                     # oil drips: broken narrow band
        d = np.abs(u - t) / (hw * 0.8)
        spots = np.clip((fbm(size, rng, beta=2.0, low_cut=8.0) - 0.45) * 3.0, 0, 1)
        add(np.clip(1 - d, 0, 1) * spots * 0.35, p["oil_rgb"])
    edge = np.clip(1 - np.minimum(u, 1 - u) / p["gutter_width"], 0, 1) ** 1.5   # kerb grit
    add(edge * (0.35 + 0.35 * fbm(size, rng, beta=2.4)) * np.ones((h, 1)), p["gutter_rgb"])
    blot = np.clip((fbm(size, rng, beta=2.8, low_cut=2.0) - 0.68) * 3.0, 0, 1)
    add(blot * 0.3, p["oil_rgb"])
    rgba = np.concatenate([color, alpha[..., None]], axis=-1)
    return rgba, np.full(size, p["roughness"]), np.zeros(size)


def gen_mural(p, size, rng):
    """Street mural in the spirit of the PLN hoarding (NOT a copy of any photo): sky, clouds,
    flowing colour swirls, colonial building silhouettes, a dark lower band. Tileable along U."""
    h, w = size
    v = (np.arange(h)[:, None] + 0.5) / h                  # 0 top .. 1 bottom (image rows)
    sky = np.array([0.42, 0.72, 0.9])[None, None, :] * (1 - v[..., None] * 0.5) + np.array([0.95, 0.92, 0.82]) * v[..., None] * 0.5
    img = sky * np.ones((h, w, 3))
    clouds = fbm((h, w), rng, beta=2.6, low_cut=2.0)
    cl = np.clip((clouds - 0.6) * 4, 0, 1) * (v < 0.45)
    img = img * (1 - cl[..., None]) + 0.97 * cl[..., None]
    palette = np.array([[0.13, 0.62, 0.62], [0.95, 0.55, 0.2], [0.9, 0.35, 0.55], [0.45, 0.3, 0.7],
                        [0.35, 0.7, 0.3], [0.98, 0.82, 0.25], [0.2, 0.35, 0.75]])
    def smooth_noise():                                     # isotropic, low resolution, upscaled x4
        lo = fbm((w // 4, w // 4), rng, beta=3.0, low_cut=1.0)[: (h + 3) // 4]
        up = np.kron(lo, np.ones((4, 4)))[:h, :w]
        return (up + np.roll(up, 2, 0) + np.roll(up, 2, 1) + np.roll(np.roll(up, 2, 0), 2, 1)) / 4.0
    for k in range(len(palette)):                           # flowing colour swirls
        f = smooth_noise()
        m = (np.abs(f - 0.5) < 0.05 + 0.012 * k) & (v > 0.12)
        img[m] = img[m] * 0.2 + palette[k] * 0.8
    # building silhouettes (cream walls, dark windows, red roofs, an occasional dome)
    x = 0
    while x < w:
        bw = int(rng.uniform(0.04, 0.09) * w)
        top = rng.uniform(0.35, 0.6)
        y0 = int(top * h)
        y1 = int(0.82 * h)
        x1 = min(w, x + bw)
        if rng.random() < 0.65:
            img[y0:y1, x:x1] = [0.93, 0.89, 0.8]
            for wy in range(y0 + 8, y1 - 10, 22):
                for wx in range(x + 6, x1 - 8, 16):
                    img[wy:wy + 11, wx:wx + 7] = [0.25, 0.3, 0.38]
            roof = int(0.06 * h)
            for r in range(roof):
                inset = int(r * 1.2)
                img[max(y0 - roof + r, 0), min(x + roof - inset, x1 - 1):max(x1 - roof + inset, x + 1)] = [0.72, 0.3, 0.22]
            if rng.random() < 0.3:                          # dome
                cx, rr = (x + x1) // 2, int(0.05 * h)
                yy, xx = np.mgrid[max(y0 - roof - rr, 0):y0 - roof, max(cx - rr, 0):min(cx + rr, w)]
                img[yy, xx][((yy - (y0 - roof)) ** 2 + (xx - cx) ** 2) < rr * rr] = [0.85, 0.75, 0.45]
        x = x1 + int(rng.uniform(0.01, 0.04) * w)
    img[int(0.82 * h):] = [0.16, 0.17, 0.2]                 # dark lower band with white dashes
    for dx in range(0, w, 60):
        img[int(0.9 * h):int(0.92 * h), dx:dx + 30] = 0.9
    img *= (0.9 + 0.12 * fbm((h, w), rng, beta=2.0))[..., None]   # paint unevenness
    rough = np.full(size, p["roughness"])
    return np.clip(img, 0, 1), rough, 0.0005 * fbm((h, w), rng, beta=2.0)


def gen_bark(p, size, rng):
    """Tree bark: vertical fissures (noise stretched along V) and plates."""
    h, w = size
    base = srgb(p["base_rgb"])
    n1 = fbm((h // 8, w), rng, beta=2.0, low_cut=2.0)
    fiss = np.repeat(n1, 8, axis=0)[:h]                                    # stretched vertically
    plates = fbm(size, rng, beta=2.6, low_cut=1.0)
    groove = np.clip((fiss - 0.55) * 4.0, 0, 1)
    alb = base[None, None, :] * (0.75 + 0.45 * plates[..., None]) * (1.0 - 0.55 * groove[..., None])
    height = 0.006 * (1.0 - groove) + 0.002 * plates
    rough = np.clip(p["roughness"] + 0.05 * (plates - 0.5), 0, 1)
    return np.clip(alb, 0, 1), rough, height


GRIME_BANDS = {"base_damp": 0, "streaks": 1, "soot": 2, "blotch": 3}   # band index from the bottom (V up)


def gen_grime_atlas(p, size, rng):
    """Weathering decal atlas (RGBA, alpha = how much dirt). Four horizontal
    bands, each tileable along U, used by thin decal quads on the walls:
      0 base_damp  rising damp / splash at the foot of a wall (strong at the bottom,
                   ragged tide line, mossy tint)
      1 streaks    rain run-off hanging below a ledge, sill or cornice (top = ledge)
      2 soot       grey-black soiling under eaves and parapets (top = eave)
      3 blotch     large irregular stains for open wall areas (fades at all edges)
    Rows are built V-up (row 0 = bottom of the texture) and flipped at the end."""
    h, w = size
    bh = h // 4
    alpha = np.zeros((h, w))
    color = np.zeros((h, w, 3))
    margin = 3                                              # keep band borders clear (mip / filtering)
    t = (np.arange(bh)[:, None] + 0.5) / bh                 # 0 bottom .. 1 top of a band

    def line(beta, cut=1.0):                                # tileable 1D noise along U, 0..1
        return fbm((8, w), rng, beta=beta, low_cut=cut)[0][None, :]

    def put(k, a, rgb, var):
        a = np.clip(a, 0, 1)
        a[:margin] = 0.0
        a[-margin:] = 0.0
        rows = slice(k * bh, (k + 1) * bh)
        alpha[rows] = a
        color[rows] = srgb(rgb)[None, None, :] * (0.8 + 0.4 * var[..., None])

    n2 = lambda beta=2.4: fbm((w, w), rng, beta=beta, low_cut=1.0)[:bh]   # isotropic, cropped to a band
    # 0: rising damp - ragged tide line, darker and greener towards the ground
    tide = 0.35 + 0.4 * line(2.6) + 0.12 * (line(1.4) - 0.5)
    a0 = np.clip((tide - t) / 0.12, 0, 1) * (0.45 + 0.4 * (1 - t)) * (0.55 + 0.6 * n2())
    a0[:margin + 4] = np.maximum(a0[:margin + 4], 0.75)
    put(0, a0, p["damp_rgb"], n2(3.0))
    moss = np.clip((n2(2.2) - 0.6) * 3.0, 0, 1) * (1 - t)
    rows0 = slice(0, bh)
    color[rows0] = color[rows0] * (1 - moss[..., None]) + srgb(p["moss_rgb"])[None, None, :] * moss[..., None]
    # 1: run-off streaks below a ledge - thin columns of random length
    cols = (0.75 * np.clip((line(1.6, cut=3.0) - 0.45) * 3.0, 0, 1)        # broad run-off bands
            + 0.35 * np.clip((line(0.9, cut=6.0) - 0.55) * 4.0, 0, 1))      # a few fine streaks
    cols = np.clip(cols, 0, 1)
    length = 0.25 + 0.75 * line(1.0, cut=2.0)
    run = np.clip((t - (1 - length)) / np.maximum(length, 1e-3), 0, 1) ** 1.6
    a1 = cols * run * (0.5 + 0.5 * n2(1.6)) * 0.85 + 0.35 * np.clip((t - 0.82) / 0.18, 0, 1)
    put(1, a1, p["streak_rgb"], n2(3.0))
    # 2: soot under eaves - smooth gradient up to the eave plus some streaks
    a2 = (t ** 2.2) * (0.55 + 0.45 * n2(2.8)) + 0.4 * cols * t ** 3
    put(2, a2 * 0.9, p["soot_rgb"], n2(3.0))
    # 3: large blotches, faded to zero at every band edge (free-floating patch)
    edge = np.sin(np.pi * t) ** 0.8
    a3 = np.clip((n2(2.8) - 0.5) * 2.2, 0, 1) * edge * 0.7
    put(3, a3, p["blotch_rgb"], n2(3.0))
    rgba = np.concatenate([color, alpha[..., None]], axis=-1)[::-1]   # V-up -> image rows
    rough = np.full(size, p["roughness"])
    height = np.zeros(size)
    return rgba, rough, height


def gen_brushed_metal(p, size, rng):
    """Brushed stainless sheet (train bodies): fine streaks along U, faint panel-to-panel
    variation, dirt film towards the bottom of the V range (V = height above rail when the
    tile spans the body height). Low roughness so CSP / Cycles reflections read as stainless,
    not chrome."""
    h, w = size
    noise = fbm(size, rng, beta=1.2, low_cut=4.0)
    streak = np.zeros(size)
    for k in range(-40, 41, 2):                              # wrap-around blur along U -> brushing lines
        streak += np.roll(noise, k, axis=1)
    streak = (streak - streak.min()) / max(np.ptp(streak), 1e-9)
    panels = fbm(size, rng, beta=3.2, low_cut=1.0)
    base = srgb(p["base_rgb"])
    alb = base[None, None, :] * (0.93 + 0.08 * streak[..., None] + 0.05 * (panels[..., None] - 0.5))
    v = np.linspace(1.0, 0.0, h)[:, None] * np.ones((1, w))  # image row 0 = top of the tile
    dirt_h = p.get("dirt_height", 0.3)                       # fraction of the tile from the bottom
    blot = fbm(size, rng, beta=2.4, low_cut=2.0)
    dirt = np.clip((dirt_h - v) / max(dirt_h, 1e-6), 0, 1) ** 1.5 * (0.6 + 0.6 * blot)
    drips = np.clip((np.repeat(fbm(size, rng, beta=1.6, low_cut=6.0)[:1, :], h, axis=0) - 0.72) * 4, 0, 1) * (1 - v) * 0.5
    dirt = np.clip(dirt * p.get("dirt_strength", 0.6) + drips * p.get("drip_strength", 0.3), 0, 1)
    alb = alb * (1 - dirt[..., None]) + srgb(p.get("dirt_rgb", [92, 84, 72])) * dirt[..., None]
    rough = np.clip(p["roughness"] + 0.05 * (streak - 0.5) + 0.04 * (panels - 0.5) + 0.45 * dirt, 0, 1)
    height = 0.00003 * streak
    return alb, rough, height


def gen_ballast(p, size, rng):
    """Crushed-stone ballast: Voronoi stones with rounded tops, per-stone grey tint and
    brown iron / brake-dust staining."""
    cells = p.get("stones_per_tile", 600)
    f1, f2, cid = voronoi(size, rng, cells)
    edge = np.clip((f2 - f1) / max(np.median(f2 - f1), 1e-6), 0, 1)
    tintv = (np.sin(cid * 12.9898) * 43758.5453) % 1.0
    base = srgb(p["base_rgb"])
    gaps = np.clip(edge * 3.0, 0, 1) ** 0.7                      # dark voids between the stones
    alb = base[None, None, :] * (0.6 + 0.7 * tintv[..., None]) * (0.15 + 0.85 * gaps[..., None]) \
        * (0.75 + 0.25 * edge[..., None])
    stain = np.clip((fbm(size, rng, beta=2.6, low_cut=1.0) - (1 - p.get("stain_amount", 0.4))) * 3, 0, 1)
    alb = alb * (1 - 0.7 * stain[..., None]) + srgb(p.get("stain_rgb", [92, 62, 40])) * 0.7 * stain[..., None]
    height = 0.03 * np.sqrt(edge) + 0.006 * tintv
    rough = np.clip(p["roughness"] + 0.08 * (tintv - 0.5), 0, 1)
    return alb, rough, height


def gen_fence_bars(p, size, rng):
    """Black wrought-iron fence panel (alpha): vertical bars with spear tips, two rails, rust spots.
    U across the panel (tile_u_m = bar pattern width), V = height of the panel (tile_v_m)."""
    h, w = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    u, v = xx / w, 1.0 - yy / h                                  # v up
    n_bars = p.get("bars", 10)
    bar_w = p.get("bar_width", 0.18)
    fu = (u * n_bars) % 1.0
    bars = np.abs(fu - 0.5) < bar_w / 2
    tip = v > 0.88
    spear = tip & (np.abs(fu - 0.5) < bar_w / 2 + (1.0 - v) * 1.2) & (v < 0.97)
    rails = (np.abs(v - 0.1) < 0.025) | (np.abs(v - 0.82) < 0.025)
    alpha = (bars & (v < 0.9)) | spear | rails
    col = np.ones(size + (3,)) * srgb(p.get("base_rgb", [24, 24, 24]))
    gold = srgb(p.get("tip_rgb", [176, 140, 60]))
    col[spear & (v > 0.86)] = gold
    rust = fbm(size, rng, beta=2.0, low_cut=3.0) > 0.72
    col[rust] = srgb([92, 52, 30])
    rgba = np.concatenate([col, alpha[..., None].astype(float)], axis=-1)
    rough = np.where(rust, 0.9, p.get("roughness", 0.5))
    return rgba, rough, np.zeros(size)


def gen_bike_icon(p, size, rng):
    """White bicycle road symbol on transparent background (decal), worn paint."""
    h, w = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    x, y = xx / w, 1.0 - yy / h
    def ring(cx, cy, r, t):
        d = np.sqrt((x - cx) ** 2 * (w / h) ** 2 + (y - cy) ** 2)
        return np.abs(d - r) < t
    def seg(ax, ay, bx, by, t):
        px, py = (x - ax) * w / h, y - ay
        dx, dy = (bx - ax) * w / h, by - ay
        tt = np.clip((px * dx + py * dy) / (dx * dx + dy * dy), 0, 1)
        return np.hypot(px - tt * dx, py - tt * dy) < t
    m = ring(0.27, 0.3, 0.16, 0.025) | ring(0.73, 0.3, 0.16, 0.025)
    m |= seg(0.27, 0.3, 0.45, 0.62, 0.02) | seg(0.45, 0.62, 0.73, 0.3, 0.02) | seg(0.45, 0.3, 0.27, 0.3, 0.02)
    m |= seg(0.45, 0.3, 0.45, 0.62, 0.02) | seg(0.45, 0.62, 0.62, 0.62, 0.02) | seg(0.62, 0.62, 0.73, 0.3, 0.02)
    m |= seg(0.62, 0.62, 0.6, 0.72, 0.02) | seg(0.45, 0.62, 0.42, 0.7, 0.02) | seg(0.37, 0.7, 0.47, 0.7, 0.02)
    wear = fbm(size, rng, beta=2.2, low_cut=2.0) > 0.25
    alpha = (m & wear).astype(float) * 0.9
    col = np.ones(size + (3,)) * srgb([228, 228, 222])
    return np.concatenate([col, alpha[..., None]], axis=-1), np.full(size, 0.6), np.zeros(size)


def voronoi_grid(shape, rng, cell_px, warp=None):
    """Tileable jittered-grid Voronoi (fast for many cells): returns F1, F2 (pixels) and the nearest cell id.
    warp: optional (dy, dx) pixel offsets (periodic fields) applied to the sample positions."""
    h, w = shape
    ny, nx = max(1, round(h / cell_px)), max(1, round(w / cell_px))
    sy, sx = h / ny, w / nx
    jit = rng.random((ny, nx, 2)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if warp is not None:
        yy = (yy + warp[0]) % h
        xx = (xx + warp[1]) % w
    cy, cx = np.floor(yy / sy).astype(np.int32), np.floor(xx / sx).astype(np.int32)
    f1 = np.full(shape, np.inf, np.float32)
    f2 = np.full(shape, np.inf, np.float32)
    cid = np.zeros(shape, np.int32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            iy, ix = (cy + oy) % ny, (cx + ox) % nx
            py = (cy + oy + jit[iy, ix, 0]) * sy
            px = (cx + ox + jit[iy, ix, 1]) * sx
            d = np.hypot(yy - py, xx - px)
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            cid = np.where(closer, iy * nx + ix, cid)
            f1 = np.where(closer, d, f1)
    return f1, f2, cid


def gen_asphalt_coarse(p, size, rng):
    """Old, worn coarse asphalt (user reference 2026-10-04): individual aggregate stones in dark bitumen, polished
    exposed stone tops, fine sand, alligator crack network with warped edges, stains. Heights in metres."""
    h, w = size
    mpp = p["tile_m"] / w
    px = lambda m: m / mpp
    wear = fbm(size, rng, beta=2.6, low_cut=2.0).astype(np.float32)           # where stones are exposed
    macro = fbm(size, rng, beta=3.2, low_cut=1.0).astype(np.float32)
    # coarse aggregate
    f1, f2, cid = voronoi_grid(size, rng, px(p["stone_m"]))
    cr = rng.random(int(cid.max()) + 1).astype(np.float32)
    tone = rng.random(int(cid.max()) + 1).astype(np.float32)
    r_st = px(p["stone_m"]) * (0.34 + 0.2 * cr[cid])
    t = np.clip(1.0 - f1 / r_st, 0.0, 1.0)
    dome = np.sqrt(t)                                                          # rounded stone
    exposed = np.clip((wear - p["exposed_threshold"]) * 5.0 + 0.35 * cr[cid], 0.0, 1.0) * (t > 0)
    # fine sand / small chips
    g1, _, gid = voronoi_grid(size, rng, px(p["sand_m"]))
    gt = rng.random(int(gid.max()) + 1).astype(np.float32)
    sand = np.clip(1.0 - g1 / (px(p["sand_m"]) * 0.45), 0, 1)
    base = srgb(p["base_rgb"]).astype(np.float32)
    bit = base[None, None, :] * (0.78 + 0.35 * macro[..., None]) * (0.9 + 0.2 * sand[..., None] * gt[gid][..., None])
    st_rgb = np.stack([0.30 + 0.30 * tone[cid], 0.30 + 0.28 * tone[cid], 0.29 + 0.26 * tone[cid]], -1)
    st_rgb = st_rgb * (0.75 + 0.45 * exposed[..., None]) * (0.85 + 0.25 * dome[..., None])
    a = np.clip(t * 4.0, 0, 1)[..., None] * (0.35 + 0.65 * exposed[..., None])
    alb = bit * (1 - a) + st_rgb * a
    rim = (t > 0) & (t < 0.18)                                                 # dark bitumen ring round each stone
    alb[rim] *= 0.7
    height = p["stone_h_m"] * dome * (0.4 + 0.6 * exposed) + 0.0006 * sand - 0.0008 * (t == 0)
    # alligator cracks: warped large cells, only inside fatigue patches
    wy = (fbm(size, rng, beta=2.0, low_cut=3.0) - 0.5) * px(p["crack_cell_m"]) * 0.5
    wx = (fbm(size, rng, beta=2.0, low_cut=3.0) - 0.5) * px(p["crack_cell_m"]) * 0.5
    c1, c2, _ = voronoi_grid(size, rng, px(p["crack_cell_m"]), warp=(wy.astype(np.float32), wx.astype(np.float32)))
    cw = px(p["crack_w_m"]) * (0.6 + 0.8 * fbm(size, rng, beta=2.0, low_cut=8.0))
    crack = np.clip(1.0 - (c2 - c1) / cw, 0, 1)
    patch = np.clip((fbm(size, rng, beta=3.0, low_cut=1.0) - p["crack_coverage"]) * 6.0, 0, 1)
    crack = crack * patch
    alb *= (1.0 - 0.75 * crack)[..., None]
    height -= 0.008 * crack
    # stains / oil
    blot = np.clip((fbm(size, rng, beta=3.0, low_cut=2.0) - 0.72) * 4.0, 0, 1)
    alb *= (1.0 - 0.3 * blot)[..., None]
    rough = np.clip(p["roughness"] - 0.25 * exposed * dome - 0.3 * blot + 0.1 * crack, 0.25, 1.0)
    return np.clip(alb, 0, 1).astype(np.float64), rough.astype(np.float64), height.astype(np.float64)


def gen_shop_interior(p, size, rng):
    """Shop interior seen through the glass (one tile = tile_m wide and tall): pale back wall, ceiling light strip,
    4 shelves of lubricant bottles in Pertamina oil colours (Enduro red, Mesran yellow, Fastron gold / black,
    Prima XP blue, green), a low counter. Image row 0 = top."""
    h, w = size
    alb = np.ones((h, w, 3)) * srgb([206, 204, 198])
    alb *= (0.92 + 0.08 * fbm(size, rng, beta=3.0, low_cut=1.0))[..., None]
    alb[: int(h * 0.05)] = srgb([250, 250, 246])                                   # ceiling light strip
    pal = [srgb(c) for c in ([200, 30, 40], [230, 190, 40], [190, 150, 60], [36, 36, 38], [30, 80, 170], [40, 140, 60],
                             [235, 235, 230], [220, 110, 30])]
    shelf_y = [0.18, 0.36, 0.54, 0.72]
    for sy in shelf_y:
        y1 = int(sy * h)
        x = int(rng.uniform(0, 0.02) * w)
        while x < w - 4:                                                         # bottles standing on the shelf
            bw = int(rng.uniform(0.012, 0.03) * w)
            bh = int(rng.uniform(0.07, 0.14) * h)
            col = pal[int(rng.integers(len(pal)))]
            run = int(rng.integers(2, 7))                                         # same product in a row
            for _ in range(run):
                if x + bw >= w:
                    break
                alb[y1 - bh:y1, x:x + bw] = col * rng.uniform(0.85, 1.05)
                alb[y1 - int(bh * 0.6):y1 - int(bh * 0.3), x + 1:x + bw - 1] = np.clip(col * 0.5 + 0.45, 0, 1)   # label
                alb[y1 - bh - int(h * 0.012):y1 - bh, x + bw // 3:x + 2 * bw // 3] = col * 0.6               # cap
                x += bw + 1
            x += int(rng.uniform(0.0, 0.015) * w)
        alb[y1:y1 + int(h * 0.012)] = srgb([120, 122, 125])                          # shelf board
    alb[int(h * 0.8):] = srgb([235, 235, 232]) * 0.9                                  # counter
    alb[int(h * 0.8):int(h * 0.82)] = srgb([200, 30, 40])                             # red counter band
    rough = np.full(size, p.get("roughness", 0.2))
    return np.clip(alb, 0, 1), rough, np.zeros(size)


def gen_glass_tint(p, size, rng):
    """Clear shop glass: faint blue-grey tint, low alpha, slight dirt."""
    h, w = size
    dirt = fbm(size, rng, beta=2.5, low_cut=2.0)
    col = np.ones((h, w, 3)) * srgb(p["base_rgb"])
    alpha = np.clip(p["alpha"] + 0.03 * (dirt - 0.5), 0.05, 1.0)          # near-uniform (perum: plain glass, CSP Material_Glass does the look)
    return np.concatenate([col, alpha[..., None]], axis=-1), np.full(size, 0.05), np.zeros(size)


def gen_chevron(p, size, rng):
    """Blue floor marking with white chevrons pointing up (V = toward the booth), worn."""
    h, w = size
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
    alb = np.ones((h, w, 3)) * srgb(p["base_rgb"])
    band = ((1.0 - yy) * 3.0 + np.abs(xx - 0.5) * 1.6) % 1.0
    white = (band < 0.22) & (np.abs(xx - 0.5) < 0.47)
    alb[white] = srgb([235, 235, 232])
    wear = fbm(size, rng, beta=2.0, low_cut=3.0)
    alb *= (0.8 + 0.3 * wear)[..., None]
    return np.clip(alb, 0, 1), np.full(size, 0.6), np.zeros(size)


def gen_shutter(p, size, rng):
    """Roller shutter: horizontal ribs (V = height), dirt run-off, rust / faded paint."""
    h, w = size
    v = (np.arange(h)[:, None] + 0.5) / h * p["tile_v_m"]
    rib = 0.5 + 0.5 * np.cos(2 * np.pi * v / p["rib_m"])
    base = srgb(p["base_rgb"])
    grime = fbm(size, rng, beta=3.0, low_cut=1.0)
    streak = np.clip((np.repeat(fbm((h, w), rng, beta=2.0, low_cut=1.0)[:1], h, axis=0) - 0.5) * 2.5, 0, 1)
    alb = base * (0.78 + 0.3 * rib)[..., None] * (0.85 + 0.25 * grime[..., None]) * (1.0 - 0.35 * streak[..., None])
    if p.get("rust"):
        rust = (fbm(size, rng, beta=2.4, low_cut=3.0) > 0.62)[..., None]
        alb = np.where(rust, alb * 0.5 + srgb([120, 62, 30]) * 0.5, alb)
    height = 0.004 * rib * np.ones(size)
    return np.clip(alb, 0, 1), np.full(size, p.get("roughness", 0.55)), height


def gen_grating(p, size, rng):
    """Steel drain grating: bars along V with dark slots between, worn shiny tops."""
    h, w = size
    u = (np.arange(w)[None, :] + 0.5) / w * p["tile_m"]
    bar = ((u % p["pitch_m"]) < p["bar_m"]).astype(float) * np.ones(size)
    wear = fbm(size, rng, beta=2.0, low_cut=2.0)
    alb = np.where(bar[..., None] > 0, srgb(p["base_rgb"]) * (0.8 + 0.4 * wear[..., None]), srgb([12, 12, 12]) * np.ones(size + (3,)))
    rough = np.where(bar > 0, 0.35, 0.9)
    return np.clip(alb, 0, 1), rough, 0.01 * bar - 0.01



def gen_hex_paver(p, size, rng):
    """Hexagonal cement pavers (pointy-top, neighbour pitch a); tile = 6a x 4a*sqrt(3) so it repeats seamlessly."""
    h, w = size
    a = p["hex_m"]
    x = (np.arange(w)[None, :] + 0.5) / w * p["tile_u_m"] * np.ones((h, 1))
    y = (np.arange(h)[:, None] + 0.5) / h * p["tile_v_m"] * np.ones((1, w))
    ry = a * math.sqrt(3.0)
    best = [np.full(size, 9.0), np.full(size, 9.0)]
    cell = np.zeros(size)
    for ox, oy in ((0.0, 0.0), (0.5, 0.5)):              # two rectangular lattices make the hex lattice
        ci = np.round(x / a - ox)
        cj = np.round(y / ry - oy)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                cx, cy = (ci + di + ox) * a, (cj + dj + oy) * ry
                d = np.hypot(x - cx, y - cy)
                key = ((ci + di) * 7.31 + (cj + dj) * 3.17 + ox * 11.0) % 1.0
                closer = d < best[0]
                best[1] = np.where(closer, best[0], np.minimum(best[1], d))
                cell = np.where(closer, key, cell)
                best[0] = np.where(closer, d, best[0])
    edge = (best[1] - best[0]) < p["grout_m"]
    wear = fbm(size, rng, beta=2.2, low_cut=2.0)
    shade = 0.82 + 0.3 * ((cell * 13.7) % 1.0) + 0.18 * wear
    alb = srgb(p["base_rgb"]) * shade[..., None]
    alb = np.where(edge[..., None], srgb([58, 58, 56]) * np.ones(size + (3,)), alb)
    rough = np.where(edge, 0.95, 0.85)
    height = np.where(edge, -0.004, 0.0) + 0.0015 * wear
    return np.clip(alb, 0, 1), rough, height


def gen_rug(p, size, rng):
    """Persian-style rug (whole rug over 0..1 UV): red field, centre medallion, layered borders, worn pile."""
    h, w = size
    u = (np.arange(w)[None, :] + 0.5) / w * np.ones((h, 1))
    v = (np.arange(h)[:, None] + 0.5) / h * np.ones((1, w))
    red, navy, cream, gold = (srgb(c) for c in ([150, 24, 26], [30, 34, 70], [214, 196, 160], [190, 140, 60]))
    alb = red * np.ones(size + (3,))
    e = np.minimum(np.minimum(u, 1 - u) * w / h, np.minimum(v, 1 - v))      # distance to the rug edge (in v units)
    for lo, hi, col in ((0.0, 0.012, cream), (0.012, 0.075, navy), (0.075, 0.085, gold), (0.085, 0.1, red * 0.7),
                        (0.1, 0.108, cream)):
        alb = np.where(((e >= lo) & (e < hi))[..., None], col, alb)
    band = (e >= 0.012) & (e < 0.075)                      # border motif: repeating rosettes
    ros = (np.sin(u * w / h * 90.0) * np.sin(v * 90.0)) > 0.35
    alb = np.where((band & ros)[..., None], red * 1.1, alb)
    du, dv = (u - 0.5) * w / h, v - 0.5                    # centre medallion + corner pieces
    r = np.abs(du) + np.abs(dv) * 1.2
    for lo, hi, col in ((0.0, 0.05, gold), (0.05, 0.16, navy), (0.16, 0.19, cream), (0.19, 0.22, navy)):
        alb = np.where(((r >= lo) & (r < hi))[..., None], col, alb)
    field = (e > 0.108) & (r > 0.22)                       # field ornament: fine lattice of small motifs
    orn = (np.sin(du * 140.0) * np.sin(dv * 140.0)) > 0.75
    alb = np.where((field & orn)[..., None], navy * 1.2, alb)
    pile = fbm(size, rng, beta=1.6, low_cut=4.0)
    alb = alb * (0.85 + 0.25 * pile[..., None])
    return np.clip(alb, 0, 1), np.full(size, 0.97), 0.002 * pile

def gen_roller_shutter(p, size, rng):
    """Galvanised / painted roller shutter as on Jl. Braga (user 2026-10-06: 'rolling door harus bertexture seperti
    aslinya'). One tile = one shutter curtain (tile_u_m x tile_v_m): curved slats (~78 mm) with a bead groove,
    vertical scuffs, rust blooms + run-off from the slat joints, dirt band at the bottom, faded paint patches,
    optional spray tags and stickers. Row 0 = top."""
    h, w = size
    rib_m = p.get("rib_m", 0.078)
    v = (np.arange(h)[:, None] + 0.5) / h * p["tile_v_m"]
    ph = (v / rib_m) % 1.0
    prof = np.where(ph < 0.82, np.clip(np.sin(np.pi * ph / 0.82), 0, 1) ** 0.6, -0.4 * np.sin(np.pi * (ph - 0.82) / 0.18))   # slat + groove
    groove = (ph >= 0.82)[..., None] * np.ones((1, w, 1))
    base = srgb(p["base_rgb"])
    large = fbm(size, rng, beta=3.0, low_cut=1.0)
    fine = fbm(size, rng, beta=1.4, low_cut=24.0)
    alb = base * (0.82 + 0.22 * prof[..., None]) * (0.86 + 0.24 * large[..., None]) * (0.94 + 0.12 * fine[..., None])
    alb = alb * (1 - 0.45 * groove)
    fade = np.clip((fbm(size, rng, beta=2.6, low_cut=2.0) - 0.55) * 3.0, 0, 1)
    alb = alb * (1 - 0.25 * fade[..., None]) + srgb(p.get("primer_rgb", [170, 172, 168])) * 0.25 * fade[..., None]
    scuff_col = np.repeat(fbm((8, w), rng, beta=0.8, low_cut=40.0)[:1], h, axis=0)       # vertical scuffs
    scuff = np.clip((scuff_col - 0.78) * 6.0, 0, 1) * (0.4 + 0.6 * fbm(size, rng, beta=2.0, low_cut=2.0))
    alb = alb * (1 - 0.22 * scuff[..., None])
    t = (np.arange(h)[:, None] + 0.5) / h                                                 # 0 top .. 1 bottom
    dirt = np.clip((t - 0.72) / 0.28, 0, 1) ** 1.5 * (0.6 + 0.5 * large)
    alb = alb * (1 - 0.55 * dirt[..., None]) + srgb([70, 60, 48]) * 0.55 * dirt[..., None]
    rust_amt = p.get("rust", 0.0)
    rough = np.full(size, p.get("roughness", 0.5)) + 0.25 * fade
    height = 0.006 * prof
    if rust_amt:
        blot = fbm(size, rng, beta=2.1, low_cut=4.0)
        patch = np.clip((blot - (1.0 - 0.45 * rust_amt)) * 7.0, 0, 1) * (0.5 + 0.5 * groove[..., 0])
        runs = np.clip((np.repeat(fbm((8, w), rng, beta=1.2, low_cut=10.0)[:1], h, axis=0) - 0.7) * 4.0, 0, 1)
        runs = runs * np.clip(fbm(size, rng, beta=1.0, low_cut=2.0) * 1.6 - 0.3, 0, 1) * rust_amt
        mask = np.clip(patch + 0.7 * runs, 0, 1)
        rc = srgb([118, 58, 26]) * (0.6 + 0.6 * fine[..., None])
        alb = alb * (1 - mask[..., None]) + rc * mask[..., None]
        rough = rough * (1 - mask) + 0.95 * mask
        height = height + 0.0015 * patch
    if p.get("tags"):
        alb = _spray_tags(alb, rng, p["tags"], (0.15, 0.75))
    if p.get("stickers"):
        for _ in range(int(p["stickers"])):                                               # torn paper posters
            sw, sh = int(rng.uniform(0.06, 0.14) * w), int(rng.uniform(0.05, 0.12) * h)
            x0, y0 = int(rng.uniform(0.05, 0.85) * w), int(rng.uniform(0.25, 0.7) * h)
            col = srgb([rng.integers(150, 255), rng.integers(120, 255), rng.integers(80, 230)])
            torn = fbm((sh, sw), rng, beta=2.0, low_cut=2.0) > 0.35
            alb[y0:y0 + sh, x0:x0 + sw][torn] = col * 0.9
    return np.clip(alb, 0, 1), np.clip(rough, 0, 1), height


def _spray_tags(alb, rng, n, band):
    """Spray-paint tags: loopy strokes with an outline and drips (vandalism), drawn as soft discs along random curves."""
    h, w = alb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    pal = [[20, 20, 22], [235, 235, 235], [200, 30, 40], [40, 90, 200], [240, 200, 30], [30, 150, 70], [210, 60, 170]]
    for _ in range(n):
        cx, cy = rng.uniform(0.1, 0.9) * w, rng.uniform(*band) * h
        sw = rng.uniform(0.12, 0.3) * w
        col = srgb(pal[int(rng.integers(len(pal)))])
        out = srgb(pal[int(rng.integers(len(pal)))])
        r = max(2.0, rng.uniform(0.006, 0.013) * w)
        mask = np.zeros((h, w))
        letters = int(rng.integers(3, 7))
        for k in range(letters):                                       # one loop per 'letter'
            lx = cx - sw / 2 + sw * (k + 0.5) / letters
            amp = rng.uniform(0.03, 0.07) * h
            for s in np.linspace(0, 1, 40):
                a = 2 * np.pi * s * rng.uniform(0.8, 1.6)
                px = lx + np.sin(a) * sw / letters * 0.45 + rng.normal(0, 0.6)
                py = cy - np.cos(a * 0.5) * amp + s * amp * 0.6
                x0, x1 = int(max(0, px - 3 * r)), int(min(w, px + 3 * r))
                y0, y1 = int(max(0, py - 3 * r)), int(min(h, py + 3 * r))
                if x1 <= x0 or y1 <= y0:
                    continue
                d = np.hypot(xx[y0:y1, x0:x1] - px, yy[y0:y1, x0:x1] - py)
                mask[y0:y1, x0:x1] = np.maximum(mask[y0:y1, x0:x1], np.clip(1.6 - d / r, 0, 1))
        for _ in range(int(rng.integers(2, 6))):                       # drips
            dx = int(rng.uniform(cx - sw / 2, cx + sw / 2))
            if 0 <= dx < w:
                y0 = int(cy)
                y1 = min(h, y0 + int(rng.uniform(0.03, 0.12) * h))
                mask[y0:y1, max(0, dx - 1):dx + 1] = np.maximum(mask[y0:y1, max(0, dx - 1):dx + 1], 0.8)
        outline = np.clip(_dilate(mask, int(r * 0.6) + 1) - mask, 0, 1)
        alb = alb * (1 - outline[..., None]) + out * outline[..., None]
        alb = alb * (1 - mask[..., None] * 0.92) + col * mask[..., None] * 0.92
    return alb


def _dilate(m, k):
    out = m.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            if dx * dx + dy * dy <= k * k:
                out = np.maximum(out, np.roll(np.roll(m, dy, 0), dx, 1))
    return out


def gen_rubble_stone(p, size, rng):
    """'Batu kali' rubble masonry of the Viaduk abutments and the Cikapundung walls (sv2024_viaduk_perintis /
    sv2024_viaduct_river_east): dark andesite stones in irregular polygons, raised pale mortar joints, moss and
    lime run-off."""
    h, w = size
    f1, f2, cid = voronoi(size, rng, p.get("cells", 60))
    edge = f2 - f1
    joint_px = p.get("joint_px", 5.0)
    joint = np.clip(1.0 - (edge - joint_px * 0.4) / joint_px, 0, 1)
    shade = rng.uniform(0.55, 1.15, int(cid.max()) + 1)[cid]
    large = fbm(size, rng, beta=2.8, low_cut=1.0)
    fine = fbm(size, rng, beta=1.3, low_cut=20.0)
    stone = srgb(p["base_rgb"]) * shade[..., None] * (0.85 + 0.3 * fine[..., None])
    mortar = srgb(p["mortar_rgb"]) * (0.85 + 0.25 * large[..., None])
    alb = stone * (1 - joint[..., None]) + mortar * joint[..., None]
    moss = np.clip((fbm(size, rng, beta=2.4, low_cut=2.0) - 0.62) * 4.0, 0, 1) * p.get("moss", 0.5)
    alb = alb * (1 - moss[..., None]) + srgb([62, 78, 40]) * moss[..., None]
    t = (np.arange(h)[:, None] + 0.5) / h
    lime = np.clip((np.repeat(fbm((8, w), rng, beta=1.4, low_cut=4.0)[:1], h, axis=0) - 0.6) * 3, 0, 1) * (1 - t) * 0.4
    alb = alb * (1 - lime[..., None]) + srgb([200, 198, 186]) * lime[..., None]
    dome = np.clip(edge / (joint_px * 3.0), 0, 1) ** 0.5
    height = 0.02 * dome * (1 - joint) + 0.004 * fine
    rough = np.clip(0.88 - 0.1 * (1 - joint) + 0.05 * large, 0, 1)
    return np.clip(alb, 0, 1), rough, height


def gen_graffiti(p, size, rng):
    """Vandalism decal atlas (RGBA): 4 horizontal bands of spray tags on transparent background, used on alpha
    decal quads over walls, bridge piers and shutters."""
    h, w = size
    bh = h // 4
    out = np.zeros((h, w, 4))
    for k in range(4):
        tagged = _spray_tags(np.zeros((bh, w, 3)) + 0.5, rng, int(rng.integers(2, 4)), (0.35, 0.6))
        a = (np.abs(tagged - 0.5).sum(axis=-1) > 0.02).astype(float)
        a[:3] = 0
        a[-3:] = 0
        out[k * bh:(k + 1) * bh, :, :3] = tagged
        out[k * bh:(k + 1) * bh, :, 3] = a * rng.uniform(0.75, 0.95)
    return np.clip(out, 0, 1), np.full(size, 0.6), np.zeros(size)


def gen_products(p, size, rng):
    """Shop shelf product faces (no real brands): grid of packs / bottles / cans in bright retail colours with label
    bands, big blobs of 'logo', price strips. Mapped onto 3D product boxes on the Circle K shelves."""
    h, w = size
    alb = np.ones((h, w, 3)) * srgb([236, 236, 232])
    pal = [[214, 30, 38], [246, 196, 30], [30, 90, 190], [26, 150, 70], [240, 120, 30], [120, 40, 140], [250, 250, 245],
           [30, 30, 32], [200, 220, 240], [230, 80, 140]]
    gx, gy = p.get("grid", [8, 4])
    cw, ch = w // gx, h // gy
    yy, xx = np.mgrid[0:ch, 0:cw]
    for i in range(gx):
        for j in range(gy):
            c = srgb(pal[int(rng.integers(len(pal)))])
            c2 = srgb(pal[int(rng.integers(len(pal)))])
            cell = np.ones((ch, cw, 3)) * c
            band = (yy > ch * rng.uniform(0.25, 0.45)) & (yy < ch * rng.uniform(0.55, 0.75))
            cell[band] = c2
            cxl, cyl, rr = cw * rng.uniform(0.3, 0.7), ch * rng.uniform(0.2, 0.5), min(cw, ch) * rng.uniform(0.12, 0.22)
            logo = np.hypot(xx - cxl, (yy - cyl) * 1.4) < rr
            cell[logo] = srgb([250, 250, 245]) if c.mean() < 0.6 else srgb([30, 30, 32])
            txt = (yy > ch * 0.78) & (yy < ch * 0.84) & (xx > cw * 0.15) & (xx < cw * rng.uniform(0.5, 0.85))
            cell[txt] = cell[txt] * 0.4
            cell[:2] = cell[-2:] = cell[:, :2] = cell[:, -2:] = srgb([40, 40, 40])
            alb[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = cell * (0.9 + 0.15 * rng.random())
    return np.clip(alb, 0, 1), np.full(size, 0.35), np.zeros(size)


def gen_paintings(p, size, rng):
    """Street paintings sold along Jl. Braga (own procedural art, no copies): atlas of canvases - landscapes with sky
    gradient, volcano / hills, rice terraces, sea with boats, flower vases, abstract colour fields; brush-stroke noise."""
    h, w = size
    gx, gy = p.get("grid", [4, 4])
    cw, ch = w // gx, h // gy
    alb = np.zeros((h, w, 3))
    yy, xx = np.mgrid[0:ch, 0:cw] / np.array([ch, cw])[:, None, None]
    for i in range(gx):
        for j in range(gy):
            kind = (i + j * gx) % 6
            strokes = fbm((ch, cw), rng, beta=1.6, low_cut=6.0)[..., None]
            sky_top, sky_bot = np.array(rng.uniform(0.2, 0.7, 3)), np.array([0.95, rng.uniform(0.6, 0.85), rng.uniform(0.4, 0.7)])
            cell = sky_top * (1 - yy[..., None]) + sky_bot * yy[..., None]
            if kind in (0, 1, 2):                                          # hills / volcano / terraces
                hz = 0.45 + 0.1 * np.sin(xx * rng.uniform(4, 9) + rng.uniform(0, 6))
                if kind == 1:
                    hz = np.minimum(hz, 0.25 + np.abs(xx - 0.5) * 1.4)
                land = yy > hz
                g = np.array([rng.uniform(0.1, 0.3), rng.uniform(0.35, 0.6), rng.uniform(0.1, 0.25)])
                cell[land] = g * (0.7 + 0.5 * yy[land][..., None])
                if kind == 2:
                    bands = ((yy * 14 + np.sin(xx * 6) * 0.6) % 1.0) < 0.12
                    cell[land & bands] *= 0.55
            elif kind == 3:                                                # sea + boats
                sea = yy > 0.55
                cell[sea] = np.array([0.1, 0.35, 0.6]) * (0.8 + 0.4 * strokes[sea])
                for _ in range(3):
                    bx, by = rng.uniform(0.1, 0.9), rng.uniform(0.6, 0.85)
                    hull = (np.abs(xx - bx) < 0.07) & (yy > by) & (yy < by + 0.04)
                    sail = (xx > bx - 0.01) & (xx < bx + 0.05 * (by + 0.0 - yy) / 0.15 + 0.0) & (yy < by) & (yy > by - 0.15)
                    cell[hull] = [0.45, 0.2, 0.1]
                    cell[sail] = [0.95, 0.92, 0.85]
            elif kind == 4:                                                # flowers in a vase
                cell[:] = np.array(rng.uniform(0.15, 0.4, 3))
                vase = (np.abs(xx - 0.5) < 0.12 - (yy - 0.75) * 0.2) & (yy > 0.6)
                cell[vase] = [0.7, 0.55, 0.3]
                for _ in range(9):
                    fx, fy, fr = rng.uniform(0.25, 0.75), rng.uniform(0.15, 0.55), rng.uniform(0.04, 0.08)
                    cell[np.hypot(xx - fx, yy - fy) < fr] = rng.choice([[0.9, 0.2, 0.25], [0.95, 0.8, 0.2], [0.95, 0.95, 0.9], [0.6, 0.2, 0.6]])
            else:                                                          # abstract colour fields
                for _ in range(6):
                    x0, y0 = rng.uniform(0, 0.8), rng.uniform(0, 0.8)
                    blk = (xx > x0) & (xx < x0 + rng.uniform(0.15, 0.5)) & (yy > y0) & (yy < y0 + rng.uniform(0.15, 0.5))
                    cell[blk] = rng.uniform(0.05, 0.95, 3)
            cell = cell * (0.82 + 0.3 * strokes)
            cell[:3] = cell[-3:] = cell[:, :3] = cell[:, -3:] = [0.92, 0.9, 0.85]
            alb[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = cell
    return np.clip(alb, 0, 1), np.full(size, 0.55), np.zeros(size)


def gen_floor_tiles(p, size, rng):
    """Glazed ceramic floor tiles (shop interior): square tiles, grout lines, slight shade per tile, scuffs."""
    h, w = size
    n = p.get("tiles", 4)
    yy, xx = np.mgrid[0:h, 0:w]
    tx, ty = (xx * n // w), (yy * n // h)
    shade = rng.uniform(0.94, 1.04, (n, n))[ty, tx]
    grout = ((xx % (w // n)) < 2) | ((yy % (h // n)) < 2)
    alb = srgb(p["base_rgb"]) * shade[..., None] * (0.95 + 0.08 * fbm(size, rng, beta=2.0, low_cut=3.0)[..., None])
    alb[grout] = srgb(p.get("grout_rgb", [150, 146, 138]))
    height = np.where(grout, -0.0015, 0.0)
    rough = np.where(grout, 0.9, p.get("roughness", 0.15))
    return np.clip(alb, 0, 1), rough, height


def gen_corrugated(p, size, rng):
    """Corrugated zinc / tin sheet (tyre stall roofs, fences): sine ribs along U, rust and dust."""
    h, w = size
    u = (np.arange(w)[None, :] + 0.5) / w * p["tile_u_m"]
    rib = 0.5 + 0.5 * np.sin(2 * np.pi * u / p.get("rib_m", 0.076))
    alb = srgb(p["base_rgb"]) * (0.75 + 0.35 * rib[..., None]) * (0.85 + 0.3 * fbm(size, rng, beta=2.8, low_cut=1.0)[..., None])
    rust = np.clip((fbm(size, rng, beta=2.2, low_cut=3.0) - (1 - 0.5 * p.get("rust", 0.5))) * 5, 0, 1)
    alb = alb * (1 - rust[..., None]) + srgb([120, 62, 30]) * rust[..., None]
    return np.clip(alb, 0, 1), np.clip(0.45 + 0.5 * rust, 0, 1), 0.012 * rib * np.ones(size)


def _scan_rgb(name, size):
    """Albedo of an imported photo-scanned set (assets/textures/<name>_albedo.png) resampled to size (rows, cols).
    Needs Blender (bpy) - make_textures.py runs inside it."""
    import os
    import bpy
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures", name + "_albedo.png")
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
    rows = (np.arange(size[0]) * h / size[0]).astype(int) % h
    cols = (np.arange(size[1]) * w / size[1]).astype(int) % w
    return a[rows][:, cols]


def gen_curb_real(p, size, rng):
    """Weathered painted kerb (user photos 2026-10-08): black / white blocks on a real concrete scan; paint faded,
    dirty and chipped (worst at the block ends and along both arrises), dark open joints between the blocks with moss,
    a grime / moss band where the kerb meets the gutter. Rows = V (along the road), cols = U (across the profile)."""
    h, w = size
    conc = _scan_rgb(p["base_scan"], size)
    lum = conc.mean(axis=2, keepdims=True)
    v_m = (np.arange(h)[:, None] + 0.5) / h * p["tile_v_m"]
    u_m = (np.arange(w)[None, :] + 0.5) / w * p["tile_u_m"]
    bl = p["block_length_m"]
    block = (np.floor(v_m / bl) % 2).astype(bool)
    pos = (v_m % bl) / bl                                              # 0..1 inside a block
    white = srgb(p["paint_rgb"][1]) * (0.97 + 0.25 * (lum / max(lum.mean(), 1e-3) - 1.0))
    black = srgb(p["paint_rgb"][0]) * (0.9 + 0.35 * (lum / max(lum.mean(), 1e-3) - 1.0))
    alb = np.where(block[..., None], white, black)
    # chipped paint: noise, stronger near the block ends and the two arrises (u edges)
    edge = np.minimum(np.minimum(pos, 1 - pos) * bl, 0.12) / 0.12                 # 0 at the block ends
    arris = np.minimum(np.minimum(u_m, p["tile_u_m"] - u_m), 0.04) / 0.04
    wear = fbm(size, rng, beta=2.2, low_cut=2.0) + 0.22 * (1 - edge) ** 2 + 0.25 * (1 - arris) ** 2
    chips = wear > p.get("chip_threshold", 0.78)
    alb = np.where(chips[..., None], conc * 0.95, alb)
    # dirt: large blotches + rain streaks along the profile, grime band at the gutter side (u = 0)
    dirt = fbm(size, rng, beta=3.0, low_cut=1.0)
    streak = np.clip((np.repeat(fbm((h, 1), rng, beta=2.0, low_cut=1.0), w, 1) - 0.45) * 2.2, 0, 1) * fbm(size, rng, beta=3.5, low_cut=1.0)
    gutter = np.clip(1 - u_m / p.get("gutter_band_m", 0.07), 0, 1) * (0.6 + 0.4 * dirt)
    alb = alb * (0.84 + 0.16 * dirt[..., None]) * (1 - 0.3 * streak[..., None])
    moss = srgb(p["moss_rgb"]) * (0.7 + 0.5 * fbm(size, rng, beta=1.5, low_cut=4.0)[..., None])
    alb = alb * (1 - 0.75 * gutter[..., None]) + moss * (0.75 * gutter[..., None])
    # open joints: 12 mm dark gap every block, moss tufts in them
    jw = p.get("joint_m", 0.012) / bl
    joint = (pos < jw / 2) | (pos > 1 - jw / 2)
    tuft = fbm(size, rng, beta=1.2, low_cut=6.0) > 0.45
    alb = np.where(joint[..., None], np.where(tuft[..., None], moss * 0.8, np.full(3, 0.05)), alb)
    height = 0.0015 * fbm(size, rng, beta=1.5, low_cut=8.0) - 0.0006 * chips - 0.004 * joint
    rough = np.clip(np.where(chips | joint, 0.95, p["roughness"]) + 0.1 * (dirt - 0.5), 0, 1)
    return np.clip(alb, 0, 1), rough, height


def gen_glass_dirty(p, size, rng):
    """Roof glass seen from below (1994 Coffee, user 2026-10-10): dust film thicker at the low edge, dried drip runs,
    a few dead leaves / twigs lying on top (dark silhouettes), clean wiped patches."""
    h, w = size
    dust = fbm(size, rng, beta=2.2, low_cut=2.0)
    yy = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    film = 0.55 * dust + 0.45 * yy ** 2                                 # rain washes dust to the low edge (v = 1)
    runs = np.zeros(size)
    for _ in range(int(p.get("runs", 40))):                             # dried drips running down-slope
        x0 = rng.integers(0, w); y0 = rng.integers(0, h // 2); ln = rng.integers(h // 6, h // 2)
        wd = rng.integers(1, 4)
        runs[y0:y0 + ln, max(0, x0 - wd):x0 + wd] += rng.uniform(0.05, 0.14)
    col = np.ones((h, w, 3)) * srgb(p["base_rgb"])
    col = col * (1 - 0.25 * film[..., None]) + srgb([120, 110, 90]) * 0.25 * film[..., None]
    alpha = np.clip(p["alpha"] + 0.35 * film + np.clip(runs, 0, 0.5), 0.08, 0.85)
    yy_, xx_ = np.mgrid[0:h, 0:w]
    for _ in range(int(p.get("leaves", 14))):                           # leaves: rotated ellipses, brown, opaque
        cx, cy = rng.integers(0, w), rng.integers(0, h)
        ls_ = p.get("leaf_scale", 1.0)
        a, b = rng.uniform(w * 0.012, w * 0.03) * ls_, rng.uniform(w * 0.005, w * 0.012) * ls_
        t = rng.uniform(0, np.pi)
        dx, dy = (xx_ - cx), (yy_ - cy)
        u = dx * np.cos(t) + dy * np.sin(t); v = -dx * np.sin(t) + dy * np.cos(t)
        m = (u / a) ** 2 + (v / b) ** 2 < 1
        col[m] = srgb([rng.integers(60, 110), rng.integers(45, 70), rng.integers(20, 40)])
        alpha[m] = 0.97
    return np.concatenate([col, alpha[..., None]], axis=-1), np.full(size, 0.12), np.zeros(size)


def gen_puddle(p, size, rng):
    """Irregular rain puddle decal: dark wet rim, mirror-flat water, alpha 0 outside (alpha-blended over the floor)."""
    h, w = size
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    shape = r + 0.45 * (fbm(size, rng, beta=2.0, low_cut=1.0) - 0.5)
    water = shape < 0.62
    wet = (shape < 0.85) & ~water
    col = np.ones((h, w, 3)) * srgb(p["base_rgb"])
    alpha = np.where(water, 0.88, np.where(wet, 0.45 * (0.85 - shape) / 0.23, 0.0))
    rough = np.where(water, 0.03, 0.35)
    return np.concatenate([col, alpha[..., None]], axis=-1), rough, np.zeros(size)


def gen_rust_streak(p, size, rng):
    """Tileable run-off stains below AC units / brackets: thin brown-orange vertical runs, uneven, alpha-blended."""
    h, w = size
    a = np.zeros(size)
    for _ in range(int(p.get("runs", 22))):
        x0 = rng.integers(0, w); wd = rng.integers(2, max(3, w // 60))
        ln = rng.integers(h // 3, h)
        y0 = rng.integers(0, h)
        ys = (np.arange(ln) + y0) % h
        fade = np.linspace(rng.uniform(0.5, 0.9), 0.0, ln)
        for k in range(-wd, wd + 1):
            a[ys, (x0 + k) % w] = np.maximum(a[ys, (x0 + k) % w], fade * (1 - abs(k) / (wd + 1)))
    a *= 0.6 + 0.4 * fbm(size, rng, beta=2.0, low_cut=2.0)
    col = np.ones((h, w, 3)) * srgb(p["base_rgb"])
    return np.concatenate([col, np.clip(a, 0, 0.8)[..., None]], axis=-1), np.full(size, 0.8), np.zeros(size)


GENERATORS = {"rust_streak": gen_rust_streak, "glass_dirty": gen_glass_dirty, "puddle": gen_puddle, "paintings": gen_paintings, "roller_shutter": gen_roller_shutter, "rubble_stone": gen_rubble_stone, "graffiti": gen_graffiti, "products": gen_products, "floor_tiles": gen_floor_tiles, "corrugated": gen_corrugated, "hex_paver": gen_hex_paver, "rug": gen_rug, "shutter": gen_shutter, "grating": gen_grating, "chevron": gen_chevron, "glass_tint": gen_glass_tint, "shop_interior": gen_shop_interior, "asphalt_coarse": gen_asphalt_coarse, "fence_bars": gen_fence_bars, "bike_icon": gen_bike_icon, "brushed_metal": gen_brushed_metal, "ballast": gen_ballast, "grime_atlas": gen_grime_atlas, "road_wear": gen_road_wear, "mural": gen_mural, "leaf_cluster": gen_leaf_cluster, "bark": gen_bark, "asphalt": gen_asphalt, "leaf": gen_leaf, "roof_tiles": gen_roof_tiles, "pavers": gen_pavers, "curb": gen_curb, "curb_real": gen_curb_real,
              "plaster": gen_plaster, "generic": gen_generic, "paint": gen_paint, "wood": gen_wood}


def generate_texture_set(name, p, out_dir, seed):
    """Create albedo/normal/roughness PNGs for one catalog entry.
    Returns dict with file paths and pixel size."""
    rng = np.random.default_rng(seed)
    res = p["resolution"]
    size = (res[1], res[0]) if isinstance(res, list) else (res, res)   # (rows, cols)
    albedo, rough, height = GENERATORS[p["generator"]](p, size, rng)
    tile_u = p.get("tile_u_m", p.get("tile_m", 1.0))
    mpp = tile_u / size[1]
    normal = normal_from_height(np.broadcast_to(height, size).astype(np.float64),
                                p.get("normal_strength", 1.0), mpp)
    files = {}
    for kind, img in (("albedo", albedo), ("normal", normal), ("roughness", rough)):
        path = f"{out_dir}/{name}_{kind}.png"
        write_png(path, img)
        files[kind] = path
    return {"files": files, "pixels": size}
