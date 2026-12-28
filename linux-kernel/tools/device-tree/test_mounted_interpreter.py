"""TK-X64-ELF-FILES-001. Read-only metadata and contents without mappings."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import UNKNOWN_FILES, header
from test_elf_interpreter import FILE, row
from test_elf_loads import LOADS, load_data
from test_elf_placement import pages
from test_exec_lookup import CALLER, LOOKUP, TREE
from test_program_input import AUXILIARY, COPY, LIBRARIES, READ_MODULES
from test_program_mount import SUBMITTED, mounted_source
from test_program_ranges import CLOSED, READERS
from test_range_main import BACKING, MainComparison, PRIVATE
from test_range_retention import KEY, PATH, PEER


SPELLING = PATH + b"\0"
RECORD = row(3, 120, len(SPELLING))
MAIN = header(entry=17) + RECORD + SPELLING
HEADER = header(3, entry=2**32 + 7)
TABLE = bytes(56)


def main_view(size):
    return (*BACKING[:6], size, *BACKING[7:])


def read_only_layout():
    main = pages((101, 41, 186, 3, 0, 64, 2), 4096, None, (4160, True),
                 [(1, 4, 0, 186, 4096, 4282, 4396, 4096, 8192, 4096)])
    peer = pages((102, 42, 120, 3, 0, 64, 1), 0, None, (8256, True),
                 [(0, 4, 0, 120, 8192, 8312, 8312, 8192, 12288, 4096)])
    return f"PairedPages ({main}, {peer})"


PLACEMENT = """
inputs is linux elf64-programs program-reader-inputs
versions-for is linux elf64-programs program-reader-versions
readers is stop-read second
held-now is keys readers
fresh is still-current (opening, (held-now main, caller))
current is inputs (result, (fresh, held-now))
observe is startup exec request-owners
approval is (main is approved, retained is key, versions is current versions)
original-choices is (copied, approval)
successor is Some (31, 8)
owners is observe (original-choices, (held-now, caller, successor))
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
            ("ask-read prefix-window", display(Some((41, view, 0, len(MAIN))))),
            ("ticket-for prefix", "None"),
            ("ticket-for table-step", display(Some((2, 101, 41, 64, 56)))),
            ("ask-read table-window", display(Some((41, view, 64, 56)))),
            ("ticket-for name-step", display(Some((3, 101, 41, 120, len(SPELLING))))),
            ("ask-read name-window", display(Some((41, view, 120, len(SPELLING))))),
            ("walk origin", display(Some(KEY[:3]))),
            ("handoff link-walk", display(Some((7, b"link", True, 40)))),
            ("handoff last-walk", display(Some((7, b"ld", True, 39)))),
            ("permission found", display(Some(KEY[:6]))),
            ("permission unresolved", "None"),
            ("denial", "InterpreterFailure -13"),
            ("denied-key", "None"),
            ("rejected", "NoProgramRanges"),
            ("crossed", "NoProgramRanges"),
            ("ask-read held", "None"),
            ("acquired main", display(Some((CALLER, SUBMITTED, 101, len(MAIN), 493, 41)))),
            ("acquired retained", display(Some(KEY))),
            ("header-ticket", display(Some((4, 102, 42, 0, 64)))),
            ("ask-read header-window", display(Some((42, PEER, 0, 64)))),
            ("table-ticket", display(Some((5, 102, 42, 64, 56)))),
            ("ask-read second-window", display(Some((42, PEER, 64, 56)))),
            ("result", expected),
            ("late", UNKNOWN_FILES),
            ("released", CLOSED),
            ("gone main", "None"),
            ("gone retained", "None"),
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
                  + PRIVATE + COPY + READERS + "\n".join(bindings))
        self.compare_main(cases, f"""
permit is startup exec request-inspect
file-for is startup exec inspection-file
permitted is file-for (permit ((copied, bound), (checked is approved, status is Some 0)))
select-name is policy elf-interpreter select-interpreter
ticket-for is linux elf64-programs inspection-request
accept-window is linux elf64-programs inspection-return
attach is vfs immutable-file range-program-attach
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
inspecting is linux elf64-programs inspection-begin permitted
prefix-ticket is ticket-for inspecting
prefix-window is begin-read (single-file main, (256, prefix-ticket))
first-piece is Some (backing, 0, samplefront)
front is confirm-read ((prefix-window, first-piece), (Some (41, 0, {len(main)}), first-piece, done))
prefix is accept-window (inspecting, (answer-read front, absent))
checked is linux elf64-programs inspection-policy prefix
table-step is linux elf64-programs inspection-decide (prefix, (checked, Some 0, Some (101, 41, 1)))
table-window is begin-read (stop-read front, ({len(record)}, ticket-for table-step))
row-piece is Some (backing, 64, samplerecord)
first-table is confirm-read ((table-window, row-piece), (Some (41, 64, {len(record)}), row-piece, done))
name-step is accept-window (table-step, (answer-read first-table, absent))
name-window is begin-read (stop-read first-table, (256, ticket-for name-step))
name-piece is Some (backing, {64 + len(record)}, samplespelling)
name-read is confirm-read ((name-window, name-piece), (Some (41, {64 + len(record)}, {len(SPELLING)}), name-piece, done))
name-answer is answer-read name-read
named is accept-window (name-step, (name-answer, absent))
step is linux elf64-programs inspection-main named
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
peer-grant is (confirmed is key, query is final, view is peer, maximum is 4096, capacity is 64)
rejected is attach ((name-read, pinned, denied-key), (name-answer, peer-grant))
crossed is attach ((name-read, pinned, key), (answer-read first-table, peer-grant))
held is attach ((name-read, pinned, key), (name-answer, peer-grant))
acquired is keys held
prepared is linux elf64-programs inspection-attach (named, (accepted, 42, acquired retained))
ask-peer is linux elf64-programs inspection-peer-request
advance-peer is linux elf64-programs inspection-peer-return
header-ticket is ask-peer prepared
header-window is begin-read (held, (64, header-ticket))
second-piece is Some (peer, 0, sampleheader)
header-read is confirm-read ((header-window, second-piece), (Some (42, 0, 64), second-piece, done))
next is advance-peer (prepared, (peer-answer header-read, absent))
table-ticket is ask-peer next
second-window is begin-read (stop-read header-read, (56, table-ticket))
last-piece is Some (peer, 64, sampletable)
second is confirm-read ((second-window, last-piece), (Some (42, 64, 56), last-piece, done))
completed is advance-peer (next, (peer-answer second, absent))
files is linux elf64-programs inspection-pair
read-keys is keys second
result is files (completed, (read-keys retained, Some (102, 42, 1)))
released is close-files second
gone is closed-keys released
late is files (completed, (gone retained, Some (102, 42, 1)))
""" + extra, source=source, libraries=LIBRARIES + VFS_LIBRARY, modules=(*modules, LOOKUP, FILE, TREE))

    def test_placement(self):
        # Neither interval is executable. A layout alone supplies no entry.
        self.compare_pair([
            ("ask-read table-window", display(Some((41, main_view(186), 64, 112)))),
            ("ticket-for name-step", display(Some((3, 101, 41, 176, 10)))),
            ("current order", display([(101, 41), (102, 42)])),
            ("current versions", display([(101, 41, 186), (102, 42, 120)])),
            ("layout", read_only_layout()),
            ("policy elf-loads program-startup layout", "None"),
            ("for-load selection", display(Some((CALLER, 101, 41, 186)))),
            ("owners running", display(Some(CALLER))),
            ("owners successor", display(Some((31, 8)))),
            ("owners files", display([(101, 41, 186), (102, 42, 120)])),
            ("refused files", "Empty"),
            ("startup exec request-selection replacement-copy", display(Some((CALLER, 101, 41, 186)))),
            ("renamed files", "Empty"),
            ("reserved", f"ReservedPages ({read_only_layout()}, 12288, 16384)"),
            ("attempt", "NoLoadSession"),
            ("changed versions", "Empty"),
            ("no-main versions", "Empty"),
            ("no-peer versions", "Empty"),
            ("place ((no-peer order, no-peer main, no-peer interpreter), offers)", "InvalidFileOrder"),
            ("close-files readers", CLOSED),
        ], PLACEMENT + """
space is (main is Some (101, 41, 4096), interpreter is Some (102, 42, 8192), page is 4096, minimum is 4096, ceiling is 16384, occupied is unoccupied, low is 12288, high is 16384)
for-load is startup exec request-load copied
reserved is policy elf-loads reserve-program (current, space)
refused is observe ((copied, approval with (retained is denied-key)), (held-now, caller, successor))
replacement-copy is submit (admission with (filename is linked-name append 0), minimal)
renamed is observe ((replacement-copy, approval), (held-now, caller, successor))
attempt is policy elf-loads load-program ((current, space), (for-load, owners, 7, 14, 64))
later is still-current (opening, (held-now main, other))
changed is inputs (result, (later, held-now))
no-main is inputs (result, (fresh, held-now with (main is gone main)))
no-peer is inputs (result, (fresh, held-now with (retained is gone retained)))
""", read_only=True)

    def test_contents(self):
        # TK-LINUX-ELF-SEGMENTS-001. Slice the provider data from each
        # whole file. Build the observations separately from its fields.
        bindings = [PLACEMENT, """
request-part is policy elf-loads segment-next
confirm-part is policy elf-loads segment-confirm
finished? is policy elf-loads segments-complete?
versions is owners files
after6 is policy elf-loads segment-start (layout, (versions, 7, 14, 64))
peer-data is sampleheader concat sampletable
"""]
        self.bind_bytes("expected", header(3, count=2), bindings)
        self.bind_bytes("zeros", bytes(64), bindings)
        cases = []
        state = "readers"
        for tag, offset, count, observed in [
            (7, 0, 64, "sampleexpected"),
            (8, 64, 64, "samplerecord select-index (0 .. 64)"),
            (9, 128, 58, "(samplerecord select-index (64 .. 112)) concat samplespelling"),
            (10, 186, 64, "samplezeros"),
            (11, 250, 50, "samplezeros select-index (0 .. 50)"),
            (12, 0, 64, "sampleheader"),
            (13, 64, 56, "sampletable"),
        ]:
            previous = f"after{tag - 1}"
            bindings.extend([
                f"before{tag} is keys ({state})",
                f"open{tag} is still-current (opening, (before{tag} main, caller))",
                f"now{tag} is versions-for (result, (open{tag}, before{tag}))",
                f"task{tag} is observe (original-choices, (before{tag}, caller, successor))",
                f"part{tag} is request-part ({previous}, task{tag} files)",
            ])
            zero = tag in (10, 11)
            if tag < 12:
                obj, desc, row_index, backing = 101, 41, 1, main_view(186)
                view, data = "backing", "samplefront"
            else:
                obj, desc, row_index, backing = 102, 42, 0, PEER
                view, data = "peer", "peer-data"
            part = (tag, obj, desc, row_index, offset, count, zero)
            cases.append((f"(task{tag} files) = now{tag}", "true"))
            cases.append((f"part{tag} part", display(Some(part))))
            bindings.append(f"window{tag} is begin-read ({state}, (64, part{tag} read))")
            latest = f"window{tag}"
            if zero:
                cases.append((f"part{tag} read", "None"))
                cases.append((f"ask-read window{tag}", "None"))
            else:
                bindings.extend([
                    f"bytes{tag} is {data} select-index ({offset} .. {offset + count})",
                    f"piece{tag} is Some ({view}, {offset}, bytes{tag})",
                    f"got{tag} is confirm-read ((window{tag}, piece{tag}), "
                    f"(Some ({desc}, {offset}, {count}), piece{tag}, done))",
                ])
                latest = f"got{tag}"
                cases.append((f"ask-read window{tag}", display(Some((desc, backing, offset, count)))))
            state = f"stop-read {latest}"
            bindings.extend([
                f"answer{tag} is answer-read {latest}",
                f"read{tag} is keys {latest}",
                f"checked{tag} is still-current (opening, (read{tag} main, caller))",
                f"live{tag} is versions-for (result, (checked{tag}, read{tag}))",
                f"check{tag} is observe (original-choices, (read{tag}, caller, successor))",
                f"reply{tag} is (part is part{tag} part, ticket is answer{tag} ticket, "
                f"bytes is answer{tag} bytes, observed is Some ({observed}))",
                f"after{tag} is confirm-part (({previous}, check{tag} files), reply{tag})",
            ])
            cases.append((f"(check{tag} files) = live{tag}", "true"))
        bindings.append(f"""
last-readers is {state}
last-keys is keys last-readers
active is still-current (opening, (last-keys main, caller))
both is versions-for (result, (active, last-keys))
closed-pair is close-files last-readers
after-close is closed-keys closed-pair
lost is versions-for (result, (active, after-close))
final-owners is observe (original-choices, (last-keys, caller, successor))
retired is observe (original-choices, (after-close, caller, successor))
retained is policy elf-loads segment-result
confirmed is retained (after13, final-owners files)
wrong is reply12 with (ticket is answer7 ticket, bytes is answer7 bytes, observed is answer7 bytes)
stale is still-current (opening, (read8 main, other))
revoked is versions-for (result, (stale, read8))
switched is observe (original-choices, (read8, other, successor))
forbidden is request-part (after7, switched files)
""")
        cases.extend([
            ("forbidden part", "None"),
            ("forbidden read", "None"),
            ("(switched files) = revoked", "true"),
            ("confirm-part ((after7, switched files), reply8)", "NoSegmentPlan"),
            ("confirm-part ((after11, live12), wrong)", "NoSegmentPlan"),
            ("finished? (after12, both)", "false"),
            ("finished? (after13, both)", "true"),
            ("finished? (after13, lost)", "false"),
            ("(final-owners files) = both", "true"),
            ("(retired files) = lost", "true"),
            ("confirmed", read_only_layout()),
            ("policy elf-loads program-startup confirmed", "None"),
            ("retained (after13, lost)", "UnconfirmedSegments"),
            ("closed-pair", CLOSED),
            ("after-close main", "None"),
            ("after-close retained", "None"),
        ])
        self.compare_pair(cases, "\n".join(bindings), read_only=True)


if __name__ == "__main__":
    unittest.main()
