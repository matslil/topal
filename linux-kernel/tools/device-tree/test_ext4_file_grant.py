"""TK-EXT4-FILE-RENEW-001. Later provider windows on invented file maps."""

import unittest

from test_device_tree import display
from test_ext4_extents import leaf
from test_ext4_file import plan
from test_ext4_file_load import LOAD, version
from test_ext4_inode import GENERATION, inode
from test_ext4_lookup import LookupComparison
from test_ext4_tree import TREE


OPEN = """
intent is (7, Some shell, 1, false, false, true, 0)
picked is filesystems ext4 member-open (member, (Some intent, Some (intent, version)))
prepare is filesystems ext4 open-member-map
budget is filesystems ext4 mapped-file-budget
read-map is filesystems ext4 mapped-file-load
region is Some facts
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
"""


class Ext4FileGrant(LookupComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries, [*modules, TREE], answer, check_file=check_file)

    def mapped(self, cases, extra="", *, size=5, mapping=None, grant=(18, 19, 1024)):
        if mapping is None:
            mapping = leaf((0, 1, 30))
        record = inode(13, mode=0o100644, size=size, mapping=mapping)
        control = ("filesystems ext4-tree tree-request empty-tree", "None")
        self.selected([control, *cases], self.bind("object", record) + LOAD + f"""
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
version is {display(version(size))}
""" + OPEN + f"""
grant is {display(grant)}
retained is prepare (picked, grant)
more is Some (1, version, 2, 3)
""" + extra, blocks=(30, 31))

    def test_budget(self):
        self.mapped([
            ("budget (retained, (region, more))", "Some (1, 18, 19, 1024, 2)"),
            ("budget (retained, (region, Some (1, version, 0, 1)))", "Some (1, 18, 19, 1024, 2)"),
            ("budget (retained, (region, Some (1, version, 5, 0)))", "None"),
            ("budget (retained, (region, Some (1, version, 2, 4)))", "None"),
            ("budget (retained, (region, Some (1, version, -1, 1)))", "None"),
            ("budget (retained, (region, absent))", "None"),
            ("budget (small, (region, more))", "None"),
            ("budget (invalid, (region, more))", "None"),
            ("query (read-map (retained, more))", plan(18, 3)),
        ], """
small is prepare (picked, (18, 19, 1023))
invalid is prepare (picked, (18, 17, 1024))
""")

    def test_source(self):
        stale = (*version(5)[:5], GENERATION + 1, *version(5)[6:])
        self.mapped([
            ("budget (retained, (region, Some (2, version, 2, 3)))", "None"),
            ("budget (retained, (region, Some (1, stale, 2, 3)))", "None"),
            ("budget (retained, (missing-region, more))", "None"),
            ("budget (retained, (Some (7, 4, 1048576, 2097152, 512, 512), more))", "None"),
            ("budget (retained, (Some (7, 3, 1048576, 2097152, 512, 1024), more))", "None"),
            ("budget (retained, (Some (7, 3, 1048576, 2097152, 4096, 4096), more))", "None"),
        ], f"""
stale is {display(stale)}
missing-region : Optional (Int, Int, Int, Int, Int, Int) is None
""")

    def test_sparse(self):
        self.mapped([
            ("budget (retained, (region, Some (1, version, 1023, 2)))", "Some (1, 18, 18, 1024, 4)"),
            ("budget (retained, (region, Some (1, version, 1024, 1025)))", "Some (1, 18, 18, 1024, 2)"),
            ("budget (retained, (region, Some (1, version, 2048, 1024)))", "Some (1, 18, 18, 1024, 0)"),
            ("budget (small, (region, Some (1, version, 3072, 1)))", "Some (1, 18, 18, 0, 0)"),
        ], "small is prepare (picked, (18, 18, 0))\n", size=3073,
                    mapping=leaf((0, 2, 30), (2, 0x8001, 32)), grant=(18, 18, 1024))


if __name__ == "__main__":
    unittest.main()
