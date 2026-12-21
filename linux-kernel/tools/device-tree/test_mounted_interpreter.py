"""TK-X64-ELF-FILES-001. Invented metadata and read-only interval arithmetic."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import UNKNOWN_FILES, header
from test_elf_interpreter import FILE, row
from test_elf_loads import LOADS, load_data
from test_elf_placement import pages
from test_exec_lookup import LOOKUP, TREE
from test_program_input import AUXILIARY, COPY, LIBRARIES, READ_MODULES
from test_program_mount import SUBMITTED, mounted_source
from test_program_records import CAPTURE
from test_range_main import BACKING, MainComparison, PRIVATE
from test_range_retained_window import WINDOW
from test_range_retention import KEY, PATH, PEER


SPELLING = PATH + b"\0"
RECORD = row(3, 120, len(SPELLING))
MAIN = header(entry=17) + RECORD + SPELLING
HEADER = header(3, entry=2**32 + 7)
TABLE = bytes(56)


def main_view(size):
    return (*BACKING[:6], size, *BACKING[7:])


PLACEMENT = """
inputs is linux elf64-programs program-load-inputs
fresh is derive ((opening, identity original), limits)
peer-now is stop-held second
current is inputs (result, (fresh target, held-key peer-now))
place is policy elf-loads place-program
unoccupied : List (Int, Int) is Empty
offers is (Some (101, 41, 4096), Some (102, 42, 8192), 4096, 4096, 12288, unoccupied)
layout is place ((current order, current main, current interpreter), offers)
"""


class MountedInterpreter(MainComparison):
    def test_pair(self):
        view = main_view(len(MAIN))
        tables = (f"PairedTables ({display(KEY)}, {display((64, RECORD))}, "
                  f"{display(HEADER)}, {display(TABLE)}, DefaultStack)")
        expected = f"TwoFiles ((2, 17, 64, 1), (3, {2**32 + 7}, 64, 1), {tables})"
        self.compare_pair([
            ("admission filename", display(SUBMITTED + bytes(1))),
            ("prefix-ticket", display(Some((6, 101, 41, 0, 256)))),
            ("ask-main prefix-window", display(Some((41, view, 0, len(MAIN))))),
            ("ticket-for table-step", display(Some((2, 101, 41, 64, 56)))),
            ("ask-main table-window", display(Some((41, view, 64, 56)))),
            ("ticket-for name-step", display(Some((3, 101, 41, 120, len(SPELLING))))),
            ("ask-main name-window", display(Some((41, view, 120, len(SPELLING))))),
            ("walk origin", display(Some(KEY[:3]))),
            ("handoff link-walk", display(Some((7, b"link", True, 40)))),
            ("handoff last-walk", display(Some((7, b"ld", True, 39)))),
            ("permission found", display(Some(KEY[:6]))),
            ("permission unresolved", "None"),
            ("denial", "InterpreterFailure -13"),
            ("denied-key", "None"),
            ("held-key rejected", "None"),
            ("held-key held", display(Some(KEY))),
            ("header-ticket", display(Some((4, 102, 42, 0, 64)))),
            ("ask-held header-window", display(Some((42, PEER, 0, 64)))),
            ("table-ticket", display(Some((5, 102, 42, 64, 56)))),
            ("ask-held second-window", display(Some((42, PEER, 64, 56)))),
            ("result", expected),
            ("late", UNKNOWN_FILES),
            ("released", "RangeRetentionReleased"),
            ("drop original", "RangeMainReleased"),
        ])

    def compare_pair(self, cases, extra="", *, read_only=False):
        # Five windows. Each answer comes from the previous private state.
        # The file contents, policy and storage confirmations are invented.
        modules = list(READ_MODULES)
        main, record, head, table = MAIN, RECORD, HEADER, TABLE
        if read_only:
            modules.insert(modules.index(AUXILIARY), LOADS)
            record = row(3, 176, len(SPELLING)) + load_data(0, 0, 186, 300, 4096)
            main = header(3, count=2) + record + SPELLING
            head = header(3)
            table = load_data(0, 8192, 120, 120, 4096)
        bindings = []
        for label, data in [("front", main), ("record", record), ("spelling", SPELLING),
                            ("header", head), ("table", table)]:
            self.bind_bytes(label, data, bindings)
        source = (mounted_source(main_view(len(main)), b"app") + "approved is selection opening\n"
                  + PRIVATE + COPY + CAPTURE + WINDOW + "\n".join(bindings))
        self.compare_main(cases, f"""
permit is startup exec request-inspect
file-for is startup exec inspection-file
permitted is file-for (permit ((copied, bound), (checked is approved, status is Some 0)))
select-name is policy elf-interpreter select-interpreter
ticket-for is linux elf64-programs program-request
begin-main is vfs immutable-file range-main-window
ask-main is vfs immutable-file range-main-request
advance-main is vfs immutable-file range-main-advance
answer-main is vfs immutable-file range-main-answer
stop-main is vfs immutable-file range-main-stop
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
prefix-ticket is linux elf64-programs program-prefix-for permitted
prefix-window is begin-main (main, (256, prefix-ticket))
first-piece is Some (backing, 0, samplefront)
front is advance-main ((prefix-window, first-piece), (Some (41, 0, {len(main)}), first-piece, done))
prefix is linux elf64-programs program-observe-for (permitted, (answer-main front, absent))
checked is linux elf64-programs program-prefix-check prefix
format is linux elf64-programs program-format (prefix, (checked, Some 0, Some (101, 41, 1)))
table-step is linux elf64-programs program-format-step format
table-window is begin-main (stop-main front, ({len(record)}, ticket-for table-step))
row-piece is Some (backing, 64, samplerecord)
first-table is advance-main ((table-window, row-piece), (Some (41, 64, {len(record)}), row-piece, done))
records is capture (table-step, answer-main first-table)
name-step is progress records
name-window is begin-main (stop-main first-table, (256, ticket-for name-step))
name-piece is Some (backing, {64 + len(record)}, samplespelling)
name-read is advance-main ((name-window, name-piece), (Some (41, {64 + len(record)}, {len(SPELLING)}), name-piece, done))
named is finish-name (records, answer-main name-read)
original is stop-main name-read
step is progress named
walk is linux elf64-programs interpreter-search step
handoff is vfs namespace namespace-search-delegation
link-walk is vfs namespace namespace-begin-search (ready, (walk origin, walk budget))
link : List Int is {display(b"link")}
last-walk is vfs namespace namespace-resume-search (link-walk, Some ((7, link, true, 40), ld, blank))
final is (7, ld, true, 39)
peer is {display(PEER)}
observed is Some (final, 8, peer, (10, 11, 1024, 2), (0, 0, 0, 0, 0, 0))
pinned is vfs immutable-file range-pin-member (observed, Some (walk origin, final, 8, peer, 102))
resolved is vfs namespace namespace-select-search (last-walk, vfs immutable-file range-member-choice pinned)
choose is linux elf64-programs interpreter-resolve
permission is linux elf64-programs interpreter-check
authorize is linux elf64-programs interpreter-authorize
retention is linux elf64-programs interpreter-retention-key
unresolved is choose (step, vfs namespace namespace-end-search (last-walk, walk))
found is choose (step, vfs namespace namespace-end-search (resolved, walk))
denial is authorize (found, (permission found, Some (-13)))
denied-key is retention (denial, 42)
accepted is authorize (found, (permission found, Some 0))
key is retention (accepted, 42)
retain is vfs immutable-file range-retain
held-key is vfs immutable-file range-retained-key
release is vfs immutable-file range-release-retained
peer-grant is (confirmed is key, query is final, view is peer, maximum is 4096, capacity is 64)
rejected is retain ((original, pinned, denied-key), peer-grant)
held is retain ((original, pinned, key), peer-grant)
prepared is linux elf64-programs interpreter-header-start (accepted, (42, held-key held))
header-ticket is linux elf64-programs interpreter-header-request prepared
header-window is inspect-held (held, (64, header-ticket))
second-piece is Some (peer, 0, sampleheader)
header-read is advance-held ((header-window, second-piece), (Some (42, 0, 64), second-piece, done))
first-read is linux elf64-programs interpreter-header-read (prepared, (answer-held header-read, absent))
next is plan (named, first-read)
table-ticket is ask next
second-window is inspect-held (stop-held header-read, (56, table-ticket))
last-piece is Some (peer, 64, sampletable)
second is advance-held ((second-window, last-piece), (Some (42, 64, 56), last-piece, done))
completed is linux elf64-programs interpreter-table-read (next, (answer-held second, absent))
files is linux elf64-programs program-files
result is files (format, (pair (named, (completed, held-key second)), Some (102, 42, 1)))
released is release second
late is files (format, (pair (named, (completed, held-key released)), Some (102, 42, 1)))
""" + extra, source=source, libraries=LIBRARIES + VFS_LIBRARY, modules=(*modules, LOOKUP, FILE, TREE))

    def test_placement(self):
        # Neither interval is executable. A layout alone supplies no entry.
        main = pages((101, 41, 186, 3, 0, 64, 2), 4096, None, (4160, True),
                     [(1, 4, 0, 186, 4096, 4282, 4396, 4096, 8192, 4096)])
        peer = pages((102, 42, 120, 3, 0, 64, 1), 0, None, (8256, True),
                     [(0, 4, 0, 120, 8192, 8312, 8312, 8192, 12288, 4096)])
        self.compare_pair([
            ("ask-main table-window", display(Some((41, main_view(186), 64, 112)))),
            ("ticket-for name-step", display(Some((3, 101, 41, 176, 10)))),
            ("current order", display([(101, 41), (102, 42)])),
            ("current versions", display([(101, 41, 186), (102, 42, 120)])),
            ("layout", f"PairedPages ({main}, {peer})"),
            ("policy elf-loads program-startup layout", "None"),
            ("changed versions", "Empty"),
            ("no-main versions", "Empty"),
            ("no-peer versions", "Empty"),
            ("place ((no-peer order, no-peer main, no-peer interpreter), offers)", "InvalidFileOrder"),
            ("release peer-now", "RangeRetentionReleased"),
            ("drop original", "RangeMainReleased"),
        ], PLACEMENT + """
later is derive ((opening, identity original), (other, 8388608, 8388608))
changed is inputs (result, (later target, held-key peer-now))
lost is derive ((opening, identity (drop original)), limits)
no-main is inputs (result, (lost target, held-key peer-now))
no-peer is inputs (result, (fresh target, held-key released))
""", read_only=True)


if __name__ == "__main__":
    unittest.main()
