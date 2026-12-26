"""TK-EXT4-FILE-LOAD-001. Schedule a VFS window on invented file blocks."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_extents import leaf
from test_ext4_file import plan
from test_ext4_inode import GENERATION, inode
from test_ext4_lookup import LookupComparison


LOAD = """
inspect-target is filesystems ext4 member-target
member is inspect-target ((selected, 17, 256), Some (facts, 17, 11264, 256, object))
load is filesystems ext4 file-load
query is filesystems ext4 file-load-request
resume is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
accept is filesystems ext4 file-load-accept
phase is filesystems ext4 file-load-phase
cancel is filesystems ext4 cancel-file-load
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
no-piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
mask is (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap))
"""

FIRST = """
allocated is resume (initial, mask)
content is (waiting is false, delivered is Some (facts, 19, 30720, 1024, payload))
offered is resume (allocated, content)
"""


def version(length):
    return (*REGION[:4], 13, GENERATION, length, 0o644, 2)


class Ext4FileLoad(LookupComparison):
    def compare_load(self, cases, extra="", *, position=0, amount=5, size=5,
                     mapping=None, blocks=(30,), grant=(18, 20, 1024)):
        if mapping is None:
            mapping = leaf((0, 1, 30))
        record = inode(13, mode=0o100644, size=size, mapping=mapping)
        setup = self.bind("object", record) + LOAD + f"""
version is {display(version(size))}
window is Some (version, {position}, {amount})
grant is {display(grant)}
initial is load ((member, window), grant)
"""
        self.selected(cases, setup + extra, blocks=blocks)

    def test_delivery(self):
        setup = self.bind_block("payload", b"abcdeTAIL" + bytes(1015))
        self.compare_load([
            ("phase initial", "FileLoadWaiting"),
            ("query initial", plan(18, 3)),
            ("query (resume (initial, waiting))", plan(18, 3)),
            ("query allocated", plan(19, 30)),
            ("query (resume (allocated, waiting))", plan(19, 30)),
            ("piece allocated", "None"),
            ("phase offered", "FileLoadOffering"),
            ("query offered", "None"),
            ("piece offered", display(Some((version(5), 0, b"abcde")))),
            ("phase done", "FileLoadComplete"),
            ("query done", "None"),
            ("piece done", "None"),
            ("phase (resume (done, failure))", "FileLoadComplete"),
            ("phase (cancel done)", "FileLoadComplete"),
            ("phase (accept (done, (no-piece, window)))", "FileLoadComplete"),
        ], setup + FIRST + self.bind("copied", b"abcde") + """
done is accept (offered, (Some (version, 0, copied), no-window))
""")

    def test_admission(self):
        stale = (*version(5)[:5], GENERATION + 1, *version(5)[6:])
        self.compare_load([
            ("phase (load ((member, no-window), grant))", "FileLoadUnavailable"),
            ("phase (load ((member, Some (old, 0, 5)), grant))", "FileLoadUnavailable"),
            ("phase (load ((member, Some (version, -1, 1)), grant))", "FileLoadUnavailable"),
            ("phase (load ((member, Some (version, 0, 0)), grant))", "FileLoadUnavailable"),
            ("phase (load ((member, Some (version, 1, 5)), grant))", "FileLoadUnavailable"),
            ("phase (load ((member, window), (17, 20, 1024)))", "FileLoadUnavailable"),
            ("phase (load ((member, window), (18, 20, 1023)))", "FileLoadUnavailable"),
            ("phase (load ((member, window), (18, 18, 1024)))", "FileLoadUnavailable"),
            ("query initial", plan(18, 3)),
            ("phase exhausted", "FileLoadUnavailable"),
            ("query exhausted", "None"),
            ("piece exhausted", "None"),
            ("phase (resume (exhausted, mask))", "FileLoadUnavailable"),
        ], f"old is {display(stale)}\nexhausted is resume (initial, mask)\n",
            grant=(18, 19, 1024))

    def test_reports(self):
        self.compare_load([
            ("phase (resume (initial, failure))", "FileLoadReadFailed"),
            ("phase broken", "FileLoadReadFailed"),
            ("query broken", "None"),
            ("phase (resume (broken, mask))", "FileLoadReadFailed"),
            ("phase (resume (initial, stale))", "FileLoadUnavailable"),
            ("phase (resume (initial, misplaced))", "FileLoadUnavailable"),
            ("phase (resume (initial, wrong-ticket))", "FileLoadUnavailable"),
            ("phase (resume (initial, wrong-count))", "FileLoadUnavailable"),
            ("phase (resume (initial, truncated))", "FileLoadUnavailable"),
            ("phase (accept (initial, (no-piece, no-window)))", "FileLoadUnavailable"),
            ("phase (resume (allocated, mask))", "FileLoadUnavailable"),
            ("phase (resume (allocated, failure))", "FileLoadReadFailed"),
            ("phase stopped", "FileLoadCancelled"),
            ("query stopped", "None"),
            ("phase (resume (stopped, mask))", "FileLoadCancelled"),
            ("piece stopped", "None"),
        ], f"""
broken is resume (initial, (waiting is true, delivered is mask delivered))
older is {display((REGION[0], REGION[1] - 1, *REGION[2:]))}
stale is (waiting is false, delivered is Some (older, 18, 3072, 1024, bitmap))
misplaced is (waiting is false, delivered is Some (facts, 18, 4096, 1024, bitmap))
wrong-ticket is (waiting is false, delivered is Some (facts, 19, 3072, 1024, bitmap))
wrong-count is (waiting is false, delivered is Some (facts, 18, 3072, 1023, bitmap))
truncated is (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap select-index (0 .. 1023)))
allocated is resume (initial, mask)
stopped is cancel allocated
""")

    def test_unallocated(self):
        # A checksummed bitmap without block 30 must never yield a data read.
        self.compare_load([
            ("query initial", plan(18, 3)),
            ("phase refused", "FileLoadUnavailable"),
            ("query refused", "None"),
            ("piece refused", "None"),
        ], "refused is resume (initial, mask)\n", blocks=())

    def test_sparse(self):
        # A hole followed by an unwritten extent needs no block capacity
        # or tickets. Only the VFS may accept the first private piece.
        self.compare_load([
            ("phase initial", "FileLoadOffering"),
            ("query initial", "None"),
            ("piece initial", display(Some((version(1027), 1022, bytes(2))))),
            ("phase (load ((member, window), (0, 1, 0)))", "FileLoadUnavailable"),
            ("phase (load ((member, window), (18, 17, 0)))", "FileLoadUnavailable"),
            ("phase (load ((member, window), (18, 18, -1)))", "FileLoadUnavailable"),
            ("phase second", "FileLoadOffering"),
            ("piece second", display(Some((version(1027), 1024, bytes(3))))),
            ("phase (accept (second, (last, rest)))", "FileLoadUnavailable"),
            ("phase (accept (second, (last, no-window)))", "FileLoadComplete"),
        ], """
rest is Some (version, 1024, 3)
second is accept (initial, (Some (version, 1022, pad0), rest))
last is Some (version, 1024, pad0 append 0)
""", position=1022, amount=5, size=1027, mapping=leaf((1, 0x8001, 30)),
            grant=(18, 18, 0))

    def test_acceptance(self):
        stale = (*version(1027)[:5], GENERATION + 1, *version(1027)[6:])
        self.compare_load([
            ("phase (resume (initial, waiting))", "FileLoadUnavailable"),
            ("phase (accept (initial, (no-piece, rest)))", "FileLoadUnavailable"),
            ("phase (accept (initial, (other-file, rest)))", "FileLoadUnavailable"),
            ("phase (accept (initial, (moved, rest)))", "FileLoadUnavailable"),
            ("phase (accept (initial, (different, rest)))", "FileLoadUnavailable"),
            ("phase (accept (initial, (receipt, no-window)))", "FileLoadUnavailable"),
            ("phase (accept (initial, (receipt, Some (old, 1024, 3))))", "FileLoadUnavailable"),
            ("phase (accept (initial, (receipt, Some (version, 1023, 3))))", "FileLoadUnavailable"),
            ("phase (accept (initial, (receipt, Some (version, 1024, 2))))", "FileLoadUnavailable"),
            ("phase stopped", "FileLoadCancelled"),
            ("piece stopped", "None"),
            ("phase (accept (stopped, (receipt, rest)))", "FileLoadCancelled"),
            ("query (accept (initial, (receipt, rest)))", plan(18, 3)),
        ], f"""
old is {display(stale)}
rest is Some (version, 1024, 3)
receipt is Some (version, 1022, pad0)
other-file is Some (old, 1022, pad0)
moved is Some (version, 1023, pad0)
different is Some (version, 1022, zero append 1)
stopped is cancel initial
""", position=1022, amount=5, size=1027, mapping=leaf((1, 1, 30)))

    def test_collection(self):
        # TK-DEC-549. The first two bytes are in a hole. Confirming
        # them also requires the next allocation read to be schedulable.
        empty = "(None, None, None)"
        self.compare_load([
            ("piece initial", display(Some((version(1027), 1022, bytes(2))))),
            ("query (accept (initial, (head, rest)))", plan(18, 3)),
            ("phase (accept (opened, (head, rest)))", "FileLoadUnavailable"),
            ("answer (take (initial, good))", empty),
            ("answer (take (initial, (missing-key, head, rest)))", empty),
            ("answer (take (opened, (missing-key, head, rest)))", empty),
            ("answer (take (opened, (Some (2, 1022, 5), head, rest)))", empty),
            ("answer (take (opened, (Some (1, 1021, 5), head, rest)))", empty),
            ("answer (take (opened, (Some (1, 1022, 4), head, rest)))", empty),
            ("answer (take (opened, (key, wrong, rest)))", empty),
            ("answer (take (opened, (key, no-piece, rest)))", empty),
            ("answer (take (opened, (key, head, no-window)))", empty),
            ("answer (take (opened, (key, head, Some (version, 1024, 2))))", empty),
            ("phase (after exhausted)", "FileLoadUnavailable"),
            ("answer exhausted", empty),
            ("phase (after cancelled)", "FileLoadCancelled"),
            ("answer cancelled", empty),
            ("answer accepted", display((Some((1, 1022, 5)), Some((version(1027), 1022, bytes(2))),
                                         Some((version(1027), 1024, 3))))),
            ("query reading", plan(18, 3)),
            ("phase (after early)", "FileLoadUnavailable"),
            ("answer early", empty),
            ("phase (after broken)", "FileLoadReadFailed"),
            ("answer broken", empty),
        ], """
intent is (7, Some shell, 1, false, false, true, 0)
picked is filesystems ext4 member-open (member, (Some intent, Some (intent, version)))
start-read is filesystems ext4 open-file-load
expected is Some (1, version, 1022, 5)
opened is start-read ((picked, expected), grant)
short is start-read ((picked, expected), (18, 18, 1024))
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
answer is filesystems ext4 file-collection-reply
missing-key : Optional (Int, Int, Int) is None
key is Some (1, 1022, 5)
head is Some (version, 1022, pad0)
wrong is Some (version, 1022, zero append 1)
rest is Some (version, 1024, 3)
good is (key, head, rest)
exhausted is take (short, good)
cancelled is take (cancel opened, good)
accepted is take (opened, good)
reading is after accepted
early is take (reading, good)
broken is take (resume (reading, failure), good)
""", position=1022, amount=5, size=1027, mapping=leaf((1, 1, 30)))

    def test_series(self):
        # TK-DEC-550. A second request for the same block must start
        # another allocation check with the first unused ticket.
        old = (*version(5)[:5], GENERATION + 1, *version(5)[6:])
        data = self.bind_block("payload", b"abcdeTAIL" + bytes(1015))
        copied = self.bind("prefix-bytes", b"ab") + self.bind("suffix-bytes", b"cde")
        self.compare_load([
            ("query opened", plan(18, 3)),
            ("piece offered", display(Some((version(5), 0, b"ab")))),
            ("phase finished", "FileLoadComplete"),
            ("query finished", "None"),
            ("piece finished", "None"),
            ("phase (again (direct, more))", "FileLoadUnavailable"),
            ("phase (again (cancelled, more))", "FileLoadUnavailable"),
            ("phase (again (incorrect, more))", "FileLoadUnavailable"),
            ("phase (again (repeated, more))", "FileLoadUnavailable"),
            ("phase (again (first-step, absent))", "FileLoadUnavailable"),
            ("phase (again (first-step, Some (2, version, 2, 3)))", "FileLoadUnavailable"),
            ("phase (again (first-step, Some (1, old, 2, 3)))", "FileLoadUnavailable"),
            ("phase (again (first-step, Some (1, version, 2, 4)))", "FileLoadUnavailable"),
            ("phase (again (first-step, Some (1, version, 5, 0)))", "FileLoadUnavailable"),
            ("query (again (first-step, first-window))", plan(20, 3)),
            ("query second", plan(20, 3)),
            ("phase (resume (second, mask))", "FileLoadUnavailable"),
            ("query checked", plan(21, 30)),
            ("phase (resume (checked, content))", "FileLoadUnavailable"),
            ("piece last", display(Some((version(5), 2, b"cde")))),
            ("phase (after final-step)", "FileLoadComplete"),
            ("phase (again (final-step, first-window))", "FileLoadUnavailable"),
        ], data + copied + f"""
old is {display(old)}
intent is (7, Some shell, 1, false, false, true, 0)
picked is filesystems ext4 member-open (member, (Some intent, Some (intent, version)))
first-window is Some (1, version, 0, 2)
more is Some (1, version, 2, 3)
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
opened is filesystems ext4 open-file-load ((picked, first-window), grant)
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
again is filesystems ext4 file-collection-next
content is (waiting is false, delivered is Some (facts, 19, 30720, 1024, payload))
offered is resume (resume (opened, mask), content)
head is Some (version, 0, prefix-bytes)
report is (Some (1, 0, 2), head, no-window)
direct is take (accept (resume (resume (initial, mask), content), (head, no-window)), report)
cancelled is take (cancel offered, report)
incorrect is take (offered, (Some (2, 0, 2), head, no-window))
first-step is take (offered, report)
finished is after first-step
repeated is take (finished, report)
second is again (first-step, more)
checked is resume (second, (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap)))
last is resume (checked, (waiting is false, delivered is Some (facts, 21, 30720, 1024, payload)))
final-step is take (last, (Some (1, 2, 3), Some (version, 2, suffix-bytes), no-window))
""", amount=2, grant=(18, 22, 1024))

    def test_hole_after_last_ticket(self):
        # TK-DEC-621. The bitmap and data use the entire grant. Both
        # readers can still offer the hole after the accepted bytes.
        data = self.bind_block("payload", bytes(1022) + b"ab")
        copied = self.bind("copied", b"ab")
        first = display(Some((version(1027), 1022, b"ab")))
        hole = display(Some((version(1027), 1024, bytes(3))))
        self.compare_load([
            ("query initial", plan(18, 3)),
            ("select-direct (direct, (18, 1024))", plan(18, 3)),
            ("query allocated", plan(19, 30)),
            ("select-direct (mapped, (19, 1024))", plan(19, 30)),
            ("piece offered", first),
            ("view-direct received", first),
            ("phase (accept (offered, (no-piece, rest)))", "FileLoadUnavailable"),
            ("phase second", "FileLoadOffering"),
            ("query second", "None"),
            ("select-direct (following, (20, 1024))", "None"),
            ("piece second", hole),
            ("view-direct following", hole),
            ("phase done", "FileLoadComplete"),
        ], data + copied + FIRST + """
rest is Some (version, 1024, 3)
second is accept (offered, (Some (version, 1022, copied), rest))
done is accept (second, (Some (version, 1024, pad0 append 0), no-window))
select-direct is filesystems ext4 file-request
deliver-direct is filesystems ext4 file-return
view-direct is filesystems ext4 range-piece
direct is filesystems ext4 range-read (member, window)
mapped is deliver-direct ((direct, 18, 1024), mask delivered)
received is deliver-direct ((mapped, 19, 1024), content delivered)
following is filesystems ext4 file-accept (received, (1022, copied))
""", position=1022, amount=5, size=1027)

    def test_two_blocks(self):
        # The second logical block is earlier on disk. A second allocation
        # check uses the next ticket, even on the same group bitmap.
        data = self.bind_block("payload", bytes(1021) + b"XYZ")
        tail = self.bind_block("tail-data", b"HELLO" + bytes(1019))
        copied = self.bind("left-bytes", b"XYZ") + self.bind("right-bytes", b"HELL")
        self.compare_load([
            ("piece offered", display(Some((version(1029), 1021, b"XYZ")))),
            ("query second", plan(20, 3)),
            ("query checked", plan(21, 27)),
            ("piece checked", "None"),
            ("piece last", display(Some((version(1029), 1024, b"HELL")))),
            ("phase done", "FileLoadComplete"),
        ], data + tail + copied + FIRST + """
rest is Some (version, 1024, 4)
second is accept (offered, (Some (version, 1021, left-bytes), rest))
checked is resume (second, (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap)))
last is resume (checked, (waiting is false, delivered is Some (facts, 21, 27648, 1024, tail-data)))
done is accept (last, (Some (version, 1024, right-bytes), no-window))
""", position=1021, amount=7, size=1029, mapping=leaf((0, 1, 30), (1, 1, 27)),
            blocks=(27, 30), grant=(18, 22, 1024))


if __name__ == "__main__":
    unittest.main()
