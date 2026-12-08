"""
Halaman Dekompresi Arsip `.kres` untuk KRES.

Membaca metadata dan algoritma dari file `.kres`, mengekstrak isi file atau
folder ke direktori tujuan yang dipilih pengguna, dan memverifikasi SHA-256.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.archive import ArchiveInfo, KresArchiveError, inspect_archive
from core.decompressor import DecompressionResult, decompress_archive
from core.file_handler import format_size
from database.history_db import HistoryDatabase
from gui.styles import DropZoneWidget, run_in_thread


class DecompressionPage(QWidget):
    """Halaman GUI untuk mendekode file `.kres` kembali ke kondisi aslinya."""

    historyUpdated = Signal()

    def __init__(self, db: HistoryDatabase, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._selected_archive: Optional[Path] = None
        self._archive_info: Optional[ArchiveInfo] = None
        self._last_output_path: Optional[Path] = None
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

        title = QLabel("Dekompresi File .kres")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Kembalikan file atau folder dari arsip .kres ke bentuk aslinya dengan verifikasi SHA-256."
        )
        subtitle.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # Drop Zone khusus .kres
        self.drop_zone = DropZoneWidget(
            mode="kres",
            title="Tarik & lepas file .kres ke sini",
            subtitle="Metadata algoritma, nama asli, dan integritas arsip akan diperiksa otomatis",
            button_text="Pilih File .kres",
            on_browse=self._browse_archive,
        )
        self.drop_zone.pathSelected.connect(self._set_selected_archive)
        root.addWidget(self.drop_zone)

        # Kartu Metadata Arsip
        meta_card = QFrame()
        meta_card.setProperty("class", "Card")
        meta_layout = QVBoxLayout(meta_card)
        meta_layout.setContentsMargins(18, 14, 18, 14)
        meta_layout.setSpacing(10)

        meta_title = QLabel("Informasi Metadata Arsip .kres")
        meta_title.setProperty("class", "CardTitle")
        meta_layout.addWidget(meta_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(7)
        self._meta_fields = {}
        meta_items = [
            ("mode", "Tipe Arsip"),
            ("algorithm", "Algoritma Kompresi"),
            ("root_name", "Nama Asli / Folder"),
            ("items", "Jumlah Isi"),
            ("orig_size", "Ukuran Asli"),
            ("archive_size", "Ukuran Arsip .kres"),
            ("created", "Tanggal Dibuat"),
            ("sha256", "Checksum SHA-256"),
        ]
        for idx, (key, label_txt) in enumerate(meta_items):
            r = idx // 2
            c = (idx % 2) * 2
            lbl = QLabel(label_txt + ":")
            lbl.setStyleSheet("color: #64748B; font-size: 12px; font-weight: 500;")
            val = QLabel("-")
            val.setStyleSheet("color: #0F172A; font-size: 13px; font-weight: 600;")
            val.setWordWrap(True)
            grid.addWidget(lbl, r, c)
            grid.addWidget(val, r, c + 1)
            self._meta_fields[key] = val

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        meta_layout.addLayout(grid)

        # Lokasi Output
        out_row = QHBoxLayout()
        out_row.setSpacing(10)
        out_lbl = QLabel("Folder Tujuan Ekstraksi:")
        out_lbl.setStyleSheet("color: #64748B; font-weight: 500;")
        self.output_dir_edit = QLineEdit()
        self.output_dir_edit.setPlaceholderText("Pilih folder tempat menyimpan hasil dekompresi...")
        self.browse_dir_btn = QPushButton("Pilih Folder")
        self.browse_dir_btn.setProperty("class", "SecondaryButton")
        self.browse_dir_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_dir_btn.clicked.connect(self._browse_output_dir)

        out_row.addWidget(out_lbl)
        out_row.addWidget(self.output_dir_edit, stretch=1)
        out_row.addWidget(self.browse_dir_btn)
        meta_layout.addSpacing(4)
        meta_layout.addLayout(out_row)

        root.addWidget(meta_card)

        # Tombol Ekstrak & Progress
        action_card = QFrame()
        action_card.setProperty("class", "Card")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(18, 14, 18, 14)
        action_layout.setSpacing(10)

        btn_row = QHBoxLayout()
        self.status_lbl = QLabel("Pilih file .kres untuk memulai dekompresi.")
        self.status_lbl.setProperty("class", "MutedText")

        self.open_folder_btn = QPushButton("Buka Folder Hasil")
        self.open_folder_btn.setProperty("class", "SecondaryButton")
        self.open_folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_folder_btn.setVisible(False)
        self.open_folder_btn.clicked.connect(self._open_result_folder)

        self.start_btn = QPushButton("Mulai Dekompresi")
        self.start_btn.setProperty("class", "PrimaryButton")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_btn.setMinimumWidth(175)
        self.start_btn.clicked.connect(self._start_decompression)

        btn_row.addWidget(self.status_lbl, stretch=1)
        btn_row.addWidget(self.open_folder_btn)
        btn_row.addWidget(self.start_btn)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.result_banner = QLabel(
            "Status integritas SHA-256 akan ditampilkan setelah dekompresi selesai."
        )
        self.result_banner.setWordWrap(True)
        self.result_banner.setStyleSheet(
            "background-color: #F8FAFC; color: #334155; padding: 10px 12px; "
            "border-radius: 8px; border: 1px solid #E2E8F0; font-size: 12.5px;"
        )

        action_layout.addLayout(btn_row)
        action_layout.addWidget(self.progress_bar)
        action_layout.addWidget(self.result_banner)
        root.addWidget(action_card)
        root.addStretch()

    def _browse_archive(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Arsip KRES", "", "Arsip KRES (*.kres);;Semua File (*.*)"
        )
        if file_path:
            self._set_selected_archive(file_path)

    def _clear_metadata_view(self) -> None:
        for lbl in self._meta_fields.values():
            lbl.setText("-")

    def _set_selected_archive(self, path_str: str) -> None:
        p = Path(path_str)
        self.open_folder_btn.setVisible(False)
        self.progress_bar.setValue(0)

        try:
            info = inspect_archive(p)
        except KresArchiveError as exc:
            self._selected_archive = None
            self._archive_info = None
            self._clear_metadata_view()
            self.status_lbl.setText("File .kres tidak valid atau rusak.")
            self.result_banner.setText(f"Validasi gagal: {exc}")
            self.result_banner.setStyleSheet(
                "background-color: #FEF2F2; color: #991B1B; padding: 10px 12px; "
                "border-radius: 8px; border: 1px solid #FECACA; font-weight: 600;"
            )
            QMessageBox.critical(self, "Arsip .kres Tidak Valid", str(exc))
            return

        self._selected_archive = p
        self._archive_info = info
        self.output_dir_edit.setText(str(p.parent))

        dt_str = datetime.fromtimestamp(info.created_timestamp).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        items_str = (
            "1 file"
            if info.mode == 1
            else f"{len(info.entries)} file, {len(info.directories)} subfolder"
        )
        short_hash = (
            info.primary_sha256_hex[:24] + "..."
            if len(info.primary_sha256_hex) > 24
            else info.primary_sha256_hex
        )

        self._meta_fields["mode"].setText(info.mode_label)
        self._meta_fields["algorithm"].setText(info.algorithm_name)
        self._meta_fields["root_name"].setText(info.root_name)
        self._meta_fields["items"].setText(items_str)
        self._meta_fields["orig_size"].setText(format_size(info.total_original_size))
        self._meta_fields["archive_size"].setText(format_size(info.archive_file_size))
        self._meta_fields["created"].setText(dt_str)
        self._meta_fields["sha256"].setText(short_hash)
        self._meta_fields["sha256"].setToolTip(info.primary_sha256_hex)

        self.status_lbl.setText(f"Arsip '{p.name}' valid dan siap didekompresi.")
        self.result_banner.setText(
            f"Header arsip valid. Algoritma terdeteksi: {info.algorithm_name}. "
            "Pilih folder tujuan lalu klik 'Mulai Dekompresi'."
        )
        self.result_banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1E40AF; padding: 10px 12px; "
            "border-radius: 8px; border: 1px solid #BFDBFE; font-weight: 600;"
        )

    def _browse_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Pilih Folder Tujuan Dekompresi"
        )
        if folder:
            self.output_dir_edit.setText(folder)

    def _set_busy(self, busy: bool) -> None:
        self.start_btn.setDisabled(busy)
        self.drop_zone.browse_btn.setDisabled(busy)
        self.browse_dir_btn.setDisabled(busy)

    def _start_decompression(self) -> None:
        if self._selected_archive is None or not self._selected_archive.exists():
            QMessageBox.warning(
                self, "Pilih Arsip", "Silakan pilih file .kres yang valid terlebih dahulu."
            )
            return

        out_dir_str = self.output_dir_edit.text().strip()
        if not out_dir_str:
            QMessageBox.warning(
                self, "Folder Tujuan Kosong", "Silakan pilih lokasi folder penyimpanan hasil."
            )
            return

        out_dir = Path(out_dir_str)
        self._set_busy(True)
        self.open_folder_btn.setVisible(False)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Memulai proses dekompresi...")

        self._active_thread, self._active_worker = run_in_thread(
            self,
            decompress_archive,
            (self._selected_archive, out_dir),
            on_progress=self._on_progress,
            on_finished=self._on_finished,
            on_error=self._on_error,
        )

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_finished(self, result: DecompressionResult) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(100)
        self.status_lbl.setText("Dekompresi berhasil & integritas data terverifikasi.")

        out_p = Path(result.output_path)
        self._last_output_path = out_p if out_p.is_dir() else out_p.parent
        self.open_folder_btn.setVisible(True)

        self.result_banner.setText(
            f"BERHASIL — File/Folder dipulihkan ke: {result.output_path}\n"
            f"Algoritma: {result.algorithm} | Ukuran Dipulihkan: {format_size(result.restored_size)} "
            f"| Waktu: {result.duration_seconds:.3f} detik | Verifikasi SHA-256: 100% Identik"
        )
        self.result_banner.setStyleSheet(
            "background-color: #DCFCE7; color: #166534; padding: 10px 12px; "
            "border-radius: 8px; border: 1px solid #BBF7D0; font-weight: 600;"
        )

        self.db.add_record(
            operation_type="Dekompresi",
            file_name=result.archive_name,
            algorithm=result.algorithm,
            original_size=result.archive_size,
            result_size=result.restored_size,
            ratio_percent=result.ratio_percent,
            duration_seconds=result.duration_seconds,
            status="Berhasil",
            sha256=result.sha256_hex,
            source_path=result.archive_path,
            output_path=result.output_path,
        )
        self.historyUpdated.emit()

    def _on_error(self, err_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Dekompresi gagal.")
        self.result_banner.setText(f"GAGAL — {err_msg}")
        self.result_banner.setStyleSheet(
            "background-color: #FEF2F2; color: #991B1B; padding: 10px 12px; "
            "border-radius: 8px; border: 1px solid #FECACA; font-weight: 600;"
        )

        if self._selected_archive:
            self.db.add_record(
                operation_type="Dekompresi",
                file_name=self._selected_archive.name,
                algorithm=self._archive_info.algorithm_name if self._archive_info else "-",
                original_size=self._selected_archive.stat().st_size
                if self._selected_archive.exists()
                else 0,
                result_size=0,
                ratio_percent=0.0,
                duration_seconds=0.0,
                status="Gagal",
                source_path=str(self._selected_archive),
            )
            self.historyUpdated.emit()
        QMessageBox.critical(self, "Gagal Mendekompresi", err_msg)

    def _open_result_folder(self) -> None:
        if self._last_output_path and self._last_output_path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._last_output_path)))
