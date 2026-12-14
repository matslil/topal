"""TK-EXT4-BLOCK-001. Inode extent records with invented block numbers."""

import struct
import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import display
from test_ext4 import FILESYSTEMS


EXTENTS = KERNEL / "kernel/filesystems/ext4-extents.t"
BAD = "InvalidExtent"
HOLE = "ExtentHole"
UNWRITTEN = "UnwrittenExtent"


def leaf(*rows, magic=0xF30A, capacity=4, depth=0, entries=None):
    raw = bytearray(60)
    count = len(rows) if entries is None else entries
    struct.pack_into("<HHHHI", raw, 0, magic, count, capacity, depth, 0)
    for i, (logical, encoded, start) in enumerate(rows):
        struct.pack_into("<IHHI", raw, 12 + i * 12, logical, encoded,
                         start >> 32, start % 2**32)
    return bytes(raw)


def mapped(block, start, end):
    return "InitializedBlock " + display((block, start, end))


class Ext4Extents(PublishedComparison):
    def compare_rows(self, rows, *, first=2, blocks=512):
        bindings = ["resolve is filesystems ext4-extents resolve",
                    "address is filesystems ext4-extents initialized"]
        calls, expected, seen = [], [], {}
        for data, logical, result in rows:
            if isinstance(data, bytes):
                if data not in seen:
                    seen[data] = self.bind_bytes(len(seen), data, bindings)
                data = seen[data]
            arguments = f"(({first}, {blocks}, {logical}), {data})"
            calls.append(f"resolve {arguments}")
            expected.append(result)
            if result.startswith("InitializedBlock "):
                expected.append("Some " + result.removeprefix("InitializedBlock "))
            else:
                expected.append("None")
            calls.append(f"address {arguments}")
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_runs(self):
        data = leaf((0, 3, 80), (3, 1, 41), (4, 1, 42), (7, 2, 510))
        self.compare_rows([
            (data, 0, mapped(80, 80, 83)),
            (data, 2, mapped(82, 80, 83)),
            (data, 3, mapped(41, 41, 42)),
            (data, 4, mapped(42, 42, 43)),
            (data, 5, HOLE),
            (data, 8, mapped(511, 510, 512)),
            (data, 9, HOLE),
        ])

    def test_sparse(self):
        data = leaf((3, 0x8002, 21), (6, 1, 51))
        self.compare_rows([
            (leaf(), 0, HOLE),
            (data, 0, HOLE),
            (data, 3, UNWRITTEN),
            (data, 4, UNWRITTEN),
            (data, 5, HOLE),
            (data, 6, mapped(51, 51, 52)),
        ])

    def test_boundary(self):
        start = 2**32 + 128
        data = leaf((0, 32768, start), (32768, 32769, 32))
        self.compare_rows([
            (data, 32767, mapped(start + 32767, start, start + 32768)),
            (data, 32768, UNWRITTEN),
            (data, 32769, HOLE),
            (leaf((0, 1, 2**48 - 1)), 0, mapped(2**48 - 1, 2**48 - 1, 2**48)),
            (leaf((0, 2, 2**48 - 1)), 0, BAD),
        ], blocks=2**48 + 1)

    def test_header(self):
        row = (0, 1, 42)
        self.compare_rows([
            (leaf(row, magic=0x0AF3), 0, BAD),
            (leaf(row, capacity=0), 0, BAD),
            (leaf(row, capacity=5), 0, BAD),
            (leaf(row, entries=5), 0, BAD),
            (leaf(row, depth=1), 0, "ExternalTree"),
            (leaf(depth=1), 0, BAD),
            (leaf(row, depth=6), 0, BAD),
            (leaf(row, capacity=1), 0, mapped(42, 42, 43)),
        ])

    def test_order(self):
        row = (1, 2, 42)
        self.compare_rows([
            (leaf(row, (0, 1, 20)), 1, BAD),
            (leaf(row, (2, 1, 20)), 1, BAD),
            (leaf(row, (3, 0, 20)), 1, BAD),
            (leaf(row, (3, 1, 20)), 1, mapped(42, 42, 44)),
        ])

    def test_physical(self):
        row = (0, 3, 20)
        self.compare_rows([
            (leaf(row, (3, 2, 511)), 0, BAD),
            (leaf(row, (3, 1, 1)), 0, BAD),
            (leaf(row, (3, 2, 19)), 0, BAD),
            (leaf(row, (3, 0x8001, 22)), 0, BAD),
            (leaf(row, (3, 2, 23)), 0, mapped(20, 20, 23)),
        ])

    def test_length(self):
        data = leaf((2**32 - 2, 1, 20))
        self.compare_rows([
            (data, 2**32 - 2, mapped(20, 20, 21)),
            (data, 2**32 - 1, BAD),
            (data, -1, BAD),
            (leaf((2**32 - 2, 2, 20)), 0, BAD),
        ])

    def test_shape(self):
        self.compare_rows([
            (leaf()[:-1], 0, BAD),
            (leaf() + bytes(1), 0, BAD),
            ("sample0 append (-1)", 0, BAD),
            ("sample0 append 256", 0, BAD),
            (leaf(), 0, HOLE),
        ])


if __name__ == "__main__":
    unittest.main()
