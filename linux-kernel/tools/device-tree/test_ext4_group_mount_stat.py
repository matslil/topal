"""TK-DEC-712. A terminal scanned mount through the x86-64 stat owner."""

import unittest

from published_directory import VFS_LIBRARY
from test_boot_stat import STAT
from test_descriptor_arguments import ADAPTER
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_group_restart import DESTINATION, SOURCE
from test_ext4_group_root_stat import OWNER, TIMES, GroupRootComparison
from test_ext4_inode import GENERATION
from test_ext4_link import link_inode
from test_immutable_file import FILE
from test_mounted_stat import packed
from test_namespace import TREE
from test_open_flags import FLAGS
from test_open_restart import NAMESPACE


DEVICE = 0x12345678
FIELDS = (DEVICE, 2, 0o40755, 2, *OWNER, 1024, 1024, 2)
LOOKUP = NAMESPACE + """
start-stat is vfs namespace namespace-begin-linked-stat
prepare-stat is vfs namespace namespace-prepare-linked-stat
resolve is vfs namespace namespace-finish-linked-stat
observation is vfs namespace namespace-stat-observation
mount-of is vfs namespace namespace-stat-mount
no-file : Optional (Int, Boolean, Int, Int, Int) is None
local is (ignored, no-file, view)
normal is vfs stat boot-stat-name ()
confirm is vfs immutable-file range-root-stat
"""
TERMINAL = LOOKUP + f"""
path is slash concat usr
named is (home, Some (path append 0), 4096)
below is (home, Some (child-path append 0), 4096)
terminal is resolve (prepare-stat (start-stat (named, normal), local), 3)
child is resolve (prepare-stat (start-stat (below, normal), local), 3)
selected is mount-of (observation terminal)
child-mount is mount-of (observation child)
details is observe ((done, selected), (grant, true))
permission is Some (8, root-id, {DEVICE}, {OWNER[0]}, {OWNER[1]})
attributes is confirm (selected, (details, permission))
"""
DELIVERY = """
codes is vfs descriptor-arguments descriptor-results ()
errors is vfs open-flags boot-open-errors (codes bad-descriptor)
loop-code is vfs descriptor-arguments link-loop-error ()
failure is vfs namespace namespace-linked-stat-error (observation terminal, (errors, codes bad-argument, loop-code))
stage is vfs stat boot-prepare-mounted-stat
offer is vfs stat boot-stat-transfer
finish-stat is vfs stat boot-finish-stat
staged is stage ((failure, attributes), Some 144)
"""


class Ext4GroupMountStat(GroupRootComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        sources = [*modules, ADAPTER, FILE, TREE, FLAGS, STAT]
        super().compare_text(body, libraries + VFS_LIBRARY, sources, answer, check_file=check_file)

    def test_delivery(self):
        expected = packed(FIELDS, TIMES)
        self.assertEqual(len(expected), 144)
        setup = self.bind("child-path", b"/usr/busybox") + self.bind("expected-stat", expected)
        self.mounted([
            ("selected", "Some 8"),
            ("vfs namespace namespace-stat-delegation terminal", "None"),
            ("vfs namespace namespace-stat-delegation child", display(Some((8, b"busybox", True, 3)))),
            ("child-mount", "None"),
            ("confirm (child-mount, (details, permission))", "None"),
            ("confirm (selected, (details, wrong-owner))", "None"),
            ("attributes", display(Some((FIELDS, TIMES)))),
            ("offer staged", display(Some(expected))),
            ("accepted number", "Some 0"),
            ("accepted bytes", display(Some(expected))),
            ("short number", "Some -14"),
            ("short bytes", "None"),
            ("different number", "None"),
            ("different bytes", "None"),
        ], setup + TERMINAL + DELIVERY + f"""
wrong-owner is Some (8, root-id, {DEVICE}, {OWNER[0]}, {OWNER[1] + 1})
accepted is finish-stat (staged, Some expected-stat)
no-copy : Optional List Int is None
short is finish-stat (stage ((failure, attributes), Some 143), no-copy)
altered is (expected-stat select-index (0 .. 143)) append 1
different is finish-stat (staged, Some altered)
""")

    def test_terminal_link(self):
        # Both mount names refer to the same storage. A separate
        # destination scan needs its own grant even for the same inode.
        target = b"/usr"
        version = (*REGION[:4], 141, GENERATION, len(target), 0o777, 1)
        prior = (7, b"shell", True, 3)
        fields = (DEVICE, 2, 0o40755, 2, 0, 0, 1024, 1024, 2)
        times = (0,) * 6
        expected = packed(fields, times)
        setup = self.bind("link-data", link_inode(target, number=141))
        setup += self.bind("original", b"/disk/shell") + self.bind("expected-stat", expected)
        self.search([
            ("request", display(Some(prior))),
            ("reply", display(Some((prior, target, b"")))),
            ("mount-of (observation terminal)", "Some 8"),
            ("handoff terminal", "None"),
            ("observe ((destination, owner), (Some (7, root-id), true))", "None"),
            ("confirm (owner, (details, old))", "None"),
            ("attributes", display(Some((fields, times)))),
            ("accepted number", "Some 0"),
            ("accepted bytes", display(Some(expected))),
        ], setup + LOOKUP + DESTINATION + f"""
named is (home, Some (original append 0), 4096)
pending is resolve (prepare-stat (start-stat (named, normal), local), 3)
handoff is vfs namespace namespace-stat-delegation
request is handoff pending
intent is (7, name, true, 3)
delegated is filesystems ext4 grouped-root-stat (done, (request, Some (intent, root-id)))
link-id is {display(version)}
""" + SOURCE + f"""
decision is filesystems ext4 component-stat-follow (linked, (permission, true))
reply is filesystems ext4 stat-continuation decision
terminal is vfs namespace namespace-resume-stat (pending, reply)
owner is mount-of (observation terminal)
observe is filesystems ext4 grouped-mounted-root-stat
details is observe ((destination, owner), (Some (8, root-id), true))
old is Some (7, root-id, {DEVICE}, 0, 0)
attributes is confirm (owner, (details, Some (8, root-id, {DEVICE}, 0, 0)))
""" + DELIVERY + """
accepted is finish-stat (staged, Some expected-stat)
""", kind=7)


if __name__ == "__main__":
    unittest.main()
