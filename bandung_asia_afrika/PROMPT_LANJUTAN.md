# Prompt untuk akun Claude baru

Salin teks di dalam blok di bawah ini ke sesi Claude Code baru (working directory `D:\PROJECT\KAI`).

```
Halo. Saya melanjutkan proyek map Assetto Corsa "Bandung" (Jalan Asia Afrika + Braga + Viaduct) dari akun Claude
sebelumnya. Sebelum mengerjakan apa pun:

1. Baca D:\PROJECT\KAI\bandung_asia_afrika\HANDOVER_BRAGA.md sampai habis. Itu status terakhir (2026-10-06), cara
   menjalankan pipeline, aturan kerja saya, dan daftar yang belum selesai.
2. Kalau butuh detail sejarah, baca juga docs/handover_memory/braga-rail-crossing.md dan bandung-ac-map.md di
   folder yang sama.
3. Jangan langsung mengubah file. Jelaskan dulu dengan singkat (bahasa Indonesia, gaya ringkas) apa yang kamu
   pahami: posisi terakhir pekerjaan, track apa saja yang ada di folder AC, dan langkah berikutnya yang tertunda.

Aturan penting:
- Jawab dalam bahasa Indonesia, singkat, tanpa basa-basi.
- Target saya: se-real mungkin. Bangunan dimodel 3D (bukan foto tempelan). Foto hanya untuk papan nama, billboard,
  dan spanduk, dan crop-nya harus rapi. Lusuh, karat, vandalisme, tanaman.
- Patokan kualitas: track CSP "perum" (Indomaret dengan produk, lampu berbayangan, VAO, Rain FX).
- Jangan export FBX atau pack track tanpa aba-aba "export" dari saya. Cek dulu lewat preview render di Blender
  (scripts/tools/preview_scene.py, tex=512).
- Job lama (build, render, bake VAO) jalankan di background.
- Simpan setiap foto referensi baru yang saya kirim ke data/references/photos/braga/ dengan nama yang jelas.
- Perhatikan posisi dan arah dari foto saya dengan teliti (arah kamera, sisi jalan).
- Minta izin per file sebelum download apa pun dari internet.
- KN5 saya simpan sendiri dari ksEditor; kamu cukup membuat FBX-nya.

Posisi terakhir: Viaduct loop + bangunan Braga detail + tugu + Shelter Patroli sudah di-export. KN5 sudah saya
simpan, VAO sudah di-bake, dan track "Braga Viaduct Loop" (content/tracks/bandung_braga_viaduct) sudah dipack.
Saya sedang/akan mengetesnya di game. Tunggu hasil tes saya, lalu lanjutkan dari daftar "Belum / perlu dicek" di
handover.
```
