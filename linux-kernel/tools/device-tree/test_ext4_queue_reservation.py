"""TK-BLOCK-PROGRAM-QUEUE-001. Bind file reservations to one invented device."""

import unittest

from test_block_read import DRIVERS
from test_block_tickets import TICKETS
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_component_continue import ROOT
from test_ext4_interpreter import VIEW
from test_ext4_renewal import COVER_SPANS, OBSERVE, WINDOW_DEMAND
from test_ext4_storage import IDLE_CALLS, STORAGE_SOURCE, refusals
from test_ext4_storage_pair import RootFileComparison


QUEUE = """
allocate is filesystems ext4 program-idle-allocate-spans
ask-queue is filesystems ext4 program-allocation-request
reserve-queue is drivers block-tickets reserve-on-device
accept-queue is filesystems ext4 program-allocation-accept
"""
PAIR = COVER_SPANS + WINDOW_DEMAND + QUEUE + """
offer is allocate ((files, both), (paired-plan, 25, 37))
proposal is ask-queue (offer, both)
assigned is reserve-queue ((7, 3, 25, 37), proposal)
ready is accept-queue (offer, (both, assigned receipt))
"""


class Ext4QueueReservation(RootFileComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        crc, *filesystem = modules
        super().compare_text(body, libraries + DRIVERS, [crc, TICKETS, *filesystem],
                             answer, check_file=check_file)

    def test_pair(self):
        # The second backing is first in storage. Only the version
        # order determines which description gets the first six tickets.
        request = display(Some((7, 3, 25, 35, 37)))
        self.compare_root_file([
            ("proposal", request),
            ("assigned receipt", request),
            ("assigned remaining", display((7, 3, 35, 37))),
            ("need ((ready, both), one-window)", display(Some((101, 41, 25, 31, 2)))),
            ("need ((ready, both), two-window)", display(Some((101, 42, 31, 35, 2)))),
            ("again receipt", display(Some((7, 3, 35, 35, 37)))),
            ("again remaining", display((7, 3, 35, 37))),
            ("idle-versions (kept, both)", display([(101, 41, 120), (101, 42, 120)])),
            ("stale receipt", "None"),
            ("stale remaining", display((7, 3, 35, 37))),
            *refusals("restore-files (accept-queue (retained, (both, stale receipt)))"),
        ], self.second_search() + PAIR + """
retained is allocate ((ready, both), (paired-plan, 35, 37))
again is reserve-queue (assigned remaining, ask-queue (retained, both))
kept is accept-queue (retained, (both, again receipt))
stale is reserve-queue (assigned remaining, proposal)
""")

    def test_receipt(self):
        # The other queue can issue its own valid receipt with exactly
        # the same boundaries. Neither file may accept it.
        self.compare_root_file([
            ("other-owner receipt", display(Some((8, 3, 25, 35, 37)))),
            ("renewed receipt", display(Some((7, 4, 25, 35, 37)))),
            ("crossed receipt", "None"),
            ("crossed remaining", display((7, 4, 25, 37))),
            ("ask-queue (offer, reversed)", "None"),
            ("ask-queue (offer, changed)", "None"),
            ("missing-views receipt", "None"),
            ("missing-views remaining", display((7, 3, 25, 37))),
            *refusals(
                "restore-files (accept-queue (offer, (both, other-owner receipt)))",
                "restore-files (accept-queue (offer, (both, renewed receipt)))",
                "restore-files (accept-queue (offer, (both, Some (7, 3, 25, 34, 37))))",
                "restore-files (accept-queue (offer, (reversed, assigned receipt)))",
                "restore-files (accept-queue (offer, (changed, assigned receipt)))",
            ),
        ], self.second_search() + PAIR + f"""
other-owner is reserve-queue ((8, 3, 25, 37), Some (8, 3, 25, 35, 37))
renewed is reserve-queue ((7, 4, 25, 37), Some (7, 4, 25, 35, 37))
crossed is reserve-queue ((7, 4, 25, 37), proposal)
reversed is (no-views append (101, 42, file-id) append (101, 41, file-id), no-files append (101, 42, 120) append (101, 41, 120))
changed is (one-view append (101, 42, {display((*VIEW[:5], VIEW[5] + 1, *VIEW[6:]))}), both-files)
missing-views is reserve-queue ((7, 3, 25, 37), ask-queue (offer, single))
""")

    def compare_mixed(self, device, media):
        # A separate synthetic root load and lookup establish another
        # valid view. That file already has room for its single read.
        # Check the ordinary allocation before testing the queue rule.
        def relocated(row):
            return display((device, media, *row[2:]))

        self.compare_root_file([
            ("idle-versions (files, pins)", display([(101, 41, 120), (102, 42, 120)])),
            ("filesystems ext4 program-allocation-interval offer", display(Some((25, 27, 37)))),
            ("proposal", "None"),
            ("assigned receipt", "None"),
            ("assigned remaining", display((7, 3, 25, 37))),
            *refusals("restore-files (accept-queue (offer, (pins, Some (7, 3, 25, 27, 37))))"),
        ], STORAGE_SOURCE + IDLE_CALLS + OBSERVE + QUEUE + f"""
region is {relocated(REGION)}
root-view is {relocated(ROOT)}
peer-view is {relocated(VIEW)}
volume is decode ((Some region, 11), Some (region, 11, 1024, 1024, header))
descriptor is check ((volume, 0, 12, 32), Some (region, 12, 2048, 32, desc))
identified is inspect ((descriptor, 13, 8), Some (region, 13, 4096, 8, bits))
peer-entry is load-root ((identified, 14, 256), Some (region, 14, 8448, 256, item))
peer-query is (9, path, true, 40)
second-walk is start-stat (peer-entry, (Some peer-query, Some (peer-query, root-view)))
second is begin (second-walk, (20, 23, 1024))
got-map is accept (second, (waiting is false, delivered is Some (region, 20, 3072, 1024, bitmap)))
got-page is accept (got-map, (waiting is false, delivered is Some (region, 21, 25600, 1024, first)))
got-file is accept (got-page, (waiting is false, delivered is Some (region, 22, 11264, 256, data)))
peer is program (got-file, (Some (peer-query, 42, peer-view), true))
main is store (provider, (101, 18, 18, 1024))
other is store (peer, (102, 23, 25, 1024))
files is as-idle (filesystems ext4 program-storage-pair (main, other))
pins is (one-view append (102, 42, peer-view), one-file append (102, 42, 120))
empty-spans : List (Int, Int) is Empty
single-span is empty-spans append (0, 64)
plan-files is (main is Some (101, 41, 120, 4096, 64, single-span), interpreter is Some (102, 42, 120, 4096, 64, single-span))
offer is allocate ((files, pins), (plan-files, 25, 37))
proposal is ask-queue (offer, pins)
assigned is reserve-queue ((7, 3, 25, 37), proposal)
""")

    def test_device(self):
        self.compare_mixed(8, 3)

    def test_generation(self):
        self.compare_mixed(7, 4)


if __name__ == "__main__":
    unittest.main()
