"""
make_era_grid.py: the Era Variasi Mobil sign board texture in the user's layout (2 columns x 4 rows of red boxes with white
frame + text, black background, 812 x 809 like the user's 'apa coba (1).png') so the UVs of their model map 1:1.

    D:\\Blender\\blender.exe -b --factory-startup --python scripts/tools/make_era_grid.py
"""
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "assets", "textures", "era_signs_red_albedo.png")
W, H = 812, 809
BOXES = [((24, 95, 384, 208), "AUDIO MOBIL"), ((418, 95, 778, 210), "LAMPU MOBIL"),
         ((24, 260, 384, 376), "KACA FILM"), ((418, 260, 778, 376), "TOWING BAR 4X4"),
         ((24, 416, 384, 532), "ACESORIS"), ((418, 416, 778, 532), "SARUNG JOK"),
         ((24, 570, 384, 686), "ALARM MOBIL"), ((418, 570, 778, 686), "KARPET MOBIL")]
FONT = "C:/Windows/Fonts/ariblk.ttf"

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene


def mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*[(c / 255.0) ** 2.2 for c in rgb], 1.0)
    return m


def rect(x0, y0, x1, y1, m, z):
    me = bpy.data.meshes.new("r")
    me.from_pydata([(x0, -y0, z), (x1, -y0, z), (x1, -y1, z), (x0, -y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    ob = bpy.data.objects.new("r", me)
    sc.collection.objects.link(ob)


red, white, black = mat("red", (214, 0, 0)), mat("white", (255, 255, 255)), mat("black", (0, 0, 0))
rect(0, 0, W, H, black, 0.0)
font = bpy.data.fonts.load(FONT) if os.path.isfile(FONT) else None
for (x0, y0, x1, y1), txt in BOXES:
    rect(x0, y0, x1, y1, red, 0.01)
    rect(x0 + 8, y0 + 8, x1 - 8, y1 - 8, white, 0.02)
    rect(x0 + 13, y0 + 13, x1 - 13, y1 - 13, red, 0.03)
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.align_x, cu.align_y = txt, "CENTER", "CENTER"
    if font:
        cu.font = font
    cu.size = 1.0
    ob = bpy.data.objects.new("t", cu)
    sc.collection.objects.link(ob)
    ob.data.materials.append(white)
    bpy.context.view_layer.update()
    dw, dh = ob.dimensions.x, ob.dimensions.y
    s = min((x1 - x0 - 50) / max(dw, 1e-6), (y1 - y0 - 50) / max(dh, 1e-6))
    ob.scale = (s, s, 1)
    ob.location = ((x0 + x1) / 2, -(y0 + y1) / 2, 0.05)
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
cam.ortho_scale = max(W, H)
co = bpy.data.objects.new("c", cam)
sc.collection.objects.link(co)
co.location = (W / 2, -H / 2, 10)
sc.camera = co
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "FLAT"
sc.display.shading.color_type = "MATERIAL"
sc.view_settings.view_transform = "Standard"
sc.render.resolution_x, sc.render.resolution_y = W, H
cam.sensor_fit = "HORIZONTAL"
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("ERA GRID", OUT)
