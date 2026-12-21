"""TK-EXT4-PROGRAM-PAIR-001. Disjoint grants on one synthetic file."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import DATA, VIEW
from test_ext4_iteration import plan
from test_ext4_storage import DELIVERY, START, StorageComparison, refusals


PAIR = """
join-files is filesystems ext4 program-storage-pair
peer is program (complete, (Some (q, 42, file-id), true))
second-store is store (peer, (101, 25, 27, 1024))
"""


class Ext4StoragePair(StorageComparison):
    def test_grants(self):
        # A second observation of the same inode version claims a
        # different size. Give it its own matching search and grant.
        changed = inode(13, mode=0o100555, size=119, sectors=2, mapping=leaf((0, 1, 30)))
        self.compare_storage([
            ("absent? third", "false"),
            ("absent? paired", "false"),
            ("rejected", display([True] * 4 + [False])),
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
        ], START + PAIR + self.bind("changed-file", changed) + f"""
different is accept (found, (waiting is false, delivered is Some (facts, 20, 11264, 256, changed-file)))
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
""")

    def test_pair(self):
        self.compare_storage([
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
        ], START + DELIVERY + PAIR + """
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
