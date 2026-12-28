"""LK-X64-ELF-007. Check declared sizes and positions on data only."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import FILES, PREFIX, FileComparison, header
from test_elf_interpreter import FILE, POLICY, PROGRAM, SELECTION, TABLE, WINDOW, row
from test_interpreter_header import READER
from test_program_records import PAIR, second_file


LOADS = SELECTION.with_name("elf-loads.t")
INTERVALS = """
check-loads is policy elf-loads load-intervals
span is policy elf-loads load-span
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
"""
UNKNOWN = "MissingLoadInput"
INFO = (8, 41, 32768, 3, 4097, 64, 5)
LIMITS = (4096, 65536)
INPUTS = """
measure is vfs immutable-file file-version-size
main-input is linux elf64-programs program-main-loads
peer-input is linux elf64-programs program-interpreter-loads
owner is measure (live, ref)
"""
DIRECT = FILES + INPUTS + """
ready is files (selected, (tables, no-hooks))
main-rows is main-input (ready, owner)
"""


def load_data(offset, start, stored, memory, alignment, *, flags=4):
    # Inert, non-executable metadata. The unrelated physical field must
    # never influence the declared byte intervals.
    return struct.pack("<II6Q", 1, flags, offset, start, 73, stored, memory, alignment)


def checked(info, page, rows):
    return "CheckedLoads " + display((info, page, rows))


def span(info, first, last, end, executable, translation, *, alignment=4096, page=4096):
    table = None if translation is None else Some(translation)
    return "SpanData " + display((info, page, first, last, end, alignment, executable, table))


def rejected(index, reason):
    return f"RejectedLoad ({index}, {reason})"


def recorded_intervals():
    # Numeric intervals from knowledge/x86_64/static-busybox-launch.md.
    # The file keys and ordinal indices are invented. The table offset
    # follows from the recorded auxiliary address and first interval.
    info = (8, 41, 2024544, 2, 0x4A6580, 64, 11)
    text = 0x18C285 - 0x1000
    data = 0x1E4040 - 0x18D000
    rows = [
        (0, 4, 0, 0x400000, 0x6E0, 0x6E0, 4096),
        (1, 5, 0x1000, 0x401000, text, text, 4096),
        (2, 4, 0x18D000, 0x58D000, data, data, 4096),
        (3, 6, 0x1E4660, 0x5E5660, 0x1EDD88 - 0x1E4660, 0x5F61C8 - 0x5E5660, 4096),
    ]
    return info, rows


class LoadComparison(FileComparison):
    def two_files(self):
        # Both views describe data only. No entry is executable.
        data = header(3, count=2) + row(3, 176, 3) + load_data(0, 0, 179, 300, 4096) + b"ld\0"
        peer = header(3) + load_data(0, 8192, 120, 120, 4096)
        return (self.opened(data) + FILES + INPUTS + """
name-view is window (live, (ref, limit, request (progress records)))
named is finish-name (records, name-view)
""" + second_file(self, peer) + PAIR + """
complete is pair (named, (completed, current))
ready is files (selected, (complete, Some (5, 42, 1)))
main-rows is main-input (ready, owner)
peer-rows is peer-input (ready, current)
""")

    def compare_layout(self, body, expected, *, paired=False):
        source = PROGRAM + (READER if paired else WINDOW) + PREFIX + INTERVALS + body
        self.compare_text(source, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [TABLE, SELECTION, LOADS, FILE],
                          "(" + ", ".join(expected) + ")", check_file=True)


class ElfLoads(LoadComparison):
    def test_backing(self):
        # TK-X64-ELF-BACKED-INPUTS-001. The caller has two current
        # readers. Every provider defect must suppress both inputs.
        versions = display([(8, 41, 179), (5, 42, 120)])
        self.compare_files(self.two_files() + """
backed is linux elf64-programs program-backed-inputs
task is (31, 7, 42, 42, 5, 2024544)
accepted is Some (task, empty append 97, 8, 179, 365, 41)
active is (main is accepted, retained is current)
changed is active with (retained is Some (8, 41, empty append 97, 5, 120, 365, 42))
no-files : List (Int, Int, Int) is Empty
single is no-files append (8, 41, 179)
confirmed is single append (5, 42, 120)
available is backed (ready, (accepted, active, confirmed))
missing is backed (ready, (accepted, active, no-files))
partial is backed (ready, (accepted, active, single))
reordered is backed (ready, (accepted, active, single prepend (5, 42, 120)))
short is backed (ready, (accepted, active, single append (5, 42, 119)))
stale is backed (ready, (accepted, changed, confirmed))
(
  available order, available versions, available main, available interpreter,
  missing order, missing versions, missing main, missing interpreter,
  partial order, partial versions, partial main, partial interpreter,
  reordered order, reordered versions, reordered main, reordered interpreter,
  short order, short versions, short main, short interpreter,
  stale order, stale versions, stale main, stale interpreter
)
""", [
            display([(8, 41), (5, 42)]), versions,
            display(Some((8, 41, 179, 3, 0, 64, 2, [(1, 4, 0, 0, 179, 300, 4096)]))),
            display(Some((5, 42, 120, 3, 0, 64, 1, [(0, 4, 0, 8192, 120, 120, 4096)]))),
            *(["Empty", "Empty", "None", "None"] * 5),
        ], paired=True)

    def test_direct_reader(self):
        data = header() + row(0, 0, 0)
        versions = display([(8, 41, 120)])
        self.compare_files(self.opened(data) + DIRECT + """
inputs is linux elf64-programs program-reader-inputs
versions is linux elf64-programs program-reader-versions
no-peer : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
missing : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
task is (31, 7, 42, 42, 5, 2024544)
name is empty append 97
accepted is Some (task, name, 8, 120, 365, 41)
active is (main is accepted, retained is no-peer)
unexpected is active with (retained is Some (8, 41, name, 5, 120, 365, 42))
changed is active with (main is Some (task, name, 8, 120, 493, 41))
foreign is Some (task, name, 9, 120, 365, 41)
available is inputs (ready, (accepted, active))
invalid is inputs (ready, (accepted, changed))
(
  available versions, versions (ready, (accepted, active)),
  versions (ready, (accepted, unexpected)), versions (ready, (accepted, changed)),
  versions (ready, (foreign, active with (main is foreign))),
  versions (ready, (missing, active)), versions (ready, (accepted, active with (main is missing))),
  invalid order, invalid main, invalid interpreter, invalid versions
)
""", [versions, versions, *(["Empty"] * 6), "None", "None", "Empty"])

    def test_paired_readers(self):
        versions = display([(8, 41, 179), (5, 42, 120)])
        self.compare_files(self.two_files() + """
inputs is linux elf64-programs program-reader-inputs
versions is linux elf64-programs program-reader-versions
no-peer : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
task is (31, 7, 42, 42, 5, 2024544)
accepted is Some (task, empty append 97, 8, 179, 365, 41)
active is (main is accepted, retained is current)
changed is active with (retained is Some (8, 41, empty append 97, 5, 120, 365, 42))
foreign is Some (task, empty append 97, 8, 179, 365, 43)
available is inputs (ready, (accepted, active))
invalid is inputs (ready, (accepted, changed))
(
  available versions, versions (ready, (accepted, active)),
  versions (ready, (accepted, active with (retained is no-peer))),
  versions (ready, (accepted, changed)),
  versions (ready, (foreign, active with (main is foreign))),
  invalid order, invalid main, invalid interpreter, invalid versions
)
""", [versions, versions, *(["Empty"] * 4), "None", "None", "Empty"], paired=True)

    def compare_rows(self, cases, *, summary=False):
        # Only the fixed numeric records defined below are input literals.
        source, calls, expected = [INTERVALS], [], []
        for i, (info, rows, limits, answer) in enumerate(cases):
            entries = "empty-rows" + "".join(" append " + display(item) for item in rows)
            source.append(f"rows{i} is {entries}")
            fields = ", ".join(str(value) for value in info)
            source.append(f"result{i} is check-loads (Some ({fields}, rows{i}), {display(limits)})")
            calls.append(f"span result{i}" if summary else f"result{i}")
            expected.append(answer)
        source.append("(\n  " + ",\n  ".join(calls) + "\n)")
        self.compare_text("\n".join(source) + "\n", POLICY, [LOADS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_intervals(self):
        rows = [(0, 4, 0, 0, 4096, 4096, 4096), (2, 6, 8195, 12291, 4, 8190, 1),
                (4, 4, 32768, 61440, 0, 4096, 0)]
        intervals = [(0, 4, 0, 4096, 0, 4096, 4096, 0, 4096, 4096),
                     (2, 6, 8195, 8199, 12291, 12295, 20481, 12288, 24576, 1),
                     (4, 4, 32768, 32768, 61440, 61440, 65536, 61440, 65536, 0)]
        self.compare_rows([
            (INFO, rows, LIMITS, checked(INFO, 4096, intervals)),
            (INFO, [], LIMITS, "NoLoadSegments"),
            (INFO, rows + [rows[0]], LIMITS, rejected(0, "BadLoadIndex")),
        ])

    def test_fields(self):
        large = 2**32
        first = (0, large + 5, 0, large + 7, 16)
        last = (large + 9, 2**64 - 1, large + 11, 17, 2**63)
        data = (header(3, count=4) + row(0, 3, 5) + load_data(*first)
                + row(257, 1, 2) + load_data(*last, flags=large - 2))
        expected = (8, 41, len(data), 3, 0, 64, 4,
                    [(1, 4, *first), (3, large - 2, *last)])
        self.compare_files(self.opened(data) + DIRECT + """
(owner, main-rows)
""", [display(Some((8, 41, len(data)))), display(Some(expected))])

    def test_owner(self):
        data = header() + row(0, 0, 0)
        self.compare_files(self.opened(data) + DIRECT + """
alias is (41, 2)
pinned is state (share (live, ref))
closed is state (drop (pinned, ref))
snapshot is vfs immutable-file file-open-snapshot
virtual is state (snapshot ((65535, 2), Some (41, 8, samplemain)))
(
  main-rows, measure (closed, alias), measure (closed, ref), measure (virtual, ref),
  main-input (ready, measure (closed, ref)), main-input (ready, Some (8, 41, 119)),
  main-input (ready, Some (8, 42, 120)), main-input (ready, Some (9, 41, 120))
)
""", [display(Some((8, 41, 120, 2, 0, 64, 1, []))), display(Some((8, 41, 120))), *(["None"] * 6)])

    def test_two_files(self):
        self.compare_files(self.two_files() + """
closed is release held
stale is Some (8, 41, empty, 5, 120, 365, 42)
(
  main-rows, peer-rows, main-input (ready, Some (5, 42, 120)),
  peer-input (ready, stale), peer-input (ready, held-key closed), closed
)
""", [display(Some((8, 41, 179, 3, 0, 64, 2, [(1, 4, 0, 0, 179, 300, 4096)]))),
             display(Some((5, 42, 120, 3, 0, 64, 1, [(0, 4, 0, 8192, 120, 120, 4096)]))),
             "None", "None", "None", "RetentionReleased"], paired=True)

    def test_direct_set(self):
        # A table without a load row still supplies a complete input.
        data = header() + row(0, 0, 0)
        self.compare_files(self.opened(data) + DIRECT + """
inputs is linux elf64-programs program-load-inputs
no-peer : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
another is Some (8, 41, empty, 5, 120, 365, 42)
direct-set is inputs (ready, (owner, no-peer))
extra is inputs (ready, (owner, another))
short is inputs (ready, (Some (8, 41, 119), no-peer))
(
  direct-set order, direct-set main, direct-set interpreter, direct-set versions,
  extra order, extra main, extra interpreter, extra versions, short versions
)
""", [display([(8, 41)]), display(Some((8, 41, 120, 2, 0, 64, 1, []))), "None",
             display([(8, 41, 120)]), "Empty", "None", "None", "Empty", "Empty"])

    def test_paired_set(self):
        self.compare_files(self.two_files() + """
inputs is linux elf64-programs program-load-inputs
both is inputs (ready, (owner, current))
closed is state (drop (live, ref))
lost-main is inputs (ready, (measure (closed, ref), current))
lost-peer is inputs (ready, (owner, held-key (release held)))
stale is Some (8, 41, empty, 5, 120, 365, 42)
changed is inputs (ready, (owner, stale))
wrong is inputs (ready, (Some (8, 42, 179), current))
(
  both order, both main, both interpreter, both versions,
  lost-main order, lost-main main, lost-main interpreter, lost-main versions,
  lost-peer order, lost-peer main, lost-peer interpreter, lost-peer versions,
  changed versions, wrong versions
)
""", [display([(8, 41), (5, 42)]),
             display(Some((8, 41, 179, 3, 0, 64, 2, [(1, 4, 0, 0, 179, 300, 4096)]))),
             display(Some((5, 42, 120, 3, 0, 64, 1, [(0, 4, 0, 8192, 120, 120, 4096)]))),
             display([(8, 41, 179), (5, 42, 120)]),
             *(["Empty", "None", "None", "Empty"] * 2), "Empty", "Empty"], paired=True)

    def test_bounds(self):
        full = (8, 41, 2**64 - 1, 3, 4097, 64, 5)
        high = (4096, 2**64 - 4096)
        self.compare_rows([
            (INFO, [(1, 4, 32767, 4095, 2, 2, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(1, 4, 32769, 1, 0, 1, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(1, 4, 0, 0, 8, 7, 1)], LIMITS, rejected(1, "BadFileSpan")),
            (INFO, [(2, 4, 0, 0, 0, 0, 0)], LIMITS, rejected(2, "EmptyLoad")),
            (INFO, [(2, 4, 0, 61440, 0, 4097, 0)], LIMITS, rejected(2, "BadMemorySpan")),
            (full, [(3, 4, 2**64 - 1, 4095, 1, 1, 0)], high, rejected(3, "BadFileSpan")),
            (full, [(3, 4, 0, 2**64 - 8192, 1, 8192, 0)], high, rejected(3, "BadMemorySpan")),
        ])

    def test_widths(self):
        invalid = [
            (0, -1, 0, 0, 1, 1, 1), (0, 2**32, 0, 0, 1, 1, 1),
            (0, 4, -1, 0, 1, 1, 1), (0, 4, 0, 2**64, 1, 1, 1),
            (0, 4, 0, 0, -1, 1, 1), (0, 4, 0, 0, 1, 2**64, 1),
            (0, 4, 0, 0, 1, 1, 2**64),
        ]
        self.compare_rows([(INFO, [item], LIMITS, rejected(0, "BadLoadFields"))
                           for item in invalid])

    def test_alignment(self):
        large = 2**63
        flags = 2**32 - 2
        wider = [(1, flags, 2, 2, 1, 16383, large)]
        spans = [(1, flags, 2, 3, 2, 3, 16385, 0, 32768, large)]
        self.compare_rows([
            (INFO, wider, (16384, 65536), checked(INFO, 16384, spans)),
            (INFO, [(0, 4, 1, 0, 1, 1, 0)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 0, 0, 1, 1, 3)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 1, 4097, 1, 1, 8192)], LIMITS, rejected(0, "BadLoadAlignment")),
            (INFO, [(0, 4, 0, 4096, 1, 1, 1)], (16384, 65536), rejected(0, "BadLoadAlignment")),
        ])

    def test_order(self):
        first = (1, 4, 0, 4096, 1, 100, 1)
        shared = (2, 4, 100, 4196, 1, 1, 1)
        self.compare_rows([
            (INFO, [first, shared], LIMITS, rejected(2, "SharedPage")),
            (INFO, [first, (2, 4, 0, 0, 1, 1, 1)], LIMITS, rejected(2, "BackwardLoad")),
            (INFO, [first, first], LIMITS, rejected(1, "BadLoadIndex")),
            (INFO, [first, (5, 4, 0, 8192, 1, 1, 1)], LIMITS, rejected(5, "BadLoadIndex")),
            (INFO, [(-1, 4, 0, 0, 1, 1, 1)], LIMITS, rejected(-1, "BadLoadIndex")),
            (INFO, [(0, 7, 0, 0, 1, 1, 1), first], LIMITS, rejected(0, "WritableCode")),
            (INFO, [first, shared, (3, 3, 0, 8192, 1, 1, 1)], LIMITS, rejected(2, "SharedPage")),
        ])

    def test_limits(self):
        invalid = [(0, 65536), (4095, 65520), (4096, 65535), (4096, 0), (4096, 2**64)]
        self.compare_rows([(INFO, [], limits, UNKNOWN) for limits in invalid])

    def test_metadata(self):
        invalid = [
            (0, 41, 32768, 3, 4097, 64, 5), (8, 0, 32768, 3, 4097, 64, 5),
            (8, 41, 32768, 1, 4097, 64, 5), (8, 41, 32768, 3, 2**64, 64, 5),
            (8, 41, 343, 3, 0, 64, 5), (8, 41, 32768, 3, 0, 64, 0),
            (8, 41, 99999, 3, 0, 64, 1171),
        ]
        self.compare_rows([(info, [], LIMITS, UNKNOWN) for info in invalid])

    def test_span(self):
        first = (0, 4, 0, 0, 344, 500, 8192)
        last = (3, 5, 0, 8192, 1, 150, 0)
        expected = span(INFO, 0, 12288, 8342, False, (64, True), alignment=8192)
        self.compare_rows([
            (INFO, [first, last], LIMITS, expected),
            (INFO, [], LIMITS, "MissingSpan"),
            (INFO, [first, first], LIMITS, "MissingSpan"),
            (INFO, [first], (0, 4096), "MissingSpan"),
        ], summary=True)

    def test_entry(self):
        # The second byte falls in the zero tail. Entry coverage is
        # only an observation about memory extent and flags.
        rows = [(0, 5, 0, 4096, 1, 2, 1), (2, 4, 65, 8257, 1, 1, 1)]
        cases = []
        for entry, found in [(4095, False), (4096, True), (4097, True), (4098, False),
                             (8192, False), (8257, False)]:
            info = (8, 41, 32768, 3, entry, 64, 5)
            cases.append((info, rows, LIMITS, span(info, 4096, 12288, 8258, found, None)))
        self.compare_rows(cases, summary=True)

    def test_translation(self):
        full = (0, 4, 0, 0, 344, 500, 4096)
        short = (2, 4, 0, 4096, 343, 500, 0)
        absent = (3, 4, 0, 8192, 64, 500, 1)
        other = (4, 4, 64, 12352, 280, 280, 4096)
        self.compare_rows([
            (INFO, [full, short], LIMITS, span(INFO, 0, 8192, 4596, False, (4160, False))),
            (INFO, [short, absent], LIMITS, span(INFO, 4096, 12288, 8692, False, (4160, False))),
            (INFO, [full, absent], LIMITS, span(INFO, 0, 12288, 8692, False, (64, True))),
            (INFO, [short, other], LIMITS, span(INFO, 4096, 16384, 12632, False, (12352, True))),
            (INFO, [absent], LIMITS, span(INFO, 8192, 12288, 8692, False, None)),
        ], summary=True)

    def test_zero_address(self):
        info = (8, 41, 32768, 3, 4097, 16384, 1)
        cases = []
        for count, table in [(0, None), (1, (0, False)), (55, (0, False)), (56, (0, True))]:
            rows = [(0, 4, 16384, 0, count, 56, 1)]
            expected = span(info, 0, 16384, 56, False, table, page=16384, alignment=16384)
            cases.append((info, rows, (16384, 65536), expected))
        self.compare_rows(cases, summary=True)

    def test_layout(self):
        main = (8, 41, 179, 3, 0, 64, 2)
        peer = (5, 42, 120, 3, 0, 64, 1)
        self.compare_layout(self.two_files() + """
bounds is (4096, 65536)
released is release held
later is peer-input (ready, held-key released)
(
  span (check-loads (main-rows, bounds)), span (check-loads (peer-rows, bounds)),
  span (check-loads (later, bounds)), released
)
""", [span(main, 0, 4096, 300, False, (64, True)),
             span(peer, 8192, 12288, 8312, False, (8256, True)),
             "MissingSpan", "RetentionReleased"], paired=True)

    def test_direct(self):
        data = header() + load_data(0, 4096, 120, 121, 4096)
        main = (8, 41, 120, 2, 0, 64, 1)
        self.compare_layout(self.opened(data) + DIRECT + """
bounds is (4096, 65536)
closed is state (drop (live, ref))
later is main-input (ready, measure (closed, ref))
(span (check-loads (main-rows, bounds)), span (check-loads (later, bounds)))
""", [span(main, 4096, 8192, 4217, False, (4160, True)), "MissingSpan"])

    def test_recorded_intervals(self):
        info, rows = recorded_intervals()
        expected = span(info, 0x400000, 0x5F7000, 0x5F61C8, True, (0x400040, True))
        self.compare_rows([
            (info, rows, (4096, 0x5F7000), expected),
            (info, rows, (4096, 0x5F6000), "MissingSpan"),
        ], summary=True)


if __name__ == "__main__":
    unittest.main()
