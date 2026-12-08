"""
Tema Visual, Ikon SVG Konsisten, Widget Kustom, dan Worker Thread untuk KRES.

Palet warna dominan:
- Dark Navy : #0B132B, #111C3A, #1E293B
- Biru Aksen: #2563EB, #3B82F6, #0EA5E9
- Putih     : #FFFFFF, #F8FAFC, #EFF6FF
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import (
    QByteArray,
    QEasingCurve,
    QObject,
    QPropertyAnimation,
    QThread,
    Qt,
    Signal,
)
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

# Kumpulan ikon vektor SVG sederhana dan konsisten
SVG_ICONS = {
    "logo": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/>
          <path d="m3.3 7 8.7 5 8.7-5"/>
          <path d="M12 22V12"/>
        </svg>
    """,
    "dashboard": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="3" width="7" height="9" rx="1.5"/>
          <rect x="14" y="3" width="7" height="5" rx="1.5"/>
          <rect x="14" y="12" width="7" height="9" rx="1.5"/>
          <rect x="3" y="16" width="7" height="5" rx="1.5"/>
        </svg>
    """,
    "file": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
          <polyline points="14 2 14 8 20 8"/>
          <path d="M12 18v-6"/>
          <path d="m9 15 3 3 3-3"/>
        </svg>
    """,
    "folder": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
          <path d="M12 11v6"/>
          <path d="m9 14 3 3 3-3"/>
        </svg>
    """,
    "decompress": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="17 8 12 3 7 8"/>
          <line x1="12" y1="3" x2="12" y2="15"/>
        </svg>
    """,
    "history": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="9"/>
          <polyline points="12 7 12 12 15 15"/>
        </svg>
    """,
    "about": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10"/>
          <line x1="12" y1="16" x2="12" y2="12"/>
          <line x1="12" y1="8" x2="12.01" y2="8"/>
        </svg>
    """,
    "upload": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="17 8 12 3 7 8"/>
          <line x1="12" y1="3" x2="12" y2="15"/>
        </svg>
    """,
}


def make_svg_icon(name: str, color: str = "#FFFFFF", size: int = 24) -> QIcon:
    """Merender ikon SVG menjadi QIcon dengan warna dan ukuran tertentu."""
    svg_template = SVG_ICONS.get(name, SVG_ICONS["logo"])
    svg_bytes = svg_template.format(color=color).encode("utf-8")
    renderer = QSvgRenderer(QByteArray(svg_bytes))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def make_svg_pixmap(name: str, color: str = "#2563EB", size: int = 44) -> QPixmap:
    """Merender ikon SVG menjadi QPixmap tajam."""
    return make_svg_icon(name, color=color, size=size).pixmap(size, size)


APP_STYLESHEET = """
QMainWindow, QWidget#CentralRoot {
    background-color: #F4F7FB;
    color: #0F172A;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

/* Sidebar Dark Navy */
QFrame#Sidebar {
    background-color: #0B132B;
    border: none;
}

QLabel#BrandTitle {
    color: #FFFFFF;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#BrandSubtitle {
    color: #94A3B8;
    font-size: 11px;
}

QPushButton.NavButton {
    background-color: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 10px;
    padding: 11px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.NavButton:hover {
    background-color: #162244;
    color: #FFFFFF;
}

QPushButton.NavButton[active="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QLabel#SidebarFooter {
    color: #64748B;
    font-size: 11px;
}

/* Header Halaman */
QLabel.PageTitle {
    color: #0F172A;
    font-size: 22px;
    font-weight: 700;
}

QLabel.PageSubtitle {
    color: #475569;
    font-size: 13px;
}

/* Kartu Konten Putih */
QFrame.Card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}

QFrame.StatCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}

QFrame.DarkAccentCard {
    background-color: #111C3A;
    border: 1px solid #1E293B;
    border-radius: 14px;
    color: #FFFFFF;
}

QLabel.CardTitle {
    color: #0F172A;
    font-size: 15px;
    font-weight: 600;
}

QLabel.MutedText {
    color: #64748B;
    font-size: 12px;
}

QLabel.StatValue {
    color: #0F172A;
    font-size: 22px;
    font-weight: 700;
}

QLabel.StatLabel {
    color: #64748B;
    font-size: 12px;
    font-weight: 500;
}

/* Drop Zone */
QFrame#DropZone {
    background-color: #F8FAFC;
    border: 2px dashed #93C5FD;
    border-radius: 12px;
}

QFrame#DropZone[dragOver="true"] {
    background-color: #EFF6FF;
    border: 2px dashed #2563EB;
}

/* Tombol */
QPushButton.PrimaryButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.PrimaryButton:hover {
    background-color: #1D4ED8;
}

QPushButton.PrimaryButton:pressed {
    background-color: #1E40AF;
}

QPushButton.PrimaryButton:disabled {
    background-color: #94A3B8;
    color: #E2E8F0;
}

QPushButton.SecondaryButton {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    border-radius: 10px;
    padding: 9px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.SecondaryButton:hover {
    background-color: #DBEAFE;
}

QPushButton.DangerButton {
    background-color: #FEF2F2;
    color: #DC2626;
    border: 1px solid #FECACA;
    border-radius: 10px;
    padding: 9px 16px;
    font-size: 13px;
    font-weight: 600;
}

QPushButton.DangerButton:hover {
    background-color: #FEE2E2;
}

/* Input Teks */
QLineEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 9px;
    padding: 8px 12px;
    font-size: 13px;
}

QLineEdit:focus {
    border: 1.5px solid #2563EB;
}

/* Radio Card Algoritma */
QRadioButton.AlgoRadio {
    background-color: #F8FAFC;
    border: 1.5px solid #E2E8F0;
    border-radius: 10px;
    padding: 12px 14px;
    font-size: 13px;
    font-weight: 600;
    color: #0F172A;
    spacing: 8px;
}

QRadioButton.AlgoRadio:hover {
    border-color: #93C5FD;
    background-color: #F1F5F9;
}

QRadioButton.AlgoRadio:checked {
    background-color: #EFF6FF;
    border-color: #2563EB;
    color: #1E3A8A;
}

/* Progress Bar */
QProgressBar {
    background-color: #E2E8F0;
    border: none;
    border-radius: 7px;
    height: 14px;
    text-align: center;
    color: #0F172A;
    font-size: 11px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 7px;
}

/* Tabel Modern */
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    gridline-color: #F1F5F9;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}

QHeaderView::section {
    background-color: #0F172A;
    color: #FFFFFF;
    padding: 9px 10px;
    border: none;
    font-weight: 600;
    font-size: 12px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}
"""


class DropZoneWidget(QFrame):
    """Area Drag & Drop modern untuk memilih file, folder, atau arsip .kres."""

    pathSelected = Signal(str)

    def __init__(
        self,
        mode: str = "file",
        title: str = "Tarik & lepas file ke sini",
        subtitle: str = "Atau klik tombol di bawah untuk memilih dari komputer",
        button_text: str = "Pilih File",
        on_browse: Optional[Callable[[], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode  # "file", "folder", atau "kres"
        self.setObjectName("DropZone")
        self.setProperty("dragOver", False)
        self.setAcceptDrops(True)
        self.setMinimumHeight(145)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)
        layout.setContentsMargins(20, 16, 20, 16)

        icon_label = QLabel()
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_name = "folder" if mode == "folder" else "upload"
        icon_label.setPixmap(make_svg_pixmap(icon_name, color="#2563EB", size=36))

        self.title_label = QLabel(title)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #0F172A;")

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle_label.setStyleSheet("font-size: 12px; color: #64748B;")
        self.subtitle_label.setWordWrap(True)

        self.browse_btn = QPushButton(button_text)
        self.browse_btn.setProperty("class", "SecondaryButton")
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if on_browse is not None:
            self.browse_btn.clicked.connect(on_browse)

        layout.addWidget(icon_label)
        layout.addWidget(self.title_label)
        layout.addWidget(self.subtitle_label)
        layout.addSpacing(4)
        layout.addWidget(self.browse_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _set_drag_over(self, active: bool) -> None:
        self.setProperty("dragOver", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def _is_valid_path(self, path_str: str) -> bool:
        p = Path(path_str)
        if self.mode == "folder":
            return p.is_dir()
        if self.mode == "kres":
            return p.is_file() and p.suffix.lower() == ".kres"
        return p.is_file()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                local = url.toLocalFile()
                if local and self._is_valid_path(local):
                    self._set_drag_over(True)
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._set_drag_over(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_over(False)
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                local = url.toLocalFile()
                if local and self._is_valid_path(local):
                    self.pathSelected.emit(local)
                    event.acceptProposedAction()
                    return
        event.ignore()


class StatCard(QFrame):
    """Kartu metrik ringkas untuk Dashboard."""

    def __init__(
        self, title: str, initial_value: str = "0", accent: str = "#2563EB", parent=None
    ) -> None:
        super().__init__(parent)
        self.setProperty("class", "StatCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        bar = QFrame()
        bar.setFixedSize(36, 4)
        bar.setStyleSheet(f"background-color: {accent}; border-radius: 2px;")

        self.title_lbl = QLabel(title)
        self.title_lbl.setProperty("class", "StatLabel")

        self.value_lbl = QLabel(initial_value)
        self.value_lbl.setProperty("class", "StatValue")
        self.value_lbl.setWordWrap(True)

        layout.addWidget(bar)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.value_lbl)

    def set_value(self, value: str) -> None:
        self.value_lbl.setText(value)


class ResultComparisonCard(QFrame):
    """Panel terstruktur untuk menampilkan perbandingan hasil kompresi."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setProperty("class", "Card")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(12)

        header_row = QHBoxLayout()
        title = QLabel("Hasil & Perbandingan Kompresi")
        title.setProperty("class", "CardTitle")
        self.status_badge = QLabel("Menunggu proses")
        self.status_badge.setStyleSheet(
            "background-color: #F1F5F9; color: #475569; padding: 4px 10px; "
            "border-radius: 8px; font-weight: 600; font-size: 12px;"
        )
        header_row.addWidget(title)
        header_row.addStretch()
        header_row.addWidget(self.status_badge)
        outer.addLayout(header_row)

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)

        self._fields = {}
        labels = [
            ("file_name", "Nama File / Folder"),
            ("algorithm", "Algoritma Digunakan"),
            ("original_size", "Ukuran Asli"),
            ("compressed_size", "Ukuran Hasil (.kres)"),
            ("ratio", "Rasio Penghematan"),
            ("duration", "Waktu Proses"),
            ("sha256", "Checksum SHA-256"),
            ("output_path", "Lokasi Tersimpan"),
        ]
        for idx, (key, label_text) in enumerate(labels):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(label_text + ":")
            lbl.setStyleSheet("color: #64748B; font-size: 12px; font-weight: 500;")
            val = QLabel("-")
            val.setStyleSheet("color: #0F172A; font-size: 13px; font-weight: 600;")
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            val.setWordWrap(True)
            grid.addWidget(lbl, row, col)
            grid.addWidget(val, row, col + 1)
            self._fields[key] = val

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        outer.addLayout(grid)

        self.summary_banner = QLabel("Pilih target dan jalankan kompresi untuk melihat analisis rasio.")
        self.summary_banner.setWordWrap(True)
        self.summary_banner.setStyleSheet(
            "background-color: #F8FAFC; color: #334155; padding: 10px 12px; "
            "border-radius: 8px; border: 1px solid #E2E8F0; font-size: 12.5px;"
        )
        outer.addWidget(self.summary_banner)

    def update_from_result(
        self,
        file_name: str,
        algorithm: str,
        original_size_str: str,
        compressed_size_str: str,
        ratio_percent: float,
        ratio_message: str,
        is_saved: bool,
        duration_seconds: float,
        sha256_hex: str,
        output_path: str,
        success: bool,
    ) -> None:
        self._fields["file_name"].setText(file_name)
        self._fields["algorithm"].setText(algorithm)
        self._fields["original_size"].setText(original_size_str)
        self._fields["compressed_size"].setText(compressed_size_str)
        self._fields["ratio"].setText(f"{ratio_percent:.2f}%")
        self._fields["duration"].setText(f"{duration_seconds:.3f} detik")
        short_hash = sha256_hex[:24] + "..." if len(sha256_hex) > 24 else sha256_hex
        self._fields["sha256"].setText(short_hash)
        self._fields["sha256"].setToolTip(sha256_hex)
        self._fields["output_path"].setText(output_path)

        if success:
            self.status_badge.setText("Berhasil")
            self.status_badge.setStyleSheet(
                "background-color: #DCFCE7; color: #166534; padding: 4px 12px; "
                "border-radius: 8px; font-weight: 600; font-size: 12px;"
            )
        else:
            self.status_badge.setText("Gagal")
            self.status_badge.setStyleSheet(
                "background-color: #FEE2E2; color: #991B1B; padding: 4px 12px; "
                "border-radius: 8px; font-weight: 600; font-size: 12px;"
            )

        self.summary_banner.setText(ratio_message)
        if is_saved:
            self.summary_banner.setStyleSheet(
                "background-color: #EFF6FF; color: #1E40AF; padding: 10px 12px; "
                "border-radius: 8px; border: 1px solid #BFDBFE; font-weight: 600;"
            )
        else:
            self.summary_banner.setStyleSheet(
                "background-color: #FFFBEB; color: #92400E; padding: 10px 12px; "
                "border-radius: 8px; border: 1px solid #FDE68A; font-weight: 600;"
            )


class TaskWorker(QObject):
    """Worker background di QThread agar proses kompresi/dekompresi tidak membekukan GUI."""

    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable, *args, **kwargs) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self) -> None:
        try:
            result = self.fn(
                *self.args,
                progress_callback=lambda pct, msg: self.progress.emit(pct, msg),
                **self.kwargs,
            )
            self.finished.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


def run_in_thread(
    parent: QObject,
    fn: Callable,
    args: tuple,
    on_progress: Callable[[int, str], None],
    on_finished: Callable[[object], None],
    on_error: Callable[[str], None],
) -> tuple[QThread, TaskWorker]:
    """Menjalankan fungsi kompresi/dekompresi pada QThread terpisah."""
    thread = QThread(parent)
    worker = TaskWorker(fn, *args)
    worker.moveToThread(thread)

    thread.started.connect(worker.run)
    worker.progress.connect(on_progress)
    worker.finished.connect(on_finished)
    worker.failed.connect(on_error)

    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    worker.failed.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)

    thread.start()
    return thread, worker


class FadeStackedWidget(QStackedWidget):
    """
    QStackedWidget dengan animasi fade-in sederhana (175 ms) hanya pada area konten.
    Tidak mengubah posisi, ukuran, margin, ataupun memengaruhi layout sidebar.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._fade_anim: Optional[QPropertyAnimation] = None
        self._fading_widget: Optional[QWidget] = None

    def _clear_fade(self) -> None:
        """Menghentikan animasi aktif dan membersihkan efek opasitas dengan aman."""
        if self._fade_anim is not None:
            self._fade_anim.stop()
            self._fade_anim.deleteLater()
            self._fade_anim = None

        if self._fading_widget is not None:
            self._fading_widget.setGraphicsEffect(None)
            self._fading_widget = None

    def switch_to(self, index: int, animate: bool = True) -> None:
        """Berpindah halaman dengan fade-in ringan tanpa pergeseran posisi atau kedipan."""
        if not (0 <= index < self.count()):
            return
        if index == self.currentIndex():
            return

        # Pastikan tidak ada dua QPropertyAnimation berjalan bersamaan
        self._clear_fade()

        target_widget = self.widget(index)
        if not animate or not self.isVisible() or target_widget is None:
            self.setCurrentIndex(index)
            return

        effect = QGraphicsOpacityEffect(target_widget)
        effect.setOpacity(0.15)
        target_widget.setGraphicsEffect(effect)
        self._fading_widget = target_widget

        self.setCurrentIndex(index)

        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(175)
        anim.setStartValue(0.15)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self._clear_fade)

        self._fade_anim = anim
        anim.start()

