"""LK-X64-ELF-006. Synthetic file records without code or load segments."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, PROGRAM, SELECTION, TABLE, WINDOW, row, table_read


PREFIX = """
initial is linux elf64-programs program-prefix-request
observe-prefix is linux elf64-programs program-prefix-read
review is linux elf64-programs program-prefix-check
issued-prefix is initial file
"""
UNKNOWN = "UnknownPrefix"
TICKET = (6, 8, 41, 0, 256)
FORMAT = """
select-format is linux elf64-programs program-format
tables-for is linux elf64-programs program-format-step
no-check : Optional (Int, Int, List Int) is None
no-hooks : Optional (Int, Int, Int) is None
supported is Some (8, 41, 1)
selected is select-format (prefix, (checked, Some 0, supported))
b is tables-for selected
"""
UNKNOWN_FORMAT = "UnknownMainFormat"
DECLINED = "DeclinedMainFormat"


def header(kind=2, *, offset=64, count=1, entry=0, machine=62, width=56):
    # Layout fields only. The table fixtures contain no load segments.
    return struct.pack("<4sBBB9xHHIQQ12xHHH6x", b"\x7fELF", 2, 1, 1, kind, machine, 1,
                       entry, offset, 64, width, count)


class ElfFiles(PublishedComparison):
    def compare_files(self, body, expected):
        self.compare_text(PROGRAM + WINDOW + PREFIX + body, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [TABLE, SELECTION, FILE], "(" + ", ".join(expected) + ")", check_file=True)

    def opened(self, data):
        bindings = []
        sample = self.bind_bytes("main", data, bindings)
        return "\n".join(bindings) + f"""
live is state (retain ((41, 65535, 2), (Some (8, false, {len(data)}, 365, 1), Some {sample})))
front is window (live, (ref, limit, issued-prefix))
prefix is observe-prefix (file, (front, none))
checked is review prefix
"""

    def test_prefix(self):
        # A positional window reads past the application quantum, leaves
        # the alias at three and never reports a 257th byte.
        data = bytes(range(256)) + b"z"
        self.compare_files(self.opened(data) + """
shared is state (share (live, ref))
alias is (41, 2)
moved is state (seek (shared, (alias, 3)))
seen is window (moved, (ref, 256, issued-prefix))
short-limit is window (moved, (ref, 255, issued-prefix))
closed is state (drop (moved, ref))
late is window (closed, (ref, limit, issued-prefix))
(
  issued-prefix, review (observe-prefix (file, (seen, none))),
  observe-prefix (file, (short-limit, none)), observe-prefix (file, (late, none)),
  reply (take (closed, (alias, none, 2, Some 2)))
)
""", [display(Some(TICKET)), display(Some((8, 41, data[:256]))),
             UNKNOWN, UNKNOWN, "FileData " + display((3, data[3:5], 5))])

    def test_empty(self):
        self.compare_files(self.opened(b"") + """
absent-ticket is initial (0, 41)
(
  checked, absent-ticket, initial (8, 0), observe-prefix ((0, 41), (front, none)),
  observe-prefix ((0, 41), (front with (ticket is absent-ticket), none))
)
""", [display(Some((8, 41, b""))), "None", "None", UNKNOWN, UNKNOWN])

    def test_errors(self):
        self.compare_files(self.opened(b"ab") + """
missing is front with (bytes is absent)
failed is observe-prefix (file, (missing, Some (-5)))
(
  checked, failed, review failed, observe-prefix (file, (missing, Some (-4095))),
  observe-prefix (file, (missing, Some (-4096))), observe-prefix (file, (missing, Some 0)),
  observe-prefix (file, (missing, Some 1)), observe-prefix (file, (missing, none)),
  observe-prefix (file, (front, Some (-5))),
  observe-prefix (file, (front with (bytes is Some (samplemain append -1)), none)),
  observe-prefix (file, (front with (bytes is Some (samplemain append 256)), none))
)
""", [display(Some((8, 41, b"ab"))), "PrefixReadFailure -5", "None",
             "PrefixReadFailure -4095", *([UNKNOWN] * 7)])

    def test_binding(self):
        # Check each component for both a successful and a failed reply.
        rows = []
        calls = []
        for i in range(len(TICKET)):
            changed = list(TICKET)
            changed[i] += 1
            rows.append(f"stale{i} is front with (ticket is Some {display(tuple(changed))})")
            calls.extend([f"observe-prefix (file, (stale{i}, none))",
                          f"observe-prefix (file, (stale{i} with (bytes is absent), Some (-5)))"])
        data = bytes(257)
        self.compare_files(self.opened(data) + "\n".join(rows) + """
missing : Optional (Int, Int, Int, Int, Int) is None
(
  front ticket, observe-prefix (file, (front with (ticket is missing), none)),
  observe-prefix (file, (front with (bytes is Some samplemain), none)),
  """ + ",\n  ".join(calls) + "\n)\n", [display(Some(TICKET)), *([UNKNOWN] * 12)])

    def test_handler(self):
        table = row(0, 0, 0)
        data = header() + table
        self.compare_files(self.opened(data) + FORMAT + """
first-table is window (live, (ref, limit, request b))
result is accept (b, first-table)
(b, request b, result, request result)
""", [table_read(1, 64), display(Some((2, 8, 41, 64, 56))),
             "NoInterpreterRequested (8, 41)", "None"])

    def test_policy(self):
        self.compare_files(self.opened(header(3, offset=257, count=2)) + FORMAT + """
denied is select-format (prefix, (checked, Some (-8), supported))
changed is Some (8, 41, samplemain append 0)
(
  b, denied, request (tables-for denied),
  select-format (prefix, (no-check, Some 0, supported)),
  select-format (prefix, (checked, none, supported)),
  select-format (prefix, (Some (9, 41, samplemain), Some 0, supported)),
  select-format (prefix, (Some (8, 42, samplemain), Some (-12), supported)),
  select-format (prefix, (changed, Some 0, supported)),
  select-format (prefix, (checked, Some 1, supported)),
  select-format (prefix, (checked, Some (-4096), supported))
)
""", [table_read(2, 257), "MainFormatFailure -8", "None", *([UNKNOWN_FORMAT] * 7)])

    def test_support(self):
        self.compare_files(self.opened(header()) + FORMAT + """
(
  b, select-format (prefix, (checked, Some 0, Some (8, 41, 0))),
  select-format (prefix, (checked, Some 0, Some (8, 41, 2))),
  select-format (prefix, (checked, Some 0, no-hooks)),
  select-format (prefix, (checked, Some 0, Some (9, 41, 1))),
  select-format (prefix, (checked, Some 0, Some (8, 42, 0))),
  select-format (prefix, (checked, Some 0, Some (8, 41, 3))),
  select-format (prefix, (checked, Some 0, Some (8, 41, -1)))
)
""", [table_read(1, 64), DECLINED, DECLINED, *([UNKNOWN_FORMAT] * 5)])

    def test_order(self):
        self.compare_files(self.opened(b"") + FORMAT + """
missing is front with (bytes is absent)
failed is observe-prefix (file, (missing, Some (-5)))
unseen is observe-prefix (file, (missing, none))
(
  selected, select-format (prefix, (checked, Some 0, no-hooks)),
  select-format (prefix, (checked, Some (-13), no-hooks)),
  select-format (failed, (checked, Some (-13), supported)),
  select-format (unseen, (checked, Some 0, supported)), request b
)
""", [DECLINED, DECLINED, "MainFormatFailure -13", "MainFormatFailure -5", UNKNOWN_FORMAT, "None"])

    def test_short(self):
        # The low count byte is enough to ask for a table. Its physical
        # absence is detected by the next read, independently of format.
        self.compare_files(self.opened(header(3)[:57]) + FORMAT + """
table-view is window (live, (ref, limit, request b))
earlier is samplemain select-index (0 .. 56)
partial is observe-prefix (file, (front with (bytes is Some earlier), none))
(b, table-view bytes, accept (b, table-view), select-format (partial, (review partial, Some 0, supported)))
""", [table_read(1, 64), "Some Empty", "ProgramError -8", DECLINED])

    def test_invalid(self):
        bindings = []
        calls = []
        for i, data in enumerate([b"x" + header()[1:], header(258), header(machine=318),
                                  header(count=0), header(width=312), header(count=1171)]):
            sample = self.bind_bytes(str(i), data, bindings)
            bindings.append(f"p{i} is observe-prefix (file, (front with (bytes is Some {sample}), none))")
            calls.append(f"select-format (p{i}, (review p{i}, Some 0, supported))")
        self.compare_files(self.opened(header()) + FORMAT + "\n".join(bindings)
                           + "\n(b, " + ", ".join(calls) + ")\n", [table_read(1, 64), *([DECLINED] * 6)])


if __name__ == "__main__":
    unittest.main()
