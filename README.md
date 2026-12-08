# KRES - File Compression Tool

Aplikasi desktop berbasis **Python** dan **PySide6** untuk mengompresi dan mendekompresi file maupun folder ke dalam format arsip biner mandiri berekstensi `.kres`. Seluruh algoritma kompresi (**RLE**, **Huffman Coding**, dan **LZ77**) diimplementasikan secara mandiri tanpa menggunakan library kompresi siap pakai seperti `zlib`, `gzip`, `bz2`, atau `zipfile`.

## Fitur Utama

- **Kompresi File Tunggal (`.kres`)**: Mendukung berbagai jenis berkas (PDF, DOCX, TXT, JPG, PNG, MP4, file biner, maupun file kosong) dengan dukungan *Drag & Drop*.
- **Kompresi Folder**: Memproses seluruh file dan subfolder sekaligus dengan mempertahankan struktur direktori aslinya (termasuk folder kosong) ke dalam satu arsip `.kres`.
- **Dekompresi Otomatis & Aman**: Membaca metadata `.kres`, memilih algoritma yang sesuai secara otomatis, memulihkan nama & ekstensi asli tanpa menimpa file sumber, serta memvalidasi integritas data 100% menggunakan **SHA-256**.
- **Analisis Perbandingan Hasil**: Menampilkan ukuran asli, ukuran hasil, rasio penghematan (`((Ukuran Asli - Ukuran Hasil) / Ukuran Asli) × 100%`), peringatan otomatis jika ukuran mengalami peningkatan, dan waktu proses.
- **Riwayat Persisten (`database/history.db`)**: Menyimpan catatan kompresi & dekompresi di SQLite lengkap dengan pencarian dan hapus riwayat.

## Struktur Project

```text
KRES/
├── main.py
├── requirements.txt
├── README.md
├── algorithms/
│   ├── __init__.py
│   ├── rle.py
│   ├── huffman.py
│   └── lz77.py
├── core/
│   ├── __init__.py
│   ├── archive.py
│   ├── compressor.py
│   ├── decompressor.py
│   └── file_handler.py
├── database/
│   ├── __init__.py
│   ├── history_db.py
│   └── history.db          (dibuat otomatis saat aplikasi berjalan)
├── gui/
│   ├── __init__.py
│   ├── styles.py
│   ├── main_window.py
│   ├── dashboard.py
│   ├── compression.py
│   ├── decompression.py
│   ├── history.py
│   └── about.py
├── assets/
│   └── kres_logo.svg
└── tests/
    └── test_kres.py
```

## Cara Instalasi Dependency di Windows

Buka PowerShell atau Command Prompt di dalam folder `KRES`:

```powershell
# 1. Buat virtual environment (disarankan)
python -m venv .venv

# 2. Aktifkan virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Instal dependency
pip install -r requirements.txt
```

## Cara Menjalankan Aplikasi di Windows

```powershell
.\.venv\Scripts\python.exe main.py
```

(Atau `python main.py` jika virtual environment sudah aktif.)

## Cara Melakukan Pengujian

Jalankan unit test dan pengujian *end-to-end* (TXT, PDF, JPG, PNG, file besar, folder bersarang, file kosong, arsip korup, SHA-256, database, dan GUI *smoke test*):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
