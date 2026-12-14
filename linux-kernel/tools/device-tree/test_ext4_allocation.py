"""TK-EXT4-ALLOCATION-001. Inode allocation on a synthetic root volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_descriptor import CHECK, LOCATE, SEED, checked, observation
from test_ext4_inode import accepted, descriptor, inode, ready
from test_ext4_integrity import checksummed, sealed


# Set inode numbers 2, 8, 9 and 64 in group zero.
BITS = bytes.fromhex("8201000000000080")
BITMAP_CRC = crc32c(BITS, SEED)
MAP = """
plan-map is filesystems ext4 inode-bitmap-read
check-map is filesystems ext4 inode-bitmap
"""
ACCESS = """
present? is filesystems ext4 inode-allocated?
select-inode is filesystems ext4 allocated-read
load-inode is filesystems ext4 allocated-inode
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

    def with_map(self, cases, setup="", *, bits=BITS, data=None, group=0,
                 offset=4096, bitmap_offset=12288):
        source = self.group_data(bits, data=data, group=group, offset=offset)
        source += ACCESS + f"observed is {receipt('bits', offset=bitmap_offset)}\n"
        self.compare_headers(cases, source + setup, fields={"header": sealed()})

    def test_bits(self):
        cases = []
        for number in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 63, 64]:
            value = number in (2, 3, 5, 8, 9, 64)
            cases.append((f"present? (observed, {number})", display(Some(value))))
        self.with_map(cases + [
            ("present? (observed, 0)", "None"),
            ("present? (observed, 65)", "None"),
        ], bits=bytes.fromhex("9601000000000080"))

    def test_next(self):
        row = descriptor(1, bitmap=128, allocation=129, start=136, bitmap_crc=BITMAP_CRC)
        self.with_map([
            ("present? (observed, 64)", "None"),
            ("present? (observed, 65)", "Some false"),
            ("present? (observed, 66)", "Some true"),
            ("present? (observed, 128)", "Some true"),
            ("present? (observed, 129)", "None"),
            ("select-inode (observed, (66, 14, 256))",
             display(Some((REGION, (14, 557312, 256, 256))))),
        ], data=row, group=1, offset=4160, bitmap_offset=528384)

    def test_plan(self):
        self.with_map([
            ("select-inode (observed, (2, 14, 256))",
             display(Some((REGION, (14, 33024, 256, 256))))),
            ("select-inode (observed, (2, 11, 256))", "None"),
            ("select-inode (observed, (2, 12, 256))", "None"),
            ("select-inode (observed, (2, 13, 256))", "None"),
            ("select-inode (observed, (2, 14, 255))", "None"),
            ("select-inode (observed, (3, 14, 256))", "None"),
            ("select-inode (observed, (65, 14, 256))", "None"),
        ])

    def test_unknown(self):
        data = inode()
        wrong = descriptor(bitmap_crc=BITMAP_CRC ^ 1)
        self.with_map([
            ("observed", MISMATCH),
            ("present? (observed, 2)", "None"),
            ("select-inode (observed, (2, 14, 256))", "None"),
            ("load-inode ((observed, 2, 14, 256), Some (facts, 14, 33024, 256, item))",
             "UnavailableInode"),
        ], self.bind("item", data), data=wrong)

    def test_free(self):
        # A complete, checksummed inode cannot replace an allocation decision.
        data = inode()
        self.with_map([
            ("present? (observed, 2)", "Some false"),
            ("select-inode (observed, (2, 14, 256))", "None"),
            ("load-inode ((observed, 2, 14, 256), Some (facts, 14, 33024, 256, item))",
             "UnavailableInode"),
        ], self.bind("item", data), bits=bytes(8))

    def test_load(self):
        data = inode()
        self.with_map([
            ("load-inode ((observed, 2, 14, 256), Some (facts, 14, 33024, 256, item))",
             accepted(data, ticket=14)),
            ("load-inode ((observed, 2, 13, 256), Some (facts, 13, 33024, 256, item))",
             "UnavailableInode"),
            ("load-inode ((observed, 2, 14, 256), Some (facts, 14, 32768, 256, item))",
             "UnavailableInode"),
        ], self.bind("item", data))


if __name__ == "__main__":
    unittest.main()
