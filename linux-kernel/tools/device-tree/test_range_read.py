"""Synthetic slots, range calls, provider confirmations and copy receipts."""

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
capture is vfs range-read capture
offer is vfs range-read offer
finish-read is vfs range-read finish
begin is vfs immutable-file ranges-call
window is vfs immutable-file range-provider-request
start-read is vfs immutable-file ranges-start
start-window is vfs immutable-file ranges-window
propose is vfs immutable-file ranges-propose
piece-report is vfs immutable-file ranges-piece-report
advance is vfs immutable-file ranges-advance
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
selection is capture (process, (initial-owners, original-words))
first is start-read ((share-files, Some 2), selection)
"""
READY = """
piece is Some (view, 0, head)
proposal is propose (first, piece)
ready is advance (proposal, (Some (5, 0, 2), piece, complete))
current is (process, ready)
receipt is Some (4096, head)
success is finish-read ((share-table, share-files, receipt), ready)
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
selected-at is capture ((share-table, moved), (initial-owners, at))
positioned is start-read ((moved, Some 2), selected-at)
last-piece is Some (view, 3, tail)
last is advance (propose (positioned, last-piece), (Some (5, 3, 2), last-piece, complete))
last-owner is ((share-table, moved), last)
returned-at is finish-read ((share-table, moved, Some (8192, tail)), last)
kept is after-read returned-at
""", [
            ("first-command reference", "Some (5, 1)"),
            ("alias-command reference", "Some (5, 2)"),
            ("other-command reference", "Some (6, 1)"),
            ("start-window first", provider(5, 0)),
            ("offer (process, first)", "None"),
            ("offer current", display(Some((4096, b"ab")))),
            ("read-value success", "Some 2"),
            ("window (begin (moved, (alias-command, Some 2)))", provider(5, 2)),
            ("start-window positioned", provider(5, 3)),
            ("offer last-owner", display(Some((8192, b"de")))),
            ("read-value returned-at", "Some 2"),
            ("window (begin (kept, (first-command, Some 2)))", provider(5, 2)),
            ("window (begin (kept, (other-command, Some 2)))", provider(6, 0)),
        ])

    def test_retained_destination(self):
        # Two independent invocations have identical provider traffic.
        # The provider never receives either target address.
        self.compare_read("""
other-selection is capture (process, (initial-owners, (4, 8192, 2, nothing)))
other-start is start-read ((share-files, Some 2), other-selection)
prefix is Some (view, 0, head select-index (0 .. 1))
suffix is Some (view, 1, head select-index (1 .. 2))
initial-report is (Some (5, 0, 2), prefix, Some (view, 1, 1))
last-report is (Some (5, 0, 2), suffix, complete)
one is propose (first, prefix)
partial is advance (one, initial-report)
other-partial is advance (propose (other-start, prefix), initial-report)
two is propose (partial, suffix)
ready is advance (two, last-report)
other-ready is advance (propose (other-partial, suffix), last-report)
wrong is advance (two, (Some (5, 1, 1), suffix, complete))
original-copy is (share-table, share-files, Some (4096, head))
other-copy is (share-table, share-files, Some (8192, head))
crossed is finish-read (other-copy, ready)
""", [
            ("start-window first", provider(5, 0)),
            ("start-window other-start", provider(5, 0)),
            ("piece-report one", display((Some((5, 0, 2)), Some((VIEW, 0, b"a")), Some((VIEW, 1, 1))))),
            ("start-window partial", "None"),
            ("offer (process, partial)", "None"),
            ("piece-report two", display((Some((5, 0, 2)), Some((VIEW, 1, b"b")), None))),
            ("offer (process, ready)", display(Some((4096, b"ab")))),
            ("offer (process, other-ready)", display(Some((8192, b"ab")))),
            ("read-value (finish-read (original-copy, ready))", "Some 2"),
            ("read-value (finish-read (other-copy, other-ready))", "Some 2"),
            ("read-value crossed", "None"),
            ("read-value (finish-read (original-copy, other-ready))", "None"),
            ("window (begin (after-read crossed, (alias-command, Some 2)))", provider(5, 0)),
            ("offer (process, wrong)", "None"),
            ("read-value (finish-read (original-copy, wrong))", "None"),
        ])

    def test_provider_delivery(self):
        # A reply for the whole transfer is not the final piece receipt.
        # Recheck after a successful offer even if the copy matches.
        self.compare_read("""
hold is vfs immutable-file ranges-hold
copy-offer is vfs range-read provider-offer
finish-held is vfs range-read provider-finish
no-origin : Optional (Int, Int, Int) is None
no-piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
withdrawn is (no-origin, no-piece, complete)
origin is Some (5, 0, 2)
prefix is Some (view, 0, head select-index (0 .. 1))
suffix is Some (view, 1, head select-index (1 .. 2))
initial-report is (origin, prefix, Some (view, 1, 1))
last-report is (origin, suffix, complete)
whole is (origin, Some (view, 0, head), complete)
changed is (origin, Some (view, 1, tail select-index (1 .. 2)), complete)
other is (Some (6, 0, 2), suffix, complete)
extra is (origin, suffix, Some (view, 2, 1))
one is propose (first, prefix)
two is propose (advance (one, initial-report), suffix)
partial is hold (one, initial-report)
denied is hold (two, withdrawn)
crossed is hold (two, whole)
held is hold (two, last-report)
confirmed-owner is (share-table, share-files)
receipt is Some (4096, head)
copied is (share-table, share-files, receipt)
lost is finish-held ((share-table, share-files, receipt), (held, withdrawn))
success is finish-held (copied, (held, last-report))
""", [
            ("copy-offer (confirmed-owner, (partial, initial-report))", "None"),
            ("copy-offer (confirmed-owner, (denied, last-report))", "None"),
            ("read-value (finish-held (copied, (crossed, last-report)))", "None"),
            ("copy-offer (confirmed-owner, (held, withdrawn))", "None"),
            ("copy-offer (confirmed-owner, (held, whole))", "None"),
            ("copy-offer (confirmed-owner, (held, changed))", "None"),
            ("copy-offer (confirmed-owner, (held, other))", "None"),
            ("copy-offer (confirmed-owner, (held, extra))", "None"),
            ("copy-offer (confirmed-owner, (held, last-report))", display(Some((4096, b"ab")))),
            ("read-value lost", "None"),
            ("read-value (finish-held ((share-table, share-files, missing), (held, withdrawn)))", "None"),
            ("window (begin (after-read lost, (alias-command, Some 2)))", provider(5, 0)),
            ("read-value (finish-held ((share-table, share-files, receipt), (held, whole)))", "None"),
            ("read-value (finish-held ((share-table, share-files, Some (8192, head)), (held, last-report)))", "None"),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
            ("copy-offer ((share-table, after-read success), (held, last-report))", "None"),
        ])

    def test_delivery_progress(self):
        # TK-DEC-851. Only a matching prefix may reach the final piece.
        self.compare_read("""
wait-for-piece is vfs immutable-file ranges-await
submit-piece is vfs immutable-file ranges-submit
continue-read is vfs immutable-file ranges-continue
progress is vfs immutable-file ranges-progress
fresh-window is vfs immutable-file ranges-delivery-window
for-window? is vfs immutable-file ranges-for-window?
original-window is (5, view, 0, 2)
copy-offer is vfs range-read provider-offer
finish-held is vfs range-read provider-finish
prefix is Some (view, 0, head select-index (0 .. 1))
suffix is Some (view, 1, head select-index (1 .. 2))
initial-report is (Some (5, 0, 2), prefix, Some (view, 1, 1))
last-report is (Some (5, 0, 2), suffix, complete)
starting is wait-for-piece first
one is submit-piece (starting, prefix)
partial is continue-read (one, initial-report)
two is submit-piece (partial, suffix)
held is continue-read (two, last-report)
wrong is continue-read (one, (Some (5, 0, 2), prefix, complete))
resumed is continue-read (submit-piece (wrong, suffix), last-report)
extra is continue-read (submit-piece (held, suffix), last-report)
restart is wait-for-piece (advance (one, initial-report))
check-start is progress starting
check-part is progress partial
check-end is progress held
check-wrong is progress wrong
check-extra is progress extra
check-resumed is progress resumed
check-restart is progress restart
confirmed-owner is (share-table, share-files)
copied is (share-table, share-files, Some (4096, head))
success is finish-held (copied, (held, last-report))
""", [
            ("(check-start waiting, check-start ready)", "(true, false)"),
            ("fresh-window starting", provider(5, 0)),
            ("for-window? (starting, original-window)", "true"),
            ("(check-part waiting, check-part ready)", "(true, false)"),
            ("fresh-window partial", "None"),
            ("for-window? (partial, original-window)", "true"),
            ("for-window? (partial, (5, view, 1, 1))", "false"),
            ("copy-offer (confirmed-owner, (partial, initial-report))", "None"),
            ("read-value (finish-held (copied, (partial, last-report)))", "None"),
            ("piece-report two", display((Some((5, 0, 2)), Some((VIEW, 1, b"b")), None))),
            ("(check-end waiting, check-end ready)", "(false, true)"),
            ("fresh-window held", "None"),
            ("for-window? (held, original-window)", "true"),
            ("for-window? (held, (6, view, 0, 2))", "false"),
            (f"for-window? (held, (5, {display((*VIEW[:5], 1, *VIEW[6:]))}, 0, 2))", "false"),
            ("for-window? (held, (5, view, 1, 2))", "false"),
            ("for-window? (held, (5, view, 0, 1))", "false"),
            ("copy-offer (confirmed-owner, (held, last-report))", display(Some((4096, b"ab")))),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
            ("(check-wrong waiting, check-wrong ready)", "(false, false)"),
            ("fresh-window wrong", "None"),
            ("for-window? (wrong, original-window)", "false"),
            ("(check-resumed waiting, check-resumed ready)", "(false, false)"),
            ("(check-extra waiting, check-extra ready)", "(false, false)"),
            ("(check-restart waiting, check-restart ready)", "(false, false)"),
            ("read-value (finish-held (copied, (extra, last-report)))", "None"),
            ("copy-offer (confirmed-owner, (resumed, last-report))", "None"),
        ])

    def test_receipts(self):
        self.compare_read(READY + """
wrong-place is finish-read ((share-table, share-files, Some (8192, head)), ready)
wrong-data is finish-read ((share-table, share-files, Some (4096, tail)), ready)
no-copy is finish-read ((share-table, share-files, missing), ready)
saved : Function is { (context, command) } context
assembly : Function is { (context, call) } call
alias-context is saved (capture (process, (initial-owners, alias-words)))
other-context is saved (capture (process, (initial-owners, other-words)))
via-alias is finish-read ((share-table, share-files, receipt), (alias-context, assembly ready))
other-file is finish-read ((share-table, share-files, receipt), (other-context, assembly ready))
again is ((share-table, moved), ready)
repeated is finish-read ((share-table, moved, receipt), ready)
""", [
            ("read-value wrong-place", "None"),
            ("read-value wrong-data", "None"),
            ("read-value no-copy", "None"),
            ("read-value via-alias", "None"),
            ("read-value other-file", "None"),
            ("offer again", "None"),
            ("read-value repeated", "None"),
            ("window (begin (after-read wrong-place, (alias-command, Some 2)))", provider(5, 0)),
            ("window (begin (after-read wrong-data, (alias-command, Some 2)))", provider(5, 0)),
            ("window (begin (after-read repeated, (alias-command, Some 2)))", provider(5, 2)),
        ])

    def test_slot(self):
        # A stale table and a stale collection are independently insufficient.
        self.compare_read(READY + DROP + """
old-file is ((drop-table, share-files), ready)
old-slot is ((share-table, drop-files), ready)
closed is ((drop-table, drop-files), ready)
survivor is select-read ((drop-table, drop-files), (initial-owners, alias-words))
gone is select-read ((drop-table, drop-files), (initial-owners, original-words))
cancelled is finish-read ((drop-table, drop-files, receipt), ready)
""", [
            ("gone reference", "None"),
            ("survivor reference", "Some (5, 2)"),
            ("offer old-slot", "None"),
            ("offer old-file", "None"),
            ("offer closed", "None"),
            ("read-value (finish-read ((share-table, drop-files, receipt), ready))", "None"),
            ("read-value (finish-read ((drop-table, share-files, receipt), ready))", "None"),
            ("read-value cancelled", "None"),
            ("window (begin (after-read cancelled, (survivor, Some 2)))", provider(5, 0)),
        ])

    def test_without_copy(self):
        # EOF and zero need no copy. A short capacity is a distinct error.
        self.compare_read("""
at-end is (4, 4096, 2, Some 5)
zero is (4, 4096, 0, nothing)
end-selection is capture (process, (initial-owners, at-end))
zero-selection is capture (process, (initial-owners, zero))
ended is start-read ((share-files, nothing), end-selection)
empty-read is start-read ((share-files, nothing), zero-selection)
short is start-read ((share-files, Some 1), selection)
finished is (process, ended)
empty-owner is (process, empty-read)
refused is (process, short)
no-receipt is (share-table, share-files, missing)
returned-end is finish-read (no-receipt, ended)
returned-zero is finish-read (no-receipt, empty-read)
returned-short is finish-read (no-receipt, short)
extra is finish-read ((share-table, share-files, Some (4096, head)), ended)
misplaced is finish-read ((share-table, share-files, Some (8192, head)), ended)
""", [
            ("start-window ended", "None"),
            ("start-window empty-read", "None"),
            ("start-window short", "None"),
            ("offer finished", "None"),
            ("offer empty-owner", "None"),
            ("offer refused", "None"),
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
