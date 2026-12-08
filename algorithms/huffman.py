"""
Implementasi Mandiri Algoritma Huffman Coding.

Prinsip kerja:
1. Menghitung frekuensi kemunculan setiap byte (0..255) pada data asli.
2. Membangun pohon biner Huffman (Huffman Tree) menggunakan min-heap (heapq):
   byte dengan frekuensi tinggi mendapat kode biner lebih pendek, sedangkan byte
   dengan frekuensi rendah mendapat kode biner lebih panjang.
3. Menyimpan tabel frekuensi ringkas di awal output terkompresi agar proses
   dekompresi dapat merekonstruksi pohon Huffman yang persis sama.
4. Menggunakan lookup state-machine per byte untuk dekompresi cepat pada file besar.
"""

from __future__ import annotations

import heapq
import struct
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class HuffmanNode:
    """Simpul pada pohon biner Huffman."""

    freq: int
    symbol: Optional[int] = None
    left: Optional[HuffmanNode] = None
    right: Optional[HuffmanNode] = None

    def is_leaf(self) -> bool:
        """Mengembalikan True jika simpul merupakan daun (menyimpan byte simbol)."""
        return self.symbol is not None


class HuffmanCompressor:
    """Kompresor dan dekompresor menggunakan algoritma Huffman Coding."""

    NAME = "Huffman"
    # Header: original_length (uint64), num_symbols (uint16), freq_width (uint8: 1, 2, 4, atau 8)
    HEADER_STRUCT = struct.Struct("<QHB")

    @staticmethod
    def _build_frequency_table(data: bytes) -> List[Tuple[int, int]]:
        """
        Menghitung frekuensi setiap byte (0..255) menggunakan bytes.count (level C).
        Mengembalikan daftar terurut pasangan (simbol, frekuensi) untuk frekuensi > 0.
        """
        freqs: List[Tuple[int, int]] = []
        for sym in range(256):
            cnt = data.count(sym)
            if cnt > 0:
                freqs.append((sym, cnt))
        return freqs

    @staticmethod
    def _build_huffman_tree(freqs: List[Tuple[int, int]]) -> HuffmanNode:
        """
        Membangun pohon Huffman deterministik dari tabel frekuensi.
        Tie-breaker urutan integer menjamin struktur pohon identik saat kompresi & dekompresi.
        """
        heap: List[Tuple[int, int, HuffmanNode]] = []
        counter = 0

        for sym, freq in sorted(freqs, key=lambda x: x[0]):
            node = HuffmanNode(freq=freq, symbol=sym)
            heapq.heappush(heap, (freq, counter, node))
            counter += 1

        while len(heap) > 1:
            freq1, _, left = heapq.heappop(heap)
            freq2, _, right = heapq.heappop(heap)
            merged = HuffmanNode(freq=freq1 + freq2, left=left, right=right)
            heapq.heappush(heap, (merged.freq, counter, merged))
            counter += 1

        return heap[0][2]

    @staticmethod
    def _generate_codes(root: HuffmanNode) -> Dict[int, Tuple[int, int]]:
        """
        Menghasilkan tabel kode biner Huffman untuk setiap simbol daun.
        Format entri: {simbol: (nilai_bit_integer, panjang_bit)}.
        """
        codes: Dict[int, Tuple[int, int]] = {}

        if root.is_leaf():
            # Kasus khusus: hanya ada 1 jenis byte unik pada data
            assert root.symbol is not None
            codes[root.symbol] = (0, 1)
            return codes

        # Traversal iterative stack (DFS) untuk menghindari batas rekursi
        stack: List[Tuple[HuffmanNode, int, int]] = [(root, 0, 0)]
        while stack:
            node, code_int, bit_len = stack.pop()
            if node.is_leaf():
                assert node.symbol is not None
                codes[node.symbol] = (code_int, bit_len)
            else:
                if node.right is not None:
                    stack.append((node.right, (code_int << 1) | 1, bit_len + 1))
                if node.left is not None:
                    stack.append((node.left, code_int << 1, bit_len + 1))

        return codes

    @staticmethod
    def _choose_freq_width(max_freq: int) -> int:
        """Memilih lebar byte terkecil untuk menyimpan nilai frekuensi."""
        if max_freq <= 0xFF:
            return 1
        if max_freq <= 0xFFFF:
            return 2
        if max_freq <= 0xFFFFFFFF:
            return 4
        return 8

    def compress(self, data: bytes) -> bytes:
        """
        Mengompresi data biner menggunakan algoritma Huffman Coding.

        Parameter:
            data (bytes): Data asli yang akan dikompresi.

        Mengembalikan:
            bytes: Header tabel frekuensi + bitstream Huffman terkompresi.
        """
        if not data:
            return b""

        orig_len = len(data)
        freqs = self._build_frequency_table(data)
        num_symbols = len(freqs)
        max_freq = max(freq for _, freq in freqs)
        freq_width = self._choose_freq_width(max_freq)

        freq_fmt = {1: "B", 2: "H", 4: "I", 8: "Q"}[freq_width]
        entry_struct = struct.Struct(f"<B{freq_fmt}")

        header = bytearray(self.HEADER_STRUCT.pack(orig_len, num_symbols, freq_width))
        for sym, freq in freqs:
            header.extend(entry_struct.pack(sym, freq))

        # Kasus khusus: data hanya tersusun dari 1 jenis byte (misalnya "AAAAAA")
        # Tidak perlu bitstream karena simbol & panjang asli sudah cukup merekonstruksi data.
        if num_symbols == 1:
            return bytes(header)

        tree = self._build_huffman_tree(freqs)
        code_table = self._generate_codes(tree)

        # Ubah dictionary ke list berukuran 256 agar lookup O(1) sangat cepat
        fast_codes: List[Tuple[int, int]] = [(0, 0)] * 256
        for sym, pair in code_table.items():
            fast_codes[sym] = pair

        encoded = bytearray()
        bit_buf = 0
        bit_cnt = 0

        for byte_val in data:
            code_int, code_len = fast_codes[byte_val]
            bit_buf = (bit_buf << code_len) | code_int
            bit_cnt += code_len

            while bit_cnt >= 8:
                bit_cnt -= 8
                encoded.append((bit_buf >> bit_cnt) & 0xFF)
                bit_buf &= (1 << bit_cnt) - 1

        # Tambahkan padding bit nol pada byte terakhir jika masih ada sisa bit
        if bit_cnt > 0:
            encoded.append((bit_buf << (8 - bit_cnt)) & 0xFF)

        return bytes(header) + bytes(encoded)

    @staticmethod
    def _build_byte_transition_table(
        root: HuffmanNode,
    ) -> List[List[Tuple[bytes, int]]]:
        """
        Membangun tabel transisi state per byte (256 kemungkinan byte untuk setiap
        simpul internal) guna mempercepat dekompresi pada file berukuran besar.
        """
        internal_nodes: List[HuffmanNode] = []
        node_to_id: Dict[int, int] = {}

        # Kumpulkan semua simpul internal dengan BFS (root = state 0)
        queue: List[HuffmanNode] = [root]
        while queue:
            node = queue.pop(0)
            if not node.is_leaf():
                node_to_id[id(node)] = len(internal_nodes)
                internal_nodes.append(node)
                if node.left is not None and not node.left.is_leaf():
                    queue.append(node.left)
                if node.right is not None and not node.right.is_leaf():
                    queue.append(node.right)

        table: List[List[Tuple[bytes, int]]] = []
        for start_node in internal_nodes:
            row: List[Tuple[bytes, int]] = []
            for byte_val in range(256):
                cur = start_node
                emitted = bytearray()
                for bit_idx in range(7, -1, -1):
                    bit = (byte_val >> bit_idx) & 1
                    cur = cur.right if bit else cur.left  # type: ignore[assignment]
                    if cur is None:
                        raise ValueError("Pohon Huffman tidak valid.")
                    if cur.is_leaf():
                        assert cur.symbol is not None
                        emitted.append(cur.symbol)
                        cur = root
                row.append((bytes(emitted), node_to_id[id(cur)]))
            table.append(row)

        return table

    def decompress(self, data: bytes) -> bytes:
        """
        Mengembalikan data hasil kompresi Huffman ke bentuk aslinya.

        Parameter:
            data (bytes): Data terkompresi Huffman.

        Mengembalikan:
            bytes: Data asli hasil dekompresi.

        Raises:
            ValueError: Jika header atau bitstream Huffman rusak / tidak valid.
        """
        if not data:
            return b""

        if len(data) < self.HEADER_STRUCT.size:
            raise ValueError("Data Huffman rusak: header tidak lengkap.")

        orig_len, num_symbols, freq_width = self.HEADER_STRUCT.unpack_from(data, 0)
        if num_symbols == 0 or num_symbols > 256:
            raise ValueError("Data Huffman rusak: jumlah simbol tidak valid.")
        if freq_width not in (1, 2, 4, 8):
            raise ValueError("Data Huffman rusak: lebar frekuensi tidak valid.")

        freq_fmt = {1: "B", 2: "H", 4: "I", 8: "Q"}[freq_width]
        entry_struct = struct.Struct(f"<B{freq_fmt}")
        offset = self.HEADER_STRUCT.size
        expected_table_bytes = num_symbols * entry_struct.size

        if len(data) < offset + expected_table_bytes:
            raise ValueError("Data Huffman rusak: tabel frekuensi terpotong.")

        freqs: List[Tuple[int, int]] = []
        seen_symbols = set()
        total_freq = 0
        for _ in range(num_symbols):
            sym, freq = entry_struct.unpack_from(data, offset)
            offset += entry_struct.size
            if freq == 0 or sym in seen_symbols:
                raise ValueError("Data Huffman rusak: entri tabel frekuensi tidak valid.")
            seen_symbols.add(sym)
            freqs.append((sym, freq))
            total_freq += freq

        if total_freq != orig_len:
            raise ValueError(
                "Data Huffman rusak: jumlah total frekuensi tidak cocok dengan panjang asli."
            )

        # Kasus khusus 1 simbol unik
        if num_symbols == 1:
            if offset != len(data):
                raise ValueError("Data Huffman rusak: terdapat byte sisa tak terduga.")
            only_sym = freqs[0][0]
            return bytes([only_sym]) * orig_len

        payload = memoryview(data)[offset:]
        if len(payload) == 0:
            raise ValueError("Data Huffman rusak: bitstream kosong.")

        tree = self._build_huffman_tree(freqs)
        output = bytearray()

        # Gunakan state machine per byte untuk payload >= 2 KB agar sangat cepat
        if len(payload) >= 2048:
            trans_table = self._build_byte_transition_table(tree)
            state = 0
            last_idx = len(payload) - 1
            for idx, byte_val in enumerate(payload):
                emitted, state = trans_table[state][byte_val]
                if emitted:
                    output.extend(emitted)
                    if len(output) >= orig_len:
                        if idx != last_idx:
                            raise ValueError(
                                "Data Huffman rusak: panjang data melebihi ukuran asli."
                            )
                        break
        else:
            # Traversal bit-demi-bit langsung pada pohon untuk data kecil
            cur = tree
            last_idx = len(payload) - 1
            for idx, byte_val in enumerate(payload):
                for bit_idx in range(7, -1, -1):
                    bit = (byte_val >> bit_idx) & 1
                    cur = cur.right if bit else cur.left  # type: ignore[assignment]
                    if cur is None:
                        raise ValueError("Data Huffman rusak: simpul pohon tidak ditemukan.")
                    if cur.is_leaf():
                        assert cur.symbol is not None
                        output.append(cur.symbol)
                        cur = tree
                        if len(output) == orig_len:
                            break
                if len(output) == orig_len:
                    if idx != last_idx:
                        raise ValueError(
                            "Data Huffman rusak: terdapat byte berlebih setelah akhir data."
                        )
                    break

        if len(output) < orig_len:
            raise ValueError("Data Huffman rusak: bitstream terpotong sebelum selesai.")

        return bytes(output[:orig_len])


_default_huffman = HuffmanCompressor()


def compress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk kompresi Huffman."""
    return _default_huffman.compress(data)


def decompress(data: bytes) -> bytes:
    """Fungsi pembantu tingkat modul untuk dekompresi Huffman."""
    return _default_huffman.decompress(data)
