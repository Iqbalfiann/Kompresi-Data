"""
Modul Kompresi Berkas dan Folder untuk KRES.

Menghubungkan algoritma kompresi (RLE, Huffman, LZ77) dengan format arsip `.kres`
serta menghitung statistik perbandingan kompresi dan SHA-256.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

from algorithms.huffman import HuffmanCompressor
from algorithms.lz77 import LZ77Compressor
from algorithms.rle import RLECompressor
from core.archive import (
    ArchiveEntry,
    write_folder_archive,
    write_single_file_archive,
)
from core.file_handler import (
    calculate_ratio_percent,
    compute_sha256_bytes,
    ensure_non_overwriting_path,
    format_ratio_summary,
)

ProgressCallback = Callable[[int, str], None]

_COMPRESSOR_REGISTRY: Dict[str, object] = {
    "RLE": RLECompressor(),
    "Huffman": HuffmanCompressor(),
    "LZ77": LZ77Compressor(),
}


def get_compressor(algorithm_name: str):
    """Mengembalikan instance kompresor sesuai nama algoritma."""
    if algorithm_name not in _COMPRESSOR_REGISTRY:
        raise ValueError(
            f"Algoritma '{algorithm_name}' tidak didukung. "
            f"Pilih salah satu: {', '.join(_COMPRESSOR_REGISTRY.keys())}."
        )
    return _COMPRESSOR_REGISTRY[algorithm_name]


@dataclass
class CompressionResult:
    """Hasil lengkap proses kompresi berkas atau folder."""

    success: bool
    operation_type: str
    source_name: str
    source_path: str
    output_path: str
    algorithm: str
    original_size: int
    compressed_size: int
    ratio_percent: float
    ratio_message: str
    is_size_saved: bool
    duration_seconds: float
    sha256_hex: str
    file_count: int = 1
    dir_count: int = 0
    error_message: str = ""


def compress_file(
    source_path: Path,
    algorithm_name: str,
    output_path: Optional[Path] = None,
    progress_callback: Optional[ProgressCallback] = None,
) -> CompressionResult:
    """
    Mengompresi satu berkas asli dari disk ke format arsip `.kres`.

    Parameter:
        source_path (Path): Lokasi file sumber yang akan dikompresi.
        algorithm_name (str): 'RLE', 'Huffman', atau 'LZ77'.
        output_path (Optional[Path]): Lokasi file .kres tujuan (opsional).
        progress_callback (Optional[ProgressCallback]): Callback progres (0..100, pesan).
    """
    source_path = Path(source_path)
    if not source_path.exists() or not source_path.is_file():
        raise FileNotFoundError(f"File sumber tidak ditemukan: {source_path}")

    compressor = get_compressor(algorithm_name)

    if output_path is None:
        desired_output = source_path.parent / f"{source_path.name}.kres"
    else:
        desired_output = Path(output_path)
        if desired_output.suffix.lower() != ".kres":
            desired_output = desired_output.with_suffix(desired_output.suffix + ".kres")

    safe_output = ensure_non_overwriting_path(desired_output, protected_source=source_path)

    def report(pct: int, msg: str) -> None:
        if progress_callback is not None:
            progress_callback(pct, msg)

    start_time = time.perf_counter()
    report(10, f"Membaca file '{source_path.name}'...")

    raw_data = source_path.read_bytes()
    orig_size = len(raw_data)

    report(30, "Menghitung checksum SHA-256...")
    sha256_digest = compute_sha256_bytes(raw_data)

    report(55, f"Mengompresi dengan algoritma {algorithm_name}...")
    compressed_payload = compressor.compress(raw_data)

    report(85, f"Menulis arsip '{safe_output.name}'...")
    archive_size = write_single_file_archive(
        output_path=safe_output,
        algorithm_name=algorithm_name,
        original_name=source_path.name,
        original_extension=source_path.suffix,
        original_size=orig_size,
        sha256_digest=sha256_digest,
        compressed_data=compressed_payload,
    )

    duration = time.perf_counter() - start_time
    ratio_pct = calculate_ratio_percent(orig_size, archive_size)
    ratio_msg, is_saved = format_ratio_summary(orig_size, archive_size)
    report(100, "Kompresi file selesai.")

    return CompressionResult(
        success=True,
        operation_type="Kompresi File",
        source_name=source_path.name,
        source_path=str(source_path),
        output_path=str(safe_output),
        algorithm=algorithm_name,
        original_size=orig_size,
        compressed_size=archive_size,
        ratio_percent=ratio_pct,
        ratio_message=ratio_msg,
        is_size_saved=is_saved,
        duration_seconds=duration,
        sha256_hex=sha256_digest.hex(),
        file_count=1,
        dir_count=0,
    )


def compress_folder(
    folder_path: Path,
    algorithm_name: str,
    output_path: Optional[Path] = None,
    progress_callback: Optional[ProgressCallback] = None,
) -> CompressionResult:
    """
    Mengompresi seluruh isi folder (semua file dan subfolder) ke satu arsip `.kres`
    dengan mempertahankan struktur direktori aslinya.
    """
    folder_path = Path(folder_path)
    if not folder_path.exists() or not folder_path.is_dir():
        raise NotADirectoryError(f"Folder sumber tidak ditemukan: {folder_path}")

    compressor = get_compressor(algorithm_name)

    if output_path is None:
        desired_output = folder_path.parent / f"{folder_path.name}.kres"
    else:
        desired_output = Path(output_path)
        if desired_output.suffix.lower() != ".kres":
            desired_output = desired_output.with_suffix(desired_output.suffix + ".kres")

    safe_output = ensure_non_overwriting_path(desired_output, protected_source=folder_path)

    def report(pct: int, msg: str) -> None:
        if progress_callback is not None:
            progress_callback(pct, msg)

    start_time = time.perf_counter()
    report(5, f"Memindai isi folder '{folder_path.name}'...")

    all_dirs: List[str] = []
    all_files: List[Path] = []

    for item in sorted(folder_path.rglob("*")):
        # Jangan ikutkan file output jika berada di dalam folder sumber
        if item.resolve() == safe_output.resolve():
            continue
        rel_posix = item.relative_to(folder_path).as_posix()
        if item.is_dir():
            all_dirs.append(rel_posix)
        elif item.is_file():
            all_files.append(item)

    total_files = len(all_files)
    entries: List[ArchiveEntry] = []
    total_orig_size = 0

    if total_files == 0:
        report(80, "Folder tidak berisi file, menyimpan struktur direktori...")
    else:
        for idx, file_item in enumerate(all_files):
            rel_posix = file_item.relative_to(folder_path).as_posix()
            pct = 10 + int(((idx) / total_files) * 75)
            report(pct, f"Mengompresi ({idx + 1}/{total_files}): {rel_posix}")

            raw_data = file_item.read_bytes()
            orig_size = len(raw_data)
            total_orig_size += orig_size
            sha256_digest = compute_sha256_bytes(raw_data)
            compressed_payload = compressor.compress(raw_data)

            entries.append(
                ArchiveEntry(
                    relative_path=rel_posix,
                    original_extension=file_item.suffix,
                    original_size=orig_size,
                    sha256_digest=sha256_digest,
                    compressed_data=compressed_payload,
                )
            )

    report(90, f"Menulis arsip folder '{safe_output.name}'...")
    archive_size = write_folder_archive(
        output_path=safe_output,
        algorithm_name=algorithm_name,
        root_folder_name=folder_path.name,
        directories=all_dirs,
        entries=entries,
    )

    duration = time.perf_counter() - start_time
    ratio_pct = calculate_ratio_percent(total_orig_size, archive_size)
    ratio_msg, is_saved = format_ratio_summary(total_orig_size, archive_size)

    # Hitung SHA-256 gabungan untuk dicatat di hasil
    from core.archive import inspect_archive

    info = inspect_archive(safe_output)
    report(100, "Kompresi folder selesai.")

    return CompressionResult(
        success=True,
        operation_type="Kompresi Folder",
        source_name=folder_path.name,
        source_path=str(folder_path),
        output_path=str(safe_output),
        algorithm=algorithm_name,
        original_size=total_orig_size,
        compressed_size=archive_size,
        ratio_percent=ratio_pct,
        ratio_message=ratio_msg,
        is_size_saved=is_saved,
        duration_seconds=duration,
        sha256_hex=info.primary_sha256_hex,
        file_count=total_files,
        dir_count=len(all_dirs),
    )
