"""TK-BLOCK-READ-001. Invented labels, sector counts and byte lists only."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


BLOCK = KERNEL / "kernel/drivers/block-read.t"
DRIVERS = "use library drivers (version is v0.1)\n"
MAX = 2**64 - 1
START = """
read is drivers block-read block-read
ask is drivers block-read block-request
result is drivers block-read block-result
within is drivers block-read block-range?
region is Some (7, 3, 4096, 8192, 512, 1300)
owner is (7, 3, 11)
"""
PENDING = "ReadPending"
MISSING = "NoReadResult"


def request(start, length, ticket=11):
    return display(Some((7, 3, ticket, start, length)))


class BlockRead(PublishedComparison):
    def compare_read(self, cases, setup="", *, libraries=DRIVERS, modules=None):
        calls, expected = zip(*cases, strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules or [BLOCK],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_bounds(self):
        self.compare_read([
            ("within (0, 0, 0)", "true"),
            ("within (7, 1, 8)", "true"),
            ("within (8, 0, 8)", "true"),
            ("within (8, 1, 8)", "false"),
            ("within (0, -1, 8)", "false"),
            ("within (-1, 1, 8)", "false"),
            ("within (0, 0, -1)", "false"),
            (f"within ({MAX}, 0, {MAX})", "true"),
            (f"within ({MAX}, 1, {MAX})", "false"),
            (f"within ({MAX}, {MAX}, {MAX})", "false"),
        ])

    def test_plan(self):
        self.compare_read([
            ("ask (read (region, (11, 0, 1, 1)))", request(4096, 512)),
            ("ask (read (region, (11, 512, 512, 512)))", request(4608, 512)),
            ("ask (read (region, (11, 511, 2, 2)))", request(4096, 1024)),
            ("ask (read (region, (11, 511, 514, 514)))", request(4096, 1024)),
            ("ask (read (region, (11, 8191, 1, 1)))", request(11776, 512)),
            ("ask empty-read", "None"),
            ("result (empty-read, owner)", "ReadBytes Empty"),
            ("result (empty-read, (7, 4, 11))", MISSING),
            ("result (waiting, owner)", PENDING),
            ("result (waiting, (7, 3, 12))", MISSING),
        ], """
empty-read is read (region, (11, 8192, 0, 0))
waiting is read (region, (11, 0, 8192, 8192))
""")

    def test_refusal(self):
        geometry = (7, 3, 4096, 8192, 512, 1300)
        cases = []
        for i, bad in enumerate((0, -1, 1, 8193, 0, 511)):
            facts = list(geometry)
            facts[i] = bad
            cases.append((f"read (Some {display(tuple(facts))}, (11, 1, 1, 1))",
                          "RefusedWindow"))
        for bad in [(0, 1, 1, 1), (11, -1, 1, 1), (11, 8191, 2, 2),
                    (11, 1, -1, 1), (11, 8193, 0, 0), (11, 0, 3, 2)]:
            cases.append((f"read (region, {display(bad)})", "RefusedWindow"))
        self.compare_read(cases + [
            ("read (absent, (11, 0, 0, 0))", "RefusedWindow"),
            ("ask (read (region, (11, 0, 3, 3)))", request(4096, 512)),
        ], "absent : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_wide(self):
        # The portable byte arithmetic can cross a machine word.
        size = MAX * 512
        self.compare_read([
            (f"ask (read (wide, (11, {size - 1}, 1, 1)))", request(size - 512, 512)),
            (f"ask (read (wide, (11, {size - 1}, 2, 2)))", "None"),
            ("ask (read (large, (11, 4095, 2, 2)))", request(8192, 8192)),
            ("ask (read (large, (11, 1024, 1024, 1024)))", request(8192, 4096)),
        ], f"""
wide is Some (7, 3, 0, {size}, 512, 512)
large is Some (7, 3, 8192, 8192, 4096, 12288)
""")


if __name__ == "__main__":
    unittest.main()
