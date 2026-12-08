"""
Modul Dekompresi Arsip `.kres` untuk KRES.

Membaca metadata `.kres`, memilih algoritma dekompresi yang sesuai secara otomatis,
memulihkan nama/ekstensi file atau struktur folder asli, serta memverifikasi
integritas data 100% menggunakan checksum SHA-256.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from core.archive import (
    MODE_FILE,
    KresArchiveError,
    read_archive,
)
from core.compressor import get_compressor
from core.file_handler import (
    calculate_ratio_percent,
    compute_sha256_bytes,
    ensure_non_overwriting_path,
    validate_safe_relative_path,
)

ProgressCallback = Callable[[int, str], None]


@dataclass
class DecompressionResult:
    """Hasil lengkap proses dekompresi arsip `.kres`."""

    success: bool
    archive_name: str
    archive_path: str
    output_path: str
    mode_label: str
    algorithm: str
    archive_size: int
    restored_size: int
    ratio_percent: float
    duration_seconds: float
    sha256_verified: bool
    sha256_hex: str
    file_count: int
    dir_count: int
    error_message: str = ""


def decompress_archive(
    archive_path: Path,
    output_dir: Path,
    progress_callback: Optional[ProgressCallback] = None,
) -> DecompressionResult:
    """
    Mendekompresi file `.kres` (mode file tunggal maupun folder) ke `output_dir`.

    Melakukan verifikasi SHA-256 untuk setiap file hasil dekompresi sebelum
    menyatakan operasi berhasil. Tidak menimpa file asli yang sudah ada.
    """
    archive_path = Path(archive_path)
    output_dir = Path(output_dir)

    if not archive_path.exists() or not archive_path.is_file():
        raise KresArchiveError(f"File arsip .kres tidak ditemukan: {archive_path}")

    def report(pct: int, msg: str) -> None:
        if progress_callback is not None:
            progress_callback(pct, msg)

    start_time = time.perf_counter()
    report(10, f"Memvalidasi arsip '{archive_path.name}'...")

    info = read_archive(archive_path, load_payloads=True)
    compressor = get_compressor(info.algorithm_name)
    output_dir.mkdir(parents=True, exist_ok=True)

    if info.mode == MODE_FILE:
        entry = info.entries[0]
        report(35, f"Mendekompresi '{info.root_name}' dengan {info.algorithm_name}...")

        try:
            restored_bytes = compressor.decompress(entry.compressed_data)
        except Exception as exc:
            raise KresArchiveError(
                f"Gagal mendekompresi payload dengan {info.algorithm_name}: {exc}"
            ) from exc

        report(70, "Memverifikasi integritas SHA-256...")
        if len(restored_bytes) != entry.original_size:
            raise KresArchiveError(
                f"Ukuran hasil dekompresi ({len(restored_bytes)} B) tidak cocok dengan "
                f"metadata asli ({entry.original_size} B)."
            )

        actual_digest = compute_sha256_bytes(restored_bytes)
        if actual_digest != entry.sha256_digest:
            raise KresArchiveError(
                "Verifikasi SHA-256 gagal! Data hasil dekompresi tidak identik dengan file asli."
            )

        # Pastikan nama file asli dan ekstensinya pulih tanpa menimpa file yang sudah ada
        safe_rel = validate_safe_relative_path(Path(info.root_name).name)
        desired_target = output_dir / safe_rel
        final_target = ensure_non_overwriting_path(
            desired_target, protected_source=archive_path
        )

        report(90, f"Menyimpan '{final_target.name}'...")
        final_target.write_bytes(restored_bytes)

        duration = time.perf_counter() - start_time
        ratio_pct = calculate_ratio_percent(entry.original_size, info.archive_file_size)
        report(100, "Dekompresi file selesai & SHA-256 terverifikasi.")

        return DecompressionResult(
            success=True,
            archive_name=archive_path.name,
            archive_path=str(archive_path),
            output_path=str(final_target),
            mode_label=info.mode_label,
            algorithm=info.algorithm_name,
            archive_size=info.archive_file_size,
            restored_size=entry.original_size,
            ratio_percent=ratio_pct,
            duration_seconds=duration,
            sha256_verified=True,
            sha256_hex=actual_digest.hex(),
            file_count=1,
            dir_count=0,
        )

    # Mode Folder: siapkan folder akar tujuan tanpa menimpa folder yang sudah ada
    safe_root_name = validate_safe_relative_path(Path(info.root_name).name)
    desired_root = output_dir / safe_root_name
    target_root = ensure_non_overwriting_path(desired_root, protected_source=archive_path)
    target_root.mkdir(parents=True, exist_ok=True)

    report(20, f"Membuat struktur direktori di '{target_root.name}'...")
    for rel_dir in info.directories:
        safe_dir = validate_safe_relative_path(rel_dir)
        (target_root / safe_dir).mkdir(parents=True, exist_ok=True)

    total_files = len(info.entries)
    total_restored_size = 0

    for idx, entry in enumerate(info.entries):
        pct = 25 + int(((idx) / max(1, total_files)) * 65)
        report(pct, f"Mendekompresi ({idx + 1}/{total_files}): {entry.relative_path}")

        try:
            restored_bytes = compressor.decompress(entry.compressed_data)
        except Exception as exc:
            raise KresArchiveError(
                f"Gagal mendekompresi '{entry.relative_path}': {exc}"
            ) from exc

        if len(restored_bytes) != entry.original_size:
            raise KresArchiveError(
                f"Ukuran file '{entry.relative_path}' tidak cocok dengan metadata asli."
            )

        actual_digest = compute_sha256_bytes(restored_bytes)
        if actual_digest != entry.sha256_digest:
            raise KresArchiveError(
                f"Verifikasi SHA-256 gagal untuk '{entry.relative_path}'! Data korup."
            )

        safe_rel_file = validate_safe_relative_path(entry.relative_path)
        dest_file = target_root / safe_rel_file
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_bytes(restored_bytes)
        total_restored_size += entry.original_size

    duration = time.perf_counter() - start_time
    ratio_pct = calculate_ratio_percent(total_restored_size, info.archive_file_size)
    report(100, "Dekompresi folder selesai & semua SHA-256 terverifikasi.")

    return DecompressionResult(
        success=True,
        archive_name=archive_path.name,
        archive_path=str(archive_path),
        output_path=str(target_root),
        mode_label=info.mode_label,
        algorithm=info.algorithm_name,
        archive_size=info.archive_file_size,
        restored_size=total_restored_size,
        ratio_percent=ratio_pct,
        duration_seconds=duration,
        sha256_verified=True,
        sha256_hex=info.primary_sha256_hex,
        file_count=total_files,
        dir_count=len(info.directories),
    )
