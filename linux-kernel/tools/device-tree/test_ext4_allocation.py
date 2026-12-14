"""TK-EXT4-ALLOCATION-001. Inode allocation on a synthetic root volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_descriptor import CHECK, LOCATE, SEED, checked, observation
from test_ext4_inode import descriptor, ready
from test_ext4_integrity import checksummed, sealed


# Set inode numbers 2, 8, 9 and 64 in group zero.
BITS = bytes.fromhex("8201000000000080")
BITMAP_CRC = crc32c(BITS, SEED)
MAP = """
plan-map is filesystems ext4 inode-bitmap-read
check-map is filesystems ext4 inode-bitmap
"""
ABSENT = "UnavailableMap"
MISMATCH = "BadBitmapChecksum"


def receipt(name, *, source="group", region="facts", ticket=13, offset=12288, count=8):
    return (f"check-map (({source}, 13, 8), "
            f"Some ({region}, {ticket}, {offset}, {count}, {name}))")


def expected(bits=BITS, seed=SEED, incompatible=0xC2):
    row = descriptor(bitmap_crc=crc32c(bits, seed), seed=seed)
    group = checked(row, checksummed(seed, incompatible), 0)
    table = ready(seed=seed, incompatible=incompatible)
    return f"CheckedMap ({group}, {table}, 13, {display(bits)})"


class Ext4Allocation(HeaderComparison):
    def group_data(self, bits=BITS, *, seed=SEED, data=None, group=0, offset=4096):
        if data is None:
            data = descriptor(group, bitmap_crc=crc32c(bits, seed), seed=seed)
        source = LOCATE + CHECK + MAP + self.bind("desc", data) + self.bind("bits", bits)
        row = observation("desc", group=group, offset=offset, count=len(data))
        return source + f"group is {row}\n"

    def test_request(self):
        self.assertEqual(BITMAP_CRC, 0xCBF758E3)
        self.compare_headers([
            ("plan-map (group, (13, 8))", display(Some((REGION, (13, 12288, 8, 8))))),
            ("plan-map (group, (13, 7))", "None"),
            ("plan-map (group, (11, 8))", "None"),
            ("plan-map (group, (12, 8))", "None"),
            ("plan-map (group, (0, 8))", "None"),
            (receipt("bits"), expected()),
        ], self.group_data(), fields={"header": sealed()})

    def test_integrity(self):
        source = self.group_data()
        for name, mask in (("low", 1), ("high", 0x10000)):
            row = descriptor(bitmap_crc=BITMAP_CRC ^ mask)
            source += self.bind(name, row)
            source += f"{name}-group is {observation(name)}\n"
        self.compare_headers([
            (receipt("bits", source="low-group"), MISMATCH),
            (receipt("bits", source="high-group"), MISMATCH),
            (receipt("first"), MISMATCH),
            (receipt("last"), MISMATCH),
            (receipt("bits"), expected()),
        ], source + """
first is zero concat (bits select-index (1 .. 8))
last is (bits select-index (0 .. 7)) append 0
""", fields={"header": sealed()})

    def test_delivery(self):
        other = display((7, 4, *REGION[2:]))
        self.compare_headers([
            (receipt("bits", region=other), ABSENT),
            (receipt("bits", ticket=12), ABSENT),
            (receipt("bits", offset=8192), ABSENT),
            (receipt("bits", count=7), ABSENT),
            (receipt("prefix"), ABSENT),
            (receipt("bits append 0"), ABSENT),
            (receipt("prefix append 256"), ABSENT),
            ("check-map ((group, 13, 7), Some (facts, 13, 12288, 8, bits))", ABSENT),
            (receipt("bits"), expected()),
        ], self.group_data() + "prefix is bits select-index (0 .. 7)\n",
            fields={"header": sealed()})

    def test_compact(self):
        data = descriptor(width=32, bitmap_crc=BITMAP_CRC)
        facts = (REGION, 11, 4096, 512, 0, 4, 128, 64, 256, 32, 60, 0x42, 0x46B)
        primary = "ChecksummedGeometry " + display((facts, SEED, 0, 0))
        group = checked(data, primary, 0)
        table = ready(incompatible=0x42)
        self.compare_headers([
            (receipt("bits"), f"CheckedMap ({group}, {table}, 13, {display(BITS)})"),
            (receipt("other"), MISMATCH),
        ], self.group_data(data=data) + self.bind("other", bytes(8)),
            fields={"header": sealed({96: 0x42})})

    def test_seed(self):
        self.compare_headers([
            (receipt("bits"), expected(seed=0, incompatible=0x20C2)),
        ], self.group_data(seed=0), fields={"header": sealed({96: 0x20C2, 624: 0})})

    def test_table(self):
        self.compare_headers([
            ("plan-map (group, (13, 8))", "None"),
            (receipt("bits"), ABSENT),
        ], self.group_data(data=descriptor(allocation=8, bitmap_crc=BITMAP_CRC)),
            fields={"header": sealed()})

    def test_partial(self):
        # Four inodes fill a 1 KiB table, but only part of one bitmap byte.
        data = descriptor(bitmap=3, allocation=4)
        self.compare_headers([
            ("filesystems ext4 inode-table group", ready(size=1024, per_group=4)),
            ("plan-map (group, (13, 8))", "None"),
            (receipt("bits", offset=4096), ABSENT),
        ], self.group_data(data=data, offset=2048),
            fields={"header": sealed({0: 16, 20: 1, 24: 0, 28: 0, 40: 4})})


if __name__ == "__main__":
    unittest.main()
