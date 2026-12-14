"""LK-X64-ELF-008. Hosted arithmetic over proposed final page positions."""

import unittest

from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import POLICY
from test_elf_loads import DIRECT, INTERVALS, LOADS, LoadComparison, load_data, recorded_intervals


AUXILIARY = LOADS.parents[1] / "arch/x86_64/policy/exec-auxiliary.t"
BASE = INTERVALS + """
propose is policy elf-loads propose-pages
place is policy elf-loads place-file
layout is policy elf-loads place-program
startup is policy elf-loads program-startup
unused : List (Int, Int) is Empty
no-offer : Optional (Int, Int, Int) is None
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
"""
MAIN = (8, 41, 32768, 3, 12289, 64, 3)
ROWS = [(0, 4, 0, 4096, 232, 300, 4096), (2, 5, 4097, 12289, 2, 4096, 8192)]
PLACED = [(0, 4, 0, 232, 12288, 12520, 12588, 12288, 16384, 4096),
          (2, 5, 4097, 4099, 20481, 20483, 24577, 20480, 28672, 8192)]


def source_rows(info, rows):
    fields = ", ".join(map(str, info))
    values = "empty-rows" + "".join(" append " + display(item) for item in rows)
    return f"Some ({fields}, {values})"


def pages(info, shift, entry, table, rows, page=4096):
    location = None if table is None else Some(table)
    start = None if entry is None else Some(entry)
    return "FilePages " + display((info, page, shift, start, location, rows))


def refusal(problem):
    return "RefusedPosition " + problem


PEER = (5, 42, 4096, 3, 8194, 64, 1)
PEER_ROWS = [(0, 5, 0, 8192, 64, 120, 4096)]
FIRST = pages(MAIN, 8192, 20481, (12352, True), PLACED)
SECOND = pages(PEER, 8192, 16386, None, [(0, 5, 0, 64, 16384, 16448, 16504, 16384, 20480, 4096)])
PAIR = f"""
main is {source_rows(MAIN, ROWS)}
peer is {source_rows(PEER, PEER_ROWS)}
one is unused append (8, 41)
both is one append (5, 42)
first is Some (8, 41, 12288)
second is Some (5, 42, 16384)
offers is (first, second, 4096, 4096, 65536, unused)
direct is (first, no-offer, 4096, 4096, 65536, unused)
"""


ORDER = """
file-order is linux elf64-programs program-file-order
layout is policy elf-loads place-program
startup is policy elf-loads program-startup
empty-pages : List (Int, Int) is Empty
no-offer : Optional (Int, Int, Int) is None
selected-files is file-order ready
"""


class ElfPlacement(LoadComparison):
    def compare_cases(self, bindings, calls, answers):
        self.assertEqual(len(calls), len(answers))
        text = BASE + bindings + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(text, POLICY, [LOADS], "(" + ", ".join(answers) + ")", check_file=True)

    def test_positions(self):
        self.compare_cases("main is " + source_rows(MAIN, ROWS), [
            "propose (main, (Some (8, 41, 12288), 4096, 4096, 28672))",
            "propose (main, (Some (8, 41, 12288), 4096, 4096, 24576))",
            "propose (main, (Some (8, 41, 8192), 4096, 4096, 65536))",
        ], [pages(MAIN, 8192, 20481, (12352, True), PLACED),
            refusal("PositionBounds"), refusal("PositionAlignment")])

    def test_domain(self):
        bindings = "main is " + source_rows(MAIN, ROWS)
        self.compare_cases(bindings, [
            "propose (main, (Some (8, 41, 4096), 4096, 4097, 65536))",
            "propose (main, (Some (8, 41, 4096), 4096, 65536, 65536))",
            "propose (main, (Some (8, 41, 4096), 4096, -4096, 65536))",
            "propose (main, (Some (8, 41, 4096), 4096, 8192, 65536))",
            "propose (main, (Some (8, 41, -4096), 4096, 0, 65536))",
            f"propose (main, (Some (8, 41, {2**64 - 12288}), 4096, 0, {2**64 - 4096}))",
        ], [refusal("InvalidDomain")] * 3 + [refusal("PositionBounds")] * 3)

    def test_identity(self):
        bindings = ("main is " + source_rows(MAIN, ROWS) + "\nnone is "
                    + source_rows(MAIN, []) + "\ninvalid is " + source_rows(MAIN, ROWS * 2))
        self.compare_cases(bindings, [
            "propose (main, (no-offer, 4096, 0, 65536))",
            "propose (no-input, (Some (8, 41, 4096), 4096, 0, 65536))",
            "propose (main, (Some (7, 41, 4096), 4096, 0, 65536))",
            "propose (main, (Some (8, 42, 4096), 4096, 0, 65536))",
            "propose (none, (Some (8, 41, 4096), 4096, 0, 65536))",
            "propose (invalid, (Some (8, 41, 4096), 4096, 0, 65536))",
        ], ["MissingPlacement"] * 2 + [refusal("DifferentFile")] * 2
             + [refusal("UnavailableLoads")] * 2)

    def test_fixed(self):
        info = (8, 41, 32768, 2, 4096, 64, 1)
        bindings = "main is " + source_rows(info, [(0, 5, 0, 4096, 64, 1024, 4096)])
        placed = [(0, 5, 0, 64, 4096, 4160, 5120, 4096, 8192, 4096)]
        self.compare_cases(bindings, [
            "propose (main, (Some (8, 41, 4096), 4096, 4096, 8192))",
            "propose (main, (Some (8, 41, 8192), 4096, 4096, 65536))",
        ], [pages(info, 0, 4096, None, placed), refusal("FixedPosition")])

    def test_lower(self):
        info = (8, 41, 32768, 3, 0, 64, 1)
        bindings = "main is " + source_rows(info, [(0, 4, 0, 32768, 65, 65, 0)])
        placed = [(0, 4, 0, 65, 16384, 16449, 16449, 16384, 32768, 0)]
        self.compare_cases(bindings, [
            "propose (main, (Some (8, 41, 16384), 16384, 16384, 65536))",
            "propose (main, (Some (8, 41, 16385), 16384, 16384, 65536))",
        ], [pages(info, -16384, None, (16448, False), placed, page=16384),
            refusal("PositionAlignment")])

    def compare_reserved(self, examples):
        bindings = "main is " + source_rows(MAIN, ROWS)
        calls, expected = [], []
        for ranges, result in examples:
            busy = "unused" + "".join(" append " + display(item) for item in ranges)
            calls.append(f"place (main, (Some (8, 41, 12288), 4096, 4096, 65536, {busy}))")
            expected.append(result)
        self.compare_cases(bindings, calls, expected)

    def test_reserved(self):
        fit = pages(MAIN, 8192, 20481, (12352, True), PLACED)
        overlap = refusal("OccupiedPage")
        self.compare_reserved([
            ([], fit),
            ([(28672, 65536), (4096, 12288), (16384, 20480), (4096, 8192)], fit),
            ([(12288, 16384)], overlap),
            ([(4096, 16384)], overlap),
            ([(4096, 8192), (16384, 24576)], overlap),
            ([(4096, 65536)], overlap),
            # Only the last byte of the zero tail needs this whole page.
            ([(24576, 28672)], overlap),
        ])

    def test_invalid_ranges(self):
        bad = refusal("InvalidReservation")
        self.compare_reserved([
            ([(0, 4096)], bad), ([(28672, 69632)], bad),
            ([(8192, 8192)], bad), ([(8192, 4096)], bad),
            ([(4097, 8192)], bad), ([(4096, 8191)], bad),
            ([(12288, 16384), (28672, 28673)], bad),
        ])

    def test_zero_page(self):
        info = (8, 41, 32768, 3, 0, 64, 1)
        bindings = "main is " + source_rows(info, [(0, 6, 0, 0, 0, 4096, 0)])
        data = [(0, 6, 0, 0, 4096, 4096, 8192, 4096, 8192, 0)]
        self.compare_cases(bindings, [
            "place (main, (Some (8, 41, 4096), 4096, 0, 8192, unused append (0, 4096)))",
            "place (main, (Some (8, 41, 4096), 4096, 0, 8192, unused append (4096, 8192)))",
            "place (main, (Some (8, 41, 4096), 4096, 0, 4096, unused append (0, 4096)))",
        ], [pages(info, 4096, None, None, data), refusal("OccupiedPage"), refusal("PositionBounds")])

    def test_program(self):
        # The second file exactly fills the gap in the example's final
        # main pages. A temporary whole-span reservation is a separate check.
        self.compare_cases(PAIR, [
            "layout ((both, main, peer), offers)",
            "layout ((one, main, no-input), direct)",
            "layout ((both, main, no-input), direct)",
        ], [f"PairedPages ({FIRST}, {SECOND})", f"DirectPages {FIRST}", "InvalidFileOrder"])

    def test_file_order(self):
        bindings = PAIR + """
backwards is unused append (5, 42) append (8, 41)
again is one append (8, 41)
duplicate is Some (8, 41, 28672)
"""
        self.compare_cases(bindings, [
            "layout ((unused, main, peer), offers)",
            "layout ((backwards, main, peer), offers)",
            "layout ((both append (7, 43), main, peer), offers)",
            "layout ((again, main, main), (first, duplicate, 4096, 4096, 65536, unused))",
            "layout ((one, main, peer), direct)",
            "layout ((one, main, no-input), offers)",
            "layout ((both, main, peer), direct)",
            "layout ((both, main, no-input), offers)",
        ], ["InvalidFileOrder"] * 8)

    def test_collision(self):
        self.compare_cases(PAIR + """
against-main is Some (5, 42, 24576)
busy is unused append (16384, 20480)
first-busy is unused append (12288, 16384)
""", [
            "layout ((both, main, peer), (first, against-main, 4096, 4096, 65536, unused))",
            "layout ((both, main, peer), (first, second, 4096, 4096, 65536, busy))",
            "layout ((both, main, peer), (first, second, 4096, 4096, 65536, first-busy))",
            "layout ((both, no-input, peer), offers)",
            "layout ((both, peer, main), offers)",
            "layout ((both, main, main), offers)",
        ], ["InterpreterNotPlaced RefusedPosition OccupiedPage"] * 2
             + ["MainNotPlaced RefusedPosition OccupiedPage", "MainNotPlaced MissingPlacement",
                "MainNotPlaced RefusedPosition DifferentFile",
                "InterpreterNotPlaced RefusedPosition DifferentFile"])

    def test_same_object(self):
        info = (8, 42, *MAIN[2:])
        bindings = PAIR + f"""
other is {source_rows(info, ROWS)}
reopened is one append (8, 42)
later is Some (8, 42, 28672)
"""
        placed = [(0, 4, 0, 232, 28672, 28904, 28972, 28672, 32768, 4096),
                  (2, 5, 4097, 4099, 36865, 36867, 40961, 36864, 45056, 8192)]
        other = pages(info, 24576, 36865, (28736, True), placed)
        self.compare_cases(bindings, [
            "layout ((reopened, main, other), (first, later, 4096, 4096, 65536, unused))",
            "layout ((reopened, main, main), (first, later, 4096, 4096, 65536, unused))",
        ], [f"PairedPages ({FIRST}, {other})", "InterpreterNotPlaced RefusedPosition DifferentFile"])

    def test_paired_reader(self):
        main = pages((8, 41, 179, 3, 0, 64, 2), 4096, None, (4160, True),
                     [(1, 4, 0, 179, 4096, 4275, 4396, 4096, 8192, 4096)])
        peer = pages((5, 42, 120, 3, 0, 64, 1), 0, None, (8256, True),
                     [(0, 4, 0, 120, 8192, 8312, 8312, 8192, 12288, 4096)])
        self.compare_layout(self.two_files() + ORDER + """
positions is (Some (8, 41, 4096), Some (5, 42, 8192), 4096, 4096, 12288, empty-pages)
chosen is layout ((selected-files, main-rows, peer-rows), positions)
released is release held
later is peer-input (ready, held-key released)
(selected-files, chosen, startup chosen, layout ((selected-files, main-rows, later), positions), released)
""", [display([(8, 41), (5, 42)]), f"PairedPages ({main}, {peer})", "None",
             "InvalidFileOrder", "RetentionReleased"], paired=True)

    def test_single_reader(self):
        data = header() + load_data(0, 4096, 120, 121, 4096)
        main = pages((8, 41, 120, 2, 0, 64, 1), 0, None, (4160, True),
                     [(0, 4, 0, 120, 4096, 4216, 4217, 4096, 8192, 4096)])
        self.compare_layout(self.opened(data) + DIRECT + ORDER + """
positions is (Some (8, 41, 4096), no-offer, 4096, 4096, 8192, empty-pages)
no-selection : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
peer-rows is peer-input (ready, no-selection)
chosen is layout ((selected-files, main-rows, peer-rows), positions)
closed is state (drop (live, ref))
later is main-input (ready, measure (closed, ref))
(selected-files, chosen, startup chosen, layout ((selected-files, later, peer-rows), positions))
""", [display([(8, 41)]), f"DirectPages {main}", "None", "MainNotPlaced MissingPlacement"])

    def test_startup(self):
        bindings = PAIR + """
moved is (first, Some (5, 42, 28672), 4096, 4096, 65536, unused)
lower is (first, Some (5, 42, 4096), 4096, 4096, 65536, unused)
"""
        self.compare_cases(bindings, [
            "startup (layout ((one, main, no-input), direct))",
            "startup (layout ((both, main, peer), moved))",
            "startup (layout ((both, main, peer), lower))",
            "startup (layout ((both, main, no-input), moved))",
        ], [display(Some((4096, 20481, 12352, 3, 20481, 0))),
            display(Some((4096, 20481, 12352, 3, 28674, 20480))),
            display(Some((4096, 20481, 12352, 3, 4098, -4096))), "None"])

    def test_coverage(self):
        short = [(0, 4, 0, 4096, 231, 300, 4096), ROWS[1]]
        missing = [(0, 4, 0, 4096, 64, 300, 4096), ROWS[1]]
        other = [(0, 4, 0, 8192, 64, 120, 4096)]
        bindings = PAIR + f"""
partial is {source_rows(MAIN, short)}
absent is {source_rows(MAIN, missing)}
gap is {source_rows((8, 41, 32768, 3, 8192, 64, 3), ROWS)}
data is {source_rows(PEER, other)}
"""
        self.compare_cases(bindings, [
            "startup (layout ((both, partial, peer), offers))",
            "startup (layout ((one, absent, no-input), direct))",
            "startup (layout ((both, gap, peer), offers))",
            "startup (layout ((both, main, data), offers))",
            "startup (layout ((both, main, peer), offers))",
        ], ["None"] * 4 + [display(Some((4096, 20481, 12352, 3, 16386, 8192)))])

    def test_static_numbers(self):
        # The static target and interval policy are separate modules.
        # Compare each with the recorded facts, including the zero base.
        info, rows = recorded_intervals()
        caller = BASE + f"""
main is {source_rows(info, rows)}
one is unused append (8, 41)
positions is (Some (8, 41, 4194304), no-offer, 4096, 4096, {0x5F7000}, unused)
observed is startup (layout ((one, main, no-input), positions))
source is policy exec-auxiliary auxiliary ()
"""
        caller += """
keep? is fn (tag : Int) -> Boolean
  ((tag = 6) or (tag = 9)) or (((tag = 3) or (tag = 5)) or (tag = 7))

record is fn (result : List (Int, Int), (tag : Int, value : Int)) -> List (Int, Int)
  keep? tag
    true then result append (tag, value)
    false then result

retained is source fold unused { result, pair } record (result, pair)
(observed, retained)
"""
        expected = Some((4096, 0x4A6580, 0x400040, 11, 0x4A6580, 0))
        pairs = [(6, 4096), (9, 0x4A6580), (3, 0x400040), (5, 11), (7, 0)]
        self.compare_text(caller, POLICY, [LOADS, AUXILIARY], display((expected, pairs)), check_file=True)


if __name__ == "__main__":
    unittest.main()
