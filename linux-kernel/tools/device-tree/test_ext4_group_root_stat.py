"""TK-DEC-711. Observe a scanned mount without opening the directory."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_group_path import ROOT
from test_ext4_groups import GroupVolume
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_lookup import LookupComparison


OWNER = (0x12345, 0x23456)
TIMES = (-1, 999999999, 13, 4, 5, 6)
ATTRIBUTES = (OWNER[0], OWNER[1], 1024, 2)
SCAN = f"""
mount is load-root ((observed, 24, 256), Some (facts, 24, 8448, 256, directory))
initial is begin (mount, (25, 27, 32))
partial is finish (initial, Some (facts, 25, 2080, 32, one))
done is finish (partial, Some (facts, 26, 2112, 32, two))
observe is filesystems ext4 grouped-mounted-root-stat
root-id is {display(ROOT)}
grant is Some (8, root-id)
answer is observe ((done, Some 8), (grant, true))
"""


class GroupRootComparison(GroupVolume, LookupComparison):
    def mounted(self, cases, extra="", *, compatible=0x3C, **changes):
        # The mount observation has its own checked inode and descriptor
        # scan. No bitmap or page for the directory contents is supplied.
        fields = dict(size=1024, sectors=2, mapping=leaf((0, 1, 100)), uid=OWNER[0], gid=OWNER[1],
                      times=((-1, 3999999996), (13, 16), (5, 24)))
        data = inode(**(fields | changes))
        first = descriptor(1, bitmap=25, allocation=26, start=27, width=32)
        second = descriptor(2, bitmap=43, allocation=44, start=45, width=32)
        source = self.bind("directory", data) + self.bind("one", first) + self.bind("two", second)
        self.volume(cases, source + SCAN + extra, physical=100, changes={92: compatible})


class Ext4GroupRootStat(GroupRootComparison):
    def test_mount(self):
        self.mounted([
            ("ready? done", "true"),
            ("filesystems ext4 root-walk-failed? (filesystems ext4 grouped-root-walk done)", "true"),
            ("answer", display(Some(((8, ROOT), ATTRIBUTES, TIMES)))),
            ("filesystems ext4 mounted-root-stat ((mount, Some 8), (grant, true))",
             display(Some(((8, ROOT), ATTRIBUTES, TIMES)))),
            ("observe ((initial, Some 8), (grant, true))", "None"),
            ("observe ((partial, Some 8), (grant, true))", "None"),
            ("observe ((broken, Some 8), (grant, true))", "None"),
        ], """
broken is finish (partial, Some (facts, 25, 2112, 32, two))
""")

    def test_grants(self):
        old = (*ROOT[:5], GENERATION + 1, *ROOT[6:])
        other = (ROOT[0], ROOT[1] + 1, *ROOT[2:])
        self.mounted([
            ("observe ((done, missing), (grant, true))", "None"),
            ("observe ((done, Some 7), (grant, true))", "None"),
            ("observe ((done, Some 0), (Some (0, root-id), true))", "None"),
            ("observe ((done, Some 8), (absent, true))", "None"),
            ("observe ((done, Some 8), (grant, false))", "None"),
            ("observe ((done, Some 8), (Some (8, prior), true))", "None"),
            ("observe ((done, Some 8), (Some (8, other), true))", "None"),
            ("answer", display(Some(((8, ROOT), ATTRIBUTES, TIMES)))),
        ], f"""
missing : Optional Int is None
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
prior is {display(old)}
other is {display(other)}
""")

    def rejected(self, **changes):
        self.mounted([
            ("ready? done", "true"),
            ("filesystems ext4 grouped-root-view done", display(Some(ROOT))),
            ("answer", "None"),
        ], **changes)

    def test_flags(self):
        self.rejected(flags=0x81000)

    def test_times(self):
        self.rejected(times=((1, 4000000000), (0, 0), (0, 0)))

    def test_owner(self):
        self.rejected(uid=0xFFFFFFFF)


if __name__ == "__main__":
    unittest.main()
