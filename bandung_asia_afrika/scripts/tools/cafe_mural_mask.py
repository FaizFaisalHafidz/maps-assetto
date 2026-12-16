import bpy, numpy as np
src = r"C:\Users\FAIZ\AppData\Local\Temp\claude\D--PROJECT-KAI\bc364c5e-22df-4754-8461-b5f08b2c6de6\scratchpad\cafe_mural_albedo_orig.png"
dst = r"D:\PROJECT\KAI\bandung_asia_afrika\assets\textures\cafe_mural_albedo.png"
im = bpy.data.images.load(src); w, h = im.size
px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
rgb = px[..., :3]
def blur(a, r):
    out = a.copy()
    for _ in range(r):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 5
    return out
bgl = rgb.copy()                                                    # local wall colour: heavy blur of the border-coloured field
border = np.concatenate([rgb[:20].reshape(-1, 3), rgb[-20:].reshape(-1, 3), rgb[:, :20].reshape(-1, 3), rgb[:, -20:].reshape(-1, 3)])
bg = np.median(border, 0)
lum = rgb @ np.array([0.299, 0.587, 0.114])
chroma = rgb - lum[..., None]
bgc = bg - bg @ np.array([0.299, 0.587, 0.114])
dch = np.linalg.norm(chroma - bgc, axis=-1)                         # colour difference (ignores light / dark stains)
white = (lum > 0.78) & (np.abs(chroma).max(-1) < 0.08)
dark = lum < 0.2
fg = (dch > 0.07) | white | dark
fg = blur(fg.astype(np.float32), 2) > 0.5
bgreg = np.zeros_like(fg); bgreg[0, :] = bgreg[-1, :] = True; bgreg[:, 0] = bgreg[:, -1] = True
bgreg &= ~fg
free = ~fg
for _ in range(2000):                                               # flood fill wall region from the border
    n = bgreg | (np.roll(bgreg, 1, 0) | np.roll(bgreg, -1, 0) | np.roll(bgreg, 1, 1) | np.roll(bgreg, -1, 1)) & free
    if (n == bgreg).all():
        break
    bgreg = n
poly = [(0.33, 0.03), (0.45, 0.01), (0.57, 0.04), (0.61, 0.12), (0.61, 0.62), (0.57, 0.68), (0.55, 0.85), (0.6, 1.0),
        (0.19, 1.0), (0.19, 0.84), (0.27, 0.78), (0.28, 0.66), (0.24, 0.62), (0.23, 0.45), (0.23, 0.2), (0.28, 0.08)]
yy, xx = np.mgrid[0:h, 0:w]
X, Y = xx / w, 1.0 - yy / h                                         # Blender pixels: row 0 = bottom
inside = np.zeros((h, w), bool)
for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
    c = ((y0 > Y) != (y1 > Y)) & (X < x0 + (Y - y0) * (x1 - x0) / ((y1 - y0) or 1e-9))
    inside ^= c
txt = (lum > 0.62) & (np.abs(chroma).max(-1) < 0.1)
txt = blur(txt.astype(np.float32), 2) > 0.45
m = blur(((~bgreg) | inside | txt).astype(np.float32), 2)
m[:4], m[-4:], m[:, :4], m[:, -4:] = 0, 0, 0, 0
px[..., 3] = np.clip(m, 0, 1) * 0.97
out = bpy.data.images.new("m", w, h, alpha=True); out.pixels[:] = px.ravel()
out.filepath_raw = dst; out.file_format = "PNG"; out.save()
print("MASK kept", round(float(m.mean()), 3), "bg", bg.round(2))
