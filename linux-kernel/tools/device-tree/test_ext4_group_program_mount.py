"""TK-DEC-710. Let the namespace choose the second scanned mount."""

import unittest

from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_ext4_group_program_restart import (
    AFTER, FILE, ORIGIN, PATH, PRIOR, TARGET, TEXT, GroupProgramRestartComparison,
)
from test_ext4_iteration import plan
from test_ext4_program_acquire import root_file
from test_ext4_program_ranges import NO_REPORTS, confirm_window
from test_ext4_program_search import ADMIT, START
from test_ext4_storage import IDLE_CALLS, TRANSFER_CALLS
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import READERS


KEY = (ORIGIN, AFTER, 101, 41, FILE)
MOUNTS = f"""
blank : List Int is Empty
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
local is rows append (1, 1, blank, true, false, 0, 493)
tmp : List Int is {display(b"tmp")}
usr : List Int is {display(b"usr")}
mounted is local append (7, 1, tmp, true, true, 0, 493) append (8, 1, usr, true, true, 0, 493)
home is vfs namespace cwd-root (vfs namespace namespace-tree (mounted, 255))
links : List (Int, List Int, List Int) is Empty
rights : List Int is {display([1, 7, 8])}
ready is vfs namespace namespace-search-view ((home, Some links), (rights, blank))
"""
ACQUIRE = TARGET + READERS + root_file(first=56, stop=58) + """
absent? is filesystems ext4 program-storage-absent?
"""


class Ext4GroupProgramMount(GroupProgramRestartComparison):
    original = MOUNTS + ADMIT + START + """
request is vfs namespace namespace-search-request
original is request first-walk
"""
    returned = """
pending is vfs namespace namespace-resume-search (first-walk, reply)
requested is request pending
"""

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + LIBRARIES, [*modules, LOOKUP, IMMUTABLE, TREE],
                             answer, check_file=check_file)

    def test_binding(self):
        self.program([
            ("original", display(Some((ORIGIN, 40, PRIOR)))),
            ("reply", display(Some((PRIOR, TEXT, b"")))),
            ("requested", display(Some((ORIGIN, 40, AFTER)))),
            ("ask-component (component continued)", plan(52, 25)),
            ("permission", display(Some((CALLER, PATH, 101, 5, 0o555)))),
            ("binding", display(Some(KEY))),
            ("absent? storage", "false"),
            ("absent? (reserve ((selected, original), (binding, grant)))", "true"),
            ("absent? (reserve ((selected, requested), (old, grant)))", "true"),
            ("absent? (reserve ((selected, requested), (binding, link-grant)))", "true"),
            ("absent? (reserve ((selected, requested), (binding, descriptor-grant)))", "true"),
        ], ACQUIRE + """
old is Some (task origin, intent, 101, 41, file-id)
link-grant is grant with (first is 20, stop is 22)
descriptor-grant is grant with (first is 50, stop is 52)
""")

    def test_window(self):
        # The file owns five bytes. Only the last three are in this
        # request, even though the block contains more nonzero bytes.
        ticket = (6, 101, 41, 2, 256)
        setup = ACQUIRE + IDLE_CALLS + TRANSFER_CALLS + NO_REPORTS
        setup += self.bind("text", b"helloTAIL") + f"""
payload is text concat (pad9 select-index (9 .. 1024))
front-read is begin-read (readers, (256, {display(Some(ticket))}))
front-request is ask-read front-read
reports is no-reports append (facts, 56, 44032, 1024, last-bitmap) append (facts, 57, 154624, 1024, payload)
returned is read-idle (as-idle storage, (answer-read front-read, front-request, reports))
front-report is filesystems ext4 program-window-report returned
front-offer is active-transfer returned
front-piece is front-report piece
""" + confirm_window("front", transfer=True)
        self.program([
            ("front-request", display(Some((41, FILE, 2, 3)))),
            ("front-report initial", plan(56, 43)),
            ("front-report prior", plan(57, 151)),
            ("front-piece", display(Some((FILE, 2, b"llo")))),
            ("front-answer ticket", display(Some(ticket))),
            ("front-answer bytes", display(Some(b"llo"))),
            ("absent? (restore-files front-idle)", "false"),
            ("provider (front-next, 41)", "None"),
            ("provider (stop-read front-next, 41)", display(Some(KEY))),
            ("close-files front-next", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], setup)


if __name__ == "__main__":
    unittest.main()
