"""TK-EXT4-COMPONENT-LOAD-001. Schedule an exact search on invented records."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import directory
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, changed, inode
from test_ext4_iteration import HEAD, TAIL, plan
from test_ext4_lookup import MEMBERS, ONE, LookupComparison


LOAD = """
begin is filesystems ext4 component-load
query is filesystems ext4 component-request
accept is filesystems ext4 component-return
phase is filesystems ext4 component-phase
cancel is filesystems ext4 cancel-component
target is filesystems ext4 component-target
miss is filesystems ext4 component-miss
info is filesystems ext4 target-info
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
mask is (waiting is false, delivered is Some (facts, 15, 3072, 1024, bitmap))
"""
START = """
walk is filesystems ext4 root-search (entry, name)
"""
PAGE = """
mapped is accept (initial, mask)
page is (waiting is false, delivered is Some (facts, 16, 25600, 1024, first))
searched is accept (mapped, page)
"""
RECORD = """
receipt is (waiting is false, delivered is Some (facts, 17, 10752, 256, directory))
done is accept (searched, receipt)
"""


def slot(ticket):
    return display(Some((REGION, (ticket, 10752, 256, 1024))))


class Ext4ComponentLoad(LookupComparison):
    show_stages = True

    def compare_load(self, cases, extra="", *, name=b"bin", bits=MEMBERS, stop=18, **fields):
        setup = self.bind("name", name) + LOAD + START
        setup += f"initial is begin (walk, (15, {stop}, 1024))\n" + extra
        self.root_entry(cases, bits=bits, extra=setup, **fields)

    def test_selected(self):
        data = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        summary = (4, 0o40755, 2, 1024, 0x80000, GENERATION)
        self.compare_load([
            ("phase initial", "SearchingDirectory"),
            ("query initial", plan(15, 3)),
            ("query (accept (initial, waiting))", plan(15, 3)),
            ("query mapped", plan(16, 25)),
            ("phase searched", "ReadingComponentInode"),
            ("query searched", slot(17)),
            ("query (accept (searched, waiting))", slot(17)),
            ("info (target searched)", "None"),
            ("phase done", "ComponentReady"),
            ("query done", "None"),
            ("info (target done)", display(Some((b"bin", 11, 4, summary)))),
            ("phase (accept (done, failure))", "ComponentReady"),
            ("phase (accept (done, (waiting is true, delivered is mask delivered)))",
             "ComponentReady"),
            ("phase (cancel done)", "ComponentReady"),
        ], self.bind_block("first", ONE) + PAGE + self.bind("directory", data) + RECORD,
            prefix=marked(USED | {27}))

    def test_admission(self):
        # A listing can request the bitmap but cannot start an exact search.
        self.compare_load([
            ("filesystems ext4 root-walk-read (listing, (15, 1024))", plan(15, 3)),
            ("phase (begin (listing, (15, 18, 1024)))", "ComponentUnavailable"),
            ("phase (begin (walk, (14, 18, 1024)))", "ComponentUnavailable"),
            ("phase (begin (walk, (15, 15, 1024)))", "ComponentUnavailable"),
            ("phase (begin (walk, (15, 18, 1023)))", "ComponentUnavailable"),
            ("phase initial", "SearchingDirectory"),
            ("phase stopped", "ComponentCancelled"),
            ("query stopped", "None"),
            ("phase (accept (stopped, mask))", "ComponentCancelled"),
            ("info (target stopped)", "None"),
            ("filesystems ext4 root-walk-failed? (miss stopped)", "true"),
        ], """
listing is filesystems ext4 root-walk entry
stopped is cancel initial
""", compatible=0x1C)

    def test_wrong_inode(self):
        # Correct position, size and ticket, but the record is sealed
        # for another allocated inode. It cannot supply a target or miss.
        data = inode(13, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        self.compare_load([
            ("query searched", slot(17)),
            ("phase done", "ComponentUnavailable"),
            ("query done", "None"),
            ("info (target done)", "None"),
            ("filesystems ext4 root-walk-failed? (miss done)", "true"),
            ("phase (accept (cancel searched, receipt))", "ComponentCancelled"),
        ], self.bind_block("first", ONE) + PAGE + self.bind("directory", data) + RECORD,
            prefix=marked(USED | {27}))

    def test_reports(self):
        # Identical bytes with a different identity must not advance the walk.
        self.compare_load([
            ("phase (accept (initial, failure))", "ComponentReadFailed"),
            ("phase (accept (initial, contradictory))", "ComponentReadFailed"),
            ("phase stale", "ComponentUnavailable"),
            ("phase (accept (stale, mask))", "ComponentUnavailable"),
            ("query stale", "None"),
            ("phase (accept (initial, moved))", "ComponentUnavailable"),
            ("phase (accept (initial, shorter))", "ComponentUnavailable"),
            ("phase (accept (initial, truncated))", "ComponentUnavailable"),
            ("phase (accept (initial, later))", "ComponentUnavailable"),
        ], f"""
contradictory is (waiting is true, delivered is mask delivered)
other is {display((REGION[0], REGION[1] + 1, *REGION[2:]))}
stale is accept (initial, (waiting is false, delivered is Some (other, 15, 3072, 1024, bitmap)))
moved is (waiting is false, delivered is Some (facts, 15, 4096, 1024, bitmap))
shorter is (waiting is false, delivered is Some (facts, 15, 3072, 1023, bitmap))
truncated is (waiting is false, delivered is Some (facts, 15, 3072, 1024, bitmap select-index (0 .. 1023)))
later is (waiting is false, delivered is Some (facts, 16, 3072, 1024, bitmap))
""")

    def test_missing(self):
        # Ticket 17 is outside the grant. A miss needs no inode read.
        path = b"Bin/shell"
        request = (7, Some(path), 9, False, False, False, 0)
        view = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        self.compare_load([
            ("phase searched", "ComponentMissing"),
            ("query searched", "None"),
            ("info (target searched)", "None"),
            ("missed (miss searched)", "None"),
            ("phase delegated", "ComponentMissing"),
            ("missed (miss delegated)", display(Some(request))),
            ("missed (miss progress)", "None"),
            ("phase (begin (miss delegated, (17, 18, 1024)))", "ComponentUnavailable"),
            ("phase (accept (delegated, failure))", "ComponentMissing"),
        ], self.bind_block("first", ONE) + PAGE + self.bind("path", path) + f"""
missed is filesystems ext4 missed-open
q is (7, Some path, 9, false, false, false, 0)
opening is filesystems ext4 open-root (entry, (Some q, Some (q, {display(view)})))
progress is accept (begin (opening, (15, 17, 1024)), mask)
delegated is accept (progress, page)
""", name=b"Bin", stop=17)

    def test_exhausted(self):
        # The same two tickets suffice to finish the directory, but
        # cannot authorize the third read required to verify a hit.
        self.compare_load([
            ("query mapped", plan(16, 25)),
            ("phase searched", "ComponentUnavailable"),
            ("query searched", "None"),
            ("info (target searched)", "None"),
            ("filesystems ext4 root-walk-failed? (miss searched)", "true"),
        ], self.bind_block("first", ONE) + PAGE, stop=17)

    def test_two_blocks(self):
        # The first block already has the name. The second still needs
        # a fresh bitmap check and a valid final directory checksum.
        root = inode(mapping=leaf((0, 1, 25), (1, 1, 29)), size=2048, sectors=4)
        self.compare_load([
            ("phase searched", "SearchingDirectory"),
            ("query searched", plan(17, 3)),
            ("query last", plan(18, 29)),
            ("phase complete", "ReadingComponentInode"),
            ("query complete", slot(19)),
            ("phase failed", "ComponentUnavailable"),
            ("query failed", "None"),
            ("filesystems ext4 root-walk-failed? (miss failed)", "true"),
        ], self.bind_block("first", HEAD) + PAGE + self.bind_block("second", TAIL)
            + self.bind_block("damaged", changed(TAIL, -1)) + """
last is accept (searched, (waiting is false, delivered is Some (facts, 17, 3072, 1024, bitmap)))
complete is accept (last, (waiting is false, delivered is Some (facts, 18, 29696, 1024, second)))
failed is accept (last, (waiting is false, delivered is Some (facts, 18, 29696, 1024, damaged)))
""", stop=20, root=root, prefix=marked(USED | {29}))

    def test_child(self):
        folder = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        file = inode(13, mode=0o100644, size=5, sectors=2, mapping=leaf((0, 1, 30)))
        view = (*REGION[:4], 11, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, 5, 0o644, 2)
        setup = (self.bind_block("first", ONE) + PAGE + self.bind("directory", folder) + RECORD
                 + self.bind("shell", b"shell") + self.bind_block("second", directory())
                 + self.bind("item-data", file))
        self.compare_load([
            ("phase (begin (next, (17, 21, 1024)))", "ComponentUnavailable"),
            ("query child", plan(18, 3)),
            ("query checked", plan(19, 27)),
            ("query found", display(Some((REGION, (20, 11264, 256, 1024))))),
            ("phase complete", "ComponentReady"),
            ("filesystems ext4 target-path object", display(Some(b"bin/shell"))),
            ("filesystems ext4 member-view object", display(Some(version))),
        ], setup + f"""
next is filesystems ext4 member-search (target done, (Some {display(view)}, shell))
child is begin (next, (18, 21, 1024))
checked is accept (child, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
found is accept (checked, (waiting is false, delivered is Some (facts, 19, 27648, 1024, second)))
complete is accept (found, (waiting is false, delivered is Some (facts, 20, 11264, 256, item-data)))
object is target complete
""", prefix=marked(USED | {27, 30}))


if __name__ == "__main__":
    unittest.main()
