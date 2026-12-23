"""TK-LINUX-ELF-IMAGE-ACCESS-001. Logical intervals over inert numeric inputs."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS, recorded_intervals


READ = (True, False, False)
TEXT = (True, False, True)
DATA = (True, True, False)


def row(start, size, flags, *, width=4096, stored=0, offset=0):
    return (8, 41, 0, offset, stored, size, start, width, flags)


class ElfAccess(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases):
        body = [
            "access is policy elf-loads image-access",
            "empty : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty",
        ]
        calls, expected = [], []
        for i, (rows, stack, answer) in enumerate(cases):
            items = "".join(f" append {display(item)}" for item in rows)
            body.append(f"rows{i} is empty{items}")
            calls.append(f"access (rows{i}, {display(stack)})")
            expected.append(display(answer))
        caller = "\n".join(body) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(caller, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_ranges(self):
        # Compare the recorded static load with the independent
        # 503-page entry policy, before the later RELRO transition.
        _, segments = recorded_intervals()
        rows = [(8, 41, index, offset, stored, total, start, 4096, flags)
                for index, flags, offset, start, stored, total, _ in segments]
        self.compare_rows([
            (rows, (4096, 0x700000, 0x703000), [
                (0x400000, 0x401000, *READ), (0x401000, 0x58D000, *TEXT),
                (0x58D000, 0x5E5000, *READ), (0x5E5000, 0x5F7000, *DATA),
                (0x700000, 0x703000, *DATA),
            ]),
            ([row(16385, 4096, 5), row(8192, 4096, 4)], (4096, 24576, 28672),
             [(16384, 24576, *TEXT), (8192, 12288, *READ), (24576, 28672, *DATA)]),
            ([row(16384, 1 << 48, 6, width=16384)], (16384, 0, 16384),
             [(16384, 16384 + (1 << 48), *DATA), (0, 16384, *DATA)]),
        ])

    def test_rights(self):
        answers = {0: (False, False, False), 1: (False, False, True),
                   2: (False, True, False), 4: READ, 5: TEXT, 6: DATA, 0x80000005: TEXT}
        cases = []
        for flags in [*range(8), -1, 0x80000005, 0xFFFFFFFF, 1 << 32]:
            expected = [] if flags not in answers else [
                (4096, 8192, *answers[flags]), (8192, 12288, *DATA),
            ]
            cases.append(([row(4096, 1, flags)], (4096, 8192, 12288), expected))
        self.compare_rows(cases)

    def test_refusal(self):
        good = row(4096, 12, 4, stored=4)
        stack = (4096, 16384, 24576)
        cases = [([], stack, []), ([row(3072, 1, 4, width=3072)], (3072, 12288, 15360), [])]
        for invalid in [
            row(8192, 0, 4), row(8192, 1, 7), row(8192, 1, 4, width=8192),
            row(-1, 2, 4), row(8192, 1, 4, stored=-1), row(8192, 2, 4, stored=3),
            row(8192, 1, 4, stored=1, offset=(1 << 64) - 1),
            row((1 << 64) - 2, 1, 4), row(8192, 1 << 64, 4),
            row(8191, 1, 4), row(16383, 2, 5), row(24575, 2, 4),
        ]:
            cases.append(([good, invalid], stack, []))
        for area in [(0, 0, 4096), (4096, 16385, 24576), (4096, 24576, 16384),
                     (4096, 16384, 24575), (4096, 16384, 16384), (4096, 16384, 1 << 64)]:
            cases.append(([good], area, []))
        cases.append(([good], stack, [(4096, 8192, *READ), (16384, 24576, *DATA)]))
        self.compare_rows(cases)


if __name__ == "__main__":
    unittest.main()
