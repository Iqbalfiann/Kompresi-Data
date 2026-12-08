"""
Halaman Riwayat Aktivitas untuk KRES.

Menampilkan seluruh riwayat kompresi dan dekompresi dari database SQLite,
lengkap dengan pencarian real-time serta fitur hapus riwayat satuan/semua.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.file_handler import format_size
from database.history_db import HistoryDatabase


class HistoryPage(QWidget):
    """Halaman tabel riwayat kompresi dan dekompresi yang persisten."""

    historyChanged = Signal()

    def __init__(self, db: HistoryDatabase, parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self._build_ui()
        self.refresh_table()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        title = QLabel("Riwayat Kompresi & Dekompresi")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Seluruh aktivitas tersimpan otomatis di database lokal (history.db) dan tetap ada saat aplikasi ditutup."
        )
        subtitle.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # Bar Kontrol Pencarian & Hapus
        controls_card = QFrame()
        controls_card.setProperty("class", "Card")
        ctrl_layout = QHBoxLayout(controls_card)
        ctrl_layout.setContentsMargins(16, 12, 16, 12)
        ctrl_layout.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Cari berdasarkan nama file, algoritma (RLE/Huffman/LZ77), operasi, atau status..."
        )
        self.search_input.textChanged.connect(self.refresh_table)

        self.delete_selected_btn = QPushButton("Hapus Terpilih")
        self.delete_selected_btn.setProperty("class", "SecondaryButton")
        self.delete_selected_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_selected_btn.clicked.connect(self._delete_selected)

        self.clear_all_btn = QPushButton("Hapus Semua Riwayat")
        self.clear_all_btn.setProperty("class", "DangerButton")
        self.clear_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_all_btn.clicked.connect(self._clear_all)

        ctrl_layout.addWidget(self.search_input, stretch=1)
        ctrl_layout.addWidget(self.delete_selected_btn)
        ctrl_layout.addWidget(self.clear_all_btn)
        root.addWidget(controls_card)

        # Tabel Riwayat
        table_card = QFrame()
        table_card.setProperty("class", "Card")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(16, 14, 16, 14)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            [
                "ID",
                "Tanggal",
                "Operasi",
                "Nama File / Folder",
                "Algoritma",
                "Ukuran Asli",
                "Ukuran Hasil",
                "Rasio",
                "Status",
            ]
        )
        self.table.setColumnHidden(0, True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        table_layout.addWidget(self.table)
        root.addWidget(table_card, stretch=1)

    def refresh_table(self) -> None:
        query = self.search_input.text() if hasattr(self, "search_input") else ""
        records = self.db.get_records(search_query=query)
        self.table.setRowCount(len(records))

        for row_idx, rec in enumerate(records):
            ratio_text = (
                "-" if rec.operation_type == "Dekompresi" else f"{rec.ratio_percent:.2f}%"
            )
            values = [
                str(rec.id),
                rec.created_at,
                rec.operation_type,
                rec.file_name,
                rec.algorithm,
                format_size(rec.original_size),
                format_size(rec.result_size),
                ratio_text,
                rec.status,
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col_idx == 3:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                    )
                    item.setToolTip(f"Sumber: {rec.source_path}\nOutput: {rec.output_path}")
                self.table.setItem(row_idx, col_idx, item)

    def _delete_selected(self) -> None:
        selected_rows = sorted(
            {idx.row() for idx in self.table.selectionModel().selectedRows()},
            reverse=True,
        )
        if not selected_rows:
            QMessageBox.information(
                self, "Pilih Baris", "Pilih minimal satu baris riwayat yang ingin dihapus."
            )
            return

        reply = QMessageBox.question(
            self,
            "Konfirmasi Hapus",
            f"Hapus {len(selected_rows)} catatan riwayat yang dipilih?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        for row in selected_rows:
            id_item = self.table.item(row, 0)
            if id_item is not None:
                self.db.delete_record(int(id_item.text()))

        self.refresh_table()
        self.historyChanged.emit()

    def _clear_all(self) -> None:
        if self.table.rowCount() == 0:
            QMessageBox.information(self, "Riwayat Kosong", "Tidak ada riwayat untuk dihapus.")
            return

        reply = QMessageBox.question(
            self,
            "Hapus Semua Riwayat",
            "Apakah Anda yakin ingin menghapus seluruh riwayat kompresi dan dekompresi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.db.clear_history()
        self.refresh_table()
        self.historyChanged.emit()
