"""TK-DEC-716. Observe a checked indexed directory without requesting any pages."""

import unittest

from test_device_tree import Some, display
from test_ext4_component_continue import FOLDER
from test_ext4_component_load import RECORD
from test_ext4_extents import leaf
from test_ext4_group_path import ROOT
from test_ext4_group_root_stat import OWNER, TIMES, GroupRootComparison
from test_ext4_inode import inode
from test_ext4_path_stat import OBSERVE, StatComparison


def resized(view, length):
    return (*view[:6], length, *view[7:])


class Ext4IndexStat(GroupRootComparison):
    def compare_root(self, *, compatible=0x3C, size=2048, flags=0x81000, accepted=True):
        view = resized(ROOT, size)
        expected = display(Some(((8, view), (*OWNER, 1024, 4), TIMES))) if accepted else "None"
        self.mounted([
            ("ready? done", "true"),
            ("filesystems ext4 grouped-root-view done", display(Some(view))),
            ("answer", "None"),
            ("observe ((done, Some 8), (current-grant, true))", expected),
            ("local ((mount, Some 8), (current-grant, true))", expected),
            ("observe ((partial, Some 8), (current-grant, true))", "None"),
            ("observe ((done, Some 8), (current-grant, false))", "None"),
            ("local ((mount, Some 7), (current-grant, true))", "None"),
            ("filesystems ext4 root-walk-failed? (filesystems ext4 grouped-root-walk done)", "true"),
        ], f"""
current-grant is Some (8, {display(view)})
local is filesystems ext4 mounted-root-stat
""", compatible=compatible, flags=flags, size=size, sectors=4, mapping=leaf((0, 2, 100)))

    def test_root(self):
        self.compare_root()

    def test_feature(self):
        self.compare_root(compatible=0x1C, accepted=False)

    def test_partial_block(self):
        self.compare_root(size=2049, accepted=False)

    def test_extra_flag(self):
        self.compare_root(flags=0x81800, accepted=False)


class Ext4IndexMemberStat(StatComparison):
    def test_directory(self):
        # The grant stops at the inode. No leaf or index data is available.
        path = b"bin///"
        selected = resized(FOLDER, 2048)
        directory = inode(11, size=2048, sectors=4, flags=0x81000, mapping=leaf((0, 2, 27)))
        expected = ((7, path, False, 3), 4, selected, (0, 0, 1024, 4), (0,) * 6)
        self.compare_path([
            ("phase done", "ComponentReady"),
            ("query done", "None"),
            ("stat-fields received", display(Some(expected))),
            ("stat-fields (inspect-stat ((done, Some q), (Some folder-id, true)))", "None"),
            ("stat-fields (inspect-stat ((done, Some q), (Some current-id, false)))", "None"),
            ("stat-fields (inspect-stat ((done, Some other), (Some current-id, true)))", "None"),
        ], self.bind("directory", directory) + RECORD + OBSERVE + f"""
current-id is {display(selected)}
received is inspect-stat ((done, Some q), (Some current-id, true))
""", path=path, stop=18)


if __name__ == "__main__":
    unittest.main()
