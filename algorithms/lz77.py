"""
Implementasi Mandiri Algoritma LZ77 (Lempel-Ziv 77).

Prinsip kerja:
1. Mempertahankan Sliding Window (jendela geser, default 4096 byte) berisi data
   yang telah diproses dan Look-Ahead Buffer (hingga 18 byte) untuk data yang
   sedang diamati.
2. Mencari kecocokan terpanjang (minimal 3 byte) di dalam sliding window
   menggunakan indeks hash 3-byte agar pencarian tetap cepat pada file besar.
3. Token dikelompokkan per 8 item dengan 1 byte flag (bitmap):
   - Bit 0: Literal (1 byte data mentah)
   - Bit 1: Pointer Match 2-byte -> 12 bit (offset - 1) | 4 bit (length - 3)
"""

from __future__ import annotations

import struct
from typing import List


class LZ77Compressor:
    """Kompresor dan dekompresor menggunakan algoritma LZ77 (Sliding Window)."""

    NAME = "LZ77"
    WINDOW_SIZE = 4096  # 12 bit: offset 1..4096
    MIN_MATCH = 3
    MAX_MATCH = 18      # 4 bit: panjang 3..18 (disimpan sebagai length - 3 = 0..15)
    HASH_SIZE = 65536   # Tabel hash 16-bit untuk 3 byte berurutan
    MAX_CHAIN = 24      # Batas rantai kandidat per posisi demi kecepatan optimal
    HEADER_STRUCT = struct.Struct("<Q")

    def compress(self, data: bytes) -> bytes:
        """
        Mengompresi data biner menggunakan algoritma LZ77.

        Parameter:
            data (bytes): Data asli yang akan dikompresi.

        Mengembalikan:
            bytes: Header panjang asli (8 byte) + aliran token LZ77.
        """
        if not data:
            return b""

        n = len(data)
        output = bytearray(self.HEADER_STRUCT.pack(n))

        # Tabel hash 3-byte untuk menemukan kandidat match di sliding window dengan cepat
        head: List[int] = [-1] * self.HASH_SIZE
        prev: List[int] = [-1] * self.WINDOW_SIZE
        window_mask = self.WINDOW_SIZE - 1

        def insert_hash(index: int) -> int:
            """Memasukkan posisi ke rantai hash 3-byte dan mengembalikan kandidat sebelumnya."""
            h = ((data[index] << 8) ^ (data[index + 1] << 4) ^ data[index + 2]) & 0xFFFF
            cand = head[h]
            prev[index & window_mask] = cand
            head[h] = index
            return cand

        pos = 0
        # Buffer sementara untuk maksimal 8 token sebelum dituliskan bersama 1 flag byte
        flag_byte = 0
        flag_bit = 0
        chunk_buf = bytearray()

        def flush_chunk() -> None:
            nonlocal flag_byte, flag_bit
            if flag_bit > 0:
                output.append(flag_byte)
                output.extend(chunk_buf)
                flag_byte = 0
                flag_bit = 0
                chunk_buf.clear()

        while pos < n:
            best_len = 0
            best_offset = 0

            if pos + self.MIN_MATCH <= n:
                max_possible = min(self.MAX_MATCH, n - pos)
                cand = insert_hash(pos)
                chain_steps = 0
                min_pos = pos - self.WINDOW_SIZE

                while cand >= 0 and cand >= min_pos and chain_steps < self.MAX_CHAIN:
                    # Pemeriksaan cepat ujung match saat ini sebelum memindai dari awal
                    if (
                        best_len == 0
                        or data[cand + best_len] == data[pos + best_len]
                    ):
                        # Hitung panjang kecocokan (mendukung self-overlap jika offset < length)
                        match_len = 0
                        while (
                            match_len < max_possible
                            and data[cand + match_len] == data[pos + match_len]
                        ):
                            match_len += 1

                        if match_len > best_len:
                            best_len = match_len
                            best_offset = pos - cand
                            if best_len == max_possible:
                                break

                    cand = prev[cand & window_mask]
                    chain_steps += 1

            if best_len >= self.MIN_MATCH:
                # Token Match (bit = 1): 2 byte big-endian [12-bit offset-1 | 4-bit length-3]
                flag_byte |= 1 << flag_bit
                encoded_pair = ((best_offset - 1) << 4) | (best_len - self.MIN_MATCH)
                chunk_buf.append((encoded_pair >> 8) & 0xFF)
                chunk_buf.append(encoded_pair & 0xFF)

                # Perbarui hash untuk byte yang dilewati di dalam match agar tetap terindeks
                limit = min(pos + best_len, n - self.MIN_MATCH + 1)
                for skip in range(pos + 1, limit):
                    insert_hash(skip)

                pos += best_len
            else:
                # Token Literal (bit = 0): 1 byte data asli
                chunk_buf.append(data[pos])
                pos += 1

            flag_bit += 1
            if flag_bit == 8:
                flush_chunk()

        flush_chunk()
        return bytes(output)

    def decompress(self, data: bytes) -> bytes:
        """
        Mengembalikan data hasil kompresi LZ77 ke bentuk aslinya.

        Parameter:
            data (bytes): Data terkompresi LZ77.

        Mengembalikan:
            bytes: Data asli hasil dekompresi.

        Raises:
            ValueError: Jika header, offset, atau aliran token LZ77 rusak.
        """
        if not data:
            return b""

        if len(data) < self.HEADER_STRUCT.size:
            raise ValueError("Data LZ77 rusak: header panjang asli tidak lengkap.")

        (orig_len,) = self.HEADER_STRUCT.unpack_from(data, 0)
        idx = self.HEADER_STRUCT.size
        n = len(data)
        output = bytearray()

        while len(output) < orig_len:
            if idx >= n:
                raise ValueError("Data LZ77 rusak: aliran data terpotong sebelum selesai.")

            flag_byte = data[idx]
            idx += 1

            for bit_pos in range(8):
                if len(output) >= orig_len:
                    break

                is_match = (flag_byte >> bit_pos) & 1
                if is_match:
                    if idx + 2 > n:
                        raise ValueError("Data LZ77 rusak: token match tidak lengkap.")
                    pair = (data[idx] << 8) | data[idx + 1]
                    idx += 2

                    offset = (pair >> 4) + 1
                    length = (pair & 0x0F) + self.MIN_MATCH

                    if offset > len(output):
                        raise ValueError(
                            f"Data LZ77 rusak: offset ({offset}) melebihi panjang output ({len(output)})."
                        )
                    if len(output) + length > orig_len:
                        raise ValueError(
                            "Data LZ77 rusak: panjang dekompresi melebihi ukuran asli."
                        )

                    # Salin byte per byte agar mendukung pola berulang (offset < length)
                    start = len(output) - offset
                    for k in range(length):
                        output.append(output[start + k])
                else:
                    if idx >= n:
                        raise ValueError("Data LZ77 rusak: token literal hilang.")
                    output.append(data[idx])
                    idx += 1

        if idx != n:
            raise ValueError("Data LZ77 rusak: terdapat byte berlebih di akhir aliran data.")

        return bytes(output)


_default_lz77 = LZ77Compressor()


def compress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk kompresi LZ77."""
    return _default_lz77.compress(data)


def decompress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk dekompresi LZ77."""
    return _default_lz77.decompress(data)
