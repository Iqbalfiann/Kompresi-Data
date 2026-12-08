# KRES - File Compression Tool

Aplikasi desktop berbasis **Python** dan **PySide6** untuk melakukan kompresi dan dekompresi file maupun folder menggunakan algoritma kompresi yang diimplementasikan secara mandiri, yaitu **RLE (Run Length Encoding), Huffman Coding, dan LZ77 (Lempel-Ziv 77)**.

KRES dirancang sebagai aplikasi kompresi berkas sederhana seperti WinRAR atau 7-Zip, tetapi menggunakan sistem algoritma kompresi yang dikembangkan sendiri tanpa bergantung pada library kompresi siap pakai seperti `zlib`, `gzip`, `bz2`, atau `zipfile`.

Aplikasi ini menghasilkan arsip khusus berekstensi `.kres` yang dapat menyimpan data file maupun kumpulan folder beserta metadata yang diperlukan untuk proses dekompresi.

## Tujuan

Project KRES dibuat untuk mengimplementasikan konsep kompresi dan dekompresi data dalam bentuk aplikasi desktop yang dapat digunakan secara langsung pada sistem operasi Windows.

Selain itu, project ini bertujuan untuk memahami cara kerja algoritma kompresi data, pengelolaan file biner, penyimpanan metadata, serta proses pemulihan data tanpa kehilangan informasi asli.

## Fitur Utama

### 1. Kompresi File Tunggal
- Memilih file langsung dari penyimpanan komputer.
- Mendukung berbagai jenis file seperti PDF, DOCX, TXT, JPG, PNG, MP4, file biner, dan file kosong.
- Mendukung fitur Drag & Drop.
- Mengompresi file menggunakan algoritma yang dipilih.
- Menghasilkan file arsip dengan ekstensi `.kres`.
- Menyimpan metadata file asli agar dapat dipulihkan kembali.

### 2. Kompresi Folder
- Memilih satu folder dari komputer.
- Memproses banyak file sekaligus.
- Mendukung folder bersarang atau subfolder.
- Mempertahankan struktur direktori asli.
- Mempertahankan folder kosong.
- Menggabungkan seluruh isi folder ke dalam satu arsip `.kres`.

### 3. Dekompresi File
- Membuka arsip berekstensi `.kres`.
- Membaca metadata dan algoritma yang digunakan secara otomatis.
- Mengembalikan file ke format aslinya.
- Memulihkan nama dan ekstensi file.
- Mengembalikan struktur folder seperti kondisi semula.
- Memastikan file hasil dekompresi identik dengan file sumber melalui validasi SHA-256.
- Menghindari penimpaan file asli yang sudah ada.

### 4. Pilihan Algoritma Kompresi

KRES menyediakan tiga algoritma kompresi yang diimplementasikan secara mandiri.

**RLE (Run Length Encoding)**

Algoritma yang bekerja dengan mengidentifikasi rangkaian byte yang memiliki nilai berulang dan menyimpannya dalam bentuk representasi yang lebih ringkas.

**Huffman Coding**

Algoritma yang menggunakan frekuensi kemunculan setiap byte untuk membangun pohon Huffman. Simbol yang lebih sering muncul mendapatkan kode biner yang lebih pendek.

**LZ77 (Lempel-Ziv 77)**

Algoritma yang menggunakan konsep Sliding Window untuk mencari pola data berulang dan menggantinya dengan referensi ke data yang sudah pernah ditemukan sebelumnya.

### 5. Analisis Perbandingan Hasil Kompresi

Setelah proses kompresi selesai, aplikasi menampilkan informasi perbandingan antara file asli dan file hasil kompresi.

Informasi yang ditampilkan meliputi:

- Nama file.
- Algoritma yang digunakan.
- Ukuran file asli.
- Ukuran file hasil kompresi.
- Rasio penghematan ukuran.
- Persentase ruang yang berhasil dihemat.
- Waktu proses kompresi.
- Status keberhasilan proses.

Rumus penghematan ukuran:

`((Ukuran Asli - Ukuran Hasil) / Ukuran Asli) × 100%`

Apabila ukuran hasil kompresi lebih besar daripada ukuran asli, aplikasi memberikan informasi bahwa ukuran file mengalami peningkatan, bukan penghematan.

### 6. Riwayat Kompresi dan Dekompresi

Aplikasi menyediakan fitur riwayat untuk menyimpan aktivitas pengguna.

Informasi yang disimpan meliputi:
- Nama file.
- Jenis aktivitas.
- Algoritma yang digunakan.
- Ukuran file asli.
- Ukuran file hasil.
- Waktu proses.
- Tanggal aktivitas.

Riwayat disimpan menggunakan database SQLite pada `database/history.db`.

Fitur riwayat meliputi:
- Menampilkan aktivitas sebelumnya.
- Mencari data riwayat.
- Menghapus riwayat.
- Mempertahankan data riwayat meskipun aplikasi ditutup.

## Teknologi yang Digunakan

Project KRES menggunakan beberapa teknologi berikut:

| Teknologi | Kegunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| PySide6 | Framework GUI Desktop |
| SQLite | Penyimpanan riwayat aktivitas |
| SHA-256 | Validasi integritas data |
| Qt Animation | Animasi dan interaksi antarmuka |
| Git | Version control project |

## Algoritma yang Digunakan

| Algoritma | Prinsip Kerja |
|---|---|
| RLE | Mengompresi rangkaian byte berulang |
| Huffman | Pengkodean berdasarkan frekuensi kemunculan simbol |
| LZ77 | Menggunakan referensi pola data berulang |

Seluruh algoritma utama dibuat dan diimplementasikan sendiri menggunakan Python.

## Cara Kerja Sistem

Berikut alur proses kompresi file pada aplikasi KRES:

```text
Pengguna Membuka Aplikasi
          |
          v
Memilih File atau Folder
          |
          v
Memilih Algoritma Kompresi
          |
          v
Sistem Membaca Data Asli
          |
          v
Proses Kompresi
          |
          v
RLE / Huffman / LZ77
          |
          v
Penyimpanan Metadata
          |
          v
Membuat Arsip .kres
          |
          v
Menghitung Ukuran dan Waktu
          |
          v
Menampilkan Hasil Kompresi
          |
          v
Menyimpan Riwayat
```

### Alur Dekompresi

```text
Pengguna Memilih File .kres
          |
          v
Sistem Membaca Arsip
          |
          v
Membaca Metadata
          |
          v
Mengidentifikasi Algoritma
          |
          v
Proses Dekompresi
          |
          v
Memulihkan Data Asli
          |
          v
Validasi SHA-256
          |
          v
Menyimpan File Hasil
          |
          v
Mencatat Riwayat
```

## Format Arsip KRES

KRES menggunakan format arsip biner khusus dengan ekstensi `.kres`.

Arsip menyimpan informasi yang diperlukan untuk melakukan proses dekompresi, antara lain:

- Identitas atau Magic Header aplikasi.
- Jenis algoritma kompresi.
- Nama file asli.
- Ekstensi file asli.
- Ukuran data asli.
- Metadata tambahan.
- Data hasil kompresi.
- Informasi struktur folder untuk arsip folder.
- Informasi validasi integritas data.

Dengan adanya metadata tersebut, aplikasi dapat menentukan metode dekompresi yang sesuai tanpa mengharuskan pengguna memilih ulang algoritma.

## Struktur Project

```text
KRES/
├── main.py
├── requirements.txt
├── README.md
│
├── algorithms/
│   ├── __init__.py
│   ├── rle.py
│   ├── huffman.py
│   └── lz77.py
│
├── core/
│   ├── __init__.py
│   ├── archive.py
│   ├── compressor.py
│   ├── decompressor.py
│   └── file_handler.py
│
├── database/
│   ├── __init__.py
│   ├── history_db.py
│   └── history.db
│
├── gui/
│   ├── __init__.py
│   ├── styles.py
│   ├── main_window.py
│   ├── dashboard.py
│   ├── compression.py
│   ├── decompression.py
│   ├── history.py
│   └── about.py
│
├── assets/
│   └── kres_logo.svg
│
└── tests/
    └── test_kres.py
```

Catatan: File `history.db` dibuat secara otomatis ketika aplikasi dijalankan.

## Cara Instalasi di Windows

Pastikan Python sudah terinstal pada komputer.

### 1. Clone Repository

```bash
git clone https://github.com/Iqbalfiann/Kompresi-Data.git
```

### 2. Masuk ke Folder Project

```bash
cd Kompresi-Data
```

Pastikan folder project KRES berada di dalam repository tersebut sesuai struktur yang digunakan.

### 3. Membuat Virtual Environment

```bash
python -m venv .venv
```

### 4. Mengaktifkan Virtual Environment

Untuk PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Untuk Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

### 5. Instalasi Dependency

```bash
pip install -r requirements.txt
```

## Cara Menjalankan Aplikasi

Setelah dependency berhasil diinstal, jalankan aplikasi menggunakan:

```bash
python main.py
```

Jika menggunakan virtual environment secara langsung:

```powershell
.\.venv\Scripts\python.exe main.py
```

Setelah dijalankan, jendela aplikasi KRES akan terbuka dan siap digunakan.

## Cara Menggunakan Aplikasi

### Kompresi File
1. Buka aplikasi KRES.
2. Pilih menu Kompresi File.
3. Pilih file dari komputer atau gunakan Drag & Drop.
4. Pilih algoritma RLE, Huffman, atau LZ77.
5. Jalankan proses kompresi.
6. Tunggu sampai proses selesai.
7. Lihat perbandingan ukuran dan informasi hasil.
8. File hasil kompresi tersimpan dalam format `.kres`.

### Kompresi Folder
1. Buka menu Kompresi Folder.
2. Pilih folder yang ingin dikompresi.
3. Pilih algoritma kompresi.
4. Jalankan proses kompresi.
5. Tunggu hingga seluruh file selesai diproses.
6. Hasil kompresi akan disimpan sebagai satu arsip `.kres`.

### Dekompresi
1. Buka menu Dekompresi.
2. Pilih file berekstensi `.kres`.
3. Tentukan lokasi penyimpanan hasil.
4. Jalankan proses dekompresi.
5. Tunggu hingga proses selesai.
6. File atau folder asli akan dipulihkan ke lokasi tujuan.

### Melihat Riwayat
1. Buka menu Riwayat.
2. Lihat daftar aktivitas kompresi dan dekompresi.
3. Gunakan fitur pencarian jika ingin menemukan aktivitas tertentu.
4. Hapus riwayat jika diperlukan.

## Pengujian Aplikasi

Pengujian dilakukan untuk memastikan seluruh fungsi aplikasi berjalan dengan baik.

Beberapa skenario pengujian meliputi:

- Kompresi file TXT.
- Kompresi file PDF.
- Kompresi file JPG dan PNG.
- Kompresi file berukuran besar.
- Kompresi folder dengan banyak file.
- Kompresi folder bersarang.
- Pemrosesan file kosong.
- Dekompresi arsip `.kres`.
- Penanganan arsip yang rusak.
- Validasi integritas data menggunakan SHA-256.
- Pengujian penyimpanan database.
- GUI smoke test.

### Menjalankan Unit Test

Gunakan perintah berikut pada terminal:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Pengujian ini menjalankan kumpulan test yang tersedia pada folder `tests`.

## Keamanan dan Integritas Data

KRES menerapkan beberapa mekanisme untuk menjaga keamanan data selama proses kompresi dan dekompresi:

- Menggunakan SHA-256 untuk memeriksa integritas file.
- Tidak mengubah file sumber secara langsung.
- Menghindari penimpaan file yang sudah ada.
- Melakukan validasi terhadap arsip yang diproses.
- Menangani file kosong dan arsip yang tidak valid.
- Memastikan hasil dekompresi sesuai dengan data asli.

## Catatan

Hasil kompresi dapat berbeda tergantung karakteristik dan jenis data yang diproses.

File yang memiliki banyak pola berulang biasanya lebih berpotensi mendapatkan penghematan ukuran. Sementara itu, file yang sudah terkompresi seperti JPG, PNG tertentu, atau MP4 dapat menghasilkan ukuran yang sama atau bahkan lebih besar setelah proses kompresi.

KRES menampilkan hasil berdasarkan ukuran aktual dan tidak mengklaim bahwa semua file pasti menjadi lebih kecil.

## Pengembangan Selanjutnya

Aplikasi KRES masih dapat dikembangkan dengan beberapa fitur tambahan, seperti:

- Pilihan tingkat kompresi.
- Dukungan lebih banyak format arsip.
- Optimasi performa untuk file berukuran besar.
- Tampilan statistik kompresi yang lebih lengkap.
- Fitur batch processing yang lebih fleksibel.
- Pengembangan menjadi aplikasi executable `.exe`.
- Peningkatan pengalaman pengguna dan antarmuka.

## Author

**Iqbal Alfiansyah**

Universitas Pamulang  
Fakultas Ilmu Komputer  
Program Studi Teknik Informatika

---

**KRES - File Compression Tool**

*Implementasi Algoritma Kompresi Data Menggunakan Python.*