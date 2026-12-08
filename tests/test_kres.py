"""
Pengujian Komprehensif KRES - File Compression Tool.

Menguji:
1. Algoritma mandiri RLE, Huffman, dan LZ77 (data kosong, 1-simbol, berulang, acak, korup).
2. Kompresi & dekompresi file TXT, PDF, JPG, PNG, file besar, dan file kosong dengan SHA-256.
3. Kompresi & dekompresi folder berisi banyak file, subfolder, dan subfolder kosong.
4. Validasi arsip .kres rusak, terpotong, bukan .kres, dan proteksi path traversal.
5. Persistensi SQLite database/history.db dan smoke test GUI PySide6.
"""

from __future__ import annotations

import hashlib
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from algorithms.huffman import HuffmanCompressor
from algorithms.lz77 import LZ77Compressor
from algorithms.rle import RLECompressor
from core.archive import KresArchiveError, inspect_archive
from core.compressor import compress_file, compress_folder
from core.decompressor import decompress_archive
from core.file_handler import validate_safe_relative_path
from database.history_db import HistoryDatabase


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestAlgorithms(unittest.TestCase):
    """Pengujian unit untuk algoritma RLE, Huffman, dan LZ77."""

    def setUp(self) -> None:
        self.algos = [RLECompressor(), HuffmanCompressor(), LZ77Compressor()]

    def test_empty_and_single_byte(self) -> None:
        samples = [b"", b"A", b"\x00", b"Z" * 1000, bytes(range(256))]
        for algo in self.algos:
            for sample in samples:
                with self.subTest(algo=algo.NAME, length=len(sample)):
                    comp = algo.compress(sample)
                    decomp = algo.decompress(comp)
                    self.assertEqual(decomp, sample)

    def test_repetitive_and_incompressible_data(self) -> None:
        repetitive = (b"KRES_COMPRESSION_TEST_PATTERN_" * 400) + (b"\xAA" * 1200)
        # Pseudo-random incompressible payload
        incompressible = hashlib.sha512(b"seed-1").digest() * 200
        incompressible = bytes(
            (incompressible[i] ^ ((i * 73) & 0xFF)) for i in range(len(incompressible))
        )

        for algo in self.algos:
            with self.subTest(algo=algo.NAME, case="repetitive"):
                comp = algo.compress(repetitive)
                self.assertLess(len(comp), len(repetitive))
                self.assertEqual(algo.decompress(comp), repetitive)

            with self.subTest(algo=algo.NAME, case="incompressible"):
                comp = algo.compress(incompressible)
                self.assertEqual(algo.decompress(comp), incompressible)

    def test_corrupted_algorithm_streams_raise_value_error(self) -> None:
        sample = b"Data teks pengujian integritas algoritma KRES!" * 20
        for algo in self.algos:
            comp = algo.compress(sample)
            truncated = comp[:-3]
            with self.subTest(algo=algo.NAME):
                with self.assertRaises(ValueError):
                    algo.decompress(truncated)


class TestEndToEndKres(unittest.TestCase):
    """Pengujian penuh kompresi/dekompresi file, folder, arsip korup, dan SHA-256."""

    def setUp(self) -> None:
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="kres_test_"))

    def tearDown(self) -> None:
        import shutil

        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _make_sample_files(self) -> dict[str, Path]:
        files: dict[str, Path] = {}

        # 1. TXT
        txt = self.tmp_dir / "catatan_kuliah.txt"
        txt.write_text(
            "Algoritma Kompresi Data: RLE, Huffman Coding, dan LZ77.\n" * 250,
            encoding="utf-8",
        )
        files["txt"] = txt

        # 2. PDF (struktur PDF valid sederhana)
        pdf = self.tmp_dir / "dokumen_uji.pdf"
        pdf_bytes = (
            b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            b"3 0 obj<< /Type /Page /Parent 2 0 R >>endobj\n"
            + (b"%StreamPayloadData0123456789ABCDEF\n" * 180)
            + b"%%EOF\n"
        )
        pdf.write_bytes(pdf_bytes)
        files["pdf"] = pdf

        # 3. JPG & PNG biner realistis
        jpg = self.tmp_dir / "foto_uji.jpg"
        jpg.write_bytes(
            b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            + os.urandom(4096)
            + b"\xFF\xD9"
        )
        files["jpg"] = jpg

        png = self.tmp_dir / "gambar_uji.png"
        png_ihdr = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x10\x00\x00\x00\x10\x08\x06\x00\x00\x00"
        png.write_bytes(png_ihdr + (b"\x00\xFF\xAA\x55" * 1024) + b"\x00\x00\x00\x00IEND\xaeB`\x82")
        files["png"] = png

        # 4. File kosong
        empty = self.tmp_dir / "kosong.dat"
        empty.write_bytes(b"")
        files["empty"] = empty

        # 5. File berukuran besar (~1.5 MB)
        large = self.tmp_dir / "data_besar.log"
        chunk = (
            b"2026-12-06 INFO KRES-BENCHMARK status=OK user=mahasiswa payload=abcdef123456\n"
        )
        large.write_bytes(chunk * 20000)
        files["large"] = large

        return files

    def test_all_file_types_across_all_algorithms(self) -> None:
        sample_files = self._make_sample_files()
        out_extract_root = self.tmp_dir / "extracted"
        out_extract_root.mkdir()

        for kind, src_path in sample_files.items():
            orig_hash = sha256_file(src_path)
            for algo in ("RLE", "Huffman", "LZ77"):
                with self.subTest(file_kind=kind, algorithm=algo):
                    kres_path = self.tmp_dir / f"{src_path.name}.{algo}.kres"
                    comp_res = compress_file(src_path, algo, kres_path)
                    self.assertTrue(comp_res.success)
                    self.assertTrue(kres_path.exists())
                    self.assertEqual(comp_res.sha256_hex, orig_hash)

                    info = inspect_archive(kres_path)
                    self.assertEqual(info.algorithm_name, algo)
                    self.assertEqual(info.root_name, src_path.name)
                    self.assertEqual(info.original_extension, src_path.suffix)

                    extract_dir = out_extract_root / f"{kind}_{algo}"
                    decomp_res = decompress_archive(kres_path, extract_dir)
                    self.assertTrue(decomp_res.success)
                    self.assertTrue(decomp_res.sha256_verified)

                    restored_path = Path(decomp_res.output_path)
                    self.assertEqual(restored_path.name, src_path.name)
                    self.assertEqual(sha256_file(restored_path), orig_hash)

    def test_never_overwrites_original_file(self) -> None:
        src = self.tmp_dir / "penting.txt"
        src.write_text("Data penting tidak boleh tertimpa!", encoding="utf-8")
        kres_path = self.tmp_dir / "penting.txt.kres"
        compress_file(src, "Huffman", kres_path)

        # Ekstrak di folder yang sama di mana file asli masih ada
        res = decompress_archive(kres_path, self.tmp_dir)
        restored = Path(res.output_path)
        self.assertNotEqual(restored.resolve(), src.resolve())
        self.assertTrue(src.exists())
        self.assertTrue(restored.exists())
        self.assertEqual(sha256_file(restored), sha256_file(src))

    def test_folder_compression_and_decompression_preserves_tree(self) -> None:
        src_folder = self.tmp_dir / "ProyekSaya"
        (src_folder / "dokumen" / "sub").mkdir(parents=True)
        (src_folder / "folder_kosong").mkdir()

        f1 = src_folder / "readme.txt"
        f2 = src_folder / "dokumen" / "laporan.txt"
        f3 = src_folder / "dokumen" / "sub" / "biner.bin"
        f4 = src_folder / "nol.txt"

        f1.write_text("Halo KRES!", encoding="utf-8")
        f2.write_text("Isi laporan " * 300, encoding="utf-8")
        f3.write_bytes(bytes(range(256)) * 10)
        f4.write_bytes(b"")

        for algo in ("RLE", "Huffman", "LZ77"):
            with self.subTest(algorithm=algo):
                kres_archive = self.tmp_dir / f"ProyekSaya_{algo}.kres"
                comp_res = compress_folder(src_folder, algo, kres_archive)
                self.assertTrue(comp_res.success)
                self.assertEqual(comp_res.file_count, 4)

                extract_parent = self.tmp_dir / f"hasil_{algo}"
                decomp_res = decompress_archive(kres_archive, extract_parent)
                self.assertTrue(decomp_res.success)

                restored_root = Path(decomp_res.output_path)
                self.assertTrue((restored_root / "folder_kosong").is_dir())
                self.assertEqual(sha256_file(restored_root / "readme.txt"), sha256_file(f1))
                self.assertEqual(
                    sha256_file(restored_root / "dokumen" / "laporan.txt"),
                    sha256_file(f2),
                )
                self.assertEqual(
                    sha256_file(restored_root / "dokumen" / "sub" / "biner.bin"),
                    sha256_file(f3),
                )
                self.assertEqual(sha256_file(restored_root / "nol.txt"), sha256_file(f4))

    def test_corrupted_and_invalid_kres_rejected(self) -> None:
        # Bukan file .kres
        fake = self.tmp_dir / "palsu.kres"
        fake.write_bytes(b"Ini bukan arsip KRES sama sekali" * 4)
        with self.assertRaises(KresArchiveError):
            decompress_archive(fake, self.tmp_dir / "out1")

        # File .kres asli yang dirusak 1 byte di tengahnya
        src = self.tmp_dir / "asli.txt"
        src.write_text("Integritas data harus dijaga ketat!" * 20, encoding="utf-8")
        valid_kres = self.tmp_dir / "valid.kres"
        compress_file(src, "LZ77", valid_kres)

        corrupted_bytes = bytearray(valid_kres.read_bytes())
        corrupted_bytes[len(corrupted_bytes) // 2] ^= 0xFF
        corrupt_kres = self.tmp_dir / "corrupt.kres"
        corrupt_kres.write_bytes(bytes(corrupted_bytes))

        with self.assertRaises(KresArchiveError):
            decompress_archive(corrupt_kres, self.tmp_dir / "out2")

        # Path traversal validator
        with self.assertRaises(ValueError):
            validate_safe_relative_path("../../Windows/system32/cmd.exe")


class TestHistoryDatabaseAndGUI(unittest.TestCase):
    """Pengujian persistensi database SQLite dan smoke test GUI PySide6."""

    def test_history_database_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "history.db"
            db = HistoryDatabase(db_path)
            rec_id = db.add_record(
                operation_type="Kompresi File",
                file_name="uji.txt",
                algorithm="Huffman",
                original_size=1000,
                result_size=400,
                ratio_percent=60.0,
                duration_seconds=0.02,
                status="Berhasil",
                sha256="abc123",
            )
            self.assertGreater(rec_id, 0)

            # Buka ulang instance baru untuk memverifikasi persistensi
            db_reopened = HistoryDatabase(db_path)
            records = db_reopened.get_records(search_query="Huffman")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].file_name, "uji.txt")

            stats = db_reopened.get_summary_stats()
            self.assertEqual(stats["total_compressed"], 1)
            self.assertEqual(stats["total_saved_bytes"], 600)

            db_reopened.delete_record(rec_id)
            self.assertEqual(len(db_reopened.get_records()), 0)

    def test_gui_smoke_offscreen(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from gui.main_window import KresMainWindow

        app = QApplication.instance() or QApplication([])
        win = KresMainWindow()
        for page_idx in range(6):
            win.switch_page(page_idx, animate=False)
            self.assertEqual(win.stack.currentIndex(), page_idx)
        win.close()
        app.processEvents()

    def test_gui_animated_transitions_and_sidebar(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from gui.main_window import KresMainWindow

        app = QApplication.instance() or QApplication([])
        win = KresMainWindow()
        win.show()
        app.processEvents()

        # Catat geometri awal sidebar dan seluruh tombol navigasi
        initial_sidebar_geo = win.sidebar.geometry()
        initial_btn_geos = [btn.geometry() for btn in win._nav_buttons]

        # Uji fade-in sederhana pada area konten (durasi 175 ms)
        win.switch_page(1, animate=True)
        self.assertIsNotNone(win.stack._fade_anim)
        self.assertEqual(win.stack._fade_anim.duration(), 175)
        self.assertEqual(win.sidebar.geometry(), initial_sidebar_geo)
        self.assertEqual([btn.geometry() for btn in win._nav_buttons], initial_btn_geos)

        # Klik cepat berulang ke halaman lain: tidak ada animasi bertabrakan, sidebar tetap diam
        first_anim = win.stack._fade_anim
        win.switch_page(3, animate=True)
        win.switch_page(5, animate=True)
        app.processEvents()
        self.assertIsNot(win.stack._fade_anim, first_anim)
        self.assertEqual(win.stack.currentIndex(), 5)
        self.assertEqual(win.sidebar.geometry(), initial_sidebar_geo)
        self.assertEqual([btn.geometry() for btn in win._nav_buttons], initial_btn_geos)

        # Tunggu hingga fade selesai (175 ms + margin)
        QTest.qWait(250)
        self.assertIsNone(win.stack._fade_anim)
        self.assertIsNone(win.stack.widget(5).graphicsEffect())
        self.assertEqual(win.sidebar.geometry(), initial_sidebar_geo)
        self.assertEqual([btn.geometry() for btn in win._nav_buttons], initial_btn_geos)

        win.close()
        app.processEvents()


if __name__ == "__main__":
    unittest.main(verbosity=2)
