"""Tree crown detection from Esri World Imagery z19 tiles (analysis only; the
imagery is never copied into the map). Download z19 tiles 418851..418873 x 272245..272252 into
$BAM_TILE_DIR/esri/{y}_{x}.jpg first. Args after --: DX DY [--write]
DX/DY = shift imagery -> OSM frame in metres."""
import bpy, sys, os, math, json
import numpy as np
S = os.environ.get("BAM_TILE_DIR", os.path.join(__import__("tempfile").gettempdir(), "bam_imagery"))   # tiles in S/esri/{y}_{x}.jpg, not distributed
S = r"C:\Users\FAIZ\AppData\Local\Temp\claude\D--PROJECT-KAI\52b9c841-bbbd-4590-a791-c43f4fef175a\scratchpad"
sys.path.insert(0, ROOT + r"\scripts")
from coordinate import GeoReference
from building_data import load_buildings
from texture_generator import write_png

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DX, DY = (float(args[0]), float(args[1])) if len(args) >= 2 else (0.0, 0.0)
WRITE = "--write" in args
X0, X1, Y0, Y1, Z = 418851, 418873, 272245, 272252, 19
W, H = (X1 - X0 + 1) * 256, (Y1 - Y0 + 1) * 256
mos = np.zeros((H, W, 3))
for ty in range(Y0, Y1 + 1):
    for tx in range(X0, X1 + 1):
        p = os.path.join(S, "esri", f"{ty}_{tx}.jpg")
        if os.path.getsize(p) < 2000:
            continue
        img = bpy.data.images.load(p)
        a = np.array(img.pixels[:]).reshape(256, 256, 4)[::-1, :, :3]
        bpy.data.images.remove(img)
        mos[(ty - Y0) * 256:(ty - Y0 + 1) * 256, (tx - X0) * 256:(tx - X0 + 1) * 256] = a

g = GeoReference(-6.921, 107.609, 700)
n = 2 ** Z
def px_to_latlon(px, py):
    lon = (X0 + px / 256.0) / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (Y0 + py / 256.0) / n))))
    return lat, lon
pts = [(0, 0), (W, 0), (0, H)]
loc = [g.to_local(*px_to_latlon(*p_), 700)[:2] for p_ in pts]
ax = ((loc[1][0] - loc[0][0]) / W, (loc[2][0] - loc[0][0]) / H)
ay = ((loc[1][1] - loc[0][1]) / W, (loc[2][1] - loc[0][1]) / H)
def to_local(px, py):
    return (loc[0][0] + ax[0] * px + ax[1] * py + DX, loc[0][1] + ay[0] * px + ay[1] * py + DY)
def to_px(x, y):
    x -= DX; y -= DY
    det = ax[0] * ay[1] - ax[1] * ay[0]
    dx, dy = x - loc[0][0], y - loc[0][1]
    return ((dx * ay[1] - dy * ax[1]) / det, (ax[0] * dy - ay[0] * dx) / det)
mpp = math.hypot(ax[0], ay[0])
print("CHECK mosaic", W, H, "m/px %.3f" % mpp)

def box_blur(a, r):
    p = np.pad(a, r + 1, mode="edge")
    c = p.cumsum(0).cumsum(1)
    k = 2 * r + 1
    s = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    return s[:a.shape[0], :a.shape[1]] / (k * k)

def raster_polygon(mask, ring_px):
    xs = [p[0] for p in ring_px]; ys = [p[1] for p in ring_px]
    x0, x1 = max(int(min(xs)), 0), min(int(max(xs)) + 1, W)
    y0, y1 = max(int(min(ys)), 0), min(int(max(ys)) + 1, H)
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
    inside = np.zeros(xx.shape, bool)
    m = len(ring_px)
    for i in range(m):
        (xa, ya), (xb, yb) = ring_px[i], ring_px[(i + 1) % m]
        cond = (ya > yy) != (yb > yy)
        xint = xa + (yy - ya) * (xb - xa) / ((yb - ya) if yb != ya else 1e-9)
        inside ^= cond & (xx < xint)
    mask[y0:y1, x0:x1] |= inside

R, G, B = mos[..., 0], mos[..., 1], mos[..., 2]
lum = 0.3 * R + 0.59 * G + 0.11 * B
exg = 2 * G - R - B
tex = np.sqrt(np.maximum(box_blur(lum ** 2, 3) - box_blur(lum, 3) ** 2, 0))
sat = mos.max(-1) - mos.min(-1)
veg = (exg > 0.07) & (G > R + 0.02) & (G > B + 0.03) & (sat > 0.06)
canopy_raw = veg & (tex > 0.025) & (lum < 0.5)
canopy = box_blur(canopy_raw.astype(float), 4) > 0.45

bl, _ = load_buildings(ROOT + r"\data\buildings\asia_afrika_buildings_osm.geojson", g, None, log=lambda *a: None)
roof = np.zeros((H, W), bool)
for b in bl:
    raster_polygon(roof, [to_px(x, y) for x, y in b.outer])
roof_core = box_blur(roof.astype(float), 6) > 0.99          # interior > ~1.8 m from the outline
canopy &= ~roof_core
print("CHECK canopy fraction %.3f, roofs %.3f" % (canopy.mean(), roof.mean()))

# greedy disc packing at local maxima, large crowns first
def max_filter(a, r):
    """Separable sliding-window maximum (window 2r+1)."""
    out = a.copy()
    for axis in (0, 1):
        src = out.copy()
        for s in range(1, r + 1):
            out = np.maximum(out, np.roll(src, s, axis=axis))
            out = np.maximum(out, np.roll(src, -s, axis=axis))
    return out

trees = []
remaining = canopy.copy()
for r_m in (7.0, 5.5, 4.5, 3.5, 2.7, 2.0):
    r = max(2, int(round(r_m / mpp)))
    frac = box_blur(remaining.astype(float), int(r * 0.7))
    peak = (frac > 0.8) & (frac >= max_filter(frac, int(r * 1.5)) - 1e-9)
    ys, xs = np.nonzero(peak)
    order = np.argsort(-frac[ys, xs])
    taken = []
    for k in order:
        y, x = int(ys[k]), int(xs[k])
        if not remaining[y, x]:
            continue
        if any((x - tx) ** 2 + (y - ty) ** 2 < (1.6 * r) ** 2 for tx, ty in taken[-400:]):
            continue
        taken.append((x, y))
        y0, y1, x0, x1 = max(0, y - r), min(H, y + r + 1), max(0, x - r), min(W, x + r + 1)
        yy, xx = np.ogrid[y0:y1, x0:x1]
        remaining[y0:y1, x0:x1] &= ~((xx - x) ** 2 + (yy - y) ** 2 <= r * r)
        lx, ly = to_local(x + 0.5, y + 0.5)
        trees.append({"x": round(lx, 2), "y": round(ly, 2), "crown_radius_m": r_m, "score": round(float(frac[y, x]), 2)})
    print("CHECK radius %.1f m: %d crowns" % (r_m, len(taken)))
print("CHECK total trees", len(trees))

# preview: imagery dimmed, canopy green, roofs outlined red, detected crowns yellow circles
prev = mos * 0.6
prev[canopy] = prev[canopy] * 0.4 + np.array([0.1, 0.6, 0.1]) * 0.6
edge = roof & ~(box_blur(roof.astype(float), 1) > 0.99)
prev[edge] = [1, 0, 0]
for t in trees:
    px, py = to_px(t["x"], t["y"])
    r = t["crown_radius_m"] / mpp
    for a in np.linspace(0, 2 * math.pi, 40):
        xi, yi = int(px + r * math.cos(a)), int(py + r * math.sin(a))
        if 0 <= xi < W and 0 <= yi < H:
            prev[yi, xi] = [1, 1, 0]
write_png(os.path.join(S, "trees_preview.png"), prev[:, :])
write_png(os.path.join(S, "trees_preview_west.png"), prev[:, :2600])
if WRITE:
    os.makedirs(ROOT + r"\data\vegetation", exist_ok=True)
    feats = []
    for i, t in enumerate(trees):
        lat, lon, _ = g.to_wgs84(t["x"], t["y"])
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 7), round(lat, 7)]},
                      "properties": {"id": f"T{i:04d}", "crown_radius_m": t["crown_radius_m"], "score": t["score"],
                                     "source": "Esri World Imagery z19 (visual analysis only, crown detection)",
                                     "confidence": "ESTIMATED", "imagery_shift_m": [DX, DY]}})
    json.dump({"type": "FeatureCollection",
               "description": "Tree crowns detected from aerial imagery (green + textured + dark pixels, roofs excluded, greedy disc packing). Positions +-2 m, species UNKNOWN.",
               "features": feats}, open(ROOT + r"\data\vegetation\trees_detected.geojson", "w"), indent=1)
    print("CHECK written", len(feats))
