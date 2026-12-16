"""TK-X64-ELF-INTERPRETER-TABLE-001. Numeric fields and inert table data."""

import struct
import unittest

from test_device_tree import Some, display
from test_interpreter_header import HeaderComparison


TABLE = """
plan is linux elf64-programs interpreter-table-start
ask is linux elf64-programs interpreter-table-request
passed is Some (8, 41, 0)
next is plan (result, passed)
issued is ask next
"""
READ = """
agree is linux elf64-programs interpreter-table-read
answer-table is inspect-held (held, (limit, issued))
"""
UNKNOWN = "UnknownInterpreterTable"
BAD = "InterpreterTableFailure -80"


def metadata(offset=64, width=56, count=1, *, signature=b"\x7fELF", machine=62):
    # Only the fields used for this decision. The class, image type,
    # entry and all mapping information are absent. No code or disk image.
    return struct.pack("<4s14xH12xQ14xHH6x", signature, machine, offset, width, count)


def ticket(offset, count):
    return display(Some((5, 5, 42, offset, count * 56)))


class InterpreterTable(HeaderComparison):
    def test_request(self):
        self.compare_header(self.prepared(metadata()) + TABLE + """
missing : Optional (Int, Int, Int) is None
(
  issued, ask (plan (result, Some (8, 41, -12))),
  plan (pending, passed), plan (result, missing),
  plan (result, Some (7, 41, 0)), plan (result, Some (8, 42, -12)),
  plan (result, Some (8, 41, 1)), plan (result, Some (8, 41, -4096)),
  plan (result, Some (8, 41, -4095))
)
""", [ticket(64, 1), "None", *([UNKNOWN] * 6), "InterpreterTableFailure -4095"])

    def test_order(self):
        self.compare_header(self.prepared(metadata(signature=b"\x7fELX")) + TABLE + """
(next, issued, plan (result, Some (8, 41, -12)))
""", [BAD, "None", "InterpreterTableFailure -12"])

    def test_header_failure(self):
        self.compare_header(self.prepared(b"short") + TABLE + """
(next, issued, plan (result, Some (8, 41, -12)))
""", ["InterpreterTableFailure -5", "None", "InterpreterTableFailure -5"])

    def test_machine(self):
        # The low byte alone would match.
        self.compare_header(self.prepared(metadata(machine=318)) + TABLE + "(next, issued)\n", [BAD, "None"])

    def test_entries(self):
        self.compare_header(self.prepared(metadata(count=1171)) + TABLE + "(next, issued)\n", [BAD, "None"])

    def test_width(self):
        self.compare_header(self.prepared(metadata(width=312)) + TABLE + "(next, issued)\n", [BAD, "None"])

    def test_empty(self):
        self.compare_header(self.prepared(metadata(count=0)) + TABLE + "(next, issued)\n", [BAD, "None"])

    def test_maximum(self):
        # Large offset and count are arithmetic inputs only.
        offset = 2**64 - 1
        self.compare_header(self.prepared(metadata(offset, count=1170)) + TABLE + """
unavailable is inspect-held (held, (limit, issued))
(issued, unavailable bytes)
""", [ticket(offset, 1170), "None"])

    def test_table(self):
        # The interpreter table is returned to its own consumer. A row
        # of type 3 here cannot trigger a second name lookup.
        head = metadata(72, count=2)
        table = bytes(56) + bytes([3]) + bytes(55)
        sample = head + b"padding!" + table + b"tail"
        key = (8, 41, b"ld", 5, len(sample), 365, 42)
        self.compare_header(self.prepared(sample) + TABLE + READ + """
finished is agree (next, (answer-table, none))
closed is release held
late is inspect-held (closed, (limit, issued))
(
  issued, finished, ask finished, agree (finished, (answer-table, none)),
  closed, agree (next, (late, none))
)
""", [ticket(72, 2), "InterpreterTableData " + display((key, head, table)), "None",
             UNKNOWN, "RetentionReleased", UNKNOWN])

    def test_truncated(self):
        self.compare_header(self.prepared(metadata() + bytes(55)) + TABLE + READ + """
short is agree (next, (answer-table, none))
over is answer-table with (bytes is Some (sampleother select-index (0 .. 56)))
limited is inspect-held (held, (55, issued))
(
  short, ask short, agree (next, (over, none)), agree (next, (limited, none)), release held
)
""", [BAD, "None", UNKNOWN, UNKNOWN, "RetentionReleased"])

    def test_io(self):
        self.compare_header(self.prepared(metadata()) + TABLE + READ + """
unseen is answer-table with (bytes is absent)
(
  agree (next, (answer-table, none)), agree (next, (unseen, Some (-12))),
  agree (next, (unseen, Some (-4095))), agree (next, (unseen, none)),
  agree (next, (unseen, Some 0)), agree (next, (unseen, Some (-4096))),
  agree (next, (answer-table, Some (-5))), release held
)
""", [BAD, BAD, BAD, *([UNKNOWN] * 4), "RetentionReleased"])

    def test_binding(self):
        self.compare_header(self.prepared(metadata() + bytes(57)) + TABLE + READ + """
missing : Optional (Int, Int, Int, Int, Int) is None
wrong is answer-table with (selection is Some (8, 41, empty, 5, 121, 365, 42))
stale is answer-table with (ticket is Some (5, 5, 43, 64, 56), bytes is absent)
(
  issued, agree (next, (wrong, none)), agree (next, (stale, Some (-12))),
  agree (next, (answer-table with (ticket is missing), none)),
  agree (next, (answer-table with (ticket is Some (2, 5, 42, 64, 56)), none)),
  agree (next, (answer-table with (ticket is Some (5, 8, 42, 64, 56)), none)),
  agree (next, (answer-table with (ticket is Some (5, 5, 42, 63, 56)), none)),
  agree (next, (answer-table with (ticket is Some (5, 5, 42, 64, 57)), none)),
  agree (next, (answer-table with (bytes is Some (empty append 256)), none)),
  agree (next, (answer-table with (bytes is Some (sampleother select-index (64 .. 121))), none))
)
""", [ticket(64, 1), *([UNKNOWN] * 9)])


if __name__ == "__main__":
    unittest.main()
