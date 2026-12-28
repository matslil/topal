"""TK-EXT4-PROGRAM-RENEW-001. Replace an idle file's ticket interval."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import VIEW
from test_ext4_iteration import plan
from test_ext4_storage import IDLE_CALLS, START, STORAGE, STORAGE_SOURCE, refusals
from test_ext4_storage_pair import PAIR, RootFileComparison


OBSERVE = """
renew is filesystems ext4 program-storage-renew
versions is filesystems ext4 program-storage-versions
no-views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
no-files : List (Int, Int, Int) is Empty
one-view is no-views append (101, 41, file-id)
one-file is no-files append (101, 41, 120)
both-views is one-view append (101, 42, file-id)
both-files is one-file append (101, 42, 120)
single is (one-view, one-file)
both is (both-views, both-files)
"""
TWO_SEARCHES = STORAGE_SOURCE + OBSERVE + """
peer is program (got-file, (Some (alias, 42, file-id), true))
join-files is filesystems ext4 program-storage-pair
main is store (provider, (101, 18, 20, 1024))
other is store (peer, (101, 23, 25, 1024))
paired is join-files (other, main)
primary-id is (101, 41)
peer-id is (101, 42)
early is (peer-id, (23, 25), (17, 18))
late is (primary-id, (18, 20), (22, 23))
"""

RENEW_PAIR = TWO_SEARCHES + IDLE_CALLS + """
replace-both is filesystems ext4 program-idle-renew-pair
files is as-idle paired
left is (primary-id, (18, 20), (25, 27))
right is (peer-id, (23, 25), (27, 29))
"""

WINDOW_DEMAND = """
need is filesystems ext4 program-idle-demand
one-window is (primary-id, (0, 64))
two-window is (peer-id, (64, 56))"""

COVER_PAIR = RENEW_PAIR + """
cover is filesystems ext4 program-idle-cover-pair""" + WINDOW_DEMAND + """
short-main is store (provider, (101, 18, 19, 1024))
spent-peer is store (peer, (101, 23, 23, 1024))
short-pair is as-idle (join-files (spent-peer, short-main))
"""

COVER_SPANS = TWO_SEARCHES + IDLE_CALLS + """
files is as-idle paired
size-files is filesystems ext4 program-idle-cover-spans
empty-spans : List (Int, Int) is Empty
no-plan-file : Optional (Int, Int, Int, Int, Int, List (Int, Int)) is None
file-span is empty-spans append (0, 120)
repeated-spans is file-span append (16, 8) append (120, 0)
main-spans is Some (101, 41, 120, 4096, 64, repeated-spans)
peer-spans is Some (101, 42, 120, 4096, 64, file-span)
paired-plan is (main is main-spans, interpreter is peer-spans)
direct-plan is (main is main-spans, interpreter is no-plan-file)
"""

ALLOCATE = COVER_SPANS + WINDOW_DEMAND + """
allocate is filesystems ext4 program-idle-allocate-spans
interval is filesystems ext4 program-allocation-interval
accept-grants is filesystems ext4 program-allocation-confirm
offer is allocate ((files, both), (paired-plan, 25, 37))
reservation is Some (25, 35, 37)
ready is accept-grants (offer, (both, reservation))
no-reservation : Optional (Int, Int, Int) is None
"""


class Ext4Renewal(RootFileComparison):
    def test_allocation(self):
        # TK-DEC-630. The owner supplies more than either plan needs.
        # Only the assigned prefix is reserved, even on a repeated plan.
        self.compare_root_file([
            ("interval offer", display(Some((25, 35, 37)))),
            ("need ((ready, both), one-window)", display(Some((101, 41, 25, 31, 2)))),
            ("need ((ready, both), two-window)", display(Some((101, 42, 31, 35, 2)))),
            ("interval retained", display(Some((35, 35, 37)))),
            ("need ((unchanged, both), two-window)", display(Some((101, 42, 31, 35, 2)))),
            ("interval direct", display(Some((25, 31, 32)))),
            ("need ((one-ready, single), one-window)", display(Some((101, 41, 25, 31, 2)))),
            *refusals("restore-files (accept-grants (retained, (both, no-reservation)))"),
        ], self.second_search() + ALLOCATE + """
retained is allocate ((ready, both), (paired-plan, 35, 37))
unchanged is accept-grants (retained, (both, Some (35, 35, 37)))
direct is allocate ((as-idle main, single), (direct-plan, 25, 32))
one-ready is accept-grants (direct, (single, Some (25, 31, 32)))
""")

    def test_reservation(self):
        # A reversed observation still describes both storage files.
        # The retained plan fixes a stricter order at confirmation.
        self.compare_root_file([
            ("idle-versions (ready, reversed)", display([(101, 42, 120), (101, 41, 120)])),
            ("interval short", "None"),
            ("interval conflict", "None"),
            *refusals(
                "restore-files (accept-grants (short, (both, reservation)))",
                "restore-files (accept-grants (conflict, (both, reservation)))",
                "restore-files (accept-grants (offer, (both, no-reservation)))",
                "restore-files (accept-grants (offer, (both, Some (24, 35, 37))))",
                "restore-files (accept-grants (offer, (both, Some (25, 34, 37))))",
                "restore-files (accept-grants (offer, (both, Some (25, 36, 37))))",
                "restore-files (accept-grants (offer, (both, Some (25, 35, 38))))",
                "restore-files (accept-grants (offer, (reversed, reservation)))",
                "restore-files (accept-grants (offer, (stale, reservation)))",
            ),
        ], self.second_search() + ALLOCATE + f"""
reversed is (no-views append (101, 42, file-id) append (101, 41, file-id), no-files append (101, 42, 120) append (101, 41, 120))
stale is (one-view append (101, 42, {display((*VIEW[:5], VIEW[5] + 1, *VIEW[6:]))}), both-files)
short is allocate ((files, both), (paired-plan, 25, 34))
late-pair is as-idle (join-files (store (peer, (101, 34, 35, 1024)), main))
conflict is allocate ((late-pair, both), (paired-plan, 25, 37))
""")

    def test_cover_spans(self):
        # TK-DEC-628. Three reads on 41 and two on 42 revisit the
        # same block. The third main row is a zero-only segment.
        self.compare_root_file([
            ("need ((ready, both), one-window)", display(Some((101, 41, 25, 31, 2)))),
            ("need ((ready, both), two-window)", display(Some((101, 42, 31, 35, 2)))),
            ("need ((covered-again, both), two-window)", display(Some((101, 42, 31, 35, 2)))),
            *refusals(
                "renew ((restore-files ready, both), (peer-id, (31, 35), (18, 19)))",
                "restore-files (size-files ((files, both), (paired-plan, 25, 34)))",
                "restore-files (size-files ((late-pair, both), (paired-plan, 25, 35)))",
            ),
        ], self.second_search() + COVER_SPANS + WINDOW_DEMAND + """
ready is size-files ((files, both), (paired-plan, 25, 35))
covered-again is size-files ((ready, both), (paired-plan, 35, 35))
late-pair is as-idle (join-files (store (peer, (101, 34, 35, 1024)), main))
""")

    def test_stored_main_only(self):
        # A direct load and a zero-only peer need the same six new
        # tickets. Only the latter must retain a second description.
        self.compare_root_file([
            ("need ((direct-ready, single), one-window)", display(Some((101, 41, 25, 31, 2)))),
            ("need ((kept-peer, both), one-window)", display(Some((101, 41, 25, 31, 2)))),
            ("need ((kept-peer, both), two-window)", display(Some((101, 42, 23, 25, 2)))),
            *refusals("restore-files (size-files ((as-idle main, single), (direct-plan, 25, 30)))"),
        ], self.second_search() + COVER_SPANS + WINDOW_DEMAND + """
direct-ready is size-files ((as-idle main, single), (direct-plan, 25, 32))
zero-file is Some (101, 42, 120, 4096, 64, empty-spans append (120, 0))
kept-peer is size-files ((files, both), (paired-plan with (interpreter is zero-file), 25, 31))
""")

    def test_span_versions(self):
        self.compare_root_file([
            ("absent? (restore-files (size-files ((files, both), (paired-plan, 25, 35))))", "false"),
            *refusals(
                "restore-files (size-files ((files, both), (direct-plan, 25, 35)))",
                "restore-files (size-files ((as-idle main, single), (paired-plan, 25, 35)))",
                "restore-files (size-files ((files, single), (paired-plan, 25, 35)))",
                "restore-files (size-files ((files, both), (reversed-plan, 25, 35)))",
                "restore-files (size-files ((files, both), (paired-plan with (main is no-plan-file), 25, 35)))",
                "restore-files (size-files ((files, both), (paired-plan with (main is stale-size), 25, 35)))",
            ),
        ], self.second_search() + COVER_SPANS + """
reversed-plan is (main is peer-spans, interpreter is main-spans)
stale-size is Some (101, 41, 121, 4096, 64, repeated-spans)
""")

    def test_span_refusals(self):
        self.compare_root_file([
            ("absent? (restore-files (size-files ((files, both), (paired-plan, 25, 35))))", "false"),
            *refusals(
                "restore-files (size-files ((files, both), (paired-plan with (main is past-end), 25, 35)))",
                "restore-files (size-files ((files, both), (paired-plan with (interpreter is small-limit), 25, 35)))",
                "restore-files (size-files ((files, both), (paired-plan with (interpreter is wide-page), 25, 35)))",
                "restore-files (size-files ((files, both), (paired-plan with (interpreter is empty-file-plan), 25, 35)))",
            ),
        ], self.second_search() + COVER_SPANS + """
past-end is Some (101, 41, 120, 4096, 64, file-span append (120, 1))
small-limit is Some (101, 42, 120, 4096, 63, file-span)
wide-page is Some (101, 42, 120, 8192, 64, file-span)
empty-file-plan is Some (101, 42, 120, 4096, 64, empty-spans)
""")

    def test_cover_pair(self):
        # TK-DEC-625. Each read needs two tickets. Assign in request
        # order, leave any surplus alone and keep a sufficient grant.
        self.compare_root_file([
            ("need ((ready, both), one-window)", display(Some((101, 41, 25, 27, 2)))),
            ("need ((ready, both), two-window)", display(Some((101, 42, 27, 29, 2)))),
            ("need ((backwards, both), one-window)", display(Some((101, 41, 27, 29, 2)))),
            ("need ((backwards, both), two-window)", display(Some((101, 42, 25, 27, 2)))),
            ("need ((unchanged, both), one-window)", display(Some((101, 41, 18, 20, 2)))),
            ("need ((unchanged, both), two-window)", display(Some((101, 42, 23, 25, 2)))),
            ("need ((only-one, both), one-window)", display(Some((101, 41, 25, 27, 2)))),
            ("need ((only-one, both), two-window)", display(Some((101, 42, 23, 25, 2)))),
            *refusals("renew ((restore-files ready, both), (peer-id, (27, 29), (18, 19)))"),
        ], self.second_search() + COVER_PAIR + """
ready is cover ((short-pair, both), (one-window, two-window, 25, 30))
backwards is cover ((short-pair, both), (two-window, one-window, 25, 29))
unchanged is cover ((files, both), (one-window, two-window, 25, 25))
only-one is cover ((as-idle (join-files (other, short-main)), both), (one-window, two-window, 25, 27))
""")

    def test_cover_refusals(self):
        # A three-ticket supply cannot top up the short grant. A
        # conflict on the second replacement must withhold both files.
        self.compare_root_file([
            ("absent? (restore-files (cover ((short-pair, both), (one-window, two-window, 25, 29))))", "false"),
            ("absent? (restore-files (cover ((late-pair, both), (one-window, two-window, 27, 31))))", "false"),
            *refusals(
                "restore-files (cover ((short-pair, both), (one-window, two-window, 25, 28)))",
                "restore-files (cover ((files, both), (one-window, two-window, 0, 0)))",
                "restore-files (cover ((files, both), (one-window, two-window, 26, 25)))",
                "restore-files (cover ((files, single), (one-window, two-window, 25, 29)))",
                "restore-files (cover ((files, both), (one-window, (primary-id, (64, 56)), 25, 29)))",
                "restore-files (cover ((as-idle main, single), (one-window, two-window, 25, 29)))",
                "restore-files (cover ((files, both), (one-window, (peer-id, (64, 57)), 25, 29)))",
                "restore-files (cover ((short-pair, both), (one-window, two-window, 18, 22)))",
                "restore-files (cover ((late-pair, both), (one-window, two-window, 23, 27)))",
            ),
        ], self.second_search() + COVER_PAIR + """
late-peer is store (peer, (101, 26, 27, 1024))
late-pair is as-idle (join-files (late-peer, short-main))
""")

    def test_retained_demand(self):
        # TK-DEC-676. A finished private read has spent the first
        # grant. Sizing and later I/O must agree on the same mapping.
        setup = self.numbered_block() + STORAGE_SOURCE + OBSERVE + IDLE_CALLS + """
storage is store (provider, (101, 18, 20, 1024))
""" + START + """
checked is deliver (reading, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
offered is deliver (checked, (waiting is false, delivered is Some (facts, 19, 30720, 1024, payload)))
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
collected is collect-piece (offered, (Some (41, 0, 120), piece (load offered), no-more))
answer is pending with (bytes is Some (payload select-index (0 .. 120)))
spent is finish-window (collected, answer)
need is filesystems ext4 program-idle-demand
job is ((101, 41), (64, 56))
allocate is filesystems ext4 program-idle-allocate-spans
interval is filesystems ext4 program-allocation-interval
accept-grants is filesystems ext4 program-allocation-confirm
blank : List (Int, Int) is Empty
spans is blank append (0, 120) append (16, 8) append (120, 0)
no-peer : Optional (Int, Int, Int, Int, Int, List (Int, Int)) is None
sources is (main is Some (101, 41, 120, 4096, 64, spans), interpreter is no-peer)
offer is allocate ((spent, single), (sources, 20, 28))
ready is accept-grants (offer, (single, Some (20, 26, 28)))
tail-ticket is pending with (ticket is Some (2, 101, 41, 64, 56))
tail-window is Some (41, file-id, 64, 56)
continued is start-read (restore-files ready, (tail-ticket, tail-window))
"""
        self.compare_root_file([
            ("need ((as-idle collected, single), job)", "None"),
            ("need ((spent, single), job)", display(Some((101, 41, 20, 20, 2)))),
            ("need ((spent, both), job)", "None"),
            ("interval (allocate ((spent, single), (sources, 19, 27)))", "None"),
            ("interval (allocate ((spent, single), (sources, 20, 25)))", "None"),
            ("interval offer", display(Some((20, 26, 28)))),
            ("need ((ready, single), job)", display(Some((101, 41, 20, 26, 2)))),
            ("select-block (load continued)", plan(20, 3)),
        ], setup)

    def test_sparse_demand(self):
        # Two adjacent logical blocks use descending physical addresses.
        # The last two file bytes are in a hole. No tickets remain.
        view = (*VIEW[:6], 2050, *VIEW[7:])
        data = inode(13, mode=0o100555, size=2050, sectors=4,
                     mapping=leaf((0, 1, 30), (1, 1, 27)))
        setup = self.bind("data", data) + """
complete is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
""" + STORAGE_SOURCE + IDLE_CALLS + """
need is filesystems ext4 program-idle-demand
spent is store (provider, (101, 18, 18, 1024))
no-views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
no-files : List (Int, Int, Int) is Empty
observation is (no-views append (101, 41, file-id), no-files append (101, 41, 2050))
owner is (as-idle spent, observation)
no-bytes : Optional List Int is None
hole is (ticket is Some (6, 101, 41, 2048, 2), bytes is no-bytes)
stored is (ticket is Some (7, 101, 41, 1023, 2), bytes is no-bytes)
zeros is start-read (spent, (hole, Some (41, file-id, 2048, 2)))
short is start-read (spent, (stored, Some (41, file-id, 1023, 2)))
"""
        self.compare_path([
            ("need (owner, ((101, 41), (1023, 2)))", display(Some((101, 41, 18, 18, 4)))),
            ("need (owner, ((101, 41), (2047, 3)))", display(Some((101, 41, 18, 18, 2)))),
            ("need (owner, ((101, 41), (2048, 2)))", display(Some((101, 41, 18, 18, 0)))),
            ("piece (load zeros)", display(Some((view, 2048, bytes(2))))),
            ("select-block (load zeros)", "None"),
            ("absent? short", "true"),
        ], setup, path=b"shell", stop=18, mount=8, follow=True, allowance=40, file_id=view)

    def test_demand(self):
        # TK-DEC-624. Select by both IDs. A single block backs both
        # windows but each read still needs its own bitmap and data.
        self.compare_root_file([
            ("need ((files, both), (primary-id, (0, 64)))", display(Some((101, 41, 18, 20, 2)))),
            ("need ((files, both), (primary-id, (64, 56)))", display(Some((101, 41, 18, 20, 2)))),
            ("need ((files, both), (peer-id, (0, 120)))", display(Some((101, 42, 23, 25, 2)))),
            ("need ((files, both), ((102, 41), (0, 64)))", "None"),
            ("need ((files, both), ((101, 43), (0, 64)))", "None"),
            ("need ((files, both), (primary-id, (64, 57)))", "None"),
            ("need ((files, single), (primary-id, (0, 64)))", "None"),
            ("need ((files, (one-view, both-files)), (primary-id, (0, 64)))", "None"),
            ("need ((as-idle main, single), (peer-id, (0, 64)))", "None"),
            ("need ((as-idle active-file, single), (primary-id, (0, 64)))", "None"),
            ("need ((spent, single), (primary-id, (0, 120)))", display(Some((101, 41, 18, 18, 2)))),
            ("need ((ready, both), (peer-id, (0, 120)))", display(Some((101, 42, 27, 29, 2)))),
            ("select-block (load active-file)", plan(18, 3)),
        ], self.second_search() + RENEW_PAIR + """
need is filesystems ext4 program-idle-demand
ready is replace-both ((files, both), (left, right))
spent is as-idle (store (provider, (101, 18, 18, 1024)))
no-bytes : Optional List Int is None
pending is (ticket is Some (6, 101, 41, 0, 256), bytes is no-bytes)
active-file is start-read (main, (pending, Some (41, file-id, 0, 120)))
""")

    def test_history(self):
        # All three intervals of the main file must remain excluded
        # at a late join, even though its current interval is [30, 34).
        self.compare_root_file([
            ("absent? replaced", "false"),
            ("absent? again", "false"),
            ("select-block (load (start-read (again, (pending, window))))", plan(30, 3)),
            ("versions (joined, both)", display([(101, 41, 120), (101, 42, 120)])),
            ("overlaps", display([False, True, True, False, True, False, True, False])),
            ("changed", display([True] * 8 + [False])),
            *refusals(
                "renew ((reading, single), proposal)",
                "renew ((storage, both), proposal)",
                "renew ((storage, (no-views, one-file)), proposal)",
                "renew ((storage, (one-view, no-files)), proposal)",
                "renew ((replaced, single), proposal)",
                "renew ((again, single), (primary-id, (30, 34), (22, 23)))",
                "renew ((joined, both), (peer-id, (25, 27), (27, 29)))",
                "renew ((joined, both), (primary-id, (30, 34), (26, 28)))",
            ),
        ], STORAGE + START + PAIR + OBSERVE + f"""
primary-id is (101, 41)
peer-id is (101, 42)
proposal is (primary-id, (21, 25), (27, 29))
replaced is renew ((storage, single), proposal)
again is renew ((replaced, single), (primary-id, (27, 29), (30, 34)))
joined is join-files (again, second-store)
answers : List Boolean is Empty
intervals : List (Int, Int) is {display([(18, 21), (20, 22), (24, 25), (25, 27), (28, 29), (29, 30), (33, 34), (34, 36)])}
overlaps is intervals fold answers {{ seen, (low, high) }} seen append (absent? (join-files (store (peer, (101, low, high, 1024)), again)))
edits : List (Int, Int, Int, Int, Int, Int) is {display([
    (102, 41, 21, 25, 27, 29), (101, 42, 21, 25, 27, 29),
    (101, 41, 22, 25, 27, 29), (101, 41, 21, 24, 27, 29),
    (101, 41, 21, 25, 0, 1), (101, 41, 21, 25, 29, 29),
    (101, 41, 21, 25, 29, 27), (101, 41, 21, 25, 17, 19),
    (101, 41, 21, 25, 18, 21),
])}
changed is edits fold answers {{ seen, (object, id, first, stop, low, high) }} seen append (absent? (renew ((storage, single), ((object, id), (first, stop), (low, high)))))
""")

    def test_searches(self):
        # Each proposed grant fits its own search. Check the other
        # lookup too, both at renewal and after a later join.
        self.compare_root_file([
            ("absent? paired", "false"),
            ("absent? held", "false"),
            ("absent? moved", "false"),
            ("versions (swapped, both)", display([(101, 41, 120), (101, 42, 120)])),
            ("absent? retired", "false"),
            *refusals(
                "renew ((paired, both), early)",
                "renew ((paired, both), late)",
                "join-files (retired, other)",
                "join-files (other, retired)",
                "renew ((swapped, both), (peer-id, (25, 27), (18, 19)))",
                "renew ((swapped, both), (primary-id, (27, 29), (23, 24)))",
            ),
        ], self.second_search() + TWO_SEARCHES + """
held is renew ((main, single), late)
retired is renew ((held, single), (primary-id, (22, 23), (27, 29)))
moved is renew ((paired, both), (primary-id, (18, 20), (27, 29)))
swapped is renew ((moved, both), (peer-id, (23, 25), (25, 27)))
""")

    def test_pair(self):
        # TK-DEC-622. Both descriptions name inode 13. Storage order
        # is the reverse of file order. Either proposal can come first.
        versions = display([(101, 41, 120), (101, 42, 120)])
        self.compare_root_file([
            ("idle-versions (ready, both)", versions),
            ("idle-versions (backwards, both)", versions),
            ("select-block (load first-read-back)", plan(25, 3)),
            ("select-block (load second-read-back)", plan(27, 3)),
            ("idle-versions (following, both)", versions),
            *refusals(
                "renew ((restore-files ready, both), (peer-id, (27, 29), (18, 20)))",
                "renew ((restore-files ready, both), (primary-id, (25, 27), (23, 25)))",
                "renew ((restore-files following, both), (peer-id, (31, 33), (25, 26)))",
                "renew ((restore-files following, both), (primary-id, (29, 31), (28, 29)))",
            ),
        ], self.second_search() + RENEW_PAIR + """
ready is replace-both ((files, both), (left, right))
backwards is replace-both ((files, both), (right, left))
following is replace-both ((ready, both), ((primary-id, (25, 27), (29, 31)), (peer-id, (27, 29), (31, 33))))
no-bytes : Optional List Int is None
first-ticket is (ticket is Some (6, 101, 41, 0, 256), bytes is no-bytes)
second-ticket is (ticket is Some (6, 101, 42, 0, 256), bytes is no-bytes)
first-read-back is start-read (restore-files ready, (first-ticket, Some (41, file-id, 0, 120)))
second-read-back is start-read (restore-files backwards, (second-ticket, Some (42, file-id, 0, 120)))
""")

    def test_pair_refusals(self):
        # Replacing 41 twice could succeed as two independent calls.
        # A pair requires both descriptions and exposes no partial result.
        self.compare_root_file([
            *refusals(
                "restore-files (replace-both ((files, both), (left, repeated)))",
                "restore-files (replace-both ((as-idle main, single), (left, repeated)))",
                "restore-files (replace-both ((files, single), (left, right)))",
                "restore-files (replace-both ((files, (both-views, one-file)), (left, right)))",
                "restore-files (replace-both ((files, both), (left, crossed)))",
                "restore-files (replace-both ((files, both), (left, stale)))",
                "restore-files (replace-both ((files, both), (left, overlap)))",
                "restore-files (replace-both ((files, both), (overlap, left)))",
                "restore-files (replace-both ((files, both), (left, early)))",
                "restore-files (replace-both ((files, both), (late, right)))",
            ),
            ("absent? (restore-files (replace-both ((files, both), (left, right))))", "false"),
        ], self.second_search() + RENEW_PAIR + """
repeated is (primary-id, (25, 27), (27, 29))
crossed is ((102, 42), (23, 25), (27, 29))
stale is (peer-id, (24, 25), (27, 29))
overlap is (peer-id, (23, 25), (26, 29))
""")


if __name__ == "__main__":
    unittest.main()
