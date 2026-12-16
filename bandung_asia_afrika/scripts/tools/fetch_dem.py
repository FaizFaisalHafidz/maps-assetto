"""
fetch_dem.py — Download Copernicus GLO-30 DEM tiles and crop them to the
terrain area of interest (project.json -> terrain).

Usage:
    D:\\Blender\\blender.exe --background --factory-startup --python scripts/tools/fetch_dem.py

    - downloaded tiles are cached in data/references/dem/ (never re-downloaded)
    - output: a small JSON grid at project.json terrain.dem_file

Copernicus DEM GLO-30: (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space
GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA.
Free to use with attribution. It is a DSM (includes buildings and trees).
"""

import datetime
import json
import math
import os
import sys
import urllib.request

import numpy as np

SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
sys.path.insert(0, SCRIPTS_DIR)

from geotiff_reader import GeoTiff  # noqa: E402

TILE_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"
ARCSEC = 1.0 / 3600.0  # GLO-30 spacing for |lat| < 50 deg
ATTRIBUTION = ("Copernicus DEM GLO-30: (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH "
               "2014-2018, provided under COPERNICUS by the European Union and ESA")


def tile_name(lat_floor, lon_floor):
    ns = f"{'N' if lat_floor >= 0 else 'S'}{abs(lat_floor):02d}"
    ew = f"{'E' if lon_floor >= 0 else 'W'}{abs(lon_floor):03d}"
    return f"Copernicus_DSM_COG_10_{ns}_00_{ew}_00_DEM"


def ensure_tile(name, cache_dir):
    path = os.path.join(cache_dir, name + ".tif")
    if not os.path.isfile(path):
        url = TILE_URL.format(name=name)
        print(f"Downloading {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "bandung_asia_afrika-pipeline/0.1"})
        with urllib.request.urlopen(req, timeout=300) as resp, open(path + ".part", "wb") as out:
            out.write(resp.read())
        os.replace(path + ".part", path)
    return path


def main():
    with open(os.path.join(PROJECT_ROOT, "data", "project.json"), encoding="utf-8") as fh:
        terrain = json.load(fh)["terrain"]
    south, west, north, east = terrain["aoi_south_west_north_east"]
    margin = terrain.get("dem_margin_px", 6) * ARCSEC
    south, west, north, east = south - margin, west - margin, north + margin, east + margin

    # Output grid aligned to whole arc-seconds (GLO-30 pixel centres).
    lat0 = math.ceil(north / ARCSEC) * ARCSEC          # northernmost row
    lon0 = math.floor(west / ARCSEC) * ARCSEC
    rows = int(math.ceil((lat0 - south) / ARCSEC)) + 1
    cols = int(math.ceil((east - lon0) / ARCSEC)) + 1
    grid = np.full((rows, cols), np.nan)

    cache_dir = os.path.join(PROJECT_ROOT, "data", "references", "dem")
    os.makedirs(cache_dir, exist_ok=True)
    tiles = []
    for lat_f in range(math.floor(south), math.floor(north) + 1):
        for lon_f in range(math.floor(west), math.floor(east) + 1):
            name = tile_name(lat_f, lon_f)
            tif = GeoTiff(ensure_tile(name, cache_dir))
            tiles.append(name)
            # Which output rows/cols fall inside this tile?
            r_first, c_first = tif.pixel_of(lat0, lon0)
            r_first, c_first = int(round(r_first)), int(round(c_first))
            window = tif.read_window(r_first, r_first + rows, c_first, c_first + cols)
            # read_window clips to the tile; place the clipped part correctly
            r_off, c_off = max(0, -r_first), max(0, -c_first)
            grid[r_off:r_off + window.shape[0], c_off:c_off + window.shape[1]] = window

    if np.isnan(grid).any():
        raise RuntimeError("DEM crop has gaps (tile missing?)")
    if (grid < -1000).any():
        raise RuntimeError("DEM crop contains NoData values")

    out_path = os.path.join(PROJECT_ROOT, terrain["dem_file"])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    out = {
        "source": "Copernicus DEM GLO-30 (DSM: includes buildings/trees)",
        "attribution": ATTRIBUTION,
        "tiles": tiles,
        "vertical_datum": "EGM2008 (metres above mean sea level)",
        "horizontal_crs": "WGS84",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lat0": lat0, "lon0": lon0, "dlat": -ARCSEC, "dlon": ARCSEC,
        "rows": rows, "cols": cols,
        "values": [[round(float(v), 2) for v in row] for row in grid],
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    print(f"Wrote {rows} x {cols} DEM grid to {out_path}")
    print(f"Elevation range: {grid.min():.1f} .. {grid.max():.1f} m")


if __name__ == "__main__":
    main()
