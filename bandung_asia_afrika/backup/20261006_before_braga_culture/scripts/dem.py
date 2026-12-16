"""
dem.py — Elevation grid (DEM) loading, ground filtering and sampling.

The DEM is stored as a small, human-readable JSON crop (made by
scripts/tools/fetch_dem.py) so the project does not depend on GDAL.

IMPORTANT about Copernicus GLO-30:
    It is a DSM (Digital SURFACE Model): it contains roofs and tree tops,
    not only the ground. In a dense city that adds several metres of noise.
    ground_filter() removes small raised objects (buildings) with a
    morphological opening; the result is an APPROXIMATE ground surface,
    confidence "low". Replace with DEMNAS / survey data when available.
"""

import json

import numpy as np


class DemGrid:
    """Regular lat/lon grid. values[row, col] is the elevation (m) at
    lat = lat0 + row * dlat, lon = lon0 + col * dlon  (pixel centres)."""

    def __init__(self, values, lat0, lon0, dlat, dlon, meta=None):
        self.values = np.asarray(values, dtype=np.float64)
        self.lat0, self.lon0, self.dlat, self.dlon = lat0, lon0, dlat, dlon
        self.meta = meta or {}

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        meta = {k: v for k, v in d.items() if k != "values"}
        return cls(d["values"], d["lat0"], d["lon0"], d["dlat"], d["dlon"], meta)

    @property
    def shape(self):
        return self.values.shape

    def bounds(self):
        """(south, west, north, east) of the pixel centres."""
        rows, cols = self.shape
        lats = (self.lat0, self.lat0 + (rows - 1) * self.dlat)
        lons = (self.lon0, self.lon0 + (cols - 1) * self.dlon)
        return min(lats), min(lons), max(lats), max(lons)

    def ground_filtered(self, radius_px):
        """Morphological opening (min filter then max filter) with a square
        window of (2*radius+1) pixels. Removes raised features smaller than
        the window (buildings, trees); keeps larger terrain shape."""
        if radius_px <= 0:
            return self
        v = _window_filter(self.values, radius_px, np.min)
        v = _window_filter(v, radius_px, np.max)
        meta = dict(self.meta, ground_filter_radius_px=radius_px)
        return DemGrid(v, self.lat0, self.lon0, self.dlat, self.dlon, meta)

    def sample(self, lat, lon):
        """Bilinear elevation at lat/lon (scalars or numpy arrays)."""
        lat = np.asarray(lat, dtype=np.float64)
        lon = np.asarray(lon, dtype=np.float64)
        r = (lat - self.lat0) / self.dlat
        c = (lon - self.lon0) / self.dlon
        rows, cols = self.shape
        if np.any(r < 0) or np.any(c < 0) or np.any(r > rows - 1) or np.any(c > cols - 1):
            raise ValueError("DEM sample outside the DEM crop. Enlarge the terrain AOI/margin "
                             "and re-run scripts/tools/fetch_dem.py")
        r0 = np.minimum(np.floor(r).astype(int), rows - 2)
        c0 = np.minimum(np.floor(c).astype(int), cols - 2)
        fr, fc = r - r0, c - c0
        v = self.values
        top = v[r0, c0] * (1 - fc) + v[r0, c0 + 1] * fc
        bottom = v[r0 + 1, c0] * (1 - fc) + v[r0 + 1, c0 + 1] * fc
        return top * (1 - fr) + bottom * fr


def _window_filter(values, radius, reducer):
    """Apply reducer (np.min / np.max) over a square window, edge-padded."""
    padded = np.pad(values, radius, mode="edge")
    rows, cols = values.shape
    size = 2 * radius + 1
    stack = [padded[dr:dr + rows, dc:dc + cols] for dr in range(size) for dc in range(size)]
    return reducer(np.stack(stack), axis=0)
