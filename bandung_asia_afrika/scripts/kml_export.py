"""
kml_export.py — Write generated footprints to KML for checking against
real imagery in Google Earth Pro (free).

Why KML instead of downloading satellite tiles into Blender: imagery from
Google/Esri/Bing may not be copied into a distributed map. Google Earth Pro
shows the imagery date (useful as reference_date) and has a ruler to measure
road and sidewalk widths. Measurements go into data/roads/road_overrides.json.

Pure Python (no bpy).
"""

from xml.sax.saxutils import escape

STYLES = {
    "centerline": ("ffffffff", 2.0, "00000000"),   # aabbggrr: white line, no fill
    "road": ("ff0000ff", 2.0, "400000ff"),         # red outline, transparent red
    "sidewalk": ("ff00ffff", 1.5, "4000ffff"),     # yellow
    "terrain": ("ffff8800", 2.0, "00000000"),      # blue outline only
    "building": ("ffdddddd", 1.0, "80dddddd"),     # height from data / estimate
    "building_placeholder": ("ffff00ff", 1.0, "60ff00ff"),  # magenta: height is a placeholder
    "landmark": ("ff00aaff", 1.5, "a000aaff"),     # orange
}


class KmlWriter:
    def __init__(self, georef, title):
        self.georef = georef
        self.title = title
        self.folders = {}

    def _coords(self, points_xy, close=False):
        pts = list(points_xy) + ([points_xy[0]] if close else [])
        out = []
        for p in pts:
            lat, lon, _ = self.georef.to_wgs84(p[0], p[1])
            out.append(f"{lon:.8f},{lat:.8f},0")
        return " ".join(out)

    def _add(self, folder, xml):
        self.folders.setdefault(folder, []).append(xml)

    def polygon(self, folder, name, style, outline_xy, description=""):
        self._add(folder, (
            f"<Placemark><name>{escape(name)}</name><description>{escape(description)}</description>"
            f"<styleUrl>#{style}</styleUrl><Polygon><tessellate>1</tessellate><outerBoundaryIs><LinearRing>"
            f"<coordinates>{self._coords(outline_xy, close=True)}</coordinates>"
            f"</LinearRing></outerBoundaryIs></Polygon></Placemark>"))

    def extruded_polygon(self, folder, name, style, outer_xy, height_m, holes_xy=(), description=""):
        """Polygon drawn height_m above the ground and extruded down to it,
        so Google Earth shows a block to compare with its 3D buildings."""
        def ring(points):
            pts = list(points) + [points[0]]
            out = []
            for p in pts:
                lat, lon, _ = self.georef.to_wgs84(p[0], p[1])
                out.append(f"{lon:.8f},{lat:.8f},{height_m:.2f}")
            return " ".join(out)
        inner = "".join(f"<innerBoundaryIs><LinearRing><coordinates>{ring(h)}</coordinates>"
                        f"</LinearRing></innerBoundaryIs>" for h in holes_xy)
        self._add(folder, (
            f"<Placemark><name>{escape(name)}</name><description>{escape(description)}</description>"
            f"<styleUrl>#{style}</styleUrl><Polygon><extrude>1</extrude>"
            f"<altitudeMode>relativeToGround</altitudeMode><outerBoundaryIs><LinearRing>"
            f"<coordinates>{ring(outer_xy)}</coordinates></LinearRing></outerBoundaryIs>{inner}"
            f"</Polygon></Placemark>"))

    def line(self, folder, name, style, points_xy, description=""):
        self._add(folder, (
            f"<Placemark><name>{escape(name)}</name><description>{escape(description)}</description>"
            f"<styleUrl>#{style}</styleUrl><LineString><tessellate>1</tessellate>"
            f"<coordinates>{self._coords(points_xy)}</coordinates></LineString></Placemark>"))

    def point_wgs84(self, folder, name, lat, lon, description=""):
        self._add(folder, (
            f"<Placemark><name>{escape(name)}</name><description>{escape(description)}</description>"
            f"<Point><coordinates>{lon:.8f},{lat:.8f},0</coordinates></Point></Placemark>"))

    def write(self, path):
        styles = "".join(
            f'<Style id="{k}"><LineStyle><color>{c}</color><width>{w}</width></LineStyle>'
            f"<PolyStyle><color>{f}</color></PolyStyle></Style>"
            for k, (c, w, f) in STYLES.items())
        folders = "".join(f"<Folder><name>{escape(n)}</name>{''.join(items)}</Folder>"
                          for n, items in self.folders.items())
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
                     f"<name>{escape(self.title)}</name>{styles}{folders}</Document></kml>\n")


def road_outline(geometry):
    """Outline of a road surface from build_road_geometry() output:
    right edge (column 0) forward, left edge (last column) backward."""
    cols, verts = geometry["columns"], geometry["verts"]
    rows = len(verts) // cols
    right = [verts[r * cols][:2] for r in range(rows)]
    left = [verts[r * cols + cols - 1][:2] for r in range(rows)]
    return right + left[::-1]
