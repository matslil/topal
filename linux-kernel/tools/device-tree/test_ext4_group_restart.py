"""TK-DEC-708. Restart at a scanned root after an absolute link."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_group_path import ROOT
from test_ext4_groups import GroupVolume
from test_ext4_inode import GENERATION
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import LookupComparison


# Two mount names share a synthetic volume. The second scan observes
# its own descriptor tickets after the source reads inode 141.
DESTINATION = f"""
root-id is {display(ROOT)}
new-scan is begin (entry, (50, 52, 32))
partial is finish (new-scan, Some (facts, 50, 2080, 32, one))
destination is finish (partial, Some (facts, 51, 2112, 32, two))
query is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
"""
SOURCE = """
load is filesystems ext4 component-load
accept is filesystems ext4 component-return
initial is load (delegated, (17, 21, 1024))
mapped is accept (initial, (waiting is false, delivered is Some (facts, 17, 25600, 1024, bitmap)))
searched is accept (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, page)))
selected is accept (searched, (waiting is false, delivered is Some (facts, 19, 45056, 8, target-map)))
linked is accept (selected, (waiting is false, delivered is Some (facts, 20, 49152, 256, link-data)))
permission is Some (intent, link-id)
"""
OPEN = """
intent is (7, Some name, 1, false, false, true, 3)
delegated is filesystems ext4 grouped-root-open (done, (Some intent, Some (intent, root-id)))
""" + SOURCE + """
decision is filesystems ext4 component-open (linked, permission)
reply is filesystems ext4 open-continuation
again is filesystems ext4 restart-grouped-root
"""
STAT = """
intent is (7, path, false, 3)
delegated is filesystems ext4 grouped-root-stat (done, (Some intent, Some (intent, root-id)))
""" + SOURCE + """
decision is filesystems ext4 component-stat-follow (linked, (permission, true))
reply is filesystems ext4 stat-continuation
again is filesystems ext4 stat-restart-grouped-root
"""
RESUME = """
permit is Some (after, root-id)
continued is again ((decision, destination), (Some after, permit))
"""
READ = RESUME + """
confirmed is receive ((continued, 52, 1024), Some (facts, 52, 25600, 1024, bitmap))
complete is receive ((confirmed, 53, 1024), Some (facts, 53, 102400, 1024, page))
"""


class GroupRestartComparison(GroupVolume, LookupComparison):
    def restart(self, cases, extra, *, text=b"/other/bin", compatible=0x3C):
        version = (*REGION[:4], 141, GENERATION, len(text), 0o777, 1)
        source = self.bind("link-data", link_inode(text, number=141))
        source += self.bind("bin", b"bin") + self.bind("path", b"shell//bin")
        source += f"link-id is {display(version)}\n" + DESTINATION
        self.search(cases, source + extra, kind=7, compatible=compatible)


class Ext4GroupRestart(GroupRestartComparison):
    def test_open(self):
        prior = (7, Some(b"shell"), 1, False, False, True, 3)
        self.restart([
            ("reply decision", display(Some((prior, b"/other/bin", b"")))),
            ("filesystems ext4 open-redirect decision", "None"),
            *((f"query (continued, ({t}, 1024))", "None") for t in (*range(11, 21), 50, 51)),
            ("query (continued, (52, 1024))", plan(52, 25)),
            ("query (confirmed, (53, 1024))", plan(53, 100)),
            ("slot (found, (20, 8))", "None"),
            ("slot (found, (50, 8))", "None"),
            ("slot (found, (54, 8))", display(Some((REGION, (54, 4096, 8, 8))))),
        ], OPEN + """
after is (8, Some bin, 1, false, false, true, 2)
""" + READ + """
slot is filesystems ext4 member-map-read
found is filesystems ext4 search-result complete
""")

    def test_stat(self):
        prior = (7, b"shell//bin", False, 3)
        self.restart([
            ("reply decision", display(Some((prior, b"//other", b"//bin")))),
            ("filesystems ext4 stat-follow-request decision", "None"),
            ("query (continued, (20, 1024))", "None"),
            ("query (continued, (51, 1024))", "None"),
            ("query (continued, (52, 1024))", plan(52, 25)),
            ("query (confirmed, (53, 1024))", plan(53, 100)),
            ("failed? replay", "true"),
            ("slot (found, (54, 8))", display(Some((REGION, (54, 4096, 8, 8))))),
        ], STAT + """
after is (8, bin, false, 1)
""" + READ + """
slot is filesystems ext4 member-map-read
found is filesystems ext4 search-result complete
replay is receive ((continued, 52, 1024), Some (facts, 17, 25600, 1024, bitmap))
""", text=b"//other")

    def test_listing(self):
        rows = [(2, 12, 4, b"."), (2, 24, 4, b".."), (11, 36, 4, b"bin"),
                (141, 1024, 10, b"shell")]
        self.restart([
            ("query (continued, (20, 1024))", "None"),
            ("query (continued, (52, 1024))", plan(52, 25)),
            ("filesystems ext4 root-walk-rows complete", "None"),
            ("filesystems ext4 open-rows picked", display(Some(rows))),
            ("filesystems ext4 open-rows crossed", "None"),
            ("failed? (again ((decision, destination), (Some blank, Some (blank, root-id))))", "true"),
        ], OPEN + """
no-path : Optional List Int is None
empty : List Int is Empty
after is (8, no-path, 1, false, false, true, 2)
blank is (8, Some empty, 1, false, false, true, 2)
""" + READ + """
choose is filesystems ext4 listing-open
picked is choose (complete, (Some after, Some 1))
crossed is choose (complete, (Some intent, Some 1))
""", text=b"/other", compatible=0x1C)

    def test_open_grants(self):
        old = (*ROOT[:5], ROOT[5] + 1, *ROOT[6:])
        self.restart([
            ("blocked", display([True] * 6 + [False])),
            ("failed? (again ((decision, partial), (Some after, permit)))", "true"),
            ("failed? (again ((decision, destination), (Some after, stale)))", "true"),
            ("failed? (again ((decision, destination), (Some intent, permit)))", "true"),
        ], OPEN + f"""
after is (8, Some bin, 1, false, false, true, 2)
permit is Some (after, root-id)
stale is Some (after, {display(old)})
inputs : List (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is Empty
ids is inputs append (8, Some bin, 2, false, false, true, 2) append (8, Some bin, 1, true, false, true, 2)
flags is ids append (8, Some bin, 1, false, true, true, 2) append (8, Some bin, 1, false, false, false, 2)
counts is flags append (8, Some bin, 1, false, false, true, 3) append (8, Some bin, 1, false, false, true, -1)
requests is counts append after
answers : List Boolean is Empty
blocked is requests fold answers {{ seen, q }} seen append (failed? (again ((decision, destination), (Some q, Some (q, root-id)))))
""")

    def test_stat_grants(self):
        self.restart([
            ("failed? (again ((decision, partial), (Some after, permit)))", "true"),
            ("failed? (again ((decision, destination), (Some after, missing)))", "true"),
            ("failed? (again ((decision, destination), (Some intent, permit)))", "true"),
            ("blocked", display([True] * 3 + [False])),
        ], STAT + """
after is (8, bin, false, 0)
permit is Some (after, root-id)
missing : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
inputs : List (Int, List Int, Boolean, Int) is Empty
flags is inputs append (8, bin, true, 2)
requests is flags append (8, bin, false, 3) append (8, bin, false, -1) append after
answers : List Boolean is Empty
blocked is requests fold answers { seen, q } seen append (failed? (again ((decision, destination), (Some q, Some (q, root-id)))))
""", text=b"//other")


if __name__ == "__main__":
    unittest.main()
