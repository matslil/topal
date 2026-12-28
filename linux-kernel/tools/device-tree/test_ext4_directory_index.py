"""TK-DEC-713. Invented checksummed ext4 directory index roots."""

import struct
import unittest

from test_crc32c import crc32c
from test_ext4_directory import DirectoryComparison, INITIAL, change, record
from test_ext4_inode import GENERATION, inode_seed


def index_block(*, size=1024, pair=(2, 2), pointers=(2, 1),
                bounds=(0x80000000,), version=1, seed=INITIAL, edits=()):
    """Build the dot entries and the active table independently of the reader."""
    assert len(bounds) + 1 == len(pointers)
    data = bytearray(record(pair[0], b".", 2) + record(pair[1], b"..", 2, size - 12))
    struct.pack_into("<IBBBB", data, 24, 0, version, 8, 0, 0)
    capacity = (size - 32 - 8) // 8
    struct.pack_into("<HHI", data, 32, capacity, len(pointers), pointers[0])
    for i, (boundary, block) in enumerate(zip(bounds, pointers[1:], strict=True)):
        struct.pack_into("<II", data, 40 + i * 8, boundary, block)
    for offset, value in edits:
        data[offset] = value
    length = 32 + 8 * len(pointers)
    residue = crc32c(data[-8:], crc32c(data[:length], seed))
    struct.pack_into("<I", data, size - 4, residue)
    return bytes(data)


def check(name, *, size=1024, length=3072, seed=INITIAL, inodes=192, pair=(2, 2)):
    return (f"direct (({size}, {length}, {seed}, {inodes}), "
            f"(({pair[0]}, {pair[1]}), {name}))")


class Ext4DirectoryIndex(DirectoryComparison):
    show_stages = True

    def roots(self, cases, extra="", **blocks):
        setup = "direct is filesystems ext4-directory direct-index?\n"
        setup += "".join(self.bind_block(key, value) for key, value in blocks.items())
        self.compare_directory(cases, setup + extra)

    def test_checksum(self):
        block = index_block()
        self.roots([
            (check("index-page"), "true"),
            (check("spare"), "true"),
            (check("changed"), "false"),
            (check("tail"), "false"),
            (check("index-page", seed=INITIAL + 1), "false"),
            (check("index-page", seed=-1), "false"),
        ], **{"index-page": block, "spare": change(block, 48),
              "changed": change(block, 42), "tail": change(block, -1)})

    def test_large(self):
        pair = (141, 11)
        seed = inode_seed(pair[0], GENERATION)
        data = index_block(size=4096, seed=seed, pair=pair, version=2,
                           pointers=(3, 1, 4, 2), bounds=(4, 5, 5))
        self.roots([
            (check("large", size=4096, length=20480, seed=seed, pair=pair), "true"),
            (check("large", size=4096, length=20480, seed=seed, pair=(141, 2)), "false"),
            (check("large", size=4096, length=20480, seed=seed, pair=pair, inodes=140), "false"),
        ], large=data)

    def test_bounds(self):
        single = index_block(pointers=(1,), bounds=(), version=0)
        self.roots([
            (check("single", length=2048), "true"),
            (check("single"), "false"),
            (check("single", length=2049), "false"),
            (check("single append 0", length=2048), "false"),
            (check("short", length=2048), "false"),
            (check("invalid", length=2048), "false"),
            (check("single", length=2048, inodes=2**32), "false"),
        ], """
short is single select-index (0 .. 1023)
invalid is ((single select-index (0 .. 49)) append 256) concat (single select-index (50 .. 1024))
""", single=single)

    def refusals(self, *pages, length=3072):
        blocks = {f"page{i}": value for i, value in enumerate(pages)}
        self.roots([(check(name, length=length), "false") for name in blocks], **blocks)

    def test_anchors(self):
        self.refusals(*(index_block(edits=[edit]) for edit in (
            (0, 3), (4, 16), (6, 2), (7, 1), (8, 47),
            (12, 3), (16, 0), (18, 1), (19, 7), (21, 47),
        )))

    def test_format(self):
        self.refusals(*(index_block(edits=[edit]) for edit in (
            (24, 1), (28, 3), (28, 6), (29, 9), (30, 1), (31, 1),
            (32, 122), (34, 0), (34, 124), (-8, 1),
        )))

    def test_table(self):
        self.refusals(*(index_block(pointers=values) for values in (
            (0, 1), (1, 0), (1, 1), (1, 3), (3, 2), (1, 0x10000002),
        )), index_block(bounds=(0,)))

    def test_order(self):
        self.refusals(*(index_block(pointers=(3, 1, 2), bounds=values)
                        for values in ((2, 2), (5, 4), (0xFFFFFFFE, 2))), length=4096)

    def test_capacity(self):
        # The last pointer ends exactly where the checksum tail begins.
        pointers = tuple(range(123, 0, -1))
        bounds = tuple(range(2, 246, 2))
        block = index_block(pointers=pointers, bounds=bounds)
        self.roots([
            (check("full", length=124 * 1024), "true"),
            (check("damaged", length=124 * 1024), "false"),
        ], self.bind("full", block) + """
damaged is (full select-index (0 .. 1012)) concat (full select-index (1004 .. 1008)) concat (full select-index (1016 .. 1024))
""")


if __name__ == "__main__":
    unittest.main()
