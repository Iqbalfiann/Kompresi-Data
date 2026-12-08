"""
Manajemen Basis Data SQLite (`database/history.db`) untuk Riwayat Kompresi & Dekompresi.

Menyimpan catatan aktivitas secara persisten sehingga tetap ada setelah aplikasi ditutup.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "history.db"


@dataclass
class HistoryRecord:
    """Representasi satu baris catatan riwayat di database."""

    id: int
    operation_type: str
    file_name: str
    algorithm: str
    original_size: int
    result_size: int
    ratio_percent: float
    duration_seconds: float
    status: str
    sha256: str
    source_path: str
    output_path: str
    created_at: str


class HistoryDatabase:
    """Pengelola tabel `history` pada SQLite `database/history.db`."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        operation_type TEXT NOT NULL,
                        file_name TEXT NOT NULL,
                        algorithm TEXT NOT NULL,
                        original_size INTEGER NOT NULL,
                        result_size INTEGER NOT NULL,
                        ratio_percent REAL NOT NULL,
                        duration_seconds REAL NOT NULL,
                        status TEXT NOT NULL,
                        sha256 TEXT NOT NULL DEFAULT '',
                        source_path TEXT NOT NULL DEFAULT '',
                        output_path TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL
                    )
                    """
                )
        finally:
            conn.close()

    def add_record(
        self,
        operation_type: str,
        file_name: str,
        algorithm: str,
        original_size: int,
        result_size: int,
        ratio_percent: float,
        duration_seconds: float,
        status: str,
        sha256: str = "",
        source_path: str = "",
        output_path: str = "",
        created_at: Optional[str] = None,
    ) -> int:
        """Menambahkan satu catatan riwayat kompresi/dekompresi ke database."""
        timestamp_str = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self._connect()
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO history (
                        operation_type, file_name, algorithm,
                        original_size, result_size, ratio_percent,
                        duration_seconds, status, sha256,
                        source_path, output_path, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        operation_type,
                        file_name,
                        algorithm,
                        int(original_size),
                        int(result_size),
                        float(ratio_percent),
                        float(duration_seconds),
                        status,
                        sha256,
                        source_path,
                        output_path,
                        timestamp_str,
                    ),
                )
                return int(cursor.lastrowid)
        finally:
            conn.close()

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> HistoryRecord:
        return HistoryRecord(
            id=row["id"],
            operation_type=row["operation_type"],
            file_name=row["file_name"],
            algorithm=row["algorithm"],
            original_size=row["original_size"],
            result_size=row["result_size"],
            ratio_percent=row["ratio_percent"],
            duration_seconds=row["duration_seconds"],
            status=row["status"],
            sha256=row["sha256"],
            source_path=row["source_path"],
            output_path=row["output_path"],
            created_at=row["created_at"],
        )

    def get_records(
        self, search_query: str = "", limit: Optional[int] = None
    ) -> List[HistoryRecord]:
        """Mengambil daftar riwayat terbaru, mendukung pencarian berdasarkan nama/algoritma/operasi."""
        query = "SELECT * FROM history"
        params: List[object] = []

        cleaned = search_query.strip()
        if cleaned:
            like = f"%{cleaned}%"
            query += (
                " WHERE file_name LIKE ? OR algorithm LIKE ? "
                "OR operation_type LIKE ? OR status LIKE ?"
            )
            params.extend([like, like, like, like])

        query += " ORDER BY id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        conn = self._connect()
        try:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_record(r) for r in rows]
        finally:
            conn.close()

    def get_summary_stats(self) -> Dict[str, object]:
        """Menghitung metrik ringkasan untuk halaman Dashboard."""
        conn = self._connect()
        try:
            comp_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_compressed,
                    COALESCE(SUM(original_size), 0) AS total_orig,
                    COALESCE(SUM(result_size), 0) AS total_res,
                    COALESCE(SUM(CASE WHEN original_size > result_size
                                      THEN original_size - result_size ELSE 0 END), 0) AS total_saved
                FROM history
                WHERE operation_type IN ('Kompresi File', 'Kompresi Folder')
                  AND status = 'Berhasil'
                """
            ).fetchone()

            decomp_row = conn.execute(
                """
                SELECT COUNT(*) AS total_decompressed
                FROM history
                WHERE operation_type = 'Dekompresi'
                  AND status = 'Berhasil'
                """
            ).fetchone()

            top_algo_row = conn.execute(
                """
                SELECT algorithm, COUNT(*) AS cnt
                FROM history
                WHERE status = 'Berhasil'
                GROUP BY algorithm
                ORDER BY cnt DESC
                LIMIT 1
                """
            ).fetchone()
        finally:
            conn.close()

        return {
            "total_compressed": int(comp_row["total_compressed"]),
            "total_original_bytes": int(comp_row["total_orig"]),
            "total_result_bytes": int(comp_row["total_res"]),
            "total_saved_bytes": int(comp_row["total_saved"]),
            "total_decompressed": int(decomp_row["total_decompressed"]),
            "favorite_algorithm": top_algo_row["algorithm"] if top_algo_row else "-",
        }

    def delete_record(self, record_id: int) -> None:
        """Menghapus satu entri riwayat berdasarkan ID."""
        conn = self._connect()
        try:
            with conn:
                conn.execute("DELETE FROM history WHERE id = ?", (record_id,))
        finally:
            conn.close()

    def clear_history(self) -> None:
        """Menghapus seluruh riwayat aktivitas dari database."""
        conn = self._connect()
        try:
            with conn:
                conn.execute("DELETE FROM history")
        finally:
            conn.close()
