"""
Halaman Tentang Aplikasi untuk KRES - File Compression Tool.

Menyajikan informasi aplikasi, arsitektur format `.kres`, jaminan integritas
SHA-256, serta penjelasan ringkas algoritma RLE, Huffman Coding, dan LZ77.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class AboutPage(QWidget):
    """Halaman informasi aplikasi dan edukasi algoritma kompresi."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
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

        title = QLabel("Tentang Aplikasi")
        title.setProperty("class", "PageTitle")
        subtitle = QLabel(
            "Mengenal KRES - File Compression Tool beserta tiga algoritma kompresi mandirinya."
        )
        subtitle.setProperty("class", "PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)

        # Kartu Identitas Aplikasi
        hero_card = QFrame()
        hero_card.setProperty("class", "DarkAccentCard")
        hero_layout = QVBoxLayout(hero_card)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.setSpacing(8)

        app_name = QLabel("KRES — File Compression Tool (v1.0)")
        app_name.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 700;")
        app_desc = QLabel(
            "Aplikasi desktop berbasis Python dan PySide6 untuk kompresi serta dekompresi "
            "berkas maupun folder menggunakan arsip biner mandiri ber-ekstensi .kres. "
            "Seluruh algoritma inti (RLE, Huffman, LZ77) diimplementasikan secara mandiri "
            "tanpa bergantung pada library kompresi bawaan seperti zlib atau gzip, serta "
            "dilengkapi validasi integritas SHA-256 untuk menjamin data kembali 100% identik."
        )
        app_desc.setStyleSheet("color: #CBD5E1; font-size: 13px; line-height: 1.45;")
        app_desc.setWordWrap(True)

        hero_layout.addWidget(app_name)
        hero_layout.addWidget(app_desc)
        root.addWidget(hero_card)

        # Kartu Penjelasan 3 Algoritma
        algo_row = QHBoxLayout()
        algo_row.setSpacing(14)

        algos = [
            (
                "1. RLE (Run-Length Encoding)",
                "#2563EB",
                "Mengompresi deretan byte yang muncul berulang secara berurutan menjadi "
                "pasangan panjang pengulangan dan nilai byte (skema PackBits-style). "
                "Sangat cepat dan efektif pada data dengan pola pengulangan panjang "
                "seperti gambar bitmap polos, data log repetitif, atau blok byte nol.",
            ),
            (
                "2. Huffman Coding",
                "#0EA5E9",
                "Menghitung frekuensi kemunculan setiap byte (0–255) untuk membangun pohon "
                "biner Huffman. Byte yang paling sering muncul diberi kode biner pendek, "
                "sedangkan byte jarang diberi kode lebih panjang. Sangat baik untuk file "
                "teks (TXT, CSV, JSON, kode sumber) dan dokumen terstruktur.",
            ),
            (
                "3. LZ77 (Lempel-Ziv 77)",
                "#10B981",
                "Menggunakan Sliding Window (jendela data terdahulu) dan Look-Ahead Buffer "
                "untuk mengganti pola urutan byte yang pernah muncul dengan referensi "
                "(offset, panjang). Efektif untuk data dengan banyak pengulangan frasa, "
                "dokumen teks besar, dan struktur data campuran.",
            ),
        ]

        for heading, accent, body in algos:
            card = QFrame()
            card.setProperty("class", "Card")
            c_layout = QVBoxLayout(card)
            c_layout.setContentsMargins(18, 16, 18, 16)
            c_layout.setSpacing(8)

            bar = QFrame()
            bar.setFixedSize(42, 4)
            bar.setStyleSheet(f"background-color: {accent}; border-radius: 2px;")

            h_lbl = QLabel(heading)
            h_lbl.setProperty("class", "CardTitle")
            h_lbl.setWordWrap(True)

            b_lbl = QLabel(body)
            b_lbl.setStyleSheet("color: #475569; font-size: 12.5px; line-height: 1.45;")
            b_lbl.setWordWrap(True)

            c_layout.addWidget(bar)
            c_layout.addWidget(h_lbl)
            c_layout.addWidget(b_lbl)
            c_layout.addStretch()
            algo_row.addWidget(card)

        root.addLayout(algo_row)

        # Kartu Keamanan & Format .kres
        sec_card = QFrame()
        sec_card.setProperty("class", "Card")
        sec_layout = QVBoxLayout(sec_card)
        sec_layout.setContentsMargins(18, 16, 18, 16)
        sec_layout.setSpacing(6)

        sec_title = QLabel("Format Arsip .kres & Keamanan Data")
        sec_title.setProperty("class", "CardTitle")
        sec_body = QLabel(
            "• Header Biner Terstruktur: Menyimpan magic bytes 'KRES', versi format, mode "
            "(File/Folder), ID algoritma, nama & ekstensi asli, serta struktur subdirektori.\n"
            "• Verifikasi Checksum SHA-256: Setiap file dan keseluruhan arsip dilindungi "
            "hash SHA-256. File yang rusak atau terpotong akan langsung ditolak dengan pesan jelas.\n"
            "• Perlindungan File Asli: Proses kompresi dan dekompresi tidak menimpa file sumber."
        )
        sec_body.setStyleSheet("color: #334155; font-size: 12.5px; line-height: 1.5;")
        sec_body.setWordWrap(True)

        sec_layout.addWidget(sec_title)
        sec_layout.addWidget(sec_body)
        root.addWidget(sec_card)
        root.addStretch()
