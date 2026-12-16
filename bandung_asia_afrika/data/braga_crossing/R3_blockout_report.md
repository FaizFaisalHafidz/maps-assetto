# Phase R3: Blockout / Geometry, `bandung_braga_crossing`

Tanggal: 2026-10-03. Status: **R3 selesai, menunggu approval untuk R4 (Detail Geometry + Cinematic Proportion Check).**

Yang tidak dibuat di R3: tekstur, detail model, animasi, Lua, KN5, FBX, jadwal, dan logika palang.

## File

| File | Isi |
|---|---|
| `scripts/build_braga_crossing.py` | Build blockout (satu script, parameter-driven, reuse modul project) |
| `data/braga_crossing/blockout_params.json` | **Semua** dimensi tidak pasti (value / status / source) |
| `data/references/osm/braga_crossing_20261003.osm` | Snapshot OSM (bbox 107.6055–107.6125, -6.9160…-6.9140) |
| `output/braga_crossing/bandung_braga_crossing_R3.blend` | Scene blockout |
| `output/braga_crossing/r3_validation.json` | Hasil validasi otomatis + statistik + daftar provisional |
| `output/braga_crossing/previews/*.png` | Render Workbench dari tiap kamera + `PLAN_TOP.png` |

Rebuild (±10 detik termasuk render):

```
D:\Blender\blender.exe --background --factory-startup --python scripts/build_braga_crossing.py
```

Ubah angka di `blockout_params.json`, lalu jalankan ulang. Tidak ada mesh yang diedit manual.

## Origin / koordinat

| Item | Nilai |
|---|---|
| PROJECT_ORIGIN | lat -6.921, lon 107.609, ele 700 m (dibaca dari `data/project.json`, identik dengan Asia Afrika) |
| COORDINATE_SYSTEM | Transverse Mercator lokal di origin, k0 = 1 (`coordinate.GeoReference`). X = Timur, Y = Utara, Z = elevasi − 700 m |
| SCALE | 1 unit = 1 m |
| REFERENCE_POINT | OSM node 2628273466 (JPL 162 × track utara) = lokal **(0.011, 650.692)** |
| BASE_ELEVATION | 709 m, jadi permukaan jalan Z = **9.0**. PROVISIONAL: dari window DSM Copernicus (sel 706–715 m, ambil batas bawah). Slice dibuat **datar** di R3 |

Catatan: R3 memakai proyeksi TM project (`GeoReference`). Koordinat R1/R2 dihitung dengan pendekatan equirectangular, selisihnya < 0,2 m. Reference point tetap konsisten.

## Collection (sesuai brief + `GROUND`)

```
BANDUNG_BRAGA_CROSSING
├── ROAD (5)             ROAD_BRAGA_NORTH, ROAD_BRAGA_SOUTH, ROAD_VIADUCT_MOUTH, ROAD_MARKINGS, ROAD_BIKE_LANE
├── SIDEWALK (2)         SIDEWALK_NORTH, SIDEWALK_SOUTH (permukaan + kerb + sisi luar)
├── BUILDINGS_HIGH (2)   BUILDING_119880915_BANK_MANDIRI, BUILDING_513325730 (gedung kuning SE)
├── BUILDINGS_MEDIUM (12), BUILDINGS_LOW (12)
├── LANDMARKS (1)        BUILDING_32388795_BANK_INDONESIA
├── STREET_FURNITURE (69) STREET_LAMP_BRAGA_xx (reuse build_lamp_braga, LOD1), STONE_SPHERE_xxx (reuse stone_sphere, LOD1), PLANTER_RAISED_xx
├── SIGNS (2)            SIGN_STOP_WEST, SIGN_WARNING_BOARD_WEST
├── VEGETATION (6)       TREE_01…06 (batang + kanopi placeholder)
├── UTILITY (4)          UTILITY_POLE_01…04
├── RAILWAY
│   ├── TRACK (8)        RAIL_TRACK_01 / RAIL_TRACK_02 (empty) + _RAILS, _SLEEPERS, _BALLAST
│   ├── CROSSING (3)     CROSSING_SURFACE_JPL162, CROSSING_GUARD_HOUSE, CROSSING_BOX_JPL162_SE
│   ├── SIGNALS (10)     CROSSING_POLE_WEST/EAST + CROSSBUCK, WARNING_LIGHT_*_L/R, SPEAKER (child pole)
│   └── BARRIERS (4)     CROSSING_MECHANISM_WEST/EAST, CROSSING_BARRIER_WEST/EAST
├── TRAIN (1)            TRAIN_ROOT
│   ├── LOCOMOTIVE (1)   TRAIN_CC206
│   ├── POWER_CAR (1)    TRAIN_POWER_CAR
│   ├── PANORAMIC (1)    TRAIN_PANORAMIC
│   ├── EXECUTIVE_CARS (8) TRAIN_EXECUTIVE_01…08 (satu mesh shared, instanced)
│   └── LOD (0)          kosong, diisi di R4+
├── CINEMATIC_CAMERAS (6) CAMERA_01…06
├── COLLISION (3)        COLLISION_ROAD, COLLISION_SIDEWALK, COLLISION_RAILWAY (hidden)
└── GROUND (1)           GROUND_BLOCKOUT
```

Total: 162 object, ±52k segitiga. Sebagian besar dari lampu Braga dan bola batu (reuse asset). Kereta blockout ±600 tris. 32 material placeholder (`*_PLACEHOLDER`, warna saja).

## Apa yang dibangun

**Jalan**
- Centreline OSM Braga, Y 552–778.
- Lebar dari `ROAD_WIDTH_SOUTH` 11,0 / `ROAD_WIDTH_NORTH` 14,5. Transisi linear Y 640–665 (PROVISIONAL).
- Ujung jalan dipotong sejajar rel (sudut 83°) dan bertemu plat crossing.
- Mulut Jl. Viaduct (Y 639) sebagai blok sederhana.

**Marka** (hanya yang terlihat di Street View):
- Stop line di Y = **657,75** (7,0 m utara as track 01).
- 2 garis lajur. Garis solid 15 m sebelum stop line, putus-putus 3/5 m di tempat lain.
- Garis + isian hijau jalur sepeda: barat di utara crossing, timur di selatan crossing.
- Garis tepi di sisi tanpa jalur sepeda.
- Tidak ada marka "KA"/X di aspal, karena tidak terlihat di referensi.

**Trotoar**
- Kerb 0,15 m.
- Lebar barat 5 m / timur 3 m (PROVISIONAL).
- Celah di mulut Viaduct.
- Ramp tidak dibuat (tidak terlihat jelas di referensi).

**Rel**
- `RAIL_TRACK_01` = rantai OSM track utara (1149566327 → 321027466 → 321027467), dipotong X -350…+350.
- `RAIL_TRACK_02` = offset `TRACK_CENTER_DISTANCE` (3,5 m) ke selatan. Parametrik, bukan way OSM kedua.
- Gauge 1,067. Rel R54 (asumsi). Bantalan 0,6 m hanya di X -60…+60, tidak di bawah plat.
- Ballast trapesium.
- `CROSSING_SURFACE_JPL162`: plat aspal selebar jalan + trotoar, tepi sejajar rel, margin 1,5 m di luar rel terluar. Kepala rel 5 mm di atas plat.

**Perangkat crossing (sisi utara, satu per kerb, sesuai koreksi R2)**
- Tiang kuning dengan band hitam, plinth bata, 9 bollard.
- Crossbuck **X ganda**, 2 lampu merah ber-hood menghadap utara, speaker (tanpa bell).
- Kotak mekanisme dan palang merah-putih (band 0,5 m).
- Posisi: 3,0 m utara as track 01, 1,0 m di belakang kerb.

**Palang (pivot)**
- `CROSSING_BARRIER_WEST/EAST`: origin = engsel mekanis (tinggi 1,1 m).
- Rest pose = **NAIK** (IDLE). Lengan di local +Z, local +X mengarah ke tengah jalan.
- Menurunkan = rotasi local Y +90° (dipakai di R4). Transform tidak di-apply, jadi pivot utuh.

**Rambu**
- `SIGN_STOP_WEST`: hanya barat, oktagon 0,75 m.
- `SIGN_WARNING_BOARD_WEST`: papan kuning 2,4 × 1,3 m di 2 tiang. Teks disimpan sebagai property, tanpa tipografi.

**Rumah jaga**
- `CROSSING_GUARD_HOUSE`: footprint OSM 1511658239, dinding 2,6 m, atap 2 tingkat gaya pagoda (siluet).
- `CROSSING_BOX_JPL162_SE`: kotak saja (bentuk REFERENCE_REQUIRED).

**Bangunan**
- 27 footprint OSM (centroid di X -80…80, Y 550…780), prism atap datar.
- Tinggi = OSM `building:levels` × 3,5 m. Override: gedung kuning 3 lantai. Default 2 lantai. Semua **HEIGHT_PROVISIONAL**.

**Vegetasi**: 6 pohon (posisi kanopi dari Esri z19 + SV, PROVISIONAL).

**Furniture**
- Lampu Braga tiap 22 m dan bola batu tiap 6 m (pola, sama dengan pipeline Asia Afrika).
- Area ±9 m dari rel dan mulut Viaduct dikosongkan.
- Bola batu: utara kedua sisi, selatan hanya barat (sesuai SV).

**Kereta (modular)**
- `CONSIST` di params:

  ```
  CC206 → POWER_CAR → PANORAMIC → EXECUTIVE × 8
  ```

  Tambah/kurangi gerbong cukup ubah daftar, tanpa remodel.
- Panjang = jumlah panjang kendaraan = **224,97 m**. Tidak di-hardcode, cuma dibandingkan dengan 225 m PROVISIONAL.
- Tiap kendaraan: object sendiri, origin = tengah kendaraan di atas kepala rel, +X = arah maju. Diletakkan dari 2 titik bogie (±7 m) di path track 01, parent `TRAIN_ROOT`.
- Pose blockout: tengah panoramic tepat di as jalan (shot panoramic lewat).
- `TRAIN_EXECUTIVE_04` diberi catatan "slot M1, CONSIST_REFERENCE_REQUIRED".
- Property `TRAIN_ROOT`: `CINEMATIC_REFERENCE_COMBINATION: formation 2026-08-31, executive livery 2026-01-18`.
- Tanpa bogie, jendela, atau underbody detail (kotak envelope saja).

**Collision**: salinan sederhana permukaan jalan + plat + mulut Viaduct, trotoar, dan ballast. Disembunyikan. Prefix AC (1ROAD dll.) diberikan saat export nanti.

## Kamera

| Kamera | Posisi (X, Y, tinggi) | Arah | HFOV | Perubahan vs R2 |
|---|---|---|---|---|
| CAMERA_01_PLAYER_APPROACH | (-3, 700, 1.2) | S ke crossing | 35° | — |
| CAMERA_02_CROSSING_STATIC | (-9.5, 661, 1.6) | ESE | 50° | — |
| CAMERA_03_TRAIN_SIDE | (-9, 633, 1.0) | NNE | 60° | Mundur 4 m + FOV lebih lebar. Di posisi R2 kereta memenuhi seluruh frame |
| CAMERA_04_TRAIN_REAR | (18, 654.5, 1.4) | E sepanjang rel | 35° | Dipindah dari (14, 663) ke dekat rel |
| CAMERA_05_BRAGA_ESTABLISHING | (1, 742, 14) | S sepanjang Braga | 50° | Posisi R2 (35, 715) ternyata **di dalam footprint Bank Indonesia**. Posisi kedua (14, 716) tertutup TREE_06. Sekarang drone-height di atas jalan utara |
| CAMERA_06_BRAGA_DIRECTION | (2, 668, 1.3) | S | 45° | — |

Shot yang tersedia:
- Kereta mendekat: CAMERA_01, CAMERA_02.
- Palang: CAMERA_01, CAMERA_02.
- Panoramic lewat: CAMERA_03, CAMERA_05.
- Player berangkat ke Braga: CAMERA_06, CAMERA_05.

Preview: `output/braga_crossing/previews/`. Garis-garis gelap diagonal di aspal adalah shadow acne Workbench, bukan geometri.

## Validasi (otomatis, `r3_validation.json`)

| Cek | Hasil |
|---|---|
| [x] road geometry exists | OK |
| [x] crossing geometry exists | OK (plat + 2 tiang + crossbuck + 4 lampu + 2 speaker + 2 mekanisme) |
| [x] double railway track exists | OK (2 × 700 m) |
| [x] barriers exist | OK, pivot di engsel |
| [x] crossing poles exist | OK |
| [x] stop sign exists | OK (barat saja) |
| [x] warning board exists | OK (barat) |
| [x] guard house exists | OK (+ kotak SE) |
| [x] sidewalk exists | OK |
| [x] major building volumes exist | OK (27, termasuk BI, Mandiri, gedung kuning) |
| [x] hero train blockout exists | OK (11 kendaraan, 224,97 m) |
| [x] panoramic exists | OK, kendaraan ke-3 (CC206 → POWER_CAR → PANORAMIC) |
| [x] train clearance is valid | OK. Semua objek statis ≥ 2,0 m dari as **kedua** track: tiang, plinth, engsel + palang turun (4 titik), rambu, papan, pohon, tiang listrik, lampu, bangunan, rumah jaga. Pose blockout tidak menembus apa pun (2D) |
| [x] cameras exist | OK (6) |
| [x] camera clearance | OK. Tidak di dalam bangunan, kereta, kanopi, atau jalan. Jarak ≥ 2,5 m dari as rel, ≥ 0,5 m dari tiang/batang |
| [x] origin is correct | OK (= `data/project.json` Asia Afrika) |
| [x] no duplicate objects | OK (tidak ada suffix `.001`) |
| [x] no unnamed generic objects | OK (tidak ada Cube/Plane/…) |
| [x] all provisional dimensions are documented | OK. `blockout_params.json` + daftar `provisional` di `r3_validation.json` |

## Temuan dari blockout (perlu keputusan / ukuran)

1. **Palang tidak menutup jalan.**
   - Jarak antar engsel 15,67 m, palang 2 × 6,5 m, jadi **celah 2,67 m** di tengah.
   - Penyebab: jalan di garis tiang ±12,9 m (transisi 11 → 14,5 m) + setback 1 m + kotak mekanisme.
   - Salah satu angka provisional pasti salah: palang sebenarnya ±7,9 m, atau jalan di crossing lebih sempit.
   - **Tidak saya ubah diam-diam.** Butuh ukuran Google Earth (lebar di crossing) atau foto palang turun.
2. **Lebar trotoar provisional (5 m/3 m) tumpang-tindih dengan 11 footprint bangunan** (flag `OVERLAPS_PROVISIONAL_SIDEWALK`), termasuk gedung kuning SE. Footprint OSM tidak digeser. Nilai trotoar perlu diukur.
3. **CAMERA_04 (rear):** bangunan OSM 492625679 (utara rel, timur) menutup separuh kiri frame. Real atau tidak, perlu cek Street View di R4.
4. **Kotak JPL 162 SE** berjarak 2,0 m dari as track 02. Pas di batas clearance. Wajar untuk rumah jaga, tapi jarak rel 3,5 m masih provisional.
5. Elevasi: slice datar di 709 m. Profil nyata (Braga turun ke selatan) belum dimodelkan. DSM terlalu kasar.

## Daftar PROVISIONAL utama

Lengkap di `blockout_params.json`.

| Parameter | Nilai | Status |
|---|---|---|
| ROAD_WIDTH_SOUTH / NORTH | 11,0 / 14,5 m | PROVISIONAL (R2 Esri) |
| ROAD_WIDTH_TRANSITION_Y | 640–665 | PROVISIONAL (asumsi) |
| ROAD_CENTERLINE_OFFSET_X | 0,0 | PROVISIONAL |
| SIDEWALK widths | W 5 / E 3 m | PROVISIONAL |
| TRACK_CENTER_DISTANCE | 3,5 m | PROVISIONAL |
| BARRIER_LENGTH | 6,5 m | PROVISIONAL (lihat temuan 1) |
| POLE_OFFSET_FROM_TRACK_01 | 3,0 m | PROVISIONAL |
| PIVOT / POLE / LIGHT / CROSSBUCK / SPEAKER dims | — | PROVISIONAL (proporsi SV) |
| STOP / WARNING_BOARD | 0,75 m / 2,4 × 1,3 m | PROVISIONAL |
| STOP_LINE_OFFSET | 7,0 m | PROVISIONAL |
| Train consist / executive count | 8 executive | PROVISIONAL, CONSIST_REFERENCE_REQUIRED |
| TRAIN_TOTAL_LENGTH | 224,97 m (hasil hitung) vs 225 provisional | PROVISIONAL |
| Building heights | levels × 3,5 m | HEIGHT_PROVISIONAL |
| BASE_ELEVATION | 709 m | PROVISIONAL |
| Trees / planters / utility poles | posisi & ukuran | PROVISIONAL |

## Yang paling membantu sebelum R4

1. Ukur di Google Earth Pro:
   - lebar jalan tepat di garis tiang, ±3 m utara rel
   - lebar trotoar barat/timur
   - jarak antar rel
   - posisi stop line
2. Foto/video palang **saat turun**: panjang palang, apakah kedua palang bertemu di tengah, pola lampu.
3. Konfirmasi bangunan di utara rel sisi timur (yang menutupi CAMERA_04).

**STOP. Menunggu approval untuk PHASE R4 — DETAIL GEOMETRY + CINEMATIC PROPORTION CHECK.**
