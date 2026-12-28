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
RESOLVE = NAME + """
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
"""
READ = """
found is resolve (step, selection)
accepted is authorize (found, (permission found, Some 0))
key is retention (accepted, 42)
pending-header is attach (named, (accepted, 42, key))
answer-header is (selection is key, ticket is ask pending-header, bytes is Some head)
pending-table is confirm (pending-header, (answer-header, none))
answer-table is (selection is key, ticket is ask pending-table, bytes is Some rows)
completed is confirm (pending-table, (answer-table, none))
"""
PAIR = RESOLVE + """
selection is (origin is lookup origin, selected is Some (9, 120, 365), error is none)
""" + READ + """
peer-hooks is Some (9, 42, 1)
released : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
reopened is retention (accepted, 43)
"""
ALIAS = RESOLVE + """
selection is (origin is lookup origin, selected is Some (8, 404, 365), error is none)
""" + READ + """
different is answer-header with (bytes is Some changed)
order is linux elf64-programs program-file-order
files is pair (completed, (key, Some (8, 42, 1)))
"""


KEYS = """
origin is (31, 7, 42, 47, 8, 32768)
filename is spelling select-index (0 .. 3)
allowed is Some (origin, filename, 8, 124, 365, 41)
moved is Some ((31, 7, 42, 48, 8, 32768), filename, 8, 124, 365, 41)
gone : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
single is (main is allowed, retained is released)
live is single with (retained is key)
alias-key is Some (8, 41, spelling, 9, 120, 365, 42)
"""


class PairedInspection(InspectionComparison):
    def compare_pair(self, cases, extra="", *, head=None, rows=bytes(56), **data):
        prefix = header() + RECORD + SPELLING
        self.compare_inspection(cases, PAIR + extra, prefix=prefix, table=RECORD,
                                spelling=SPELLING, head=header(3) if head is None else head,
                                rows=rows, **data)

    def test_map_versions(self):
        # TK-DEC-678. A map can be required before the prefix or header.
        # Neither observation can stand in for the completed file records.
        main = [(8, 41, 124)]
        both = display([*main, (9, 42, 120)])
        self.compare_pair([
            ("primary (initial, (allowed, single))", display(main)),
            ("primary (inspect (Some (8, 43)), (allowed, single))", "Empty"),
            ("primary (initial, (moved, single))", "Empty"),
            ("primary (initial, (gone, single))", "Empty"),
            ("primary (initial, (allowed, live))", "Empty"),
            ("primary (pending, (allowed, single))", "Empty"),
            ("primary (ready, (allowed, single))", "Empty"),
            ("primary (named, (allowed, single))", "Empty"),
            ("peer (pending-header, (allowed, live))", both),
            ("peer (pending-header, (moved, live))", "Empty"),
            ("peer (pending-header, (allowed, single))", "Empty"),
            ("peer (pending-header, (allowed, live with (retained is reopened)))", "Empty"),
            ("peer (pending-header, (allowed, live with (retained is alias-key)))", "Empty"),
            ("peer (pending-header, (allowed, live with (main is gone)))", "Empty"),
            ("peer (pending-table, (allowed, live))", "Empty"),
            ("peer (completed, (allowed, live))", "Empty"),
            ("versions (pair (pending-header, (key, peer-hooks)), (allowed, live))", "Empty"),
            ("versions (pair (completed, (key, peer-hooks)), (allowed, live))", both),
        ], """
primary is linux elf64-programs inspection-main-versions
peer is linux elf64-programs inspection-peer-versions
versions is linux elf64-programs program-reader-versions
""" + KEYS)

    def test_metadata_reads(self):
        main = [(8, 41, 124)]
        both = [*main, (9, 42, 120)]
        absent = display((None, []))
        self.compare_pair([
            ("show (read-main (initial, (allowed, single)))", display((Some((6, 8, 41, 0, 256)), main))),
            ("show (read-main (pending, (allowed, single)))", absent),
            ("show (read-main (ready, (allowed, single)))", display((Some((2, 8, 41, 64, 56)), main))),
            ("show (read-main (observed, (allowed, single)))", display((Some((3, 8, 41, 120, 4)), main))),
            ("show (read-main (named, (allowed, single)))", absent),
            ("show (read-main (ready, (moved, single)))", absent),
            ("show (read-main (ready, (other, single with (main is other))))", absent),
            ("show (read-main (observed, (allowed, live)))", absent),
            ("show (read-peer (pending-header, (allowed, live)))", display((Some((4, 9, 42, 0, 64)), both))),
            ("show (read-peer (pending-table, (allowed, live)))", display((Some((5, 9, 42, 64, 56)), both))),
            ("show (read-peer (pending-table, (allowed, single)))", absent),
            ("show (read-peer (pending-table, (moved, live)))", absent),
            ("show (read-peer (pending-table, (allowed, live with (retained is alias-key))))", absent),
            ("show (read-peer (pending-table, (allowed, live with (retained is reopened))))", absent),
            ("show (read-peer (completed, (allowed, live)))", absent),
        ], KEYS + """
read-main is linux elf64-programs inspection-main-read
read-peer is linux elf64-programs inspection-peer-read
show : Function is { report } (report ticket, report versions)
other is Some (origin, filename, 8, 124, 365, 43)
""")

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

    def test_alias(self):
        # Two descriptions of one object. No bytes of the table or
        # the name are present in the short first prefix.
        head = header(offset=320)
        rows = row(3, 400, len(SPELLING))
        extra = """
alias-main is Some ((31, 7, 42, 47, 8, 32768), spelling select-index (0 .. 3), 8, 404, 365, 41)
alias-keys is (main is alias-main, retained is key)
alias-versions is linux elf64-programs inspection-peer-versions (pending-header, (alias-main, alias-keys))
different-row is answer-table with (bytes is Some altered)
incomplete is selection with (selected is Some (8, 403, 365))
small-file is resolve (step, incomplete)
small is authorize (small-file, (permission small-file, Some 0))
partial is answer-header with (bytes is Some (head select-index (0 .. 63)))
failed is answer-table with (bytes is absent)
"""
        self.compare_inspection([
            ("alias-versions", display([(8, 41, 404), (8, 42, 404)])),
            ("ask pending-header", display(Some((4, 8, 42, 0, 64)))),
            ("ask pending-table", display(Some((5, 8, 42, 320, 56)))),
            ("order files", display([(8, 41), (8, 42)])),
            ("confirm (pending-header, (different, none))", UNKNOWN),
            ("confirm (pending-table, (different-row, none))", UNKNOWN),
            ("attach (named, (small, 42, retention (small, 42)))", UNKNOWN),
            ("confirm (pending-header, (partial, none))", "InterpreterInspectionError -5"),
            ("confirm (pending-table, (failed, Some (-13)))", "InterpreterInspectionError -80"),
        ], ALIAS + extra, prefix=head, table=rows, spelling=SPELLING,
            head=head, rows=rows, changed=header(offset=320, entry=1), altered=rows[:-1] + b"x")

    def test_alias_name(self):
        # Only the raw name observed bytes 58 through 63 before the
        # second header. The two spellings agree up to the first NUL.
        prefix = header()[:58]
        spelling = b"/x\0ab\0"
        rows = row(3, 58, len(spelling))
        self.compare_inspection([
            ("lookup origin", display(Some((8, 41, b"/x")))),
            ("ask pending-table", display(Some((5, 8, 42, 64, 56)))),
            ("confirm (pending-header, (different, none))", UNKNOWN),
            ("files", "OutsideFileProfile"),
        ], ALIAS, prefix=prefix, table=rows, spelling=spelling, head=prefix + spelling,
            rows=rows, changed=prefix + b"/x\0ac\0")


if __name__ == "__main__":
    unittest.main()
