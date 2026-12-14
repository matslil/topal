"""LK-X64-ELF-007. Check declared sizes and positions on data only."""

import struct
import unittest

from test_device_tree import Some, display
from test_elf_files import FILES, FileComparison, header
from test_elf_interpreter import row
from test_program_records import PAIR, second_file


INPUTS = """
measure is vfs immutable-file file-version-size
main-input is linux elf64-programs program-main-loads
peer-input is linux elf64-programs program-interpreter-loads
owner is measure (live, ref)
"""
DIRECT = FILES + INPUTS + """
ready is files (selected, (tables, no-hooks))
main-rows is main-input (ready, owner)
"""


def load_data(offset, start, stored, memory, alignment, *, flags=4):
    # Inert, non-executable metadata. The unrelated physical field must
    # never influence the declared byte intervals.
    return struct.pack("<II6Q", 1, flags, offset, start, 73, stored, memory, alignment)


class ElfLoads(FileComparison):
    def test_fields(self):
        large = 2**32
        first = (0, large + 5, 0, large + 7, 16)
        last = (large + 9, 2**64 - 1, large + 11, 17, 2**63)
        data = (header(3, count=4) + row(0, 3, 5) + load_data(*first)
                + row(257, 1, 2) + load_data(*last, flags=large - 2))
        expected = (8, 41, len(data), 3, 0, 64, 4,
                    [(1, 4, *first), (3, large - 2, *last)])
        self.compare_files(self.opened(data) + DIRECT + """
(owner, main-rows)
""", [display(Some((8, 41, len(data)))), display(Some(expected))])

    def test_owner(self):
        data = header() + row(0, 0, 0)
        self.compare_files(self.opened(data) + DIRECT + """
alias is (41, 2)
pinned is state (share (live, ref))
closed is state (drop (pinned, ref))
snapshot is vfs immutable-file file-open-snapshot
virtual is state (snapshot ((65535, 2), Some (41, 8, samplemain)))
(
  main-rows, measure (closed, alias), measure (closed, ref), measure (virtual, ref),
  main-input (ready, measure (closed, ref)), main-input (ready, Some (8, 41, 119)),
  main-input (ready, Some (8, 42, 120)), main-input (ready, Some (9, 41, 120))
)
""", [display(Some((8, 41, 120, 2, 0, 64, 1, []))), display(Some((8, 41, 120))), *(["None"] * 6)])

    def two_files(self):
        # Both views describe data only. No entry is executable.
        data = header(3, count=2) + row(3, 176, 3) + load_data(0, 0, 179, 300, 4096) + b"ld\0"
        peer = header(3) + load_data(0, 8192, 120, 120, 4096)
        return (self.opened(data) + FILES + INPUTS + """
name-view is window (live, (ref, limit, request (progress records)))
named is finish-name (records, name-view)
""" + second_file(self, peer) + PAIR + """
complete is pair (named, (completed, current))
ready is files (selected, (complete, Some (5, 42, 1)))
main-rows is main-input (ready, owner)
peer-rows is peer-input (ready, current)
""")

    def test_two_files(self):
        self.compare_files(self.two_files() + """
closed is release held
stale is Some (8, 41, empty, 5, 120, 365, 42)
(
  main-rows, peer-rows, main-input (ready, Some (5, 42, 120)),
  peer-input (ready, stale), peer-input (ready, held-key closed), closed
)
""", [display(Some((8, 41, 179, 3, 0, 64, 2, [(1, 4, 0, 0, 179, 300, 4096)]))),
             display(Some((5, 42, 120, 3, 0, 64, 1, [(0, 4, 0, 8192, 120, 120, 4096)]))),
             "None", "None", "None", "RetentionReleased"], paired=True)


if __name__ == "__main__":
    unittest.main()
