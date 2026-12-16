# Road Measurement Report: Jl. Braga at JPL 162 (Phase R2C)

Date: 2026-10-03. Frame: project local (origin -6.921, 107.609; X = East, Y = North, metres). The tracks cross Braga at Y ≈ 647 (south track) and Y ≈ 651 (north track).

## Method

1. **OSM geometry** (downloaded 2026-10-03): centerline, lane tags, separate footway lines, junction positions.
2. **Esri World Imagery z19** (native 0.296 m/px, imagery date unknown). It was resampled into the local frame at 0.1 m/px with a 5 m grid, and kerb edges were read off the image (scratchpad `esri/braga_grid.png`). The imagery was used for measurement only. It is not copied into the map.
3. **Google Street View** panos for lane count, markings and kerb types: `1rXeyhWLu9iJRJzXv-oChQ` (2024-05, Y≈636), `T2EWMURL8IY4fT6ymKwocA` (2026, Y≈664), `uVMM6fX2v4URb12VXZUkTw` (2026, Y≈694), `S_53NnNaOCTcCpduVxHzOg` (2024-05, Y≈614).

Limits:
- Tree canopy hides both kerbs over Y 640–700 in the Esri image.
- The Esri-to-OSM offset is unknown. Widths are relative, so the offset does not change them, but absolute X positions can carry it.
- Earlier work found that Google imagery is offset ~3.3 m from OSM at Asia Afrika (see `data/references/measurements.json`).

## Measurements

| MEASUREMENT | VALUE | SOURCE | DATE | CONFIDENCE | NOTES |
|---|---|---|---|---|---|
| Lane count, north of the crossing | 3 general lanes + 1 bike lane (west side) | OSM way 4569035 `lanes=3`, `cycleway=lane`; SV 2026 Y≈694 | 2026 | high | Green bike lane with cycle symbol on the west (right-hand edge when facing south). |
| Lane count, south of the crossing | 3 lanes + bike lane (east side) | OSM way 1211325656 `lanes=3`; SV 2024-05 Y≈614 | 2024-05 | medium | In the 2024 pano the green bike lane is on the east side. Whether the bike lane changes side at the crossing: **REFERENCE_REQUIRED** (the 2024 and 2026 panos differ in date). |
| Direction | One-way southbound | OSM `oneway=yes`; SV traffic flow | 2026 | high | |
| Curb-to-curb, north (Y 680–715) | **≈ 14.5 m** (X ≈ -4.8 to +9.8) | Esri z19 grid | unknown | low | Canopy and planters blur the east kerb. Can include a flared mouth near the Bank Indonesia gate. |
| Curb-to-curb, south (Y 585–625) | **≈ 11.0 m** (X ≈ -7.2 to +3.8) | Esri z19 grid | unknown | low–medium | West kerb is clear. East edge is in building shadow. |
| Curb-to-curb at the crossing | **REFERENCE_REQUIRED** (expected between the two values above) | — | — | — | Hidden under trees. Measure in Google Earth Pro. |
| Lane width | ≈ 3.0–3.5 m (derived: (11.0 − 1.5 bike) / 3 ≈ 3.2 m south) | derived | — | low | Not measured directly. |
| Bike lane width | ≈ 1.5 m | SV visual (cycle symbol fills the lane) | 2024/2026 | low | Not measured. |
| West sidewalk, north | ≈ 5 m incl. planter / stone-sphere row (X -10 to -5) | Esri + OSM footway at X≈-9 | — | low | Includes raised planters and bollard spheres. |
| East sidewalk, north | ≈ 3 m to fence | Esri + OSM footway at X≈+8 | — | low | |
| West sidewalk, south | ≈ 4–6 m (X -13 to -7, Bank Mandiri forecourt) | Esri | — | low | The forecourt merges with the sidewalk. |
| Track spacing (centre to centre) | 3.5 m | OSM node offset 2628273466 / 291544822 | 2026-05 | low | Below typical double-track spacing (≥ 4 m). Likely OSM imprecision. **REFERENCE_REQUIRED.** |
| Crossing surface length along the road | ≈ 8 m (south rail −1.5 m to north rail +1.5 m) | derived from track spacing + SV | — | low | Asphalt flush with the rails (SV 2024-05). No rubber panels visible. |
| Stop line (northern approach) | Y ≈ 657–659 (≈ 6–8 m north of the north rail) | SV 2026 Y≈664, visual distance | 2026 | low | Full-width transverse line plus a short longitudinal line. Measure in Google Earth. |
| Crossing equipment line | Both posts on the NORTH side of the tracks, ~1 m behind each kerb | SV 2024-05 + 2026 | 2026 | high | See R2 report section F. |
| Distance to Jl. Viaduct mouth (west) | ≈ 8–10 m south of the south rail (Y≈639) | OSM way 426568580 | 2026 | high | |
| Distance to the Braga / Lembong split | ≈ 88 m (Y≈559) | OSM node 364365556 | 2026 | high | |
| Distance to Jl. Perintis Kemerdekaan | ≈ 120 m north (Y≈770) | OSM way 4569035 | 2026 | high | |
| Distance to Bank Indonesia gate / zebra | ≈ 30–40 m north (Y 681–690) | OSM gates + crossings | 2026 | high | Two zebra crossings (Y≈681 and Y≈690). |
| Kerb type | Painted black/white kerb (≈ 0.5 m bands) | SV 2024/2026 | 2026 | high | Same pattern as Asia Afrika (`curb_painted` material exists). |
| Road surface | Asphalt, patched, darker band along the wheel tracks, tar-sealed cracks | SV 2024/2026 | 2026 | medium | |

## Discrepancies (not resolved silently)

1. **North 14.5 m vs south 11.0 m.** This can be real (a flare at the BI gate, or parking) or an artefact of the canopy. Decision: use 11.0 m south of the crossing. North of the crossing stays **REFERENCE_REQUIRED** until a Google Earth Pro measurement exists.
2. **Bike lane side.** West side in the 2026 pano (north), east side in the 2024 pano (south). Both can be true, since these are different road sections. Keep both until confirmed.
3. **Track spacing 3.5 m (OSM).** This is less than the expected double-track spacing. Do not model it before measuring.

## Requested measurement (user, Google Earth Pro, same method as Asia Afrika M001)

Measure these with the ruler and write them to `data/references/measurements.json` with the imagery date:

- curb-to-curb at Y≈670 (north of the crossing), at the crossing, and at Y≈620 (south)
- track centre-to-centre spacing
- stop-line distance from the north rail
