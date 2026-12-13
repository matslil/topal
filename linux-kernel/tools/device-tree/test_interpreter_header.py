"""TK-X64-ELF-HEADER-001. A first read on invented data with no executable identity."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, PROGRAM, SELECTION, TABLE, WINDOW, fields, row
from test_interpreter_lookup import BINDINGS
from test_path_search import BASE, TREE
from test_retained_file import HOLD


READER = WINDOW + HOLD + """
choice is linux elf64-programs interpreter-retention-key
prepare is linux elf64-programs interpreter-header-start
issue is linux elf64-programs interpreter-header-request
consume is linux elf64-programs interpreter-header-read
"""
UNKNOWN = "UnknownHeader"
SHORT = "HeaderReadFailure -5"
TICKET = (4, 5, 42, 0, 64)


def complete(key, data):
    return "InterpreterHeaderData " + display((key, data))


class HeaderComparison(PublishedComparison):
    def compare_header(self, source, expected, *, walk=False):
        modules = [TABLE, SELECTION, FILE]
        if walk:
            modules.append(TREE)
        self.compare_text(source, LINUX_LIBRARY + POLICY + VFS_LIBRARY, modules,
                          "(" + ", ".join(expected) + ")", check_file=True)

    def prepared(self, data):
        # Isolate the header reader with a fixed namespace answer. Vary
        # only the second file and its reported size, keeping both live.
        sample = fields(64, 56, 1) + row(3, 120, 3) + b"ld\0"
        bindings = []
        main = self.bind_bytes("main", sample, bindings)
        other = self.bind_bytes("other", data, bindings)
        return PROGRAM + READER + "\n".join(bindings) + f"""
choose is linux elf64-programs interpreter-resolve
check is linux elf64-programs interpreter-check
allow is linux elf64-programs interpreter-authorize
live is state (retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {main})))
a is start file
b is accept (a, window (live, (ref, limit, request a)))
c is accept (b, window (live, (ref, limit, request b)))
d is accept (c, window (live, (ref, limit, request c)))
found is choose (d, (origin is for-lookup d, selected is Some (5, {len(data)}, 365), error is none))
admitted is allow (found, (check found, Some 0))
key is choice (admitted, 42)
held is hold (live, (reference is ref, selection is key, metadata is Some (5, false, {len(data)}, 365, 1), bytes is Some {other}, maximum is 65535, quantum is 1))
pending is prepare (admitted, (42, held-key held))
ticket is issue pending
report is inspect-held (held, (64, ticket))
result is consume (pending, (report, none))
"""


class InterpreterHeader(HeaderComparison):
    def test_from_lookup(self):
        # Three main file reads, two links, an execution decision and
        # an independent file with a one-byte application read quantum.
        path = b"/lib64/alias"
        sample = fields(64, 56, 1) + row(3, 120, len(path) + 1) + path + b"\0"
        data = bytes(range(65, 129))
        bindings = []
        main = self.bind_bytes("main", sample, bindings)
        interpreter = self.bind_bytes("other", data, bindings)
        key = (8, 41, path, 5, len(data), 365, 42)
        self.compare_header(BASE + BINDINGS + READER + "\n".join(bindings) + f"""
opened is state (retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {main})))
live is state (seek (opened, (ref, 120)))
a is start image
b is accept (a, window (live, (ref, limit, request a)))
c is accept (b, window (live, (ref, limit, request b)))
d is accept (c, window (live, (ref, limit, request c)))
found is choose (d, observe (ready, query d))
admitted is allow (found, (check found, Some 0))
key is choice (admitted, 42)
held is hold (live, (reference is ref, selection is key, metadata is Some (5, false, 64, 365, 1), bytes is Some {interpreter}, maximum is 65535, quantum is 1))
pending is prepare (admitted, (42, held-key held))
ticket is issue pending
report is inspect-held (held, (64, ticket))
result is consume (pending, (report, no-error))
current is held-key held
closed is release held
late is inspect-held (closed, (64, ticket))
original is take (live, (ref, no-error, 64, Some 2))
(
  key, ticket, result, issue result, current, closed, consume (pending, (late, no-error)), reply original
)
""", [display(Some(key)), display(Some(TICKET)), complete(key, data), "None",
             display(Some(key)), "RetentionReleased", UNKNOWN, "FileData " + display((120, b"/l", 122))],
                            walk=True)

    def test_short(self):
        self.compare_header(self.prepared(b"x" * 63) + """
(
  ticket, result, issue result, consume (result, (report, none)),
  consume (pending, (report with (bytes is Some (sampleother append 120)), none)),
  release held
)
""", [display(Some(TICKET)), SHORT, "None", UNKNOWN, UNKNOWN, "RetentionReleased"])

    def test_eof(self):
        self.compare_header(self.prepared(b"") + """
limited is inspect-held (held, (63, ticket))
(report bytes, result, limited bytes, consume (pending, (limited, none)), release held)
""", ["Some Empty", SHORT, "None", UNKNOWN, "RetentionReleased"])

    def test_longer(self):
        data = bytes(range(66))
        key = (8, 41, b"ld", 5, len(data), 365, 42)
        self.compare_header(self.prepared(data) + """
over is report with (bytes is Some sampleother)
(result, consume (pending, (over, none)), release held)
""", [complete(key, data[:64]), UNKNOWN, "RetentionReleased"])

    def test_acquisition(self):
        self.compare_header(self.prepared(b"123") + """
none-held : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
name : List Int is (empty append 108) append 100
other is Some (8, 41, name, 5, 3, 365, 43)
denied is allow (found, (check found, Some (-13)))
(
  ticket, choice (denied, 42), choice (found, 42), choice (admitted, 0), choice (admitted, 41),
  prepare (found, (42, key)), prepare (denied, (42, key)), prepare (admitted, (42, none-held)),
  prepare (admitted, (42, other)), prepare (admitted, (43, key)),
  prepare (admitted, (42, Some (8, 41, name, 5, 3, 420, 42))),
  prepare (admitted, (42, Some (8, 41, name, 5, 4, 365, 42))),
  prepare (admitted, (42, Some (8, 41, name, 6, 3, 365, 42))),
  prepare (admitted, (42, Some (8, 41, empty, 5, 3, 365, 42))),
  prepare (admitted, (42, Some (8, 40, name, 5, 3, 365, 42))),
  prepare (admitted, (42, Some (9, 41, name, 5, 3, 365, 42)))
)
""", [display(Some(TICKET)), *(["None"] * 4), *([UNKNOWN] * 11)])

    def test_reply(self):
        self.compare_header(self.prepared(b"xyz") + """
none-held : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
no-ticket : Optional (Int, Int, Int, Int, Int) is None
wrong is report with (selection is Some (8, 41, empty, 5, 3, 365, 42))
(
  result, consume (pending, (wrong, none)),
  consume (pending, (report with (selection is none-held), none)),
  consume (pending, (report with (ticket is no-ticket), none)),
  consume (pending, (report with (ticket is Some (3, 5, 42, 0, 64)), none)),
  consume (pending, (report with (ticket is Some (4, 8, 42, 0, 64)), none)),
  consume (pending, (report with (ticket is Some (4, 5, 41, 0, 64)), none)),
  consume (pending, (report with (ticket is Some (4, 5, 42, 1, 64)), none)),
  consume (pending, (report with (ticket is Some (4, 5, 42, 0, 3)), none)),
  consume (pending, (report with (bytes is Some (empty append -1)), none)),
  consume (pending, (report with (bytes is Some (empty append 256)), none))
)
""", [SHORT, *([UNKNOWN] * 10)])

    def test_errors(self):
        self.compare_header(self.prepared(b"xyz") + """
unseen is report with (bytes is absent)
stale is unseen with (ticket is Some (4, 5, 41, 0, 64))
(
  result, consume (pending, (unseen, Some (-12))), consume (pending, (unseen, Some (-4095))),
  consume (pending, (stale, Some (-12))), consume (pending, (report, Some (-12))),
  consume (pending, (unseen, none)), consume (pending, (unseen, Some 0)),
  consume (pending, (unseen, Some 1)), consume (pending, (unseen, Some (-4096))), release held
)
""", [SHORT, "HeaderReadFailure -12", "HeaderReadFailure -4095", *([UNKNOWN] * 6), "RetentionReleased"])


if __name__ == "__main__":
    unittest.main()
