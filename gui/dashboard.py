"""
Halaman Dashboard untuk KRES - File Compression Tool.

Menampilkan ringkasan aktivitas kompresi/dekompresi, total ukuran yang berhasil
dihemat, tombol akses cepat, dan daftar aktivitas terbaru.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.file_handler import format_size
from database.history_db import HistoryDatabase
from gui.styles import StatCard


class DashboardPage(QWidget):
    """Halaman utama ringkasan aktivitas aplikasi KRES."""

    def __init__(
        self,
        db: HistoryDatabase,
        navigate_callback: Callable[[int], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.navigate_callback = navigate_callback
        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(18)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        title = QLabel("Dashboard Ringkasan")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Pantau statistik kompresi berkas, penghematan ruang penyimpanan, dan aktivitas terbaru."
        )
        subtitle.setProperty("class", "PageSubtitle")
        header_box.addWidget(title)
        header_box.addWidget(subtitle)
        root.addLayout(header_box)

        # Kartu Statistik
        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)

        self.card_total_comp = StatCard("Total Operasi Kompresi", "0", accent="#2563EB")
        self.card_total_saved = StatCard("Total Ukuran Dihemat", "0 B", accent="#0EA5E9")
        self.card_total_decomp = StatCard("Total Dekompresi", "0", accent="#10B981")
        self.card_top_algo = StatCard("Algoritma Terfavorit", "-", accent="#1E293B")

        stats_row.addWidget(self.card_total_comp)
        stats_row.addWidget(self.card_total_saved)
        stats_row.addWidget(self.card_total_decomp)
        stats_row.addWidget(self.card_top_algo)
        root.addLayout(stats_row)

        # Kartu Aksi Cepat
        quick_card = QFrame()
        quick_card.setProperty("class", "DarkAccentCard")
        quick_layout = QHBoxLayout(quick_card)
        quick_layout.setContentsMargins(20, 16, 20, 16)
        quick_layout.setSpacing(12)

        quick_text_col = QVBoxLayout()
        quick_text_col.setSpacing(3)
        q_title = QLabel("Mulai Proses Kompresi atau Ekstraksi")
        q_title.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 700;")
        q_desc = QLabel(
            "Pilih mode kompresi file tunggal, kompresi folder lengkap, atau dekompresi arsip .kres."
        )
        q_desc.setStyleSheet("color: #CBD5E1; font-size: 12px;")
        quick_text_col.addWidget(q_title)
        quick_text_col.addWidget(q_desc)

        btn_file = QPushButton("Kompresi File")
        btn_file.setProperty("class", "PrimaryButton")
        btn_file.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_file.clicked.connect(lambda: self.navigate_callback(1))

        btn_folder = QPushButton("Kompresi Folder")
        btn_folder.setProperty("class", "SecondaryButton")
        btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_folder.clicked.connect(lambda: self.navigate_callback(2))

        btn_decomp = QPushButton("Dekompresi .kres")
        btn_decomp.setProperty("class", "SecondaryButton")
        btn_decomp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_decomp.clicked.connect(lambda: self.navigate_callback(3))

        quick_layout.addLayout(quick_text_col, stretch=1)
        quick_layout.addWidget(btn_file)
        quick_layout.addWidget(btn_folder)
        quick_layout.addWidget(btn_decomp)
        root.addWidget(quick_card)

        # Tabel Aktivitas Terbaru
        recent_card = QFrame()
        recent_card.setProperty("class", "Card")
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(18, 16, 18, 16)
        recent_layout.setSpacing(10)

        rec_header = QHBoxLayout()
        rec_title = QLabel("Aktivitas Terbaru")
        rec_title.setProperty("class", "CardTitle")
        view_all_btn = QPushButton("Lihat Semua Riwayat")
        view_all_btn.setProperty("class", "SecondaryButton")
        view_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        view_all_btn.clicked.connect(lambda: self.navigate_callback(4))
        rec_header.addWidget(rec_title)
        rec_header.addStretch()
        rec_header.addWidget(view_all_btn)
        recent_layout.addLayout(rec_header)

        self.recent_table = QTableWidget(0, 7)
        self.recent_table.setHorizontalHeaderLabels(
            [
                "Tanggal",
                "Operasi",
                "Nama File / Folder",
                "Algoritma",
                "Ukuran Asli",
                "Ukuran Hasil",
                "Status",
            ]
        )
        self.recent_table.setAlternatingRowColors(True)
        self.recent_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.recent_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.recent_table.verticalHeader().setVisible(False)
        self.recent_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        recent_layout.addWidget(self.recent_table)

        root.addWidget(recent_card, stretch=1)

    def refresh_data(self) -> None:
        """Memuat ulang statistik dan daftar aktivitas terbaru dari SQLite."""
        stats = self.db.get_summary_stats()
        self.card_total_comp.set_value(str(stats["total_compressed"]))
        self.card_total_saved.set_value(format_size(int(stats["total_saved_bytes"])))
        self.card_total_decomp.set_value(str(stats["total_decompressed"]))
        self.card_top_algo.set_value(str(stats["favorite_algorithm"]))

        records = self.db.get_records(limit=8)
        self.recent_table.setRowCount(len(records))
        for row_idx, rec in enumerate(records):
            values = [
                rec.created_at,
                rec.operation_type,
                rec.file_name,
                rec.algorithm,
                format_size(rec.original_size),
                format_size(rec.result_size),
                rec.status,
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col_idx == 2:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                    )
                self.recent_table.setItem(row_idx, col_idx, item)
