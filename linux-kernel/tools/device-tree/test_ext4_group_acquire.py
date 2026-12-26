"""TK-EXT4-PROGRAM-ACQUIRE-001. Read a grouped file through the VFS owner."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LOOKUP, TREE
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_group_program import FILE, GroupProgramComparison
from test_ext4_iteration import plan
from test_ext4_program_acquire import root_file
from test_ext4_program_ranges import NO_REPORTS, confirm_window
from test_ext4_storage import IDLE_CALLS, TRANSFER_CALLS
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import READERS


PATH = b"/tmp/shell"
KEY = (Some((31, 7, PATH)), (7, b"shell", True, 40), 101, 41, FILE)
ACQUIRE = READERS + root_file(first=21, stop=23) + """
absent? is filesystems ext4 program-storage-absent?
"""


class Ext4GroupAcquire(GroupProgramComparison):
    sources = [LOOKUP, IMMUTABLE, TREE]

    def test_binding(self):
        # The mount and the storage owner independently confirm
        # the same file. Even a matching pair of stale views fails.
        bad = [
            "((allocated, requested), (binding, grant))",
            "((selected, old), (binding, grant))",
            "((selected, requested), (redirected, grant))",
            "((selected, requested), (crossed, other))",
            "((selected, requested), (binding, other))",
            "((selected, requested), (binding, grant with (stable is false)))",
            "((selected, requested), (binding, grant with (first is 20)))",
            "((selected, requested), (binding, grant with (first is 10)))",
        ]
        self.compare_program([
            ("permission", display(Some((CALLER, PATH, 101, 5, 0o555)))),
            ("binding", display(Some(KEY))),
            ("absent? storage", "false"),
            *[(f"absent? (reserve {call})", "true") for call in bad],
        ], ACQUIRE + """
old is Some (Some (31, 8, spelling), 40, q)
redirected is Some (task origin, (7, name, true, 39), 101, 41, file-id)
crossed is Some (task origin, q, 101, 41, root-id)
other is grant with (confirmed is Some (101, 41, root-id))
""")

    def test_read(self):
        # The VFS asks for 256 bytes. The selected file has five.
        # The block still has nonzero bytes after the file.
        last = marked({150, *range(186, 193)}, first=129)
        ticket = (6, 101, 41, 0, 256)
        source = (ACQUIRE + IDLE_CALLS + TRANSFER_CALLS + NO_REPORTS
                  + self.bind("last-prefix", last) + self.bind("text", b"helloTAIL"))
        self.compare_program([
            ("binding", display(Some(KEY))),
            ("front-request", display(Some((41, FILE, 0, 5)))),
            ("front-report initial", plan(21, 43)),
            ("front-report prior", plan(22, 150)),
            ("front-piece", display(Some((FILE, 0, b"hello")))),
            ("front-answer ticket", display(Some(ticket))),
            ("front-answer bytes", display(Some(b"hello"))),
            ("absent? (restore-files front-idle)", "false"),
            ("provider (front-next, 41)", "None"),
            ("provider (stop-read front-next, 41)", display(Some(KEY))),
            ("close-files front-next", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], source + f"""
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
payload is text concat (pad9 select-index (9 .. 1024))
front-read is begin-read (readers, (256, {display(Some(ticket))}))
front-request is ask-read front-read
reports is no-reports append (facts, 21, 44032, 1024, last-bitmap) append (facts, 22, 153600, 1024, payload)
returned is read-idle (as-idle storage, (answer-read front-read, front-request, reports))
front-report is filesystems ext4 program-window-report returned
front-offer is active-transfer returned
front-piece is front-report piece
""" + confirm_window("front", transfer=True), last_crc=crc32c(last, SEED))


if __name__ == "__main__":
    unittest.main()
