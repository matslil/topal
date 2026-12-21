"""TK-LINUX-ELF-RESERVATION-001. Compare numeric page and byte bounds."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_placement import BASE, FIRST, PAIR, SECOND


NONE = "NoReservedProgram"
WINDOW = """
reserve is policy elf-loads stack-reservation
domain is (4096, 4096, 65536, unused)
adjacent is (4096, 4096, 65536, unused append (12288, 16384) append (4096, 8192))
"""
OFFERS = """
joint is policy elf-loads reserve-program
no-files : List (Int, Int, Int) is Empty
main-key is no-files append (8, 41, 32768)
files is main-key append (5, 42, 4096)
inputs is (order is both, main is main, interpreter is peer, versions is files)
solo is (order is one, main is main, interpreter is no-input, versions is main-key)
space is (main is first, interpreter is second, page is 4096, minimum is 4096, ceiling is 65536, occupied is unused, low is 65040, high is 65536)
gap is space with (interpreter is no-offer, low is 16384, high is 20480)
"""


class ElfReservation(PublishedComparison):
    show_stages = True

    def compare_rows(self, setup, cases):
        calls, expected = zip(*cases, strict=True)
        body = BASE + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_rounding(self):
        self.compare_rows(WINDOW, [
            ("reserve (domain, (4096, 4097))", display(Some((4096, 8192)))),
            ("reserve (domain, (8191, 8193))", display(Some((4096, 12288)))),
            ("reserve (domain, (65040, 65536))", display(Some((61440, 65536)))),
            ("reserve ((16384, 0, 65536, unused), (16385, 32768))", display(Some((16384, 32768)))),
            ("reserve ((16384, 0, 65536, unused), (1, 16385))", display(Some((0, 32768)))),
            ("reserve (adjacent, (8200, 12288))", display(Some((8192, 12288)))),
            ("reserve (adjacent, (8191, 12288))", "None"),
            ("reserve (adjacent, (8192, 12289))", "None"),
        ])

    def test_bounds(self):
        bounds = [(0, 4097), (-1, 4097), (4095, 8192), (4096, 4096), (8192, 4096),
                  (65535, 65537), (65536, 65537)]
        domains = [(0, 4096, 65536), (-1, 0, 65536), (3072, 0, 61440),
                   (4096, -4096, 65536), (4096, 1, 65536), (4096, 4096, 65535),
                   (4096, 4096, 2**64)]
        self.compare_rows(WINDOW, [
            *((f"reserve (domain, {display(pair)})", "None") for pair in bounds),
            *((f"reserve (({page}, {low}, {high}, unused), (8192, 12288))", "None")
              for page, low, high in domains),
            ("reserve ((4096, 4096, 65536, unused append (4097, 8192)), (8192, 12288))", "None"),
            ("reserve ((4096, 0, 65536, unused), (0, 1))", "None"),
            ("reserve (domain, (8192, 12288))", display(Some((8192, 12288)))),
        ])

    def test_joint(self):
        self.compare_rows(PAIR + OFFERS, [
            ("joint (inputs, space)", f"ReservedPages (PairedPages ({FIRST}, {SECOND}), 65040, 65536)"),
            ("joint (solo, gap)", f"ReservedPages (DirectPages {FIRST}, 16384, 20480)"),
            ("joint (inputs, gap with (interpreter is second))", NONE),
            ("joint (solo, gap with (low is 16383))", NONE),
            ("joint (solo, gap with (high is 20481))", NONE),
            ("joint (inputs, space with (low is 28671))", NONE),
            ("joint (inputs, space with (occupied is unused append (61440, 65536)))", NONE),
            ("joint (inputs, space with (occupied is unused append (16384, 20480)))", NONE),
            ("joint (inputs, space with (high is 65040))", NONE),
        ])

    def test_versions(self):
        self.compare_rows(PAIR + OFFERS, [
            ("joint (inputs with (versions is main-key), space)", NONE),
            ("joint (inputs with (versions is main-key append (5, 42, 4095)), space)", NONE),
            ("joint (inputs with (versions is main-key append (5, 43, 4096)), space)", NONE),
            ("joint (inputs with (order is one), space)", NONE),
            ("joint (solo with (versions is files), gap)", NONE),
            ("joint (solo with (versions is no-files), gap)", NONE),
            ("joint (solo, space)", NONE),
            ("joint (solo, gap)", f"ReservedPages (DirectPages {FIRST}, 16384, 20480)"),
        ])


if __name__ == "__main__":
    unittest.main()
