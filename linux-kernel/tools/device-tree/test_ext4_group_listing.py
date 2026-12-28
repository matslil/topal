"""TK-EXT4-LISTING-STAT-001. Open a scanned root and a directory in group 2."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_group_child import FOLDER, ROOT_SEARCH, GroupChildComparison
from test_ext4_group_path import ROOT
from test_ext4_inode import inode
from test_ext4_iteration import plan
from test_ext4_lookup import LookupComparison
from test_ext4_open_directory import SELECT, directory_attributes


MOUNT_ROWS = [(2, 12, 4, b"."), (2, 24, 4, b".."), (141, 1024, 4, b"bin")]
CHILD_ROWS = [(141, 12, 4, b"."), (2, 24, 4, b".."), (75, 1024, 8, b"sh")]
REQUESTS = SELECT + f"""
list-mount is filesystems ext4 grouped-root-listing
list-child is filesystems ext4 open-child-listing
visible is filesystems ext4 root-walk-rows
root-id is {display(ROOT)}
mount-key : Optional List Int is None
mount is (7, mount-key, 9, false, false, true, 3)
q is (7, Some bin, 9, false, false, true, 3)
permitted is Some (mount, root-id)
reading is list-mount (done, (Some mount, permitted))
"""
ROOT_LIST = """
query is filesystems ext4 root-walk-read
advance is filesystems ext4 root-walk-return
failed? is filesystems ext4 root-walk-failed?
"""
CHILD_LIST = """
checked is advance ((opened, 21, 1024), Some (facts, 21, 44032, 1024, last-bitmap))
complete is advance ((checked, 22, 1024), Some (facts, 22, 153600, 1024, child-page))
picked is choose (complete, (Some q, Some 9))
"""


class Ext4GroupListing(GroupChildComparison, LookupComparison):
    def test_root(self):
        self.tree([
            ("query (reading, (16, 1024))", "None"),
            ("query (reading, (17, 1024))", plan(17, 25)),
            ("query (checked, (18, 1024))", plan(18, 100)),
            ("listing (choose (checked, (Some mount, Some 9)))", "None"),
            ("visible complete", "None"),
            ("listing (choose (complete, (Some q, Some 9)))", "None"),
            ("listing (choose (complete, (Some mount, Some 8)))", "None"),
            ("listing picked", display(Some(MOUNT_ROWS))),
            ("stat (picked, true)", directory_attributes(MOUNT_ROWS, ROOT)),
            ("stat (picked, false)", "None"),
        ], ROOT_LIST + REQUESTS + """
checked is advance ((reading, 17, 1024), Some (facts, 17, 25600, 1024, middle-bitmap))
complete is advance ((checked, 18, 1024), Some (facts, 18, 102400, 1024, root-page))
picked is choose (complete, (Some mount, Some 9))
""", compatible=0x1C)

    def test_child(self):
        # The child has the same length, mode, generation and link count
        # as the root. Give only the child these owner and timestamp bytes.
        data = inode(141, size=1024, sectors=2, mapping=leaf((0, 1, 150)),
                     uid=65542, gid=131081, times=((11, 48), (13, 56), (15, 64)))
        observed = ((7, FOLDER), (65542, 131081, 1024, 2), (11, 12, 13, 14, 15, 16))
        self.tree([
            ("query (opened, (20, 1024))", "None"),
            ("query (opened, (21, 1024))", plan(21, 43)),
            ("query (checked, (22, 1024))", plan(22, 150)),
            ("visible complete", "None"),
            ("listing (choose (complete, (Some mount, Some 9)))", "None"),
            ("listing picked", display(Some(CHILD_ROWS))),
            ("stat (picked, true)", display(Some((9, CHILD_ROWS, observed)))),
            ("stat (picked, false)", "None"),
        ], ROOT_SEARCH + REQUESTS + self.bind("named", data) + """
alternate is inspect-target ((selected, 20, 256), Some (facts, 20, 49152, 256, named))
opened is list-child (alternate, (Some q, Some (q, folder-id)))
""" + CHILD_LIST, compatible=0x1C)

    def test_grants(self):
        old = (*ROOT[:5], ROOT[5] + 1, *ROOT[6:])
        self.tree([
            ("failed? (list-mount (next, (Some mount, permitted)))", "true"),
            ("failed? (list-mount (done, (Some mount, absent)))", "true"),
            ("failed? (list-mount (done, (Some mount, stale)))", "true"),
            ("failed? (list-mount (done, (Some changed, permitted)))", "true"),
            ("failed? (list-mount (done, (Some q, Some (q, root-id))))", "true"),
            ("failed? (list-mount (done, (Some blank, Some (blank, root-id))))", "true"),
            ("query (reading, (17, 1024))", plan(17, 25)),
        ], ROOT_LIST + REQUESTS + f"""
stale is Some (mount, {display(old)})
absent : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
changed is (7, mount-key, 9, false, false, true, 2)
empty : List Int is Empty
blank is (7, Some empty, 9, false, false, true, 3)
""", compatible=0x1C)

    def test_child_grants(self):
        self.tree([
            ("failed? (list-child (folder, (Some q, Some (q, root-id))))", "true"),
            ("failed? (list-child (folder, (Some q, Some (other, folder-id))))", "true"),
            ("failed? (list-child (folder, (Some q, Some (changed, folder-id))))", "true"),
            ("failed? (list-child (folder, (Some more, Some (more, folder-id))))", "true"),
            ("query (opened, (21, 1024))", plan(21, 43)),
        ], ROOT_SEARCH + REQUESTS + """
other is (7, Some (bin append 47), 9, false, false, true, 3)
changed is (7, Some bin, 9, false, true, true, 3)
more is (7, Some (bin append 120), 9, false, false, true, 3)
opened is list-child (folder, (Some q, Some (q, folder-id)))
""", compatible=0x1C)

    def test_hash_order(self):
        # The default volume supports a name search but needs hash cookies.
        self.tree([
            ("folder-view folder", display(Some(FOLDER))),
            ("failed? reading", "true"),
            ("failed? (list-child (folder, (Some q, Some (q, folder-id))))", "true"),
        ], ROOT_SEARCH + REQUESTS)


if __name__ == "__main__":
    unittest.main()
