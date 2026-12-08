"""
Halaman Kompresi File dan Kompresi Folder untuk KRES.

Menyediakan:
- FileCompressionPage: Drag & drop file, pemilihan algoritma (RLE, Huffman, LZ77),
  kompresi ke arsip .kres, progress bar, dan panel perbandingan hasil.
- FolderCompressionPage: Pemilihan/drag & drop folder, pemindaian rekursif,
  kompresi seluruh isi folder ke satu file .kres, progress bar, dan ringkasan hasil.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.compressor import CompressionResult, compress_file, compress_folder
from core.file_handler import format_size
from database.history_db import HistoryDatabase
from gui.styles import DropZoneWidget, ResultComparisonCard, run_in_thread


def _build_algorithm_selector(parent: QWidget) -> tuple[QFrame, QButtonGroup]:
    """Membuat kartu pilihan algoritma RLE, Huffman, dan LZ77 yang seragam."""
    card = QFrame(parent)
    card.setProperty("class", "Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.setSpacing(10)

    title = QLabel("Pilih Algoritma Kompresi")
    title.setProperty("class", "CardTitle")
    layout.addWidget(title)

    btn_group = QButtonGroup(card)
    row = QHBoxLayout()
    row.setSpacing(12)

    options = [
        ("RLE", "RLE (Run-Length Encoding)\nOptimal untuk data dengan byte berulang."),
        ("Huffman", "Huffman Coding\nOptimal untuk teks & data berpola frekuensi."),
        ("LZ77", "LZ77 (Sliding Window)\nOptimal untuk pola substring berulang."),
    ]

    for idx, (algo_key, label_text) in enumerate(options):
        rb = QRadioButton(label_text)
        rb.setProperty("class", "AlgoRadio")
        rb.setProperty("algoName", algo_key)
        rb.setCursor(Qt.CursorShape.PointingHandCursor)
        if idx == 1:  # Default ke Huffman
            rb.setChecked(True)
        btn_group.addButton(rb, idx)
        row.addWidget(rb)

    layout.addLayout(row)
    return card, btn_group


def _selected_algorithm(btn_group: QButtonGroup) -> str:
    checked = btn_group.checkedButton()
    if checked is None:
        return "Huffman"
    return str(checked.property("algoName"))


class FileCompressionPage(QWidget):
    """Halaman GUI untuk mengompresi satu file asli menjadi `.kres`."""

    historyUpdated = Signal()

    def __init__(self, db: HistoryDatabase, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._selected_file: Optional[Path] = None
        self._active_thread = None
        self._active_worker = None
        self._build_ui()

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        # Header
        title = QLabel("Kompresi File")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Kompresi satu berkas (PDF, DOCX, TXT, JPG, PNG, MP4, dll.) ke format arsip .kres."
        )
        subtitle.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # Drop Zone
        self.drop_zone = DropZoneWidget(
            mode="file",
            title="Tarik & lepas file apa saja ke sini",
            subtitle="Mendukung dokumen, gambar, video, teks, dan file kosong",
            button_text="Pilih File dari Komputer",
            on_browse=self._browse_file,
        )
        self.drop_zone.pathSelected.connect(self._set_selected_file)
        root.addWidget(self.drop_zone)

        # Info File & Lokasi Output
        info_card = QFrame()
        info_card.setProperty("class", "Card")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(18, 14, 18, 14)
        info_layout.setSpacing(10)

        self.file_info_lbl = QLabel("Belum ada file yang dipilih.")
        self.file_info_lbl.setStyleSheet("color: #334155; font-weight: 600;")
        self.file_info_lbl.setWordWrap(True)
        info_layout.addWidget(self.file_info_lbl)

        out_row = QHBoxLayout()
        out_row.setSpacing(10)
        out_lbl = QLabel("Simpan sebagai (.kres):")
        out_lbl.setStyleSheet("color: #64748B; font-weight: 500;")
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Lokasi output file .kres akan terisi otomatis...")
        self.browse_out_btn = QPushButton("Ubah Lokasi")
        self.browse_out_btn.setProperty("class", "SecondaryButton")
        self.browse_out_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_out_btn.clicked.connect(self._browse_output)

        out_row.addWidget(out_lbl)
        out_row.addWidget(self.output_edit, stretch=1)
        out_row.addWidget(self.browse_out_btn)
        info_layout.addLayout(out_row)
        root.addWidget(info_card)

        # Pilihan Algoritma
        algo_card, self.algo_group = _build_algorithm_selector(self)
        root.addWidget(algo_card)

        # Tombol Aksi & Progress
        action_card = QFrame()
        action_card.setProperty("class", "Card")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(18, 14, 18, 14)
        action_layout.setSpacing(10)

        btn_row = QHBoxLayout()
        self.status_lbl = QLabel("Siap melakukan kompresi file.")
        self.status_lbl.setProperty("class", "MutedText")
        self.start_btn = QPushButton("Mulai Kompresi")
        self.start_btn.setProperty("class", "PrimaryButton")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setMinimumWidth(170)
        self.start_btn.clicked.connect(self._start_compression)
        btn_row.addWidget(self.status_lbl, stretch=1)
        btn_row.addWidget(self.start_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        action_layout.addLayout(btn_row)
        action_layout.addWidget(self.progress_bar)
        root.addWidget(action_card)

        # Panel Hasil
        self.result_card = ResultComparisonCard()
        root.addWidget(self.result_card)
        root.addStretch()

    def _browse_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File untuk Dikompresi", "", "Semua File (*.*)"
        )
        if file_path:
            self._set_selected_file(file_path)

    def _set_selected_file(self, path_str: str) -> None:
        p = Path(path_str)
        if not p.exists() or not p.is_file():
            QMessageBox.warning(self, "File Tidak Valid", "File yang dipilih tidak ditemukan.")
            return
        self._selected_file = p
        size_str = format_size(p.stat().st_size)
        ext_str = p.suffix if p.suffix else "(tanpa ekstensi)"
        self.file_info_lbl.setText(
            f"File terpilih: {p.name}   |   Ukuran: {size_str}   |   Ekstensi: {ext_str}"
        )
        self.output_edit.setText(str(p.parent / f"{p.name}.kres"))
        self.progress_bar.setValue(0)
        self.status_lbl.setText("File siap dikompresi.")

    def _browse_output(self) -> None:
        default_name = (
            str(self._selected_file.parent / f"{self._selected_file.name}.kres")
            if self._selected_file
            else "arsip.kres"
        )
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Simpan File Terkompresi", default_name, "Arsip KRES (*.kres)"
        )
        if out_path:
            if not out_path.lower().endswith(".kres"):
                out_path += ".kres"
            self.output_edit.setText(out_path)

    def _set_busy(self, busy: bool) -> None:
        self.start_btn.setDisabled(busy)
        self.drop_zone.browse_btn.setDisabled(busy)
        self.browse_out_btn.setDisabled(busy)

    def _start_compression(self) -> None:
        if self._selected_file is None or not self._selected_file.exists():
            QMessageBox.warning(
                self, "Pilih File", "Silakan pilih atau tarik file terlebih dahulu."
            )
            return

        out_text = self.output_edit.text().strip()
        out_path = Path(out_text) if out_text else None
        algo = _selected_algorithm(self.algo_group)

        self._set_busy(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setText(f"Memulai kompresi dengan algoritma {algo}...")

        self._active_thread, self._active_worker = run_in_thread(
            self,
            compress_file,
            (self._selected_file, algo, out_path),
            on_progress=self._on_progress,
            on_finished=self._on_finished,
            on_error=self._on_error,
        )

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_finished(self, result: CompressionResult) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(100)
        self.status_lbl.setText("Kompresi berhasil diselesaikan.")

        self.result_card.update_from_result(
            file_name=result.source_name,
            algorithm=result.algorithm,
            original_size_str=format_size(result.original_size),
            compressed_size_str=format_size(result.compressed_size),
            ratio_percent=result.ratio_percent,
            ratio_message=result.ratio_message,
            is_saved=result.is_size_saved,
            duration_seconds=result.duration_seconds,
            sha256_hex=result.sha256_hex,
            output_path=result.output_path,
            success=True,
        )

        self.db.add_record(
            operation_type=result.operation_type,
            file_name=result.source_name,
            algorithm=result.algorithm,
            original_size=result.original_size,
            result_size=result.compressed_size,
            ratio_percent=result.ratio_percent,
            duration_seconds=result.duration_seconds,
            status="Berhasil",
            sha256=result.sha256_hex,
            source_path=result.source_path,
            output_path=result.output_path,
        )
        self.historyUpdated.emit()

    def _on_error(self, err_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Kompresi gagal.")
        if self._selected_file:
            self.db.add_record(
                operation_type="Kompresi File",
                file_name=self._selected_file.name,
                algorithm=_selected_algorithm(self.algo_group),
                original_size=self._selected_file.stat().st_size
                if self._selected_file.exists()
                else 0,
                result_size=0,
                ratio_percent=0.0,
                duration_seconds=0.0,
                status="Gagal",
                source_path=str(self._selected_file),
            )
            self.historyUpdated.emit()
        QMessageBox.critical(self, "Gagal Mengompresi File", err_msg)


class FolderCompressionPage(QWidget):
    """Halaman GUI untuk mengompresi seluruh isi folder beserta subfoldernya."""

    historyUpdated = Signal()

    def __init__(self, db: HistoryDatabase, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._selected_folder: Optional[Path] = None
        self._active_thread = None
        self._active_worker = None
        self._build_ui()

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        title = QLabel("Kompresi Folder")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Kompresi seluruh file dan struktur subfolder ke dalam satu file arsip .kres."
        )
        subtitle.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        self.drop_zone = DropZoneWidget(
            mode="folder",
            title="Tarik & lepas folder ke sini",
            subtitle="Struktur direktori dan semua berkas di dalamnya akan dipertahankan",
            button_text="Pilih Folder dari Komputer",
            on_browse=self._browse_folder,
        )
        self.drop_zone.pathSelected.connect(self._set_selected_folder)
        root.addWidget(self.drop_zone)

        info_card = QFrame()
        info_card.setProperty("class", "Card")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(18, 14, 18, 14)
        info_layout.setSpacing(10)

        self.folder_info_lbl = QLabel("Belum ada folder yang dipilih.")
        self.folder_info_lbl.setStyleSheet("color: #334155; font-weight: 600;")
        self.folder_info_lbl.setWordWrap(True)
        info_layout.addWidget(self.folder_info_lbl)

        out_row = QHBoxLayout()
        out_row.setSpacing(10)
        out_lbl = QLabel("Simpan arsip (.kres):")
        out_lbl.setStyleSheet("color: #64748B; font-weight: 500;")
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Lokasi output file .kres akan terisi otomatis...")
        self.browse_out_btn = QPushButton("Ubah Lokasi")
        self.browse_out_btn.setProperty("class", "SecondaryButton")
        self.browse_out_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_out_btn.clicked.connect(self._browse_output)

        out_row.addWidget(out_lbl)
        out_row.addWidget(self.output_edit, stretch=1)
        out_row.addWidget(self.browse_out_btn)
        info_layout.addLayout(out_row)
        root.addWidget(info_card)

        algo_card, self.algo_group = _build_algorithm_selector(self)
        root.addWidget(algo_card)

        action_card = QFrame()
        action_card.setProperty("class", "Card")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(18, 14, 18, 14)
        action_layout.setSpacing(10)

        btn_row = QHBoxLayout()
        self.status_lbl = QLabel("Siap mengompresi folder.")
        self.status_lbl.setProperty("class", "MutedText")
        self.start_btn = QPushButton("Mulai Kompresi Folder")
        self.start_btn.setProperty("class", "PrimaryButton")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setMinimumWidth(190)
        self.start_btn.clicked.connect(self._start_compression)
        btn_row.addWidget(self.status_lbl, stretch=1)
        btn_row.addWidget(self.start_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        action_layout.addLayout(btn_row)
        action_layout.addWidget(self.progress_bar)
        root.addWidget(action_card)

        self.result_card = ResultComparisonCard()
        root.addWidget(self.result_card)
        root.addStretch()

    def _browse_folder(self) -> None:
        folder_path = QFileDialog.getExistingDirectory(
            self, "Pilih Folder untuk Dikompresi"
        )
        if folder_path:
            self._set_selected_folder(folder_path)

    def _set_selected_folder(self, path_str: str) -> None:
        p = Path(path_str)
        if not p.exists() or not p.is_dir():
            QMessageBox.warning(
                self, "Folder Tidak Valid", "Folder yang dipilih tidak ditemukan."
            )
            return

        file_count = 0
        dir_count = 0
        total_size = 0
        for item in p.rglob("*"):
            if item.is_dir():
                dir_count += 1
            elif item.is_file():
                file_count += 1
                total_size += item.stat().st_size

        self._selected_folder = p
        self.folder_info_lbl.setText(
            f"Folder terpilih: {p.name}   |   File: {file_count}   |   "
            f"Subfolder: {dir_count}   |   Total Ukuran: {format_size(total_size)}"
        )
        self.output_edit.setText(str(p.parent / f"{p.name}.kres"))
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Folder siap dikompresi.")

    def _browse_output(self) -> None:
        default_name = (
            str(self._selected_folder.parent / f"{self._selected_folder.name}.kres")
            if self._selected_folder
            else "folder.kres"
        )
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Arsip Folder", default_name, "Arsip KRES (*.kres)"
        )
        if out_path:
            if not out_path.lower().endswith(".kres"):
                out_path += ".kres"
            self.output_edit.setText(out_path)

    def _set_busy(self, busy: bool) -> None:
        self.start_btn.setDisabled(busy)
        self.drop_zone.browse_btn.setDisabled(busy)
        self.browse_out_btn.setDisabled(busy)

    def _start_compression(self) -> None:
        if self._selected_folder is None or not self._selected_folder.exists():
            QMessageBox.warning(
                self, "Pilih Folder", "Silakan pilih atau tarik folder terlebih dahulu."
            )
            return

        out_text = self.output_edit.text().strip()
        out_path = Path(out_text) if out_text else None
        algo = _selected_algorithm(self.algo_group)

        self._set_busy(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setText(f"Memulai kompresi folder dengan algoritma {algo}...")

        self._active_thread, self._active_worker = run_in_thread(
            self,
            compress_folder,
            (self._selected_folder, algo, out_path),
            on_progress=self._on_progress,
            on_finished=self._on_finished,
            on_error=self._on_error,
        )

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_finished(self, result: CompressionResult) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(100)
        self.status_lbl.setText(
            f"Kompresi folder selesai ({result.file_count} file, {result.dir_count} subfolder)."
        )

        self.result_card.update_from_result(
            file_name=f"{result.source_name}/ ({result.file_count} file)",
            algorithm=result.algorithm,
            original_size_str=format_size(result.original_size),
            compressed_size_str=format_size(result.compressed_size),
            ratio_percent=result.ratio_percent,
            ratio_message=result.ratio_message,
            is_saved=result.is_size_saved,
            duration_seconds=result.duration_seconds,
            sha256_hex=result.sha256_hex,
            output_path=result.output_path,
            success=True,
        )

        self.db.add_record(
            operation_type=result.operation_type,
            file_name=result.source_name,
            algorithm=result.algorithm,
            original_size=result.original_size,
            result_size=result.compressed_size,
            ratio_percent=result.ratio_percent,
            duration_seconds=result.duration_seconds,
            status="Berhasil",
            sha256=result.sha256_hex,
            source_path=result.source_path,
            output_path=result.output_path,
        )
        self.historyUpdated.emit()

    def _on_error(self, err_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Kompresi folder gagal.")
        if self._selected_folder:
            self.db.add_record(
                operation_type="Kompresi Folder",
                file_name=self._selected_folder.name,
                algorithm=_selected_algorithm(self.algo_group),
                original_size=0,
                result_size=0,
                ratio_percent=0.0,
                duration_seconds=0.0,
                status="Gagal",
                source_path=str(self._selected_folder),
            )
            self.historyUpdated.emit()
        QMessageBox.critical(self, "Gagal Mengompresi Folder", err_msg)
