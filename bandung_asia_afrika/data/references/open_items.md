# Open items (REQUIRES_REFERENCE)

Values currently estimated or unknown. Resolve with a source + date, then
record the value in `data/roads/road_overrides.json` (or the relevant data file).

| Item | Current value | How to resolve |
|---|---|---|
| Jl. Asia Afrika carriageway width | **10.05 m measured** at s ≈ 645 (M001, imagery 2026-07-09), applied to the full length | more measurements along the road (east end, Alun-alun) |
| Jl. Asia Afrika centerline offset | **+1.55 m (south), constant**, derived from WRI lamp pairs + measured width (OSM frame) | Google imagery is ~3.3 m south of the OSM frame here → use Google only for widths. More width measurements will confirm/refine the offset per segment |
| w185228018 (north, east of Braga) | **resolved by user decision 2026-10-02**: footprint pushed back 2.77 m (`align_to_sidewalk`), north sidewalk 4.36 m at s 625–668 (M002) | original OSM outline kept in DEBUG_BUILDINGS_original_osm_position; south-side measurements (12.87 m, 15.73 m screenshots) not yet interpreted |
| Sidewalk widths (still 3 m default) | 12 footprints reach 0.3–1.8 m into it: east end south (s 0–180), w185228018 north of road east of Braga (s ≈ 651, 1.4 m), west end south near Alun-alun (s 1205–1294, up to 1.8 m) | measure curb → facade at those places (Google widths are fine); check for arcades / canopies |
| CIMB Niaga | Street View 2024-05 shows a CIMB Niaga front on the NORTH side near s ≈ 630–650; OSM w166968565 "CIMB Niaga" is on the SOUTH side at s ≈ 686 | two branches, or a mis-tagged footprint |
| Road elevation level | model ~702.8 m at s ≈ 645; Google Earth estimate 700.5 m there | more elevation reference points; possible DSM bias ~2 m |
| Sidewalk width north (R) / south (L) | 3.0 m default | Google Earth Pro ruler / street-level photos |
| Curb height / width | 0.15 m / 0.15 m default | street-level photos (count against known objects) |
| Road elevation profile | Copernicus GLO-30 DSM, filtered + smoothed (low confidence) | DEMNAS (BIG) or survey; dip near s ≈ 900 m may be the Cikapundung valley in the DSM |
| Tertiary link OSM way 1361597385 | sidewalks off, 6 m estimate | check layout on imagery / on site |
| Side road widths at junctions | lanes × 3.0 m or 6.0 m default | Google Earth Pro ruler |
| "Koridor BRT Cekungan Bandung" (OSM: construction / proposed) | not modelled | verify current state on site / news; may change lanes and medians |
| Building heights (1913 of 1930) | PLACEHOLDER 7 m (2 levels × 3.5 m) | count floors on street-level photos / Google Earth 3D; start with HIGH tier and landmarks |
| Level height | 3.5 m estimate | colonial buildings (Gedung Merdeka etc.) likely taller per floor; measure |
| OSM way 185228018, Hotel Golden Flower (way 372063342) | NOT built (footprint 3–4 m into the 12 m carriageway) | check imagery: canopy? narrower road? misaligned footprint? |
| 17 footprints reaching 0.5–2.5 m into the 3 m default sidewalk | built, flagged `road_conflict` | real sidewalk width / arcades; see build report |
| **Lamp evidence for road width / centerline** | 22 OSM lamps (source `POI_WRI_Survey_2023`) fall inside the 12 m carriageway and are NOT built | between s ≈ 440–645 m lamps stand in pairs at about −3.5…−4.2 m (north) and +6.6…+9.5 m (south) of the OSM centerline → road probably ~10–11 m wide and centred ~1.7 m south of the OSM line. Check in Google Earth (KML folder "Props skipped"), then set width / adjust |
| Asia Afrika decorative lamp | reconstructed (double crook arm, scrollwork, globes, rings); sizes ESTIMATED from Street View; finial PROXY | close-up photos (base, rings, arm joint, scroll pattern, finial), a height measurement |
| Generic lamps (80, side streets) | GENERIC 7 m pole with arm | photos of those streets |
| Gedung Merdeka + Museum KAA | **reconstructed** from Street View (data/buildings/landmarks/gedung_merdeka.json): entrance block 13.5 m with canopy, gold lettering and torches, tall block 15.5 m, door wing, KAA ground floor 5 m + curved hall 11.8 m, 19 flag poles. Heights ESTIMATED (+-15 %) | a measured height (e.g. Google Earth 3D / elevation tool), north and west facades, roof shapes, the raised plaza, fence and steps, flag count |
| Other building facades | plain plaster (procedural variants), flat roofs | photos per building (HIGH tier first): windows, colours, roof shapes. Same spec format as gedung_merdeka.json |
| Stone spheres (408) and bowl planters (92) | modelled from user photos; PATTERN placement (every 6 m / 24 m along both curbs) | real positions (Google Earth top view shows them as dots) |
| Benches | 5 from OSM + 61 PATTERN benches (every 30 m, 2 m from the curb, facing the road); bjb model with cast-iron ends | real positions (photos 18/22 show groups near Gedung Merdeka) |
| Planter plants | procedural stem/branch/leaf shrubs from photo 28 (green + burgundy), 3 variants; LOD0 ~12k tris | planting differs per pot in reality; species UNKNOWN |
| Lane markings + cycle lane | 3 lanes + south cycle lane from photos 25-27; offsets, dash 3 m / gap 5 m and green box spacing ESTIMATED | Google Earth: measure lane line offsets and green box positions |
| JPO Asia Afrika | **reconstructed** from user photos (2026-10-02) + Street View pano Yp2kxwNa0vC8bwi1Lo4SAA: ashlar pylons with stone-framed arched doorways, white upper pylons with arched windows + crenels, deck 5.0-6.3 m, walkway room (windows under lunettes, fretwork railing) to 9.3 m, red hip roof with a long ridge, two white maung (tiger) statues on the ridge ends, 8 lanterns on stone posts, inscriptions on the pylon inner faces (long quote: first line only), weeds, weathering decals | **span length** (north pylon may stand further north than the OSM footprint); maung close-up for the sculpt; the rest of the north inscription if wanted |
| Masjid Agung Bandung twin minarets | NOT modelled (outside the corridor, but ~80 m tall and visible over the JPO from Jl. Asia Afrika - user note 2026-10-02) | position + height; could be a distant low-poly landmark |
| Weathering | alpha-blended grime decals (grime_decals atlas: rising damp, run-off streaks, soot, blotches) on all landmark specs (`weathering` block per spec); aged plaster / roof textures per building | same treatment for the ~1900 placeholder buildings (needs their facade data first); AC export must keep the decal material alpha-blended without shadows |
| Warenhuis De Vries | **reconstructed** (warenhuis_de_vries.json), re-measured from frontal pano GopaTtuRUHKs3kpR46wvDQ: eave 7.4 m (first guess 11.6 m was wrong), 16 measured bays, frieze texts LANDBOUWBENOODIGDHEDEN / IMPORT / COMMISSIONAIRS VENDUHOUDERS / WARENHUIS DE VRIES / KUNST BOEK PAPIERHANDEL, arched centre window, round-window clusters, centre attic, dormers, corner turret, rafters, fleur-de-lis rods. Positions +-0.7 m | Jl. Homan side bays, rear roof, eave brackets, the plaque text above the west round-window cluster |
| Savoy Homann | **reconstructed** (savoy_homann.json): ground + 3 floors with 1.6 m balcony bands to 15 m, plain west block with 5 round windows, square tower 34 m | curved west corner + east wing curve (OSM edges are straight), ground-floor arcade, window grilles; a measured tower height |
| Sign poles ('Sepanjang Jalan Asia Afrika', no-parking on arms, tiger finial) | not built (positions unknown) | positions + a photo per pole -> data/signage/signage.json |
| Sidewalk paving variants | dark pavers everywhere; photos show light granite with maroon bands + yellow tactile strip in places | where each paving type starts / ends (s ranges) |
| Flag poles (conference flags) | not built | position / count near Gedung Merdeka |
| Asphalt repairs / patches | none (not in the repeating texture on purpose) | positions from photos -> decals |
| Draw calls | ~4,270 before merging (buildings 1,921 objects) | Phase 6 export merges static meshes per area and material |
| Traffic signals | 3 snapped to left kerb (DERIVED), 5 on side roads pending | photos: pole type (straight / cantilever), heads, exact position |
| Zebra crossings | 2 built (crossing=traffic_signals); 12 OSM crossings without markings (uncontrolled / untagged) | Street View 2024-05 shows NO stripes at s ≈ 632 m; check each crossing, then set per-node decisions |
| Curb paint, stone spheres, planters, ornamental lamps, signs | seen in Street View 2024-05 (`data/references/street_level/references.json`) | positions / sizes still needed; use for Phase 5 materials and assets |
| Signage | none (OSM has no traffic_sign data here) | street-level photos → `data/signage/signage.json` |
| Masjid Raya Bandung | **reconstructed** (masjid_raya_bandung.json): 86 m octagonal minarets (OSM building:part), tan arcade + gate with name lettering, two gold domes, white patterned main dome; sizes except the minarets ESTIMATED from an Alun-alun photosphere | dome sizes / positions (aerial view), rear and side facades, roof terrace details |
| Gedung PLN, BRI tower, Gedung Merdeka west wing | **reconstructed** from Street View pano BVf8hw2NpvNW1rVoLiKqLA (= user photo; this pano's heading is ~10 deg off): PLN 4 storeys + grey hip roof, corner block with PLN sign, fountain; BRI ~72 m curtain-wall tower on a podium; west wing w166968557 with a second flag-pole row | BRI tower footprint (tower is narrower than the OSM outline), PLN rear wings, fountain position |
| Trees | 892 placed from crowns detected in Esri World Imagery z19 (data/vegetation/trees_detected.geojson, positions +-2 m) + 9 cypress in the Savoy forecourt; generic presets (round / spreading / tall slender / cypress), species UNKNOWN; detections > 90 m from the roads dropped | species per street, trees overhanging the carriageway (6 dropped), imagery date UNKNOWN (trees may have been cut / planted since) |
