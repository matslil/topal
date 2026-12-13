"""Retain both ELF tables as fixed data. No program is loaded or mapped."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import (
    DIRECT, FILE, FORMAT, POLICY, PROGRAM, SELECTION, TABLE, UNKNOWN, WINDOW,
    fields, name, name_read, row,
)


CAPTURE = """
capture is linux elf64-programs program-table-records
finish-name is linux elf64-programs program-name-records
progress is linux elf64-programs program-progress
"""


class ProgramRecords(PublishedComparison):
    def compare_records(self, body, expected):
        self.compare_text(PROGRAM + WINDOW + CAPTURE + body, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [TABLE, SELECTION, FILE], "(" + ", ".join(expected) + ")", check_file=True)

    def main_records(self, records, tail=b""):
        # Filler in place of identification. The table starts at offset 64.
        sample = fields(64, 56, len(records)) + b"".join(records) + tail
        bindings = []
        data = self.bind_bytes("main", sample, bindings)
        return "\n".join(bindings) + f"""
live is state (retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {data})))
a is start file
b is accept (a, window (live, (ref, limit, request a)))
table-view is window (live, (ref, limit, request b))
records is capture (b, table-view)
step is progress records
name-view is window (live, (ref, limit, request step))
named is finish-name (records, name-view)
"""

    def test_direct(self):
        item = row(0, 0, 0)
        self.compare_records(self.main_records([item]) + """
(records, step, request step, progress named)
""", [f"MainReady ({DIRECT}, {display(item)})", DIRECT, "None", UNKNOWN])

    def test_named(self):
        item = row(3, 120, 3)
        self.compare_records(self.main_records([item], b"ld\0") + """
d is progress named
(step, for-lookup step, named, d, for-lookup d, progress (finish-name (named, name-view)))
""", [name_read(120, 3), "None", f"MainReady ({name(b'ld')}, {display(item)})",
             name(b"ld"), display(Some((8, 41, b"ld"))), UNKNOWN])

    def test_windows(self):
        self.compare_records(self.main_records([row(3, 120, 3)], b"ld\0") + """
stale is table-view with (ticket is Some (2, 8, 42, 64, 56))
late is name-view with (ticket is Some (3, 9, 41, 120, 3))
(
  progress (capture (a, table-view)), progress (capture (b, stale)),
  progress (capture (b, table-view with (bytes is absent))),
  progress (capture (b, table-view with (bytes is Some empty))),
  progress (capture (step, name-view)), progress (finish-name (records, table-view)),
  progress (finish-name (records, late)), progress (finish-name (records, name-view with (bytes is absent))),
  progress (finish-name (records, name-view with (bytes is Some empty))),
  progress (finish-name (records, name-view with (bytes is Some (((empty append 1) append 2) append 3))))
)
""", [UNKNOWN, UNKNOWN, UNKNOWN, FORMAT, *([UNKNOWN] * 4), "ProgramError -5", FORMAT])

    def test_window_fields(self):
        # The same fields must match on both table and name windows.
        bindings = []
        calls = []
        for position, (step, view, expected) in enumerate([
            ("b", "table-view", (2, 8, 41, 64, 56)),
            ("step", "name-view", (3, 8, 41, 120, 3)),
        ]):
            for index in range(len(expected)):
                changed = list(expected)
                changed[index] += 1
                label = f"answer{position}x{index}"
                bindings.append(f"{label} is {view} with (ticket is Some {display(tuple(changed))})")
                calls.append(f"accept ({step}, {label})")
        self.compare_records(self.main_records([row(3, 120, 3)], b"ld\0") + "\n".join(bindings) + """
(
  step, progress named,
  """ + ",\n  ".join(calls) + "\n)\n", [name_read(120, 3), name(b"ld"), *([UNKNOWN] * len(calls))])


if __name__ == "__main__":
    unittest.main()
