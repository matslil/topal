"""TK-EXT4-BLOCK-001. Synthetic root blocks and allocation checks."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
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


# Group zero has 57 actual blocks, a nominal span of 64, and 8192
# bits in its bitmap block. The descriptor carries only the low checksum.
SMALL = {0: 64, 4: 58, 20: 1, 24: 0, 28: 0, 32: 64, 36: 64, 96: 0x42}
UNAVAILABLE = "UnavailableBlockMap"
INVALID = "InvalidBlockBitmap"
BAD = "BadBlockChecksum"
FREE = "FreeRootBlock"
VERIFY = """
candidate is locate (entry, 0)
bitmap-read is filesystems ext4 block-bitmap-read
check-block is filesystems ext4 block-bitmap
"""
ONES = """
ones : List Int is Entry ( 255, Empty )
""" + "".join(
    f"ones{i} is {prior} concat {prior}\n"
    for i, prior in enumerate(["ones"] + [f"ones{j}" for j in range(11)])
)


def marked(blocks, *, first=1, span=64):
    value = sum(1 << (block - first) for block in blocks)
    return value.to_bytes(span // 8, "little")


# Blocks 1 and 2 hold primary metadata, 3 and 4 are the maps,
# 8 to 23 the inode table, 25 the data and 58 to 64 the padding.
USED = {1, 2, 3, 4, *range(8, 24), 25, *range(58, 65)}
PREFIX = marked(USED)
SMALL_CRC = crc32c(PREFIX, SEED)
FULL = marked({0, 1, 2, 3, 8, 9, 10, 11, 20}, first=0, span=128)
FULL_CRC = crc32c(FULL, SEED)
SMALL_PLAN = "MappedRootBlock " + display((
    REGION, (11, 12, 13, 14), (1024, 1, 58, 64, 3), (3, 4, 8, 24),
    (SEED, SMALL_CRC & 0xFFFF, -1, inode_seed(2, GENERATION)), (1024, 0x80000, 0, 25),
))
PRESENT = f"AllocatedRootBlock ({SMALL_PLAN}, 15)"


def receipt(data="bitmap", *, ticket=15, offset=3072, count=1024, region="facts",
            plan="candidate", serial=15, space=1024):
    return (f"check-block (({plan}, {serial}, {space}), "
            f"Some ({region}, {ticket}, {offset}, {count}, {data}))")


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

    def small(self, cases, *, prefix=PREFIX, extra=""):
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC,
                         block_crc=crc32c(prefix, SEED), width=32)
        data = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        source = (self.bind("desc", row) + self.bind("bits", BITS)
                  + self.bind("item", data) + self.bind("prefix", prefix))
        setup = source + ONES + """
primary is decode (current, Some (facts, 11, 1024, 1024, header))
check is filesystems ext4 group-descriptor
group is check ((primary, 0, 12, 32), Some (facts, 12, 2048, 32, desc))
inspect is filesystems ext4 inode-bitmap
observed is inspect ((group, 13, 8), Some (facts, 13, 4096, 8, bits))
load-root is filesystems ext4 allocated-root
entry is load-root ((observed, 14, 256), Some (facts, 14, 8448, 256, item))
locate is filesystems ext4 root-block
bitmap is prefix concat (ones9 select-index (8 .. 1024))
""" + VERIFY + extra
        self.compare_headers(cases, setup, fields={"header": sealed(SMALL)})

    def test_bitmap(self):
        self.small([
            ("candidate", SMALL_PLAN),
            ("bitmap-read (candidate, (15, 1024))", display(Some((REGION, (15, 3072, 1024, 1024))))),
            (receipt(), PRESENT),
        ])

    def test_requests(self):
        cases = [(f"bitmap-read (candidate, ({i}, 1024))", "None") for i in (0, 11, 12, 13, 14)]
        self.small(cases + [
            ("bitmap-read (candidate, (15, 1023))", "None"),
            ("bitmap-read (locate (entry, 1), (15, 1024))", "None"),
            (receipt(ticket=14, serial=14), UNAVAILABLE),
            (receipt(space=1023), UNAVAILABLE),
            (receipt(plan="locate (entry, 1)"), UNAVAILABLE),
            (receipt(), PRESENT),
        ])

    def test_delivery(self):
        self.small([
            (receipt(ticket=16), UNAVAILABLE),
            (receipt(region="(7, 4, 1048576, 2097152, 512, 512)"), UNAVAILABLE),
            (receipt(offset=4096), UNAVAILABLE),
            (receipt(count=8), UNAVAILABLE),
            (receipt("prefix"), UNAVAILABLE),
            (receipt("bitmap append 0"), UNAVAILABLE),
            (receipt("short append 256"), UNAVAILABLE),
            (receipt("short append (-1)"), UNAVAILABLE),
            (receipt("short append 254"), INVALID),
            (receipt("damaged"), BAD),
            (receipt(), PRESENT),
        ], extra="""
short is bitmap select-index (0 .. 1023)
damaged is zero concat (bitmap select-index (1 .. 1024))
""")

    def test_bit(self):
        self.small([(receipt(), FREE)], prefix=marked((USED - {25}) | {24, 26}))

    def test_metadata(self):
        for i, block in enumerate((1, 3, 4, 14, 23, 58)):
            if i:
                self.new_workspace()
            try:
                self.small([(receipt(), INVALID)], prefix=marked(USED - {block}))
            except Exception as error:
                error.add_note(f"bitmap missing block {block}")
                raise

    def test_upper(self):
        # A matching low half cannot substitute for the wide checksum.
        source = self.bind("prefix", FULL) + ONES + VERIFY + f"""
facts is {display(REGION)}
bitmap is prefix concat (ones11 select-index (16 .. 4096))
"""
        self.root_cases([
            (receipt(offset=8192, count=4096, space=4096), BAD),
        ], inode(mapping=leaf((0, 1, 20))), setup=source, block_crc=FULL_CRC ^ 0x10000)


if __name__ == "__main__":
    unittest.main()
