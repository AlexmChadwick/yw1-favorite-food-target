"""Level-5 3DS container decompression.

Every compressed block starts with a little-endian u32: bits 0-2 = method,
bits 3-31 = decompressed size.
  0 = stored, 1 = LZ10, 2 = Huffman (4-bit symbols), 3 = Huffman (8-bit symbols),
  4 = RLE, 5 = zlib.
LZ10 / Huffman / RLE follow the well known Nintendo GBA/DS BIOS formats (as documented
in GBATEK), just with Level-5's own 4-byte header in front.
"""
import struct
import zlib


def peek_header(data):
    hdr = struct.unpack_from("<I", data, 0)[0]
    return hdr & 7, hdr >> 3


def decompress(data):
    if len(data) < 4:
        raise ValueError("truncated Level-5 header")
    method, size = peek_header(data)
    body = bytes(data[4:])
    if method == 0:
        return body[:size] if size else body
    if method == 1:
        return _lz10(body, size)
    if method == 2:
        return _huffman(body, size, 4)
    if method == 3:
        return _huffman(body, size, 8)
    if method == 4:
        return _rle(body, size)
    if method == 5:
        return zlib.decompress(body)
    raise ValueError("unknown Level-5 compression method %d" % method)


def _lz10(src, size):
    out = bytearray()
    i = 0
    while len(out) < size:
        flags = src[i]
        i += 1
        for bit in range(7, -1, -1):
            if len(out) >= size:
                break
            if flags >> bit & 1:
                hi, lo = src[i], src[i + 1]
                i += 2
                length = (hi >> 4) + 3
                back = ((hi & 0xF) << 8 | lo) + 1
                if back > len(out):
                    raise ValueError("LZ10 back-reference before start of output")
                start = len(out) - back
                for k in range(length):
                    out.append(out[start + k])
            else:
                out.append(src[i])
                i += 1
    return bytes(out[:size])


def _huffman(src, size, bits):
    """GBATEK Huffman: byte 0 = (tree table size / 2) - 1, byte 1 = root node, then the
    node table; the bitstream follows as u32 LE words read MSB first.
    Node byte: bits 0-5 = offset, bit 7 = left child is a leaf, bit 6 = right child is a leaf.
    Children of the node at table position p are at (p & ~1) + offset*2 + 2 (+0 left, +1 right).
    """
    table_end = (src[0] + 1) * 2
    symbols_needed = size * 8 // bits
    symbols = []
    pos = 1                    # position of the current node inside src
    word_off = table_end
    while len(symbols) < symbols_needed:
        word = struct.unpack_from("<I", src, word_off)[0]
        word_off += 4
        for bit in range(31, -1, -1):
            node = src[pos]
            child = (pos & ~1) + (node & 0x3F) * 2 + 2
            right = word >> bit & 1
            is_leaf = node >> (6 if right else 7) & 1
            pos = child + right
            if is_leaf:
                symbols.append(src[pos])
                pos = 1
                if len(symbols) >= symbols_needed:
                    break
    if bits == 8:
        return bytes(symbols[:size])
    # 4-bit: low nibble comes first
    return bytes((symbols[2 * j] & 0xF) | (symbols[2 * j + 1] & 0xF) << 4 for j in range(size))


def _rle(src, size):
    out = bytearray()
    i = 0
    while len(out) < size:
        flag = src[i]
        i += 1
        if flag & 0x80:
            out += bytes([src[i]]) * ((flag & 0x7F) + 3)
            i += 1
        else:
            n = flag + 1
            out += src[i:i + n]
            i += n
    return bytes(out[:size])
