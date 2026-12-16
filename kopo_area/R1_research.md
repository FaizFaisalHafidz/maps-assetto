# Kopo Area - R1 research (2026-10-16)

Source: OpenStreetMap (OSM API tiles, Overpass was down), `data/osm/kopo.osm`, survey `data/osm/survey_main.json`.
Local frame: origin = Gerbang Tol Kopo (-6.9556, 107.5800), x = east, y = north, metres.

## Route (proposal)
| Leg | OSM road | From -> to (local m) | Length | OSM lanes |
|---|---|---|---|---|
| 1 | Jalan Akses Tol Kopo (motorway_link) | GT Kopo (0,0) -> Kopo Sayati jct (230,-150) | ~0.3 km | 2-4, oneway pairs |
| 2 | Jalan Kopo Sayati (primary, ref 106) | (230,-150) -> TKI 1 jct (-460,-1230) | ~1.3 km | 2 per direction (dual) |
| 3 | Jalan Taman Kopo Indah 1 (secondary) | (-460,-1230) -> (-1800,-950) | ~1.4 km | 2 |
| 4 | Jalan Taman Kopo Indah 2 (secondary) | (-1800,-950) -> Bunderan TKI 2 (-2262,-700) | ~0.5 km | 2, dual |
| 5 | Jalan Taman Kopo Indah 3 (secondary) | Bunderan (-2290,-700) -> RS Maranatha (-3370,-1600) | ~1.8 km | 2, dual |
Total ~5.3 km. "TKI 5" is not named in OSM.

## Landmarks on / near the route
- Gerbang Tol Kopo (toll booths) (0,0). Simpang Susun Kopo ramps (-620,-200).
- Miko Mall (65,-449), Laboratorium Prodia Kopo (255,-850).
- Tol Padaleunyi bridge over Kopo Sayati, around (-40,-530). Whoosh (KCJB) viaduct runs beside the toll (x 636..1926, y ~ -720), close to the toll crossing.
- Klinik Kasih Jaya (-710,-1206) at the TKI 1 corner. Bunderan Taman Kopo Indah 2 (-2262,-700).
- RS Maranatha (-3368,-1601) at TKI 3. Santosa Hospital Kopo is the other way (738,247, toward Leuwipanjang).

## Closed with water barriers (user)
- Jl. KH Wahid Hasyim north of the Kopo Sayati / Cibolerang junction (491,229), toward Leuwipanjang / Soekarno-Hatta.
- Jl. Cibolerang at (100..491, 229..317).
- Side streets along the route (Sukamenak (-697,-1763), etc.): proposed closed too.

## Buildings, stage 1
GT Kopo -> Miko Mall / Tol + Whoosh bridges: Kopo Sayati y 0..-750 (about 800 m, both sides).

## Road widths
OSM has lanes only (no width). Real carriageway widths will be measured on satellite imagery (Esri) at every
50 m along the route and stored per segment, then checked against Street View.
