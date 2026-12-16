"""
geotiff_reader.py — Minimal GeoTIFF window reader (numpy only, no GDAL).

Supports what DEM tiles typically use:
    - tiled or striped layout
    - compression: none (1) or Deflate (8 / 32946)
    - predictor: none (1), horizontal (2), floating point (3)
    - sample types: float32/float64, int16/uint16, int32
    - geographic CRS with ModelPixelScale + ModelTiepoint
    - PixelIsArea or PixelIsPoint (GTRasterTypeGeoKey)

Anything else raises a clear error instead of returning wrong data.
"""

import struct
import zlib

import numpy as np

_TYPES = {1: ("B", 1), 2: ("s", 1), 3: ("H", 2), 4: ("I", 4), 8: ("h", 2), 9: ("i", 4),
          11: ("f", 4), 12: ("d", 8), 16: ("Q", 8)}

TAG_WIDTH, TAG_HEIGHT, TAG_BITS, TAG_COMPRESSION = 256, 257, 258, 259
TAG_STRIP_OFFSETS, TAG_ROWS_PER_STRIP, TAG_STRIP_BYTES = 273, 278, 279
TAG_PREDICTOR, TAG_TILE_W, TAG_TILE_H, TAG_TILE_OFFSETS, TAG_TILE_BYTES = 317, 322, 323, 324, 325
TAG_SAMPLE_FORMAT, TAG_PIXEL_SCALE, TAG_TIEPOINT, TAG_GEOKEYS, TAG_NODATA = 339, 33550, 33922, 34735, 42113


class GeoTiff:
    """Lazily reads the first (full resolution) image of a GeoTIFF."""

    def __init__(self, path):
        self.path = path
        with open(path, "rb") as fh:
            head = fh.read(8)
            if head[:2] not in (b"II", b"MM"):
                raise ValueError(f"{path}: not a TIFF file")
            self.bo = "<" if head[:2] == b"II" else ">"
            if struct.unpack(self.bo + "H", head[2:4])[0] != 42:
                raise ValueError(f"{path}: BigTIFF is not supported")
            ifd_offset = struct.unpack(self.bo + "I", head[4:8])[0]
            self.tags = self._read_ifd(fh, ifd_offset)

        t = self.tags
        self.width, self.height = t[TAG_WIDTH][0], t[TAG_HEIGHT][0]
        self.compression = t.get(TAG_COMPRESSION, (1,))[0]
        self.predictor = t.get(TAG_PREDICTOR, (1,))[0]
        bits = t.get(TAG_BITS, (8,))[0]
        fmt = t.get(TAG_SAMPLE_FORMAT, (1,))[0]  # 1 uint, 2 int, 3 float
        self.dtype = np.dtype({(3, 32): "f4", (3, 64): "f8", (2, 16): "i2", (1, 16): "u2",
                               (2, 32): "i4", (1, 8): "u1"}[(fmt, bits)]).newbyteorder(self.bo)
        if self.compression not in (1, 8, 32946):
            raise NotImplementedError(f"TIFF compression {self.compression} not supported")

        if TAG_TILE_W in t:
            self.block_w, self.block_h = t[TAG_TILE_W][0], t[TAG_TILE_H][0]
            self.offsets, self.byte_counts = t[TAG_TILE_OFFSETS], t[TAG_TILE_BYTES]
        else:
            self.block_w = self.width
            self.block_h = t.get(TAG_ROWS_PER_STRIP, (self.height,))[0]
            self.offsets, self.byte_counts = t[TAG_STRIP_OFFSETS], t[TAG_STRIP_BYTES]
        self.blocks_across = -(-self.width // self.block_w)

        # Georeferencing: pixel (col, row) centre -> lon, lat
        scale, tie = t[TAG_PIXEL_SCALE], t[TAG_TIEPOINT]
        self.dlon, self.dlat = scale[0], -scale[1]
        geokeys = t.get(TAG_GEOKEYS, ())
        pixel_is_point = False
        for i in range(4, len(geokeys), 4):
            if geokeys[i] == 1025:  # GTRasterTypeGeoKey
                pixel_is_point = geokeys[i + 3] == 2
        half = 0.0 if pixel_is_point else 0.5
        # tie: raster (I, J) -> model (X, Y)
        self.lon0 = tie[3] + (half - tie[0]) * self.dlon
        self.lat0 = tie[4] + (half - tie[1]) * self.dlat
        self.pixel_is_point = pixel_is_point
        nodata = t.get(TAG_NODATA)
        self.nodata = float(nodata.strip("\0 ")) if isinstance(nodata, str) and nodata.strip("\0 ") else None

    # -- TIFF structure ---------------------------------------------------------
    def _read_ifd(self, fh, offset):
        fh.seek(offset)
        count = struct.unpack(self.bo + "H", fh.read(2))[0]
        tags = {}
        for _ in range(count):
            tag, typ, n, raw_val = struct.unpack(self.bo + "HHI4s", fh.read(12))
            fmt, size = _TYPES.get(typ, ("B", 1))
            if size * n <= 4:
                raw = raw_val[:size * n]
            else:
                here = fh.tell()
                fh.seek(struct.unpack(self.bo + "I", raw_val)[0])
                raw = fh.read(size * n)
                fh.seek(here)
            tags[tag] = raw.decode("latin-1") if typ == 2 else struct.unpack(self.bo + fmt * n, raw)
        return tags

    def _decode_block(self, fh, index):
        fh.seek(self.offsets[index])
        data = fh.read(self.byte_counts[index])
        if self.compression in (8, 32946):
            data = zlib.decompress(data)
        w, h, item = self.block_w, self.block_h, self.dtype.itemsize
        if self.predictor == 3:
            # Floating point predictor: per row, bytes are split into planes
            # (most significant first) and horizontally differenced.
            raw = np.frombuffer(data, dtype=np.uint8)[: w * h * item].reshape(h, w * item)
            raw = np.cumsum(raw, axis=1, dtype=np.uint8)
            planes = raw.reshape(h, item, w).transpose(0, 2, 1)  # (h, w, bytes MSB..LSB)
            little_endian = np.ascontiguousarray(planes[..., ::-1])  # LSB..MSB
            return little_endian.view("<" + self.dtype.str[1:]).reshape(h, w)
        arr = np.frombuffer(data, dtype=self.dtype)[: w * h].reshape(-1, w)
        if self.predictor == 2:
            arr = np.cumsum(arr, axis=1, dtype=arr.dtype)
        return arr

    # -- public -----------------------------------------------------------------
    def read_window(self, row0, row1, col0, col1):
        """Return float64 array for rows [row0, row1) and cols [col0, col1)."""
        row0, col0 = max(0, row0), max(0, col0)
        row1, col1 = min(self.height, row1), min(self.width, col1)
        out = np.empty((row1 - row0, col1 - col0), dtype=np.float64)
        with open(self.path, "rb") as fh:
            for br in range(row0 // self.block_h, (row1 - 1) // self.block_h + 1):
                for bc in range(col0 // self.block_w, (col1 - 1) // self.block_w + 1):
                    block = self._decode_block(fh, br * self.blocks_across + bc)
                    r_a, c_a = br * self.block_h, bc * self.block_w
                    rs, re = max(row0, r_a), min(row1, r_a + block.shape[0])
                    cs, ce = max(col0, c_a), min(col1, c_a + self.block_w)
                    out[rs - row0:re - row0, cs - col0:ce - col0] = block[rs - r_a:re - r_a, cs - c_a:ce - c_a]
        return out

    def pixel_of(self, lat, lon):
        """Fractional (row, col) of a lat/lon (pixel centres are integers)."""
        return (lat - self.lat0) / self.dlat, (lon - self.lon0) / self.dlon
