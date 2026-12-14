"""LK-X64-AUXV-002. Synthetic x86-64 startup fields and complete saved records."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import TABLE


NATIVE = TABLE.with_name("elf64-auxiliary.t")
FIELDS = """
fields is linux elf64-auxiliary auxiliary-file-fields
missing : Optional (Int, Int, Int, Int, Int, Int) is None
"""
START = (4096, 20481, 12352, 3, 28674, 20480)
MOVED = (4096, 20481, 12352, 3, 4098, -4096)
WORD = 2**64


class ElfAuxiliary(PublishedComparison):
    def compare_fields(self, cases):
        calls = ["fields missing"]
        expected = [None]
        for startup, result in cases:
            calls.append("fields (Some " + display(startup) + ")")
            expected.append(None if result is None else Some(result))
        self.compare_text(FIELDS + "(" + ", ".join(calls) + ")\n", LINUX_LIBRARY,
                          [NATIVE], display(tuple(expected)), check_file=True)

    def test_file_fields(self):
        self.compare_fields([
            (START, (4096, 12352, 56, 3, 20480, 20481)),
            (MOVED, (4096, 12352, 56, 3, WORD - 4096, 20481)),
            ((4096, 0, 0, 1, 0, 0), (4096, 0, 56, 1, 0, 0)),
            ((4096, 0, WORD - 56, 1, 0, 0), (4096, WORD - 56, 56, 1, 0, 0)),
            ((4096, 0, 32, 1170, 0, 0), (4096, 32, 56, 1170, 0, 0)),
        ])

    def test_extent(self):
        self.compare_fields([
            ((16384, 0, 0, 1, 0, 0), None),
            ((4096, WORD, 0, 1, 0, 0), None),
            ((4096, 0, -1, 1, 0, 0), None),
            ((4096, 0, WORD - 55, 1, 0, 0), None),
            ((4096, 0, 0, 0, 0, 0), None),
            ((4096, 0, 0, 1171, 0, 0), None),
        ])

    def test_displacement(self):
        self.compare_fields([
            ((4096, 0, 0, 1, 1, 1), None),
            ((4096, 0, 0, 1, 4095, 4096), None),
            ((4096, 0, 0, 1, WORD - 4096, -4096), None),
            ((4096, 0, 0, 1, WORD, 0), None),
            ((4096, 0, 0, 1, -1, -4096), None),
            ((4096, 0, 0, 1, 0, -WORD), None),
        ])


if __name__ == "__main__":
    unittest.main()
