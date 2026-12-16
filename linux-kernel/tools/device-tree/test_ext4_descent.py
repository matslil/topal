"""TK-EXT4-DESCENT-001. Invented directory identities and block runs."""

import unittest

from test_device_tree import Some, display
from test_ext4 import EXTENTS, FILESYSTEMS
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode_seed


CHILD = 11
SEED = inode_seed(CHILD, GENERATION)
STARTS = [(11, 0, 2, b"."), (2, 12, 0, b".."), (13, 24, 1, b"shell")]
CONTEXT = f"""
context is (1024, 66, 524288, {SEED})
extend is filesystems ext4-directory append-directory
origin is filesystems ext4-directory append-linear
empty : List (Int, Int, Int, List Int) is Empty
"""


def directory(current=CHILD, parent=2, *, seed=SEED, kind=2, name=b"shell"):
    return sealed_leaf(record(current, b".", kind) + record(parent, b"..", 0)
                       + record(13, name, 1, 988), seed)


class Ext4Descent(DirectoryComparison):
    show_stages = True

    def test_anchors(self):
        setup = CONTEXT + self.bind_block("item", directory())
        self.compare_directory([
            ("extend ((context, 64, 0, item), ((11, 2), empty))", display(Some(STARTS))),
            ("extend ((context, 64, 0, item), ((12, 2), empty))", "None"),
            ("extend ((context, 64, 0, item), ((11, 3), empty))", "None"),
            ("origin ((context, 64, 0, item), empty)", "None"),
        ], setup)

    def test_positions(self):
        misplaced = sealed_leaf(record(0, b"", 0, 12) + record(11, b".", 2)
                                + record(2, b"..", 2, 988), SEED)
        samples = [misplaced, directory(kind=1), directory(name=b"..")]
        setup = CONTEXT + "".join(self.bind_block(f"item{i}", data)
                                  for i, data in enumerate(samples))
        self.compare_directory([
            (f"extend ((context, 64, 0, item{i}), ((11, 2), empty))", "None")
            for i in range(len(samples))
        ], setup)

    def test_continuation(self):
        tail = sealed_leaf(record(14, b"more", 1, 1012), SEED)
        setup = CONTEXT + self.bind_block("item", tail) + self.bind_rows("previous", STARTS)
        self.compare_directory([
            ("extend ((context, 64, 1, item), ((11, 2), previous))",
             display(Some(STARTS + [(14, 1024, 1, b"more")]))),
            ("extend ((context, 64, 1, item), ((11, 3), previous))", "None"),
            ("extend ((context, 64, 1, item), ((2, 2), previous))", "None"),
        ], setup)

    def compare_ranges(self, cases, operation):
        setup = """
reserve is filesystems ext4-extents directory-ranges
member is filesystems ext4-extents member-runs
empty : List (Int, Int) is Empty
prior is empty append (25, 27) append (33, 34)
"""
        setup += self.bind("parent", leaf((0, 1, 28), (1, 0x8002, 30)))
        calls, expected = [], []
        for i, (data, result) in enumerate(cases):
            setup += self.bind(f"item{i}", data)
            calls.append(operation.format(source=f"item{i}"))
            expected.append("None" if result is None else display(Some(result)))
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_ranges(self):
        self.compare_ranges([
            (leaf((0, 1, 27), (1, 0x8002, 31)), [(25, 27), (33, 34), (27, 28), (31, 33)]),
            (leaf((0, 1, 27), (1, 0x8002, 32)), None),
            (leaf((0, 1, 27), (1, 2, 24)), None),
            (leaf((0, 1, 27), (1, 2, 57)), None),
            (leaf((1, 1, 27)), None),
            (leaf((0, 0x8001, 27)), None),
            (leaf((0, 1, 27), depth=1), None),
        ], "reserve ((3, 58), ({source}, prior))")

    def test_members(self):
        self.compare_ranges([
            (leaf((0, 1, 27), (2, 1, 32)), [(0, 27, 28), (2, 32, 33)]),
            (leaf((0, 1, 27), (2, 1, 26)), None),
            (leaf((0, 1, 27), (2, 2, 32)), None),
            (leaf((0, 1, 28)), None),
            (leaf((0, 1, 31)), None),
            (leaf((0, 0x8001, 26)), []),
        ], "member ((3, 58), ({source}, parent, prior))")


if __name__ == "__main__":
    unittest.main()
