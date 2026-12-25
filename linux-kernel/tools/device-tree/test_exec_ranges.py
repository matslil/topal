"""TK-LINUX-ELF-PRIVATE-IMAGE-001. Private text pages through a proposed x86-64 entry."""

import unittest

from auxiliary_records import CALLER, GROUP
from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL
from test_elf_pages import IMAGE, IMAGE_READER
from test_elf_session import CONTENT, FILE_INPUTS
from test_elf_stack import FILENAME, auxiliary
from test_exec_commit import DROP, MARKED, NEW, ORIGINAL
from test_exec_image import DESCRIPTORS, LIBRARIES, NO_ENTRY, PLANS, PREPARED, PROPOSAL, SOURCE
from test_exec_loaded import COPY, KEY, READY
from test_immutable_file import FILE
from test_loaded_commit import PREPARE, PUBLISH
from test_program_ranges import CLOSED, READERS
from test_range_main import BACKING
from test_range_retention import PEER
from test_stack_load import OPERATIONS, bind_observation
from test_stack_pages import expected_pages


NO_IMAGE = "NoPrivateImage"
FIRST = (*BACKING[:6], 32768, *BACKING[7:])
SECOND = (*PEER[:6], 4096, *PEER[7:])
PATH = FILENAME[:-1]
LINK = b"/lib/ld"
PIN = f"""
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
primary is {display(FIRST)}
secondary is {display(SECOND)}
submitted : List Int is {display(PATH)}
loader : List Int is {display(LINK)}
demo : List Int is {display(b"demo")}
ld : List Int is {display(b"ld")}
primary-query is (7, demo, true, 40)
secondary-query is (9, ld, true, 40)
times is (0, 0, 0, 0, 0, 0)
main-stat is Some (primary-query, 8, primary, (10, 11, 1024, 64), times)
peer-stat is Some (secondary-query, 8, secondary, (10, 11, 1024, 8), times)
member is pin (main-stat, Some (Some (31, 7, submitted), primary-query, 8, primary, 8))
other-member is pin (peer-stat, Some (Some (8, 41, loader), secondary-query, 8, secondary, 5))
main-grant is Some ({display(SOURCE)}, submitted, 8, 32768, 493, 41)
allowed is Some (8, 41, loader, 5, 4096, 365, 42)
grant is (confirmed is main-grant, query is primary-query, view is primary, maximum is 65536, capacity is 256)
other-grant is (confirmed is allowed, query is secondary-query, view is secondary, maximum is 65536, capacity is 256)
original-file is acquire ((member, main-grant), grant)
readers is both-files ((original-file, other-member, allowed), other-grant)
pinned is keys readers
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
"""
# The format owner supplies the admitted versions and numeric rows.
# Current versions come from the VFS readers. The provider supplies text.
PADDING = "pad2 is zeros\n" + "".join(
    f"pad{2 * size} is pad{size} concat pad{size}\n" for size in (2**i for i in range(1, 12))
)
PRIVATE = """
observe is startup exec request-owners
approval is (main is main-grant, retained is allowed, versions is inputs versions)
admitted is (program, approval)
fresh is Some (31, 8)
live is observe (admitted, (pinned, original, fresh))
busy is unused append (32768, 36864)
space-offer is space with (occupied is busy)
reserved is joint (inputs, space-offer)
session is begin-image ((reserved, copied), (live, 11, 16, 256, 4))
first-read is read-image (session, live)
front is dispatch-read ((readers, 256), first-read)
left is Some (primary, 0, block concat block)
right is Some (primary, 128, (block concat chunk32) concat eight)
start is Some (41, 0, 232)
more is Some (primary, 128, 104)
partial is confirm-read ((front, left), (start, left, more))
whole is confirm-read ((partial, right), (start, right, done))
first-live is observe (admitted, (keys whole, original, fresh))
first-blank is ((31, 8, 11, 12288), pad4096)
first-piece is stage-image ((session, first-live), (answer-read whole, first-blank))
first-page is body concat (pad4096 select-index (232 .. 4096))
first-reply is ((31, 8, 11, 12288), (11, 8, 41, 0, 0, 232, false), (12288, 4096, 0, 4), first-page)
after-a is confirm-image ((first-piece, first-live), ((31, 8, 11, 0), Some first-reply))
main-tail is stop-read whole
second-live is observe (admitted, (keys main-tail, original, fresh))
second-blank is ((31, 8, 12, 20480), pad4096)
second-piece is zero-image ((after-a, second-live), second-blank)
second-reply is ((31, 8, 12, 20480), (12, 8, 41, 2, 0, 2, true), (20480, 4096, 1, 5), pad4096)
after-b is confirm-image ((second-piece, second-live), ((31, 8, 11, 1), Some second-reply))
third-read is read-image (after-b, observe (admitted, (keys main-tail, original, fresh)))
peer-window is dispatch-read ((main-tail, 256), third-read)
text is (empty append 111) append 107
source is Some (secondary, 0, text)
short is confirm-read ((peer-window, source), (Some (42, 0, 2), source, done))
third-live is observe (admitted, (keys short, original, fresh))
third-blank is ((31, 8, 13, 28672), pad4096)
third-piece is stage-image ((after-b, third-live), (answer-read short, third-blank))
other-page is ok concat (pad4096 select-index (2 .. 4096))
third-reply is ((31, 8, 13, 28672), (13, 5, 42, 0, 0, 2, false), (28672, 4096, 0, 5), other-page)
after-c is confirm-image ((third-piece, third-live), ((31, 8, 11, 2), Some third-reply))
peer-tail is stop-read short
fourth-live is observe (admitted, (keys peer-tail, original, fresh))
retained is ((31, 8, 13, 28672), other-page)
fourth-piece is zero-image ((after-c, fourth-live), retained)
fourth-reply is ((31, 8, 13, 28672), (14, 5, 42, 0, 2, 2, true), (28672, 4096, 2, 5), other-page)
after-d is confirm-image ((fourth-piece, fourth-live), ((31, 8, 11, 2), Some fourth-reply))
last-readers is peer-tail
final-live is observe (admitted, (keys last-readers, original, fresh))
"""
INVENTORY = """
empty-set : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
header-row is (8, 41, 0, 0, 232, 232, 12288, 4096, 4)
zero-row is (8, 41, 2, 4097, 0, 2, 20481, 4096, 5)
other-row is (5, 42, 0, 0, 2, 4, 28672, 4096, 5)
main-rows is (empty-set append header-row) append zero-row
all-rows is main-rows append other-row
last-key is (31, 8, 13, 28672)
first-slot is ((31, 8, 11, 12288), 11, first-page)
middle-slot is ((31, 8, 12, 20480), 12, pad4096)
last-slot is (last-key, 14, other-page)
main-slots is empty-slots append first-slot append middle-slot
snapshots is main-slots append last-slot
held is (receipt is Some (last-key, 14, 65040, 65536), rows is all-rows, pages is snapshots)
deliver-image is policy elf-loads private-image-delivery
step is policy elf-loads private-image-step
delivery is deliver-image ((after-d, final-live), held)
loaded is delivery loaded
"""
PROGRAM = COPY + FILE_INPUTS + CONTENT + READERS + IMAGE + IMAGE_READER + PIN + PADDING + PRIVATE + INVENTORY
STORAGE = """
earlier is held with (receipt is Some (last-key, 13, 65040, 65536))
before-tail is main-slots append (last-key, 13, other-page)
pending-files is deliver-image ((after-c, third-live), earlier with (pages is before-tail))
incomplete is pending-files loaded
old-files is deliver-image ((after-d, final-live), earlier)
outdated is old-files loaded
refreshed is deliver-image ((after-d, observe (admitted, (keys last-readers, original, fresh))), held)
latest is refreshed loaded
changed-text is (first-page select-index (1 .. 4096)) prepend 0
changed-first is ((31, 8, 11, 12288), 11, changed-text)
changed-slots is empty-slots append changed-first append middle-slot append last-slot
changed-files is deliver-image ((after-d, final-live), held with (pages is changed-slots))
damaged-main is changed-files loaded
"""


class ExecRanges(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup="", *, publication=False):
        calls, expected = zip(*cases, strict=True)
        preparation = "" if publication else READY
        body = PROGRAM + preparation + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOOT, *PLANS, DESCRIPTORS, FILE] if publication else [*PLANS, FILE]
        self.compare_text(body, LIBRARIES + VFS_LIBRARY, modules,
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_slot_words(self):
        self.compare_words(False)

    def test_transfer(self):
        self.compare_words(True)

    def compare_words(self, rights):
        # TK-DEC-649. Real target width, including an interpreter page
        # whose zero tail has its own ticket but no byte changes.
        empty = bytes(4096)
        main = (b"abcdefgh" * 29).ljust(4096, b"\0")
        peer = b"ok".ljust(4096, b"\0")
        cases = []
        for i, (name, slot, base, old, new) in enumerate((
                ("first", 0, 12288, empty, main), ("second", 1, 20480, empty, empty),
                ("third", 2, 28672, empty, peer), ("fourth", 2, 28672, peer, peer))):
            facts = (31, 8, 11, slot, 11 + slot, base, 4095, 11 + i)
            words = [(j, int.from_bytes(old[j:j + 8], "little"),
                      int.from_bytes(new[j:j + 8], "little")) for j in range(0, 4096, 8)]
            header = (facts, (True, False, i != 0)) if rights else facts
            cases.append((f"slot-words ({name}-piece, {name}-live)", display((Some(header), words))))
        action = "private-image-transfer" if rights else "private-image-words"
        self.compare_rows(cases + [
            ("slot-words (first-piece, expired)", "(None, Empty)"),
            ("slot-words (fourth-piece, expired)", "(None, Empty)"),
            ("delivery storage", display(Some((31, 8, 11, 3)))),
        ], f"""
slot-words is policy elf-loads {action}
expired is final-live with (files is main-key)
""")

    def test_delivery(self):
        self.compare_rows([
            ("pinned main", display(Some((SOURCE, PATH, 8, 32768, 493, 41)))),
            ("pinned retained", display(Some((8, 41, LINK, 5, 4096, 365, 42)))),
            ("step (session, live)", "ReadImageFile"),
            ("first-read files", display([(8, 41, 32768), (5, 42, 4096)])),
            ("first-read ticket", display(Some((11, 8, 41, 0, 232)))),
            ("ask-read front", display(Some((41, FIRST, 0, 232)))),
            ("stage-image ((session, live), (answer-read partial, first-blank))", NO_IMAGE),
            ("step (first-piece, first-live)", "ObserveImagePage"),
            ("matches? (offer-image (first-piece, first-live), first-reply)", "true"),
            ("step (after-a, second-live)", "FillImageZeros"),
            ("ask-read main-tail", "None"),
            ("step (second-piece, second-live)", "ObserveImagePage"),
            ("matches? (offer-image (second-piece, second-live), second-reply)", "true"),
            ("step (after-b, third-live)", "ReadImageFile"),
            ("third-read files", display([(8, 41, 32768), (5, 42, 4096)])),
            ("third-read ticket", display(Some((13, 5, 42, 0, 2)))),
            ("ask-read peer-window", display(Some((42, SECOND, 0, 2)))),
            ("step (third-piece, third-live)", "ObserveImagePage"),
            ("matches? (offer-image (third-piece, third-live), third-reply)", "true"),
            ("step (after-c, fourth-live)", "FillImageZeros"),
            ("ask-read peer-tail", "None"),
            ("step (fourth-piece, fourth-live)", "ObserveImagePage"),
            ("matches? (offer-image (fourth-piece, fourth-live), fourth-reply)", "true"),
            ("matches? (offer-image (fourth-piece, fourth-live), third-reply)", "false"),
            ("step (after-d, final-live)", "ObserveImageStorage"),
            ("slot-image (first-piece, first-live)", display(Some((31, 8, 11, 0)))),
            ("slot-image (second-piece, second-live)", display(Some((31, 8, 11, 1)))),
            ("slot-image (third-piece, third-live)", display(Some((31, 8, 11, 2)))),
            ("slot-image (fourth-piece, fourth-live)", display(Some((31, 8, 11, 2)))),
            ("loaded proposal", display(PROPOSAL)),
            ("delivery supply", display(Some((31, 8, 4096, 15, 16, 1)))),
            ("delivery storage", display(Some((31, 8, 11, 3)))),
            ("delivery files", display([(8, 41, 32768), (5, 42, 4096)])),
            ("delivery rows", display([
                (8, 41, 0, 0, 232, 232, 12288, 4096, 4),
                (8, 41, 2, 4097, 0, 2, 20481, 4096, 5),
                (5, 42, 0, 0, 2, 4, 28672, 4096, 5),
            ])),
            ("ready", PREPARED),
            ("key-of ready", display(KEY)),
            ("close-files last-readers", CLOSED),
        ], """
matches? is fn (
  offer : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int),
  expected : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int)
) -> Boolean
  offer
    None then false
    Some fields then fields = expected
""")

    def test_failed(self):
        # Only NoPrivateImage reports ImageDiscarded. Inspect the
        # action without rendering each complete image union.
        attempts = [
            "stage-image ((after-b, live), (answer-read whole, third-blank))",
            "stage-image ((after-b, live), (answer-read refused, third-blank))",
            "stage-image ((after-b, live), (answer-read cancelled, third-blank))",
            "zero-image ((after-c, live), third-blank)",
            "zero-image ((after-c, live), renamed)",
            "zero-image ((after-c, retired), retained)",
            "confirm-image ((fourth-piece, retired), ((31, 8, 11, 2), Some fourth-reply))",
            "confirm-image ((fourth-piece, fourth-live), ((31, 8, 11, 3), Some fourth-reply))",
        ]
        self.compare_rows([
            *((f"step ({attempt}, live)", "ImageDiscarded") for attempt in attempts),
            ("step (after-c, retired)", "ImageUnavailable"),
            ("step (fourth-piece, retired)", "ImageUnavailable"),
            ("step (after-d, retired)", "ImageUnavailable"),
            ("step (after-d, final-live)", "ObserveImageStorage"),
            ("no-work part", "None"),
            ("no-work read", "None"),
            ("offer-image (fourth-piece, retired)", "None"),
            ("bad", NO_IMAGE),
            ("step (bad, live)", "ImageDiscarded"),
            ("revoked proposal", "None"),
            ("expired supply", "None"),
            ("begin-stack (make-plan ((program, expired), machine-report))", "NoStackLoad"),
            ("invalid proposal", "None"),
            ("stage ((program, invalid), machine-report)", NO_ENTRY),
            ("stage ((program, damaged), machine-report)", NO_ENTRY),
            ("stage ((program, pending), machine-report)", NO_ENTRY),
            ("close-files refused", CLOSED),
            ("key-of ready", display(KEY)),
        ], OPERATIONS + """
refused is confirm-read ((peer-window, source), (Some (41, 0, 2), source, done))
cancelled is stop-read short
renamed is ((31, 8, 14, 28672), other-page)
wrong is Some ((31, 8, 13, 28672), (13, 5, 42, 0, 0, 2, false), (28672, 4096, 0, 5), pad4096)
bad is confirm-image ((third-piece, live), ((31, 8, 11, 2), wrong))
invalid is check-image ((bad, live), held)
dirty is (other-page select-index (0 .. 4095)) append 1
changed is Some ((31, 8, 13, 28672), (14, 5, 42, 0, 2, 2, true), (28672, 4096, 2, 5), dirty)
damaged is check-image ((confirm-image ((fourth-piece, live), ((31, 8, 11, 2), changed)), live), held)
pending is check-image ((after-c, live), held)
released is closed-keys (close-files peer-tail)
retired is observe (admitted, (released, original, fresh))
no-work is next-image (after-c, retired)
expired is deliver-image ((after-d, retired), held)
revoked is expired loaded
""")

    def test_storage(self):
        self.compare_rows([
            ("latest proposal", display(PROPOSAL)),
            ("refreshed supply", display(Some((31, 8, 4096, 15, 16, 1)))),
            ("changed-files supply", "None"),
            ("key-of (stage ((program, latest), machine-report))", display(KEY)),
            ("stage ((program, incomplete), machine-report)", NO_ENTRY),
            ("stage ((program, outdated), machine-report)", NO_ENTRY),
            ("stage ((program, lost), machine-report)", NO_ENTRY),
            ("stage ((program, switched), machine-report)", NO_ENTRY),
            ("stage ((program, altered), machine-report)", NO_ENTRY),
            ("stage ((program, replaced), machine-report)", NO_ENTRY),
            ("stage ((program, stale), machine-report)", NO_ENTRY),
            ("stage ((program, damaged-main), machine-report)", NO_ENTRY),
            ("stage ((program, damaged-zero), machine-report)", NO_ENTRY),
            ("stage ((program, missed-tail), machine-report)", NO_ENTRY),
            ("stage ((program, exchanged), machine-report)", NO_ENTRY),
        ], STORAGE + """
without-zero is (empty-set append header-row) append other-row
reversed is ((empty-set append other-row) append header-row) append zero-row
changed is (8, 41, 0, 0, 232, 232, 12288, 4096, 5)
different is ((empty-set append changed) append zero-row) append other-row
lost is check-image ((after-d, final-live), held with (rows is without-zero))
switched is check-image ((after-d, final-live), held with (rows is reversed))
altered is check-image ((after-d, final-live), held with (rows is different))
replaced is check-image ((after-d, final-live), held with (receipt is Some ((31, 8, 14, 28672), 14, 65040, 65536)))
stale is check-image ((after-d, live with (files is main-key)), held)
changed-zero is ((31, 8, 12, 20480), 12, (pad4096 select-index (0 .. 4095)) append 1)
dirty-slots is empty-slots append first-slot append changed-zero append last-slot
swapped is empty-slots append middle-slot append first-slot append last-slot
damaged-zero is check-image ((after-d, final-live), held with (pages is dirty-slots))
missed-tail is check-image ((after-d, final-live), held with (pages is before-tail))
exchanged is check-image ((after-d, final-live), held with (pages is swapped))
""")

    def test_publication(self):
        bindings = [STORAGE, OPERATIONS, """
original-plan is make-plan ((program, delivery), machine-report)
ready is plan-entry original-plan
current is make-plan ((program, refreshed), machine-report)
""", PREPARE]
        first, stop, memory = expected_pages(0, 0)
        self.assertEqual((first, stop), (61440, 65536))
        observed = bind_observation(self, "stack", bytes(memory), bindings)
        bindings.append(f"""
stack-key is (31, 8, 15, 61440)
stack-start is begin-stack original-plan
candidate is write-stack ((stack-start, current), (stack-key, pad4096))
stack-copy is {observed}
confirmed is accept-stack ((candidate, current), ((31, 8, 11, 3), stack-key, stack-copy))
empty-stack : List ((Int, Int, Int, Int), List Int) is Empty
empty-access : List (Int, Int, Boolean, Boolean, Boolean) is Empty
header-access is (12288, 16384, true, false, false)
zero-access is (20480, 24576, true, false, true)
loader-access is (28672, 32768, true, false, true)
stack-access is (61440, 65536, true, true, false)
file-access is empty-access append header-access append zero-access append loader-access
observed-access is file-access append stack-access
no-runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
header-run is no-runs append (31, 8, 11, 0, 12288, 16384, true, false, false)
main-runs is header-run append (31, 8, 11, 1, 20480, 24576, true, false, true)
file-runs is main-runs append (31, 8, 11, 2, 28672, 32768, true, false, true)
reserved-runs is file-runs append (31, 8, 11, 3, 61440, 65536, true, true, false)
stack-report is (last is Some stack-key, pages is empty-stack append (stack-key, stack-copy), access is observed-access, runs is reserved-runs)
approved is approve-stack ((confirmed, current), (stack-report, received))
""")
        self.compare_rows([
            ("ask-stack (stack-start, current)", display(Some((31, 8, 15, 61440)))),
            ("slot-stack (candidate, current)", display(Some((31, 8, 11, 3)))),
            ("accept-stack ((candidate, current), ((31, 8, 11, 2), stack-key, stack-copy))", "NoStackLoad"),
            ("expected-access (stack-start, current)", "Empty"),
            ("expected-access (confirmed, current)", display([
                (12288, 16384, True, False, False), (20480, 24576, True, False, True),
                (28672, 32768, True, False, True), (61440, 65536, True, True, False),
            ])),
            ("approved", display(KEY)),
            ("slot-decision", "None"),
            ("answer slot-plan", "OwnerMismatch"),
            ("visible (after slot-result)", display(ORIGINAL)),
            ("entry (table slot-plan, 0)", display(MARKED)),
            ("drops slot-plan", "Empty"),
            ("backing (authorize (selected, (visible (after slot-result), access, published)))", "None"),
            ("access-decision", "None"),
            ("answer access-plan", "OwnerMismatch"),
            ("visible (after access-result)", display(ORIGINAL)),
            ("entry (table access-plan, 0)", display(MARKED)),
            ("drops access-plan", "Empty"),
            ("backing (authorize (selected, (visible (after access-result), access, published)))", "None"),
            ("begin-stack changed-entry", "NoStackLoad"),
            ("ask-stack (stack-start, changed-entry)", "None"),
            ("ask-stack (stack-start, crossed)", "None"),
            ("ask-stack (stack-start, no-entry)", "None"),
            ("key-of (plan-entry crossed)", display(KEY)),
            ("key-of (plan-entry changed-layout)", display(KEY)),
            ("ask-stack (stack-start, changed-layout)", "None"),
            ("layout-decision", "None"),
            ("answer layout-plan", "OwnerMismatch"),
            ("visible (after layout-result)", display(ORIGINAL)),
            ("entry (table layout-plan, 0)", display(MARKED)),
            ("drops layout-plan", "Empty"),
            ("backing (authorize (selected, (visible (after layout-result), access, published)))", "None"),
            ("key-of (plan-entry no-entry)", "None"),
            ("drops filtered", display(DROP)),
            ("visible waiting", "None"),
            ("visible running", display(NEW)),
            ("backing (authorize (selected, (visible waiting, access, published)))", "None"),
            ("backing (authorize (selected, (active, access, published)))",
             display(Some((5, 72, auxiliary(FULL))))),
            ("answer kept", "OwnerMismatch"),
            ("visible (after refusal)", display(ORIGINAL)),
            ("entry (table kept, 0)", display(MARKED)),
            ("drops kept", "Empty"),
            ("answer old-plan", "OwnerMismatch"),
            ("visible (after old-result)", display(ORIGINAL)),
            ("entry (table old-plan, 0)", display(MARKED)),
            ("drops old-plan", "Empty"),
            ("answer changed-plan", "OwnerMismatch"),
            ("visible (after changed-result)", display(ORIGINAL)),
            ("entry (table changed-plan, 0)", display(MARKED)),
            ("drops changed-plan", "Empty"),
            ("backing (authorize (selected, (visible (after changed-result), access, published)))", "None"),
            ("answer bad-plan", "OwnerMismatch"),
            ("visible (after bad-result)", display(ORIGINAL)),
            ("entry (table bad-plan, 0)", display(MARKED)),
            ("drops bad-plan", "Empty"),
            ("backing (authorize (selected, (visible (after bad-result), access, published)))", "None"),
            ("late-decision", "None"),
            ("answer late-plan", "OwnerMismatch"),
            ("visible (after late-result)", display(ORIGINAL)),
            ("entry (table late-plan, 0)", display(MARKED)),
            ("drops late-plan", "Empty"),
            ("backing (authorize (selected, (visible (after late-result), access, published)))", "None"),
            ("answer crossed-plan", "OwnerMismatch"),
            ("visible (after crossed-result)", display(ORIGINAL)),
            ("entry (table crossed-plan, 0)", display(MARKED)),
            ("drops crossed-plan", "Empty"),
            ("backing (authorize (selected, (visible (after crossed-result), access, published)))", "None"),
            ("answer lost-plan", "OwnerMismatch"),
            ("visible (after lost-result)", display(ORIGINAL)),
            ("entry (table lost-plan, 0)", display(MARKED)),
            ("drops lost-plan", "Empty"),
            ("backing (authorize (selected, (visible (after lost-result), access, published)))", "None"),
            ("close-files last-readers", CLOSED),
        ], "\n".join(bindings) + PUBLISH + CALLER + f"""
access is Some ({display(GROUP)}, (31, 8, 72, true))
active is visible running
published is retain (ready, active)
reused-slot is file-runs append (31, 8, 11, 2, 61440, 65536, true, true, false)
slot-decision is approve-stack ((confirmed, current), (stack-report with (runs is reused-slot), received))
slot-result is finish (before, (change, closed, slot-decision))
slot-plan is plan slot-result
executable-stack is file-access append (61440, 65536, true, true, true)
wrong-access is stack-report with (access is executable-stack)
access-decision is approve-stack ((confirmed, current), (wrong-access, received))
access-result is finish (before, (change, closed, access-decision))
access-plan is plan access-result
early is make-plan ((program, pending-files), machine-report)
denied is approve-stack ((confirmed, early), (stack-report, received))
refusal is finish (before, (change, closed, denied))
kept is plan refusal
old-entry is make-plan ((program, old-files), machine-report)
old-decision is approve-stack ((confirmed, old-entry), (stack-report, received))
old-result is finish (before, (change, closed, old-decision))
old-plan is plan old-result
changed-entry is make-plan ((program, changed-files), machine-report)
changed-decision is approve-stack ((confirmed, changed-entry), (stack-report, received))
changed-result is finish (before, (change, closed, changed-decision))
changed-plan is plan changed-result
dirty is (stack-copy select-index (0 .. 4095)) append 1
bad-stack is accept-stack ((candidate, current), ((31, 8, 11, 3), stack-key, dirty))
bad-decision is approve-stack ((bad-stack, current), (stack-report, received))
bad-result is finish (before, (change, closed, bad-decision))
bad-plan is plan bad-result
late-report is stack-report with (pages is empty-stack append (stack-key, dirty))
late-decision is approve-stack ((confirmed, current), (late-report, received))
late-result is finish (before, (change, closed, late-decision))
late-plan is plan late-result
crossed-files is refreshed with (supply is Some (31, 8, 4096, 14, 16, 1))
crossed is make-plan ((program, crossed-files), machine-report)
crossed-decision is approve-stack ((confirmed, crossed), (stack-report, received))
crossed-result is finish (before, (change, closed, crossed-decision))
crossed-plan is plan crossed-result
data-row is (8, 41, 0, 0, 232, 232, 12288, 4096, 6)
other-layout is empty-set append data-row append zero-row append other-row
changed-layout is make-plan ((program, refreshed with (rows is other-layout)), machine-report)
layout-decision is approve-stack ((confirmed, changed-layout), (stack-report, received))
layout-result is finish (before, (change, closed, layout-decision))
layout-plan is plan layout-result
last-keys is keys last-readers
other-mode is Some (8, 41, loader, 5, 4096, 493, 42)
changed-keys is last-keys with (retained is other-mode)
no-owners is observe (admitted, (changed-keys, original, fresh))
no-files-held is deliver-image ((after-d, no-owners), held)
no-entry is make-plan ((program, no-files-held), machine-report)
lost-approval is approve-stack ((confirmed, no-entry), (stack-report, received))
lost-result is finish (before, (change, closed, lost-approval))
lost-plan is plan lost-result
""", publication=True)


if __name__ == "__main__":
    unittest.main()
