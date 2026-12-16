# Phase R1 — Reference Research: Perlintasan KA Jl. Braga (JPL 162)

Tanggal: 2026-10-03. Status: **menunggu approval sebelum R2**. Belum ada modeling, tekstur, atau KN5.
Metadata per objek: `data/railway/r1_references.json`. Koordinat lokal = frame project (origin -6.921, 107.609; X = Timur, Y = Utara, meter).

---

## A. Location reference

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Perlintasan | **JPL 162**, Jl. Braga utara, ±720 m timur Stasiun Bandung | OSM node 2628273466 / 291544822 | high |
| Koordinat | -6.91513, 107.60900 (lokal X 0, Y 647–651) | OSM | high |
| Screenshot user | Earth cam -6.91535, 107.60895 (lokal -5.4, 624.6), heading ~4°, label "133 Jl. Braga", imagery Mei 2024 | user | high |
| Jarak dari map Asia Afrika | ±330 m utara dari ujung data sekarang (Y ≈ 320) | data project | high |

Slice yang diusulkan: **X -90…+90, Y 540…780** (±180 × 240 m).
- Selatan: split Braga / Jl. Lembong (Y≈559) = persimpangan di bawah screenshot satelit user.
- Utara: Jl. Perintis Kemerdekaan (Y≈770).
- Rel tambahan ±300 m ke timur dan barat sebagai LOW detail, supaya kereta bisa muncul dan hilang di luar kamera.

## B. Crossing reference

| Item | Temuan | Confidence |
|---|---|---|
| Tipe | `crossing:barrier=double_half`, `bell=yes`, `light=yes`, `supervised=yes` (dijaga) | high (OSM) |
| Rel | Double track, 1067 mm, non-listrik, bantalan beton. Spasi ±3,5 m dari OSM | high / medium |
| Sudut | Rel bearing 97° (ESE), memotong Braga ±83° (hampir tegak lurus) | high |
| Rumah jaga | "JPL 162" (13–17, 639–643) selatan rel; "JPL Jalan Braga" (13, 656) utara rel. Keduanya di sisi timur | medium |
| Palang sisi selatan (SV 2024-05) | Boom di **kedua kerb** (barat dan timur), merah-putih, posisi naik vertikal; base kuning-hitam | medium |
| Lampu (SV 2026) | Tiang dengan **crossbuck X kuning** di atas **dua lampu bulat merah**, di kedua kerb | medium |
| Rambu sisi utara | STOP merah, papan info kuning, tiang belang kuning-hitam | medium |
| Pembatas tepi rel | Bollard pendek kuning-hitam + tiang biru-putih di sepanjang tepi rel | medium |
| Portal baja | Portal di atas jalan ±45 m utara rel | medium |
| Bel | Ada (OSM). Bentuk/posisi fisik: REFERENCE_REQUIRED | low |

**Penting:** desain palang mengikuti foto di atas (boom striped + crossbuck kuning + twin red light), bukan palang generik.
Dimensi boom, housing mekanisme, dan diameter lampu masih **REFERENCE_REQUIRED**.

## C. Train reference — pilihan rangkaian

Kereta panoramic **resmi** ada di 5 KA: Parahyangan, Papandayan, Pangandaran, Argo Wilis, Turangga ([KAI @KAI121](https://x.com/KAI121/status/1974827831424414188)).

- **Argo Parahyangan:** Gambir–Bandung, masuk Bandung dari barat. **Tidak lewat** JPL 162.
- **Argo Wilis / Turangga:** Bandung–Surabaya Gubeng, keluar Bandung ke timur. **Lewat** JPL 162.
- Panoramic di kedua KA ini sekarang jalan reguler.

**Rekomendasi set referensi: KA Argo Wilis Panoramic (formasi per Desember 2025).**
- Lokomotif CC206.
- Kereta eksekutif **Stainless Steel New Generation** (INKA). Argo Wilis dan Turangga resmi pakai SS NG mulai 1 Des 2025 ([Kompas](https://money.kompas.com/read/2025/12/01/132628926/mulai-hari-ini-ka-argo-wilis-dan-ka-turangga-pakai-kereta-stainless-steel-new)).
- 1 kereta panoramic.

Turangga memakai set yang sama (sistem swap). Jadi satu model melayani 4 perjalanan/hari.

> **Konflik dengan brief:** di dunia nyata panoramic **bukan stainless**. Panoramic = kereta eksekutif 1999/2001/2002 yang direbuild, light steel, **dicat navy**.
> Jadi rangkaian asli memang campuran: stainless + 1 panoramic cat navy. Ini bukan campur generasi buatan kita, ini formasi asli KAI.

## D. Locomotive reference — CC206

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Model | GE CM20EMP, Co-Co, 1067 mm | [id.wikipedia](https://id.wikipedia.org/wiki/Lokomotif_CC206) | high |
| Dimensi | P 15.849 × L 2.743 × T 3.695 mm, 90 t, 120 km/j | sekunder (Wikipedia/blog) | medium |
| Bentuk | Single cab, short hood depan, 2 lampu atas + 2 lampu bawah, deret lampu kecil warna di bumper | Commons "Argo Muria + Kereta Panoramic.jpg" (2023) | medium |
| Livery | Body putih, front bawah merah, logo KAI | Commons 2023 | medium |
| Nomor unit / kondisi livery 2026 | — | — | **REFERENCE_REQUIRED** |

## E. Executive stainless car reference — SS New Generation (INKA)

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Dimensi | Body 20.000 / max 20.920 mm, lebar 2.990, pusat bogie 14.000, tinggi atap+AC 3.815, coupler 775 mm | [INKA](https://www.inka.co.id/produk/kereta-kelas-eksekutif-stainless-steel-new-generation) | high |
| Pintu | Pintu geser elektrik (masuk + penghubung) | INKA | high |
| Jendela | Tempered double glass, pita jendela kontinu gelap | INKA + Commons | high |
| Gangway | Corrugated bellows | INKA | high |
| Bogie | TB1014 (K10) | INKA/Wikipedia | medium |
| Atap | Unit AC 2× per kereta, rail/handrail di atap | Commons "KAI New Gen executive…" (2024) | medium |
| Livery (foto 2024) | Stainless polos + **pita magenta** di jendela + pintu magenta | Commons (K1 0 24 16, KA Lodaya) | medium |
| Livery set Argo Wilis/Turangga | — | — | **REFERENCE_REQUIRED** |

## F. Panoramic car reference

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Asal | Rebuild KAI (Balai Yasa Surabaya Gubeng) dari K1 INKA 1999/2001/2002 | [Wikipedia](https://en.wikipedia.org/wiki/Panoramic_coach_(Indonesia)) | high |
| Dimensi | 20.920 × 2.990 × 3.810 mm, bogie TB1014, 38 kursi 2-2 | Wikipedia | high |
| Bodi | Light steel, dicat | Wikipedia | high |
| Jendela | 6 kaca samping sangat lebar per sisi; strip kaca di atap + sunroof otomatis | Commons Papandayan 2025-05-31 | medium |
| Ujung kereta | Gangway biasa + pintu di ujung. **Bukan** ujung observasi berkaca | Commons 2025 | medium |
| Livery | Navy/teal gelap, pita atap putih, garis emas di bawah jendela, logo KAI | Commons 2025 | medium |
| Nomor unit Argo Wilis/Turangga | — | — | **REFERENCE_REQUIRED** |

## G. Train consist

Formasi dari sumber sekunder (belum diverifikasi foto):

```
CC206 | K1 | K1 | K1 | K1 | M1 (makan) | K1 | K1 | K1 | PANORAMIC | P (pembangkit)
```

Panjang total: 15,85 + 10 × 20,92 ≈ **225 m**.

> **REFERENCE_REQUIRED, perlu keputusan Anda:**
> Menurut sumber ini panoramic **kedua dari belakang**, dan kereta pembangkit (P) di paling belakang.
> Brief minta panoramic paling belakang. Foto Argo Muria 2023 menyebut panoramic "di belakang", tapi itu KA lain.
>
> Pilihan:
> 1. Ikuti formasi asli setelah dicek foto (bisa P di belakang).
> 2. Formasi sinematik: panoramic paling belakang, P dipindah ke belakang lokomotif. Formasi ini ditandai `CINEMATIC_CONSIST`.
>
> Saya butuh 1 foto Argo Wilis atau Turangga Panoramic 2025–2026 yang memperlihatkan ekor rangkaian.

Kereta makan (M1) dan pembangkit (P) SS NG: desain belum diriset → **REFERENCE_REQUIRED**.

## H. Train schedule source

Semua jam di bawah = jam di **Stasiun Bandung**, bukan jam di perlintasan.

| KA | Arah di JPL 162 | Jam di Stasiun Bandung | Sumber | Status |
|---|---|---|---|---|
| 11 Turangga | westbound (masuk BD) | tiba 06:10 | Wikipedia en | medium |
| 10 Argo Wilis | eastbound (keluar BD) | berangkat **07:35** (detik, Feb 2026) atau **07:45** (keretaapikita, perubahan 1 Mei 2026) | sekunder, **konflik** | medium |
| 12 Turangga | eastbound | berangkat 17:40 | detik 2026-02 | medium |
| 9 Argo Wilis | westbound | tiba 18:17 | keretaapikita | medium |

- Waktu di JPL 162: ±1–2 menit sesudah berangkat / sebelum tiba. Jarak ±720 m, kecepatan dekat stasiun diperkirakan 30–40 km/j. Status: ESTIMATED.
- Sebelum diberi label "jadwal nyata", verifikasi di **Access by KAI**. Isi `SCHEDULE_SOURCE` + `SCHEDULE_DATE`.
- Banyak KA lain juga lewat (Lodaya, Malabar, Mutiara Selatan, Pangandaran, Papandayan, Commuter Line Bandung Raya). Itu di luar scope kecuali Anda minta.

## I. Cinematic test schedule

Semua entri di bawah = **`CINEMATIC_TEST_SCHEDULE`**. Ini bukan jadwal nyata.

```ini
[SCHEDULE]
TYPE=CINEMATIC_TEST_SCHEDULE      ; bukan jadwal resmi KAI

[TRAIN_01]
TIME=06:08:00          ; ESTIMATED dari KA 11 tiba BD 06:10
TRAIN_TYPE=ARGO_WILIS_PANORAMIC_SET
DIRECTION=WEST
ENABLED=1

[TRAIN_02]
TIME=07:37:00          ; ESTIMATED dari KA 10 berangkat BD 07:35
TRAIN_TYPE=ARGO_WILIS_PANORAMIC_SET
DIRECTION=EAST
ENABLED=1

[TRAIN_03]
TIME=17:42:00          ; ESTIMATED dari KA 12 berangkat 17:40 (golden hour)
TRAIN_TYPE=ARGO_WILIS_PANORAMIC_SET
DIRECTION=EAST
ENABLED=1

[TRAIN_04]
TIME=18:15:00          ; ESTIMATED dari KA 9 tiba 18:17 (senja/malam, untuk CAMERA_08)
TRAIN_TYPE=ARGO_WILIS_PANORAMIC_SET
DIRECTION=WEST
ENABLED=1
```

`TIME` = saat lokomotif tepat di tengah perlintasan. Controller menghitung mundur dari titik itu.

Timing tiap event (ESTIMATED, kecepatan lintas 35 km/j ≈ 9,7 m/s):

| t (detik) | Event |
|---|---|
| -45 | WARNING: lampu + bel |
| -38 | BARRIER_CLOSING (±8 s) |
| -30 | CLOSED |
| 0 | Lokomotif di crossing |
| +24 | Ekor rangkaian clear (225 m + lebar jalan) |
| +24…+29 | TRAIN_CLEAR, delay 5 s |
| +29…+37 | BARRIER_OPENING |
| +37 | IDLE: lampu + bel mati |

Durasi warning di JPL nyata (yang dijaga manual sering lebih lama): **REFERENCE_REQUIRED** (rekam video sendiri / cari video legal).

## J. Barrier animation plan

- Objek: `CROSSING_GATE_<SISI>_<ARAH>`. Pivot di engsel mekanis. Sumbu putar sejajar rel.
- Sudut: tegak 90° (IDLE) ke horizontal 0°.
- Kurva: ease-in-out ±8 s. Bounce kecil ±1° di akhir; konfirmasi dari video dulu.
- Jumlah boom: OSM `double_half` = 4 half-boom (2 per sisi rel). Foto 2024 baru konfirmasi 2 boom sisi selatan. Sisi utara: REFERENCE_REQUIRED.
- Lampu: 2 lampu bergantian (wig-wag). Pakai emissive material swap lewat `setMaterialProperty`. Opsional `ac.LightSource` merah redup untuk malam.
- Safety: sebelum menurunkan boom, cek posisi semua mobil (`ac.getCar(i).position`) terhadap kotak di bawah boom. Kalau ada mobil, tahan boom di sudut aman. Boom tidak boleh menembus kendaraan.
- Player tidak dipaksa berhenti, karena sinematik. Opsional: zona trigger yang memanggil `physics.setGentleStop` saat CLOSED. Default OFF.
- Kondisi buka palang: **posisi ekor kereta** melewati `TRAIN_CLEAR_TRIGGER` + delay. Bukan durasi animasi.

## K. Train animation plan

- Path: polyline dari OSM, satu per track (`TRAIN_PATH_N` = north track, `TRAIN_PATH_S` = south track). Smoothed. ±300 m tiap sisi crossing.
- **Posisi = fungsi murni dari waktu sim:** `s(t) = v · (t - t_crossing)`, plus profil akselerasi untuk KA yang baru berangkat.
  - Tidak ada state yang menumpuk.
  - Hasilnya, replay / scrub waktu / time-jump tetap konsisten, dan kereta tidak pernah teleport.
- Tiap kereta (car) = node sendiri, `TRAIN_CAR_01..N`. Posisi dua pusat bogie (14 m) dicari di path. Orientasi body = vektor antar bogie (benar di tikungan).
- Bogie: child node, pivot di pusat bogie, ikut tangent path. Roda: rotasi opsional, hanya LOD0.
- Spawn/despawn: di luar ±300 m node di-hide. Tidak ada kereta di scene saat IDLE.
- Trigger (jarak di path, bukan collider):
  - `TRAIN_APPROACH_TRIGGER`: s = -435 m (45 s sebelum).
  - `CROSSING_TRIGGER`: s = 0.
  - `TRAIN_CLEAR_TRIGGER`: ekor > +12 m.
- Track per arah: Indonesia jalan kiri, jadi eastbound kemungkinan di track utara. Tapi tag `railway:bidirectional=signals` membuat ini tidak pasti. **REFERENCE_REQUIRED.** Bisa dikonfigurasi per entri jadwal.

## L. CSP implementation plan

Sudah diverifikasi di SDK lokal: CSP **0.2.11 build 3465**, file `extension/internal/lua-sdk/ac_track_script/lib.lua`.

| Kebutuhan | API |
|---|---|
| Daftar script | `extension/ext_config.ini` → `[SCRIPT_...]` + `SCRIPT = lua/rail_crossing.lua` (pola sama dengan hw_hiroshima `tolls.lua`) |
| Waktu | `ac.getSim().timeHours / timeMinutes / timeSeconds` (jam sim, sinkron dengan Pure). Cek juga `ac.getTrackDateTime()` |
| Gerak node | `ac.findNodes(name)` lalu `:setPosition()`, `:setOrientation()`, `:setRotation()` |
| Lampu | `:setMaterialProperty()` (emissive), `ac.LightSource` |
| Audio | `ac.AudioEvent.fromFile({filename, use3D, loop, ...})` + `:linkTo(node)` |
| Mobil | `ac.getCar(i)` (posisi untuk safety boom) |
| Opsional | `physics.setGentleStop`, `physics.RigidBody` (boom collider, semiDynamic) |

- Mode A (REALISTIC_SCHEDULE): baca jadwal dari `.ini`.
- Mode B (CINEMATIC_TRIGGER): tombol/hotkey set `t_crossing = now + 45 s`.
  - Risiko: trigger manual tidak tercatat di replay AC. Saran: rekam shot dengan Mode A + atur jam sim.
- `CSP_REQUIRED=1`, minimum tested = 0.2.11 build 3465.
- Pure: hanya baca jam. Tidak ada sistem cuaca atau waktu sendiri.

## M. Camera plan

Koordinat lokal (X, Y, tinggi di atas jalan). Player arah selatan (Braga oneway ke selatan).

| Kamera | Posisi | Arah | Komposisi |
|---|---|---|---|
| CAMERA_01 static roadside | (-8, 690, 1.6) trotoar barat dekat ATM BJB | SSE ke crossing | Player masuk frame, palang + crossbuck, Bank Mandiri latar |
| CAMERA_02 low road | (3, 668, 0.3) dekat stop line utara | S | Ban/motor berhenti, boom turun di atas frame |
| CAMERA_03 train crossing | (-12, 640, 1.7) sudut Viaduct/Braga | NE sepanjang rel | Lokomotif datang dari barat, lampu kedip di depan |
| CAMERA_04 behind player | chase, 6 m di belakang | S | Shot ala screenshot user, dibalik arahnya |
| CAMERA_05 side tracking | dolly paralel rel, offset 15 m | sejajar kereta | Gerbong stainless lewat satu per satu |
| CAMERA_06 wide establishing | (40, 720, 12) dekat Bank Indonesia / Taman Vanda | SW | Crossing + Braga + kabel udara |
| CAMERA_07 panoramic rear | (18, 662, 1.5) dekat rumah jaga utara | W, ke arah datang | Panoramic + tail light menjauh |
| CAMERA_08 night crossing | (-6, 615, 1.2) mirip posisi screenshot user | N | Lampu merah memantul di aspal, headlight CC206 |

Semua posisi = draft. Divalidasi di R2 dengan render pose seperti `render_pano_match.py`.

## N. Blender collection structure

Ikut brief, digabung dengan pipeline yang sudah ada (`build_map.py`). Tidak bikin pipeline baru.

```
BANDUNG_CINEMATIC_SLICE
├── ROAD / SIDEWALK            road_generator, sidewalk_generator, junction_generator (reuse)
├── BUILDINGS_HIGH/MEDIUM/LOW  facade_generator + landmark specs baru (Bank Indonesia, Bank Mandiri, BJB Syariah, JPL houses)
├── LANDMARKS
├── STREET_FURNITURE           reuse: street_lamp_braga, stone spheres, planters (asset_street_furniture)
├── SIGNS                      signage_generator (STOP, info board, rambu perlintasan)
├── VEGETATION                 tree_generator (pohon besar di kedua sisi rel)
├── UTILITY                    tiang + kabel udara (generator baru, kecil)
├── RAILWAY
│   ├── TRACK                  RAIL_N/S (L,R), SLEEPERS (instanced), BALLAST, ROAD_RAIL_TRANSITION
│   ├── CROSSING               rumah jaga, marka, bollard rel
│   ├── SIGNALS                WARNING_LIGHT_*, CROSSBUCK, WARNING_BELL
│   └── BARRIERS               CROSSING_GATE_* (pivot di engsel)
├── TRAIN
│   ├── LOCOMOTIVE             TRAIN_LOCO (CC206)
│   ├── CARS                   TRAIN_CAR_01..0N (instance mesh SS NG)
│   ├── PANORAMIC              TRAIN_PANORAMIC_REAR
│   └── LOD                    *_LOD1, *_LOD2
├── ANIMATION                  empties: TRAIN_PATH_N/S, triggers, pivots
├── CINEMATIC_CAMERAS          CAMERA_01..08
└── COLLISION                  1ROAD/1SIDEWALK + rail crossing surface (pola ac_track_package)
```

Keputusan yang perlu Anda ambil:
- **(a) Rekomendasi:** slice jadi track AC terpisah, misalnya `bandung_braga_crossing`. Origin dan modul sama, tapi config/AOI sendiri. Build cepat (bukan 8 menit) dan file ringan.
- **(b)** Perluas map Asia Afrika ke utara.

## O. Material structure

- Shared materials, reuse dari project: asphalt, road_wear, bike_lane_green, sidewalk_andesite, curb_painted (kerb hitam-putih memang ada di foto), plaster_*, grime_decals.
- Material baru:

| Material | Isi |
|---|---|
| TRAIN_STAINLESS | metallic 1, roughness 0.25–0.45 bervariasi per panel, seam di normal map, streak tipis. Tidak chrome |
| TRAIN_PAINT | panoramic navy + CC206 putih/merah, clearcoat ringan, kotor di bagian bawah |
| TRAIN_WINDOW / TRAIN_INTERIOR_GLASS | gelap, reflektif. Interior fake (parallax/atlas) hanya panoramic LOD0 |
| TRAIN_RUBBER | seal jendela/pintu, gangway bellows |
| TRAIN_METAL / TRAIN_UNDERBODY | bogie, tangki, kabel. Warna gelap, debu rem coklat |
| TRAIN_LIGHT | emissive headlight / tail light |
| RAIL_STEEL | kepala rel mengkilap, sisi berkarat |
| SLEEPER_CONCRETE, BALLAST | baru |
| CROSSING_PAINT | atlas striped merah-putih + kuning-hitam |
| SIGNAL_LENS | emissive merah |

- Atlas: 1 atlas 2048 untuk livery/decal train, 1 atlas 1024 untuk crossing hardware.
- Shader AC: `ksPerPixelMultiMap` (stainless, pakai map roughness/metal). Kaca: `ksPerPixelReflection` + fresnel, sama seperti kaca bangunan sekarang.

## P. LOD plan

| Objek | LOD0 | LOD1 | LOD2 |
|---|---|---|---|
| CC206 | ≤ 30k tris, < 60 m | 10k, < 150 m | 2k, < 400 m |
| SS NG car (instance) | ≤ 15k | 5k | 800 (box + jendela tekstur) |
| Panoramic | ≤ 18k (interior kaca) | 6k | 1k |
| Bogie | 3k, < 40 m | 600 | disatukan ke body |
| Palang / lampu | 4k / 2k | 1k / 500 | — |
| Rel + bantalan | instanced, bantalan hilang > 120 m (diganti tekstur) | | |
| Bangunan | HIGH: facade_generator; MEDIUM: massing + tekstur; LOW: box | | |

Jarak LOD masuk ke `data/lod_config.json` (sistem sudah ada).

## Q. Performance budget (RTX 2060 6GB, i5-2400, 8GB)

i5-2400 = bottleneck draw call, jadi target draw call ketat:

| Item | Budget |
|---|---|
| Slice statis, terlihat dari kamera | ≤ 600k tris, ≤ 1.200 draw calls (setelah merge per cell, seperti export sekarang) |
| Kereta, 11 kendaraan | ≤ 200k tris LOD0. Kira-kira 11 node × 4 material ≈ 45 draw calls |
| Tekstur baru | ≤ 64 MB VRAM. Maks 2048, tidak ada 4K |
| Node animasi | ≤ 60 (11 body + 22 bogie + 8 boom/lampu + kamera) |
| Lua per frame | ≤ 0,3 ms. Posisi dihitung analitik, tanpa raycast |
| Collision | 1 mesh jalan + 1 mesh crossing. Kereta tanpa collider (opsional box `physics.RigidBody`) |

## R. Unresolved references

Butuh foto/info dari Anda, atau izin saya cari lebih jauh:

1. **Posisi panoramic** di Argo Wilis/Turangga (paling belakang atau sebelum P), lihat G. Perlu keputusan + 1 foto ekor rangkaian.
2. **Livery SS NG** set Argo Wilis/Turangga (magenta seperti foto 2024 atau livery lain).
3. Desain kereta **makan (M1)** dan **pembangkit (P)** SS NG.
4. **CC206**: nomor unit + livery saat ini.
5. **Jadwal**: 07:35 vs 07:45. Verifikasi di Access by KAI.
6. **Palang**: jumlah boom sisi utara, panjang boom, housing mekanisme, posisi bel. Butuh foto close-up kedua sisi.
7. **Durasi warning** nyata JPL 162 (video).
8. **Track mana** dipakai tiap arah di crossing.
9. **Lebar Braga** + spasi rel. Ukur di Google Earth Pro, catat ke `measurements.json` seperti sebelumnya.
10. **Facade**: Bank Indonesia, Bank Mandiri, BJB Syariah, rumah jaga, kios/gerobak.
11. **Audio**: bel perlintasan, klakson CC206, rolling. Butuh rekaman legal / rekaman sendiri. Tidak ada audio palsu.

---

Sumber utama:
- OpenStreetMap (© kontributor, ODbL)
- [KAI @KAI121](https://x.com/KAI121/status/1974827831424414188)
- [Kompas 2025-12-01](https://money.kompas.com/read/2025/12/01/132628926/mulai-hari-ini-ka-argo-wilis-dan-ka-turangga-pakai-kereta-stainless-steel-new)
- [INKA SS NG](https://www.inka.co.id/produk/kereta-kelas-eksekutif-stainless-steel-new-generation)
- [Wikipedia Panoramic coach](https://en.wikipedia.org/wiki/Panoramic_coach_(Indonesia))
- [Wikipedia Argo Wilis](https://en.wikipedia.org/wiki/Argo_Wilis)
- [Wikipedia Turangga](https://en.wikipedia.org/wiki/Turangga_(train))
- [detikJogja 2026-02-05](https://www.detik.com/jogja/bisnis/d-8341735/2-kereta-panoramic-tujuan-jogja-ini-jadwal-rute-tarif-dan-cara-belinya)
- [keretaapikita jadwal Argo Wilis](https://keretaapikita.com/jadwal-kereta-api-argo-wilis/)
- Wikimedia Commons (CC BY-SA 4.0): "Panoramic KA Papandayan.jpg", "Argo Muria + Kereta Panoramic.jpg", "KAI New Gen executive class passenger coaches.jpg"
- Google Street View pano S_53NnNaOCTcCpduVxHzOg (2024-05) dan uVMM6fX2v4URb12VXZUkTw (2026). Visual reference saja.
