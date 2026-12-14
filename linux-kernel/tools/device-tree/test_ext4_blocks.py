"""TK-EXT4-BLOCK-001. Synthetic root blocks and allocation checks."""

import unittest

from test_device_tree import display
from test_ext4_allocation import BITS, BITMAP_CRC, VolumeComparison
from test_ext4_descriptor import SEED
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, SLOT_READ, descriptor, inode, inode_seed
from test_ext4_integrity import sealed
from test_ext4 import REGION


ABSENT = "NoRootBlock"
MAP_ROOT = """
inode-owner is (7, 3, 14)
entry is load-root (key, deliver (inode-done, inode-owner))
locate is filesystems ext4 root-block
"""


def mapped(logical=0, physical=20, *, size=4096):
    return "MappedRootBlock " + display((
        REGION, (11, 12, 13, 14), (4096, 0, 128, 128, 2), (2, 3, 8, 12),
        (SEED, 0, 0, inode_seed(2, GENERATION)), (size, 0x80000, logical, physical),
    ))


class Ext4Blocks(VolumeComparison):
    def volume(self, data, **changes):
        row = descriptor(bitmap_crc=BITMAP_CRC, **changes)
        return (self.from_volume(BITS, row=row) + self.bind("item", data)
                + SLOT_READ + MAP_ROOT)

    def root_cases(self, cases, data, *, changes=None, setup="", **fields):
        self.compare_headers(cases, self.volume(data, **fields) + setup,
                             fields={"header": sealed(changes or {})}, board=True)

    def test_location(self):
        self.root_cases([
            ("locate (entry, 0)", mapped(size=12288)),
            ("locate (entry, 1)", mapped(1, 21, size=12288)),
            ("locate (entry, 2)", mapped(2, 127, size=12288)),
            ("locate (entry, 3)", ABSENT),
            ("locate (entry, -1)", ABSENT),
        ], inode(mapping=leaf((0, 2, 20), (2, 1, 127)), size=12288, sectors=24))

    def test_bounds(self):
        # The target can be clear while the remainder of its run overlaps.
        data = leaf((0, 1, 2), (1, 1, 3), (2, 2, 7), (4, 2, 11))
        self.root_cases([(f"locate (entry, {i})", ABSENT) for i in (0, 1, 2, 5)],
                        inode(mapping=data, size=6 * 4096, sectors=48))

    def test_layout(self):
        self.root_cases([("locate (entry, 0)", ABSENT)],
                        inode(mapping=leaf((0, 1, 20))), changes={96: 0x82})

    def test_representation(self):
        mapping = leaf((0, 1, 20))
        bindings, cases = [], []
        for i, data in enumerate((inode(mapping=mapping, flags=0),
                                  inode(mapping=mapping, flags=0x10080000),
                                  inode(mapping=mapping, size=4095),
                                  inode(mapping=leaf((0, 1, 1))))):
            bindings.append(self.bind(f"record{i}", data))
            bindings.append(f"candidate{i} is load-root (key, "
                            f"Some (facts, 14, 33024, 256, record{i}))\n")
            cases.append((f"locate (candidate{i}, 0)", ABSENT))
        self.root_cases(cases + [("locate (entry, 0)", mapped())], inode(mapping=mapping),
                        setup=f"facts is {display(REGION)}\n" + "".join(bindings))

    def test_group(self):
        data = leaf((0, 1, 130), (1, 2, 35), (3, 2, 127), (5, 2, 40))
        self.root_cases([
            ("locate (entry, 0)", ABSENT),
            ("locate (entry, 2)", mapped(2, 36, size=7 * 4096)),
            ("locate (entry, 3)", ABSENT),
        ], inode(mapping=data, size=7 * 4096, sectors=56))

    def test_missing(self):
        self.root_cases([
            ("locate (load-root (key, deliver (failed, inode-owner)), 0)", ABSENT),
            ("locate (entry, 0)", ABSENT),
        ], inode(mapping=leaf((0, 1, 20))), flags=6)


if __name__ == "__main__":
    unittest.main()
