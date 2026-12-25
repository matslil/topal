"""TK-EXT4-GROUPS-001. Invented block groups on a read-only volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import ONES, SMALL, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import entries, expected, sealed_leaf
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

    def root(self, row, physical=25, count=1):
        data = inode(mapping=leaf((0, count, physical)), size=count * 1024, sectors=count * 2)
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

    def volume(self, cases, extra="", *, changes=None, physical=25, count=1, block_crc=0):
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC,
                         block_crc=block_crc, width=32)
        fields = SMALL | {0: 192, 4: 186, 96: 0x242} | (changes or {})
        setup = self.root(row, physical, count) + """
begin is filesystems ext4 group-scan
ask is filesystems ext4 group-scan-read
finish is filesystems ext4 group-scan-return
ready? is filesystems ext4 groups-ready?
start is begin (entry, (15, 17, 32))
"""
        self.compare_headers(cases, setup + extra, fields={"header": sealed(fields)})

    def test_scan(self):
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32, flags=7)
        self.volume([
            ("ask start", "Some ((7, 3, 1048576, 2097152, 512, 512), (15, 2080, 32, 32))"),
            ("ready? start", "false"),
            ("ask next", "Some ((7, 3, 1048576, 2097152, 512, 512), (16, 2112, 32, 32))"),
            ("ready? next", "false"),
            ("ready? done", "true"),
            ("ask done", "None"),
            ("finish (done, second)", "InvalidGroups"),
            ("finish (next, first)", "InvalidGroups"),
            ("finish (start, missing)", "InvalidGroups"),
            ("begin (entry, (15, 16, 32))", "InvalidGroups"),
            ("begin (entry, (14, 17, 32))", "InvalidGroups"),
            ("begin (entry, (15, 17, 31))", "InvalidGroups"),
        ], self.bind("one", one) + self.bind("two", two) + """
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
first is Some (facts, 15, 2080, 32, one)
second is Some (facts, 16, 2112, 32, two)
next is finish (start, first)
done is finish (next, second)
""")

    def test_overlap(self):
        # Each of these descriptors has a fresh checksum for its actual fields.
        rows = [
            descriptor(1, bitmap=24, allocation=25, start=24, width=32),
            descriptor(1, bitmap=8, allocation=26, start=27, width=32),
            descriptor(1, bitmap=25, allocation=26, start=65, width=32),
            descriptor(1, bitmap=25, allocation=26, start=171, width=32),
            descriptor(2, bitmap=25, allocation=26, start=27, width=32),
            descriptor(1, bitmap=25, allocation=26, start=27, width=32),
        ]
        extra = "".join(self.bind(f"row{i}", row) for i, row in enumerate(rows))
        self.volume([
            (f"finish (start, Some (facts, 15, 2080, 32, row{i}))", "InvalidGroups")
            for i in range(5)
        ] + [
            ("finish (start, Some (facts, 15, 2112, 32, row5))", "InvalidGroups"),
            ("finish (start, Some (facts, 15, 2080, 32, short))", "InvalidGroups"),
            ("finish (start, Some (old, 15, 2080, 32, row5))", "InvalidGroups"),
        ], extra + """
short is row5 select-index (0 .. 31)
old is (7, 2, 1048576, 2097152, 512, 512)
""")

    def test_future_prefix(self):
        one = descriptor(1, bitmap=25, allocation=26, start=128, width=32)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32)
        self.volume([
            ("ask next", "Some ((7, 3, 1048576, 2097152, 512, 512), (16, 2112, 32, 32))"),
            ("finish (next, second)", "InvalidGroups"),
        ], self.bind("one", one) + self.bind("two", two) + """
next is finish (start, Some (facts, 15, 2080, 32, one))
second is Some (facts, 16, 2112, 32, two)
""", changes={92: 0x2C, 100: 0x46A})

    def test_ordinary(self):
        local = descriptor(1, bitmap=67, allocation=68, start=69, width=32)
        foreign = descriptor(1, bitmap=25, allocation=26, start=27, width=32)
        self.volume([
            ("ready? done", "true"),
            ("finish (start, Some (facts, 15, 2080, 32, other))", "InvalidGroups"),
        ], self.bind("own", local) + self.bind("other", foreign) + """
done is finish (start, Some (facts, 15, 2080, 32, own))
""", changes={0: 128, 4: 122, 96: 0x42})

    def grouped(self, cases, extra="", *, physical=154, absent=None, flags=4):
        # The table for group 1 crosses into group 2. Group 2 has no backup.
        # Its bitmap lives in group 0, at block 43.
        used = {*range(129, 139), 154, *range(186, 193)}
        if absent is not None:
            used.remove(absent)
        prefix = marked(used, first=129)
        one = descriptor(1, bitmap=25, allocation=26, start=123, width=32)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32,
                         block_crc=crc32c(prefix, SEED), flags=flags)
        source = self.bind("one", one) + self.bind("two", two) + self.bind("prefix", prefix)
        self.volume(cases, source + ONES + """
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
lookup is filesystems ext4 grouped-root-block
candidate is lookup (done, 0)
bitmap-read is filesystems ext4 block-bitmap-read
check-block is filesystems ext4 block-bitmap
bitmap is prefix concat (ones9 select-index (8 .. 1024))
verify is (candidate, 17, 1024)
allocation is check-block (verify, Some (facts, 17, 44032, 1024, bitmap))
fetch is filesystems ext4 directory-block-read
""" + extra, physical=physical)

    def test_delivery(self):
        block = sealed_leaf(entries())
        self.assertEqual(block[64:1008], bytes(944))
        data = self.bind("head-bytes", block[:64]) + self.bind("tail-bytes", block[1008:])
        self.grouped([
            ("lookup (next, 0)", "NoRootBlock"),
            ("lookup (done, 1)", "NoRootBlock"),
            ("bitmap-read (candidate, (17, 1024))", display(Some((REGION, (17, 44032, 1024, 1024))))),
            ("fetch (allocation, (18, 1024))", display(Some((REGION, (18, 157696, 1024, 1024))))),
            ("rows (result (read (key, Some (facts, 18, 157696, 1024, data))))", expected()),
            ("rows (result (read (key, Some (facts, 18, 44032, 1024, data))))", "None"),
        ], data + """
data is head-bytes concat (pad9 select-index (64 .. 1008)) concat tail-bytes
key is (allocation, 18, 1024)
read is filesystems ext4 directory-block
result is filesystems ext4 root-listing
rows is filesystems ext4 root-rows
""")

    def test_tickets(self):
        self.grouped([
            (f"bitmap-read (candidate, ({i}, 1024))", "None")
            for i in range(11, 17)
        ] + [
            (f"fetch (allocation, ({i}, 1024))", "None")
            for i in range(11, 18)
        ] + [
            ("bitmap-read (candidate, (17, 1023))", "None"),
            ("check-block (verify, Some (facts, 16, 44032, 1024, bitmap))", "UnavailableBlockMap"),
            ("check-block (verify, Some (facts, 17, 44032, 1024, altered))", "BadBlockChecksum"),
            ("check-block (verify, Some (facts, 17, 44032, 1024, short))", "InvalidBlockBitmap"),
            ("fetch (allocation, (18, 1024))", display(Some((REGION, (18, 157696, 1024, 1024))))),
        ], """
altered is zero concat (bitmap select-index (1 .. 1024))
short is (bitmap select-index (0 .. 1023)) append 254
""")

    def test_table_bit(self):
        self.grouped([("allocation", "InvalidBlockBitmap")], absent=138)

    def test_last_bit(self):
        self.grouped([("allocation", "InvalidBlockBitmap")], absent=186)

    def test_free(self):
        self.grouped([("allocation", "FreeRootBlock"),
                      ("fetch (allocation, (18, 1024))", "None")], absent=154)

    def test_uninitialized(self):
        self.grouped([("ready? done", "true"), ("candidate", "NoRootBlock")], flags=6)

    def test_foreign_table(self):
        self.grouped([("ready? done", "true"), ("candidate", "NoRootBlock")], physical=138)

    def test_middle(self):
        # The same table ends outside this group's bitmap. Require its first
        # six blocks, both backup blocks, and the data bit relative to 65.
        prefix = marked({65, 66, 100, *range(123, 129)}, first=65)
        one = descriptor(1, bitmap=25, allocation=26, start=123, width=32,
                         block_crc=crc32c(prefix, SEED))
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32)
        source = self.bind("one", one) + self.bind("two", two) + self.bind("prefix", prefix)
        self.volume([
            ("ask-bits (candidate, (17, 1024))", display(Some((REGION, (17, 25600, 1024, 1024))))),
            ("fetch (allocation, (18, 1024))", display(Some((REGION, (18, 102400, 1024, 1024))))),
        ], source + ONES + """
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
candidate is filesystems ext4 grouped-root-block (done, 0)
ask-bits is filesystems ext4 block-bitmap-read
check-block is filesystems ext4 block-bitmap
bitmap is prefix concat (ones9 select-index (8 .. 1024))
allocation is check-block ((candidate, 17, 1024), Some (facts, 17, 25600, 1024, bitmap))
fetch is filesystems ext4 directory-block-read
""", physical=100)

    def test_run_tail(self):
        # Block 64 is clear. The next block belongs to the group 1 backup.
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32)
        self.volume([
            ("ready? done", "true"),
            ("filesystems ext4 grouped-root-block (done, 0)", "NoRootBlock"),
        ], self.bind("one", one) + """
done is finish (start, Some (facts, 15, 2080, 32, one))
""", changes={0: 128, 4: 122}, physical=64, count=2)


if __name__ == "__main__":
    unittest.main()
