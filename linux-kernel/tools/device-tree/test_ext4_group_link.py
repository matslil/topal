"""TK-DEC-706. Follow a short link within a scanned ext4 directory."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_group_path import OPEN, OPEN_ROUTE, PATH, STAT, STAT_ROUTE, GroupPathComparison
from test_ext4_inode import GENERATION, inode, inode_seed
from test_ext4_iteration import plan
from test_ext4_link import link_inode


NAMES = sealed_leaf(record(141, b".", 2) + record(2, b"..", 2)
                    + record(75, b"sh", 7) + record(142, b"busybox", 1, 976),
                    inode_seed(141, GENERATION))
TARGET = (*REGION[:4], 142, GENERATION, 5, 0o555, 2)
LINK = """
link-map is accept (found, (waiting is false, delivered is Some (facts, 23, 26624, 8, middle-inodes)))
linked is accept (link-map, (waiting is false, delivered is Some (facts, 24, 30208, 256, link-data)))
permission is Some (q, link-id)
"""
FOLLOW_OPEN = """
decision is opening (linked, permission)
redirect is filesystems ext4 open-redirect
reply is filesystems ext4 open-continuation
follow-link is filesystems ext4 component-follow
restarted is follow-link (linked, permission)
"""
FOLLOW_STAT = """
follow-link is filesystems ext4 component-stat-follow
decision is follow-link (linked, (permission, true))
redirect is filesystems ext4 stat-follow-request
reply is filesystems ext4 stat-continuation
restarted is filesystems ext4 stat-follow-load decision
"""
AGAIN = """
confirmed is accept (restarted, (waiting is false, delivered is Some (facts, 25, 44032, 1024, last-bitmap)))
matched is accept (confirmed, (waiting is false, delivered is Some (facts, 26, 153600, 1024, child-page)))
allocated is accept (matched, (waiting is false, delivered is Some (facts, 27, 45056, 8, last-inodes)))
complete is accept (allocated, (waiting is false, delivered is Some (facts, 28, 49408, 256, destination)))
"""


class Ext4GroupLink(GroupPathComparison):
    def link(self, route, cases, extra="", *, text=b"busybox", suffix=PATH, stop=29):
        # The link is in inode group 1. Its containing directory and
        # replacement are in group 2. All bitmaps reside in group 0.
        version = (*REGION[:4], 75, GENERATION, len(text), 0o777, 1)
        source = self.bind("link-data", link_inode(text, number=75))
        source += f"link-id is {display(version)}\n" + LINK
        self.delegated(route, cases, source + extra, child_block=NAMES,
                       stop=stop, suffix=suffix, finish="")

    def destination(self):
        item = inode(142, mode=0o100555, size=5, sectors=2, mapping=leaf((0, 1, 151)))
        return self.bind("destination", item) + f"dest-id is {display(TARGET)}\n" + AGAIN

    def test_open(self):
        next_request = (7, Some(b"bin/busybox"), 1, False, False, True, 2)
        self.link(OPEN_ROUTE, [
            ("request linked", display(Some(OPEN))),
            ("reply decision", display(Some((OPEN, b"bin/busybox", b"")))),
            ("redirect decision", display(Some(next_request))),
            ("query restarted", plan(25, 43)),
            ("query confirmed", plan(26, 150)),
            ("query matched", display(Some((REGION, (27, 45056, 8, 1024))))),
            ("query allocated", display(Some((REGION, (28, 49408, 256, 1024))))),
            ("path (target complete)", display(Some(b"bin/busybox"))),
            ("request complete", display(Some(next_request))),
            ("backing (opening (complete, permission))", "None"),
            ("backing (opening (complete, Some (q, dest-id)))", "None"),
            ("backing picked", display(Some((1, TARGET, TARGET)))),
        ], FOLLOW_OPEN + self.destination() + self.bind("replacement", b"bin/busybox") + """
next-q is (7, Some replacement, 1, false, false, true, 2)
picked is opening (complete, Some (next-q, dest-id))
""")

    def test_stat(self):
        next_request = (7, b"bin/busybox", True, 2)
        details = (next_request, 8, TARGET, (0, 0, 1024, 2), (0,) * 6)
        self.link(STAT_ROUTE, [
            ("request linked", display(Some(STAT))),
            ("reply decision", display(Some((STAT, b"bin/busybox", b"")))),
            ("redirect decision", display(Some(next_request))),
            ("query restarted", plan(25, 43)),
            ("query matched", display(Some((REGION, (27, 45056, 8, 1024))))),
            ("request complete", display(Some(next_request))),
            ("filesystems ext4 component-delegation complete", "None"),
            ("fields answer", display(Some(details))),
            ("fields (inspect-stat ((complete, Some q), (Some dest-id, true)))", "None"),
            ("fields (inspect-stat ((complete, updated), (Some link-id, true)))", "None"),
        ], FOLLOW_STAT + self.destination() + """
updated is redirect decision
answer is inspect-stat ((complete, updated), (Some dest-id, true))
""")

    def test_open_history(self):
        # The resumed walk needs a fresh bitmap even though the same
        # directory was just checked for "sh".
        self.link(OPEN_ROUTE, [
            *((f"query-block (continued, ({ticket}, 1024))", "None") for ticket in range(11, 25)),
            ("query-block (continued, (25, 1024))", plan(25, 43)),
            ("query restarted", plan(25, 43)),
            ("phase (accept (restarted, old))", "ComponentUnavailable"),
            ("phase (accept (restarted, crossed))", "ComponentUnavailable"),
            ("redirect (opening (linked, Some (altered, link-id)))", "None"),
            ("redirect (opening (linked, Some (q, file-id)))", "None"),
            ("redirect (opening (link-map, permission))", "None"),
        ], FOLLOW_OPEN + """
query-block is filesystems ext4 root-walk-read
continued is filesystems ext4 open-search decision
old is (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap))
crossed is (waiting is false, delivered is Some (facts, 25, 25600, 1024, middle-bitmap))
""")

    def test_stat_tail(self):
        suffix = b"bin//sh///tool"
        prior = (7, suffix, True, 3)
        new = (7, b"bin/lib//exec///tool", True, 2)
        self.link(STAT_ROUTE, [
            ("reply decision", display(Some((prior, b"bin/lib//exec", b"///tool")))),
            ("redirect decision", display(Some(new))),
            ("query restarted", plan(25, 43)),
            ("reply (follow-link (linked, (permission, false)))", "None"),
            ("reply (follow-link (linked, (Some (q, file-id), true)))", "None"),
            ("reply (follow-link (linked, (Some (altered, link-id), true)))", "None"),
            ("reply (follow-link (link-map, (permission, true)))", "None"),
        ], FOLLOW_STAT, text=b"lib//exec", suffix=suffix)

    def test_stat_exhaustion(self):
        # The link is present, but the last ticket paid for its inode.
        self.link(STAT_ROUTE, [
            ("request linked", display(Some(STAT))),
            ("reply decision", "None"),
            ("redirect decision", "None"),
            ("query restarted", "None"),
            ("filesystems ext4 stat-follow-error (decision, -40)", "None"),
        ], FOLLOW_STAT, stop=25)

    def test_parent(self):
        self.link(OPEN_ROUTE, [
            ("request linked", display(Some(OPEN))),
            ("reply decision", "None"),
            ("redirect decision", "None"),
            ("query restarted", "None"),
        ], FOLLOW_OPEN, text=b"../busybox")


if __name__ == "__main__":
    unittest.main()
