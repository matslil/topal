"""TK-DEC-505. Continue an open on immutable, invented directory records."""

import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import CHILD, directory
from test_ext4_extents import leaf
from test_ext4_follow import PAIR, checked_page, page
from test_ext4_inode import GENERATION, inode
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison, request
from test_ext4_open import INSTALL, MOUNT, OPEN, VERSION
from test_ext4_path import CHILD_VIEW, ROOT_VIEW
from test_namespace import TREE
from test_open_flags import FLAGS, NOFOLLOW


READ = OPEN + PAIR + """
ask is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
result is filesystems ext4 search-result
inspect-target is filesystems ext4 member-target
slot is filesystems ext4 member-read
"""


class Ext4PathLink(LookupComparison):
    show_stages = True

    def redirected(self, text, suffix, follow):
        version = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        expected = (7, Some(b"bin//sh"), 9, False, False, follow, 0)
        setup = (self.bind_block("first", ONE) + self.bind("link-data", link_inode(text))
                 + self.bind("path", suffix) + READ)
        self.root_entry([
            ("filesystems ext4 open-redirect picked", display(Some(expected))),
            ("backing picked", "None"),
            ("slot (result answered, (20, 256))", request(11, 20)),
        ], bits=MEMBERS, extra=setup + f"""
original is (7, Some path, 9, false, false, {display(follow)}, 1)
granted is Some (original, {display(ROOT_VIEW)})
pending is filesystems ext4 open-root (entry, (Some original, granted))
""" + page("complete", "pending", 15, 25600, "first") + f"""
target is inspect-target ((result complete, 17, 256), Some (facts, 17, 11264, 256, link-data))
picked is select-member (target, (Some original, Some (original, {display(version)})))
continued is filesystems ext4 open-search picked
""" + checked_page("answered", "continued", 18, 25600, "first"))

    def test_intermediate(self):
        self.redirected(b"bin", b"shell//sh", False)

    def test_multiple(self):
        self.redirected(b"bin//sh", b"shell", True)

    def test_slash(self):
        version = (*REGION[:4], 13, GENERATION, 3, 0o777, 1)
        self.selected([
            ("filesystems ext4 open-redirect picked",
             display(Some((7, Some(b"bin/"), 9, False, False, False, 0)))),
            ("failed lookup-error", "Some -40"),
        ], self.bind("link-data", link_inode(b"bin")) + OPEN + f"""
inspect-target is filesystems ext4 member-target
target is inspect-target ((selected, 17, 256), Some (facts, 17, 11264, 256, link-data))
q is (7, Some (shell append 47), 9, false, false, false, 1)
spent is (7, Some (shell append 47), 9, false, false, false, 0)
version is {display(version)}
picked is select-member (target, (Some q, Some (q, version)))
stopped is select-member (target, (Some spent, Some (spent, version)))
failed is outcome (stopped, (-40, -20))
""")

    def test_file_prefix(self):
        item = inode(13, mode=0o100644, size=5, mapping=leaf((0, 1, 30)))
        self.selected([
            ("backing picked", "None"),
            ("with-slash lookup-error", "Some -20"),
            ("with-tail lookup-error", "Some -20"),
        ], self.bind("item-data", item) + self.bind("path", b"shell/../bin") + OPEN + f"""
inspect-target is filesystems ext4 member-target
target is inspect-target ((selected, 17, 256), Some (facts, 17, 11264, 256, item-data))
q is (7, Some (shell append 47), 9, false, false, false, 0)
longer is (7, Some path, 9, false, false, true, 40)
version is {display(VERSION)}
picked is select-member (target, (Some q, Some (q, version)))
blocked is select-member (target, (Some longer, Some (longer, version)))
with-slash is outcome (picked, (-40, -20))
with-tail is outcome (blocked, (-40, -20))
""", blocks=(30,))


class Ext4PathSlot(LookupComparison):
    show_stages = True

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *MODULES, TREE, FLAGS],
                             answer, check_file=check_file)

    def test_open(self):
        # Only the delegated suffix supplies the names for the two searches.
        child = inode(CHILD, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        item = inode(13, mode=0o100644, size=5, mapping=leaf((0, 1, 30)))
        setup = (self.bind_block("first", ONE) + self.bind_block("second", directory())
                 + self.bind("folder-data", child) + self.bind("file-data", item)
                 + self.bind("mount", b"disk") + self.bind("path", b"/disk/bin//shell")
                 + self.bind("expected", b"bin//shell") + READ)
        self.root_entry([
            ("delegated", display(Some((7, Some(b"bin//shell"), 1, False, False, False, 0)))),
            ("filesystems ext4 target-path target", display(Some(b"bin/shell"))),
            ("number installed", "Some 0"),
            ("reference", "Some (1, 1)"),
        ], bits=MEMBERS, prefix=marked(USED | {27, 30}), extra=setup + f"""
word is {NOFOLLOW}
budget is 0
""" + MOUNT + f"""
request is (7, Some expected, 1, false, false, false, 0)
pending is filesystems ext4 open-root (entry, (delegated, Some (request, {display(ROOT_VIEW)})))
""" + page("complete", "pending", 15, 25600, "first") + f"""
folder is inspect-target ((result complete, 17, 256), Some (facts, 17, 10752, 256, folder-data))
continued is filesystems ext4 open-child (folder, (delegated, Some (request, {display(CHILD_VIEW)})))
""" + page("answered", "continued", 18, 27648, "second") + f"""
target is inspect-target ((result answered, 20, 256), Some (facts, 20, 11264, 256, file-data))
picked is select-member (target, (delegated, Some (request, {display(VERSION)})))
""" + INSTALL)


if __name__ == "__main__":
    unittest.main()
