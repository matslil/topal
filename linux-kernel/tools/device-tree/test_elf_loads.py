"""LK-X64-ELF-007. Check declared sizes and positions on data only."""

import struct
import unittest

from test_device_tree import Some, display
from test_elf_files import FILES, FileComparison, header
from test_elf_interpreter import POLICY, SELECTION, row
from test_program_records import PAIR, second_file


LOADS = SELECTION.with_name("elf-loads.t")
INTERVALS = """
check is policy elf-loads load-intervals
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
"""
UNKNOWN = "MissingLoadInput"
INFO = (8, 41, 32768, 3, 4097, 64, 5)
LIMITS = (4096, 65536)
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


def checked(info, page, rows):
    return "CheckedLoads " + display((info, page, rows))


def rejected(index, reason):
    return f"RejectedLoad ({index}, {reason})"


class ElfLoads(FileComparison):
    def compare_rows(self, cases, *, summary=False):
        # Only the fixed numeric records defined below are input literals.
        source, calls, expected = [INTERVALS], [], []
        for i, (info, rows, limits, answer) in enumerate(cases):
            entries = "empty-rows" + "".join(" append " + display(item) for item in rows)
            source.append(f"rows{i} is {entries}")
            fields = ", ".join(str(value) for value in info)
            source.append(f"result{i} is check (Some ({fields}, rows{i}), {display(limits)})")
            calls.append(f"result{i}")
            expected.append(answer)
        source.append("(\n  " + ",\n  ".join(calls) + "\n)")
        self.compare_text("\n".join(source) + "\n", POLICY, [LOADS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_intervals(self):
        rows = [(0, 4, 0, 0, 4096, 4096, 4096), (2, 6, 8195, 12291, 4, 8190, 1),
                (4, 4, 32768, 61440, 0, 4096, 0)]
        intervals = [(0, 4, 0, 4096, 0, 4096, 4096, 0, 4096, 4096),
                     (2, 6, 8195, 8199, 12291, 12295, 20481, 12288, 24576, 1),
                     (4, 4, 32768, 32768, 61440, 61440, 65536, 61440, 65536, 0)]
        self.compare_rows([
            (INFO, rows, LIMITS, checked(INFO, 4096, intervals)),
            (INFO, [], LIMITS, "NoLoadSegments"),
            (INFO, rows + [rows[0]], LIMITS, rejected(0, "BadLoadIndex")),
        ])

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

    def test_bounds(self):
        full = (8, 41, 2**64 - 1, 3, 4097, 64, 5)
        high = (4096, 2**64 - 4096)
        self.compare_rows([
            (INFO, [(1, 4, 32767, 4095, 2, 2, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(1, 4, 32769, 1, 0, 1, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(1, 4, 0, 0, 8, 7, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(2, 4, 0, 0, 0, 0, 0)], LIMITS, rejected(2, "EmptyLoad")),
            (INFO, [(2, 4, 0, 61440, 0, 4097, 0)], LIMITS, rejected(2, "BadMemorySpan")),
            (full, [(3, 4, 2**64 - 1, 4095, 1, 1, 0)], high, rejected(3, "BadFileSpan")),
            (full, [(3, 4, 0, 2**64 - 8192, 1, 8192, 0)], high, rejected(3, "BadMemorySpan")),
        ])

    def test_widths(self):
        invalid = [
            (0, -1, 0, 0, 1, 1, 1), (0, 2**32, 0, 0, 1, 1, 1),
            (0, 4, -1, 0, 1, 1, 1), (0, 4, 0, 2**64, 1, 1, 1),
            (0, 4, 0, 0, -1, 1, 1), (0, 4, 0, 0, 1, 2**64, 1),
            (0, 4, 0, 0, 1, 1, 2**64),
        ]
        self.compare_rows([(INFO, [item], LIMITS, rejected(0, "BadLoadFields"))
                           for item in invalid])

    def test_alignment(self):
        large = 2**63
        flags = 2**32 - 2
        wider = [(1, flags, 2, 2, 1, 16383, large)]
        spans = [(1, flags, 2, 3, 2, 3, 16385, 0, 32768, large)]
        self.compare_rows([
            (INFO, wider, (16384, 65536), checked(INFO, 16384, spans)),
            (INFO, [(0, 4, 1, 0, 1, 1, 0)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 0, 0, 1, 1, 3)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 1, 4097, 1, 1, 8192)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 0, 4096, 1, 1, 1)], (16384, 65536), rejected(0, "BadLoadAlignment")),
        ])

    def test_order(self):
        first = (1, 4, 0, 4096, 1, 100, 1)
        shared = (2, 4, 100, 4196, 1, 1, 1)
        self.compare_rows([
            (INFO, [first, shared], LIMITS, rejected(2, "SharedPage")),
            (INFO, [first, (2, 4, 0, 0, 1, 1, 1)], LIMITS, rejected(2, "BackwardLoad")),
            (INFO, [first, first], LIMITS, rejected(1, "BadLoadIndex")),
            (INFO, [first, (5, 4, 0, 8192, 1, 1, 1)], LIMITS, rejected(5, "BadLoadIndex")),
            (INFO, [(-1, 4, 0, 0, 1, 1, 1)], LIMITS, rejected(-1, "BadLoadIndex")),
            (INFO, [(0, 7, 0, 0, 1, 1, 1), first], LIMITS, rejected(0, "WritableCode")),
            (INFO, [first, shared, (3, 3, 0, 8192, 1, 1, 1)], LIMITS, rejected(2, "SharedPage")),
        ])

    def test_limits(self):
        invalid = [(0, 65536), (4095, 65520), (4096, 65535), (4096, 0), (4096, 2**64)]
        self.compare_rows([(INFO, [], limits, UNKNOWN) for limits in invalid])

    def test_metadata(self):
        invalid = [
            (0, 41, 32768, 3, 4097, 64, 5), (8, 0, 32768, 3, 4097, 64, 5),
            (8, 41, 32768, 1, 4097, 64, 5), (8, 41, 32768, 3, 2**64, 64, 5),
            (8, 41, 343, 3, 0, 64, 5), (8, 41, 32768, 3, 0, 64, 0),
            (8, 41, 99999, 3, 0, 64, 1171),
        ]
        self.compare_rows([(info, [], LIMITS, UNKNOWN) for info in invalid])


if __name__ == "__main__":
    unittest.main()
