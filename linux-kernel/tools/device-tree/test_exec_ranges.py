"""TK-LINUX-ELF-PRIVATE-PAGE-001. Private text pages through a proposed x86-64 entry."""

import unittest

from auxiliary_records import CALLER, GROUP
from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL
from test_elf_pages import NO_CHANGE, PAGES
from test_elf_session import CONTENT, FILES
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
# The format owner supplies numeric rows and current versions. There
# are no file headers or instructions. The byte provider supplies text.
PADDING = "pad2 is zeros\n" + "".join(
    f"pad{2 * size} is pad{size} concat pad{size}\n" for size in (2**i for i in range(1, 12))
)
PRIVATE = """
busy is unused append (32768, 36864)
space-offer is space with (occupied is busy)
reserved is joint (inputs, space-offer)
session is begin-pages ((reserved, copied), (live, 11, 15, 256))
first-read is next-page (session, live)
front is begin-read (readers, (256, first-read read))
left is Some (primary, 0, block concat block)
right is Some (primary, 128, (block concat chunk32) concat eight)
start is Some (41, 0, 232)
more is Some (primary, 128, 104)
partial is confirm-read ((front, left), (start, left, more))
whole is confirm-read ((partial, right), (start, right, done))
first-blank is ((31, 8, 11, 12288), pad4096)
first-piece is stage-page ((session, live), (answer-read whole, first-blank))
first-page is body concat (pad4096 select-index (232 .. 4096))
first-reply is ((31, 8, 11, 12288), (11, 8, 41, 0, 0, 232, false), (12288, 4096, 0, 4), first-page)
after-a is confirm-page ((first-piece, live), Some first-reply)
second-read is next-page (after-a, live)
main-tail is begin-read (stop-read whole, (256, second-read read))
second-blank is ((31, 8, 12, 20480), pad4096)
second-piece is stage-page ((after-a, live), (answer-read main-tail, second-blank))
second-reply is ((31, 8, 12, 20480), (12, 8, 41, 2, 0, 2, true), (20480, 4096, 1, 5), pad4096)
after-b is confirm-page ((second-piece, live), Some second-reply)
third-read is next-page (after-b, live)
peer-window is begin-read (stop-read main-tail, (256, third-read read))
text is (empty append 111) append 107
source is Some (secondary, 0, text)
short is confirm-read ((peer-window, source), (Some (42, 0, 2), source, done))
third-blank is ((31, 8, 13, 28672), pad4096)
third-piece is stage-page ((after-b, live), (answer-read short, third-blank))
other-page is ok concat (pad4096 select-index (2 .. 4096))
third-reply is ((31, 8, 13, 28672), (13, 5, 42, 0, 0, 2, false), (28672, 4096, 0, 5), other-page)
after-c is confirm-page ((third-piece, live), Some third-reply)
fourth-read is next-page (after-c, live)
peer-tail is begin-read (stop-read short, (256, fourth-read read))
retained is ((31, 8, 13, 28672), other-page)
fourth-piece is stage-page ((after-c, live), (answer-read peer-tail, retained))
fourth-reply is ((31, 8, 13, 28672), (14, 5, 42, 0, 2, 2, true), (28672, 4096, 2, 5), other-page)
after-d is confirm-page ((fourth-piece, live), Some fourth-reply)
loaded is finish-pages (after-d, live)
"""
PROGRAM = COPY + FILES + CONTENT + READERS + PAGES + PIN + PADDING + PRIVATE + READY
STORAGE = """
empty-set : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
header-row is (8, 41, 0, 0, 232, 232, 12288, 4096, 4)
zero-row is (8, 41, 2, 4097, 0, 2, 20481, 4096, 5)
other-row is (5, 42, 0, 0, 2, 4, 28672, 4096, 5)
main-rows is (empty-set append header-row) append zero-row
all-rows is main-rows append other-row
last-key is (31, 8, 13, 28672)
held is (receipt is Some (last-key, 14, 65040, 65536), rows is all-rows)
earlier is held with (receipt is Some (last-key, 13, 65040, 65536))
incomplete is handoff ((after-c, live), earlier)
outdated is handoff ((after-d, live), earlier)
latest is handoff ((after-d, live), held)
"""


class ExecRanges(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup="", *, publication=False):
        calls, expected = zip(*cases, strict=True)
        body = PROGRAM + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOOT, *PLANS, DESCRIPTORS, FILE] if publication else [*PLANS, FILE]
        self.compare_text(body, LIBRARIES + VFS_LIBRARY, modules,
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_delivery(self):
        self.compare_rows([
            ("pinned main", display(Some((SOURCE, PATH, 8, 32768, 493, 41)))),
            ("pinned retained", display(Some((8, 41, LINK, 5, 4096, 365, 42)))),
            ("ask-read front", display(Some((41, FIRST, 0, 232)))),
            ("stage-page ((session, live), (answer-read partial, first-blank))", NO_CHANGE),
            ("matches? (offer-page (first-piece, live), first-reply)", "true"),
            ("ask-read main-tail", "None"),
            ("matches? (offer-page (second-piece, live), second-reply)", "true"),
            ("ask-read peer-window", display(Some((42, SECOND, 0, 2)))),
            ("matches? (offer-page (third-piece, live), third-reply)", "true"),
            ("ask-read peer-tail", "None"),
            ("matches? (offer-page (fourth-piece, live), fourth-reply)", "true"),
            ("matches? (offer-page (fourth-piece, live), third-reply)", "false"),
            ("loaded proposal", display(PROPOSAL)),
            ("ready", PREPARED),
            ("key-of ready", display(KEY)),
            ("close-files peer-tail", CLOSED),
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
        self.compare_rows([
            ("stage-page ((after-b, live), (answer-read whole, third-blank))", NO_CHANGE),
            ("stage-page ((after-b, live), (answer-read refused, third-blank))", NO_CHANGE),
            ("stage-page ((after-b, live), (answer-read cancelled, third-blank))", NO_CHANGE),
            ("stage-page ((after-c, live), (answer-read peer-tail, third-blank))", NO_CHANGE),
            ("stage-page ((after-c, live), (answer-read peer-tail, renamed))", NO_CHANGE),
            ("invalid proposal", "None"),
            ("stage ((program, invalid), machine-report)", NO_ENTRY),
            ("stage ((program, damaged), machine-report)", NO_ENTRY),
            ("stage ((program, pending), machine-report)", NO_ENTRY),
            ("close-files refused", CLOSED),
            ("key-of ready", display(KEY)),
        ], """
refused is confirm-read ((peer-window, source), (Some (41, 0, 2), source, done))
cancelled is stop-read short
renamed is ((31, 8, 14, 28672), other-page)
wrong is Some ((31, 8, 13, 28672), (13, 5, 42, 0, 0, 2, false), (28672, 4096, 0, 5), pad4096)
bad is confirm-page ((third-piece, live), wrong)
invalid is finish-pages (bad, live)
dirty is (other-page select-index (0 .. 4095)) append 1
changed is Some ((31, 8, 13, 28672), (14, 5, 42, 0, 2, 2, true), (28672, 4096, 2, 5), dirty)
damaged is finish-pages (confirm-page ((fourth-piece, live), changed), live)
pending is finish-pages (after-c, live)
""")

    def test_storage(self):
        self.compare_rows([
            ("latest proposal", display(PROPOSAL)),
            ("key-of (stage ((program, latest), machine-report))", display(KEY)),
            ("stage ((program, incomplete), machine-report)", NO_ENTRY),
            ("stage ((program, outdated), machine-report)", NO_ENTRY),
            ("stage ((program, lost), machine-report)", NO_ENTRY),
            ("stage ((program, switched), machine-report)", NO_ENTRY),
            ("stage ((program, altered), machine-report)", NO_ENTRY),
            ("stage ((program, replaced), machine-report)", NO_ENTRY),
            ("stage ((program, stale), machine-report)", NO_ENTRY),
        ], STORAGE + """
without-zero is (empty-set append header-row) append other-row
reversed is ((empty-set append other-row) append header-row) append zero-row
changed is (8, 41, 0, 0, 232, 232, 12288, 4096, 5)
different is ((empty-set append changed) append zero-row) append other-row
lost is handoff ((after-d, live), held with (rows is without-zero))
switched is handoff ((after-d, live), held with (rows is reversed))
altered is handoff ((after-d, live), held with (rows is different))
replaced is handoff ((after-d, live), held with (receipt is Some ((31, 8, 14, 28672), 14, 65040, 65536)))
stale is handoff ((after-d, live with (files is main-key)), held)
""")

    def test_publication(self):
        bindings = [STORAGE, PREPARE, OPERATIONS]
        first, stop, memory = expected_pages(0, 0)
        self.assertEqual((first, stop), (61440, 65536))
        observed = bind_observation(self, "stack", bytes(memory), bindings)
        bindings.append(f"""
stack-key is (31, 8, 15, 61440)
stack-start is begin-stack (ready, (15, 16))
candidate is write-stack ((stack-start, current), (stack-key, pad4096))
stack-copy is {observed}
confirmed is accept-stack ((candidate, current), (stack-key, stack-copy))
approved is approve-stack ((confirmed, current), (Some stack-key, received))
""")
        self.compare_rows([
            ("ask-stack (stack-start, current)", display(Some((31, 8, 15, 61440)))),
            ("approved", display(KEY)),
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
            ("answer bad-plan", "OwnerMismatch"),
            ("visible (after bad-result)", display(ORIGINAL)),
            ("entry (table bad-plan, 0)", display(MARKED)),
            ("drops bad-plan", "Empty"),
            ("backing (authorize (selected, (visible (after bad-result), access, published)))", "None"),
            ("close-files peer-tail", CLOSED),
        ], "\n".join(bindings) + PUBLISH + CALLER + f"""
access is Some ({display(GROUP)}, (31, 8, 72, true))
active is visible running
published is retain (ready, active)
early is stage ((program, incomplete), machine-report)
denied is approve-stack ((confirmed, early), (Some stack-key, received))
refusal is finish (before, (change, closed, denied))
kept is plan refusal
old-entry is stage ((program, outdated), machine-report)
old-decision is approve-stack ((confirmed, old-entry), (Some stack-key, received))
old-result is finish (before, (change, closed, old-decision))
old-plan is plan old-result
dirty is (stack-copy select-index (0 .. 4095)) append 1
bad-stack is accept-stack ((candidate, current), (stack-key, dirty))
bad-decision is approve-stack ((bad-stack, current), (Some stack-key, received))
bad-result is finish (before, (change, closed, bad-decision))
bad-plan is plan bad-result
""", publication=True)


if __name__ == "__main__":
    unittest.main()
