"""TK-EXT4-MISS-001. Tie negative lookup evidence to one invented open."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import directory
from test_ext4_extents import leaf
from test_ext4_follow import PAIR, checked_page, page
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import HEAD, TAIL
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE
from test_ext4_path import BEGIN, DirectoryPath


MISS = """
miss is filesystems ext4 missed-open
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


if __name__ == "__main__":
    unittest.main()
