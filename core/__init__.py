"""
Paket inti KRES untuk manajemen file, format arsip .kres, kompresi, dan dekompresi.
"""

from core.archive import (
    ALGORITHM_IDS,
    ALGORITHM_NAMES,
    ArchiveEntry,
    ArchiveInfo,
    KresArchiveError,
    inspect_archive,
)
from core.compressor import CompressionResult, compress_file, compress_folder
from core.decompressor import DecompressionResult, decompress_archive
from core.file_handler import (
    calculate_ratio_percent,
    compute_sha256_bytes,
    compute_sha256_file,
    format_ratio_summary,
    format_size,
)

__all__ = [
    "ALGORITHM_IDS",
    "ALGORITHM_NAMES",
    "ArchiveEntry",
    "ArchiveInfo",
    "KresArchiveError",
    "inspect_archive",
    "CompressionResult",
    "compress_file",
    "compress_folder",
    "DecompressionResult",
    "decompress_archive",
    "calculate_ratio_percent",
    "compute_sha256_bytes",
    "compute_sha256_file",
    "format_ratio_summary",
    "format_size",
]
