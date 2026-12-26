"""TK-EXT4-FILE-RENEW-001. Later provider windows on invented file maps."""

import unittest

from test_device_tree import Some, display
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

PLAN = """
schedule is filesystems ext4 mapped-file-plan
reservation is filesystems ext4 file-plan-reservation
start-read is filesystems ext4 file-plan-load
reserve is drivers block-tickets reserve-on-device
no-receipt : Optional (Int, Int, Int, Int, Int) is None
owner is (retained, region)
pending is schedule (owner, (more, 21, 28))
wanted is reservation pending
assigned is reserve ((7, 3, 21, 28), wanted)
"""


class Ext4FileGrant(LookupComparison):
    with_tickets = False

    def compare_headers(self, cases, setup="", *, fields=None):
        super().compare_headers(cases, setup, fields=fields, tickets=self.with_tickets)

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

    def test_reservation(self):
        self.with_tickets = True
        self.mapped([
            ("wanted", "Some (7, 3, 21, 23, 28)"),
            ("assigned remaining", "(7, 3, 23, 28)"),
            ("query reading", plan(21, 3)),
            ("query checked", plan(22, 30)),
            ("piece ready", display(Some((version(5), 2, b"cde")))),
            ("budget (again, (region, more))", "Some (1, 23, 23, 1024, 2)"),
            ("reservation (schedule ((again, region), (more, 22, 28)))", "None"),
            ("reservation (schedule ((again, region), (more, 23, 28)))", "Some (7, 3, 23, 25, 28)"),
        ], PLAN + self.bind_block("payload", b"abcdeTAIL" + bytes(1015)) + """
reading is start-read (pending, (region, assigned receipt))
checked is resume (reading, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
ready is resume (checked, (waiting is false, delivered is Some (facts, 22, 30720, 1024, payload)))
collected is filesystems ext4 file-load-collect (ready, (Some (1, 2, 3), piece ready, no-window))
again is filesystems ext4 file-collection-map collected
""")

    def test_refusal(self):
        self.with_tickets = True
        self.mapped([
            ("reservation (schedule (owner, (more, 18, 28)))", "None"),
            ("reservation (schedule (owner, (more, 21, 22)))", "None"),
            ("reservation (schedule (owner, (absent, 21, 28)))", "None"),
            ("reservation (schedule (owner, (Some (2, version, 2, 3), 21, 28)))", "None"),
            ("rejected remaining", "(7, 3, 22, 28)"),
            ("phase (start-read (pending, (region, rejected receipt)))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (stale, assigned receipt)))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (region, Some (8, 3, 21, 23, 28))))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (region, Some (7, 4, 21, 23, 28))))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (region, Some (7, 3, 20, 23, 28))))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (region, Some (7, 3, 21, 24, 28))))", "FileLoadUnavailable"),
            ("phase (start-read (pending, (region, Some (7, 3, 21, 23, 29))))", "FileLoadUnavailable"),
            ("reservation history", "None"),
            ("phase (start-read (history, (region, no-receipt)))", "FileLoadUnavailable"),
            ("reservation enough", "None"),
            ("phase (start-read (enough, (region, assigned receipt)))", "FileLoadUnavailable"),
            ("query (start-read (enough, (region, no-receipt)))", plan(18, 3)),
        ], PLAN + """
rejected is reserve ((7, 3, 22, 28), wanted)
stale is Some (7, 4, 1048576, 2097152, 512, 512)
prior is prepare (picked, (10, 10, 1024))
history is schedule ((prior, region), (more, 10, 30))
available is prepare (picked, (18, 20, 1024))
enough is schedule ((available, region), (more, 21, 28))
""")

    def test_sparse(self):
        self.mapped([
            ("budget (retained, (region, Some (1, version, 1023, 2)))", "Some (1, 18, 18, 1024, 4)"),
            ("budget (retained, (region, Some (1, version, 1024, 1025)))", "Some (1, 18, 18, 1024, 2)"),
            ("budget (retained, (region, Some (1, version, 2048, 1024)))", "Some (1, 18, 18, 1024, 0)"),
            ("budget (small, (region, Some (1, version, 3072, 1)))", "Some (1, 18, 18, 0, 0)"),
            ("filesystems ext4 file-plan-reservation hole", "None"),
            ("query reading", "None"),
            ("piece reading", display(Some((version(3073), 3072, bytes(1))))),
        ], """
small is prepare (picked, (18, 18, 0))
no-receipt : Optional (Int, Int, Int, Int, Int) is None
hole is filesystems ext4 mapped-file-plan ((small, region), (Some (1, version, 3072, 1), 18, 18))
reading is filesystems ext4 file-plan-load (hole, (region, no-receipt))
""", size=3073, mapping=leaf((0, 2, 30), (2, 0x8001, 32)), grant=(18, 18, 1024))


if __name__ == "__main__":
    unittest.main()
