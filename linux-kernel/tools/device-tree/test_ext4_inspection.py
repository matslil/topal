"""TK-X64-ELF-INSPECTION-001. Inspect read-only metadata through an ext4 member."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE, row
from test_elf_loads import load_data
from test_exec_lookup import CALLER
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import PATH, VIEW
from test_ext4_iteration import plan
from test_ext4_path_stat import StatComparison
from test_ext4_program_ranges import BLOCK_REPORTS, SUBMITTED, read_window
from test_ext4_storage import STORAGE, STORAGE_SOURCE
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

    def main_windows(self, submitted, metadata, storage):
        size = len(metadata)
        setup = self.bind("submitted", submitted) + self.bind("metadata", metadata + b"TAIL") + f"""
approved is Some ({display(CALLER)}, submitted, 101, {size}, 365, 41)
payload is metadata concat (pad9 select-index ({size + 4} .. 1024))
"""
        setup += storage + READERS + BLOCK_REPORTS + INSPECT
        setup += read_window("front", "readers", "storage", "ask inspect-file", 21)
        setup += """
review is accept-window (inspect-file, (front-answer, none))
permitted is authorize (review, (observe review, Some 0, Some (101, 41, 1)))
"""
        return setup + read_window("rows", "stop-read front-next", "front-idle", "ask permitted", 23)

    def test_direct(self):
        # A single read-only interval, no executable segment or entry.
        metadata = header() + load_data(0, 4096, 120, 180, 4096)
        expected = (101, 41, 120, 2, 0, 64, 1, [(0, 4, 0, 4096, 120, 180, 4096)])
        self.assertEqual(len(metadata), VIEW[6])
        setup = self.child(mode=0o555, size=len(metadata)) + self.main_windows(SUBMITTED, metadata, STORAGE)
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
            ("before-retirement", "Empty"),
            ("confirmed", display([(101, 41, 120)])),
            ("inputs order", display([(101, 41)])),
            ("inputs main", display(Some(expected))),
            ("inputs interpreter", "None"),
            ("inputs versions", display([(101, 41, 120)])),
            ("after-close", "Empty"),
        ], setup + """
inspected is accept-window (permitted, (rows-answer, none))
files is linux elf64-programs inspection-direct inspected
views is vfs immutable-file range-program-views
snapshot is filesystems ext4 program-storage-versions
idle is stop-read rows-next
live is keys idle
versions is linux elf64-programs program-reader-versions (files, (approved, live))
before-retirement is snapshot (rows-idle, (views rows-next, versions))
confirmed is snapshot (rows-idle, (views idle, versions))
inputs is linux elf64-programs program-backed-inputs (files, (approved, live, confirmed))
closed is closed-keys (close-files idle)
after-close is linux elf64-programs program-reader-versions (files, (approved, closed))
""", mount=8, follow=True, allowance=40, file_id=VIEW)

    def test_name(self):
        # A root member names a second path. The prefix contains only
        # the first eight bytes of that spelling, without its terminator.
        spelling = PATH + b"\0"
        metadata = header() + row(3, 248, len(spelling)) + bytes(128) + spelling
        view = (*VIEW[:6], len(metadata), *VIEW[7:])
        self.assertEqual(metadata[248:256], b"/disk/bi")
        file_data = inode(13, mode=0o100555, size=len(metadata), sectors=2, mapping=leaf((0, 1, 30)))
        setup = self.bind("file-data", file_data) + """
complete is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, file-data)))
"""
        storage = STORAGE_SOURCE + "storage is store (provider, (101, 21, 27, 1024))\n"
        setup += self.main_windows(b"/disk/shell", metadata, storage)
        setup += """
need-name is accept-window (permitted, (rows-answer, none))
search is linux elf64-programs interpreter-search
progress is linux elf64-programs inspection-main
"""
        setup += read_window("name", "stop-read rows-next", "rows-idle", "ask need-name", 25)
        self.compare_path([
            ("policy elf-interpreter interpreter-name (control, 4096)", display(Some(b"p"))),
            ("front-request", display(Some((41, view, 0, 256)))),
            ("front-answer bytes", display(Some(metadata[:256]))),
            ("ask review", "None"),
            ("rows-answer ticket", display(Some((2, 101, 41, 64, 56)))),
            ("early origin", "None"),
            ("name-request", display(Some((41, view, 248, len(spelling))))),
            ("name-allocation", plan(25, 3)),
            ("before-last name-returned", plan(26, 30)),
            ("name-answer ticket", display(Some((3, 101, 41, 248, len(spelling))))),
            ("name-answer bytes", display(Some(spelling))),
            ("absent? name-idle", "false"),
            ("ask inspected", "None"),
            ("lookup origin", display(Some((101, 41, PATH)))),
            ("lookup budget", "40"),
            ("linux elf64-programs inspection-direct inspected", "UnknownFiles"),
            ("closed main", "None"),
        ], setup + """
early is search (progress need-name)
inspected is accept-window (need-name, (name-answer, none))
lookup is search (progress inspected)
closed is closed-keys (close-files name-next)
""", path=b"shell", stop=18, mount=8, follow=True, allowance=40, file_id=view)


if __name__ == "__main__":
    unittest.main()
