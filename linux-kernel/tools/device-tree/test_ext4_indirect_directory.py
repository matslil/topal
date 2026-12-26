"""TK-DEC-717. Synthetic ext4 root and interior directory tables."""

import struct
import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4_directory import DirectoryComparison, INITIAL, change
from test_ext4_directory_index import index_block


def interior(pointers=(2, 3), bounds=(7,), *, size=1024, seed=INITIAL, edits=()):
    assert len(pointers) == len(bounds) + 1
    data = bytearray(size)
    struct.pack_into("<IHBB", data, 0, 0, min(size, 65535), 0, 0)
    struct.pack_into("<HHI", data, 8, size // 8 - 2, len(pointers), pointers[0])
    for i, (bound, block) in enumerate(zip(bounds, pointers[1:], strict=True)):
        struct.pack_into("<II", data, 16 + 8 * i, bound, block)
    for offset, value in edits:
        data[offset] = value
    active = data[:8 + len(pointers) * 8]
    struct.pack_into("<I", data, size - 4, crc32c(active + data[-8:], seed))
    return bytes(data)


def root(pointers=(4, 1), bounds=(7,), **options):
    return index_block(pointers=pointers, bounds=bounds, edits=[(30, 1)], **options)


def table(page, length=6144, pair=(2, 2)):
    return f"table ((1024, {length}, {INITIAL}, 192), ({display(pair)}, {page}))"


def node(page, *, lower=0, upper=7, seen=(4, 1), size=1024, seed=INITIAL):
    history = "empty" + "".join(f" append {block}" for block in seen)
    return (f"node (({size}, {6 * size}, {seed}, {page}), "
            f"({lower}, {upper}, {history}))")


class Ext4IndirectDirectory(DirectoryComparison):
    show_stages = True

    def compare_tables(self, cases, **pages):
        setup = """
table is filesystems ext4-directory indirect-root
node is filesystems ext4-directory indirect-node
empty : List Int is Empty
"""
        setup += "".join(self.bind_block(key, page) for key, page in pages.items())
        self.compare_directory(cases, setup)

    def test_root(self):
        expected = display(Some([(4, 0, 7), (1, 7, 2**32)]))
        self.compare_tables([
            (table("top"), expected),
            (table("top", 5 * 1024), expected),
            (table("top", 255 * 1024), expected),
            (table("top", 256 * 1024), "None"),
            (table("short", 4 * 1024), "None"),
            (table("top", 6145), "None"),
            (table("top", pair=(2, 11)), "None"),
            (table("plain"), "None"),
            (table("deeper"), "None"),
            (table("duplicate"), "None"),
            (table("damaged"), "None"),
        ], top=root(), short=root((2, 1)), plain=index_block(),
           deeper=index_block(edits=[(30, 2)]), duplicate=root((1, 1)),
           damaged=change(root(), -1))

    def test_interior(self):
        expected = display(Some([4, 1, 2, 3]))
        data = interior()
        self.compare_tables([
            (node("branch"), expected),
            (node("branch", lower=7, upper=7), expected),
            (node("branch", lower=9, upper=11), "None"),
            (node("branch", upper=6), "None"),
            (node("even", upper=6), "None"),
            (node("even", lower=6), "None"),
            (node("last", lower=7, upper=2**32, seen=(4, 1, 2, 3)),
             display(Some([4, 1, 2, 3, 5]))),
            (node("large", size=4096), expected),
        ], branch=data, even=interior(bounds=(6,)), last=interior((5,), ()),
           large=interior(size=4096))

    def test_checksum(self):
        data = interior()
        self.compare_tables([
            (node("spare"), display(Some([4, 1, 2, 3]))),
            (node("active"), "None"),
            (node("bad"), "None"),
            (node("original", seed=INITIAL + 1), "None"),
            (node("original select-index (0 .. 1023)"), "None"),
        ], spare=change(data, 24), active=change(data, 16),
           bad=change(data, -1), original=data)

    def test_header(self):
        pages = {f"p{i}": interior(edits=[edit]) for i, edit in enumerate((
            (0, 1), (4, 12), (6, 1), (7, 2), (8, 125), (10, 0), (10, 127), (-8, 1),
        ))}
        self.compare_tables([(node(page), "None") for page in pages], **pages)

    def test_references(self):
        pages = {f"p{i}": interior(pair) for i, pair in enumerate((
            (0, 3), (2, 0), (1, 3), (2, 4), (2, 2), (2, 6), (0x10000002, 3),
        ))}
        self.compare_tables([
            (node("prior", seen=(4, 1, 3)), "None"),
            *((node(page), "None") for page in pages),
        ], prior=interior(), **pages)


if __name__ == "__main__":
    unittest.main()
