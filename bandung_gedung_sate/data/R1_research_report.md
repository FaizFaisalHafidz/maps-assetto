# R1 – Riset: Jl. Diponegoro, Gedung Sate → Pusdai (Assetto Corsa, CSP + VAO)

Tanggal: 2026-10-09. Status: RISET, belum ada model. Semua posisi memakai koordinat lokal dengan origin di
Gedung Sate (-6.9024715, 107.6187018): X = timur, Y = utara, satuan meter.

## A. Titik kunci

| Titik | Lat, Lon | Lokal (X, Y) | Elevasi SV |
|---|---|---|---|
| Gedung Sate (pusat bangunan) | -6.9024715, 107.6187018 | 0, 0 | — |
| Lampu merah BARAT: Diponegoro × Jl. Cimandiri | -6.90134, 107.61694 | -195, 125 | 734 m |
| Depan gerbang Gedung Sate (Diponegoro) | -6.90131, 107.61870 | 0, 128 | — |
| Lampu merah TIMUR: Diponegoro × Jl. Sentot Alibasyah | -6.90122, 107.61935 | +72, 138 | 734 m |
| Masjid Pusdai, persimpangan Diponegoro × Jl. Pusdai | -6.90012, 107.62597 | +860, 155 | 721 m |

- Koordinat diambil dari Google Maps (place pin), data jalan dan lampu lalu lintas dari OSM (Overpass, 2026-10-09).
- Elevasi diambil dari metadata pano Street View, kira-kira saja (±2 m).
- Jalan turun pelan ke timur, sekitar 13 m dalam 1 km (rata-rata 1,3 %).

## B. Panjang rute

| Start | Ke Pusdai | Lewat depan Gedung Sate? |
|---|---|---|
| Lampu merah barat (Cimandiri) | ~1,06 km | ya, seluruh muka Gedung Sate + Lapangan Gasibu |
| Lampu merah timur (Sentot Alibasyah) | ~0,79 km | tidak, start persis setelah Gedung Sate |

Rutenya lurus. Ada sedikit belokan halus di dekat Sentot Alibasyah, tempat jalan berubah dari dua arah menjadi
jalur terpisah.

## C. Penampang jalan (OSM + Street View, perkiraan)

| Segmen (X) | Bentuk | Lajur | Catatan |
|---|---|---|---|
| -195 … +72 | dua arah, tanpa median fisik | 4 (2+2), OSM lanes=4 | zebra cross di kedua lampu merah, pohon besar dua sisi |
| +72 … +860 | dua carriageway one-way, jarak antar as ~10–14 m | 2 + 2 | median berupa pembatas beton kuning-hitam (dekat Sentot), lalu taman median berpalem + semak |

- Lalu lintas Indonesia di kiri. Arah ke timur memakai carriageway UTARA, arah ke barat memakai carriageway SELATAN.
- Trotoar: kerb dicat hitam-putih, trotoar paving, pagar besi + pilar bata/beton di depan gedung-gedung pemerintahan.
- Pohon: deretan pohon besar (mahoni / ki hujan dan sejenisnya) di dua sisi, palem di median. Kanopinya menutupi
  jalan, jadi rute ini teduh (penting untuk VAO dan bayangan).

## D. Bangunan dan objek di sepanjang rute

- **Gedung Sate** (Jl. Diponegoro 22), dibangun 1920–1924, arsitek J. Gerber.
  - Gaya: neo-klasik dengan unsur lokal; jendela gaya Moor Spanyol, kolom gaya Renaisans Italia.
  - Menara: atap bertingkat gaya pura Bali dengan 6 ornamen "tusuk sate" (penangkal petir).
  - Malam hari: fasad disorot lampu dan menaranya menyala; terlihat dari Jl. Diponegoro.
  - Ukuran pasti belum ditemukan, perlu diukur dari Google Earth / foto.
- **Halaman depan Gedung Sate:** taman dan lapangan rumput, pagar besi dengan pilar, gerbang ke Jl. Diponegoro.
  Di seberangnya (utara) ada **Lapangan Gasibu**.
- **Museum Geologi** (Jl. Diponegoro 57), Art Deco, 1928/1929, arsitek Menalda van Schouwenburg.
  - Letak: sudut tenggara persimpangan Sentot Alibasyah, gedung putih dengan jendela-jendela lengkung besar.
  - Di depannya ada pos polisi "Pos Sentot Diponegoro" (kios biru-putih).
- **X +300 … +800, dua sisi:**
  - Kantor dan bangunan pemerintahan/bank di balik pagar dan pohon; ada papan "bank bjb" di sisi utara sekitar X +550.
  - Gedung kaca biru-putih bertingkat di sisi selatan sekitar X +550.
  - Kios-kios kecil dan parkir di bahu jalan.
- **Pusdai** (Pusat Dakwah Islam Jawa Barat): masjid dan kompleks di sudut Jl. Pusdai, akhir rute.
  - Ada billboard di ujung jalan.
  - Detail bentuk masjid perlu riset R2.
- **Lampu jalan:** tiang tunggal modern berlengan ganda di median (terlihat dekat Pusdai). Jenis lampu dan
  jaraknya per segmen perlu dicek di R2.
- **Lalu lintas dan rambu:**
  - Rambu dilarang parkir (P coret).
  - Lampu lalu lintas di Cimandiri dan Sentot Alibasyah.
  - OSM juga mencatat lampu lalu lintas di Diponegoro × Jl. Trunojoyo/Banda (barat, di luar rute).

## E. Referensi yang sudah diambil

- **Pano Street View** (2024–2026), arah 0/90/180/270, disimpan di `data/references/sv/` (privat, hanya referensi):

  | Kode | Lokasi | Pano ID |
  |---|---|---|
  | `w_*` | Cimandiri, X -195 | Jb65Jzd74izlz7aHVZNQpQ |
  | `s_*` | Sentot Alibasyah, X +72 | BKdSa4vtTMT1hubG5xfKKQ |
  | `a_*` | X +300 | TyRQtEXMeGVUvxtWPqh3Gw |
  | `b_*` | X +550 | 9tqFmL_3Vh33JCSuOWIQbw |
  | `p_*` | X +800, dekat Pusdai | g8uprl8BgsQ8ZeW1Lth7Pw |

- **OSM mentah:** `data/references/osm/diponegoro_roads_signals_20261009.json`, berisi jalan dan lampu lalu lintas
  dalam kotak -6.9065..-6.8975, 107.612..107.630.
- **Sumber teks:**
  - indonesia.travel (Gedung Sate).
  - detik.com (Gedung Sate malam / menara).
  - goodnewsfromindonesia.id (Museum Geologi).

## F. Rencana teknis (usulan)

- **Project baru** `D:\PROJECT\KAI\bandung_gedung_sate`, track id `bandung_gedung_sate`, nama di game
  "Bandung – Gedung Sate".
- **Pipeline:** pakai ulang pipeline Asia Afrika: jalan dari OSM, DEM, trotoar/kerb, bangunan detail gaya Braga,
  tekstur foto rectified, pohon CSP, lampu CSP, export FBX lalu KN5 di ksEditor.
- **Gedung Sate dan Museum Geologi** dimodel khusus sebagai landmark, bukan kotak OSM: menara bertingkat dengan
  tusuk sate, sayap timur/barat, jendela Moor, sorot lampu malam.
- **VAO:** bake per-vertex AO dengan `bake_vao.py` yang sudah ada (format patch CSP sudah terbukti di track 1994).
- **Layout:** point-to-point ke timur dan finish di Pusdai.
  - Jalan samping ditutup water barrier.
  - Bangunan ±60 m dari as jalan di dua sisi.
  - Gedung Sate dimodel penuh beserta halamannya.
- **Pit:** di depan Gedung Sate, di bahu Jl. Diponegoro sisi selatan, menghadap timur.

## G. Keputusan yang perlu dari user

1. **"Stopan sebelah kirinya Gedung Sate" yang mana?**
   - (a) **Lampu merah barat, Diponegoro × Cimandiri.** Rute 1,06 km, mobil melewati seluruh depan Gedung Sate
     dan pit-nya ada di tengah. Ini rekomendasiku.
   - (b) **Lampu merah timur, Diponegoro × Sentot Alibasyah.** Rute 0,79 km, start persis setelah Gedung Sate.
2. **Arah lajur:** ikut aslinya (ke timur di carriageway utara, setelah Sentot), atau jalan dibuka dua arah?
3. **Jumlah pit:** berapa? Usul 8 slot di depan Gedung Sate.
4. **Waktu acuan visual** (siang, sore, malam) dan apakah perlu event (misal CFD Gasibu).

## H. Keputusan user (2026-10-09)

- Start = **lampu merah BARAT** (X -195), "stopan yang mau ke arah House of Smith". Jalan yang ke selatan dari lampu
  merah ini menyusuri pagar barat Gedung Sate ke arah Jl. RE Martadinata; House of Smith ada di -6.9036705,
  107.6128544 (lokal sekitar X -646, Y -133). Rute 1,06 km, lewat seluruh depan Gedung Sate.
- Poin 2–4 belum dijawab. Default yang dipakai sampai user bilang lain:
  - arah lajur ikut aslinya;
  - 8 pit di depan Gedung Sate menghadap timur;
  - tampilan disiapkan untuk siang dan malam;
  - tanpa event.
