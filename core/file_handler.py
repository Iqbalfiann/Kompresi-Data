"""
Utilitas penanganan berkas, validasi jalur aman, perhitungan SHA-256,
serta pemformatan ukuran dan rasio kompresi.
"""

from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath
from typing import Optional, Tuple


def compute_sha256_bytes(data: bytes) -> bytes:
    """Menghitung digest SHA-256 (32 byte) dari data biner."""
    return hashlib.sha256(data).digest()


def compute_sha256_hex(data: bytes) -> str:
    """Menghitung string heksadesimal SHA-256 dari data biner."""
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(file_path: Path, chunk_size: int = 1024 * 1024) -> bytes:
    """Menghitung digest SHA-256 (32 byte) dari berkas di disk secara streaming."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.digest()


def format_size(num_bytes: int) -> str:
    """Mengubah jumlah byte menjadi format yang mudah dibaca (B, KB, MB, GB)."""
    if num_bytes < 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{num_bytes} B"


def calculate_ratio_percent(original_size: int, result_size: int) -> float:
    """
    Menghitung rasio penghematan ukuran berdasarkan rumus:
    ((Ukuran Asli - Ukuran Hasil) / Ukuran Asli) * 100%

    Nilai positif berarti penghematan; nilai negatif berarti peningkatan ukuran.
    Untuk file kosong (0 byte), mengembalikan 0.0.
    """
    if original_size <= 0:
        return 0.0
    return ((original_size - result_size) / original_size) * 100.0


def format_ratio_summary(original_size: int, result_size: int) -> Tuple[str, bool]:
    """
    Menghasilkan ringkasan teks rasio kompresi dan flag apakah terjadi penghematan.

    Mengembalikan:
        (pesan_ringkasan, is_saved)
    """
    if original_size == 0:
        if result_size == 0:
            return "File kosong (0 B) — tidak ada perubahan ukuran.", True
        return (
            f"File asli kosong (0 B); arsip .kres berukuran {format_size(result_size)} "
            "(overhead metadata).",
            False,
        )

    ratio = calculate_ratio_percent(original_size, result_size)
    diff = original_size - result_size
    if diff >= 0:
        return (
            f"Penghematan ukuran: {ratio:.2f}% ({format_size(diff)} dihemat)",
            True,
        )
    increase_pct = abs(ratio)
    return (
        f"Mengalami peningkatan ukuran sebesar {increase_pct:.2f}% "
        f"(+{format_size(abs(diff))}) karena entropi data tinggi / overhead metadata.",
        False,
    )


def ensure_non_overwriting_path(
    target_path: Path, protected_source: Optional[Path] = None
) -> Path:
    """
    Memastikan path tujuan tidak menimpa file asli maupun file yang sudah ada.
    Jika target sudah ada atau sama dengan sumber, tambahkan akhiran ' (1)', ' (2)', dst.
    """
    resolved_target = target_path.resolve()
    resolved_source = protected_source.resolve() if protected_source else None

    if not target_path.exists() and resolved_target != resolved_source:
        return target_path

    parent = target_path.parent
    stem = target_path.stem
    suffix = target_path.suffix
    counter = 1

    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists() and candidate.resolve() != resolved_source:
            return candidate
        counter += 1


def validate_safe_relative_path(rel_path: str) -> Path:
    """
    Memvalidasi jalur relatif dari arsip .kres guna mencegah path traversal
    (misalnya '../../Windows/System32' atau path absolut).
    """
    if not rel_path or rel_path.strip() == "":
        raise ValueError("Jalur relatif entri arsip kosong.")

    normalized = rel_path.replace("\\", "/")
    posix = PurePosixPath(normalized)

    if posix.is_absolute() or (len(normalized) >= 2 and normalized[1] == ":"):
        raise ValueError(f"Jalur arsip tidak aman (path absolut ditolak): {rel_path}")

    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Jalur arsip tidak aman (path traversal ditolak): {rel_path}")

    return Path(*parts)
