# bandung_asia_afrika

Real-world recreation of Jalan Asia Afrika, Bandung, for Assetto Corsa.
Blender 5.2 + Python procedural pipeline (no Race Track Builder).

## Status

| Phase | Scope | Status |
|---|---|---|
| 1 | Coordinate system + road generator (OSM) | done |
| 2 | DEM elevation, terrain, curbs, sidewalks, junction gaps, KML check | done (values REQUIRES_REFERENCE) |
| 3 | Building footprints, basic buildings, landmarks, detail tiers | done (heights mostly PLACEHOLDER) |
| 4 | Street lamps, signals, bus stops, furniture, zebra crossings, signage system | done (models GENERIC, signage awaits references) |
| 5 | Procedural PBR textures + shared materials, Asia Afrika decorative lamp (LOD0-2), LOD distances, performance report | done (textures procedural; facades and most assets still need references) |
| 6 | Assetto Corsa export | – |
| 7 | AI line, cameras, CSP | – |

Open questions: `data/references/open_items.md`.

## Build the map

Open `scripts/build_map.py` in Blender's Text Editor and press Run Script, or:

```
D:\Blender\blender.exe --python scripts/build_map.py
```

Outputs: `output/build_report.txt`, `output/check_in_google_earth.kml`.

Tests (no GUI):

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tests/test_pipeline.py
```

## Coordinate convention

- Input: WGS84 lat/lon (GeoJSON order `[lon, lat, ele]`)
- Projection: local Transverse Mercator centred on the `data/project.json` origin, k0 = 1
- Blender: **X = East, Y = North, Z = elevation − 700 m**, 1 unit = 1 m
- The origin is fixed for the whole project. Never change it after manual work exists.

## Data rules

Missing information is never invented. It is stored on the object as
`UNKNOWN` / `REQUIRES_REFERENCE` / `ESTIMATED ...` (Object Properties → Custom Properties).

## Data sources

### Roads: OpenStreetMap

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tools/fetch_osm.py -- data/osm/asia_afrika_prototype.json
```

- Downloads the roads to build plus every highway connected to them (junctions).
- Raw downloads archived in `data/references/osm/` (UTC timestamp in the file name).
- OSM data © OpenStreetMap contributors, ODbL 1.0. Credit it if the map is released.

### Buildings: OpenStreetMap

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tools/fetch_osm_buildings.py -- data/osm/asia_afrika_buildings.json
```

- Footprints are real (OSM). Heights: OSM has almost none here, so most are PLACEHOLDER
  (purple in Blender, magenta in the KML). Measured values go into
  `data/buildings/building_overrides.json`.
- Footprints overlapping a carriageway are not built (no walls across roads) until an
  override gives `min_height_m` (bridges) or `allow_road_overlap`.

### Props: OpenStreetMap points

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tools/fetch_osm_props.py -- data/osm/asia_afrika_props.json
```

- Positions from OSM; models are GENERIC (`data/props/prop_catalog.json`), one shared mesh per type.
- Nothing is placed on a carriageway or in a side-road mouth (reported instead). Traffic signals /
  bus stops mapped on the road are snapped to the left kerb of travel (Indonesia drives on the left)
  and flagged DERIVED.
- The fetch tools warn when an Overpass mirror returns an old OSM snapshot.

### Signage: references only

`data/signage/signage.json`, one entry per real sign with `reference_source`. Entries without a
reference are rejected. Optional photo textures in `assets/signage/` map onto the sign face (UV 0..1).

### Materials and assets (Phase 5)

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tools/make_textures.py
```

- `data/materials/material_catalog.json` -> tileable procedural PBR sets in `assets/textures/`
  (albedo / normal (OpenGL) / roughness). Not photo-based: replace with own photos later.
- `build_map.py` setting `MATERIAL_MODE = "pbr"` (textures) or `"debug"` (data-quality colours).
- Decorative Asia Afrika lamp: `scripts/asset_lamp_asia_afrika.py` + `data/props/lamp_asia_afrika.json`
  (reconstructed from Street View 2024-05, sizes estimated, finial = proxy). LOD1/LOD2 copies live in the
  hidden `STREET_LIGHTS_FAR_LODS` collection.
- `data/lod_config.json`: visibility distances; the build report lists triangles and draw calls.
- Landmarks with a detailed spec: `data/buildings/landmarks/*.json` + `scripts/facade_generator.py`
  (massing parts cut from the OSM footprint, facade grammar per wall edge, canopy, lettering, flag poles).
  First one: Gedung Merdeka + Museum KAA, reconstructed from Street View.

### Elevation: Copernicus DEM GLO-30

```
D:\Blender\blender.exe --background --factory-startup --python scripts/tools/fetch_dem.py
```

- Tiles cached in `data/references/dem/`, crop written to `data/terrain/`.
- It is a DSM (roofs/trees included): filtered with a morphological opening, confidence low.
- © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under
  COPERNICUS by the European Union and ESA.

### Measurements: Google Earth Pro

Open `output/check_in_google_earth.kml` in Google Earth Pro. Compare the red road
and yellow sidewalk polygons with the imagery, measure real widths with the ruler, and
write them (with imagery date as `reference_date`) into `data/roads/road_overrides.json`.
Imagery is used as a reference only. It is never copied into the map.
