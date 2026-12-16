# 1994 Creative Space: building inventory for the detail pass (2026-10-10)

Area: the clip box of track_1994.json (x 270..450, y 40..230, AA local frame).

Sources:
- Street View: 22 panos, all from May 2024 (the newest at every point). Stored in `data/references/sv_1994/`, with
  contact sheets in `sheets/`.
- OSM footprints from `phase5_test.blend`.

| # | Where (x, y) | Real building (Street View 2024) | Now in the map | Plan |
|---|---|---|---|---|
| 1 | Naripan N, 300..345 | SPBU Pertamina 34-40127 + office | detailed (Braga build) | bevel / texture pass only |
| 2 | Naripan S, 278..344 (w421572123) | Hotel Naripan front, garden, hedges | NARIPAN_FRONT_HOTEL | add real 3D windows and canopy |
| 3 | Naripan x Tamblong NE (366,106) | 4-storey grey abandoned block, rolled shutters, graffiti, balcony ribs | photo facade TAMBLONG_A | rebuild in 3D with ribbed balconies, shutters, graffiti decals |
| 4 | Tamblong E 106..142 | Shophouses B..F (Askrida) | photo facades | rebuild in 3D (shoprow) |
| 5 | Naripan N, 406..420 (w513238306) | Biotest lab: white modern 2-storey, glass band, logo, parking behind a green bar fence | OSM box | build: modern block + Biotest letters + fenced lot (drivable) |
| 6 | Naripan N, 424..444 (w513238307) | Kopi Klepon: old red-tile hip-roof house cafe, black slat fence, garden | OSM box | build: colonial house + slat fence + sign |
| 7 | Naripan N, 444..470 | BARA Nusantara: black A-frame roof restaurant, open front, brick wall | nothing | build A-frame restaurant (drivable forecourt) |
| 8 | Naripan N behind 6 | grey 6-storey car-park / office block | nothing | build massing + parking floors |
| 9 | Naripan S, 376..407 (w513238254) | ACC 3-storey white office, blue tent canopy, parking | OSM box | build: white office + tent + lot (drivable) |
| 10 | Naripan S, 360..378 (w513238255) | IDP IELTS building (white 4-storey) + old house with a 'Trova' sign | OSM box | build: tall white block + old shop |
| 11 | Naripan S, 416..450 (w513238245, w513238244) | kios / warungs under trees, blue tarps | OSM boxes | build warung row (no brand) |
| 12 | Tamblong W south (355..367, 35..60) (w513238253) | Hotel tower glass block + forecourt barrier | OSM box | tower massing + gate |
| 13 | street furniture | Bandung lamps, stone balls, black-white kerbs, red bike lane, cables, billboards | partly | add stone balls, trash carts, billboard frames (generic text only) |

Rules for this pass:
- Bevel and smooth shading on everything in the box (realism() in build_braga_crossing.place).
- CC0 photo-scan textures.
- No political / club banners; generic boards stay text-free.
- Everything follows the slope ([[feedback-ground-follow]]).
- Public lots are drivable. Government lots stay fenced.

## Stage 1 status (2026-10-10)

- Track area extended east to x 630 (clip box [270, 630, 0, 230]); new Street View survey `data/references/sv_1994e/` (13 panos, all 2024-05).
- 1994 Coffee moved to its real lot: origin (568, 63), u_dir (0.983, -0.184) in `cafe_1994.json`.
- Naripan north x 400..625 rebuilt as braga_row.json group `NARIPAN_1994` (11 lots): Biotest, Kopi Klepon, BARA (new style
  `a_frame_resto`), N49, house with green gate, Diet GO, warungs at Jl. Saad, barber corner, timber-lattice block (new style
  `lattice_block`), house east of the cafe, Kalam Hidup.
- OSM boxes w513238306 / w513238307 disabled via `data/buildings/landmarks/naripan_1994_moved.json`.
- Not done yet: grey car-park block behind Kopi Klepon, Indomaret / Citra Griya on the south side (stage 2).

## Stage 1 + 2 correction, stage 3 (2026-10-10, later)

- Sides re-checked on the 0 / 180 deg thumbnails: BARA, Diet GO and the timber-lattice block are on the SOUTH side.
  Lots now live in `scripts/tools/naripan_1994_lots.py` (27 lots, both sides, run it to rewrite group NARIPAN_1994).
- Grey blocks inside 1994 Coffee were AA OSM boxes: 26 boxes listed in `naripan_1994_moved.json`.
- Grime decals off for non-shoprow lots (they hung as translucent sheets on the footprint box).
- Naripan shutters use clean `shutter_grey` (shutter_braga_grey has baked tags).
- New styles: `parking_deck` (car park behind Kopi Klepon), `gate_fence` (Biotest green fence, open gates).
- Biotest widened to x 379..421 (SV x387 shows the same building).
- Stage 3: TAMBLONG_A_CORNER raised to 4 storeys with jalousie louvres, spray murals, green warteg front, boarded doors.
  Tamblong B..F were already modelled in 3D (not photo facades).

## In-game test 2026-10-10 + phases A-E (code only, not built yet)

- A: clip_box widened [150,720,-60,420]; fence bars 3.6 cm; realism() no longer welds / bevels fold-back edges (double-sided
  roofs / gables went see-through); BARA gable tinted; cafe planters r 1.35, trees 11 m; cafe bulbs + roof glass cast no
  shadow (dotted shadows); AA road joint discs 4 mm under the road (were 3 cm: bumps); Tamblong stub flush (+1.2 cm);
  SPBU motorbike queue + posts (braga_geo.scooter); traffic signals at Tamblong / Saad (naripan_front.json signals).
- B cafe: CC0 Concrete031 beige walls, Metal034 steel, dirty roof glass (cafe_roof_glass, both sides), AC units
  (braga_geo.ac_outdoor), gutters + downpipes, stanchions + yellow/black chain, puddles + oil (cafe_1994.json wet_decals).
- C: Naripan Alfamart / Indomaret rebuilt like the Braga ones (logo signs, fascia, pylon, louvres, galon / boxes).
- D: braga_geo.gerobak (spoked wheels, glass case, zinc roof) in the cafe warung, street vendors and every warung_row.
- E: facade_extras (AC + rust runs, PLN meter, rusty window grilles, orange water tank, dish) on Naripan lots; old
  buildings use plaster_stained_white.
