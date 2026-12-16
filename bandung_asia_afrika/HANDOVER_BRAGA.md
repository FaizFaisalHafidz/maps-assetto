# HANDOVER: Bandung AC map (Braga / Viaduct loop)

Status as of **2026-10-06, ~13:30 (WIB)**. This file is for the next Claude session or account. It records what is
done, how the pipeline runs, the user's working rules, and what is still open.

Full history, more detail than this file: `docs/handover_memory/braga-rail-crossing.md` (Braga slice) and
`docs/handover_memory/bandung-ac-map.md` (Asia Afrika map, the parent project). Both are copies of the previous
session's memory files.

---

## 1. What the project is

- The user builds a real-world map of **Bandung for Assetto Corsa** (with Custom Shaders Patch, CSP) using **their
  own Blender Python pipeline**. They do not use Race Track Builder.
- Project root: `D:\PROJECT\KAI\bandung_asia_afrika`
- There are two scenery parts. Both use the same coordinate origin, from `data/project.json`:
  1. **Asia Afrika** (the main map, `scripts/build_map.py` → `output/phase5_test.blend`)
  2. **Braga slice** (`scripts/build_braga_crossing.py` → `output/braga_crossing/bandung_braga_crossing_R4.blend`).
     It covers JPL 162 (the Braga level crossing with an animated KAI train and barriers), Braga north to the tugu
     roundabout, Braga south to the Lembong junction, the SPBU Pertamina Naripan, 1994 Coffee, and since
     2026-10-06 the **Viaduct loop**.
- Coordinates are local Transverse Mercator: X = east, Y = north, Z = up, 1 unit = 1 m. Assetto Corsa
  coordinates = (x, z, -y).
- The road surface on Braga sits at **Z0 ≈ 9.0** (base elevation 709 m minus 700).

## 2. User and how they work (important)

- Speaks **Indonesian**. Replies should be in Indonesian, short. They set "caveman ultra" style: terse, no filler.
- Standard: **as real as possible**. "Bukan tempelan" (no flat photo panels): buildings must be real geometry
  (window openings, reveals, frames, roller shutters, canopies, real curves). Photo quads are allowed **only** for
  signs, billboards and banners, and the crop must be clean (not skewed, nothing blocking it).
- Wants **"lusuh"** (worn): rust, vandalism / graffiti, broken eaves with holes, grime, roadside plants.
- Their quality reference is the paid CSP track **"perum"** by CLAREE (`content/tracks/perum`): a modelled
  Indomaret with products, lighting with shadows, VAO, Rain FX. Its assets are **not ours**; we only use it as a
  benchmark.
- The user sends Street View / Google Earth screenshots as references. Save each new image to
  `data/references/photos/braga/` with a descriptive name (`sv2024_*`, `user_*`). Images pasted in chat are
  available at `C:\Users\FAIZ\AppData\Local\Temp\claude\...\images\<n>.<ext>`.
- **Rule: no FBX export / pack without the user's signal** ("export"). Preview in Blender first.
- Ask before every download from the internet (per file).
- Read photos carefully for **position / orientation**. The user corrected this several times (the Indische front
  faces NORTH toward the junction; the tent sits on the tugu island; the green building is WEST of Indische).
- The user tests in game and saves the KN5 from **ksEditor** themselves (we only produce the FBX).

## 3. Tools and paths

| Item | Path |
|---|---|
| Blender 5.2.2 | `D:\Blender\blender.exe` (Python: `D:\Blender\5.2\python\bin\python.exe`, no system python) |
| AC | `D:\SteamLibrary\steamapps\common\assettocorsa` (tracks in `content\tracks\`) |
| ksEditor | `C:\Program Files (x86)\Steam\steamapps\common\assettocorsa\sdk\editor\ksEditor.exe` |
| Content Manager | `C:\Users\FAIZ\Downloads\content-manager\Content Manager.exe` |
| CSP (user) | 0.2.9-preview1 / SDK 0.2.11 |
| GPU | RTX 2060 6 GB |

### Main commands (run from the project root)
```
# build the Braga slice (about 1.5-2 min); --no-render = skip the old preview renders
D:\Blender\blender.exe -b --python scripts/build_braga_crossing.py -- --no-render

# preview render (day/night) from preset cameras in scripts/tools/preview_scene.py (CAMS dict)
D:\Blender\blender.exe -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/preview_scene.py -- day render noaa tex=512 cams=INDISCHE_CORNER,TENT_CLOSE
#   -> output/preview_renders/<CAM>_<day|night>.png

# procedural textures / photo crops / text signs
D:\Blender\blender.exe -b --factory-startup --python scripts/tools/make_textures.py -- <catalog names>
D:\Blender\blender.exe -b --factory-startup --python scripts/tools/make_photo_textures.py -- <names>   (data/materials/photo_textures.json)
D:\Blender\blender.exe -b --factory-startup --python scripts/tools/make_text_signs.py -- <names>       (data/materials/text_signs.json)

# export the FBX for ksEditor (only after the user's signal) + copy the track folder into AC
D:\Blender\blender.exe --background output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/export_braga_fbx.py

# bake VAO (after the user saves the KN5) - about 40 min at 16 rays for a 4M-vertex KN5
D:\Blender\blender.exe -b --factory-startup --python scripts/tools/bake_vao.py -- output/vao/bandung_braga_crossing.vao-patch <tracks>/bandung_braga_crossing/bandung_braga_crossing.kn5 --rays 16 --dist 6

# pack the Viaduct loop layout (both KN5s must already be saved)
D:\Blender\blender.exe -b output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/pack_1994_track.py -- data/braga_crossing/track_viaduct_loop.json
```

### Technical gotchas
- **EEVEE preview crashes** (MaterialModule::end_sync / nvoglv64) when all textures are full size. That is why
  `preview_scene.py` downscales images in memory (`tex=1024` default, use `tex=512`). Driver crashes still happen
  sometimes; just retry.
- **Long jobs (build + render, bake): run them in the background** (`run_in_background`) or as a separate script.
  Long foreground tool calls tend to drop the session.
- Material slots are named after `data/materials/material_catalog.json`. Photo materials (`generator: "photo"`)
  and the `products` / `graffiti` generators need explicit UVs (`EXPLICIT_UV_GENERATORS` in
  `build_braga_crossing.py`; `place(..., uv="mixed")`).
- Anything Lua animates (train, barriers, crossing lamps) lives in a separate KN5 (`extension/lua/braga_train.kn5`),
  not in the track FBX.
- ksEditor is 32-bit: keep textures at 2048 px or less. Total geometry is now about **1.58M tris** (the KN5 is
  342 MB, 4.1M verts). If ksEditor or the game struggles, cut generic buildings first (BUILDINGS_LOW ≈ 440k tris).

## 4. Important files (Braga)

- `scripts/build_braga_crossing.py`: the whole slice build (sections: ROAD, junctions/legs, RAILWAY, BUILDINGS,
  **BRAGA ROW**, utility tangle, R6 DETAILS, SPBU, NARIPAN FRONT, 1994 COFFEE, **VIADUCT LOOP**,
  **VIADUK SURROUNDINGS**, GROUND, TRAIN …).
- `scripts/braga_row_buildings.py`: modelled Braga buildings. `Fac` (straight facade: skin with openings, window,
  shutter, broken_eave, product, balconette, side_sign …) + `PathFac` (curved facade). Styles: yellow_derelict, ccb,
  venetian, momoyo, circlek (with interior), heritage, indische2 (curve + 3D letters + MLD), green_shop, brick_bar,
  low_white.
- `scripts/braga_props.py`: tugu_clock (Lembong clock tugu with lions), police_shelter (SHELTER PATROLI tent),
  screen_box (MLD billboard).
- `scripts/texture_generator.py`: added roller_shutter, rubble_stone (batu kali), graffiti, products, floor_tiles,
  corrugated.
- Data: `data/braga_crossing/blockout_params.json` (params, junctions/legs, SKIP list),
  `braga_row.json` (buildings), `viaduct_loop.json` (valley, river, bridge, tyre stall),
  `details.json` (signs / boards / towers), `track_viaduct_loop.json` (loop layout: pits, cuts),
  `ac_track_braga.json` (exporter: physics, lights, shadows, VAO, glass).
- Exporter: `scripts/tools/export_braga_fbx.py`. Packer: `scripts/tools/pack_1994_track.py` (generic, takes a
  layout json). VAO: `scripts/tools/bake_vao.py`.

## 5. State as of 2026-10-06

### Done (built, exported, packed)
1. **Viaduct loop**: tugu roundabout → Braga south → JPL 162 → Jl. Viaduct (west) → Perintis Kemerdekaan north
   (under the Viaduk) → Perintis east → roundabout.
   - Cikapundung valley (roads drop 6.2 m west of x −70), river with batu kali walls + yellow railings, tyre stall
     under the bridge, plants (LOD1).
   - The Viaduk was rebuilt "Dutch style": white deck with a deep fascia, chamfered square columns, batu kali
     abutments, HAVANA graffiti + tags.
2. **Modelled Braga buildings**: derelict yellow building (eave with holes), CCB, Venetian Gryphon, Momoyo, Circle K
   (terrace with red tables + clear glass + product interior), Heritage arcade, Indische Cafe (round NE corner, 3D
   Georgia "INDISCHE CAFE" letters, flush A Mild MLD billboard on the north front), green shophouse + brick bar
   west of Indische.
3. **Lembong clock tugu** (lions, clock, stained glass, dome on 8 columns, scroll wing walls) + **Shelter Patroli**
   (concave roof, Polda Jabar logo, valance text, PVC curtains, GUDANG JAM board, orange water barrier). Final
   position: tugu island, NW side, (2.9, 536.6).
4. New textures: realistic roller shutters (rust, tags, stickers), batu kali, graffiti decals, product atlas,
   ceramic floor, corrugated zinc.
5. Lighting / CSP: Material_Glass (MAT_glass_clear, so interiors show), LIGHT_POLLUTION, [VAO], distant emissive
   glow, SHADOWS=1 on 28 lights near the hero spots, Circle K interior lights.
6. **Export done**: the user saved `bandung_braga_crossing.kn5` (2026-10-06 12:44).
7. **VAO baked**: `output/vao/bandung_braga_crossing.vao-patch` (legacy `Patch.data` format, decoded from
   perum.vao-patch), copied into the braga and viaduct track folders.
8. **New track `content/tracks/bandung_braga_viaduct`** ("Braga Viaduct Loop"): AA + Braga KN5s + extras KN5
   (8 pits on Jl. Viaduct, 71 water barriers, 37 cones, invisible walls at 5 cuts), minimap, preview, 366 lights.

### Not yet / to check (next steps)
- **Waiting for the user's in-game test** of `bandung_braga_viaduct`: are the pits / barriers in the right places,
  does the VAO work (the float3 in the format is a guess: vertex 0 + random ±d), FPS.
- Indische night: the shop glass is too bright (window_lit_warm / shop_glass_lit).
- The zinc building SE of the tugu (OSM w1409926119/120) is still a generic box with a zinc wall; w1409926119 is
  skipped ("footprint on the junction roads").
- Tugu lions are still the old rough model.
- Viaduct area: Kantor Pusat KAI, PP Persis / Masjid Persis Viaduct, Hotel Kedaton and the Taman Balai Kota edge
  are still generic or OSM boxes. Ask the user for Street View photos.
- Wing Lok (photo `sv2024_wing_lok.webp`) is not modelled yet.
- The minimap can lose roads under canopies (the ray hits a canopy first).
- Tri budget: if heavy, simplify BUILDINGS_LOW.

## 6. User's in-game test history (lessons learned)
- The train and barriers were confirmed working in game on 2026-10-03 (the separate train KN5 loaded by Lua).
- Earlier versions: ksEditor drops FBX empties that have children (fixed with Lua nodes + a separate KN5);
  setMaterialProperty on static meshes does nothing (lamps live in the train KN5); looped AudioEvents stay silent
  (the bell is re-fired as a one-shot).
- Night emissives above ~0.2 burn out to white under auto exposure, so keep them small and light with CSP lights.
