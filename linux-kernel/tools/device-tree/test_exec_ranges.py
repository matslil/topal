"""TK-LINUX-ELF-TRANSFER-001. Private text reads through a proposed x86-64 entry."""

import unittest

from auxiliary_records import CALLER, GROUP
from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL
from test_elf_session import CONTENT, FILES
from test_elf_stack import FILENAME, auxiliary
from test_elf_transfer import NONE, TRANSFER
from test_exec_commit import DROP, MARKED, NEW, ORIGINAL
from test_exec_image import DESCRIPTORS, LIBRARIES, NO_ENTRY, PLANS, PREPARED, PROPOSAL, SOURCE
from test_exec_loaded import COPY, KEY, READY
from test_immutable_file import FILE
from test_loaded_commit import DECISION
from test_program_ranges import CLOSED, READERS
from test_range_main import BACKING
from test_range_retention import PEER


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
PRIVATE = """
busy is unused append (32768, 36864)
space-offer is space with (occupied is busy)
session is admit-load ((inputs, space-offer), (copied, live, 11, 15, 256))
first-read is next-load (session, live)
front is begin-read (readers, (256, first-read read))
left is Some (primary, 0, block concat block)
right is Some (primary, 128, (block concat chunk32) concat eight)
start is Some (41, 0, 232)
more is Some (primary, 128, 104)
partial is confirm-read ((front, left), (start, left, more))
whole is confirm-read ((partial, right), (start, right, done))
first-piece is stage-read ((session, live), answer-read whole)
first-copy is staging (first-piece, live)
after-a is receive ((first-piece, live), (part is first-copy part, observed is Some body))
second-read is next-load (after-a, live)
main-tail is begin-read (stop-read whole, (256, second-read read))
second-piece is stage-read ((after-a, live), answer-read main-tail)
second-copy is staging (second-piece, live)
after-b is receive ((second-piece, live), (part is second-copy part, observed is Some zeros))
third-read is next-load (after-b, live)
peer-window is begin-read (stop-read main-tail, (256, third-read read))
text is (empty append 111) append 107
source is Some (secondary, 0, text)
short is confirm-read ((peer-window, source), (Some (42, 0, 2), source, done))
third-piece is stage-read ((after-b, live), answer-read short)
third-copy is staging (third-piece, live)
after-c is receive ((third-piece, live), (part is third-copy part, observed is Some ok))
fourth-read is next-load (after-c, live)
peer-tail is begin-read (stop-read short, (256, fourth-read read))
fourth-piece is stage-read ((after-c, live), answer-read peer-tail)
fourth-copy is staging (fourth-piece, live)
after-d is receive ((fourth-piece, live), (part is fourth-copy part, observed is Some zeros))
loaded is finish-load (after-d, live)
"""
PROGRAM = COPY + FILES + CONTENT + READERS + TRANSFER + PIN + PRIVATE + READY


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
            ("stage-read ((session, live), answer-read partial)", NONE),
            ("first-copy bytes", display(Some(b"abcdefgh" * 29))),
            ("ask-read main-tail", "None"),
            ("second-copy bytes", "None"),
            ("ask-read peer-window", display(Some((42, SECOND, 0, 2)))),
            ("third-copy bytes", display(Some(b"ok"))),
            ("ask-read peer-tail", "None"),
            ("fourth-copy bytes", "None"),
            ("loaded proposal", display(PROPOSAL)),
            ("ready", PREPARED),
            ("key-of ready", display(KEY)),
            ("close-files peer-tail", CLOSED),
        ])

    def test_failed(self):
        self.compare_rows([
            ("stage-read ((after-b, live), answer-read whole)", NONE),
            ("stage-read ((after-b, live), answer-read refused)", NONE),
            ("stage-read ((after-b, live), answer-read cancelled)", NONE),
            ("invalid proposal", "None"),
            ("stage ((program, invalid), machine-report)", NO_ENTRY),
            ("stage ((program, pending), machine-report)", NO_ENTRY),
            ("close-files refused", CLOSED),
            ("key-of ready", display(KEY)),
        ], """
refused is confirm-read ((peer-window, source), (Some (41, 0, 2), source, done))
cancelled is stop-read short
bad is receive ((third-piece, live), (part is third-copy part, observed is Some zeros))
invalid is finish-load (bad, live)
pending is finish-load (after-c, live)
""")

    def test_publication(self):
        self.compare_rows([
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
            ("close-files peer-tail", CLOSED),
        ], DECISION + CALLER + f"""
access is Some ({display(GROUP)}, (31, 8, 72, true))
active is visible running
published is retain (ready, active)
incomplete is finish-load (after-c, live)
early is stage ((program, incomplete), machine-report)
denied is approval ((ready, early), received)
refusal is finish (before, (change, closed, denied))
kept is plan refusal
""", publication=True)


if __name__ == "__main__":
    unittest.main()
