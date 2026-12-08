"""
Titik Masuk Utama Aplikasi Desktop KRES - File Compression Tool.

Jalankan langsung di Windows dengan:
    python main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

# Pastikan root proyek berada di sys.path saat dijalankan dari lokasi mana pun
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from gui.main_window import KresMainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("KRES - File Compression Tool")
    app.setOrganizationName("KRES")

    window = KresMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
