"""TK-DEC-847. The x86-64 range binding with synthetic slots and copy receipts."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptor_handoff import MODULES
from test_descriptor_seek import TABLE_ONLY
from test_device_tree import Some, display
from test_range_file import VIEW
from test_range_files import DROP, EDIT, FILES, FIRST, SECOND, SHARE, provider


BINDING = ADAPTER.with_name("range-read.t")
OPENED = (TABLE_ONLY + FILES + f"view is {display(VIEW)}\n" + FIRST + SECOND + EDIT + SHARE)
START = f"""
select-read is vfs range-read request
offer is vfs range-read offer
finish-read is vfs range-read finish
begin is vfs immutable-file ranges-call
window is vfs immutable-file range-provider-request
propose is vfs immutable-file range-provider-collect
advance is vfs immutable-file range-provider-advance
after-read : Function is {{ (updated-files, value) }} updated-files
read-value : Function is {{ (updated-files, value) }} value
missing : Optional (Int, List Int) is None
complete : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
head : List Int is {display(b"ab")}
tail : List Int is {display(b"de")}
process is (share-table, share-files)
original-words is (4, 4096, 2, nothing)
alias-words is (6, 4096, 2, nothing)
other-words is (5, 4096, 2, nothing)
first-command is select-read (process, (initial-owners, original-words))
alias-command is select-read (process, (initial-owners, alias-words))
other-command is select-read (process, (initial-owners, other-words))
first is begin (share-files, (first-command, Some 2))
"""
READY = """
piece is Some (view, 0, head)
proposal is propose (first, piece)
ready is advance (proposal, (Some (5, 0, 2), piece, complete))
current is (share-table, share-files, ready)
receipt is Some (4096, head)
success is finish-read (current, (initial-owners, original-words, receipt))
moved is after-read success
"""


class RangeRead(PublishedComparison):
    show_stages = True

    def compare_read(self, body, cases):
        calls, expected = zip(*cases, strict=True)
        source = OPENED + START + body + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(source, VFS_LIBRARY, [*MODULES, BINDING],
                          "(" + ", ".join(expected) + ")", check_file=True, separate_libraries=True)

    def test_request(self):
        # A high descriptor word still selects the low 32 bits.
        # Streams, immediate errors and an absent owner stay outside this path.
        self.compare_read("""
high is select-read (process, (initial-owners, (4294967300, 4096, 3, Some 1)))
absent-slot is select-read (process, (initial-owners, (7, 4096, 2, nothing)))
unowned is select-read ((share-table, files), (initial-owners, original-words))
stream is select-read (process, (initial-owners, (0, 4096, 2, nothing)))
negative is select-read (process, (initial-owners, (4, 4096, 2, Some 18446744073709551615)))
""", [
            ("high reference", "Some (5, 1)"),
            ("high offset", "Some 1"),
            ("high count", "3"),
            ("window (begin (share-files, (high, Some 3)))", provider(5, 1, 3)),
            ("absent-slot reference", "None"),
            ("unowned reference", "None"),
            ("stream reference", "None"),
            ("negative reference", "None"),
        ])

    def test_positions(self):
        self.compare_read(READY + """
at is (6, 8192, 2, Some 3)
command-at is select-read ((share-table, moved), (initial-owners, at))
positioned is begin (moved, (command-at, Some 2))
last-piece is Some (view, 3, tail)
last is advance (propose (positioned, last-piece), (Some (5, 3, 2), last-piece, complete))
last-owner is (share-table, moved, last)
returned-at is finish-read (last-owner, (initial-owners, at, Some (8192, tail)))
kept is after-read returned-at
""", [
            ("first-command reference", "Some (5, 1)"),
            ("alias-command reference", "Some (5, 2)"),
            ("other-command reference", "Some (6, 1)"),
            ("window first", provider(5, 0)),
            ("offer ((share-table, share-files, first), (initial-owners, original-words))", "None"),
            ("offer (current, (initial-owners, original-words))", display(Some((4096, b"ab")))),
            ("read-value success", "Some 2"),
            ("window (begin (moved, (alias-command, Some 2)))", provider(5, 2)),
            ("window positioned", provider(5, 3)),
            ("offer (last-owner, (initial-owners, at))", display(Some((8192, b"de")))),
            ("read-value returned-at", "Some 2"),
            ("window (begin (kept, (first-command, Some 2)))", provider(5, 2)),
            ("window (begin (kept, (other-command, Some 2)))", provider(6, 0)),
        ])

    def test_receipts(self):
        self.compare_read(READY + """
wrong-place is finish-read (current, (initial-owners, original-words, Some (8192, head)))
wrong-data is finish-read (current, (initial-owners, original-words, Some (4096, tail)))
no-copy is finish-read (current, (initial-owners, original-words, missing))
via-alias is finish-read (current, (initial-owners, alias-words, receipt))
other-file is finish-read (current, (initial-owners, other-words, receipt))
again is (share-table, moved, ready)
repeated is finish-read (again, (initial-owners, original-words, receipt))
""", [
            ("read-value wrong-place", "None"),
            ("read-value wrong-data", "None"),
            ("read-value no-copy", "None"),
            ("read-value via-alias", "None"),
            ("read-value other-file", "None"),
            ("offer (again, (initial-owners, original-words))", "None"),
            ("read-value repeated", "None"),
            ("window (begin (after-read wrong-place, (alias-command, Some 2)))", provider(5, 0)),
            ("window (begin (after-read wrong-data, (alias-command, Some 2)))", provider(5, 0)),
            ("window (begin (after-read repeated, (alias-command, Some 2)))", provider(5, 2)),
        ])

    def test_slot(self):
        # A stale table and a stale collection are independently insufficient.
        self.compare_read(READY + DROP + """
old-slot is (drop-table, share-files, ready)
old-file is (share-table, drop-files, ready)
closed is (drop-table, drop-files, ready)
survivor is select-read ((drop-table, drop-files), (initial-owners, alias-words))
gone is select-read ((drop-table, drop-files), (initial-owners, original-words))
cancelled is finish-read (closed, (initial-owners, original-words, receipt))
""", [
            ("gone reference", "None"),
            ("survivor reference", "Some (5, 2)"),
            ("offer (old-slot, (initial-owners, original-words))", "None"),
            ("offer (old-file, (initial-owners, original-words))", "None"),
            ("offer (closed, (initial-owners, original-words))", "None"),
            ("read-value (finish-read (old-slot, (initial-owners, original-words, receipt)))", "None"),
            ("read-value (finish-read (old-file, (initial-owners, original-words, receipt)))", "None"),
            ("read-value cancelled", "None"),
            ("window (begin (after-read cancelled, (survivor, Some 2)))", provider(5, 0)),
        ])

    def test_without_copy(self):
        # EOF and zero need no copy. A short capacity is a distinct error.
        self.compare_read("""
at-end is (4, 4096, 2, Some 5)
zero is (4, 4096, 0, nothing)
end-command is select-read (process, (initial-owners, at-end))
zero-command is select-read (process, (initial-owners, zero))
ended is begin (share-files, (end-command, nothing))
empty-read is begin (share-files, (zero-command, nothing))
short is begin (share-files, (first-command, Some 1))
finished is (share-table, share-files, ended)
empty-owner is (share-table, share-files, empty-read)
refused is (share-table, share-files, short)
returned-end is finish-read (finished, (initial-owners, at-end, missing))
returned-zero is finish-read (empty-owner, (initial-owners, zero, missing))
returned-short is finish-read (refused, (initial-owners, original-words, missing))
extra is finish-read (finished, (initial-owners, at-end, Some (4096, head)))
misplaced is finish-read (finished, (initial-owners, at-end, Some (8192, head)))
""", [
            ("window ended", "None"),
            ("window empty-read", "None"),
            ("window short", "None"),
            ("offer (finished, (initial-owners, at-end))", "None"),
            ("offer (empty-owner, (initial-owners, zero))", "None"),
            ("offer (refused, (initial-owners, original-words))", "None"),
            ("read-value returned-end", "Some 0"),
            ("read-value returned-zero", "Some 0"),
            ("read-value returned-short", "Some -14"),
            ("read-value extra", "None"),
            ("read-value misplaced", "None"),
            ("window (begin (after-read returned-end, (first-command, Some 2)))", provider(5, 0)),
            ("window (begin (after-read returned-short, (alias-command, Some 2)))", provider(5, 0)),
        ])


if __name__ == "__main__":
    unittest.main()
