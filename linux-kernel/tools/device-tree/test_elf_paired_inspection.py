"""TK-X64-ELF-PAIRED-INSPECTION-001. Two immutable sets of metadata."""

import unittest

from test_device_tree import Some, display
from test_elf_files import header
from test_elf_inspection import NAME, InspectionComparison
from test_elf_interpreter import row


SPELLING = b"/ld\0"
RECORD = row(3, 120, len(SPELLING))
KEY = (8, 41, SPELLING[:-1], 9, 120, 0o555, 42)
UNKNOWN = "NoInterpreterInspection"
FILES = "UnknownFiles"
PAIR = NAME + """
resolve is linux elf64-programs interpreter-resolve
permission is linux elf64-programs interpreter-check
authorize is linux elf64-programs interpreter-authorize
retention is linux elf64-programs interpreter-retention-key
attach is linux elf64-programs inspection-attach
ask is linux elf64-programs inspection-peer-request
confirm is linux elf64-programs inspection-peer-return
pair is linux elf64-programs inspection-pair
step is main-step named
lookup is linux elf64-programs interpreter-search step
selection is (origin is lookup origin, selected is Some (9, 120, 365), error is none)
found is resolve (step, selection)
accepted is authorize (found, (permission found, Some 0))
key is retention (accepted, 42)
pending-header is attach (named, (accepted, 42, key))
answer-header is (selection is key, ticket is ask pending-header, bytes is Some head)
pending-table is confirm (pending-header, (answer-header, none))
answer-table is (selection is key, ticket is ask pending-table, bytes is Some rows)
completed is confirm (pending-table, (answer-table, none))
peer-hooks is Some (9, 42, 1)
released : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
reopened is retention (accepted, 43)
"""


class PairedInspection(InspectionComparison):
    def compare_pair(self, cases, extra="", *, head=None, rows=bytes(56), **data):
        prefix = header() + RECORD + SPELLING
        self.compare_inspection(cases, PAIR + extra, prefix=prefix, table=RECORD,
                                spelling=SPELLING, head=header(3) if head is None else head,
                                rows=rows, **data)

    def test_pair(self):
        tables = (f"PairedTables ({display(KEY)}, {display((64, RECORD))}, "
                  f"{display(header(3))}, {display(bytes(56))}, DefaultStack)")
        self.compare_pair([
            ("lookup origin", display(Some(KEY[:3]))),
            ("permission found", display(Some(KEY[:6]))),
            ("key", display(Some(KEY))),
            ("ask pending-header", display(Some((4, 9, 42, 0, 64)))),
            ("ask pending-table", display(Some((5, 9, 42, 64, 56)))),
            ("ask completed", "None"),
            ("pair (pending-header, (key, peer-hooks))", FILES),
            ("pair (pending-table, (key, peer-hooks))", FILES),
            ("pair (completed, (key, peer-hooks))", f"TwoFiles ((2, 0, 64, 1), (3, 0, 64, 1), {tables})"),
            ("pair (completed, (released, peer-hooks))", FILES),
            ("pair (completed, (reopened, peer-hooks))", FILES),
            ("pair (completed, (key, no-hooks))", FILES),
            ("pair (completed, (key, hooks))", FILES),
            ("pair (completed, (key, Some (9, 42, 0)))", "LateInterpreterMapping"),
            ("confirm (completed, (answer-table, none))", UNKNOWN),
        ])

    def test_attach(self):
        # A second valid transaction chooses the same file with a different spelling.
        self.compare_pair([
            ("denied", "InterpreterFailure -13"),
            ("retention (denied, 42)", "None"),
            ("attach (named, (denied, 42, key))", UNKNOWN),
            ("attach (named, (found, 42, key))", UNKNOWN),
            ("attach (observed, (accepted, 42, key))", UNKNOWN),
            ("attach (named, (accepted, 41, key))", UNKNOWN),
            ("attach (named, (accepted, 42, released))", UNKNOWN),
            ("attach (named, (accepted, 42, reopened))", UNKNOWN),
            ("other-key", display(Some((8, 41, b"/xx", *KEY[3:])))),
            ("attach (named, (other-choice, 42, other-key))", UNKNOWN),
            ("ask (attach (other-main, (other-choice, 42, other-key)))", display(Some((4, 9, 42, 0, 64)))),
        ], """
denied is authorize (found, (permission found, Some (-13)))
other-prefix is receive (initial, (first with (bytes is Some alternate), none))
other-ready is decide (other-prefix, (check other-prefix, Some 0, hooks))
other-table is receive (other-ready, (second, none))
other-main is receive (other-table, (third with (bytes is Some alias), none))
other-step is main-step other-main
other-search is linux elf64-programs interpreter-search other-step
other-found is resolve (other-step, selection with (origin is other-search origin))
other-choice is authorize (other-found, (permission other-found, Some 0))
other-key is retention (other-choice, 42)
""", alternate=header() + RECORD + b"/xx\0", alias=b"/xx\0")

    def test_reports(self):
        self.compare_pair([
            ("confirm (pending-header, (answer-table, none))", UNKNOWN),
            ("confirm (pending-header, (answer-header with (selection is reopened), none))", UNKNOWN),
            ("confirm (pending-header, (answer-header, Some (-13)))", UNKNOWN),
            ("confirm (pending-header, (no-header, Some (-13)))", "InterpreterInspectionError -13"),
            ("confirm (pending-header, (early, none))", "InterpreterInspectionError -5"),
            ("confirm (pending-header, (bad, none))", "InterpreterInspectionError -80"),
            ("confirm (pending-table, (answer-header, none))", UNKNOWN),
            ("confirm (pending-table, (answer-table with (selection is released), none))", UNKNOWN),
            ("confirm (pending-table, (answer-table, Some (-13)))", UNKNOWN),
            ("confirm (pending-table, (no-table, Some (-13)))", "InterpreterInspectionError -80"),
            ("confirm (pending-table, (short, none))", "InterpreterInspectionError -80"),
        ], """
no-header is answer-header with (bytes is absent)
early is answer-header with (bytes is Some (head select-index (0 .. 63)))
bad is answer-header with (bytes is Some invalid)
no-table is answer-table with (bytes is absent)
short is answer-table with (bytes is Some (rows select-index (0 .. 55)))
""", invalid=header(3, machine=0))

    def test_overlap(self):
        head = header(3, offset=60)
        rows = head[60:] + bytes(52)
        self.compare_pair([
            ("ask pending-table", display(Some((5, 9, 42, 60, 56)))),
            ("confirm (pending-table, (changed, none))", UNKNOWN),
            ("order files", display([(8, 41), (9, 42)])),
        ], """
changed is answer-table with (bytes is Some conflict)
order is linux elf64-programs program-file-order
files is pair (completed, (key, peer-hooks))
""", head=head, rows=rows, conflict=bytes(3) + b"x" + rows[4:])


if __name__ == "__main__":
    unittest.main()
