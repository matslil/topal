"""TK-EXT4-ROOT-SESSION-001. Read and confirm bytes on an invented mount."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_root_load import request
from test_ext4_root_prepare import MEMBER, OPEN, START
from test_ext4_root_session import INSTALLED, PUBLISH, SESSION, SLOT, FirstReadFixture, deliveries


MOUNT = """
pin is filesystems ext4 root-issue-file
file is pin ((lookup4, 7, assigned), file-grant)
describe is filesystems ext4 root-file-backing
outcome is filesystems ext4 root-file-outcome
begin-read is filesystems ext4 root-file-read
read-request is filesystems ext4 root-read-request
read-phase is filesystems ext4 root-read-phase
read-report is filesystems ext4 root-read-return
read-piece is filesystems ext4 root-read-piece
stop-read is filesystems ext4 cancel-root-read
missing-source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
withdrawn is (7, missing-source)
overlap is (7, Some (facts, 12, 25, 1024))
"""

WINDOW = f"""
version is {display(MEMBER)}
call is Some (1, version, 2, 3)
"""

COLLECTION = """
take-piece is filesystems ext4 root-read-collect
reply is filesystems ext4 root-collection-reply
resume is filesystems ext4 root-collection-read
another is filesystems ext4 root-collection-next
"""


class MountedFixture(FirstReadFixture):
    def mounted(self, *, end=23, opening=OPEN, window=WINDOW, unwritten=False, leading_holes=0):
        used = marked({150, *range(186, 193)}, first=129)
        return (self.member_records(25, file_crc=crc32c(used, SEED), opening=opening,
                                    unwritten=unwritten, leading_holes=leading_holes)
                + SESSION + self.bind("used", used) + f"""
lookup0 is issue ((session, assigned, 17, {end}), authorization)
""" + deliveries("lookup", 17) + MOUNT + window + """
ready is begin-read ((file, live), call)
file-map is used concat (ones9 select-index (8 .. 1024))
bitmap-report is (waiting is false, delivered is Some (facts, 21, 44032, 1024, file-map))
""")

    def data(self):
        return self.bind("contents", b"mountEXTRA") + """
payload is contents concat (pad9 select-index (10 .. 1024))
data-report is (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload))
located is read-report ((ready, live), bitmap-report)
offering is read-report ((located, live), data-report)
"""


class Ext4MountedRead(MountedFixture):
    def test_pending_order(self):
        # TK-DEC-833. A mounted directory has a real selection, but an
        # unfinished lookup cannot supply a file order for that volume.
        setup = (START.format(stop=25) + self.records() + self.bind("name", b"hello")
                 + OPEN + SESSION + WINDOW)
        self.compare_read([
            ("pending (opening, live)", request(17, 25600, 1024)),
            ("filesystems ext4 root-file-backing (candidate, live)", "None"),
            ("submitted previous", "None"),
            ("submitted request", "((7, 3, 29, 40), None)"),
            ("budget (successor opening, live)", "Some (21, 25, 1024)"),
        ], setup + """
opening is issue (prefix, authorization)
candidate is filesystems ext4 root-issue-file ((opening, 7, assigned), Some (intent, version))
reading is filesystems ext4 root-file-read ((candidate, live), call)
no-credit : Optional (Int, Int, Int) is None
no-bytes : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
no-tail : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
empty is filesystems ext4 root-read-collect ((reading, live), (no-credit, no-bytes, no-tail))
plan-file is filesystems ext4 root-file-renewal ((empty, live), (call, (7, 3, 29, 40)))
submitted is filesystems ext4 root-file-renewal-order plan-file
""")

    def test_assignment(self):
        self.compare_read([
            ("describe (file, live)", display(Some((1, MEMBER, MEMBER)))),
            ("answer selected", "Some 1"),
            ("hidden selected", "None"),
            ("describe (file, overlap)", "None"),
            ("describe (file, (8, assigned))", "None"),
            ("describe (file, withdrawn)", "None"),
            ("describe (file, (7, Some (facts, 11, 25, 2048)))", "None"),
            ("describe (file, (7, Some (facts, 11, 26, 1024)))", "None"),
            ("read-request (ready, live)", request(21, 44032, 1024)),
            ("read-request (ready, overlap)", "None"),
            ("read-request (begin-read ((file, overlap), call), live)", "None"),
            ("read-request (begin-read ((file, live), Some (2, version, 2, 3)), live)", "None"),
            ("read-request (begin-read ((denied, live), call), live)", "None"),
            ("budget (successor lookup4, live)", "Some (23, 25, 1024)"),
        ], self.mounted() + """
answer is outcome ((file, live), (-40, -20))
hidden is outcome ((file, overlap), (-40, -20))
denied is pin ((lookup4, 7, assigned), permit)
""")

    def test_withdrawal(self):
        self.compare_read([
            ("read-request (delayed, live)", request(21, 44032, 1024)),
            ("read-request (located, live)", request(22, 153600, 1024)),
            ("read-request (located, withdrawn)", "None"),
            ("read-phase (lost, live)", "FileLoadCancelled"),
            ("read-phase (crossed, live)", "FileLoadCancelled"),
            ("read-phase (late, live)", "FileLoadCancelled"),
            ("read-piece (late, live)", "None"),
            ("read-phase (failed, live)", "FileLoadReadFailed"),
            ("read-phase (stop-read failed, live)", "FileLoadReadFailed"),
            ("read-phase (offering, live)", "FileLoadOffering"),
            ("read-piece (offering, live)", display(Some((MEMBER, 2, b"unt")))),
            ("read-piece (offering, overlap)", "None"),
            ("read-piece (stop-read offering, live)", "None"),
            ("read-phase (discarded, live)", "FileLoadCancelled"),
        ], self.mounted() + self.data() + """
delayed is read-report ((ready, live), waiting)
lost is read-report ((delayed, withdrawn), waiting)
crossed is read-report ((located, overlap), data-report)
late is read-report ((crossed, live), data-report)
failed is read-report ((ready, live), failure)
discarded is read-report ((offering, (8, assigned)), waiting)
""")

    def test_exhausted(self):
        self.compare_read([
            ("read-request (ready, live)", request(21, 44032, 1024)),
            ("read-phase (short, live)", "FileLoadUnavailable"),
            ("read-request (short, live)", "None"),
            ("read-piece (short, live)", "None"),
            ("budget (successor lookup4, live)", "Some (22, 25, 1024)"),
        ], self.mounted(end=22) + "short is read-report ((ready, live), bitmap-report)\n")


class Ext4MountedCollection(MountedFixture):
    def test_receipt(self):
        # With no storage tickets left, an unwritten extent still offers
        # zeros. Its receipt must identify this exact description and mount.
        empty = "(None, None, None)"
        self.compare_read([
            ("read-request (ready, live)", "None"),
            ("bytes", display(Some((MEMBER, 2, bytes(3))))),
            ("reply (confirmed, live)", display((Some((1, 2, 3)), Some((MEMBER, 2, bytes(3))), None))),
            ("reply (confirmed, overlap)", empty),
            ("reply (confirmed, withdrawn)", empty),
            ("reply (changed, live)", empty),
            ("reply (other, live)", empty),
            ("reply (lost, live)", empty),
            ("read-phase (resume (lost, live), live)", "FileLoadCancelled"),
            ("read-phase (resume (confirmed, overlap), live)", "FileLoadUnavailable"),
            ("read-phase (finished, live)", "FileLoadComplete"),
            ("reply (take-piece ((finished, live), exact), live)", empty),
            ("read-piece (another ((confirmed, live), prefix-call), live)",
             display(Some((MEMBER, 0, bytes(2))))),
            ("read-piece (another ((confirmed, overlap), prefix-call), live)", "None"),
            ("read-piece (another ((confirmed, live), alien), live)", "None"),
            ("read-piece (another ((lost, live), prefix-call), live)", "None"),
            ("budget (successor lookup4, live)", "Some (21, 25, 1024)"),
        ], self.mounted(end=21, unwritten=True) + COLLECTION + """
bytes is read-piece (ready, live)
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
exact is (Some (1, 2, 3), bytes, no-more)
confirmed is take-piece ((ready, live), exact)
finished is resume (confirmed, live)
wrong-byte is zero concat zero append 1
changed is take-piece ((ready, live), (Some (1, 2, 3), Some (version, 2, wrong-byte), no-more))
other is take-piece ((ready, live), (Some (2, 2, 3), bytes, no-more))
lost is take-piece ((ready, (8, assigned)), exact)
prefix-call is Some (1, version, 0, 2)
alien is Some (2, version, 0, 2)
""")


class Ext4MountedSlot(MountedFixture):
    with_slots = True

    def test_publication(self):
        # Lose the mount between the storage acknowledgement and the
        # descriptor decision. Even a matching copy cannot commit that read.
        window = """
errors is vfs descriptor-arguments link-read-errors ()
lookup-result is outcome ((file, live), (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open proposed
opened is vfs immutable-file range-open-member (limits, describe (file, live))
""" + INSTALLED
        self.compare_read([
            ("vfs descriptors slots-return-value installed", "Some 4"),
            ("reference", "Some (5, 1)"),
            ("call", display(Some((5, MEMBER, 0, 3)))),
            ("transfer", display(Some(b"mou"))),
            ("value accepted", "Some 3"),
            ("provider (invoke (updated accepted, (command, Some 3)))", display(Some((5, MEMBER, 3, 2)))),
            ("vfs immutable-file range-call-transfer changed", "None"),
            ("value rejected", "None"),
            ("provider (invoke (updated rejected, (command, Some 3)))", display(Some((5, MEMBER, 0, 3)))),
        ], self.mounted(opening=SLOT, window=window) + self.data() + COLLECTION + """
piece is vfs immutable-file range-provider-collect (planned, read-piece (offering, live))
feedback is vfs immutable-file range-provider-report piece
stored is take-piece ((offering, live), feedback)
ack is reply (stored, live)
""" + PUBLISH + self.bind("copied", b"mou") + """
changed is vfs immutable-file range-provider-advance (piece, reply (stored, overlap))
exact is confirm (agreed, Some copied)
stale is confirm (changed, Some copied)
accepted is publish ((files, exact), decide (operation, result exact))
rejected is publish ((files, stale), decide (operation, result stale))
""")


class Ext4MountedWindow(MountedFixture):
    def first_hole(self, end):
        # A hole ends at 1024. The next five bytes come from block 150.
        version = (*MEMBER[:6], 1029, *MEMBER[7:])
        window = f"""
version is {display(version)}
call is Some (1, version, 1020, 4)
"""
        return self.mounted(end=end, window=window, leading_holes=1) + COLLECTION + """
need is filesystems ext4 root-collection-budget
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
offered is read-piece (ready, live)
receipt is (Some (1, 1020, 4), offered, no-more)
first-window is take-piece ((ready, live), receipt)
active is (first-window, live)
stored is Some (1, version, 1024, 5)
crossing is Some (1, version, 1023, 2)
hole is Some (1, version, 1023, 1)
"""

    def test_short_tail(self):
        # TK-DEC-825. Ticket 21 could pay for the bitmap alone. The mount
        # keeps tickets 22 through 24 for lookups, outside the file grant.
        self.compare_read([
            ("need (active, hole)", "Some (1, 21, 22, 1024, 0)"),
            ("need (active, crossing)", "Some (1, 21, 22, 1024, 2)"),
            ("need (active, stored)", "Some (1, 21, 22, 1024, 2)"),
            ("need ((first-window, overlap), stored)", "None"),
            ("need (active, Some (2, version, 1024, 5))", "None"),
            ("need (active, Some (1, version, 1024, 6))", "None"),
            ("read-request (another (active, stored), live)", "None"),
            ("read-piece (another (active, crossing), live)", "None"),
            ("read-phase (another (active, hole), live)", "FileLoadOffering"),
            ("budget (successor lookup4, live)", "Some (22, 25, 1024)"),
        ], self.first_hole(22))

    def test_exact_tail(self):
        self.compare_read([
            ("need (active, stored)", "Some (1, 21, 23, 1024, 2)"),
            ("read-request (another (active, stored), live)", request(21, 44032, 1024)),
            ("read-request (another ((first-window, overlap), stored), live)", "None"),
            ("read-phase (another (active, crossing), live)", "FileLoadOffering"),
            ("budget (successor lookup4, live)", "Some (23, 25, 1024)"),
        ], self.first_hole(23))

    def test_fresh_volume(self):
        # TK-DEC-826. Other consumers used [25, 27). The first new
        # ticket is 27, even though the file itself stops at 22.
        cases = [
            ("order funding", "((7, 3, 27, 36), Some (7, 3, 27, 29, 36))"),
            ("order (renew-file (active, (stored, (7, 3, 25, 27))))",
             "((7, 3, 25, 27), Some (7, 3, 25, 27, 27))"),
            ("order (renew-file (active, (hole, supply)))", "((7, 3, 27, 36), None)"),
            ("order (renew-file ((first-window, overlap), (stored, supply)))", "((7, 3, 27, 36), None)"),
            ("allocated-file remaining", "(7, 3, 29, 36)"),
            ("read-request (started, current-file)", request(27, 44032, 1024)),
            ("read-request (started, live)", "None"),
            ("read-request (started, (7, Some (facts, 26, 29, 1024)))", "None"),
            ("read-request (begin-funded ((funding, 8), report), current-file)", "None"),
            ("read-request (begin-funded ((funding, 8), report), (8, replacement))", "None"),
            ("budget (successor lookup4, live)", "Some (22, 25, 1024)"),
        ]
        for supply in ((7, 3, 22, 36), (7, 3, 24, 36), (7, 3, 27, 28),
                       (7, 4, 27, 36), (8, 3, 27, 36)):
            cases.append((f"order (renew-file (active, (stored, {display(supply)})))",
                          display((supply, None))))
        for changed in (
            "previous is missing-source", "previous is Some (facts, 12, 25, 1024)",
            "replacement is missing-source", "replacement is Some (facts, 27, 30, 1024)",
            "replacement is Some (facts, 27, 29, 2048)", "remaining is (7, 3, 28, 36)",
            "remaining is (7, 3, 29, 37)", "receipt is no-receipt",
            "receipt is Some (7, 3, 27, 29, 37)",
        ):
            changed_read = f"begin-funded ((funding, 7), report with ({changed}))"
            cases.append((f"read-request ({changed_read}, current-file)", "None"))
            if changed.startswith("replacement is Some"):
                observed = changed.removeprefix("replacement is ")
                cases.append((f"read-request ({changed_read}, (7, {observed}))", "None"))
        self.compare_read(cases, self.first_hole(22) + """
renew-file is filesystems ext4 root-file-renewal
order is filesystems ext4 root-file-renewal-request
begin-funded is filesystems ext4 root-renewal-read
supply is (7, 3, 27, 36)
funding is renew-file (active, (stored, supply))
allocated-file is drivers block-tickets reserve-on-device (order funding)
replacement is Some (facts, 27, 29, 1024)
current-file is (7, replacement)
no-receipt : Optional (Int, Int, Int, Int, Int) is None
report is (previous is assigned, replacement is replacement,
  remaining is allocated-file remaining, receipt is allocated-file receipt)
started is begin-funded ((funding, 7), report)
""", tickets=True)


if __name__ == "__main__":
    unittest.main()
