# Phase R2: Verification + Cinematic Slice Finalization (JPL 162, Jl. Braga)

Tanggal: 2026-10-03. Baseline: `R1_reference_report.md` + `r1_references.json` (tidak diubah).
Referensi baru: `r2_references.json`. Ukuran jalan: `road_measurement_report.md`.
Status: **R2 selesai, menunggu approval untuk R3 (blockout/geometry)**. Tidak ada mesh, tekstur, material, animasi, Lua, FBX, atau KN5 yang dibuat.

Keputusan user selama R2 (2026-10-03): **satu train asset saja (hero/scenery train)**. Pilih satu konfigurasi paling cocok. Tidak perlu mewakili semua layanan KA di Bandung. Akibatnya, Turangga dan semua arah westbound tidak dimodelkan.

---

## Konflik dengan R1 (didokumentasikan, tidak diganti diam-diam)

| # | R1 | R2 (temuan baru) | Sumber R2 | Keputusan |
|---|---|---|---|---|
| C1 | "Boom di kedua kerb sisi selatan" | Semua perangkat (boom, lampu, crossbuck, speaker, STOP) ada di **sisi UTARA rel**, satu set per kerb. Sisi selatan tidak punya boom. Boom yang terlihat di foto selatan adalah boom utara di seberang rel. | SV `1rXeyhWLu9iJRJzXv-oChQ` (2024-05, close-up ke NW/NE) dan SV `T2EWMURL8IY4fT6ymKwocA` (2026) | **Pakai R2** (confidence high, 2 pano 2 tahun berbeda). Masuk akal karena jalan satu arah ke selatan: hanya arus dari utara yang perlu ditutup. |
| C2 | Formasi: `CC206, K1×4, M1, K1×3, PANORAMIC, P` (panoramic kedua dari belakang, P paling belakang). Sumber sekunder, arah tidak disebut | KA 10 (Bandung→Surabaya, arah **timur**, 2026-08-31): `CC206 13 29, P, PANORAMIC, K1…` (P dan panoramic di **depan**) | Commons `C61329ArgoWilis.jpg` (CC0, caption "KA 10 Argo Wilis") | Konsisten jika R1 adalah urutan arah sebaliknya (KA 9). Untuk hero eastbound **pakai urutan R2**. |
| C3 | — | KA 10 2026-05-03 di Cicalengka: `CC206 13 62, P stainless, K1 stainless…`. **Tidak ada panoramic** di belakang P. | Commons `Argo Wilis Passes Through Cicalengka Paddy Fields.jpg` (NFarras) | Formasi/orientasi rangkaian **berubah antar hari**. Hero mengikuti satu tanggal (2026-08-31). Lihat A. |
| C4 | Jadwal KA 10: 07:35 atau 07:45 | Sumber ketiga: 07:40. Tiket.com dan keretaapikita (perubahan 1 Mei 2026): 07:45. Dealls ("Gapeka 2026") dan detik (Feb 2026): 07:35 | Lihat L | Belum ada sumber resmi. **Station time = REFERENCE_REQUIRED**. Real schedule hanya informatif. |

---

## A. Train consist verification

| Field | KA 10 Argo Wilis Panoramic (HERO) |
|---|---|
| TRAIN_SERVICE | KA 10 Argo Wilis, Bandung → Surabaya Gubeng, panoramic reguler |
| LOCOMOTIVE | CC206 (GE CM20EMP). Unit di foto acuan: CC 206 13 29 (Dipo Induk SDT) |
| CAR_TYPES | P (pembangkit/bagasi, stainless), PANORAMIC (light steel, cat navy), K1 eksekutif Stainless Steel New Generation, M1 (kereta makan) |
| CAR_COUNT_IF_VERIFIABLE | **CONSIST_REFERENCE_REQUIRED**. Foto hanya menunjukkan 3 kendaraan depan + ±4 K1. Jumlah total dari sumber sekunder: 7 K1 + 1 M1 + 1 PANORAMIC + 1 P = 10 kereta + lokomotif |
| PANORAMIC_POSITION | Kendaraan ke-3: loko, P, **PANORAMIC** (terverifikasi foto 2026-08-31) |
| POWER_CAR_POSITION | Langsung di belakang lokomotif (terverifikasi foto 2026-08-31) |
| END_OF_TRAIN | **CONSIST_REFERENCE_REQUIRED**. Menurut sumber sekunder (dibalik) ekornya K1 biasa dengan ujung gangway tertutup + lampu ekor. Belum ada foto ekor KA 10 |
| DIRECTION | Eastbound (bearing ≈ 97°) di JPL 162, ±1,5 menit setelah berangkat dari Bandung |
| REFERENCE_DATE | 2026-08-31 (formasi depan) |
| SOURCE | Commons `File:C61329ArgoWilis.jpg` (Ghazy2007, CC0) |
| CONFIDENCE | depan (loko–P–panoramic): **medium-high** (1 foto bertanggal + caption nomor KA). Sisa rangkaian: **low** (sekunder) |

**HERO_TRAIN (REALISTIC_CONSIST, eastbound):**

```
[CC206] [P] [PANORAMIC] [K1] [K1] [K1] [M1] [K1] [K1] [K1] [K1]   → arah gerak: timur
 verified ─────────────┘ └──────── secondary source (CONSIST_REFERENCE_REQUIRED) ────────┘
```

Panjang: 15,85 + 10 × 20,92 ≈ **225 m**.

Catatan penting:
- Di formasi ini panoramic **tidak** di paling belakang. Brief awal (panoramic paling belakang) sudah digantikan oleh hasil riset.
- Shot "panoramic lewat kamera" tetap bisa dibuat: panoramic lewat ±4 detik setelah lokomotif.
- Hanya satu orientasi yang dimodelkan. Westbound (KA 9) punya urutan terbalik. **Tidak dipakai** karena satu asset saja.

**Turangga:** tidak diverifikasi lebih lanjut (di luar scope keputusan "satu train"). Info: Turangga dan Argo Wilis berbagi set SS NG yang sama (sistem swap), jadi secara visual setnya sama.

### Sistem konfigurasi

Konfigurasi nantinya berupa daftar kendaraan per consist:
- `REALISTIC_CONSIST`: satu-satunya yang dibuat di R3+.
- `CINEMATIC_CONSIST`: **tidak dibuat**. Hanya dibuat kalau Anda minta. Wajib label `CINEMATIC` dan bukan representasi formasi nyata.

Tiap kereta dirangkai dari daftar ini, jadi menukar urutan cukup ubah data, tanpa model baru.

## B. Locomotive verification

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Kelas | CC206 (GE CM20EMP), Co-Co | R1 + 4 foto Commons 2026 | high |
| Dimensi | 15.849 × 2.743 × 3.695 mm | sekunder (R1) | medium |
| Livery hero | Kabin putih, front bawah merah, logo KAI di nose. Sisi long hood: band oranye + biru, tulisan "DIPO INDUK SDT", nomor di plat hitam di sisi kabin | Commons C61329ArgoWilis.jpg (2026-08-31) | medium-high |
| Variasi lain | CC 206 13 62 (2026-05) livery sama. CC 206 13 96 (2026-01) memakai stiker tematik Natal di nose. Livery tematik diabaikan | Commons | — |
| Lampu | 2 headlight sealed-beam di atas kabin + 2 lampu bawah di bumper + deret 8 lampu kecil berwarna (indikator) | foto 2026 | high |

**Penting:** lokomotif ditarik dengan kabin di depan (short hood depan) di semua foto KA 10.

## C. Panoramic position

- KA 10 2026-08-31: kendaraan ke-3 (loko → P → PANORAMIC). **Terverifikasi**.
- KA 10 2026-05-03: tidak terlihat di depan. Posisinya hari itu **unknown**.
- Kesimpulan: posisi bergantung tanggal/orientasi set. Hero memakai 2026-08-31.

Detail eksterior panoramic (R1, foto 2025-05-31) tetap berlaku: cat navy gelap, pita atap putih, garis emas di bawah jendela, 6 jendela besar per sisi, strip kaca + sunroof di atap, gangway biasa di kedua ujung.

## D. Power car verification

- Foto 2026-08-31: P **stainless** dengan pintu oranye, garis oranye di bawah, ikon sepeda (ruang bagasi sepeda), simbol petir (pembangkit), 2 grill louver besar, 1 jendela kecil.
- Livery garis oranye ini milik **generasi stainless 2018**, bukan NG. Jadi KAI nyata memakai P generasi lama di rangkaian NG. **Ini tetap dimodelkan sesuai foto**, karena memang formasi nyata.
- Foto 2026-05-03 juga menunjukkan P stainless di belakang loko. Detailnya tidak terbaca (jauh).
- Dimensi P: **REFERENCE_REQUIRED**. Asumsi panjang 20,92 m seperti K1 sampai ada sumber.

## E. Stainless car verification (K1 SS New Generation)

| Item | Nilai | Sumber | Confidence |
|---|---|---|---|
| Spesifikasi | R1 (INKA): 20.920 × 2.990 mm, pusat bogie 14.000 mm, atap+AC 3.815 mm, pintu geser elektrik, gangway bellows, bogie TB1014 | INKA | high |
| Dipakai KA 10 | Ya, sejak 2025-12-01 | Kompas, KAI (tiktok @kai121_ 2025-11-28) | high |
| Livery polos | Stainless polos + pita merah/magenta tipis di jendela. Terlihat kotor/kusam di foto 2026-01-18 | Commons `KA Argo Wilis Stainless Steel New Generation.jpg` | medium |
| Livery tematik | 2026-01 Natal (merah), 2026-03 Idul Fitri (warna-warni), 2026-08 merah-putih bergelombang (kemungkinan HUT RI) | Commons 2026 | high (sementara) |

**Konflik livery (perlu keputusan Anda):**
- Foto formasi acuan (2026-08-31) memakai wrap tematik merah. Artwork lengkapnya tidak terdokumentasi, jadi tidak bisa direproduksi akurat.
- **Rekomendasi:** formasi dari 2026-08-31 + livery K1 polos dari foto KA 10 2026-01-18. Keduanya layanan dan tipe set yang sama, dan livery polos adalah kondisi default di luar periode tema.
- Ini kombinasi dua tanggal. Ditandai `LIVERY_REFERENCE_DATE=2026-01-18`, `CONSIST_REFERENCE_DATE=2026-08-31`.
- Kalau tidak setuju: livery K1 = **REFERENCE_REQUIRED** sampai ada foto polos dengan P + panoramic dalam satu frame.

Kereta makan M1 SS NG: **REFERENCE_REQUIRED** (belum ada foto).

## F. Crossing verification (JPL 162)

Sumber utama: SV `T2EWMURL8IY4fT6ymKwocA` (2026, 14 m utara rel) dan SV `1rXeyhWLu9iJRJzXv-oChQ` (2024-05, 11 m selatan rel). Kedua tahun cocok, jadi layout dianggap stabil 2024–2026.

| Elemen | Temuan | Confidence |
|---|---|---|
| Lokasi perangkat | 2 tiang, di **kerb barat dan kerb timur, sisi utara rel**, ±1 m di belakang kerb, di atas **plinth bata merah** rendah | high |
| PALANG (boom) | 1 boom per tiang (2 total). Merah-putih berselang, ujung atas merah. Saat idle tegak vertikal. Panjang estimasi ≈ ½ lebar jalan + 1 m ≈ **6–7,5 m** (REFERENCE_REQUIRED). Penampang kotak/tabung ±12–15 cm (estimasi) | bentuk/warna high, ukuran low |
| Pivot / mekanisme | Kotak mekanisme abu-abu gelap di dasar boom, tinggi pivot ±1,0–1,2 m. Boom berputar di bidang tegak lurus jalan, turun ke arah tengah jalan | medium |
| WARNING LIGHT | 2 lampu bulat per tiang, berdampingan horizontal, di bawah crossbuck. Housing hitam, hood/visor hitam, diameter ±30 cm (estimasi). Menghadap utara (arus datang). Warna merah | medium |
| CROSSBUCK | **X ganda** bertumpuk (2 tanda X = 2 jalur rel), kuning-oranye dengan tepi merah, di atas lampu. Tanpa tulisan terbaca | high (bentuk), medium (warna) |
| BELL | **Speaker horn elektronik** putih bulat di puncak tiang, di atas crossbuck. Tidak ada lonceng mekanis terlihat | medium |
| TIANG | Tiang kuning (oranye-kuning) + base hitam | medium |
| Bollard | ±8–10 tiang pendek belang kuning-hitam (±0,8–1,0 m) mengelilingi plinth tiap tiang. Bollard tambahan + tiang biru-putih di sepanjang tepi rel | high |
| STOP | Oktagon merah, border putih, **hanya di tiang barat**. Plat kecil putih di bawahnya "Tengok Kiri Tengok Kanan" | high |
| Papan lain | Papan kuning besar "KURANGI KECEPATAN / HATI HATI / LINTASAN KERETA API" + strip biru Jasa Raharja + logo KAI (barat, di belakang trotoar). Papan putih "PERHATIAN" teks merah (barat) | high (teks dibaca dari SV 2026) |
| Rumah jaga | NE: rumah putih kecil dengan **atap bertingkat gaya pagoda**, genteng gelap (OSM "JPL Jalan Braga"). SE: "JPL 162" (crossing_box), bentuk REFERENCE_REQUIRED | NE medium, SE low |
| Marka | Stop line putih melintang penuh ±6–8 m utara rel + garis putih memanjang pendek. Lane dashes putih. Jalur sepeda hijau dengan simbol sepeda | medium |
| Kerb | Cat hitam-putih | high |
| Permukaan crossing | Aspal rata dengan rel (flangeway terlihat). Tidak ada panel karet/beton | medium |
| Rel | Double track, 1067 mm, bantalan beton (OSM). Jarak bantalan standar 600 mm (PM 60/2012, sekunder). Ballast abu, rumput/gulma tinggi di antara jalur dan di bahu | high/medium |
| Posisi rel vs jalan | Rel ±83° terhadap Braga. Track selatan Y≈647, utara Y≈651 (spasi 3,5 m OSM, REFERENCE_REQUIRED) | medium |

**Masih REFERENCE_REQUIRED:**
- panjang boom
- tinggi pivot
- diameter lampu
- bentuk rumah jaga SE
- cara kerja ujung boom (ada skirt/rantai atau tidak)
- pola flash (bergantian atau bersamaan)
- jarak rel sebenarnya

Butuh foto dekat saat palang **turun** (video legal / rekaman sendiri).

## G. Road measurements

Lihat `road_measurement_report.md`. Ringkasan:

| Item | Nilai | Confidence |
|---|---|---|
| Arah | Satu arah ke selatan, 3 lajur + jalur sepeda | high |
| Curb-to-curb selatan | ≈ 11,0 m | low-medium |
| Curb-to-curb utara | ≈ 14,5 m | low (kanopi pohon) |
| Di crossing | REFERENCE_REQUIRED | — |
| Viaduct | ±10 m selatan rel | high |
| Split Braga/Lembong | 88 m | high |
| Perintis Kemerdekaan | 120 m | high |

Diskrepansi utara/selatan **tidak dipilih diam-diam**. Perlu ukur di Google Earth Pro, metode sama seperti M001 Asia Afrika.

## H. Cinematic slice boundary

Koordinat lokal project (m):

| Zona | Area | Isi | Detail |
|---|---|---|---|
| **CINEMATIC_CORE** | X -30…+30, Y 600…720 (60 × 120 m) | jalan, trotoar, crossing lengkap, rel ±30 m, deret bangunan pertama (BJB Syariah, Bank Indonesia (pagar + fasad), Bank Mandiri, gedung kuning SE, 2 rumah jaga), street furniture, pohon, kabel | HIGH |
| **CINEMATIC_BACKGROUND** | X -80…+80, Y 550…780, ditambah **koridor rel** X -350…+350 × ±15 m dari as rel | massing bangunan lapis 2, Braga sampai split Lembong, mulut Viaduct dan Perintis Kemerdekaan, rel + ballast + pagar + pohon sepanjang koridor (tempat kereta muncul/hilang) | MEDIUM/LOW |
| **OUT_OF_SCOPE** | di luar area di atas | Braga selatan Y < 550 (cukup backdrop card/massing di ujung pandang CAMERA_06), Stasiun Bandung, Asia Afrika, jalan lain, interior bangunan | tidak dibuat |

Alasan koridor ±350 m:
- Kereta 225 m harus bisa muncul dan hilang **di luar pandangan kamera**.
- Spawn: muka loko di X -350 (tertutup Bank Mandiri/pohon dari CAMERA_01/02).
- Despawn: ekor melewati X +350.

## I. Camera plan

Player arah selatan, berhenti di stop line (Y≈658). Kereta eastbound di **track utara** (lebih dekat ke player) bergerak dari kanan ke kiri dari sudut pandang player. Track per arah: medium confidence, lihat Q.

| Kamera | Posisi (X, Y, tinggi) | Arah | FOV | HIGH | MEDIUM | LOW |
|---|---|---|---|---|---|---|
| CAMERA_01 PLAYER_APPROACH | (-3, 700, 1.2) tepi trotoar barat | S (≈175°) | 35° (tele, kompresi jarak ke crossing) | aspal Y 640–700, kedua tiang crossing, boom, papan kuning, planter + bola batu, lampu Braga | BJB Syariah, pagar BI, gedung kuning SE | Bank Mandiri, Braga selatan |
| CAMERA_02 CROSSING_STATIC | (-9, 662, 1.6) trotoar NW di belakang tiang barat | ESE (≈110°) | 50° | tiang barat (belakang) + tiang timur (depan), rumah jaga NE pagoda, plat crossing, rel, bollard | Bank Indonesia, gedung kuning | pohon/latar timur |
| CAMERA_03 TRAIN_SIDE_PASS | (-6, 638, 1.0) mulut Viaduct, selatan rel | N-NE (≈20°) | 40° | kereta LOD0 (sisi, bogie, pintu, panoramic), boom turun dari belakang, rel + ballast | BJB Syariah, BI | langit/pohon |
| CAMERA_04 TRAIN_REAR | (14, 663, 1.5) dekat rumah jaga NE | E sepanjang rel (≈97°) | 30° | rel 0–60 m, kereta terakhir (ekor + lampu ekor) | rel/pohon 60–200 m | > 200 m |
| CAMERA_05 ROAD_ESTABLISHING | (35, 715, 10) sudut BI, elevated | SW (≈225°) | 55° | area crossing | semua bangunan core, tiang listrik + kabel, pohon | Braga selatan, Viaduct |
| CAMERA_06 BRAGA_DIRECTION | chase/static (2, 668, 1.3) | S (180°) | 45° | aspal Y 560–650, Bank Mandiri depan, gedung kuning SE, lampu | Imperial, deret Y 570–600 | Braga Y < 550 (backdrop) |

Tidak ada animasi kamera di R2. Posisi divalidasi di R3 dengan render dari pose kamera.

## J. Final object list

P0 = wajib, P1 = penting, P2 = opsional, P3 = latar saja. Detail H/M/L.

| OBJECT_NAME | CATEGORY | PRIORITY | DETAIL | SOURCE | REF_DATE | CONF | NOTES |
|---|---|---|---|---|---|---|---|
| ROAD_BRAGA_CORE (Y 600–720) | ROAD | P0 | H | OSM 4569035/1211325656 + Esri + SV | 2026 | med | lebar REFERENCE_REQUIRED utara |
| ROAD_BRAGA_SOUTH (Y 550–600) | ROAD | P1 | M | OSM | 2026 | med | sampai split Lembong |
| ROAD_VIADUCT_MOUTH | ROAD | P2 | M | OSM 426568580 | 2026 | high | 20 m pertama saja |
| ROAD_PERINTIS_MOUTH | ROAD | P3 | L | OSM 4623315 | 2026 | high | mulut junction |
| ROAD_MARKINGS (stop line, dashes, bike lane hijau, simbol) | ROAD | P0 | H | SV 2024/2026 | 2026 | med | posisi stop line diukur |
| CROSSING_SURFACE (aspal + flangeway) | RAILWAY | P0 | H | SV 2024-05 | 2024 | med | |
| SIDEWALK_W / SIDEWALK_E + kerb hitam-putih | ROAD | P0 | H | SV + Esri | 2026 | med | reuse sidewalk_generator + curb_painted |
| TRACK_N / TRACK_S (rail, sleeper 600 mm, ballast) core | RAILWAY | P0 | H | OSM 321027467/551797191, PM 60/2012 | 2026 | med | spasi REFERENCE_REQUIRED |
| TRACK_CORRIDOR (X ±350) | RAILWAY | P1 | L | OSM | 2026 | high | bantalan jadi tekstur > 120 m |
| TRACK_EDGE_BOLLARDS + tiang biru-putih | CROSSING | P1 | M | SV | 2026 | high | instanced |
| CROSSING_POST_W (tiang, crossbuck X ganda, 2 lampu, speaker, mekanisme, boom, plinth, bollard, STOP) | CROSSING | P0 | H | SV 2026 | 2026 | med | animasi: boom + lampu |
| CROSSING_POST_E (sama, tanpa STOP) | CROSSING | P0 | H | SV 2026 | 2026 | med | |
| GUARD_HOUSE_NE (pagoda roof) | BUILDING | P0 | H | SV 2026 + OSM 1511658239 | 2026 | med | terlihat CAMERA_02/04 |
| GUARD_HOUSE_SE (JPL 162) | BUILDING | P1 | M | OSM 1511658238 | 2026 | low | bentuk REFERENCE_REQUIRED |
| SIGN_KURANGI_KECEPATAN (Jasa Raharja/KAI) | SIGNAGE | P0 | H | SV 2026 | 2026 | high | teks terbaca, buat ulang procedural (bukan foto SV) |
| SIGN_PERHATIAN | SIGNAGE | P2 | M | SV 2026 | 2026 | med | teks kecil tidak terbaca, REFERENCE_REQUIRED |
| SIGN_TENGOK_KIRI_KANAN | SIGNAGE | P1 | H | SV 2026 | 2026 | med | |
| BANK_INDONESIA (OSM 32388795, 8 lt) | LANDMARK | P1 | M (pagar/gerbang H) | OSM + SV | 2026 | med | fasad sejauh terlihat CAMERA_05 |
| BANK_BJB_SYARIAH (OSM 513325729) | BUILDING | P1 | M | OSM + SV | 2026 | low | |
| BANK_MANDIRI (OSM 119880915, 5 lt, fasad putih) | BUILDING | P0 | H (fasad timur) | OSM + SV 2026 | 2026 | med | latar CAMERA_01/06 |
| BUILDING_SE_YELLOW (OSM 513325730) | BUILDING | P0 | H | SV 2026 | 2026 | med | gedung kuning 3 lantai, atap datar overhang |
| BUILDINGS_ROW_S (OSM 519673105–110, 194735559, Imperial) | BUILDING | P2 | M/L | OSM | 2026 | low | |
| BUILDINGS_BACKGROUND | BUILDING | P3 | L | OSM | 2026 | low | massing |
| STREET_LAMP_BRAGA (keranjang bunga) | STREET_FURNITURE | P0 | H | SV + asset lama | 2026 | high | reuse `build_lamp_braga` |
| STONE_SPHERES, RAISED_PLANTERS | STREET_FURNITURE | P0 | H | SV 2026 | 2026 | high | reuse asset_street_furniture |
| SIGN_GANTRY_N (portal baja ±45 m utara) | STREET_FURNITURE | P2 | M | SV 2026 | 2026 | med | |
| KAKI_LIMA_CARTS + tarp biru | STREET_FURNITURE | P2 | M | SV 2024 | 2024 | med | statis, opsional |
| ATM_MANDIRI_PYLON | SIGNAGE | P2 | M | SV 2024 + OSM | 2024 | med | logo: izin per-file seperti sebelumnya |
| UTILITY_POLES + kabel udara padat | UTILITY | P1 | M | SV 2024/2026 | 2026 | med | kabel = elemen kuat di frame |
| TREES_CORE (beringin besar di kedua sisi rel) | VEGETATION | P0 | H | SV + Esri (kanopi) | 2026 | med | reuse tree_generator |
| GRASS_TRACKSIDE | VEGETATION | P1 | M | SV 2024 | 2024 | high | |
| HERO_TRAIN: CC206 | TRAIN | P0 | H | Commons 2026-08-31 | 2026-08 | med-high | |
| HERO_TRAIN: P (stainless 2018-gen) | TRAIN | P0 | H | Commons 2026-08-31 | 2026-08 | med | dimensi REFERENCE_REQUIRED |
| HERO_TRAIN: PANORAMIC | TRAIN | P0 | H | Wikipedia + Commons 2025/2026 | 2026-08 | med | |
| HERO_TRAIN: K1 SS NG (instanced ×7) | TRAIN | P0 | H | INKA + Commons 2026-01 | 2026-01 | med | livery: lihat E |
| HERO_TRAIN: M1 | TRAIN | P1 | M | — | — | low | REFERENCE_REQUIRED |
| CAMERA_01…06 | CAMERA | P0 | — | plan I | — | — | |

Dibuang dari R1 (scope): pedestrian, traffic AI, train kedua, westbound consist, interior bangunan.

## K. Train system architecture (final, belum implement)

```
TRAIN_SCHEDULE (data: entri REAL info-only + CINEMATIC_TEST aktif)
      ↓ pilih entri aktif: t_cross (jam sim saat muka loko di crossing)
SIMULATION_TIME   ac.getSim().timeTotalSeconds  (detik dari tengah malam, pecahan)
      ↓ τ = t_now − t_cross  (wrap 24 jam)
TRAIN_CONTROLLER  s_front(τ) = profil kecepatan analitik (fungsi murni τ)
      ↓
TRAIN_PATH        polyline track utara (OSM, di-smooth) → posisi + tangen tiap pusat bogie
      ↓            body = antara 2 bogie (14 m), offset kendaraan dari daftar consist
APPROACH_TRIGGER  s_front ≥ -L_warn            (jarak di path, bukan collider)
      ↓
CROSSING_CONTROLLER  state = f(s_front, s_tail, cars_under_boom)
      ↓
WARNING → BARRIER_CLOSE → CLOSED → TRAIN_PASS → TRAIN_CLEAR (s_tail > +12 m, +5 s) → BARRIER_OPEN → IDLE
```

Prinsip:

1. **Deterministik.** Posisi kereta dan state crossing = fungsi murni (τ, consist, path). Tidak ada state yang menumpuk, tidak ada random. Jam sim yang sama selalu memberi posisi yang sama.
2. **Satu clock.** Hanya `timeTotalSeconds` (field ada di SDK CSP 0.2.11: "Number of seconds from midnight, not rounded"). `timeHours/Minutes/Seconds` dibulatkan, jadi tidak dipakai untuk posisi.
3. **Time multiplier.** Jika `timeMultiplier ≠ 1`, kereta bergerak secepat jam sim. Untuk film: **timeMultiplier = 1** (didokumentasikan sebagai syarat Mode A).
   - Opsi R3: saat ≠ 1, event dijalankan dalam detik nyata sejak event mulai. Konsekuensinya tidak deterministik di replay, jadi diberi label.
4. **Boom.** Sudut = fungsi waktu sejak state berubah. Hold kalau ada mobil di bawah boom (`ac.getCar(i).position` vs kotak). Boom tidak pernah menembus mobil.
5. **Buka palang hanya jika ekor clear** (s_tail), bukan karena animasi selesai.
6. **Spawn/despawn** = visibility node saat s di luar [-350, +350]. Tidak ada teleport terlihat.
7. **Profil kecepatan KA 10 (berangkat).**
   - Akselerasi a ≈ 0,15–0,2 m/s² dari ujung peron (X≈-630) sampai v_max 30–40 km/j, lalu konstan.
   - Hasilnya muka loko sampai crossing **85–100 s** setelah berangkat. Ekor clear +20–28 s.
   - Parameter ESTIMATED, bisa diatur. Tidak ada data kecepatan resmi.
8. **Replay.** Apakah `timeTotalSeconds` diputar ulang dengan benar di replay CSP: **belum diverifikasi**, jadi item tes pertama R3. Fallback: simpan τ per frame via replay-data API (cek SDK di R3).

## L. Schedule architecture

```
REAL_SCHEDULE        (informatif, tidak dipakai controller kecuali divalidasi)
  TRAIN_NUMBER  SERVICE      PERIOD                 STATION_TIME (BD)            SOURCE                                         CONFIDENCE
  10            Argo Wilis   GAPEKA 2025 + chg 2026 dep 07:35 | 07:40 | 07:45    detik 2026-02 / jadwalkeretaapi / tiket.com +  low (konflik)
                                                                                 keretaapikita (chg 2026-05-01)

DERIVED_CROSSING_TIME (bukan jadwal nyata)
  KA 10 di JPL 162 ≈ STATION_TIME + 85…100 s   CONFIDENCE low, ASSUMPTION: a=0.15–0.2 m/s², vmax 30–40 km/h, tepat waktu

CINEMATIC_TEST_SCHEDULE   (fiktif, label wajib)
  TEST_ID  SIMULATION_TIME (muka loko di crossing)  TRAIN       DIRECTION  ENABLED
  T01      07:37:00                                 HERO_TRAIN  EAST       1   ; pagi, matahari dari timur, dekat waktu nyata KA 10
  T02      09:30:00                                 HERO_TRAIN  EAST       1   ; tengah pagi, cahaya netral (tes)
  T03      17:20:00                                 HERO_TRAIN  EAST       1   ; golden hour (fiktif)
  T04      18:45:00                                 HERO_TRAIN  EAST       1   ; malam: headlight + lampu crossing (fiktif)
```

Satu asset, jadi semua entri test = HERO_TRAIN eastbound. Westbound tidak tersedia, karena urutan consist akan salah.

Mode B (CINEMATIC_TRIGGER): hotkey → `t_cross = now + T_lead`. Tetap memakai fungsi murni yang sama.

## M. Real vs cinematic schedule

- **STATION TIME ≠ CROSSING TIME.** "Berangkat Bandung 07:35" bukan "lewat JPL 162 pukul 07:35".
- Real schedule hanya punya station time, dan sumbernya konflik (07:35 / 07:40 / 07:45). Tidak ada sumber resmi KAI yang bisa dibuka tanpa aplikasi.
- Crossing time hanya bisa **diturunkan** (L). Diberi label DERIVED, low confidence.
- Controller **hanya menjalankan CINEMATIC_TEST_SCHEDULE**. Tidak ada entri yang diklaim sebagai jadwal nyata.
- Verifikasi Access by KAI: **REFERENCE_REQUIRED** (Anda bisa cek di aplikasi). Sesudah itu T01 boleh digeser ke DERIVED time dengan label `DERIVED_FROM_REAL`.

## N. Track structure decision

Ditetapkan: **track AC terpisah `bandung_braga_crossing`**. Map Asia Afrika tidak diubah.

| Item | Nilai |
|---|---|
| ORIGIN | lat -6.921, lon 107.609, ele 700 m (**identik** dengan `data/project.json` Asia Afrika) |
| COORDINATE_SYSTEM | Transverse Mercator lokal di origin, k0 = 1. Blender X = Timur, Y = Utara, Z = elevasi − 700 m |
| SCALE | 1 unit = 1 m |
| REFERENCE_POINT | JPL 162, node OSM 2628273466 (track utara) = lokal (0.0, 650.6) |
| Alignment | Origin sama, jadi kedua track bisa ditumpuk tanpa transform |
| Pipeline | Reuse modul `scripts/` (road, sidewalk, junction, facade, tree, material, export). Config sendiri (`project_braga.json` di R3) dengan AOI di H |

Catatan: track AC memakai origin lokal (0,0,0) sendiri di KN5. Dengan origin sama, slice berada ±650 m dari 0 di KN5. Itu aman untuk float32 (presisi ±0,1 mm). Recentering di export tidak diperlukan.

## O. Blender collection plan

Hanya dokumentasi, belum dibuat:

```
BANDUNG_BRAGA_CROSSING
├── ROAD              ROAD_BRAGA_*, ROAD_MARKINGS, CROSSING_SURFACE
├── SIDEWALK          SIDEWALK_W/E, kerb
├── BUILDINGS_HIGH    BANK_MANDIRI, BUILDING_SE_YELLOW, GUARD_HOUSE_NE
├── BUILDINGS_MEDIUM  BANK_BJB_SYARIAH, GUARD_HOUSE_SE, BUILDINGS_ROW_S
├── BUILDINGS_LOW     BUILDINGS_BACKGROUND, Braga backdrop
├── LANDMARKS         BANK_INDONESIA
├── STREET_FURNITURE  lamp_braga, spheres, planters, gantry, carts
├── SIGNS             STOP, Tengok Kiri, Kurangi Kecepatan, Perhatian, ATM
├── VEGETATION        TREES_CORE, GRASS_TRACKSIDE
├── UTILITY           poles, wires
├── RAILWAY
│   ├── TRACK         TRACK_N, TRACK_S, TRACK_CORRIDOR, sleepers (instanced), ballast
│   ├── CROSSING      CROSSING_SURFACE plate, TRACK_EDGE_BOLLARDS, plinths
│   ├── SIGNALS       WARNING_LIGHT_W_L/R, WARNING_LIGHT_E_L/R, CROSSBUCK_W/E, WARNING_BELL_W/E (speaker)
│   └── BARRIERS      CROSSING_GATE_W, CROSSING_GATE_E (pivot di engsel mekanisme)
├── TRAIN
│   ├── LOCOMOTIVE    TRAIN_LOCO_CC206 (+ bogie ×2)
│   ├── PASSENGER_CARS TRAIN_K1 (1 mesh, instanced ×7), TRAIN_M1
│   ├── PANORAMIC     TRAIN_PANORAMIC
│   ├── POWER_CAR     TRAIN_P
│   └── LOD           *_LOD1, *_LOD2
├── ANIMATION         TRAIN_PATH_N (empty/curve), pivots, trigger markers
├── CINEMATIC_CAMERAS CAMERA_01…06
└── COLLISION         1ROAD, 1SIDEWALK, 1KERB, invisible walls
```

Kereta R3: urutan vehicle diambil dari data consist, bukan di-hardcode di Blender.

## P. Performance budget

Basis: RTX 2060 6 GB, i5-2400 (4C/4T Sandy Bridge 3,1 GHz), 8 GB DDR3, target 60 fps (16,7 ms).

| Target | Nilai | Alasan teknis |
|---|---|---|
| Bottleneck | **CPU / draw call** | AC (DX11) submit draw call dari satu render thread. Sandy Bridge lemah di sini. CSP menambah pass (shadow cascade, reflection cubemap), jadi satu objek bisa digambar 3–5×. |
| MAX_SCENE_OBJECTS (draw calls terlihat, main pass) | **≤ 800** | Dengan multiplier pass ±3–4×, total ≈ 2.500–3.000 submit/frame. Itu batas aman untuk CPU ini. Merge per cell 80 m seperti export Asia Afrika. |
| Node animasi | ≤ 50 | 11 body + 22 bogie + 2 boom + 4 lampu + 2 speaker. Tiap node animasi = draw call terpisah yang tidak bisa di-merge. |
| TARGET_TRIANGLES (terlihat, main pass) | **≤ 900k** | RTX 2060 kuat di geometri. Yang mahal adalah shadow pass yang menggambar ulang geometri. Asia Afrika (~1,08M sebelum merge) jadi pembanding atas. |
| TRAIN_TRIANGLE_BUDGET | LOD0 total **≤ 230k**: CC206 35k, P 15k, PANORAMIC 20k (interior terlihat lewat kaca), K1 12k (instanced ×7 = 84k), M1 14k, bogie 2,5k × 22 = 55k | Di LOD0 (≤ 60 m) paling banyak 3–4 kendaraan terlihat, jadi efektif ±80k. Instancing K1 memotong memori, bukan draw call. |
| BUILDING_TRIANGLE_BUDGET | HIGH ≤ 25k × 4 = 100k; MEDIUM ≤ 5k × ~10 = 50k; LOW ≤ 500 × ~40 = 20k → **≤ 170k** | Hanya fasad yang terlihat kamera yang di-detail. Sisi belakang = box. |
| Vegetasi | ≤ 150k (alpha cards, generator lama) | Pohon besar mendominasi frame. Alpha overdraw lebih mahal di GPU daripada jumlah tris. |
| Road/rail/props | ≤ 150k | Bantalan instanced. Bantalan > 120 m diganti tekstur. |
| TEXTURE_RESOLUTION | Train: 1 atlas livery/decal **2048²** + detail tiling stainless **1024²** (normal + roughness). Crossing: atlas **1024²**. Bangunan HIGH: 1024² per fasad atau reuse tiling. **Tidak ada 4K** | VRAM: AC + CSP + mobil ±2,5–3 GB. Budget track ≤ 600 MB (DXT/BC). Body K1 21 m pada 2048 px ≈ 1 cm/px. Detail lebih halus dari tiling map, bukan resolusi atlas. |
| LOD_DISTANCES | Train: LOD0 ≤ **60 m**, LOD1 ≤ **200 m**, LOD2 ≤ 400 m (lalu despawn). Bangunan HIGH ≤ 120 m. Crossing hardware LOD0 ≤ 50 m | 1080p, vFOV 50°: detail 5 cm (pegangan pintu) = 1 px di ≈ 58 m, jadi LOD0 sampai 60 m. Body 3,8 m = 22 px di 200 m (LOD1 cukup). Kusen jendela 10 cm = 1 px di ≈ 116 m. |
| COLLISION_COMPLEXITY | 1ROAD ≤ 5k tris (plat crossing = bagian 1ROAD, rel flush). 1SIDEWALK/1KERB ≤ 3k. Dinding invisible = box per blok. **Kereta & boom: tanpa physics** | Fisika AC raycast tiap roda tiap step (333 Hz), jadi mesh fisik harus sederhana. Kereta sinematik tidak boleh ditabrak (sesuai brief). |
| Lua | ≤ 0,3 ms/frame | Posisi analitik, tanpa raycast, tanpa alokasi per frame. |
| KN5 / RAM | KN5 ≤ 250 MB | 8 GB RAM sistem dibagi dengan OS + AC + CSP. |

## Q. Unresolved references

1. **CONSIST_REFERENCE_REQUIRED:** jumlah dan urutan kendaraan setelah panoramic, serta ekor KA 10. Butuh 1 video/foto KA 10 lewat penuh (2026).
2. **Livery K1:** setujui rekomendasi E (polos dari 2026-01-18) atau minta referensi lain.
3. **M1** (kereta makan SS NG) dan **dimensi P**.
4. **Track per arah:** eastbound di track utara (jalan kiri, standar KAI). Tag OSM `bidirectional=signals` membuatnya belum pasti.
5. **Crossing:** panjang boom, tinggi pivot, diameter lampu, pola flash, suara speaker, dan durasi warning nyata. Butuh video saat palang turun.
6. **Rumah jaga SE** (JPL 162).
7. **Lebar jalan** di crossing dan di utara, spasi rel, posisi stop line. Ukur di Google Earth Pro.
8. **Jadwal KA 10:** station time resmi (07:35 / 07:40 / 07:45).
9. **Replay CSP:** `timeTotalSeconds` saat replay (tes R3).
10. **Audio:** rekaman legal untuk speaker crossing, klakson CC206, dan rolling.

## R. R2 → R3 recommendation

R3 (blockout/geometry) aman dimulai dengan asumsi berikut. Semua bisa diubah lewat data, tanpa rework model:

1. Config `project_braga.json` (origin sama) + AOI dari H. Build hanya slice.
2. Blockout jalan memakai lebar sementara 11,0 m (selatan) dan REFERENCE_REQUIRED (utara, sementara 13 m). Diganti setelah ukuran Google Earth masuk.
3. Blockout rel dari OSM, spasi 3,5 m sementara (flag).
4. Blockout crossing hardware dari F (boom 6,5 m sementara).
5. Blockout hero train: kotak berukuran nyata (CC206 15,85 m; kereta 20,92 m) dengan urutan dari A. Untuk cek komposisi kamera dan timing, bukan detail.
6. **Tes CSP pertama di R3:** script minimal yang menggerakkan 1 kotak berdasarkan `timeTotalSeconds`. Cek di live dan di replay sebelum membangun sistem penuh.

Blok yang tidak boleh dimulai sebelum referensi masuk: detail eksterior M1, P, ekor kereta, livery K1 final.

**STOP. Menunggu approval untuk PHASE R3 — BLOCKOUT / GEOMETRY.**

---

Sumber (lengkap dengan tanggal di `r2_references.json`):
- Wikimedia Commons:
  - [C61329ArgoWilis.jpg](https://commons.wikimedia.org/wiki/File:C61329ArgoWilis.jpg)
  - [Argo Wilis Passes Through Cicalengka Paddy Fields.jpg](https://commons.wikimedia.org/wiki/File:Argo_Wilis_Passes_Through_Cicalengka_Paddy_Fields.jpg)
  - [KA Argo Wilis Stainless Steel New Generation.jpg](https://commons.wikimedia.org/wiki/File:KA_Argo_Wilis_Stainless_Steel_New_Generation.jpg)
  - [Argo Wilis Lebaran 2026.jpg](https://commons.wikimedia.org/wiki/File:Argo_Wilis_Lebaran_2026.jpg)
  - [Parahyangan Fakultatif New Generation.jpg](https://commons.wikimedia.org/wiki/File:Parahyangan_Fakultatif_New_Generation.jpg)
- [Kompas 2026-06-08 (daftar SS NG, VP Corcomm KAI)](https://www.kompas.com/tren/read/2026/06/08/110000265/daftar-terbaru-ka-yang-pakai-kereta-stainless-steel-new-generation)
- [KAI TikTok 2025-11-28](https://www.tiktok.com/@kai121_/video/7577732653185600776)
- [homerie 2026-09 (Turangga 06:10/17:40)](https://www.homerie.com/2026/09/kereta-api-turangga.html)
- [tiket.com Argo Wilis](https://www.tiket.com/id-id/kereta-api/ka/argo-wilis)
- [dealls.com](https://dealls.com/pengembangan-karir/rute-ka-argo-wilis)
- [jadwalkeretaapi.com](https://jadwalkeretaapi.com/kereta-api-argo-wilis/)
- [PM 60/2012 (pasal.id)](https://pasal.id/peraturan/permen/permenhub-no-pm-60-tahun-2012)
- Google Street View pano `T2EWMURL8IY4fT6ymKwocA` (2026), `1rXeyhWLu9iJRJzXv-oChQ` (2024-05). Visual reference saja.
- Esri World Imagery z19. Hanya pengukuran.
- OpenStreetMap (© kontributor, ODbL)
- CSP SDK lokal `ac_track_script/lib.lua` (0.2.11 build 3465)
