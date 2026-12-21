"""TK-EXT4-PROGRAM-PAIR-001. Disjoint grants on one synthetic file."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import DATA, VIEW
from test_ext4_iteration import plan
from test_ext4_storage import DELIVERY, START, STORAGE, STORAGE_SOURCE, StorageComparison, refusals


PAIR = """
join-files is filesystems ext4 program-storage-pair
peer is program (complete, (Some (q, 42, file-id), true))
second-store is store (peer, (101, 25, 27, 1024))
"""


class RootFileComparison(StorageComparison):
    def compare_root_file(self, cases, extra):
        # The root and nested paths both lead to inode 13.
        data = inode(13, mode=0o100555, size=120, sectors=2, mapping=leaf((0, 1, 30)))
        setup = self.bind("data", data) + """
complete is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
"""
        self.compare_path(cases, setup + extra, path=b"shell", stop=18, mount=8,
                          follow=True, allowance=40, file_id=VIEW)

    def second_search(self):
        return self.bind("alternate", b"alt") + """
alias is (8, alternate, true, 40)
second-walk is start-stat (entry, (Some alias, Some (alias, root-id)))
second is begin (second-walk, (20, 23, 1024))
got-map is accept (second, (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap)))
got-page is accept (got-map, (waiting is false, delivered is Some (facts, 21, 25600, 1024, first)))
got-file is accept (got-page, (waiting is false, delivered is Some (facts, 22, 11264, 256, data)))
"""


class Ext4StoragePair(RootFileComparison):
    def test_search_tickets(self):
        # Two names for inode 13 share the original root observation.
        # The walks spend 15..17 and 20..22. Both storage grants may use
        # gaps, but neither can reuse even the other walk's final ticket.
        setup = self.second_search() + STORAGE_SOURCE + """
peer is program (got-file, (Some (alias, 42, file-id), true))
join-files is filesystems ext4 program-storage-pair
main is store (provider, (101, 18, 20, 1024))
other is store (peer, (101, 23, 25, 1024))
early is store (peer, (101, 17, 18, 1024))
late is store (provider, (101, 22, 23, 1024))
gap is store (peer, (101, 15, 20, 1024))
"""
        self.compare_root_file([
            ("phase complete", "ComponentReady"),
            ("phase got-file", "ComponentReady"),
            ("absent? (store (provider, (101, 10, 11, 1024)))", "false"),
            ("absent? (store (provider, (101, 14, 14, 1024)))", "false"),
            ("absent? gap", "false"),
            ("absent? early", "false"),
            ("absent? late", "false"),
            ("absent? (join-files (main, other))", "false"),
            *refusals(
                "store (provider, (101, 10, 12, 1024))",
                "store (provider, (101, 14, 15, 1024))",
                "store (provider, (101, 15, 16, 1024))",
                "store (provider, (101, 16, 17, 1024))",
                "store (provider, (101, 17, 18, 1024))",
                "store (peer, (101, 19, 21, 1024))",
                "join-files (main, early)",
                "join-files (late, other)",
                "join-files (late, gap)",
            ),
        ], setup)

    def test_versions(self):
        # TK-EXT4-PROGRAM-VERSIONS-001. Two private descriptions of inode
        # 13 have the same object and size. Compare every pin field too.
        versions = [(101, 41, 120), (101, 42, 120)]
        setup = STORAGE + START + PAIR + """
snapshot is filesystems ext4 program-storage-versions
paired is join-files (storage, second-store)
reordered is join-files (second-store, storage)
absent is join-files (storage, storage)
no-views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
no-files : List (Int, Int, Int) is Empty
first-view is (101, 41, file-id)
last-view is (101, 42, file-id)
one is no-views append first-view
both is one append last-view
single is no-files append (101, 41, 120)
versions is single append (101, 42, 120)
observations is (both, versions)
answers : List Boolean is Empty
"""
        previous = "no-views"
        for i, value in enumerate(VIEW):
            changed = display((*VIEW[:i], value + 1, *VIEW[i + 1:]))
            setup += f"edit{i} is {previous} append (101, 42, {changed})\n"
            previous = f"edit{i}"
        setup += f"""
changes is {previous} append (102, 42, file-id) append (101, 43, file-id) append last-view
rejected is changes fold answers {{ seen, row }} seen append (empty? (snapshot (paired, (one append row, versions))))
"""
        self.compare_root_file([
            ("snapshot (storage, (one, single))", display(versions[:1])),
            ("snapshot (paired, observations)", display(versions)),
            ("snapshot (reordered, observations)", display(versions)),
            ("rejected", display([True] * 11 + [False])),
            ("snapshot (absent, observations)", "Empty"),
            ("snapshot (reading, (one, single))", "Empty"),
            ("snapshot (storage, observations)", "Empty"),
            ("snapshot (paired, (one, single))", "Empty"),
            ("snapshot (paired, (both, single))", "Empty"),
            ("snapshot (paired, (one, versions))", "Empty"),
            ("snapshot (paired, (both, no-files))", "Empty"),
            ("snapshot (paired, (no-views, versions))", "Empty"),
            ("snapshot (paired, (both append last-view, versions))", "Empty"),
            ("snapshot (paired, (both, versions append (101, 42, 120)))", "Empty"),
            ("snapshot (paired, (one append first-view, single append (101, 41, 120)))", "Empty"),
            ("snapshot (paired, (one prepend last-view, versions))", "Empty"),
            ("snapshot (paired, (both, single prepend (101, 42, 120)))", "Empty"),
            ("snapshot (paired, (both, single append (101, 42, 119)))", "Empty"),
        ], setup)

    def test_grants(self):
        # A second observation of the same inode version claims a
        # different size. Give it its own matching search and grant.
        changed = inode(13, mode=0o100555, size=119, sectors=2, mapping=leaf((0, 1, 30)))
        self.compare_root_file([
            ("absent? third", "false"),
            ("absent? paired", "false"),
            ("rejected", display([True] * 4 + [False])),
            ("boundaries", display([False, True, True, False, False, False])),
            *refusals(
                "join-files (reading, second-store)",
                "join-files (second-store, reading)",
                "join-files (storage, same-description)",
                "join-files (shared, storage)",
                "join-files (paired, third)",
                "join-files (third, paired)",
            ),
            ("absent? same-version", "false"),
            ("absent? same-object", "false"),
            ("absent? (join-files (storage, same-version))", "true"),
            ("absent? (join-files (storage, same-object))", "true"),
        ], STORAGE + START + PAIR + self.bind("changed-file", changed) + f"""
different is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, changed-file)))
different-view is {display((*VIEW[:6], 119, *VIEW[7:]))}
different-file is program (different, (Some (q, 42, different-view), true))
same-object is store (different-file, (101, 25, 27, 1024))
same-version is store (different-file, (102, 25, 27, 1024))
same-description is store (provider, (102, 25, 27, 1024))
shared is store (peer, (101, 24, 27, 1024))
third is store (program (complete, (Some (q, 43, file-id), true)), (101, 27, 29, 1024))
paired is join-files (storage, second-store)
starts : List Int is {display([21, 22, 23, 24, 25])}
answers : List Boolean is Empty
rejected is starts fold answers {{ seen, n }} seen append (absent? (join-files (storage, store (peer, (101, n, 27, 1024)))))
limits : List (Int, Int) is {display([(18, 21), (18, 22), (18, 26), (23, 23), (25, 27), (27, 28)])}
boundaries is limits fold answers {{ seen, (low, high) }} seen append (absent? (join-files (store (peer, (101, low, high, 1024)), storage)))
""")

    def test_pair(self):
        self.paired(self.compare_root_file, self.numbered_block() + STORAGE)

    def test_nested_pair(self):
        self.paired(self.compare_storage, "")

    def paired(self, compare, setup):
        compare([
            *refusals(
                "join-files (resumed, spent)",
                "start-read (paired, (peer-ticket, tail-window))",
                "start-read (paired, (changed-object, peer-window))",
            ),
            ("select-block (load (start-read (empty-pair, (later, tail-window))))", plan(23, 3)),
            ("select-block (load (start-read (empty-pair, (peer-ticket, peer-window))))", "None"),
            ("select-block (load reading-peer)", plan(25, 3)),
            ("select-block (load peer-blocks)", plan(26, 30)),
            ("piece (load (deliver (peer-blocks, earlier)))", "None"),
            ("peer-piece", display(Some((VIEW, 64, DATA[64:])))),
            *refusals("finish (peer-end, later with (bytes is Some tail))"),
            ("select-block (load (start-read (both-idle, (peer-ticket, peer-window))))", "None"),
            ("select-block (load (start-read (both-idle, (later, tail-window))))", plan(23, 3)),
        ], setup + START + DELIVERY + PAIR + """
spent is store (peer, (101, 21, 23, 1024))
empty-pair is join-files (resumed, store (peer, (101, 24, 24, 1024)))
paired is join-files (resumed, second-store)
peer-ticket is later with (ticket is Some (2, 101, 42, 64, 56))
changed-object is later with (ticket is Some (2, 102, 42, 64, 56))
peer-window is Some (42, file-id, 64, 56)
reading-peer is start-read (paired, (peer-ticket, peer-window))
peer-blocks is deliver (reading-peer, (waiting is false, delivered is Some (facts, 25, 3072, 1024, bitmap)))
peer-offer is deliver (peer-blocks, (waiting is false, delivered is Some (facts, 26, 30720, 1024, payload)))
peer-piece is piece (load peer-offer)
peer-end is collect-piece (peer-offer, (Some (42, 64, 56), peer-piece, no-more))
tail is payload select-index (64 .. 120)
both-idle is finish (peer-end, peer-ticket with (bytes is Some tail))
""")


if __name__ == "__main__":
    unittest.main()
