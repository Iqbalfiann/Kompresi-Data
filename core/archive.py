"""
Format Arsip Biner Khusus .kres untuk KRES - File Compression Tool.

Struktur biner arsip `.kres` (Versi 1):
1. Header Utama (16 byte):
   - Magic Header (4 byte): b"KRES"
   - Versi Format (1 byte): 1
   - Mode Arsip (1 byte): 1 = File Tunggal, 2 = Folder
   - ID Algoritma (1 byte): 1 = RLE, 2 = Huffman, 3 = LZ77
   - Flags (1 byte): 0
   - Timestamp UTC (8 byte, uint64): waktu pembuatan dalam detik

2. Badan Arsip:
   - Mode File Tunggal (1):
     - Panjang & Nama File Asli (UTF-8)
     - Panjang & Ekstensi File Asli (UTF-8)
     - Ukuran Asli (uint64)
     - Digest SHA-256 Data Asli (32 byte)
     - Panjang & Metadata Tambahan JSON (UTF-8)
     - Ukuran Payload Terkompresi (uint64)
     - Payload Terkompresi
   - Mode Folder (2):
     - Panjang & Nama Folder Akar (UTF-8)
     - Panjang & Metadata Tambahan JSON (UTF-8)
     - Jumlah Subdirektori (uint32) + daftar path relatif subdirektori
     - Jumlah File (uint32) + entri tiap file:
       (path relatif, ekstensi asli, ukuran asli, SHA-256 32 byte, ukuran kompresi, payload)

3. Footer Integritas (36 byte):
   - Digest SHA-256 seluruh isi arsip dari byte 0 hingga sebelum footer (32 byte)
   - Magic Footer (4 byte): b"SERK"
"""

from __future__ import annotations

import hashlib
import json
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from core.file_handler import validate_safe_relative_path

MAGIC_HEADER = b"KRES"
MAGIC_FOOTER = b"SERK"
FORMAT_VERSION = 1

MODE_FILE = 1
MODE_FOLDER = 2

ALGO_RLE = 1
ALGO_HUFFMAN = 2
ALGO_LZ77 = 3

ALGORITHM_IDS: Dict[str, int] = {
    "RLE": ALGO_RLE,
    "Huffman": ALGO_HUFFMAN,
    "LZ77": ALGO_LZ77,
}

ALGORITHM_NAMES: Dict[int, str] = {
    ALGO_RLE: "RLE",
    ALGO_HUFFMAN: "Huffman",
    ALGO_LZ77: "LZ77",
}

MAIN_HEADER_STRUCT = struct.Struct("<4sBBBBQ")
FOOTER_STRUCT = struct.Struct("<32s4s")


class KresArchiveError(Exception):
    """Pengecualian khusus untuk arsip .kres yang tidak valid atau rusak."""


@dataclass
class ArchiveEntry:
    """Representasi satu berkas di dalam arsip .kres."""

    relative_path: str
    original_extension: str
    original_size: int
    sha256_digest: bytes
    compressed_data: bytes = field(default=b"", repr=False)

    @property
    def sha256_hex(self) -> str:
        return self.sha256_digest.hex()


@dataclass
class ArchiveInfo:
    """Ringkasan metadata dan isi arsip .kres."""

    version: int
    mode: int
    algorithm_id: int
    algorithm_name: str
    created_timestamp: int
    root_name: str
    original_extension: str
    total_original_size: int
    total_compressed_payload_size: int
    archive_file_size: int
    directories: List[str]
    entries: List[ArchiveEntry]
    extra_metadata: Dict[str, object]

    @property
    def mode_label(self) -> str:
        return "File Tunggal" if self.mode == MODE_FILE else "Folder"

    @property
    def primary_sha256_hex(self) -> str:
        if len(self.entries) == 1 and self.mode == MODE_FILE:
            return self.entries[0].sha256_hex
        return str(self.extra_metadata.get("bundle_sha256", "-"))


def _pack_str(text: str, length_fmt: str = "<H") -> bytes:
    encoded = text.encode("utf-8")
    max_len = 0xFFFF if length_fmt == "<H" else 0xFFFFFFFF
    if len(encoded) > max_len:
        raise KresArchiveError("Panjang string metadata melebihi batas format .kres.")
    return struct.pack(length_fmt, len(encoded)) + encoded


def _unpack_str(data: memoryview, offset: int, length_fmt: str = "<H") -> Tuple[str, int]:
    fmt_size = struct.calcsize(length_fmt)
    if offset + fmt_size > len(data):
        raise KresArchiveError("File .kres terpotong saat membaca panjang metadata teks.")
    (length,) = struct.unpack_from(length_fmt, data, offset)
    offset += fmt_size
    if offset + length > len(data):
        raise KresArchiveError("File .kres terpotong saat membaca isi metadata teks.")
    raw = bytes(data[offset : offset + length])
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise KresArchiveError("Metadata teks di dalam file .kres tidak valid (UTF-8 rusak).") from exc
    return text, offset + length


def write_single_file_archive(
    output_path: Path,
    algorithm_name: str,
    original_name: str,
    original_extension: str,
    original_size: int,
    sha256_digest: bytes,
    compressed_data: bytes,
    extra_metadata: Optional[Dict[str, object]] = None,
) -> int:
    """
    Menulis arsip .kres untuk mode file tunggal.
    Mengembalikan total ukuran file .kres yang tertulis (dalam byte).
    """
    if algorithm_name not in ALGORITHM_IDS:
        raise ValueError(f"Algoritma tidak dikenal: {algorithm_name}")
    if len(sha256_digest) != 32:
        raise ValueError("Digest SHA-256 harus tepat 32 byte.")

    algo_id = ALGORITHM_IDS[algorithm_name]
    timestamp = int(time.time())
    meta_dict: Dict[str, object] = {
        "app": "KRES - File Compression Tool",
        "format": "kres-v1",
        "mode": "file",
        "algorithm": algorithm_name,
    }
    if extra_metadata:
        meta_dict.update(extra_metadata)
    meta_json = json.dumps(meta_dict, ensure_ascii=False)

    body = bytearray()
    body.extend(
        MAIN_HEADER_STRUCT.pack(
            MAGIC_HEADER, FORMAT_VERSION, MODE_FILE, algo_id, 0, timestamp
        )
    )
    body.extend(_pack_str(original_name, "<H"))
    body.extend(_pack_str(original_extension, "<H"))
    body.extend(struct.pack("<Q", original_size))
    body.extend(sha256_digest)
    body.extend(_pack_str(meta_json, "<I"))
    body.extend(struct.pack("<Q", len(compressed_data)))
    body.extend(compressed_data)

    archive_digest = hashlib.sha256(body).digest()
    body.extend(FOOTER_STRUCT.pack(archive_digest, MAGIC_FOOTER))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(body)

    return len(body)


def write_folder_archive(
    output_path: Path,
    algorithm_name: str,
    root_folder_name: str,
    directories: List[str],
    entries: List[ArchiveEntry],
    extra_metadata: Optional[Dict[str, object]] = None,
) -> int:
    """
    Menulis arsip .kres untuk mode folder (berisi banyak subfolder & file).
    Mengembalikan total ukuran file .kres yang tertulis (dalam byte).
    """
    if algorithm_name not in ALGORITHM_IDS:
        raise ValueError(f"Algoritma tidak dikenal: {algorithm_name}")

    algo_id = ALGORITHM_IDS[algorithm_name]
    timestamp = int(time.time())

    # Hitung SHA-256 gabungan seluruh metadata entri agar ringkas ditampilkan
    bundle_hasher = hashlib.sha256()
    for entry in entries:
        bundle_hasher.update(entry.relative_path.encode("utf-8"))
        bundle_hasher.update(entry.sha256_digest)

    meta_dict: Dict[str, object] = {
        "app": "KRES - File Compression Tool",
        "format": "kres-v1",
        "mode": "folder",
        "algorithm": algorithm_name,
        "dir_count": len(directories),
        "file_count": len(entries),
        "bundle_sha256": bundle_hasher.hexdigest(),
    }
    if extra_metadata:
        meta_dict.update(extra_metadata)
    meta_json = json.dumps(meta_dict, ensure_ascii=False)

    body = bytearray()
    body.extend(
        MAIN_HEADER_STRUCT.pack(
            MAGIC_HEADER, FORMAT_VERSION, MODE_FOLDER, algo_id, 0, timestamp
        )
    )
    body.extend(_pack_str(root_folder_name, "<H"))
    body.extend(_pack_str(meta_json, "<I"))

    body.extend(struct.pack("<I", len(directories)))
    for rel_dir in directories:
        body.extend(_pack_str(rel_dir, "<H"))

    body.extend(struct.pack("<I", len(entries)))
    for entry in entries:
        if len(entry.sha256_digest) != 32:
            raise ValueError(f"Digest SHA-256 tidak valid untuk {entry.relative_path}.")
        body.extend(_pack_str(entry.relative_path, "<H"))
        body.extend(_pack_str(entry.original_extension, "<H"))
        body.extend(struct.pack("<Q", entry.original_size))
        body.extend(entry.sha256_digest)
        body.extend(struct.pack("<Q", len(entry.compressed_data)))
        body.extend(entry.compressed_data)

    archive_digest = hashlib.sha256(body).digest()
    body.extend(FOOTER_STRUCT.pack(archive_digest, MAGIC_FOOTER))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(body)

    return len(body)


def read_archive(archive_path: Path, load_payloads: bool = True) -> ArchiveInfo:
    """
    Membaca, memvalidasi header/footer/checksum arsip `.kres`, dan mengembalikan ArchiveInfo.

    Parameter:
        archive_path (Path): Lokasi file .kres.
        load_payloads (bool): Jika False, hanya membaca metadata (untuk preview cepat).

    Raises:
        KresArchiveError: Jika file bukan .kres valid, terpotong, atau korup.
    """
    if not archive_path.exists() or not archive_path.is_file():
        raise KresArchiveError(f"File arsip tidak ditemukan: {archive_path}")

    file_size = archive_path.stat().st_size
    min_size = MAIN_HEADER_STRUCT.size + FOOTER_STRUCT.size
    if file_size < min_size:
        raise KresArchiveError(
            "File .kres tidak valid atau terlalu kecil (header/footer tidak lengkap)."
        )

    with open(archive_path, "rb") as f:
        raw_bytes = f.read()

    # Validasi Footer & Checksum SHA-256 keseluruhan berkas arsip
    footer_offset = len(raw_bytes) - FOOTER_STRUCT.size
    expected_digest, footer_magic = FOOTER_STRUCT.unpack_from(raw_bytes, footer_offset)
    if footer_magic != MAGIC_FOOTER:
        raise KresArchiveError(
            "File .kres rusak atau terpotong (footer integritas tidak ditemukan)."
        )

    actual_digest = hashlib.sha256(memoryview(raw_bytes)[:footer_offset]).digest()
    if actual_digest != expected_digest:
        raise KresArchiveError(
            "File .kres korup: checksum integritas arsip tidak cocok (data telah berubah/rusak)."
        )

    body_view = memoryview(raw_bytes)[:footer_offset]
    magic, version, mode, algo_id, _flags, timestamp = MAIN_HEADER_STRUCT.unpack_from(
        body_view, 0
    )
    if magic != MAGIC_HEADER:
        raise KresArchiveError("File ini bukan arsip .kres yang valid (magic header salah).")
    if version != FORMAT_VERSION:
        raise KresArchiveError(f"Versi format .kres ({version}) tidak didukung.")
    if mode not in (MODE_FILE, MODE_FOLDER):
        raise KresArchiveError(f"Mode arsip .kres ({mode}) tidak dikenal.")
    if algo_id not in ALGORITHM_NAMES:
        raise KresArchiveError(f"ID algoritma ({algo_id}) di dalam .kres tidak dikenali.")

    algo_name = ALGORITHM_NAMES[algo_id]
    offset = MAIN_HEADER_STRUCT.size

    if mode == MODE_FILE:
        orig_name, offset = _unpack_str(body_view, offset, "<H")
        orig_ext, offset = _unpack_str(body_view, offset, "<H")

        if offset + 8 + 32 > len(body_view):
            raise KresArchiveError("File .kres rusak: metadata file tunggal terpotong.")
        (orig_size,) = struct.unpack_from("<Q", body_view, offset)
        offset += 8
        sha_digest = bytes(body_view[offset : offset + 32])
        offset += 32

        meta_json_str, offset = _unpack_str(body_view, offset, "<I")
        try:
            extra_meta = json.loads(meta_json_str)
        except json.JSONDecodeError as exc:
            raise KresArchiveError("Metadata JSON di dalam file .kres rusak.") from exc

        if offset + 8 > len(body_view):
            raise KresArchiveError("File .kres rusak: ukuran payload tidak ditemukan.")
        (comp_size,) = struct.unpack_from("<Q", body_view, offset)
        offset += 8

        if offset + comp_size != len(body_view):
            raise KresArchiveError(
                "File .kres rusak: panjang payload terkompresi tidak sesuai."
            )

        payload = bytes(body_view[offset : offset + comp_size]) if load_payloads else b""
        # Validasi nama file agar tetap aman saat diekstrak
        safe_name = validate_safe_relative_path(Path(orig_name).name).as_posix()

        entry = ArchiveEntry(
            relative_path=safe_name,
            original_extension=orig_ext,
            original_size=orig_size,
            sha256_digest=sha_digest,
            compressed_data=payload,
        )
        return ArchiveInfo(
            version=version,
            mode=mode,
            algorithm_id=algo_id,
            algorithm_name=algo_name,
            created_timestamp=timestamp,
            root_name=orig_name,
            original_extension=orig_ext,
            total_original_size=orig_size,
            total_compressed_payload_size=comp_size,
            archive_file_size=file_size,
            directories=[],
            entries=[entry],
            extra_metadata=extra_meta,
        )

    # Mode Folder
    root_folder_name, offset = _unpack_str(body_view, offset, "<H")
    validate_safe_relative_path(Path(root_folder_name).name)

    meta_json_str, offset = _unpack_str(body_view, offset, "<I")
    try:
        extra_meta = json.loads(meta_json_str)
    except json.JSONDecodeError as exc:
        raise KresArchiveError("Metadata JSON folder di dalam file .kres rusak.") from exc

    if offset + 4 > len(body_view):
        raise KresArchiveError("File .kres rusak: jumlah subdirektori tidak ditemukan.")
    (dir_count,) = struct.unpack_from("<I", body_view, offset)
    offset += 4

    directories: List[str] = []
    for _ in range(dir_count):
        rel_dir, offset = _unpack_str(body_view, offset, "<H")
        validate_safe_relative_path(rel_dir)
        directories.append(rel_dir)

    if offset + 4 > len(body_view):
        raise KresArchiveError("File .kres rusak: jumlah file tidak ditemukan.")
    (file_count,) = struct.unpack_from("<I", body_view, offset)
    offset += 4

    entries: List[ArchiveEntry] = []
    total_orig_size = 0
    total_comp_size = 0

    for _ in range(file_count):
        rel_path, offset = _unpack_str(body_view, offset, "<H")
        validate_safe_relative_path(rel_path)
        orig_ext, offset = _unpack_str(body_view, offset, "<H")

        if offset + 8 + 32 + 8 > len(body_view):
            raise KresArchiveError(f"File .kres rusak pada entri '{rel_path}'.")
        (orig_size,) = struct.unpack_from("<Q", body_view, offset)
        offset += 8
        sha_digest = bytes(body_view[offset : offset + 32])
        offset += 32
        (comp_size,) = struct.unpack_from("<Q", body_view, offset)
        offset += 8

        if offset + comp_size > len(body_view):
            raise KresArchiveError(
                f"File .kres rusak: payload untuk '{rel_path}' terpotong."
            )

        payload = bytes(body_view[offset : offset + comp_size]) if load_payloads else b""
        offset += comp_size

        total_orig_size += orig_size
        total_comp_size += comp_size
        entries.append(
            ArchiveEntry(
                relative_path=rel_path,
                original_extension=orig_ext,
                original_size=orig_size,
                sha256_digest=sha_digest,
                compressed_data=payload,
            )
        )

    if offset != len(body_view):
        raise KresArchiveError("File .kres rusak: terdapat data sisa tak terduga di arsip.")

    return ArchiveInfo(
        version=version,
        mode=mode,
        algorithm_id=algo_id,
        algorithm_name=algo_name,
        created_timestamp=timestamp,
        root_name=root_folder_name,
        original_extension="",
        total_original_size=total_orig_size,
        total_compressed_payload_size=total_comp_size,
        archive_file_size=file_size,
        directories=directories,
        entries=entries,
        extra_metadata=extra_meta,
    )


def inspect_archive(archive_path: Path) -> ArchiveInfo:
    """Membaca metadata arsip .kres tanpa memuat payload penuh jika tidak diperlukan."""
    return read_archive(archive_path, load_payloads=False)
