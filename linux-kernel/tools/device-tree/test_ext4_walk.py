"""TK-EXT4-DESCENT-001. Walk a synthetic bin/shell one component at a time."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_descent import CHILD, SEED, directory
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_lookup import LookupComparison, request


VERSION = (*REGION[:4], CHILD, GENERATION, 1024, 0o755, 2)
OPEN = f"""
inspect-target is filesystems ext4 member-target
observe is filesystems ext4 directory-view
traverse is filesystems ext4 member-walk
found is lookup (complete, bin)
child is inspect-target ((found, 17, 256), Some (facts, 17, 10752, 256, child-record))
grant is {display(Some(VERSION))}
pending is traverse (child, grant)
"""
FETCH = """
checked is receive ((pending, 18, 1024), Some (facts, 18, 3072, 1024, bitmap))
listed is receive ((checked, 19, 1024), Some (facts, 19, 27648, 1024, child-data))
file is lookup (listed, shell)
"""
HISTORY = """
tickets is collect (11 iterate ({ n } n + 1) take-while ({ n } n <= 20))
refused? is fn (item : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  item
    None then true
    Some request then false
answers : List Boolean is Empty
refusals is tickets fold answers { results, n } results append (refused? (slot (file, (n, 256))))
"""


class Ext4Walk(LookupComparison):
    def walk(self, cases, extra="", *, data=None, mapping=None, blocks=(27, 30), **changes):
        if mapping is None:
            mapping = leaf((0, 1, 27))
        item = inode(CHILD, size=1024, sectors=2, mapping=mapping, **changes)
        source = self.bind("child-record", item) + OPEN
        if data is not None:
            source += self.bind_block("child-data", data) + FETCH
        # The first selection here is bin. Only its child supplies shell.
        self.listing(cases, source + extra, blocks=blocks)

    def test_path(self):
        rows = [(11, 12, 4, b"."), (2, 24, 0, b".."), (13, 1024, 8, b"shell")]
        self.walk([
            ("ask (pending, (17, 1024))", "None"),
            ("ask (pending, (18, 1024))", plan(18, 3)),
            ("ask (checked, (19, 1024))", plan(19, 27)),
            ("visible checked", "None"),
            ("visible listed", display(Some(rows))),
            ("found? file", "Some true"),
            ("refusals", display([True] * 9 + [False])),
            ("slot (file, (20, 256))", request(13, 20)),
        ], HISTORY, data=directory())

    def test_grant(self):
        stale = (*VERSION[:5], GENERATION + 1, *VERSION[6:])
        self.walk([
            ("observe child", display(Some(VERSION))),
            ("filesystems ext4 member-view child", "None"),
            ("failed? (traverse (child, absent))", "true"),
            ("failed? (traverse (child, old))", "true"),
            ("failed? pending", "false"),
        ], f"""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
old is {display(Some(stale))}
""")

    def test_parent(self):
        # Correct checksum for the selected child, incorrect parent.
        self.walk([
            ("failed? checked", "false"),
            ("failed? listed", "true"),
            ("visible listed", "None"),
            ("found? file", "None"),
        ], data=directory(parent=13))

    def test_loop(self):
        data = sealed_leaf(record(11, b".", 2) + record(2, b"..", 2)
                           + record(11, b"bin", 2) + record(2, b"alt", 2)
                           + record(13, b"shell", 1, 964), SEED)
        self.walk([
            ("found? (lookup (listed, bin))", "None"),
            ("found? (lookup (listed, alt))", "None"),
            ("found? (lookup (listed, other))", "Some false"),
            ("found? file", "Some true"),
        ], data=data)

    def test_overlap(self):
        self.walk([
            ("observe child", display(Some(VERSION))),
            ("failed? pending", "true"),
            ("ask (pending, (18, 1024))", "None"),
        ], mapping=leaf((0, 1, 27), (1, 0x8001, 25)))

    def file_case(self, block, expected):
        # All three maps start at 30. Only the later run changes. Check
        # the same slot and valid inode before asking for one byte.
        item = inode(13, mode=0o100644, size=2048, sectors=4,
                     mapping=leaf((0, 1, 30), (1, 1, block)))
        version = (*REGION[:4], 13, GENERATION, 2048, 0o644, 2)
        self.walk([
            ("filesystems ext4 member-view object", display(Some(version))),
            ("filesystems ext4 directory-view object", "None"),
            ("filesystems ext4 file-failed? reading", display(expected)),
            ("filesystems ext4 file-request (reading, (21, 1024))",
             "None" if expected else plan(21, 3)),
        ], self.bind("record", item) + """
object is inspect-target ((file, 20, 256), Some (facts, 20, 11264, 256, record))
reading is filesystems ext4 file-read (object, (0, 1))
""", data=directory(), blocks=(26, 27, 30))

    def test_ancestor(self):
        self.file_case(25, True)

    def test_containing(self):
        self.file_case(27, True)

    def test_adjacent(self):
        self.file_case(26, False)


if __name__ == "__main__":
    unittest.main()
