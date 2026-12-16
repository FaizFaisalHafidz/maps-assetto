# Phase R3.1: JPL 162 Crossing Dimension Correction

Tanggal: 2026-10-03. Status: **selesai, menunggu approval eksplisit. R4 belum dimulai.**

Yang tidak dibuat: texture, UV final, material final, animasi, Lua/CSP, KN5, FBX, physics, jadwal.

## Data terverifikasi yang dipakai

| Data | Nilai | Sumber |
|---|---|---|
| Lebar jalan di JPL 162 | **6 m** | ANDAL Elektrifikasi Padalarang–Cicalengka (JPL 162, KM 155+849, Jl. Braga), diberikan user |
| Jumlah gate | **2**, berhadap-hadapan | ANDAL + video JPL 162 (user) |
| Jalan | satu arah | R1/R2 |

## Ringkasan angka

| Item | R3 (lama) | R3.1 (baru) |
|---|---|---|
| Lebar badan jalan di garis engsel | 12,9 m (hasil transisi provisional 11 → 14,5 m) | **6,0 m** (`ROAD_WIDTH_AT_CROSSING`, VERIFIED) |
| Lebar plat crossing | selebar jalan + kedua trotoar (±23 m) | 6,0 + 2 × 0,5 m = 7,0 m (`CROSSING_SURFACE_EXTRA_EACH_SIDE`, PROVISIONAL) |
| Panjang palang | 6,5 m | **3,6 m** (`BARRIER_LENGTH`, `BARRIER_LENGTH_STATUS = PROVISIONAL`) |
| Jarak engsel ke engsel | 15,67 m | **7,44 m** |
| Celah antar ujung palang saat DOWN | 2,67 m (GAP) | **0,24 m** (batas `MAX_TIP_GAP_M` 0,5 m) |
| Engsel ke tepi kerb | — | 0,68 m di belakang kerb, di atas trotoar |
| Tinggi palang saat DOWN | 1,25 m di atas jalan | 1,25 m (pivot 1,1 m + kerb 0,15 m) |
| Puncak palang saat UP | 7,75 m | 4,85 m di atas jalan |

Panjang palang **tidak** dinaikkan ke 7,9 m. Celah tertutup karena jalan di crossing memang 6 m.

Panjang 3,6 m dipilih agar dua palang menutup 6 m jalan dengan celah kecil di tengah. Nilai ini menunggu ukuran foto/video.

## Apa yang diubah

1. **Lebar jalan di crossing.**
   - `width(s)` sekarang = lebar provisional (11 / 14,5 m, **tidak diubah**) yang menyempit ke 6,0 m di zona crossing.
   - Zona penuh 6 m: −6,0 … +5,0 m dari as track 01 (`CROSSING_NARROW_ZONE_FROM_TRACK_01`), diukur tegak lurus rel. Zona ini mencakup plat dan kedua tiang gate.
   - Taper ke lebar provisional sepanjang 8 m (`CROSSING_WIDTH_TAPER_M`). Kedua angka ini PROVISIONAL.
2. **Trotoar.**
   - Tepi luar tetap mengikuti lebar provisional lama, jadi footprint luar tidak berubah.
   - Tepi dalam mengikuti kerb baru. Hasilnya trotoar melebar (bulb-out) di zona crossing.
3. **Plat crossing** = 7 m (jalan 6 m + strip kerb). Di luar plat, ballast dan bantalan sekarang terlihat. Sebelumnya bagian ini tertutup plat selebar trotoar.
4. **Tiang gate** tetap 1,0 m di belakang kerb, sekarang kerb ±3,0 m. Tetap di sisi utara, 3,0 m dari as track 01.
5. **Palang.**
   - Bidang ayun palang sekarang sejajar garis tiang (sejajar rel). Saat DOWN, kedua ujung bertemu di garis yang sama.
   - Pivot tetap di engsel. Rest pose tetap UP. DOWN = rotasi lokal Y +90°.
6. **Bug R3 diperbaiki.** Kotak mekanisme + engsel di R3 ternyata berada di sisi **luar** tiang (menjauhi jalan). Sekarang di sisi jalan, sesuai komentar dan referensi.
7. **Marka lajur/sepeda/tepi** hanya digambar di luar zona 6 m. Tiga lajur + jalur sepeda tidak muat di 6 m. Stop line tetap di 7,0 m (PROVISIONAL), mengikuti lebar jalan di titik itu.
8. **Mulut Jl. Viaduct** diperpanjang sampai tepi jalan baru (yang lebih sempit). Posisi dan ukuran lain tetap.

## Daftar objek yang berubah

Hasil diff otomatis R3 vs R3.1: hash posisi dunia + vertex.

27 berubah, 135 tidak berubah, 0 ditambah, 0 dihapus.

| Objek | Alasan |
|---|---|
| ROAD_BRAGA_NORTH, ROAD_BRAGA_SOUTH | Penyempitan ke 6 m di zona crossing |
| ROAD_MARKINGS, ROAD_BIKE_LANE | Dipotong dari zona 6 m; stop line ikut lebar baru |
| ROAD_VIADUCT_MOUTH | Disambung ke tepi jalan baru |
| CROSSING_SURFACE_JPL162 | Lebar plat 7 m |
| SIDEWALK_NORTH, SIDEWALK_SOUTH | Tepi dalam ikut kerb baru (tepi luar tetap) |
| CROSSING_POLE_WEST/EAST | 1 m di belakang kerb baru |
| CROSSING_CROSSBUCK_*, CROSSING_WARNING_LIGHT_*_L/R, CROSSING_SPEAKER_* | Child tiang, ikut pindah |
| CROSSING_MECHANISM_*, CROSSING_BARRIER_* | Ikut tiang, panjang 3,6 m, sisi mekanisme diperbaiki, bidang ayun sejajar rel |
| SIGN_STOP_WEST | Child tiang barat. Di SV rambu STOP berdiri tepat di samping tiang crossing, jadi ikut pindah |
| RAIL_TRACK_01_SLEEPERS, RAIL_TRACK_02_SLEEPERS | Bantalan di bawah plat dilewati. Plat lebih sempit, jadi bantalan di luar 7 m sekarang dibuat |
| COLLISION_ROAD, COLLISION_SIDEWALK | Disalin dari geometri jalan/trotoar baru |

**Tidak berubah** (diverifikasi oleh diff):
- alignment rel (rails, ballast)
- semua bangunan (footprint + tinggi)
- train (consist, panjang, pose)
- semua kamera
- lampu Braga, bola batu, planter, tiang listrik, pohon
- rumah jaga + kotak SE
- `SIGN_WARNING_BOARD_WEST`: sengaja dipertahankan di posisi dunia R3, sekarang tidak di-parent ke tiang
- ground

## Clearance check (otomatis, `output/braga_crossing/r3_validation.json`)

| # | Cek | Hasil |
|---|---|---|
| 1 | Kedua palang UP: engsel ≥ 2,0 m dari as kedua track; puncak 4,85 m | OK |
| 2 | Kedua palang DOWN: titik 25/50/75/100 % lengan ≥ 2,0 m dari as kedua track | OK |
| 3 | Celah tengah saat DOWN | **0,24 m**, OK (≤ 0,5 m; mobil/motor tidak bisa lewat) |
| 4 | Palang vs rel: jarak minimum lengan DOWN ke kepala rel | 2,07 m (barat 2,11 m, timur 2,07 m), OK |
| 5 | Palang vs trotoar: engsel di belakang kerb dan di atas trotoar; ujung DOWN di atas badan jalan; lengan 1,25 m di atas jalan | OK |
| 6 | Train clearance (semua objek statis, kedua track) + pose blockout tanpa clipping | OK |
| 7 | Origin = `data/project.json` Asia Afrika (−6,921 / 107,609 / 700) | OK |
| 8 | Naming deterministik: tidak ada nama generik atau suffix `.001`; objek wajib lengkap | OK |

Preview:
- `output/braga_crossing/previews/PLAN_CROSSING_UP.png`, `PLAN_CROSSING_DOWN.png` (denah atas zona crossing)
- `output/braga_crossing/previews/CAMERA_01_GATES_DOWN.png` (palang turun dari kamera player)
- File blend: `output/braga_crossing/bandung_braga_crossing_R3_1.blend`. R3 lama tidak lagi di-output.

## Catatan yang tersisa (tidak diubah)

1. Plinth tiang (2,2 m) menonjol ±0,1 m melewati kerb ke arah jalan. Ukuran plinth dan setback 1,0 m sama-sama PROVISIONAL. Perlu foto.
2. Bentuk zona 6 m (−6 … +5 m) dan taper 8 m adalah asumsi. Dari mana jalan mulai menyempit belum terukur.
3. Bidang ayun palang sejajar rel (bukan tegak lurus jalan). Selisihnya ±7°. Perlu dicek di video.

## Parameter PROVISIONAL yang tidak berubah

| Parameter | Nilai |
|---|---|
| ROAD_WIDTH_SOUTH / ROAD_WIDTH_NORTH | 11,0 / 14,5 m (di luar zona crossing) |
| ROAD_WIDTH_TRANSITION_Y | 640–665 |
| ROAD_CENTERLINE_OFFSET_X | 0,0 |
| SIDEWALK_WIDTH_* | W 5 / E 3 m |
| TRACK_CENTER_DISTANCE | 3,5 m |
| STOP_LINE_OFFSET_FROM_TRACK_01 | 7,0 m |
| POLE_OFFSET_FROM_TRACK_01 | 3,0 m |
| POLE_SETBACK_FROM_KERB | 1,0 m |
| PIVOT_HEIGHT, POLE_HEIGHT, MECHANISM_BOX, PLINTH, CROSSBUCK, LIGHT, SPEAKER | proporsi SV |
| STOP_SIGN, WARNING_BOARD | ukuran/posisi |
| BASE_ELEVATION_M | 709 m (datar) |
| Train CONSIST (8 executive), TRAIN_TOTAL_LENGTH | 224,97 m |
| Building heights | levels × 3,5 m |
| Trees, planters, utility poles | posisi/ukuran |

Parameter baru R3.1:
- `ROAD_WIDTH_AT_CROSSING` (VERIFIED)
- `CROSSING_NARROW_ZONE_FROM_TRACK_01`
- `CROSSING_WIDTH_TAPER_M`
- `CROSSING_SURFACE_EXTRA_EACH_SIDE`
- `BARRIER_LENGTH` + `BARRIER_LENGTH_STATUS`
- `MAX_TIP_GAP_M`

Semua parameter baru selain `ROAD_WIDTH_AT_CROSSING` berstatus PROVISIONAL.

**STOP. Menunggu approval eksplisit. R4 belum dimulai.**
