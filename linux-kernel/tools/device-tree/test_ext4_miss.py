"""TK-EXT4-MISS-001. Tie negative lookup evidence to one invented open."""

import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import directory
from test_ext4_extents import leaf
from test_ext4_follow import PAIR, checked_page, page
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import HEAD, TAIL
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison
from test_ext4_open import MOUNT
from test_ext4_path import BEGIN, ROOT_VIEW, DirectoryPath
from test_namespace import TREE
from test_open_flags import FLAGS


MISS = """
miss is filesystems ext4 missed-open
"""
START = """
pending is start (entry, (Some q, grant))
"""


def expected(path):
    return display(Some((7, Some(path), 9, False, False, False, 0)))


class Ext4Miss(DirectoryPath):
    def test_complete(self):
        # A first block without this name establishes nothing. Reject
        # a failed second receipt even if the first leaf was complete.
        path = b"absent/../shell"
        item = inode(mapping=leaf((0, 1, 25), (1, 1, 29)), size=2048, sectors=4)
        view = (*REGION[:4], 2, GENERATION, 2048, 0o755, 2)
        setup = (self.bind("path", path) + self.bind_block("first", HEAD)
                 + self.bind_block("second", TAIL) + BEGIN + PAIR + MISS
                 + f"pending is start (entry, (Some q, Some (q, {display(view)})))\n")
        self.root_entry([
            ("miss pending", "None"),
            ("miss partial", "None"),
            ("failed? failed", "true"),
            ("miss failed", "None"),
            ("found? (result complete)", "Some false"),
            ("miss complete", expected(path)),
        ], bits=MEMBERS, prefix=marked(USED | {29}), root=item,
           extra=setup + page("partial", "pending", 15, 25600, "first") + """
no-data : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
failed is receive ((partial, 17, 1024), no-data)
""" + checked_page("complete", "partial", 17, 29696, "second"))

    def test_independent(self):
        # Permit a linear listing as well as an exact query here.
        setup = self.bind("path", b"absent") + self.bind_block("first", ONE)
        self.root_entry([
            ("found? (result exact)", "Some false"),
            ("miss exact", "None"),
            ("found? (filesystems ext4 lookup-root (listing, path))", "Some false"),
            ("miss listing", "None"),
        ], bits=MEMBERS, compatible=0x1C, extra=setup + BEGIN + PAIR + MISS + """
search is filesystems ext4 root-search (entry, path)
iterate is filesystems ext4 root-walk entry
""" + page("exact", "search", 15, 25600, "first")
            + page("listing", "iterate", 15, 25600, "first"))

    def test_child(self):
        path = b"bin//absent"
        self.child([
            ("found? (result complete)", "Some true"),
            ("miss complete", "None"),
            ("miss continued", "None"),
            ("miss answered", expected(path)),
            ("slot (result answered, (20, 256))", "None"),
        ], self.bind_block("second", directory()) + MISS + """
continued is child-search (folder, (Some q, Some (q, version)))
""" + checked_page("answered", "continued", 18, 27648, "second"), path=path)

    def test_redirect(self):
        text = b"absent"
        view = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        setup = self.bind("link-data", link_inode(text)) + self.bind_block("first", ONE)
        self.mounted([
            ("miss complete", "None"),
            ("filesystems ext4 open-redirect picked", expected(b"absent//sh")),
            ("miss answered", expected(b"absent//sh")),
        ], setup + PAIR + MISS + """
original is (7, Some path, 9, false, false, false, 1)
pending is start (entry, (Some original, Some (original, root-id)))
""" + page("complete", "pending", 15, 25600, "first") + f"""
target is inspect-target ((result complete, 17, 256), Some (facts, 17, 11264, 256, link-data))
picked is filesystems ext4 member-open (target, (Some original, Some (original, {display(view)})))
continued is filesystems ext4 open-search picked
""" + checked_page("answered", "continued", 18, 25600, "first"), path=b"shell//sh")

    def test_binding(self):
        path = b"absent//sh"
        setup = (self.bind_block("first", ONE) + self.bind("different", b"absent/sh")
                 + START + PAIR + page("complete", "pending", 15, 25600, "first"))
        self.mounted([
            ("changed lookup-error", "None"),
            ("altered lookup-error", "None"),
            ("wrong lookup-error", "None"),
            ("without lookup-error", "None"),
            ("orphan lookup-error", "None"),
            ("positive lookup-error", "None"),
            ("zero-code lookup-error", "None"),
            ("waiting lookup-error", "None"),
            ("valid copy-error", "None"),
            ("valid no-slot", "false"),
            ("valid lookup-error", "Some -2"),
            ("valid selected", "None"),
        ], setup + """
report is filesystems ext4 open-miss
other is (7, Some different, 9, false, false, false, 0)
flag is (7, Some path, 9, false, false, true, 0)
no-id : Optional Int is None
no-request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
changed is report (complete, (Some other, Some 9, -2))
altered is report (complete, (Some flag, Some 9, -2))
wrong is report (complete, (Some q, Some 8, -2))
without is report (complete, (Some q, no-id, -2))
orphan is report (complete, (no-request, Some 9, -2))
positive is report (complete, (Some q, Some 9, 2))
zero-code is report (complete, (Some q, Some 9, 0))
waiting is report (pending, (Some q, Some 9, -2))
valid is report (complete, (Some q, Some 9, -2))
""", path=path)


class Ext4MissingSlot(LookupComparison):
    show_stages = True

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, ADAPTER, TABLE, TREE, FLAGS],
                             answer, check_file=check_file)

    def test_delivery(self):
        # The namespace supplies the name. The owner needs no file or
        # acquisition to return a confirmed miss and retain the table.
        setup = (self.bind_block("first", ONE) + self.bind("mount", b"disk")
                 + self.bind("path", b"/disk/absent/sh") + self.bind("suffix", b"absent/sh"))
        self.root_entry([
            ("delegated", display(Some((7, Some(b"absent/sh"), 1, False, False, True, 40)))),
            ("number done", "Some -2"),
            ("reference (kept, 0)", "None"),
            ("vfs descriptors slots-opening again", "Some 1"),
            ("number inconsistent", "None"),
            ("reference (after inconsistent, 0)", "None"),
        ], bits=MEMBERS, extra=setup + PAIR + """
word is 0
budget is 40
receive is filesystems ext4 root-walk-return
""" + MOUNT + f"""
request is (7, Some suffix, 1, false, false, true, 40)
pending is filesystems ext4 open-root (entry, (delegated, Some (request, {display(ROOT_VIEW)})))
""" + page("complete", "pending", 15, 25600, "first") + """
errors is vfs open-flags boot-open-errors (codes bad-descriptor)
outcome is filesystems ext4 open-miss (complete, (delegated, opening, errors missing))
no-pair : Optional (Int, Int) is None
report is vfs descriptors slots-report
finish is vfs descriptors slots-open-return
done is finish ((original, proposal, report no-pair), (outcome, codes))
inconsistent is finish ((original, proposal, report (Some (1, 1))), (outcome, codes))
number is vfs descriptors slots-return-value
after is vfs descriptors slots-return-state
reference is vfs descriptors slots-reference
kept is after done
again is vfs descriptors slots-open-path ((kept, status), vfs namespace namespace-linked-slot q)
""")


if __name__ == "__main__":
    unittest.main()
