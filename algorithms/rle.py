"""
Implementasi Mandiri Algoritma RLE (Run-Length Encoding).

Menggunakan skema PackBits-style byte-level RLE agar efisien pada data
berulang maupun data biner yang tidak banyak memiliki pengulangan:
- Byte kontrol 0..127   -> blok literal sepanjang (kontrol + 1) byte (1..128 byte)
- Byte kontrol 128..255 -> blok berulang sebanyak (kontrol - 128 + 2) kali (2..129 kali)
"""

from __future__ import annotations


class RLECompressor:
    """Kompresor dan dekompresor berbasis Run-Length Encoding (RLE)."""

    NAME = "RLE"
    MAX_LITERAL_RUN = 128
    MAX_REPEAT_RUN = 129

    def compress(self, data: bytes) -> bytes:
        """
        Mengompresi data biner menggunakan algoritma RLE.

        Parameter:
            data (bytes): Data asli yang akan dikompresi.

        Mengembalikan:
            bytes: Data hasil kompresi RLE.
        """
        if not data:
            return b""

        n = len(data)
        output = bytearray()
        literal_buffer = bytearray()
        i = 0

        def flush_literals() -> None:
            """Menuliskan buffer literal yang terkumpul ke output."""
            if literal_buffer:
                # Panjang literal 1..128 disimpan sebagai (len - 1) pada rentang 0..127
                output.append(len(literal_buffer) - 1)
                output.extend(literal_buffer)
                literal_buffer.clear()

        while i < n:
            current_byte = data[i]
            # Hitung panjang byte yang sama secara berurutan (maksimal 129)
            run_len = 1
            while (
                i + run_len < n
                and run_len < self.MAX_REPEAT_RUN
                and data[i + run_len] == current_byte
            ):
                run_len += 1

            # Gunakan blok berulang jika panjang >= 3, atau >= 2 saat buffer literal kosong
            if run_len >= 3 or (run_len == 2 and not literal_buffer):
                flush_literals()
                # Panjang pengulangan 2..129 dikodekan ke byte kontrol 128..255
                output.append(128 + (run_len - 2))
                output.append(current_byte)
                i += run_len
            else:
                literal_buffer.append(current_byte)
                i += 1
                if len(literal_buffer) == self.MAX_LITERAL_RUN:
                    flush_literals()

        flush_literals()
        return bytes(output)

    def decompress(self, data: bytes) -> bytes:
        """
        Mengembalikan data hasil kompresi RLE ke bentuk aslinya.

        Parameter:
            data (bytes): Data terkompresi RLE.

        Mengembalikan:
            bytes: Data asli hasil dekompresi.

        Raises:
            ValueError: Jika struktur data RLE rusak atau terpotong.
        """
        if not data:
            return b""

        n = len(data)
        output = bytearray()
        i = 0

        while i < n:
            control = data[i]
            i += 1

            if control < 128:
                # Blok literal: baca (control + 1) byte berikutnya apa adanya
                count = control + 1
                if i + count > n:
                    raise ValueError(
                        "Data RLE rusak: blok literal melebihi panjang data terkompresi."
                    )
                output.extend(data[i : i + count])
                i += count
            else:
                # Blok berulang: ulangi 1 byte berikutnya sebanyak (control - 128 + 2) kali
                count = (control - 128) + 2
                if i >= n:
                    raise ValueError(
                        "Data RLE rusak: nilai byte untuk blok berulang tidak ditemukan."
                    )
                repeated_byte = data[i]
                i += 1
                output.extend(bytes([repeated_byte]) * count)

        return bytes(output)


_default_rle = RLECompressor()


def compress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk kompresi RLE."""
    return _default_rle.compress(data)


def decompress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk dekompresi RLE."""
    return _default_rle.decompress(data)
