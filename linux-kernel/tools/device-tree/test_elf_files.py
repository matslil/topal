"""LK-X64-ELF-006. Synthetic file records without code or load segments."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, PROGRAM, SELECTION, TABLE, WINDOW


PREFIX = """
initial is linux elf64-programs program-prefix-request
observe-prefix is linux elf64-programs program-prefix-read
review is linux elf64-programs program-prefix-check
issued-prefix is initial file
"""
UNKNOWN = "UnknownPrefix"
TICKET = (6, 8, 41, 0, 256)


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


if __name__ == "__main__":
    unittest.main()
