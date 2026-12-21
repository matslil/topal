"""TK-X64-ELF-SEARCH-001. Follow one metadata row to synthetic ext4 records."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import POLICY, SELECTION, TABLE, row
from test_ext4_program_search import ProgramSearchComparison, TREE


RESOLVE = """
choose is linux elf64-programs interpreter-resolve
resolution is choose (step, result)
permission is linux elf64-programs interpreter-check resolution
retain is linux elf64-programs interpreter-retention-key
"""


class Ext4InterpreterSearch(ProgramSearchComparison):
    libraries = LINUX_LIBRARY + POLICY + VFS_LIBRARY
    sources = [TABLE, SELECTION, TREE]

    def metadata(self, path):
        # A single PT_INTERP row. No executable image or loadable segments.
        count = len(b"/tmp/" + path) + 1
        return self.bind("record", row(3, 120, count)) + f"""
select-name is policy elf-interpreter select-interpreter
table is linux elf64-programs program-table ((101, 41), (64, 56, 1))
receive is linux elf64-programs program-window
name is receive (table, (ticket is Some (2, 101, 41, 64, 56), bytes is Some record))
step is receive (name, (ticket is Some (3, 101, 41, 120, {count}), bytes is Some (spelling append 0)))
task is linux elf64-programs interpreter-search step
"""

    def test_missing(self):
        path = b"lost"
        origin = Some((101, 41, b"/tmp/lost"))
        self.compare_search(path, [
            ("task origin", display(origin)),
            ("decision request", display(Some((origin, 40, (7, path, True, 40))))),
            ("result selected", "None"),
            ("result error", "Some -2"),
            ("resolution", "InterpreterFailure -2"),
            ("permission", "None"),
            ("retain (resolution, 42)", "None"),
            ("choose (step, result with (origin is Some (101, 42, spelling)))", "UnknownResolution"),
            ("choose (step, result with (origin is Some (31, 7, spelling)))", "UnknownResolution"),
        ], "decision is observe (searched, stable)\n", start=self.metadata(path), finish=RESOLVE)


if __name__ == "__main__":
    unittest.main()
