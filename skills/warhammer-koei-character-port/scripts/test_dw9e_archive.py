"""Offline boundaries and alignment checks for the DW9E research reader."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from dw9e_archive import Archive, align, decompress_zp1, parts


def zp1(raw, block_size=128, variant=0):
    chunks = [raw[i:i + block_size] for i in range(0, len(raw), block_size)]
    stored = []
    for chunk in chunks:
        payload = zlib.compress(chunk)
        stored.append(chunk if variant == 2 else struct.pack('<I', len(payload)) + payload)
    data = bytearray(struct.pack('<4s3I', b'zp1' + bytes([variant]), len(raw), block_size, len(chunks)))
    data.extend(struct.pack(f'<{len(stored)}I', *map(len, stored)))
    data.extend(bytes(2048 - len(data)))
    for chunk in stored:
        data.extend(chunk)
        data.extend(bytes(align(len(data)) - len(data)))
    return data


class ReaderTests(unittest.TestCase):
    def test_multiple_blocks_use_128_alignment_after_first_2048(self):
        raw = bytes(range(256)) * 3
        self.assertEqual(decompress_zp1(zp1(raw), len(raw)), raw)

    def test_variant_two_raw_blocks(self):
        raw = bytes(range(134))
        self.assertEqual(decompress_zp1(zp1(raw, variant=2), len(raw)), raw)

    def test_corrupt_prefix_is_not_silently_treated_as_raw(self):
        data = zp1(b'content')
        struct.pack_into('<I', data, 2048, 999)
        with self.assertRaises(ValueError):
            decompress_zp1(data, 7)

    def test_truncated_payload(self):
        data = zp1(b'content')
        with self.assertRaises(ValueError):
            decompress_zp1(data[:2052], 7)

    def test_wrong_unpacked_size(self):
        with self.assertRaises(ValueError):
            decompress_zp1(zp1(b'content'), 999)

    def test_datatable_bounds(self):
        valid = struct.pack('<3I', 1, 12, 3) + b'abc'
        self.assertEqual(parts(valid), [b'abc'])
        with self.assertRaises(ValueError):
            parts(valid[:-1])

    def test_sparse_index_and_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'LINKIDX_000.BIN').write_bytes(
                struct.pack('<8Q', 0, 0, 0, 0, 0, 3, 3, 0))
            (root/'LINKFILE_000.BIN').write_bytes(b'abc')
            archive = Archive(root)
            self.assertEqual(archive.read_entry(1), b'abc')
            for index in (-1, 2):
                with self.assertRaises(IndexError):
                    archive.read_entry(index)
            with self.assertRaises(ValueError):
                archive.read_entry(0)
            with self.assertRaises(ValueError):
                archive.read_entry(1, max_bytes=2)
            (root/'LINKFILE_000.BIN').write_bytes(b'ab')
            with self.assertRaises(ValueError):
                Archive(root).read_entry(1)


if __name__ == '__main__':
    unittest.main()
