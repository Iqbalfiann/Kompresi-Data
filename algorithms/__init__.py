"""
Paket algoritma kompresi KRES (implementasi mandiri tanpa library kompresi bawaan).

Berisi tiga algoritma utama:
- RLE (Run-Length Encoding)
- Huffman Coding
- LZ77 (Lempel-Ziv 77)
"""

from algorithms.rle import RLECompressor, compress as rle_compress, decompress as rle_decompress
from algorithms.huffman import HuffmanCompressor, compress as huffman_compress, decompress as huffman_decompress
from algorithms.lz77 import LZ77Compressor, compress as lz77_compress, decompress as lz77_decompress

__all__ = [
    "RLECompressor",
    "HuffmanCompressor",
    "LZ77Compressor",
    "rle_compress",
    "rle_decompress",
    "huffman_compress",
    "huffman_decompress",
    "lz77_compress",
    "lz77_decompress",
]
