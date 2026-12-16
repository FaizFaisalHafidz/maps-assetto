"""
make_sign_textures.py — Traffic sign faces and simple shop-logo roundels drawn as vector shapes
and rendered flat (Blender Workbench, orthographic) into assets/signage/<name>.png.

Indonesian prohibition signs (PM 13/2014 layout): white field, red ring, black symbol, red diagonal
bar from top-left to bottom-right. Drawn from that layout, not copied from any image.

    blender --background --factory-startup --python scripts/tools/make_sign_textures.py
"""

import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "signage")


def lin(rgb):
    return tuple(((c / 255.0 + 0.055) / 1.055) ** 2.4 if c / 255.0 > 0.04045 else c / 255.0 / 12.92 for c in rgb) + (1.0,)


WHITE, BLACK, RED = (250, 250, 248), (22, 22, 22), (200, 24, 30)
GREEN_SIGN, GREEN_SB = (0, 110, 70), (0, 112, 74)
_mats = {}


def mat(rgb):
    if rgb not in _mats:
        m = bpy.data.materials.new(f"c{len(_mats)}")
        m.diffuse_color = lin(rgb)
        _mats[rgb] = m
    return _mats[rgb]


def poly(pts, rgb, z):
    me = bpy.data.meshes.new("p")
    me.from_pydata([(x, y, z) for x, y in pts], [], [list(range(len(pts)))])
    o = bpy.data.objects.new("p", me)
    o.data.materials.append(mat(rgb))
    bpy.context.scene.collection.objects.link(o)
    return o


def disc(r, rgb, z, cx=0.0, cy=0.0, n=96):
    return poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)], rgb, z)


def ring(r0, r1, rgb, z, n=96):
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        poly([(r0 * math.cos(a), r0 * math.sin(a)), (r1 * math.cos(a), r1 * math.sin(a)),
              (r1 * math.cos(b), r1 * math.sin(b)), (r0 * math.cos(b), r0 * math.sin(b))], rgb, z)


def bar(x0, y0, x1, y1, w, rgb, z):
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * w / 2, (x1 - x0) / L * w / 2
    poly([(x0 + nx, y0 + ny), (x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny)], rgb, z)


def text(body, size, rgb, z, x=0.0, y=0.0, bold=True):
    cu = bpy.data.curves.new("t", "FONT")
    cu.body = body
    cu.size = size
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.space_line = 1.0
    if bold:
        fonts = [f for f in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf") if os.path.isfile(f)]
        if fonts:
            cu.font = bpy.data.fonts.load(fonts[0], check_existing=True)
    o = bpy.data.objects.new("t", cu)
    o.location = (x, y, z)
    o.data.materials.append(mat(rgb))
    bpy.context.scene.collection.objects.link(o)
    return o


def prohibition(symbol):
    disc(0.5, WHITE, 0.0)
    ring(0.41, 0.5, RED, 0.01)
    symbol()
    bar(-0.30, 0.30, 0.30, -0.30, 0.085, RED, 0.03)


def p_letter():
    text("P", 0.62, BLACK, 0.02, y=-0.01)


def right_turn_arrow():
    poly([(-0.17, -0.30), (-0.07, -0.30), (-0.07, 0.02), (0.10, 0.02), (0.10, 0.12), (-0.17, 0.12)], BLACK, 0.02)
    poly([(0.08, -0.06), (0.24, 0.07), (0.08, 0.20)], BLACK, 0.02)


def plate(lines, size_xy, bg=WHITE, fg=BLACK, border=True):
    w, h = size_xy
    poly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], fg if border else bg, 0.0)
    b = 0.03 if border else 0.0
    poly([(-w / 2 + b, -h / 2 + b), (w / 2 - b, -h / 2 + b), (w / 2 - b, h / 2 - b), (-w / 2 + b, h / 2 - b)], bg, 0.01)
    if border:
        b2 = 0.045
        poly([(-w / 2 + b2, -h / 2 + b2), (w / 2 - b2, -h / 2 + b2), (w / 2 - b2, h / 2 - b2), (-w / 2 + b2, h / 2 - b2)], fg, 0.012)
        b3 = 0.055
        poly([(-w / 2 + b3, -h / 2 + b3), (w / 2 - b3, -h / 2 + b3), (w / 2 - b3, h / 2 - b3), (-w / 2 + b3, h / 2 - b3)], bg, 0.014)
    n = len(lines)
    for i, (t, sz) in enumerate(lines):
        text(t, sz, fg, 0.02, y=(n - 1) / 2 * h * 0.27 - i * h * 0.27)


def cartouche_name(name, size_xy):
    """Heritage street-name plate: black rim, cream pin line, bottle-green field, white serif capitals
    (outline shared with scripts/signage_generator.cartouche_outline). Texture covers width x 1.25 height."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    from signage_generator import cartouche_outline
    w, h = size_xy
    H = h * 1.25
    out = cartouche_outline(w, h)
    cz = h / 2
    for k, (rgb, s) in enumerate(((BLACK, 1.0), ((237, 227, 194), 0.955), ((12, 62, 44), 0.935))):
        poly([(x * s, (z - cz) * s + cz - H / 2) for x, z in out], rgb, 0.005 * k)
    t = text(name, h * 0.42, WHITE, 0.02, y=cz - H / 2 - h * 0.02, bold=False)
    for f in ("C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/georgiab.ttf"):
        if os.path.isfile(f):
            t.data.font = bpy.data.fonts.load(f, check_existing=True)
            break


def ocbc_emblem(cx, cy, r, rgb, bg, z):
    """Stand-in bank emblem: ring with a vertical bar (drawn, not the trademark artwork)."""
    disc(r, rgb, z, cx, cy)
    disc(r * 0.62, bg, z + 0.002, cx, cy)
    poly([(cx - r * 0.16, cy - r * 0.62), (cx + r * 0.16, cy - r * 0.62), (cx + r * 0.16, cy + r * 0.62),
          (cx - r * 0.16, cy + r * 0.62)], rgb, z + 0.004)


def ocbc_box():
    poly([(-1.5, -0.32), (1.5, -0.32), (1.5, 0.32), (-1.5, 0.32)], WHITE, 0.0)
    ocbc_emblem(-0.95, 0.0, 0.2, RED, WHITE, 0.01)
    text("OCBC", 0.36, RED, 0.02, x=0.25, y=-0.01)


def ocbc_poster():
    poly([(-0.55, -0.8), (0.55, -0.8), (0.55, 0.8), (-0.55, 0.8)], RED, 0.0)
    ocbc_emblem(0.0, 0.32, 0.22, WHITE, RED, 0.01)
    text("OCBC", 0.22, WHITE, 0.02, y=-0.12)
    text("Bank OCBC NISP", 0.075, WHITE, 0.02, y=-0.38, bold=False)


def ocbc_monument():
    poly([(-2.4, -0.55), (2.4, -0.55), (2.4, 0.55), (-2.4, 0.55)], RED, 0.0)
    ocbc_emblem(-1.25, 0.0, 0.36, WHITE, RED, 0.01)
    text("OCBC", 0.62, WHITE, 0.02, x=0.45, y=-0.02)


def ocbc_pylon():
    poly([(-0.475, -2.7), (0.475, -2.7), (0.475, 2.7), (-0.475, 2.7)], RED, 0.0)
    ocbc_emblem(0.0, 2.0, 0.3, WHITE, RED, 0.01)
    for k, ch in enumerate("OCBC"):
        text(ch, 0.62, WHITE, 0.02, y=1.05 - k * 0.78)


def roster_tile():
    """Concrete breeze-block (roster) panel: 4 x 4 blocks, each a ring of four quarter-circle openings."""
    poly([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)], (175, 172, 165), 0.0)
    for i in range(4):
        for j in range(4):
            cx, cy = -0.375 + i * 0.25, -0.375 + j * 0.25
            disc(0.085, (52, 52, 50), 0.01, cx, cy)
            disc(0.035, (175, 172, 165), 0.02, cx, cy)
            poly([(cx - 0.125, cy - 0.006), (cx + 0.125, cy - 0.006), (cx + 0.125, cy + 0.006), (cx - 0.125, cy + 0.006)], (150, 147, 140), 0.03)
            poly([(cx - 0.006, cy - 0.125), (cx + 0.006, cy - 0.125), (cx + 0.006, cy + 0.125), (cx - 0.006, cy + 0.125)], (150, 147, 140), 0.03)


def plaque_kaa():
    poly([(-1.1, -0.45), (1.1, -0.45), (1.1, 0.45), (-1.1, 0.45)], (196, 160, 82), 0.0)
    poly([(-1.06, -0.41), (1.06, -0.41), (1.06, 0.41), (-1.06, 0.41)], (48, 34, 24), 0.01)
    text("MUSEUM", 0.2, (214, 180, 100), 0.02, y=0.16, bold=False)
    text("KONFERENSI ASIA AFRIKA", 0.15, (214, 180, 100), 0.02, y=-0.14, bold=False)


def starbucks_roundel():
    """Simplified green roundel (NOT the trademark artwork): green disc, white rings, green centre."""
    disc(0.5, GREEN_SB, 0.0)
    ring(0.465, 0.49, WHITE, 0.01)
    disc(0.3, WHITE, 0.01)
    disc(0.25, GREEN_SB, 0.02)
    poly([(0.0, 0.12), (0.035, 0.035), (0.12, 0.035), (0.05, -0.02), (0.075, -0.11), (0.0, -0.06),
          (-0.075, -0.11), (-0.05, -0.02), (-0.12, 0.035), (-0.035, 0.035)], WHITE, 0.03)


def meander(periods=8):
    """Greek-key (meander) frieze band in relief colours: cream field, grey key line, border lines."""
    w, h = float(periods), 1.0
    poly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], (232, 226, 212), 0.0)
    line, grey = 0.075, (128, 124, 116)
    bar(-w / 2, -0.44, w / 2, -0.44, 0.05, grey, 0.01)
    bar(-w / 2, 0.44, w / 2, 0.44, 0.05, grey, 0.01)
    key = [(0.0, -0.32), (0.86, -0.32), (0.86, 0.32), (0.18, 0.32), (0.18, -0.12), (0.62, -0.12), (0.62, 0.12), (0.4, 0.12)]
    for k in range(periods):
        x0 = -w / 2 + k + 0.07
        pts = [(x0 + x, y) for x, y in key]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            L = math.hypot(dx, dy)
            ex, ey = dx / L * line / 2, dy / L * line / 2       # extend so the corners close
            bar(ax - ex, ay - ey, bx + ex, by + ey, line, grey, 0.02)
        bar(x0 + 0.86, -0.32, x0 + 1.07, -0.32, line, grey, 0.02)  # link to the next key


YELLOW = (250, 196, 0)


def pedestrian_crossing():
    """Warning sign 'penyeberangan orang': yellow diamond, black rim, walking figure on zebra stripes.
    The texture is square; the sign plate is the diamond inscribed in it (signage shape 'diamond')."""
    poly([(0, 0.5), (0.5, 0), (0, -0.5), (-0.5, 0)], BLACK, 0.0)
    poly([(0, 0.455), (0.455, 0), (0, -0.455), (-0.455, 0)], YELLOW, 0.01)
    for k in range(4):                                       # zebra under the figure
        x = -0.17 + k * 0.11
        poly([(x, -0.2), (x + 0.065, -0.2), (x + 0.065, -0.13), (x, -0.13)], BLACK, 0.02)
    disc(0.045, BLACK, 0.02, cx=0.01, cy=0.2)                # head
    bar(0.0, 0.14, -0.02, 0.0, 0.07, BLACK, 0.02)            # body
    bar(-0.02, 0.0, -0.09, -0.11, 0.05, BLACK, 0.02)         # back leg
    bar(-0.02, 0.0, 0.06, -0.1, 0.05, BLACK, 0.02)           # front leg
    bar(0.0, 0.12, -0.08, 0.03, 0.035, BLACK, 0.02)          # arms
    bar(0.0, 0.12, 0.08, 0.04, 0.035, BLACK, 0.02)


ROAD_YELLOW = (226, 178, 52)


def decal_kurangi():
    poly([(-3.0, 0.92), (3.0, 0.92), (3.0, 1.0), (-3.0, 1.0)], ROAD_YELLOW, 0.0)      # stop-style bar
    text("KURANGI KECEPATAN", 0.62, ROAD_YELLOW, 0.01, y=0.3)
    text("HAK PEJALAN KAKI", 0.42, ROAD_YELLOW, 0.01, y=-0.55)


def decal_crossing_numbers():
    W_, H_ = 8.0, 1.6
    for k in range(8):                                           # numbered boxes (painted pedestrian crossing)
        x0 = -W_ / 2 + k * 1.0 + 0.08
        for (ax_, ay_, bx_, by_) in ((x0, -0.75, x0 + 0.84, -0.66), (x0, -0.14, x0 + 0.84, -0.05),
                                     (x0, -0.75, x0 + 0.09, -0.05), (x0 + 0.75, -0.75, x0 + 0.84, -0.05)):
            poly([(ax_, ay_), (bx_, ay_), (bx_, by_), (ax_, by_)], WHITE, 0.0)      # open box outline
        text(str(k + 1), 0.38, WHITE, 0.02, x=x0 + 0.42, y=-0.4)
        poly([(x0 + 0.15, 0.1), (x0 + 0.7, 0.1), (x0 + 0.7, 0.72), (x0 + 0.15, 0.72)], WHITE, 0.0)
    poly([(-W_ / 2, 0.78), (W_ / 2, 0.78), (W_ / 2, 0.8), (-W_ / 2, 0.8)], WHITE, 0.0)


DESIGNS = {
    "decal_kurangi_kecepatan": ((6.2, 2.2), 2048, decal_kurangi),
    "decal_crossing_numbers": ((8.0, 1.6), 2048, decal_crossing_numbers),
    "sign_pedestrian_crossing": ((1.0, 1.0), 512, pedestrian_crossing),
    "plate_kurangi_kecepatan": ((0.75, 1.0), 512, lambda: plate([("Kurangi", 0.15), ("Kecepatan", 0.13)], (0.75, 1.0))),
    "frieze_meander": ((8.0, 1.0), 2048, meander),
    "sign_no_parking": ((1.0, 1.0), 512, lambda: prohibition(p_letter)),
    "sign_no_right_turn": ((1.0, 1.0), 512, lambda: prohibition(right_turn_arrow)),
    "plate_sepanjang_asia_afrika": ((0.75, 1.0), 512, lambda: plate([("Sepanjang", 0.14), ("Jalan", 0.14), ("Asia Afrika", 0.13)], (0.75, 1.0))),
    "plate_menuju_jalan_braga": ((0.75, 1.0), 512, lambda: plate([("Menuju", 0.15), ("Jalan", 0.15), ("Braga", 0.15)], (0.75, 1.0))),
    "street_name_jl_braga": ((1.0, 0.25), 512, lambda: plate([("JL. BRAGA", 0.14)], (1.0, 0.25), GREEN_SIGN, WHITE)),
    "street_name_jl_asia_afrika": ((1.0, 0.25), 512, lambda: plate([("JL. ASIA AFRIKA", 0.12)], (1.0, 0.25), GREEN_SIGN, WHITE)),
    "logo_cafe_roundel_green": ((1.0, 1.0), 512, starbucks_roundel),
    "logo_ocbc_box": ((3.0, 0.64), 1024, ocbc_box),
    "ocbc_monument": ((4.8, 1.1), 1024, ocbc_monument),
    "ocbc_pylon": ((0.95, 5.4), 1024, ocbc_pylon),
    "roster_tile": ((1.0, 1.0), 512, roster_tile),
    "plaque_museum_kaa": ((2.2, 0.9), 1024, plaque_kaa),
    "poster_ocbc": ((1.1, 1.6), 512, ocbc_poster),
    "street_name_cartouche_asia_afrika": ((1.1, 0.375), 1024, lambda: cartouche_name("JL. ASIA AFRIKA", (1.1, 0.3))),
    "street_name_cartouche_braga": ((1.1, 0.375), 1024, lambda: cartouche_name("JL. BRAGA", (1.1, 0.3))),
}


def render(name, size_xy, px):
    sc = bpy.context.scene
    w, h = size_xy
    cam_d = bpy.data.cameras.new("c")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = max(w, h)
    cam = bpy.data.objects.new("c", cam_d)
    sc.collection.objects.link(cam)
    cam.location = (0, 0, 5)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.render_aa = "32"
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = px if w >= h else int(px * w / h)
    sc.render.resolution_y = px if h >= w else int(px * h / w)
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print(f"SIGN texture {name}: {sc.render.resolution_x} x {sc.render.resolution_y}")


WORN = {"decal_kurangi_kecepatan": 0.24, "decal_crossing_numbers": 0.28}


def wear_alpha(name, amount):
    """Worn road paint: punch smooth holes and specks into the alpha (asphalt shows through)."""
    import numpy as np
    path = os.path.join(OUT, name + ".png")
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    rng = np.random.default_rng(len(name))
    noise = np.zeros((h, w))
    for cells, weight in ((8, 0.55), (32, 0.3), (128, 0.15)):   # value noise, three octaves
        g = rng.random((cells + 1, int(cells * w / h) + 2))
        yy = np.linspace(0, cells, h)
        xx = np.linspace(0, g.shape[1] - 1.001, w)
        y0, x0 = yy.astype(int).clip(0, cells - 1), xx.astype(int)
        fy, fx = (yy - y0)[:, None], (xx - x0)[None, :]
        v = (g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx) * (1 - fy) + \
            (g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx) * fy
        noise += weight * v
    px[..., 3] *= np.clip((noise - amount) * 6.0, 0, 1)
    px[..., :3] *= 0.85 + 0.15 * noise[..., None]
    img.pixels = px.ravel()
    img.filepath_raw = path
    img.save()


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (size_xy, px, draw) in DESIGNS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        _mats.clear()
        draw()
        render(name, size_xy, px)
        if name in WORN:
            wear_alpha(name, WORN[name])


main()
