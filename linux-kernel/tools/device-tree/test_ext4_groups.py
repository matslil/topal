"""TK-EXT4-GROUPS-001. Invented block groups on a read-only volume."""

import unittest

from test_ext4 import HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import SMALL
from test_ext4_extents import leaf
from test_ext4_inode import descriptor, inode
from test_ext4_integrity import sealed


GROUPS = SMALL | {0: 28 * 64, 4: 1793, 96: 0xC2, 206: 3}
BOUNDS = """
bounds is filesystems ext4 group-interval
primary is decode (current, Some (facts, 11, 1024, 1024, header))
"""


class Ext4Groups(HeaderComparison):
    show_stages = True

    def test_prefix(self):
        # 28 wide descriptors take two 1 KiB blocks. Three more are reserved.
        copies = {0, 1, 3, 5, 7, 9, 25, 27}
        cases = []
        for group in range(28):
            start = 1 + 64 * group
            floor = start + (6 if group in copies else 0)
            cases.append((f"bounds (primary, {group})",
                          f"Some ({start}, {start + 64}, {floor})"))
        cases.extend([("bounds (primary, -1)", "None"), ("bounds (primary, 28)", "None")])
        self.compare_headers(cases, BOUNDS, fields={"header": sealed(GROUPS)})

    def test_layouts(self):
        self.compare_headers([
            ("bounds (primary, 2)", "Some (129, 193, 132)"),
            ("bounds (short, 27)", "None"),
            ("bounds (other, 2)", "None"),
            ("bounds (distributed, 2)", "None"),
            ("bounds (plain, 2)", "None"),
        ], BOUNDS + """
short is decode (current, Some (facts, 11, 1024, 1024, cut))
other is decode (current, Some (facts, 11, 1024, 1024, explicit))
distributed is decode (current, Some (facts, 11, 1024, 1024, meta))
plain is decode (current, Some (facts, 11, 1024, 1024, unchecked))
""", fields={
            "header": sealed(GROUPS | {92: 0x2C, 100: 0x46A, 206: 0}),
            "cut": sealed(GROUPS | {4: 1734}),
            "explicit": sealed(GROUPS | {92: 0x23C}),
            "meta": sealed(GROUPS | {96: 0xD2}),
            "unchecked": GROUPS,
        })

    def root(self, row, physical=25):
        data = inode(mapping=leaf((0, 1, physical)), size=1024, sectors=2)
        return (self.bind("desc", row) + self.bind("bits", BITS)
                + self.bind("item", data) + BOUNDS + """
check is filesystems ext4 group-descriptor
group is check ((primary, 0, 12, 32), Some (facts, 12, 2048, 32, desc))
inspect is filesystems ext4 inode-bitmap
observed is inspect ((group, 13, 8), Some (facts, 13, 4096, 8, bits))
load-root is filesystems ext4 allocated-root
entry is load-root ((observed, 14, 256), Some (facts, 14, 8448, 256, item))
locate is filesystems ext4 root-block
""")

    def test_local(self):
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        self.compare_headers([
            ("bounds (primary, 1)", "Some (65, 122, 67)"),
            ("filesystems ext4 inode-allocated? (observed, 2)", "Some true"),
            ("locate (entry, 0)", "NoRootBlock"),
        ], self.root(row), fields={"header": sealed(SMALL | {0: 128, 4: 122, 96: 0x242})})


if __name__ == "__main__":
    unittest.main()
