"""TK-DEC-714. Exact name lookup over a complete direct index and its leaves."""

import unittest

from test_ext4_blocks import USED, marked
from test_ext4_directory import DirectoryComparison, change, record, sealed_leaf
from test_ext4_directory_index import index_block
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_iteration import DATA_ONE, DATA_TWO, MAP_ONE, MAP_TWO, plan
from test_ext4_lookup import MEMBERS, LookupComparison, request
from test_ext4_search import SEARCH


ROOT = index_block()
EARLY = sealed_leaf(record(11, b"bin", 2, 1012))
LATE = sealed_leaf(record(13, b"shell", 1, 1012))
MAP_THREE = """
mapped-three is receive ((read-two, 19, 1024), Some (facts, 19, 3072, 1024, bitmap))
"""
DATA_THREE = """
done is receive ((mapped-three, 20, 1024), Some (facts, 20, 30720, 1024, third))
answer is match-name done
"""


class Ext4IndexAdmission(DirectoryComparison):
    show_stages = True

    def test_feature(self):
        self.compare_directory([
            ("accept ((1024, 60, 66), (2048, 528384, name))", "true"),
            ("accept ((1024, 28, 66), (2048, 528384, name))", "false"),
            ("accept ((1024, 60, 64), (2048, 528384, name))", "false"),
            ("accept ((1024, 60, 4162), (2048, 528384, name))", "false"),
            ("accept ((1024, 60, 66), (2048, 528384, name append 47))", "false"),
            ("accept ((1024, 60, 66), (2048, 4096, name))", "false"),
            ("accept ((1024, 60, 66), (2048, 530432, name))", "false"),
            ("accept ((1024, 60, 66), (1024, 528384, name))", "false"),
            ("accept ((1024, 60, 66), (126976, 528384, name))", "true"),
            ("accept ((1024, 60, 66), (128000, 528384, name))", "true"),
            # One root with 123 nodes of up to 126 leaves each.
            ("accept ((1024, 60, 66), (15996928, 528384, name))", "true"),
            ("accept ((1024, 60, 66), (15997952, 528384, name))", "false"),
            ("filesystems ext4-directory linear? ((1024, 60, 66), (2048, 528384))", "false"),
        ], self.bind("name", b"bin") + "accept is filesystems ext4-directory search-format?\n")

    def test_metadata_format(self):
        # Metadata does not need the walk's limit of one interior level.
        self.compare_directory([
            ("metadata ((1024, 60, 66), (128000, 528384))", "true"),
            ("search ((1024, 60, 66), (128000, 528384, name))", "true"),
            ("metadata ((1024, 60, 66), (15997952, 528384))", "true"),
            ("search ((1024, 60, 66), (15997952, 528384, name))", "false"),
            ("metadata ((4096, 60, 194), (8192, 528384))", "true"),
            ("metadata ((4096, 60, 194), (4096, 528384))", "false"),
            ("metadata ((4096, 60, 194), (8193, 528384))", "false"),
            ("metadata ((0, 60, 194), (8192, 528384))", "false"),
            ("metadata ((1024, 28, 66), (2048, 528384))", "false"),
            ("metadata ((1024, 60, 4162), (2048, 528384))", "false"),
            ("metadata ((1024, 60, 66), (2048, 524288))", "false"),
        ], self.bind("name", b"sh") + """
metadata is filesystems ext4-directory indexed-directory?
search is filesystems ext4-directory search-format?
""")


class Ext4IndexSearch(LookupComparison):
    show_stages = True

    def walk(self, cases, *, name=b"bin", index=ROOT, last=LATE,
             allocation=True, compatible=0x3C):
        directory = inode(size=3072, sectors=6, flags=0x81000,
                          mapping=leaf((0, 1, 25), (1, 2, 29)))
        used = USED | ({29, 30} if allocation else {29})
        setup = (self.bind("wanted", name) + SEARCH
                 + self.bind_block("first", index) + MAP_ONE + DATA_ONE
                 + self.bind_block("second", EARLY) + MAP_TWO + DATA_TWO
                 + self.bind_block("third", last) + MAP_THREE + DATA_THREE)
        self.root_entry(cases, bits=MEMBERS, prefix=marked(used), compatible=compatible,
                        root=directory, extra=setup)

    def test_first_leaf(self):
        self.walk([
            ("failed? (list-root entry)", "true"),
            ("ask (mapped-one, (16, 1024))", plan(16, 25)),
            ("ask (mapped-two, (18, 1024))", plan(18, 29)),
            ("found? (match-name read-two)", "None"),
            ("ask (read-two, (15, 1024))", "None"),
            ("ask (read-two, (19, 1024))", plan(19, 3)),
            ("ask (mapped-three, (20, 1024))", plan(20, 30)),
            ("visible done", "None"),
            ("found? (lookup (done, wanted))", "None"),
            ("found? answer", "Some true"),
            ("slot (answer, (20, 256))", "None"),
            ("slot (answer, (21, 256))", request(11, 21)),
        ])

    def test_last_leaf(self):
        self.walk([
            ("found? (match-name read-two)", "None"),
            ("found? answer", "Some true"),
            ("slot (answer, (21, 256))", request(13, 21)),
        ], name=b"shell")

    def test_absent(self):
        self.walk([
            ("found? (match-name read-two)", "None"),
            ("found? answer", "Some false"),
            ("slot (answer, (21, 256))", "None"),
        ], name=b"Shell")

    def test_no_feature(self):
        self.walk([
            ("failed? start", "true"),
            ("ask (start, (15, 1024))", "None"),
            ("found? answer", "None"),
        ], compatible=0x1C)

    def test_bad_index(self):
        self.walk([
            ("failed? read-one", "true"),
            ("ask (read-one, (17, 1024))", "None"),
            ("found? answer", "None"),
        ], index=change(ROOT, -1))

    def test_unallocated(self):
        self.walk([
            ("failed? read-two", "false"),
            ("failed? mapped-three", "true"),
            ("ask (mapped-three, (20, 1024))", "None"),
            ("found? answer", "None"),
        ], allocation=False)

    def refused(self, last):
        self.walk([
            ("failed? read-two", "false"),
            ("failed? done", "true"),
            ("found? answer", "None"),
            ("slot (answer, (21, 256))", "None"),
        ], last=last)

    def test_late_checksum(self):
        self.refused(change(LATE, -1))

    def test_duplicate(self):
        self.refused(sealed_leaf(record(13, b"bin", 1, 1012)))

    def test_repeated_dot(self):
        self.refused(sealed_leaf(record(2, b".", 2, 1012)))


if __name__ == "__main__":
    unittest.main()
