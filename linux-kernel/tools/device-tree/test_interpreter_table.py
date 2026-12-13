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


if __name__ == "__main__":
    unittest.main()
