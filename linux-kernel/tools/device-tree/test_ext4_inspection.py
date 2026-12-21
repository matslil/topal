"""TK-X64-ELF-INSPECTION-001. Inspect read-only metadata through an ext4 member."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE
from test_elf_loads import load_data
from test_exec_lookup import CALLER
from test_ext4_interpreter import VIEW
from test_ext4_iteration import plan
from test_ext4_path_stat import StatComparison
from test_ext4_program_ranges import BLOCK_REPORTS, SUBMITTED, read_window
from test_ext4_storage import STORAGE
from test_program_ranges import READERS


INSPECT = """
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
member is pin (details, Some (Some (31, 7, submitted), q, 8, file-id, 101))
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
main is acquire ((member, approved), owner)
readers is single-file main
ask is linux elf64-programs inspection-request
accept-window is linux elf64-programs inspection-return
observe is linux elf64-programs inspection-policy
authorize is linux elf64-programs inspection-decide
inspect-file is linux elf64-programs inspection-begin (Some (101, 41))
none : Optional Int is None
control : List Int is Entry (112, Entry (0, Empty))
"""


class Ext4Inspection(StatComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                             [*modules, TABLE, SELECTION, FILE], answer, check_file=check_file)

    def test_direct(self):
        # A single read-only interval, no executable segment or entry.
        metadata = header() + load_data(0, 4096, 120, 180, 4096)
        expected = (101, 41, 120, 2, 0, 64, 1, [(0, 4, 0, 4096, 120, 180, 4096)])
        self.assertEqual(len(metadata), VIEW[6])
        setup = self.child(mode=0o555, size=len(metadata)) + self.bind("submitted", SUBMITTED)
        setup += self.bind("metadata", metadata + b"TAIL") + f"""
approved is Some ({display(CALLER)}, submitted, 101, 120, 365, 41)
payload is metadata concat (pad9 select-index (124 .. 1024))
"""
        setup += STORAGE + READERS + BLOCK_REPORTS + INSPECT
        setup += read_window("front", "readers", "storage", "ask inspect-file", 21)
        setup += """
review is accept-window (inspect-file, (front-answer, none))
permitted is authorize (review, (observe review, Some 0, Some (101, 41, 1)))
"""
        setup += read_window("rows", "stop-read front-next", "front-idle", "ask permitted", 23)
        self.compare_path([
            ("policy elf-interpreter interpreter-name (control, 4096)", display(Some(b"p"))),
            ("front-request", display(Some((41, VIEW, 0, 120)))),
            ("front-allocation", plan(21, 3)),
            ("before-last front-returned", plan(22, 30)),
            ("front-answer ticket", display(Some((6, 101, 41, 0, 256)))),
            ("observe review", display(Some((101, 41, metadata)))),
            ("ask review", "None"),
            ("rows-request", display(Some((41, VIEW, 64, 56)))),
            ("rows-allocation", plan(23, 3)),
            ("before-last rows-returned", plan(24, 30)),
            ("rows-answer ticket", display(Some((2, 101, 41, 64, 56)))),
            ("absent? rows-idle", "false"),
            ("ask inspected", "None"),
            ("inputs order", display([(101, 41)])),
            ("inputs main", display(Some(expected))),
            ("inputs interpreter", "None"),
            ("inputs versions", display([(101, 41, 120)])),
            ("after-close", "Empty"),
        ], setup + """
inspected is accept-window (permitted, (rows-answer, none))
files is linux elf64-programs inspection-direct inspected
inputs is linux elf64-programs program-reader-inputs (files, (approved, keys rows-next))
closed is closed-keys (close-files rows-next)
after-close is linux elf64-programs program-reader-versions (files, (approved, closed))
""", mount=8, follow=True, allowance=40, file_id=VIEW)


if __name__ == "__main__":
    unittest.main()
