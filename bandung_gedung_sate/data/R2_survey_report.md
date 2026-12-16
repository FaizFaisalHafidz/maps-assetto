# R2 – Survei detail: Jl. Diponegoro, lampu merah Cimandiri → Pusdai

Tanggal: 2026-10-09.

Sumber data:
- **Street View:** 63 pano, rapat setiap kira-kira 20 m. Diambil dari pano yang paling baru: sebagian besar 2024-05 s.d. 2024-08, sebagian 2025/2026. Kontak sheet ada di `data/references/sv_survey/sheets/`, daftar pano di `panos.json`.
- **Ortho satelit:** Esri World Imagery, zoom 19, sekitar 0,30 m/px. File `data/references/ortho/diponegoro_z19.png`; potongan dengan grid 10 m ada di `crops/`.
- **OSM:** `data/references/osm/detail_20261009.json`, berisi 1213 bangunan, 50 penyeberangan, 31 halte, 8 lampu lalu lintas, dan 19 lampu jalan.

Koordinat lokal: origin di pusat Gedung Sate, X = timur, Y = utara, satuan meter. Angka yang ditandai ≈ adalah hasil
ukur dari ortho atau Street View, toleransi ±1 m. Tinggi bangunan adalah PERKIRAAN dari foto, toleransi ±15 %.

## 1. Segmen jalan

| Segmen | X | Bentuk |
|---|---|---|
| S1 | -260 … -195 | Diponegoro barat. 4 lajur dua arah tanpa median, kanopi pohon besar di dua sisi. |
| S2 | -195 (lampu merah Cimandiri) | Simpang empat (lihat bagian 2). Inilah START. |
| S3 | -195 … +72 | Depan Gedung Sate dan Gasibu. Dua arah, 2+2 lajur, garis tengah putus-putus, tanpa median. |
| S4 | +72 (lampu merah Sentot Alibasyah) | Simpang, ada pulau segitiga. |
| S5 | +72 … +880 | Jalur ganda. Carriageway utara satu arah ke timur (2 lajur, ≈7 m), selatan satu arah ke barat (2–3 lajur). |
| S6 | +860 | Simpang Jl. Pusdai. Ada taman segitiga hijau dengan kerb hitam-putih dan pagar bola. Ini FINISH. |

Detail S3:
- Lebar jalan sekitar 14–15 m.
- Di sisi selatan, gerbang-gerbang Gedung Sate dibuka-tutup.
- Kerucut oranye sering dipasang di tepi lajur utara (parkir delman dan PKL Gasibu).

Detail S5 (median):
- X +72 … +130: water barrier oranye dan beton kuning-hitam (sementara).
- X +130 … +260: median beton rendah dengan pagar papan reklame "Bintang" dan pohon muda.
- X +260 … +900: median taman 3–5 m berisi palem (Livistona/kipas), pohon peneduh, semak, dan paving segi enam.

Lebar lajur standar sekitar 3,5 m.

## 2. Simpang START: Diponegoro × Jl. Cimandiri / Jl. Banda

- **Arah keluar:**
  - Ke selatan menyusuri sisi barat pagar Gedung Sate menuju Jl. RE Martadinata / House of Smith.
  - Ke utara ada akses ke Jl. Cimandiri.
- **Tiang lampu lalu lintas:** tiang lengkung abu-abu (galvanis), kepala 3 lampu plus lampu panah. Ada di sudut tenggara dan barat laut; di depan kantor DPRD ada tiang lengan panjang.
- **Zebra cross:** di lengan selatan dan barat. Ada juga marka kotak kuning/putih (yellow box) di mulut simpang.
- **Rambu:**
  - Dilarang parkir (P coret) di beberapa tiang.
  - Dilarang stop (S coret), lengkap dengan plat keterangan "Sampai Rambu Berikut".
  - Papan penunjuk arah hijau: "Gedung Sate / Pusdai / Gasibu" dan "Jl. Banda / Riau".
- **Bangunan di sudut simpang:**
  - **Sudut timur laut:** gedung putih bergaya kolonial yang direnovasi (sekarang kantor/BAPPEDA-like), pagar besi hitam dengan pilar krem.
  - **Sudut barat laut:** kantor DPRD Jabar, putih 3 lantai, dengan baliho LED besar.
  - **Sudut tenggara:** rumah dinas/kantor dengan pagar putih tembok tinggi dan pohon trembesi raksasa.
  - **Sudut barat daya:** rumah lama beratap genteng dan beberapa kios.

## 3. Gedung Sate (landmark utama)

Ukuran berikut diukur dari ortho dan dicek terhadap footprint OSM (X -48 … +64, Y -57 … +18).

**Massa bangunan:**

| Bagian | Ukuran / letak |
|---|---|
| Sayap depan (menghadap utara, ke Diponegoro) | ≈ 112 m (X -50 … +62) × ≈ 37 m (Y -22 … +15) |
| Sayap belakang tengah (huruf T) | ≈ 40 m lebar (X -15 … +25), menjulur sampai Y ≈ -68 |
| Atap | Perisai (hip) genteng merah-cokelat. Bagian tengah di atas pintu utama ditinggikan. |
| Tinggi lantai | 2 lantai tinggi. Tepi atap (eave) PERKIRAAN 12 m. |
| Menara tengah | Pura Bali bertingkat 3, putih, ujungnya 6 bola "tusuk sate". Tinggi puncak PERKIRAAN 33–36 m. Belum ada sumber ukur. |

**Fasad:**
- Dinding putih dengan plint batu andesit abu-abu.
- Jendela besar beraturan bergaya Moor: atas kotak, bawah lengkung.
- Arcade di lantai dasar sayap depan, kolom bergaya Renaisans.
- Teras masuk utama berkolom di bawah menara.

**Halaman depan** (dari ortho, X -30 … +40, Y +18 … +118):
- Taman simetris dengan dua kolam/bed lengkung.
- Jalur paving tengah yang lurus ke pintu utama.
- Jalan putar beraspal (drop-off) di dekat gedung.
- Palem besar (Roystonea dan kelapa sawit hias), cemara, dan rumput.

**Pagar dan gerbang:**
- Pagar Diponegoro (Y ≈ +118 … +120): pagar besi hitam ornamen di atas plint putih, pilar persegi putih bertopi. Gerbang utama besi ornamen dengan dua daun di X ≈ 0.
- Di sudut timur laut halaman: dinding plint putih yang melengkung.
- Saat event dipasang umbul-umbul merah-putih melengkung dan pagar besi abu portabel. Opsional.
- Tulisan "GEDUNG SATE" huruf merah di sudut halaman (photo spot).

**Bangunan pendamping:**
- **Barat:** Gedung DPRD Jabar baru (putih, modern-klasik) dan Masjid Al-Muttaqin.
- **Timur:** Museum Pos Indonesia / Kantor Pusat Pos. Putih, atap genteng gelap, beranda berkolom, kira-kira X +53 … +193.
- **Pos jaga:** pos CCTV/satpam kecil di X -37, Y +101, dan Pos Polisi Gedung Sate di X 91, Y 131.

**Malam:**
- Fasad disorot lampu putih-hangat dari bawah.
- Menara menyala.
- Lampu taman berbentuk bola di halaman.

## 4. Lapangan Gasibu (utara, berseberangan dengan Gedung Sate)

- Letak sekitar X -60 … +50, Y +141 … +334.
- Batas ke Diponegoro:
  - Tribun/tangga beton lebar menghadap jalan.
  - Dinding batu gelap bertuliskan aksara "ᮌᮞᮤᮘᮥ" (Gasibu) dengan huruf merah.
  - Panel foto tokoh.
  - Bed tanaman merambat di atasnya.
- Trotoar lebar dari granit/andesit, pohon besar di dalam ring tempat duduk bundar, tiang lampu, dan bak sampah.
- Detail hidup di trotoar:
  - Delman (kuda dan kereta biru).
  - Gerobak PKL hijau.
  - Parkir motor berjajar di lajur utara.
  - Kerucut lalu lintas.
- Di dalam lapangan ada lintasan lari, plaza, dan tiang bendera.
- Untuk AC: dibuat sampai kira-kira 40 m dari jalan.

## 5. Simpang Sentot Alibasyah (X +72) dan Museum Geologi

- **Simpang:**
  - Pulau segitiga di tengah simpang, dengan kerb hitam-putih.
  - Bola/tiang pembatas.
  - Rambu penyeberangan biru.
  - Zebra cross lebar di dua lengan.
- **Sudut barat daya:** kios "smartfren" dan "POS SENTOT DIPONEGORO" (pos polisi). Kios ini belang biru-putih diagonal.
- **Museum Geologi** (X +237 … +376, Y +174 … +272, di sisi utara):
  - Art Deco 1928, putih, 2 lantai.
  - Bagian tengah tinggi dengan jendela vertikal.
  - Halaman berpagar besi di atas plint batu andesit gelap.
  - Trotoar paving abu bergaris dengan pohon besar dalam bak kotak.
- **Sisi selatan:** Kantor Pos dan Museum Pos (dinding plint putih bergelombang, pagar besi), lalu Taman Lansia (X +122 … +340, pohon besar dan pagar).

## 6. X +250 … +700: segmen median taman

**Sisi utara**, berurutan:
1. Museum Geologi.
2. Kompleks Badan Geologi (gedung putih bertingkat, pagar besi, plint batu).
3. Kantor Kas Negara (X +409 … +526, gerbang besi ornamen dengan logo, pos jaga beratap limasan, pilar putih besar, ada lampu taman tiang ganda bergaya klasik).
4. Taman/kebun.
5. RRI Bandung (X +562 … +660):
   - Gedung biru-putih dengan logo RRI dan baliho.
   - Menara pemancar rangka baja merah-putih di belakang.
   - Pagar plint krem.

**Sisi selatan**, berurutan:
1. McDonald's Diponegoro (X +263 … +293). Rumah lama 2 lantai beratap genteng, dengan papan, area parkir, dan tenda PKL.
2. Factory Outlet Cargo.
3. Ruko/rumah lama.
4. Primajasa RedWhite Star (agen bus).
5. Bank Woori Saudara.
6. SMA Alfa Centauri.
7. SD EDU Global.
8. Pertokoan "ZÜHRE", butik putih 3 lantai di X ≈ +660.

**Kaki lima:** pasar kaget (car boot) di X ≈ +460, tenda dan gerobak di trotoar.

## 7. X +700 … +900: Pusdai

**Sisi utara:**
- Masjid Pusdai (X +723 … +871, Y +191 … +326).
  - Dirancang Slamet Wirasonjaya.
  - Atap limasan/jurai bertingkat (tidak berkubah besar), arcade lengkung putih, menara tunggal.
  - Gaya Timur Tengah dipadu Sunda, ukiran patrakomala.
- Pagar keliling berupa pagar besi abu dengan pilar beton.
- Trotoar lebar tempat pasar baju dan kaos Persib pada akhir pekan. Ini opsional sebagai props.

**Sisi selatan:**
- Dinas Kesehatan Kota Bandung, dengan huruf merah "DINAS KESEHATAN" di taman depan.
- Taman PKK.
- Kios dan warung beratap seng (X ≈ +840).

**Finish:** simpang Jl. Pusdai.
- Taman segitiga berpagar bola.
- Tiang penerangan tinggi (high mast) di taman bundar.
- Papan reklame STIA.

## 8. Elemen jalan berulang (dipakai di seluruh rute)

| Elemen | Detail (perkiraan) |
|---|---|
| Kerb | Beton 15 cm, dicat hitam-putih per 1 m. Di median taman memakai kerb rendah. |
| Trotoar | 3–5 m. Paving abu tua dan terang bergaris melintang. Guiding block kuning di beberapa bagian dan di depan gerbang. Bak pohon kotak 1,2 × 1,2 m. |
| Pagar gedung | Plint batu andesit atau tembok putih 0,6–1,0 m, pagar besi hitam 1,5 m, pilar persegi putih/krem bertopi, setiap 3–4 m. |
| Pohon pinggir jalan | Mahoni dan trembesi tua, batang besar, setiap 8–12 m di dua sisi. Kanopinya menutup jalan dan membuat bayangan berat (penting untuk VAO). |
| Palem median | Livistona (kipas), setiap kira-kira 8 m, diikat penyangga bambu (yang baru ditanam). |
| Lampu jalan | Tiang abu oktagonal 9–10 m, lengan tunggal atau ganda, kepala LED. Sekitar Gedung Sate dan Kas Negara memakai lampu hias klasik bertiang putih dengan 2–4 bola. High mast di simpang Pusdai. |
| Tiang listrik dan kabel | Tiang beton/besi dengan gulungan kabel hitam yang menyeberang jalan. Sangat terlihat dan khas Bandung. |
| Rambu | Dilarang parkir dan dilarang stop (bundar merah-biru) per 50–80 m, penyeberangan biru, penunjuk arah hijau besar di dua simpang. |
| Marka | Garis putih putus-putus, garis tepi menerus, zebra cross, yellow box di simpang Cimandiri. |
| Spanduk dan banner | Umbul-umbul vertikal di tiang (biru, pink), baliho LED di DPRD, papan pemerintah. Spanduk dengan foto orang dan politik tidak dipakai, diganti generik. |
| Water barrier | Oranye dan kuning-hitam, sementara di simpang Sentot. |
| Halte | OSM: Lapangan Gasibu A/B, Seberang Museum Geologi, PUSDAI A/B. Halte kecil atau sekadar tiang. |
| Lain-lain | Bak sampah, hidran, pos polisi, sepeda Boseh di X +283, ATM Mandiri di X 89 Y 99. |

## 9. Elevasi

Dari pano Street View:

| Titik | Elevasi |
|---|---|
| X -195 | 734 m |
| X +72 | 734 m |
| X +300 | 731 m |
| X +550 | 726 m |
| X +800 | 721 m |

- Ruas Gedung Sate datar, lalu turun sekitar 13 m ke timur (rata-rata 1,6 % setelah X +300).
- Data akhir pakai DEM yang sama dengan proyek Asia Afrika, dihaluskan.

## 10. Rencana build R3 (tunggu persetujuan)

1. **Blockout:** jalan OSM dengan lebar dan median hasil survei, trotoar dan kerb, elevasi DEM, dan footprint OSM sebagai kotak (tinggi per jenis bangunan). Preview siang di Blender.
2. **Gedung Sate detail** (landmark khusus):
   - Massa T, atap perisai, menara pura bertingkat dengan 6 tusuk sate.
   - Jendela Moor, arcade.
   - Halaman taman simetris, pagar dan gerbang besi.
   - Sorot lampu malam.
3. **Bangunan detail lain:** Museum Geologi, Gasibu edge, Museum Pos, Kas Negara, RRI (dengan menara), McD, deretan selatan, dan Pusdai. Semua memakai tekstur foto Street View rectified untuk papan nama (privat).
4. **Props:**
   - Pohon CSP (mahoni, trembesi, palem kipas) dari posisi ortho.
   - Lampu jalan dengan CSP light.
   - Tiang listrik dan kabel.
   - Rambu, marka, water barrier, kios, delman (statis).
5. **Track:** start di lampu merah Cimandiri arah timur, pit 8 slot di depan pagar Gedung Sate (lajur selatan, Y ≈ +122), finish di Pusdai. Jalan samping ditutup water barrier.
6. **VAO:** bake per-vertex dengan `bake_vao.py`. Kanopi pohon dan bangunan ikut sebagai occluder.
7. **Export:** FBX ke KN5 (ksEditor, sudah 4 GB-aware), track folder `bandung_gedung_sate`, nama di game "Bandung – Gedung Sate".
