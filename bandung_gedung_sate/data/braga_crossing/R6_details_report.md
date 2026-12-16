# R6 – Detail jalan, gedung, lampu malam (2026-10-03)

Sumber visual: 9 screenshot Street View 2024-05 dari user (`data/references/photos/braga/sv2024_*.webp`). Crop foto hanya untuk pemakaian pribadi (izin user).

## Jalan
- Jalan tidak lagi menyempit di perlintasan (`CROSSING_NARROWING_ENABLED = false`). Palang 7 m (PROVISIONAL).
- Kerb dicat hitam-putih, blok 1 m (panjang blok GUESS). Cat ada di sisi kerb dan di strip atas selebar 0.18 m.
- Guiding block kuning 0.3 m, berjarak 1.3 m dari kerb (offset PROVISIONAL), hanya di trotoar yang lebih lebar dari 2.4 m.
- Zebra cross di gerbang BI (y 692.5) dan simbol sepeda setiap 24 m di jalur sepeda hijau.

## Rambu, banner, pagar
13 tekstur foto (`data/materials/photo_textures.json`):
- Rambu: STOP, plat "Tengok Kiri Tengok Kanan", papan KURANGI KECEPATAN, PERHATIAN.
- bjb syariah: videotron, sign atap, sign depan.
- Mandiri: logo dan mural.
- Papan sekitar: Imperial, F3X, Aston.
- Fasad gedung kuning.

Pagar BI dan bjbs dibuat dari pilar putih, tembok rendah, jeruji besi berujung emas, dan pagar tanaman.

Pedagang:
- 1 gerobak siomay.
- 2 lapak terpal biru.

Semua posisi di `details.json`. Statusnya PROVISIONAL karena dibaca dari foto.

## Gedung (spec landmark, format Asia Afrika: `data/braga_crossing/landmarks/`)
- **Bank Mandiri** (w119880915):
  - Lantai dasar kaca menjorok 1.2 m ke dalam, di bawah slab kanopi tempat mural.
  - 3 lantai jendela pita biru. Tiap lantai maju 0.4 m.
  - Fascia atap putih 1.6 m keluar; logo dipasang di sini.
  - Ruang lift di atap.
  - Tinggi ESTIMATED (lantai 3.6 m, total 18.4 m).
- **Bank Indonesia** (w32388795):
  - Blok neoklasik putih 2 lantai (13.6 m): pilaster, jendela tinggi, cornice, balustrade.
  - Menara 8×8 m setinggi 20.5 m di atas bay tengah, dengan lantern berjendela lengkung dan atap piramid. Total ±26 m.
  - Posisi dan tinggi dihitung dari sudut kamera foto (FOV vertikal 90°): ESTIMATED.
  - Nilai OSM "8 levels" diabaikan.
- **bank bjb syariah** (w513325729):
  - Blok kolonial putih 2 lantai (9.4 m), parapet bergerigi.
  - 2 portico (kolom, balkon, atap datar) di posisi dari foto.
  - Topi merah di pilaster.
  - 2 blok louvre di atap mengapit sign merah.
- Sebagian jendela menyala malam (BI 20 %, Mandiri 30 %, bjbs 20 %; pilihan deterministik, ESTIMATED).

## Lampu malam (CSP, sama dengan Asia Afrika)
- 1 `[LIGHT_n]` per tiang lampu jalan (18 lampu): warna "1, 0.86, 0.66, 5", range 22, `NIGHT_SMOOTH`.
- `MATERIAL_ADJUSTMENT` ksEmissive:
  - Kaca lampu: nilai sama dengan AA.
  - Jendela menyala: nilai sama dengan AA.
  - Videotron: 0.9.
  - Sign Imperial, F3X, bjbs atap: 0.45 (PROVISIONAL).

## Collision
`1WALL` ditambah untuk papan, sign box, dan pagar (kotak bbox).

## Belum / REFERENCE_REQUIRED
- Bentuk atap BI (aslinya atap limas abu-abu di belakang parapet) dibuat datar, karena footprint OSM terlalu cekung.
- Sirip vertikal fasad timur Mandiri, antena di atap, rambu parkir biru, dan planter bata bundar belum dibuat.
- Pola trotoar bergaris merah-abu memakai tekstur andesit polos.
