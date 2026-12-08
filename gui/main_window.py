"""
Jendela Utama Aplikasi Desktop KRES - File Compression Tool.

Mengelola sidebar navigasi di sebelah kiri, area konten utama di sebelah kanan,
animasi transisi halaman ringan, serta sinkronisasi data riwayat antar halaman.
"""

from __future__ import annotations

from typing import List

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from database.history_db import HistoryDatabase
from gui.about import AboutPage
from gui.compression import FileCompressionPage, FolderCompressionPage
from gui.dashboard import DashboardPage
from gui.decompression import DecompressionPage
from gui.history import HistoryPage
from gui.styles import (
    APP_STYLESHEET,
    FadeStackedWidget,
    make_svg_icon,
    make_svg_pixmap,
)


class KresMainWindow(QMainWindow):
    """Jendela utama aplikasi KRES dengan sidebar Dark Navy statis dan fade konten ringan."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("KRES - File Compression Tool")
        self.setWindowIcon(make_svg_icon("logo", color="#3B82F6", size=64))
        self.resize(1160, 740)
        self.setMinimumSize(960, 640)

        self.db = HistoryDatabase()
        self._nav_buttons: List[QPushButton] = []

        self._build_ui()
        self.setStyleSheet(APP_STYLESHEET)
        self.switch_page(0, animate=False)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("CentralRoot")
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar Kiri: 100% statis dan tidak pernah berubah ukuran/posisi
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(245)
        self.sidebar.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding
        )
        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 18)
        sb_layout.setSpacing(8)

        # Logo & Nama Aplikasi
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(make_svg_pixmap("logo", color="#3B82F6", size=34))

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        title_lbl = QLabel("KRES")
        title_lbl.setObjectName("BrandTitle")
        sub_lbl = QLabel("File Compression Tool")
        sub_lbl.setObjectName("BrandSubtitle")
        brand_text.addWidget(title_lbl)
        brand_text.addWidget(sub_lbl)

        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        sb_layout.addLayout(brand_row)
        sb_layout.addSpacing(18)

        # Menu Navigasi (ukuran tinggi tetap agar tidak ada pergeseran piksel)
        nav_items = [
            ("Dashboard", "dashboard"),
            ("Kompresi File", "file"),
            ("Kompresi Folder", "folder"),
            ("Dekompresi", "decompress"),
            ("Riwayat", "history"),
            ("Tentang Aplikasi", "about"),
        ]

        for idx, (label, icon_key) in enumerate(nav_items):
            btn = QPushButton(f"  {label}")
            btn.setProperty("class", "NavButton")
            btn.setProperty("active", False)
            btn.setFixedHeight(42)
            btn.setIcon(make_svg_icon(icon_key, color="#CBD5E1", size=20))
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("iconKey", icon_key)
            btn.clicked.connect(lambda _checked=False, i=idx: self.switch_page(i))
            sb_layout.addWidget(btn)
            self._nav_buttons.append(btn)

        sb_layout.addStretch()

        footer = QLabel("Format Arsip: .kres v1\nRLE • Huffman • LZ77")
        footer.setObjectName("SidebarFooter")
        sb_layout.addWidget(footer)

        # Area Konten Utama dengan fade-in ringan (175 ms)
        self.stack = FadeStackedWidget()
        self.stack.setMinimumWidth(0)
        self.stack.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        self.dashboard_page = DashboardPage(self.db, navigate_callback=self.switch_page)
        self.file_comp_page = FileCompressionPage(self.db)
        self.folder_comp_page = FolderCompressionPage(self.db)
        self.decomp_page = DecompressionPage(self.db)
        self.history_page = HistoryPage(self.db)
        self.about_page = AboutPage()

        self.stack.addWidget(self.dashboard_page)     # 0
        self.stack.addWidget(self.file_comp_page)     # 1
        self.stack.addWidget(self.folder_comp_page)   # 2
        self.stack.addWidget(self.decomp_page)        # 3
        self.stack.addWidget(self.history_page)       # 4
        self.stack.addWidget(self.about_page)         # 5

        # Hubungkan pembaruan riwayat ke Dashboard dan Tabel Riwayat
        self.file_comp_page.historyUpdated.connect(self._sync_history_views)
        self.folder_comp_page.historyUpdated.connect(self._sync_history_views)
        self.decomp_page.historyUpdated.connect(self._sync_history_views)
        self.history_page.historyChanged.connect(self.dashboard_page.refresh_data)

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.stack, stretch=1)

    def _sync_history_views(self) -> None:
        self.dashboard_page.refresh_data()
        self.history_page.refresh_table()

    def switch_page(self, index: int, animate: bool = True) -> None:
        """Berpindah halaman dengan sidebar statis dan fade-in ringan pada area konten."""
        if not (0 <= index < self.stack.count()):
            return
        if index == self.stack.currentIndex() and animate:
            return

        for idx, btn in enumerate(self._nav_buttons):
            is_active = idx == index
            if bool(btn.property("active")) != is_active:
                btn.setProperty("active", is_active)
                icon_key = str(btn.property("iconKey"))
                btn.setIcon(
                    make_svg_icon(
                        icon_key, color="#FFFFFF" if is_active else "#CBD5E1", size=20
                    )
                )
                btn.style().unpolish(btn)
                btn.style().polish(btn)

        if index == 0:
            self.dashboard_page.refresh_data()
        elif index == 4:
            self.history_page.refresh_table()

        self.stack.switch_to(index, animate=animate)
