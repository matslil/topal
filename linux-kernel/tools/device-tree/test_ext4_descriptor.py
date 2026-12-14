"""TK-EXT4-DESCRIPTOR-001. Synthetic primary and group records only."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_integrity import decode, sealed


LOCATE = f"""
locate is filesystems ext4 descriptor-read
primary is {decode("header")}
"""


def read_at(offset, width=64, space=64):
    return display(Some((REGION, (12, offset, width, space))))


class Ext4Descriptor(HeaderComparison):
    def locate(self, cases, changes=None):
        self.compare_headers(cases, LOCATE, fields={"header": sealed(changes)})

    def test_positions(self):
        self.locate([
            ("locate (primary, (0, 12, 64))", read_at(4096)),
            ("locate (primary, (3, 12, 128))", read_at(4288, space=128)),
            ("locate (primary, (4, 12, 64))", "None"),
            ("locate (primary, (-1, 12, 64))", "None"),
            ("locate (primary, (0, 11, 64))", "None"),
            ("locate (primary, (0, 0, 64))", "None"),
            ("locate (primary, (0, 12, 63))", "None"),
        ])

    def test_boundary(self):
        # 65 groups of seven blocks. Group 64 starts a second table block.
        self.locate([
            ("locate (primary, (63, 12, 64))", read_at(8128)),
            ("locate (primary, (64, 12, 64))", read_at(8192)),
            ("locate (primary, (65, 12, 64))", "None"),
        ], {0: 65 * 64, 4: 455, 32: 7, 36: 7, 40: 64})

    def test_narrow(self):
        self.locate([
            ("locate (primary, (0, 12, 64))", read_at(2048, width=32)),
            ("locate (primary, (2, 12, 64))", read_at(2112, width=32)),
        ], {20: 1, 24: 0, 28: 0, 96: 0x42})

    def test_layout(self):
        self.compare_headers([
            ("locate (primary, (0, 12, 64))", "None"),
            (f"locate ({decode('plain')}, (0, 12, 64))", "None"),
            (f"locate ({decode('bad')}, (0, 12, 64))", "None"),
        ], LOCATE, fields={
            "header": sealed({96: 0xD2}),
            "plain": {},
            "bad": sealed() | {1019: 2},
        })

    def test_table(self):
        # One block follows the primary. The first record fits, the second fails.
        facts = (REGION, 11, 1024, 3, 1, 2, 1, 64, 256, 1024, 60, 0x20C2, 0x46B)
        self.locate([
            ("primary", "ChecksummedGeometry " + display((facts, 0))),
            ("locate (primary, (0, 12, 1024))", "None"),
        ], {0: 128, 4: 3, 20: 1, 24: 0, 28: 0, 32: 1, 36: 1, 96: 0x20C2, 254: 1024})


if __name__ == "__main__":
    unittest.main()
