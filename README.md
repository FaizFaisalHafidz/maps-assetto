# maps-assetto

Real-world maps of Bandung for Assetto Corsa + Custom Shaders Patch, built with Blender Python scripts
(Blender 5.2 LTS; no Race Track Builder).

| Folder | Map |
|---|---|
| `bandung_asia_afrika/` | Jl. Asia Afrika + the Braga slice (JPL 162 crossing with the KAI train, SPBU Naripan, 1994 Coffee, Viaduct loop). Start with `HANDOVER_BRAGA.md` and `PROMPT_LANJUTAN.md`. |
| `bandung_gedung_sate/` | Jl. Diponegoro, Gedung Sate to Pusdai |
| `kopo_area/` | GT Kopo to RS Maranatha (research stage, `R1_research.md`) |

## Not in the repo (regenerate or re-download)

- `*/output/`: blends, FBX, KN5, renders, packed track folders. Rebuild with the build scripts (see `HANDOVER_BRAGA.md`).
  The final KN5 still has to be saved from ksEditor on Windows.
- `*/assets/cc0/*.zip`: ambientCG CC0 2K PNG sets. Download them from https://ambientcg.com into `assets/cc0/`
  (`<Asset>_2K-PNG.zip`):
  Asphalt026C Bricks051 Bricks076C Bricks097 Carpet015 Concrete031 Concrete032 Concrete034 Concrete036 Concrete044C
  CorrugatedSteel007B Foliage001 Grass004 Ground037 Marble016 Metal009 Metal032 Metal034 PaintedPlaster006
  PaintedPlaster016 PaintedPlaster017 PavingStones070 PavingStones092 Plaster001 Plaster003 Plaster007 Rock030 Rock035
  RoofingTiles013A Rust004 Tiles010 Tiles074 Tiles101 Wood049 WoodSiding008.
  The textures already imported from them are in `assets/textures/` (committed), so you only need the zips to
  re-run `scripts/tools/import_cc0.py`.
- `bandung_asia_afrika/data/trainz_trasoft/`: third-party Trainz content, not ours.
- `kopo_area/data/osm/kopo.osm` (100 MB): committed gzipped as `kopo.osm.gz`. Unpack it before running the
  scripts: `gunzip -k kopo_area/data/osm/kopo.osm.gz`.

## Notes

- `data/references/photos/` contains the user's own Street View / Google Earth screenshots, used as private modelling
  references. Keep this repository **private**.
- Windows paths in the scripts and docs (`D:\Blender\blender.exe`, the AC folder) need adjusting on macOS. AC,
  ksEditor and Content Manager are Windows-only, so export / pack / in-game testing stays on Windows.
