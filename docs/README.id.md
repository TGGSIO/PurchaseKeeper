<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Jatuhkan faktur, aplikasi menyimpan pembelian, harga, dan garansinya.<br>Aplikasi gratis untuk Windows dan Mac. Tanpa iklan, tanpa akun.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/id/button-windows.svg" height="46" alt="Unduh untuk Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/id/button-mac.svg" height="46" alt="Unduh untuk Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Versi Rust untuk Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versi"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="lisensi MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <b>Bahasa Indonesia</b> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/id/demo-sombre.webp">
    <img src="images/id/demo.webp" width="820" alt="Faktur dijatuhkan ke jendela: pembelian dibuat lengkap dengan harga dan garansi">
  </picture>
</p>

## Daftar isi

- [Ringkasan](#ringkasan)
- [Fitur](#fitur)
- [Pemasangan](#pemasangan)
- [Panduan](#panduan)
- [Pengaturan](#pengaturan)
- [Format](#format)
- [Mengatasi masalah](#mengatasi-masalah)
- [Privasi dan keamanan](#privasi-dan-keamanan)
- [Pertanyaan](#pertanyaan)
- [Untuk pengembang](#untuk-pengembang)
- [Melaporkan masalah](#melaporkan-masalah)
- [Mendukung proyek](#mendukung-proyek)
- [Kredit](#kredit)
- [Lisensi dan informasi hukum](#lisensi-dan-informasi-hukum)

## Ringkasan

PurchaseKeeper mencatat barang yang Anda beli: barangnya, fakturnya, foto, garansi, dan harga. Anda menjatuhkan faktur ke jendela, aplikasi membacanya dan membuat pembelian. Semuanya terjadi dalam satu jendela, dan tidak ada lagi yang perlu dipasang.

- **Otomatis**: toko, tanggal, barang, harga, dan nomor pesanan dibaca dari faktur, lalu diperiksa sampai ke sen terakhir.
- **Hati-hati**: jika ada yang tidak cocok, tidak ada yang disimpan. Aplikasi menunjukkan apa yang perlu diperiksa.
- **Pribadi**: semuanya tetap di komputer Anda, dienkripsi dengan kata sandi Anda.
- **Gratis dan terbuka**: tanpa iklan, tanpa akun, tanpa versi berbayar. Semua kodenya ada di sini.
- **25 bahasa**: dari Indonesia dan Inggris hingga Arab, Hindi, Tionghoa, dan Jepang. Daftar lengkapnya ada di bagian atas halaman ini.

### Yang baru di versi 3.6

- Aplikasi tersedia dalam **25 bahasa**.
- Dalam bahasa Arab, Persia, dan Urdu, seluruh jendela dibaca dari kanan ke kiri.
- Di berkas PDF, judul dan jumlah uang lebih menonjol.

Daftar perubahan setiap versi ada di [halaman rilis](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Fitur

| Faktur | |
|---|---|
| Berkas | PDF, JPG, dan PNG, termasuk foto dan tangkapan layar (pengenalan teks bekerja tanpa internet) |
| Beberapa barang | Satu pembelian per barang, dengan ongkos kirim dan diskon dibagi |
| Beberapa faktur | Berkas yang berisi lebih dari satu faktur akan dipisah |
| Pemeriksaan | Total, tanggal, duplikat. Nilai yang meragukan diberi bingkai oranye |
| Pesanan marketplace | Tangkapan layar pesanan AliExpress bisa dipakai jika tidak ada faktur asli |

| Pembelian dan garansi | |
|---|---|
| Daftar pembelian | Pencarian, filter, daftar atau kartu, foto, nomor seri |
| Daftar garansi | Tanggal berakhir tiap barang, dan yang segera berakhir di beranda |
| Pengingat | Pemberitahuan sebelum garansi berakhir, meski aplikasi ditutup |
| Perbaikan | Satu berkas per kerusakan, dengan riwayat dan dokumen |
| Berkas kerusakan | Pesan untuk toko, foto, dan faktur dalam satu PDF |
| Berkas asuransi | Satu PDF berisi barang, harga, foto, nomor seri, dan faktur asli. Kata sandi opsional |
| Pengeluaran | Per bulan dan per kategori, dibandingkan dengan tahun sebelumnya, ekspor ke CSV atau Excel |

| Aplikasi | |
|---|---|
| Keamanan | Kata sandi, enkripsi, kunci pemulihan |
| Cadangan | Otomatis setiap kali dibuka, tiap minggu ke drive lain, atau lengkap dalam satu berkas |
| Tampilan | Terang, gelap, atau mengikuti komputer |
| Bahasa | 25, dan Anda bisa menggantinya kapan saja |
| Pembaruan | Diberitahukan saat aplikasi dibuka |

## Pemasangan

| Komputer | Berkas | Yang dibutuhkan |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 atau 11 (64-bit) |
| Mac dengan chip Apple (M1 atau lebih baru) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 atau lebih baru |
| Mac dengan prosesor Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 atau lebih baru |

Semua berkas ada di [halaman rilis](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Unduh berkasnya, letakkan di folder pilihan Anda, lalu buka. Tidak ada yang perlu dipasang.
2. Pilih kata sandi, lalu catat kunci pemulihan.

> **Muncul "Windows protected your PC"?** Itu wajar: aplikasi tidak ditandatangani, karena sertifikat berbayar setiap tahun. Klik "More info", lalu "Run anyway".

### Mac

1. Periksa Mac Anda: menu Apple, "Mengenai Mac Ini".
2. Unduh berkas yang sesuai dan buka.
3. Seret PurchaseKeeper ke Aplikasi, lalu buka dari sana.
4. macOS memblokirnya pada kali pertama, karena aplikasi tidak ditandatangani oleh Apple. Buka Pengaturan Sistem, "Privasi & Keamanan", gulir ke bawah, lalu klik "Tetap Buka".
5. Pilih kata sandi, lalu catat kunci pemulihan.

> **Simpan kunci pemulihan Anda.** Tanpa kata sandi dan tanpa kunci ini, tak seorang pun bisa membuka data Anda, termasuk pembuat aplikasi.

Aplikasi dibuka dalam bahasa komputer. Untuk menggantinya, klik dua huruf di kiri bawah, lalu pilih bahasa Anda.

### Memeriksa berkas yang diunduh

Sidik SHA-256 setiap berkas ada di halaman rilisnya. Untuk membandingkannya dengan milik Anda:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Pembaruan

Aplikasi mencari versi baru setiap kali dibuka. Jika Anda mengklik **Nanti**, versi itu tidak disebut lagi selama seminggu. Di Windows, klik **Pasang**: aplikasi ditutup, diperbarui, lalu dibuka lagi. Di Mac, halaman unduhan terbuka: seret aplikasi baru ke Aplikasi. Data Anda tidak berubah.

Versi 3.1 dan sebelumnya, serta 3.2.0 yang paling awal, belum memiliki ini: ganti sendiri berkasnya dengan yang baru, satu kali.

### Menghapus aplikasi

- **Windows**: hapus `PurchaseKeeper.exe`.
- **Mac**: seret PurchaseKeeper dari Aplikasi ke Tong Sampah.

Data Anda tetap di komputer: untuk menghapusnya, hapus folder yang disebut di [Tempat penyimpanan](#tempat-penyimpanan).

## Panduan

### Tambah faktur

1. Jatuhkan satu atau beberapa berkas ke jendela, tempelkan (Ctrl+V, atau Cmd+V di Mac), atau klik **Tambah faktur**.
2. **Semuanya cocok**: pembelian dibuat. Anda bisa membuka, memperbaiki, atau membatalkannya.
3. **Ada yang salah**: faktur masuk ke **Perlu diperiksa**, dan halamannya menampilkan kolom yang perlu diperiksa di samping dokumen.

<p align="center"><img src="images/id/verification.webp" width="760" alt="Faktur yang meragukan: total yang salah diberi bingkai oranye, lalu diperbaiki dan disimpan"></p>

### Mencari pembelian

**Daftar pembelian** menampilkan semuanya. Cari berdasarkan nama, toko, atau nomor seri, saring menurut kategori, toko, atau tahun, dan pilih daftar atau kartu. Klik pembelian untuk membukanya: detail, garansi dan catatan, foto dan faktur.

<p align="center"><img src="images/id/recherche.webp" width="760" alt="Mencari pembelian, lalu beralih ke kartu"></p>

### Memantau garansi dan perbaikan

**Daftar garansi** menunjukkan berapa lama lagi tiap barang dilindungi: 2 tahun untuk barang baru, 1 tahun untuk barang bekas, dihitung sejak diterima, atau lebih jika toko memberi lebih. Jika ada yang rusak, buka berkas di **Perbaikan**.

Di **Pengaturan**, **Beri tahu saya sebelum berakhir** menampilkan pemberitahuan 1 minggu, 1 bulan, atau 3 bulan sebelumnya, saat Anda masuk ke komputer, meski aplikasi ditutup. Fitur ini mati sampai Anda memilih jangka waktunya.

<p align="center"><img src="images/id/garanties.webp" width="760" alt="Garansi menurut tanggal berakhir, lalu perbaikan"></p>

### Jika rusak

1. Buka pembelian dan klik **Jika rusak**.
2. Tuliskan apa yang salah. Pesan untuk toko sudah siap, lengkap dengan tanggal dan nomornya.
3. Klik **Salin pesan**, atau **Buat berkas PDF…** untuk mendapatkan pesan, foto, dan faktur dalam satu PDF.

<p align="center"><img src="images/id/panne.webp" width="760" alt="Menulis apa yang salah, lalu membuat PDF untuk toko"></p>

### Menyiapkan berkas asuransi

Di **Daftar pembelian**, klik **Berkas asuransi**. Satu PDF mengumpulkan semua milik Anda, dengan harga, foto, nomor seri, dan faktur asli. Klik **Pilih ini** untuk menyimpan beberapa barang saja, misalnya setelah pencurian. Aplikasi juga menunjukkan apa yang kurang, dan Anda bisa menambahkan kata sandi.

Simpan satu salinan di luar rumah.

<p align="center"><img src="images/id/assurance.webp" width="760" alt="Membuat berkas asuransi, lalu PDF terbuka"></p>

### Melihat pengeluaran

**Pengeluaran** menampilkan tiap bulan dan tiap kategori. **Ekspor** membuat berkas CSV atau Excel.

<p align="center"><img src="images/id/depenses.webp" width="760" alt="Pengeluaran per bulan dan per kategori, lalu menu ekspor"></p>

### Membuat cadangan

Di **Pengaturan**, **Salinan di disk lain** membuat cadangan lengkap tiap minggu di folder pilihan Anda, saat aplikasi terbuka dan drive terpasang. 8 yang terakhir disimpan. **Cadangan lengkap** membuat satu berkas berisi semuanya. **Pulihkan cadangan** mengembalikannya: perlu kata sandi saat cadangan dibuat, atau kunci pemulihannya.

Cadangan yang dibuat di Windows bisa dipulihkan di Mac, dan sebaliknya.

### AI lokal (opsional)

Dengan [Ollama](https://ollama.com) di komputer, aplikasi juga bisa menyarankan merek, model, dan kategori barang. Pasang, lalu jalankan `ollama pull gemma3:4b`. Saran ditandai "perkiraan" sampai Anda mengonfirmasinya. Tanpa Ollama, semua yang lain tetap berjalan sama.

### Pintasan

| Tindakan | Caranya |
|---|---|
| Menambahkan faktur | Jatuhkan berkas ke jendela, atau Ctrl+V (Cmd+V di Mac) |
| Bergerak di daftar atau menu | Panah atas dan bawah |
| Membuka pembelian yang dipilih, atau mengonfirmasi | Enter |
| Menutup panel atau menu | Esc |
| Memperbesar dokumen | Ctrl (Cmd di Mac) dengan roda mouse |

## Pengaturan

Tombol tema dan bahasa juga ada di kiri bawah jendela. Pembelian Anda tidak diterjemahkan.

<p align="center"><img src="images/id/reglages.webp" width="760" alt="Tombol tema, lalu tombol bahasa, di kiri bawah"></p>

| Pengaturan | Fungsinya | Awalnya |
|---|---|---|
| **Tema** | Terang, gelap, atau mengikuti komputer | Gelap |
| **Bahasa** | Aplikasi dibuka lagi dalam bahasa pilihan Anda | Mengikuti komputer |
| **Beri tahu saya sebelum berakhir** | Pemberitahuan 1 minggu, 1 bulan, atau 3 bulan sebelum garansi berakhir | Tidak pernah |
| **Buat pembelian secara otomatis** | Jika dimatikan, Anda memeriksa sendiri setiap faktur | Aktif |
| **Cara pembayaran bawaan** | Dipakai jika faktur tidak menyebutkan cara Anda membayar | Tidak satu pun |
| **“Set isi 4” di faktur** | Satu entri dengan jumlahnya, atau satu entri per barang | Satu kartu dengan jumlah |
| **Jeda sebelum terkunci otomatis** | Meminta kata sandi lagi saat Anda pergi | 15 menit |
| **Kunci pemulihan** | Membuat kunci baru. Yang lama tidak berlaku lagi | |
| **Folder data** | Memindahkan data ke folder lain | |
| **Salinan di disk lain** | Cadangan lengkap tiap minggu | Nonaktif |
| **Impor pembelian** | Menambahkan pembelian dari berkas CSV | |
| **Periksa setiap kali dibuka** | Mencari versi baru aplikasi | Aktif |

## Format

| Faktur | Perlu diketahui |
|---|---|
| PDF | Pilihan terbaik: teks dibaca langsung |
| JPG, PNG, PDF hasil pindai | Dibaca dengan pengenalan teks. Gambar harus tajam dan lurus |

| Berkas yang dibuat aplikasi | Format |
|---|---|
| Berkas asuransi | PDF, dengan atau tanpa kata sandi |
| Berkas kerusakan | PDF |
| Pengeluaran | CSV atau Excel, dengan atau tanpa kata sandi |
| Cadangan lengkap | ZIP, terenkripsi |

## Mengatasi masalah

| Masalah | Solusi |
|---|---|
| Faktur salah dibaca | Perbaiki di halamannya sebelum mengonfirmasi. PDF yang jelas dari toko lebih baik daripada foto |
| Aplikasi mengatakan faktur sudah diimpor | Tidak ada yang dibuat dua kali: pembelian itu sudah ada di aplikasi |
| Saya lupa kata sandi | Di layar kunci, gunakan kunci pemulihan Anda |
| Cadangan mingguan terlambat | Pasang drive yang dipilih dan biarkan aplikasi terbuka sebentar |
| Pengingat tidak muncul di Windows | Periksa apakah PurchaseKeeper diizinkan di Settings, "Apps", "Startup" |
| Pengingat tidak muncul di Mac | Periksa apakah PurchaseKeeper diizinkan di Pengaturan Sistem, "Umum", "Item Login" |
| Aplikasi tidak menemukan pembaruan | Periksa koneksi internet, atau lihat [halaman rilis](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Jika masalah tetap ada, [laporkan](#melaporkan-masalah).

## Privasi dan keamanan

PurchaseKeeper tidak mengumpulkan apa pun: tanpa akun, tanpa statistik, tanpa iklan. Pembelian, faktur, dan foto Anda tidak pernah dikirim ke mana pun. Aplikasi hanya menghubungi layanan ini:

| Layanan | Untuk apa | Kapan |
|---|---|---|
| GitHub | Untuk mencari pembaruan. Seperti situs web lain, layanan ini melihat alamat IP Anda | Setiap kali aplikasi dibuka, bisa dimatikan |
| Ollama | Untuk menyarankan merek atau kategori, di komputer Anda sendiri | Hanya jika Anda memasangnya |

- Basis data, faktur, foto, dan cadangan dienkripsi (AES-256-GCM). Kuncinya dilindungi oleh kata sandi Anda (Argon2id).
- Kata sandi tidak ditulis di mana pun.
- Jika Anda menyalakan pengingat, tanggal berakhir garansi disimpan tanpa enkripsi di `config.json`, tanpa nama atau harga: pemberitahuan ditampilkan sebelum Anda mengetik kata sandi. PurchaseKeeper juga ditambahkan ke program yang dibuka bersama komputer.
- Log kesalahan hanya berisi jenis kesalahan dan letaknya di program, tidak pernah data Anda.
- Berkas PDF, CSV, dan Excel bisa dibaca siapa pun yang memilikinya, kecuali jika Anda memberinya kata sandi.

Enkripsinya belum ditinjau oleh ahli independen.

### Tempat penyimpanan

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Jika Anda pernah memakai versi 3.1 atau sebelumnya, data tetap di `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Anda bisa memilih folder lain di **Pengaturan**.

| Item | Isi |
|---|---|
| `inventaire.db` | Pembelian, garansi, pengeluaran |
| `securite.json` | Yang diperlukan untuk membuka data dengan kata sandi. Jangan dihapus |
| `factures`, `photos`, `pieces` | Berkas Anda, terenkripsi |
| `sauvegardes` | Basis data pada masing-masing dari 14 pembukaan terakhir |

## Pertanyaan

<details>
<summary>Apakah benar-benar gratis?</summary>

Ya. Tidak ada iklan dan tidak ada yang perlu dibeli.

Donasi bersifat sukarela dan tidak membuka fitur apa pun.

</details>

<details>
<summary>Bisakah membaca faktur selain bahasa Prancis?</summary>

Aplikasi dibuat untuk faktur Prancis dalam euro. Faktur lain bisa salah dibaca: periksa sebelum mengonfirmasi.

</details>

<details>
<summary>Mengapa antivirus atau Windows menampilkan peringatan?</summary>

Karena aplikasi tidak ditandatangani dan belum banyak yang mengunduhnya. Anda bisa membaca semua kodenya di sini, membuat aplikasinya sendiri, atau membandingkan sidik berkas Anda dengan yang ada di halaman rilis.

</details>

<details>
<summary>Apakah ada versi untuk Android, iPhone, atau Linux?</summary>

Tidak, hanya untuk Windows dan Mac.

</details>

<details>
<summary>Bisakah dipakai di dua komputer?</summary>

Ya, tetapi datanya tidak dibagi. Untuk memindahkan semuanya, buat cadangan lengkap di satu komputer dan pulihkan di komputer lain.

</details>

<details>
<summary>Bisakah saya mengganti bahasa nanti?</summary>

Ya. Klik dua huruf di kiri bawah jendela. Aplikasi dibuka lagi dalam bahasa baru.

</details>

## Untuk pengembang

Aplikasi ditulis dengan Python. Jendelanya dibuat dengan [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Faktur<br>PDF, JPG, PNG"] --> L["Membaca teks"]
  L --> C["Pemeriksaan"]
  C -->|"semuanya cocok"| A["Pembelian dan garansi"]
  C -->|"ada keraguan"| V["Perlu diperiksa"]
  V -->|"diperbaiki"| A
  A --> D["Basis data terenkripsi"]
```

### Menjalankan dari kode sumber

Anda perlu Python 3.14, versi yang dipakai untuk membuat aplikasi.

```powershell
# Windows
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

```bash
# Mac
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
python3 -m venv .venv
.venv/bin/pip install --only-binary :all: -r requirements.txt
.venv/bin/python main.py
```

Untuk mencobanya dengan data contoh:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Membuat aplikasi

| Perintah | Hasil |
|---|---|
| `.venv\Scripts\python construire.py` | Menjalankan pengujian, membuat `.exe`, mencobanya, lalu menaruhnya di `dist\` |
| `bash construire_mac.sh` | Aplikasi Mac dan berkas `.dmg`-nya, di Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Membuat faktur rekaan untuk percobaan |

### Pengujian

`lancer_tests.bat` menjalankan lebih dari 700 pengujian: pembacaan faktur, garansi, enkripsi, cadangan, berkas PDF, bahasa, dan antarmuka. Pengujian memakai folder sementara, jadi data Anda tidak disentuh.

Versi Mac dibuat dan diuji di Mac milik GitHub, oleh `.github/workflows/mac.yml`.

### Susunan proyek

```
main.py                    titik awal
construire.py              membuat .exe
construire_mac.sh          membuat aplikasi Mac
inventaire/                basis data, aturan, keamanan, cadangan
inventaire/factures/       membaca dan memeriksa faktur
inventaire/langues/        terjemahan
inventaire/ia/             AI lokal opsional
inventaire/ui/             antarmuka
inventaire/simulateurs/    layanan dan faktur tiruan untuk pengujian
ressources/                ikon, fon, gambar, data pengenalan teks
tests/                     pengujian otomatis
```

Kode dan komentarnya berbahasa Prancis. Beberapa bagian, seperti pelacakan paket, tidak lagi ditampilkan di aplikasi.

### Menambah bahasa

1. Salin `inventaire/langues/es.py` dan terjemahkan teksnya.
2. Tambahkan bahasa itu ke `LANGUES`, `_WINDOWS`, dan `_embarquer` di `inventaire/langues/__init__.py`.
3. Jalankan `python -m pytest tests/test_langues.py`: teks yang belum ada akan ditunjukkan.

## Melaporkan masalah

Buka [laporan](https://github.com/TGGSIO/PurchaseKeeper/issues) dan sertakan:

- versi PurchaseKeeper dan versi Windows atau macOS Anda;
- apa yang Anda lakukan, dan apa yang terjadi.

Jangan pernah memposting faktur asli, kata sandi, atau kunci pemulihan Anda.

Perbaikan terjemahan juga diterima: teksnya belum diperiksa oleh penutur asli.

## Mendukung proyek

PurchaseKeeper gratis, baik Anda berdonasi maupun tidak. Jika bermanfaat bagi Anda, Anda dapat mendukung pengembangannya:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): dengan akun GitHub
- [Ko-fi](https://ko-fi.com/tggsio): tanpa akun

## Kredit

| Proyek | Peran | Lisensi |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | Jendela | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Membaca berkas PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Pengenalan teks | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Enkripsi | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Berkas Excel | MIT |
| [Inter](https://rsms.me/inter/) | Fon | OFL |

## Lisensi dan informasi hukum

Kode dirilis di bawah [lisensi MIT](../LICENSE). Aplikasi yang diunduh juga berisi PyMuPDF, di bawah AGPL: jika Anda mendistribusikan aplikasi atau versi ubahannya, Anda juga harus menyediakan kode sumber lengkapnya.

Tanggal garansi adalah pengingat, bukan nasihat hukum. PurchaseKeeper tidak terkait dengan toko dan merek yang disebut di sini. Pembelian dan faktur pada gambar adalah contoh rekaan.
