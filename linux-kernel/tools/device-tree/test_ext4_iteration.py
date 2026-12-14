"""TK-EXT4-ITERATION-001. Linear positions on fixed directory data."""

import unittest

from test_device_tree import Some, display
from test_ext4_directory import DirectoryComparison, INITIAL, change, record, sealed_leaf


HEAD = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(0, b"", 0, 12)
                   + record(11, b"bin", 2) + record(0, b"", 0, 964))
TAIL = sealed_leaf(record(0, b"", 0, 12) + record(13, b"shell", 1)
                   + record(13, b"alt", 0) + record(0, b"", 0, 972))
FIRST = [(2, 0, 2, b"."), (2, 12, 2, b".."), (11, 36, 2, b"bin")]
STARTS = FIRST + [(13, 1036, 1, b"shell"), (13, 1052, 0, b"alt")]
LINUX = [(2, 12, 4, b"."), (2, 36, 4, b".."), (11, 1036, 4, b"bin"),
         (13, 1052, 8, b"shell"), (13, 2048, 0, b"alt")]
COLLECT = f"""
context is (1024, 66, 524288, {INITIAL})
extend is filesystems ext4-directory append-linear
cookies is filesystems ext4-directory with-cookies
empty : List (Int, Int, Int, List Int) is Empty
"""


class Ext4Iteration(DirectoryComparison):
    def starts(self, cases, data, prior=FIRST):
        setup = (COLLECT + self.bind_block("item", data)
                 + self.bind_rows("previous", prior) + "\n")
        self.compare_directory(cases, setup)

    def test_positions(self):
        self.starts([
            ("extend ((context, 64, 0, item), empty)", display(Some(FIRST))),
            ("extend ((context, 64, 0, item), previous)", "None"),
            ("extend ((context, 64, 1, item), empty)", "None"),
            ("extend ((context, 64, -1, item), previous)", "None"),
        ], HEAD)

    def test_gap(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", display(Some(STARTS))),
        ], TAIL)

    def test_unused(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", display(Some(FIRST))),
        ], sealed_leaf(record(0, b"old", 2, 1012)))

    def test_duplicate(self):
        for i, name in enumerate((b"bin", b".", b"..")):
            if i:
                self.new_workspace()
            self.starts([
                ("extend ((context, 64, 1, item), previous)", "None"),
            ], sealed_leaf(record(19, name, 2, 1012)))

    def test_late(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", "None"),
        ], change(TAIL, -13))

    def test_cookies(self):
        self.compare_directory([
            ("cookies (prior, 2048)", display(LINUX)),
            ("cookies (prior, 3072)", display(LINUX[:-1] + [(13, 3072, 0, b"alt")])),
        ], COLLECT + self.bind_rows("prior", STARTS))

    def test_types(self):
        kinds = [(i + 11, i * 12, i, bytes([65 + i])) for i in range(8)]
        expected = [(i + 11, 12 * (i + 1), code, bytes([65 + i]))
                    for i, code in enumerate((0, 8, 4, 2, 6, 1, 12, 10))]
        self.compare_directory([
            ("cookies (prior, 96)", display(expected)),
        ], COLLECT + self.bind_rows("prior", kinds))


if __name__ == "__main__":
    unittest.main()
