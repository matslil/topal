"""TK-EXT4-DESCENT-001. Invented directory identities and block runs."""

import unittest

from test_device_tree import Some, display
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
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


if __name__ == "__main__":
    unittest.main()
