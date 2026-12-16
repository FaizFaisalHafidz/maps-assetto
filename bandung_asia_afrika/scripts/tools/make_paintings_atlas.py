"""
make_paintings_atlas.py: braga_paintings atlas (4 x 4 cells, 2048 px) from public-domain Mooi Indie landscapes
(Abdullah Suriosubroto, Raden Saleh, ... Wikimedia Commons, list in data/references/photos/paintings_pd/sources.txt) -
the style Jl. Braga's street painters copy (user 2026-10-16: no placeholder canvases). Each painting is cover-cropped
into its cell with a thin canvas edge; a faint canvas weave is added.

    blender -b --factory-startup --python scripts/tools/make_paintings_atlas.py
"""
import glob
import os
import sys

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from texture_generator import write_png  # noqa: E402

SRC = sorted(glob.glob(os.path.join(ROOT, "data", "references", "photos", "paintings_pd", "p*.jpg")))
N, C = 4, 512
atlas = np.zeros((N * C, N * C, 3))
weave = 0.96 + 0.04 * ((np.add.outer(np.arange(C) % 4 < 2, np.arange(C) % 4 < 2)) % 2)[..., None]
for k in range(N * N):
    im = bpy.data.images.load(SRC[k % len(SRC)])
    w, h = im.size
    px = np.array(im.pixels[:]).reshape(h, w, 4)[::-1, :, :3]               # row 0 = top
    bpy.data.images.remove(im)
    s = min(w, h)                                                            # cover crop to a square
    x0, y0 = (w - s) // 2, (h - s) // 2
    sq = px[y0:y0 + s, x0:x0 + s]
    idx = (np.arange(C) * s / C).astype(int)
    cell = sq[idx][:, idx] * weave
    cell[:6] = cell[-6:] = cell[:, :6] = cell[:, -6:] = [0.9, 0.87, 0.8]     # canvas edge
    i, j = k % N, k // N
    atlas[j * C:(j + 1) * C, i * C:(i + 1) * C] = cell
write_png(os.path.join(ROOT, "assets", "textures", "braga_paintings_albedo.png"), atlas)
print("ATLAS", len(SRC), "paintings")
