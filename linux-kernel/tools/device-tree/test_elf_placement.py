"""LK-X64-ELF-008. Hosted arithmetic over proposed final page positions."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import INTERVALS, LOADS


BASE = INTERVALS + """
propose is policy elf-loads propose-pages
no-offer : Optional (Int, Int, Int) is None
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
"""
MAIN = (8, 41, 32768, 3, 12289, 64, 3)
ROWS = [(0, 4, 0, 4096, 232, 300, 4096), (2, 5, 4097, 12289, 2, 4096, 8192)]
DOMAIN = (4096, 4096, 65536)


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


class ElfPlacement(PublishedComparison):
    def compare_cases(self, bindings, calls, answers):
        self.assertEqual(len(calls), len(answers))
        text = BASE + bindings + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(text, POLICY, [LOADS], "(" + ", ".join(answers) + ")", check_file=True)

    def test_positions(self):
        placed = [(0, 4, 0, 232, 12288, 12520, 12588, 12288, 16384, 4096),
                  (2, 5, 4097, 4099, 20481, 20483, 24577, 20480, 28672, 8192)]
        self.compare_cases("main is " + source_rows(MAIN, ROWS), [
            "propose (main, (Some (8, 41, 12288), 4096, 4096, 28672))",
            "propose (main, (Some (8, 41, 12288), 4096, 4096, 24576))",
            "propose (main, (Some (8, 41, 8192), 4096, 4096, 65536))",
        ], [pages(MAIN, 8192, 20481, (12352, True), placed),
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


if __name__ == "__main__":
    unittest.main()
