"""TK-DEC-718. Exact lookup with leaves before and after interior blocks."""

import unittest

from test_ext4_blocks import USED, marked
from test_ext4_directory import change, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_indirect_directory import interior, root
from test_ext4_inode import inode
from test_ext4_iteration import plan
from test_ext4_lookup import MEMBERS, LookupComparison, request
from test_ext4_search import SEARCH


TOP = root((4, 2), (8,))
EARLY = sealed_leaf(record(11, b"bin", 2, 1012))
UPPER = interior((3,), ())
MIDDLE = sealed_leaf(record(13, b"shell", 1, 1012))
LOWER = interior((1, 5), (7,))
FINAL = sealed_leaf(record(13, b"alias", 1, 1012))


class Ext4IndirectSearch(LookupComparison):
    show_stages = True

    def walk(self, cases, *, name=b"bin", lower=LOWER, last=FINAL, free=None):
        # The second interior node in root order is read first.
        # The first leaf is already private when its node arrives.
        pages = (TOP, EARLY, UPPER, MIDDLE, lower, last)
        physical = (25, 29, 30, 31, 32, 33)
        directory = inode(size=6144, sectors=12, flags=0x81000,
                          mapping=leaf((0, 1, 25), (1, 5, 29)))
        setup = self.bind("wanted", name) + SEARCH
        previous = "start"
        for i, (page, block) in enumerate(zip(pages, physical, strict=True)):
            ticket = 15 + i * 2
            setup += self.bind_block(f"page{i}", page)
            setup += f"""
map{i} is receive (({previous}, {ticket}, 1024), Some (facts, {ticket}, 3072, 1024, bitmap))
read{i} is receive ((map{i}, {ticket + 1}, 1024), Some (facts, {ticket + 1}, {block * 1024}, 1024, page{i}))
"""
            previous = f"read{i}"
        used = USED.union(physical) - {free}
        self.root_entry(cases, bits=MEMBERS, prefix=marked(used), root=directory,
                        extra=setup + "answer is match-name read5\n")

    def test_early(self):
        self.walk([
            ("failed? (list-root entry)", "true"),
            ("ask (map0, (16, 1024))", plan(16, 25)),
            ("found? (match-name read1)", "None"),
            ("ask (map2, (20, 1024))", plan(20, 30)),
            ("ask (map4, (24, 1024))", plan(24, 32)),
            ("found? (match-name read4)", "None"),
            ("ask (read4, (20, 1024))", "None"),
            ("ask (map5, (26, 1024))", plan(26, 33)),
            ("visible read5", "None"),
            ("found? (lookup (read5, wanted))", "None"),
            ("found? answer", "Some true"),
            ("slot (answer, (26, 256))", "None"),
            ("slot (answer, (27, 256))", request(11, 27)),
        ])

    def test_last(self):
        self.walk([
            ("found? (match-name read4)", "None"),
            ("slot (answer, (27, 256))", request(13, 27)),
        ], name=b"alias")

    def test_missing(self):
        self.walk([
            ("found? (match-name read4)", "None"),
            ("found? answer", "Some false"),
            ("slot (answer, (27, 256))", "None"),
        ], name=b"Bin")

    def test_unreferenced(self):
        # All six blocks are readable and checksummed. Leaf 5 is unclaimed.
        self.walk([
            ("ask (map5, (26, 1024))", plan(26, 33)),
            ("failed? read5", "true"),
            ("found? answer", "None"),
        ], lower=interior((1,), ()))

    def refused_node(self, lower):
        self.walk([
            ("failed? read3", "false"),
            ("ask (map4, (24, 1024))", plan(24, 32)),
            ("failed? read4", "true"),
            ("ask (read4, (25, 1024))", "None"),
            ("found? answer", "None"),
        ], lower=lower)

    def test_cross_node_alias(self):
        self.refused_node(interior((1, 3), (7,)))

    def test_range(self):
        self.refused_node(interior((1, 5), (8,)))

    def test_wrong_role(self):
        self.refused_node(FINAL)

    def test_bad_node(self):
        self.refused_node(change(LOWER, -1))

    def test_free_node(self):
        self.walk([
            ("ask (read3, (23, 1024))", plan(23, 3)),
            ("failed? map4", "true"),
            ("ask (map4, (24, 1024))", "None"),
            ("found? answer", "None"),
        ], free=32)

    def test_duplicate(self):
        self.walk([
            ("failed? read4", "false"),
            ("failed? read5", "true"),
            ("found? answer", "None"),
        ], last=sealed_leaf(record(13, b"bin", 1, 1012)))


if __name__ == "__main__":
    unittest.main()
