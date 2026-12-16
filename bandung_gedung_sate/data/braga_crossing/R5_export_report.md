# Phase R5: Export (FBX for ksEditor) + CSP track script, `bandung_braga_crossing`

Tanggal: 2026-10-03. Status: **siap dites. KN5 disimpan sendiri oleh user dari ksEditor.**

## Cara pakai

1. Buka **ksEditor**, lalu buka `output/ac_export_braga/bandung_braga_crossing.fbx`. Persistence `bandung_braga_crossing.fbx.ini` (shader, nilai material, flag node) ikut ter-load. Tekstur ada di `texture/` di sebelah FBX.
2. **Save Project As KN5** → `D:\SteamLibrary\steamapps\common\assettocorsa\content\tracks\bandung_braga_crossing\bandung_braga_crossing.kn5`. Folder track sudah disalin ke sana; KN5 lama tidak pernah ditimpa.
3. Jalankan di AC + CSP (dites di 0.2.11 build 3465). Session practice, **time multiplier 1×**.
   - Kereta otomatis lewat pada `CINEMATIC_TEST_SCHEDULE` (fiktif): 07:37, 09:30, 12:00, 15:00, 17:20, 18:45. Jam = saat lokomotif tepat di perlintasan. Set jam sesi ±1 menit sebelumnya.
   - **Ctrl+B** memanggil kereta tes: lokomotif sampai di perlintasan 45 detik kemudian. Panggilan manual ini tidak tercatat di replay.
4. Setelah KN5 jadi, kirim kabar. Saya cek KN5 dengan `scripts/tools/kn5_io.py` (nama node, hierarki dummy, material).

Build ulang:

```
D:\Blender\blender.exe --background --factory-startup --python scripts/build_braga_crossing.py -- --no-render
D:\Blender\blender.exe --background output/braga_crossing/bandung_braga_crossing_R4.blend --python scripts/tools/export_braga_fbx.py
```

## Isi export

| Bagian | Detail |
|---|---|
| FBX | 16,3 MB, 70 mesh, 64 material. Static di-merge per 80 m cell (21 objek dari 174). Semua mesh ≤ 60k corner (batas ksEditor) |
| Fisika | `1ROAD_BRAGA` (jalan + plat perlintasan + mulut Viaduct), `1SIDEWALK_BRAGA`, `1GRASS_BALLAST`, `1GRASS_GROUND`, `1WALL_BUILDINGS` (prisma invisible 6 m di footprint bangunan + plinth tiang). Material collision `collision_invisible` (alpha 0). Surfaces dari `data/ac_track.json` (sama dengan Asia Afrika) |
| Spawn | `AC_START_0/1`, `AC_PIT_0/1`, `AC_HOTLAP_START_0` di Braga utara (Y 734–760), menghadap selatan (searah satu arah) |
| Kereta (animasi) | 11 dummy `TRAIN_CC206`, `TRAIN_POWER_CAR`, `TRAIN_PANORAMIC`, `TRAIN_EXECUTIVE_01..08`. Isi tiap dummy: mesh `_BODY`, `_BOGIE_F/R`, dan khusus lokomotif `TRAIN_CC206_LAMPS`. Rotasi dummy identity; arah maju dibake ke AC +Z. Posisi awal diparkir jauh di barat; Lua yang menempatkan |
| Palang (animasi) | Dummy `XING_GATE_WEST/EAST` di engsel (identity) + `_ARM`. Rest pose = naik |
| Lampu perlintasan | Mesh `XING_LAMP_{WEST,EAST}_{L,R}`, masing-masing dengan material sendiri `MAT_signal_lens_red_*` supaya bisa berkedip bergantian |
| Stainless | `MAT_train_stainless`: `ksPerPixelReflection`, ksSpecular 2,2, EXP 240, fresnelC 0,55 / EXP 1,6 / max 1,0. Reflektif tanpa jadi cermin. Masuk `SMOOTH_MATERIALS` (RAIN_FX) |

## Track folder (`output/ac_track/bandung_braga_crossing/`, juga sudah di folder AC)

- `data/surfaces.ini`, `data/map.ini`, `map.png`
- `ui/ui_track.json`, `ui/preview.png` (render CAMERA_05), `ui/outline.png`
- `extension/ext_config.ini`: INCLUDE conditions/materials_track, LIGHTING, RAIN_FX, BOUNCED_LIGHT, `[SCRIPT_...] SCRIPT = lua/braga_crossing.lua`
- `extension/lua/braga_crossing.lua`: dibuat dari template `scripts/lua/braga_crossing.lua` dengan data yang di-inject: path rel AC, consist, engsel, lampu, jadwal
- `README_R5.txt`

## Script Lua (deterministik)

- Waktu: `ac.getSim().timeTotalSeconds`, satu clock yang sama dengan Pure/weather.
- τ = jam sim − jam crossing. Posisi muka loko = v · τ (v = 35 km/j, ESTIMATED).
- Tiap gerbong:
  - posisi = titik tengah dua titik bogie di path
  - orientasi `setOrientation(arah, up)`
  - disembunyikan di luar koridor ±360 m
- Urutan perlintasan:

  | Waktu (τ) | Kejadian |
  |---|---|
  | −45 s | Lampu berkedip (0,5 s bergantian L/R) |
  | −38 s | Palang mulai turun (8 s, ease) |
  | Ekor kereta lewat garis clear (+12 m), +5 s | Palang naik |
  | Setelah palang selesai naik | Lampu mati |

- Palang tidak turun kalau ada mobil di bawah lengan.
- Headlight CC206 menyala (emissive) selama kereta terlihat.
- API yang dipakai sudah dicek di SDK lokal: `ac.findNodes`, `ac.findMeshes`, `setPosition`, `setOrientation`, `setRotation`, `setVisible`, `setMaterialProperty`, `ac.getCar`, `ac.isKeyDown/isKeyPressed`, `vec3:normalize`.

## Risiko yang harus dicek saat tes pertama

| Risiko | Gejala | Perbaikan |
|---|---|---|
| ksEditor meratakan hierarki dummy→mesh | Kereta/palang tidak bergerak | Saya cek KN5 dengan `kn5_io.py`, lalu sesuaikan nama |
| Konvensi `look` CSP terbalik | Kereta jalan mundur (badan menghadap belakang) | `look_sign = -1` di data Lua |
| Arah rotasi palang | Palang berputar ke arah salah (ke atas/ke luar) | `gate_angle_sign = -1` |
| Belum ada AI line (`ai/fast_lane.ai`) | Hanya practice/hotlap tanpa AI | — |
| Replay: `timeTotalSeconds` di replay belum diverifikasi | Kereta di replay bisa tidak sinkron | Tes |
| Kamera replay AC | Belum dibuat (butuh AI line) | Kamera sinematik pakai CSP / free cam dulu |

**STOP. Menunggu hasil tes KN5 di game.**
