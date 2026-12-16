# Phase R4: Detail Geometry + Realistic Materials (`bandung_braga_crossing`)

Tanggal: 2026-10-03. Status: **R4 tahap 1 selesai, menunggu review user.**

Arahan user untuk R4:
- "se real mungkin" seperti foto referensi (karat, kotor, lusuh)
- dipakai dengan CSP
- kereta mengkilap karena stainless steel

Belum dibuat: animasi, Lua/CSP script, KN5/FBX, jadwal. Ini fase berikutnya.

## Hasil

Preview Eevee: `output/braga_crossing/previews/CAMERA_01…06.png`. Pencahayaan pagi ±07:37, matahari dari timur (azimut 95°, elevasi 22°).

Proxy skala hanya muncul di render, tidak disimpan di file:
- `PROXY_CAR`: kotak merah 4,4 m, berhenti di stop line.
- `PROXY_PERSON`: sosok 1,7 m.

Blend: `output/braga_crossing/bandung_braga_crossing_R4.blend`. Validasi: `output/braga_crossing/r4_validation.json`.

Rebuild ±15 detik, ditambah ±75 detik render preview:

```
D:\Blender\blender.exe --background --factory-startup --python scripts/build_braga_crossing.py
```

Pakai `-- --no-render` untuk build tanpa render.

## Apa yang dibangun

### Kereta (hero train, LOD0 detail): `scripts/asset_kai_train.py`

| Kendaraan | Detail | Material |
|---|---|---|
| EXECUTIVE ×8 (INKA SS NG K1) | Bodi profil atap melengkung (20,0 m, lebar 2,99 m). Pita jendela gelap dengan 12 jendela + tiang. Garis magenta di atas, pita magenta di bawah. 2 pintu geser per sisi (magenta, jendela pintu, pegangan, tangga). 2 unit AC atap dengan sirip. Gangway bellows bergelombang, coupler. Kotak peralatan underframe, side sill. 1 mesh dipakai bersama (instanced). | **`train_stainless`**: stainless brushed, metallic 1.0, roughness 0,2. Garis brushing searah panjang kereta, variasi panel, lapisan debu di ±1,1 m bawah + tetesan. Atap `train_roof_dirty` |
| PANORAMIC | 6 jendela besar per sisi dengan bingkai. Garis emas. Pita atap putih. Strip kaca atap + rangka sunroof. Unit atap di kedua ujung. Pintu navy. | `train_paint_navy` (glossy) / `train_paint_white` / `train_paint_gold` |
| POWER_CAR (P, stainless 2018) | Garis oranye bawah. Pintu oranye. 2 panel louvre dengan bilah. Jendela kecil. Kotak exhaust/radiator atap. Tangki BBM. | `train_stainless` + `loco_paint_orange` + `loco_louver` |
| CC206 | Deck/frame. Pilot merah + coupler di kedua ujung. Short hood (nose) + panel merah depan. Kabin dengan 2 kaca depan + kaca samping. Long hood dengan 2 kipas radiator. Louvre samping, cerobong. Band oranye + diagonal biru. Handrail + tiang. Lampu: sepasang di atas kabin, 2 lampu bulat besar, 2 lampu bawah + 8 lampu kecil, lampu ekor. Tangki BBM + reservoir udara. | `train_paint_white`, `loco_paint_red/orange/blue`, `loco_louver`, `train_lamp_lens` |
| Bogie | Objek terpisah `TRAIN_*_BOGIE_F/R` (pivot = pusat bogie di kepala rel; dipakai di R5 untuk tikungan/animasi). Coach: TB1014-like 2 axle, roda Ø0,86 dengan tread, piringan rem, axle box, pegas primer, air spring. CC206: Co-Co 3 axle, motor traksi, sand box. | `bogie_steel` (debu rem + karat), `wheel_steel` (mengkilap) |
| LOD1 | Envelope blockout R3 (`TRAIN_*_LOD1`, collection `LOD`, tersembunyi). Jarak LOD diatur di R5. | — |

Formasi tidak berubah: `CC206 → POWER_CAR → PANORAMIC → EXECUTIVE ×8`, 224,97 m, `CINEMATIC_REFERENCE_COMBINATION`.

**Stainless untuk CSP:**
- Katalog sudah berisi `ac_shader ksPerPixelReflection`, `ac_light [0.35, 0.3, 2.2, 240]`, `ac_fresnel [0.55, 1.6, 1.0]`. Artinya: refleksi kuat dan fresnel tinggi, tanpa jadi cermin.
- Di R5 (export) ditambah config CSP untuk material ini, supaya refleksi dinamis/cubemap terlihat di game.

### Perlintasan: `scripts/asset_rail_crossing.py`

- **Tiang:**
  - tiang kuning dengan 6 band hitam
  - flange dasar + 4 baut, tutup atas hitam
  - braket lampu
  - plinth **bata merah** dengan cap beton
  - 9 bollard kuning-hitam (3 band + cap)
  - Cat `crossing_paint_yellow`: kuning **terkelupas + rembesan karat**
- **Crossbuck X ganda:** papan kuning dengan pinggiran merah + plat dudukan.
- **Lampu:** backplate bulat hitam, badan lampu, lensa merah, visor setengah lingkaran. Objek terpisah per lampu, siap untuk kedip.
- **Speaker:** horn mengembang + braket.
- **Kotak mekanisme:** abu-abu berkarat, dengan pintu, sambungan, dan tutup.
- **Palang:**
  - tabung persegi meruncing, band merah/putih 0,5 m
  - tutup ujung, klem engsel, lengan + beban penyeimbang
  - Pivot tetap di engsel, posisi diam = naik.
- **STOP:** oktagon dengan bingkai putih + plat "Tengok Kiri Tengok Kanan" (teks di R5).
- **Papan peringatan:** muka kuning + strip biru Jasa Raharja/KAI + rangka + 2 tiang (teks di R5).
- **Rel:**
  - profil R54 di-sweep sepanjang rel
  - kepala rel mengkilap (`rail_head_steel`), badan dan kaki berkarat (`rail_rust`)
- **Bantalan:** bantalan beton (bernoda karat/oli) + rail pad + 4 klip per bantalan, di X −60…+60.
- **Ballast:** batu Voronoi dengan celah gelap + noda karat/debu rem.
- **Rumah jaga NE:**
  - dinding plaster putih kusam
  - jendela kecil berbingkai
  - atap pagoda 2 tingkat
  - decal kotoran
- Kotak JPL 162 SE dibuat dengan gaya yang sama.

### Lingkungan

- **Tiang listrik:**
  - tiang baja tua **berkarat berat** (mirip foto user)
  - 2 cross-arm dengan isolator porselen, klem kabel
- **Kabel udara:** 13 kabel melengkung. Rute PROVISIONAL; di Street View memang ada banyak kabel.
- **Bangunan:**
  - facade_generator: jendela berbingkai + kaca, plinth, parapet
  - grammar per tipe: kantor (Bank Mandiri), blok kuning, shophouse, kolonial (BI), rumah jaga
  - **Decal kotoran** (`weathering`): noda dasar, rembesan dari ambang jendela, jelaga di bawah atap, bercak. Dibuat kuat sesuai permintaan "lusuh".
- **Pohon:** pohon prosedural (`tree_generator`, batang + kartu daun alpha) menggantikan bola. Diskalakan ke kanopi.
- **Jalan:**
  - decal `road_wear` (jejak ban, oli, tambalan) di Braga utara/selatan
  - aspal `asphalt` dari project
  - marka cat aus
- **Trotoar:** batu andesit, kerb hitam-putih.
- **Tanah:** rumput tipis di atas tanah (`ground_dirt_grass`).

## Material baru

34 entri di `data/materials/material_catalog.json`, tekstur di `assets/textures/`.

| Grup | Material |
|---|---|
| Kereta | train_stainless, train_roof_dirty, train_paint_magenta/navy/white/gold, loco_paint_red/orange/blue, train_window_glass, train_rubber, train_underbody, bogie_steel, wheel_steel, train_lamp_lens, loco_louver |
| Rel | rail_head_steel, rail_rust, sleeper_concrete, ballast_stone |
| Perlintasan | crossing_paint_yellow/black, barrier_paint_red/white, plinth_brick, signal_lens_red, mechanism_grey, speaker_white, sign_stop_red, sign_board_yellow |
| Lingkungan | utility_pole_rust, cable_black, ground_dirt_grass, plaster_yellow_aged |

Generator baru di `texture_generator.py`:
- `brushed_metal` (stainless)
- `ballast` (batu)

Karat memakai `rust_strength` yang sudah ada.

Semua tekstur maksimal 2048 (stainless 2048×1024). Tidak ada 4K. Status PROCEDURAL: bukan foto, warna diambil dari referensi R1/R2.

## Validasi (otomatis)

| Cek | Hasil |
|---|---|
| Palang UP/DOWN, celah 0,24 m, clearance rel | OK |
| Clearance kereta (semua objek statis, 2 track) | OK |
| Kamera (tidak di dalam objek) | OK |
| Panoramic posisi ke-3 | OK |
| Panjang kereta 224,97 m | OK |
| Origin = Asia Afrika | OK |
| Naming (tanpa nama generik/duplikat) | OK |

## Performa

Total ±320k tris (budget R2: ≤ 900k terlihat). 228 objek, 63 material.

| Bagian | Tris | Budget R2 |
|---|---|---|
| Kereta LOD0 (11 kendaraan + 22 bogie) | ±33k | ≤ 230k (masih banyak ruang) |
| Bangunan (termasuk decal) | ±166k | ≤ 170k. **BI landmark sendiri ±75k**, kandidat diturunkan |
| Rel + bantalan + klip (2 track) | ±76k | ≤ 150k |
| Tiang/palang/lampu | ±5k | — |
| Lampu Braga + bola batu | ±24k | — |

## Yang masih kurang (jujur)

1. **Bangunan masih generik.**
   - Grammar jendela sama untuk semua tipe. BI ditampilkan sebagai kotak "kolonial" 28 m, tinggi dari OSM 8 lantai.
   - Supaya mirip aslinya (seperti Gedung Merdeka dulu) butuh foto fasad Bank Mandiri, gedung kuning, BI, dan BJB Syariah dari arah kamera.
2. **Tulisan:** STOP, papan Jasa Raharja, nomor kereta, logo KAI di kereta. Belum ada tekstur huruf (rencana R5, lewat pipeline signage yang sudah ada).
3. **Detail kereta yang belum ada referensi:**
   - jumlah jendela K1 pasti
   - layout atap
   - bentuk kereta makan (M1)
   - ukuran P
   - nomor unit CC206
   - Bentuk bodi belum punya tepi tumpul (bevel). Masih ada ruang besar di budget tris untuk itu.
4. **Lampu:** belum emissive/berkedip (R5 + CSP).
5. **Rel:** belum ada flangeway/karet di plat perlintasan. Rumput di sela rel baru lewat tekstur tanah, belum ada rumpun 3D.
6. **Elevasi:** slice masih datar.
7. **Latar belakang di luar slice:** belum ada (backdrop/skybox untuk AC).
8. **Kaki lima, terpal biru, gerobak** (ada di Street View 2024): belum dibuat (P2).

## Rekomendasi berikutnya

- **R4.1 (opsional, kalau ada foto):** fasad bangunan utama, bevel bodi kereta, rumput rel.
- **R5 — Export + CSP:**
  - KN5 + track folder
  - material CSP (stainless reflektif, lampu emissive)
  - script Lua kereta + palang (deterministik dari `timeTotalSeconds`)
  - kamera AC, LOD jarak

**STOP. Menunggu review/approval user.**
