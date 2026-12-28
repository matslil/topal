"""TK-EXT4-GROUPS-001. Invented block groups on a read-only volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import ONES, SMALL, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison, change, entries, expected, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_indexed_file import external
from test_ext4_inode import GENERATION, descriptor, inode, inode_seed
from test_ext4_integrity import sealed
from test_ext4_iteration import HEAD, LINUX, TAIL, plan
from test_ext4_tree import TREE, index


GROUPS = SMALL | {0: 28 * 64, 4: 1793, 96: 0xC2, 206: 3}
BOUNDS = """
bounds is filesystems ext4 group-interval
primary is decode (current, Some (facts, 11, 1024, 1024, header))
"""


class GroupVolume(HeaderComparison):
    show_stages = True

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

    def search(self, cases, extra, *, name=b"shell", occupied=True,
               middle=(), last_crc=0, last_flags=4, kind=1, compatible=0x3C):
        # The default enables the directory index. The plain one-block
        # directory can still answer exact searches in that configuration.
        prefix = marked({65, 66, 100, *middle}, first=65)
        bits = marked({13, 64} if occupied else {12, 14, 64})
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32,
                         block_crc=crc32c(prefix, SEED))
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32,
                         bitmap_crc=crc32c(bits, SEED), block_crc=last_crc, flags=last_flags)
        data = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(11, b"bin", 2) + record(141, b"shell", kind, 976))
        source = (self.bind("one", one) + self.bind("two", two)
                  + self.bind("prefix", prefix) + self.bind("target-map", bits)
                  + DirectoryComparison.bind_block(self, "page", data)
                  + self.bind("name", name) + self.bind("invalid", b"/"))
        self.volume(cases, source + ONES + """
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
search is filesystems ext4 grouped-root-search
failed? is filesystems ext4 root-walk-failed?
walk is search (done, name)
bitmap is prefix concat (ones9 select-index (8 .. 1024))
""" + extra, physical=100, changes={92: compatible})


class Ext4Groups(GroupVolume):
    with_tree = False

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        if self.with_tree:
            modules = [*modules, TREE]
        super().compare_text(body, libraries, modules, answer, check_file=check_file)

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

    def test_local(self):
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        self.compare_headers([
            ("bounds (primary, 1)", "Some (65, 122, 67)"),
            ("filesystems ext4 inode-allocated? (observed, 2)", "Some true"),
            ("locate (entry, 0)", "NoRootBlock"),
        ], self.root(row), fields={"header": sealed(SMALL | {0: 128, 4: 122, 96: 0x242})})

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

    def test_block_placement(self):
        # TK-DEC-839. Group 1's table reaches block 138 in group 2.
        # The plan must still retain the reservations of all three groups.
        ranges = [(1, 3), (3, 4), (4, 5), (8, 24),
                  (65, 67), (25, 26), (26, 27), (123, 139),
                  (43, 44), (44, 45), (45, 61)]
        prefix = marked({*range(129, 139), 154, *range(186, 193)}, first=129)
        checks = (SEED, crc32c(prefix, SEED) & 0xFFFF, -1, inode_seed(2, GENERATION))
        fields = [display(REGION), display((11, 12, 13, 14)),
                  display((1024, 129, 186, 64, 3, 0x242, 192)),
                  "ScannedMetadata " + display(((43, 15, 17), ranges)),
                  display(checks), display((1024, 0x80000, 0, 154))]
        expected = "MappedRootBlock (" + ", ".join(fields) + ")"
        self.grouped([
            ("candidate", expected),
            ("allocation", f"AllocatedRootBlock ({expected}, 17)"),
            ("fetch (allocation, (16, 1024))", "None"),
            ("fetch (allocation, (17, 1024))", "None"),
            ("fetch (allocation, (18, 1024))", display(Some((REGION, (18, 157696, 1024, 1024))))),
        ])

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

    def walk(self, cases, *, tail=TAIL, count=2, extra="", inode_crc=0, search=None):
        # One contiguous extent ends its first block just before group 2.
        left = marked({65, 66, 128}, first=65)
        right = marked({129, *range(186, 193)}, first=129)
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32,
                         block_crc=crc32c(left, SEED))
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32,
                         block_crc=crc32c(right, SEED), bitmap_crc=inode_crc)
        source = (self.bind("one", one) + self.bind("two", two)
                  + self.bind("left", left) + self.bind("right", right)
                  + DirectoryComparison.bind_block(self, "first", HEAD)
                  + DirectoryComparison.bind_block(self, "second", tail)
                  + self.bind("name", b"shell"))
        if search is not None:
            source += self.bind("component", search)
        initial = "walk done" if search is None else "filesystems ext4 grouped-root-search (done, component)"
        self.volume(cases, source + ONES + f"""
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
walk is filesystems ext4 grouped-root-walk
query is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
visible is filesystems ext4 root-walk-rows
failed? is filesystems ext4 root-walk-failed?
lookup is filesystems ext4 lookup-root
initial is {initial}
padding is ones9 select-index (8 .. 1024)
first-map is receive ((initial, 17, 1024), Some (facts, 17, 25600, 1024, left concat padding))
first-block is receive ((first-map, 18, 1024), Some (facts, 18, 131072, 1024, first))
last-map is receive ((first-block, 19, 1024), Some (facts, 19, 44032, 1024, right concat padding))
last-block is receive ((last-map, 20, 1024), Some (facts, 20, 132096, 1024, second))
""" + extra, physical=128, count=count)

    def test_walk(self):
        self.walk([
            ("failed? (walk next)", "true"),
            ("query (initial, (17, 1024))", plan(17, 25)),
            ("query (first-map, (18, 1024))", plan(18, 128)),
            ("visible first-block", "None"),
            ("query (first-block, (15, 1024))", "None"),
            ("query (first-block, (17, 1024))", "None"),
            ("query (first-block, (18, 1024))", "None"),
            ("query (first-block, (19, 1024))", plan(19, 43)),
            ("query (last-map, (16, 1024))", "None"),
            ("query (last-map, (20, 1024))", plan(20, 129)),
            ("visible last-map", "None"),
            ("visible last-block", display(Some(LINUX))),
            ("query (last-block, (21, 1024))", "None"),
            ("filesystems ext4 member-found? (lookup (last-block, name))", "None"),
            ("filesystems ext4 member-read (lookup (last-block, name), (21, 256))", "None"),
            ("filesystems ext4 member-map-read (lookup (last-block, name), (21, 8))",
             display(Some((REGION, (21, 4096, 8, 8))))),
        ])

    def test_late(self):
        self.walk([
            ("query (last-map, (20, 1024))", plan(20, 129)),
            ("failed? last-block", "true"),
            ("visible last-block", "None"),
        ], tail=change(TAIL, -13))

    def test_hash(self):
        # A plain single leaf with the directory index feature may use hash cookies.
        self.walk([("ready? done", "true"), ("failed? initial", "true")], count=1)

    def inode_scan(self, cases, *, flags=4, changes=None):
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32, flags=flags)
        self.volume(cases, self.bind("one", one) + self.bind("two", two) + """
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
probe is filesystems ext4 scanned-inode-map-read
""", changes=changes)

    def test_inode_groups(self):
        # The three inode maps lie in group zero. The inode number chooses
        # which one to read, including the final slot in each group.
        self.inode_scan([
            (f"probe (done, ({number}, 17, 8))", display(Some((REGION, (17, offset, 8, 8)))))
            for number, offset in ((11, 4096), (64, 4096), (65, 26624), (128, 26624),
                                   (129, 45056), (192, 45056))
        ] + [
            ("probe (next, (65, 17, 8))", "None"),
            ("probe (done, (129, 17, 7))", "None"),
        ] + [
            (f"probe (done, (129, {ticket}, 8))", "None") for ticket in (0, *range(11, 17))
        ])

    def test_inode_refusals(self):
        self.inode_scan([
            (f"probe (done, ({number}, 17, 8))", "None")
            for number in (-1, 0, 2, 10, 65, 129, 192, 193)
        ] + [
            ("ready? done", "true"),
            ("probe (done, (66, 17, 8))", display(Some((REGION, (17, 26624, 8, 8))))),
        ], flags=5, changes={224: 65})

    def member(self, cases, extra="", *, occupied=True, number=141, slot=None):
        # The hint says directory. Only the inode can establish the actual mode.
        tail = sealed_leaf(record(0, b"", 0, 12) + record(number, b"shell", 2)
                           + record(65, b"alt", 0) + record(0, b"", 0, 972))
        bits = marked({13, 64} if occupied else {12, 14, 64})
        if slot is None:
            slot = inode(number, mode=0o100755, size=5, mapping=leaf((0, 1, 150)))
        source = (self.bind("target-map", bits) + self.bind("object", slot)
                  + self.bind("other", b"alt") + self.bind("absent", b"lost")
                  + self.bind("invalid", b"/"))
        self.walk(cases, tail=tail, inode_crc=crc32c(bits, SEED), extra=source + """
check-name is filesystems ext4 member-found?
map-query is filesystems ext4 member-map-read
allocate is filesystems ext4 member-map-return
request is filesystems ext4 member-read
accept is filesystems ext4 member-target
info is filesystems ext4 target-info
hit is lookup (last-block, name)
key is (hit, 21, 8)
receipt is Some (facts, 21, 45056, 8, target-map)
selected is allocate (key, receipt)
slot-key is (selected, 22, 256)
target is accept (slot-key, Some (facts, 22, 49152, 256, object))
""" + extra)

    def test_member(self):
        meta = (8, 0o100755, 2, 5, 0x80000, GENERATION)
        self.member([
            ("check-name (lookup (first-block, name))", "None"),
            ("check-name (lookup (last-block, absent))", "Some false"),
            ("check-name (lookup (last-block, invalid))", "None"),
            ("map-query (lookup (last-block, other), (21, 8))",
             display(Some((REGION, (21, 26624, 8, 8))))),
            ("check-name hit", "None"),
            ("request (hit, (22, 256))", "None"),
            ("map-query (hit, (21, 8))", display(Some((REGION, (21, 45056, 8, 8))))),
            ("check-name selected", "Some true"),
            ("map-query (selected, (22, 8))", "None"),
            ("request (selected, (22, 256))", display(Some((REGION, (22, 49152, 256, 256))))),
            ("info target", display(Some((b"shell", 141, 4, meta)))),
        ])

    def test_member_tickets(self):
        self.member([
            (f"map-query (hit, ({ticket}, 8))", "None")
            for ticket in range(11, 21)
        ] + [
            (f"request (selected, ({ticket}, 256))", "None")
            for ticket in range(11, 22)
        ] + [
            ("map-query (hit, (21, 7))", "None"),
            ("check-name (allocate ((hit, 17, 8), Some (facts, 17, 45056, 8, target-map)))", "None"),
            ("request (selected, (22, 255))", "None"),
            ("request (selected, (22, 256))", display(Some((REGION, (22, 49152, 256, 256))))),
        ])

    def test_member_replies(self):
        self.member([
            ("check-name (allocate (key, Some (facts, 21, 26624, 8, target-map)))", "None"),
            ("check-name (allocate (key, Some (facts, 21, 45056, 8, changed)))", "None"),
            ("check-name (allocate (key, Some (old, 21, 45056, 8, target-map)))", "None"),
            ("check-name (allocate (key, Some (facts, 20, 45056, 8, target-map)))", "None"),
            ("info (accept (slot-key, Some (facts, 22, 49152, 256, wrong)))", "None"),
            ("info (accept (slot-key, Some (facts, 22, 49151, 256, object)))", "None"),
            ("info (accept (slot-key, Some (old, 22, 49152, 256, object)))", "None"),
            ("info (accept ((selected, 19, 256), Some (facts, 19, 49152, 256, object)))", "None"),
            ("check-name selected", "Some true"),
        ], self.bind("wrong", inode(140, mode=0o100755, size=5)) + """
changed is (target-map select-index (0 .. 7)) append 0
old is (7, 2, 1048576, 2097152, 512, 512)
""")

    def test_member_free(self):
        self.member([
            ("map-query (hit, (21, 8))", display(Some((REGION, (21, 45056, 8, 8))))),
            ("check-name selected", "None"),
            ("request (selected, (22, 256))", "None"),
            ("info target", "None"),
        ], occupied=False)

    def test_search(self):
        self.search([
            ("failed? (search (next, name))", "true"),
            ("failed? (search (done, invalid))", "true"),
            ("failed? (filesystems ext4 grouped-root-walk done)", "true"),
            ("query (walk, (17, 1024))", plan(17, 25)),
            ("query (mapped, (18, 1024))", plan(18, 100)),
            ("map-query (result mapped, (19, 8))", "None"),
            ("visible complete", "None"),
            ("map-query (lookup (complete, name), (19, 8))", "None"),
            ("map-query (hit, (18, 8))", "None"),
            ("map-query (hit, (19, 8))", display(Some((REGION, (19, 45056, 8, 8))))),
            ("found? hit", "None"),
            ("found? selected", "Some true"),
            ("slot (selected, (20, 256))", display(Some((REGION, (20, 49152, 256, 256))))),
        ], """
query is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
visible is filesystems ext4 root-walk-rows
lookup is filesystems ext4 lookup-root
result is filesystems ext4 search-result
found? is filesystems ext4 member-found?
map-query is filesystems ext4 member-map-read
allocate is filesystems ext4 member-map-return
slot is filesystems ext4 member-read
mapped is receive ((walk, 17, 1024), Some (facts, 17, 25600, 1024, bitmap))
complete is receive ((mapped, 18, 1024), Some (facts, 18, 102400, 1024, page))
hit is result complete
selected is allocate ((hit, 19, 8), Some (facts, 19, 45056, 8, target-map))
""")

    def test_scan_snapshot(self):
        # The same prefix has two possible final rows. Keep independent
        # walks alive and check each request after completing the other.
        bits = marked({13, 64})
        other = descriptor(2, bitmap=43, allocation=62, start=45, width=32,
                           bitmap_crc=crc32c(bits, SEED))
        self.search([
            ("failed? (search (next, name))", "true"),
            ("query (second-hit, (19, 8))", display(Some((REGION, (19, 63488, 8, 8))))),
            ("query (first-hit, (19, 8))", display(Some((REGION, (19, 45056, 8, 8))))),
            ("slot (accept ((first-hit, 19, 8), second-reply), (20, 256))", "None"),
            ("slot (accept ((second-hit, 19, 8), first-reply), (20, 256))", "None"),
            ("slot (accept ((first-hit, 19, 8), first-reply), (20, 256))",
             display(Some((REGION, (20, 49152, 256, 256))))),
            ("slot (accept ((second-hit, 19, 8), second-reply), (20, 256))",
             display(Some((REGION, (20, 49152, 256, 256))))),
        ], self.bind("alternate", other) + """
other is finish (next, Some (facts, 16, 2112, 32, alternate))
receive is filesystems ext4 root-walk-return
result is filesystems ext4 search-result
query is filesystems ext4 member-map-read
accept is filesystems ext4 member-map-return
slot is filesystems ext4 member-read
mask is Some (facts, 17, 25600, 1024, bitmap)
block is Some (facts, 18, 102400, 1024, page)
first-map is receive ((walk, 17, 1024), mask)
second-map is receive ((search (other, name), 17, 1024), mask)
first-hit is result (receive ((first-map, 18, 1024), block))
second-hit is result (receive ((second-map, 18, 1024), block))
first-reply is Some (facts, 19, 45056, 8, target-map)
second-reply is Some (facts, 19, 63488, 8, target-map)
""")

    def test_search_crossing(self):
        # The first block already has "bin". Its inode bitmap must
        # stay unavailable until the second group has been checked.
        self.walk([
            ("query (first-block, (19, 1024))", plan(19, 43)),
            ("probe (result first-block, (21, 8))", "None"),
            ("query (last-map, (20, 1024))", plan(20, 129)),
            ("visible last-block", "None"),
            ("probe (result last-block, (21, 8))", display(Some((REGION, (21, 4096, 8, 8))))),
        ], search=b"bin", extra="""
probe is filesystems ext4 member-map-read
result is filesystems ext4 search-result
""")

    def test_search_damaged(self):
        self.walk([
            ("query (last-map, (20, 1024))", plan(20, 129)),
            ("failed? last-block", "true"),
            ("filesystems ext4 member-found? result", "None"),
            ("filesystems ext4 member-map-read (result, (21, 8))", "None"),
        ], search=b"bin", tail=change(TAIL, -13), extra="""
result is filesystems ext4 search-result last-block
""")

    def test_search_missing(self):
        self.walk([
            ("found? (result first-block)", "None"),
            ("found? (result last-block)", "Some false"),
            ("visible last-block", "None"),
            ("filesystems ext4 member-map-read (result last-block, (21, 8))", "None"),
        ], search=b"Shell", extra="""
found? is filesystems ext4 member-found?
result is filesystems ext4 search-result
""")

    def component(self, cases, extra="", *, stop=21, route="", **options):
        data = inode(141, mode=0o100755, size=5, sectors=2, mapping=leaf((0, 1, 150)))
        source = self.bind("object", data) + route
        self.search(cases, source + f"""
load is filesystems ext4 component-load
query is filesystems ext4 component-request
accept is filesystems ext4 component-return
phase is filesystems ext4 component-phase
cancel is filesystems ext4 cancel-component
target is filesystems ext4 component-target
miss is filesystems ext4 component-miss
info is filesystems ext4 target-info
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
mask is (waiting is false, delivered is Some (facts, 17, 25600, 1024, bitmap))
block is (waiting is false, delivered is Some (facts, 18, 102400, 1024, page))
allocation is (waiting is false, delivered is Some (facts, 19, 45056, 8, target-map))
receipt is (waiting is false, delivered is Some (facts, 20, 49152, 256, object))
initial is load ({"delegated" if route else "walk"}, (17, {stop}, 1024))
mapped is accept (initial, mask)
searched is accept (mapped, block)
selected is accept (searched, allocation)
complete is accept (selected, receipt)
""" + extra, **options)

    def test_component(self):
        meta = (8, 0o100755, 2, 5, 0x80000, GENERATION)
        bitmap = display(Some((REGION, (19, 45056, 8, 1024))))
        self.component([
            ("query initial", plan(17, 25)),
            ("query mapped", plan(18, 100)),
            ("phase searched", "ReadingComponentMap"),
            ("query searched", bitmap),
            ("query (accept (searched, waiting))", bitmap),
            ("info (target searched)", "None"),
            ("phase selected", "ReadingComponentInode"),
            ("query selected", display(Some((REGION, (20, 49152, 256, 1024))))),
            ("info (target selected)", "None"),
            ("phase complete", "ComponentReady"),
            ("query complete", "None"),
            ("info (target complete)", display(Some((b"shell", 141, 8, meta)))),
            ("filesystems ext4 component-delegation complete", "None"),
            ("filesystems ext4 component-stat-request complete", "None"),
            ("failed? (miss complete)", "true"),
            ("phase (accept (complete, failure))", "ComponentReady"),
        ])

    def test_component_missing(self):
        # The two directory reads consume the entire half-open grant.
        self.component([
            ("phase searched", "ComponentMissing"),
            ("query searched", "None"),
            ("filesystems ext4 missed-open (miss searched)", "None"),
            ("filesystems ext4 member-found? (filesystems ext4 search-result (miss searched))",
             "Some false"),
            ("phase complete", "ComponentMissing"),
            ("info (target complete)", "None"),
        ], name=b"Shell", stop=19)

    def test_component_budget(self):
        # The same two tickets cannot finish a hit. With one extra
        # ticket the map is readable but the slot is still out of reach.
        self.component([
            ("phase short", "ComponentUnavailable"),
            ("failed? (miss short)", "true"),
            ("phase searched", "ReadingComponentMap"),
            ("phase selected", "ComponentUnavailable"),
            ("query selected", "None"),
            ("failed? (miss selected)", "true"),
            ("info (target complete)", "None"),
        ], """
short-start is load (walk, (17, 19, 1024))
short is accept (accept (short-start, mask), block)
""", stop=20)

    def test_component_reports(self):
        self.component([
            ("phase (accept (searched, failure))", "ComponentReadFailed"),
            ("phase (accept (searched, crossed))", "ComponentUnavailable"),
            ("phase (accept (searched, early))", "ComponentReadFailed"),
            ("phase (accept (searched, damaged))", "ComponentUnavailable"),
            ("phase (accept (cancel searched, allocation))", "ComponentCancelled"),
            ("query (cancel searched)", "None"),
            ("phase (accept (selected, allocation))", "ComponentUnavailable"),
            ("phase complete", "ComponentReady"),
        ], """
crossed is (waiting is false, delivered is Some (facts, 19, 26624, 8, target-map))
early is (waiting is true, delivered is allocation delivered)
changed is (target-map select-index (0 .. 7)) append 0
damaged is (waiting is false, delivered is Some (facts, 19, 45056, 8, changed))
""")

    def test_component_free(self):
        self.component([
            ("phase searched", "ReadingComponentMap"),
            ("phase selected", "ComponentUnavailable"),
            ("query selected", "None"),
            ("failed? (miss selected)", "true"),
            ("info (target complete)", "None"),
        ], occupied=False)

    def file(self, cases, extra="", *, mapping=None, size=5, position=1, count=10,
             blocks=(150,), flags=0x80000, sectors=8, **options):
        # The target is inode 141 (group 2, local index 12). The file
        # and root use different block bitmaps, both stored in group 0.
        if mapping is None:
            mapping = leaf((0, 1, 150))
        data = inode(141, mode=0o100755, size=size, flags=flags, mapping=mapping, sectors=sectors)
        last = marked({*blocks, *range(186, 193)}, first=129)
        source = self.bind("object", data) + self.bind("last-prefix", last)
        self.search(cases, source + f"""
advance is filesystems ext4 root-walk-return
first is advance ((walk, 17, 1024), Some (facts, 17, 25600, 1024, bitmap))
complete is advance ((first, 18, 1024), Some (facts, 18, 102400, 1024, page))
hit is filesystems ext4 search-result complete
allocate is filesystems ext4 member-map-return
selected is allocate ((hit, 19, 8), Some (facts, 19, 45056, 8, target-map))
inspect-target is filesystems ext4 member-target
member is inspect-target ((selected, 20, 256), Some (facts, 20, 49152, 256, object))
read-file is filesystems ext4 file-read
request is filesystems ext4 file-request
reply is filesystems ext4 file-return
result is filesystems ext4 file-bytes
unavailable? is filesystems ext4 file-failed?
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
reading is read-file (member, ({position}, {count}))
""" + extra, last_crc=crc32c(last, SEED), **options)

    def test_file(self):
        self.file([
            ("request (reading, (21, 1024))", plan(21, 43)),
            ("result reading", "None"),
            ("request (allocated, (22, 1024))", plan(22, 150)),
            ("result allocated", "None"),
            ("result received", display(Some((1, b"bcde")))),
            ("result (filesystems ext4 file-next received)", display(Some((5, b"")))),
            ("result (read-file (member, (3, 0)))", display(Some((3, b"")))),
        ], self.bind("head-bytes", b"abcdeAFTER") + """
payload is head-bytes concat (pad9 select-index (10 .. 1024))
allocated is reply ((reading, 21, 1024), Some (facts, 21, 44032, 1024, last-bitmap))
received is reply ((allocated, 22, 1024), Some (facts, 22, 153600, 1024, payload))
""")

    def test_file_replies(self):
        self.file([
            *[(f"request (reading, ({ticket}, 1024))", "None") for ticket in range(11, 21)],
            ("request (reading, (21, 1023))", "None"),
            ("request (reading, (21, 1024))", plan(21, 43)),
            ("unavailable? (reply (key, Some (facts, 21, 44032, 1024, bitmap)))", "true"),
            ("unavailable? (reply (key, Some (facts, 21, 25600, 1024, last-bitmap)))", "true"),
            ("request (allocated, (21, 1024))", "None"),
            ("request (allocated, (22, 1024))", plan(22, 150)),
            ("unavailable? (reply (slot, Some (old, 22, 153600, 1024, pad9)))", "true"),
            ("unavailable? (reply (slot, Some (facts, 22, 152576, 1024, pad9)))", "true"),
            ("unavailable? (reply (slot, Some (facts, 22, 153600, 1024, prefix)))", "true"),
        ], """
old is (7, 2, 1048576, 2097152, 512, 512)
key is (reading, 21, 1024)
allocated is reply (key, Some (facts, 21, 44032, 1024, last-bitmap))
slot is (allocated, 22, 1024)
""")

    def test_file_free(self):
        self.file([
            ("request (reading, (21, 1024))", plan(21, 43)),
            ("unavailable? allocated", "true"),
            ("request (allocated, (22, 1024))", "None"),
            ("result allocated", "None"),
        ], """
allocated is reply ((reading, 21, 1024), Some (facts, 21, 44032, 1024, last-bitmap))
""", blocks=(149, 151))

    def test_file_exclusions(self):
        # The requested first run is good. A second initialized run
        # aliases group 1's backup, group 2's inode table or the root.
        source = ""
        cases = [("request (reading, (21, 1024))", plan(21, 43))]
        for label, block in (("backup", 65), ("table", 45), ("parent", 100)):
            item = inode(141, mode=0o100755, size=2048, mapping=leaf((0, 1, 150), (1, 1, block)))
            source += self.bind(label, item)
            source += (f"{label}-target is inspect-target ((selected, 20, 256), "
                       f"Some (facts, 20, 49152, 256, {label}))\n")
            meta = (8, 0o100755, 2, 2048, 0x80000, GENERATION)
            cases.extend([
                (f"filesystems ext4 target-info {label}-target", display(Some((b"shell", 141, 8, meta)))),
                (f"unavailable? (read-file ({label}-target, (1, 1)))", "true"),
            ])
        self.file(cases, source, size=2048, count=1, mapping=leaf((0, 1, 150), (1, 1, 151)))

    def test_file_uninitialized(self):
        # The inode bitmap is valid, but the data group has BLOCK_UNINIT.
        meta = (8, 0o100755, 2, 5, 0x80000, GENERATION)
        self.file([
            ("filesystems ext4 target-info member", display(Some((b"shell", 141, 8, meta)))),
            ("unavailable? reading", "true"),
            ("request (reading, (21, 1024))", "None"),
            ("result reading", "None"),
        ], last_flags=6)

    def test_file_crossing(self):
        # Even a single extent can span physical allocation groups.
        # The file starts in the last block of group 1 and ends in 2.
        self.file([
            ("request (reading, (21, 1024))", plan(21, 25)),
            ("request (left, (22, 1024))", plan(22, 128)),
            ("result head-piece", display(Some((1021, b"XYZ")))),
            ("request (later, (21, 1024))", "None"),
            ("request (later, (22, 1024))", "None"),
            ("request (later, (23, 1024))", plan(23, 43)),
            ("request (right, (24, 1024))", plan(24, 129)),
            ("result tail-piece", display(Some((1024, b"abc")))),
            ("result (filesystems ext4 file-next tail-piece)", display(Some((1027, b"")))),
        ], self.bind("left-tail", b"XYZ") + self.bind("right-head", b"abcEXTRA") + """
left-data is (pad9 select-index (0 .. 1021)) concat left-tail
right-data is right-head concat (pad9 select-index (8 .. 1024))
left is reply ((reading, 21, 1024), Some (facts, 21, 25600, 1024, bitmap))
head-piece is reply ((left, 22, 1024), Some (facts, 22, 131072, 1024, left-data))
later is filesystems ext4 file-next head-piece
right is reply ((later, 23, 1024), Some (facts, 23, 44032, 1024, last-bitmap))
tail-piece is reply ((right, 24, 1024), Some (facts, 24, 132096, 1024, right-data))
""", mapping=leaf((0, 2, 128)), size=1027, position=1021, count=10,
                  middle=(128,), blocks=(129,))

    def test_file_sparse(self):
        # A hole and an unwritten run share neither file data nor a
        # storage ticket. Stop the second piece at the actual EOF.
        self.file([
            ("request (reading, (21, 1024))", "None"),
            ("result reading", display(Some((1022, bytes(2))))),
            ("request (second, (21, 1024))", "None"),
            ("result second", display(Some((1024, bytes(3))))),
            ("result (filesystems ext4 file-next second)", display(Some((1027, b"")))),
        ], """
second is filesystems ext4 file-next reading
""", mapping=leaf((1, 0x8001, 150)), size=1027, position=1022)

    def opened(self, cases, extra="", *, size=5, **options):
        view = (*REGION[:4], 141, GENERATION, size, 0o755, 2)
        self.file(cases, f"""
verified is {display(view)}
intent is (7, Some name, 1, false, false, true, 0)
choose is filesystems ext4 member-open
picked is choose (member, (Some intent, Some (intent, verified)))
backing is filesystems ext4 open-backing
intervals is filesystems ext4 open-data-ranges
""" + extra, size=size, **options)

    def test_file_ranges(self):
        # The second physical block precedes the first. The next two
        # logical blocks are unwritten and absent. The final run is short.
        view = (*REGION[:4], 141, GENERATION, 4099, 0o755, 2)
        ranges = [(0, 1024), (1024, 2048), (4096, 4099)]
        stale = (*view[:5], GENERATION + 1, *view[6:])
        self.opened([
            ("backing picked", display(Some((1, view, view)))),
            ("intervals (picked, true)", display(Some((1, view, ranges)))),
            ("intervals (picked, false)", "None"),
            ("intervals (second-open, true)", display(Some((2, view, ranges)))),
            ("intervals (crossed, true)", "None"),
            ("intervals (old, true)", "None"),
            ("request (reading, (21, 1024))", plan(21, 43)),
        ], f"""
another is (7, Some name, 2, false, false, true, 0)
second-open is choose (member, (Some another, Some (another, verified)))
crossed is choose (member, (Some another, Some (intent, verified)))
old is choose (member, (Some intent, Some (intent, {display(stale)})))
""", size=4099, mapping=leaf((0, 1, 150), (1, 1, 127), (2, 0x8001, 145), (4, 2, 151)),
                    middle=(127,), blocks=(145, 150, 151, 152), sectors=10)

    def test_file_range_overlap(self):
        view = (*REGION[:4], 141, GENERATION, 2048, 0o755, 2)
        self.opened([
            ("backing picked", display(Some((1, view, view)))),
            ("intervals (picked, true)", "None"),
            ("unavailable? reading", "true"),
        ], size=2048, sectors=4, mapping=leaf((0, 1, 150), (1, 1, 44)))

    def test_file_range_empty(self):
        view = (*REGION[:4], 141, GENERATION, 2048, 0o755, 2)
        self.opened([
            ("intervals (picked, true)", display(Some((1, view, [])))),
            ("result reading", display(Some((1, bytes(10))))),
            ("request (reading, (21, 1024))", "None"),
        ], size=2048, sectors=2, mapping=leaf((1, 0x8001, 150)))

    def scheduled_file(self, cases, extra="", *, stop=25, **options):
        self.opened(cases, self.bind("data-head", b"abcdeTAIL") + f"""
start-read is filesystems ext4 open-file-load
query is filesystems ext4 file-load-request
resume is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
phase is filesystems ext4 file-load-phase
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
next-load is filesystems ext4 file-collection-next
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
grant is (21, {stop}, 1024)
first-call is Some (1, verified, 0, 2)
another-call is Some (1, verified, 2, 3)
initial is start-read ((picked, first-call), grant)
payload is data-head concat (pad9 select-index (9 .. 1024))
allocated is resume (initial, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
offered is resume (allocated, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
accepted is take (offered, (Some (1, 0, 2), piece offered, no-window))
later is next-load (accepted, another-call)
""" + extra, **options)

    def test_file_again(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.scheduled_file([
            ("query initial", plan(21, 43)),
            ("query allocated", plan(22, 150)),
            ("piece offered", display(Some((view, 0, b"ab")))),
            ("phase (after accepted)", "FileLoadComplete"),
            ("query later", plan(23, 43)),
            ("query checked", plan(24, 150)),
            ("piece tail-piece", display(Some((view, 2, b"cde")))),
            ("phase (after collected)", "FileLoadComplete"),
            ("phase (next-load (collected, first-call))", "FileLoadUnavailable"),
        ], """
checked is resume (later, (waiting is false, delivered is Some (facts, 23, 44032, 1024, last-bitmap)))
tail-piece is resume (checked, (waiting is false, delivered is Some (facts, 24, 153600, 1024, payload)))
collected is take (tail-piece, (Some (1, 2, 3), piece tail-piece, no-window))
""")

    def test_file_again_identity(self):
        old = (*REGION[:4], 141, GENERATION + 1, 5, 0o755, 2)
        self.scheduled_file([
            ("phase (after wrong)", "FileLoadUnavailable"),
            ("phase (next-load (wrong, another-call))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, Some (2, verified, 2, 3)))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, Some (1, old, 2, 3)))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, Some (1, verified, 2, 4)))", "FileLoadUnavailable"),
            ("query later", plan(23, 43)),
            ("phase (resume (later, reused))", "FileLoadUnavailable"),
        ], f"""
old is {display(old)}
wrong is take (offered, (Some (2, 0, 2), piece offered, no-window))
reused is (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap))
""")

    def test_file_again_history(self):
        # The hole consumes no ticket. The initial storage grant can
        # therefore collide with the member slot on the next read.
        view = (*REGION[:4], 141, GENERATION, 1027, 0o755, 2)
        self.opened([
            ("piece prior", display(Some((view, 0, bytes(2))))),
            ("phase (after prior-step)", "FileLoadComplete"),
            ("phase (again (prior-step, stored))", "FileLoadUnavailable"),
            ("query (again (fresh-step, stored))", plan(21, 43)),
        ], """
open-read is filesystems ext4 open-file-load
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
again is filesystems ext4 file-collection-next
phase is filesystems ext4 file-load-phase
query is filesystems ext4 file-load-request
piece is filesystems ext4 file-load-piece
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
hole is Some (1, verified, 0, 2)
stored is Some (1, verified, 1024, 3)
prior is open-read ((picked, hole), (20, 23, 1024))
fresh is open-read ((picked, hole), (21, 23, 1024))
prior-step is take (prior, (Some (1, 0, 2), piece prior, no-window))
fresh-step is take (fresh, (Some (1, 0, 2), piece fresh, no-window))
""", mapping=leaf((1, 1, 150)), size=1027, sectors=2)

    def member_loader(self, cases, extra="", **options):
        self.with_tree = True
        tree = ("filesystems ext4-tree tree-request empty-tree", "None")
        self.opened([tree, *cases], """
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
pending is filesystems ext4 index-load-request
handoff is filesystems ext4 index-load-file
query is filesystems ext4 file-load-request
resume is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
phase is filesystems ext4 file-load-phase
""" + extra, **options)

    def mapped_file(self, cases, extra="", **options):
        self.member_loader(cases, """
map-open is filesystems ext4 open-member-map
ranges is filesystems ext4 mapped-data-ranges
read-map is filesystems ext4 mapped-file-load
ready is map-open (picked, (21, 23, 1024))
call is Some (1, verified, 1, 4)
initial is read-map (ready, call)
""" + extra, **options)

    def test_open_map(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.mapped_file([
            ("pending ready", "None"),
            ("piece (handoff ready)", "None"),
            ("ranges (ready, false)", "None"),
            ("ranges (ready, true)", display(Some((1, view, [(0, 5)])))),
            ("query initial", plan(21, 43)),
            ("query allocated", plan(22, 150)),
            ("piece offered", display(Some((view, 1, b"bcde")))),
        ], self.bind("data-head", b"abcdeTAIL") + """
payload is data-head concat (pad9 select-index (9 .. 1024))
allocated is resume (initial, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
offered is resume (allocated, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
""")

    def test_open_map_identity(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        stale = (*view[:5], GENERATION + 1, *view[6:])
        self.mapped_file([
            ("ranges (map-open (crossed, grant), true)", "None"),
            ("ranges (map-open (picked, (21, 20, 1024)), true)", "None"),
            ("ranges (prior, true)", display(Some((1, view, [(0, 5)])))),
            ("phase (read-map (prior, call))", "FileLoadUnavailable"),
            ("phase (read-map (ready, Some (2, verified, 1, 4)))", "FileLoadUnavailable"),
            ("phase (read-map (ready, Some (1, old, 1, 4)))", "FileLoadUnavailable"),
            ("phase (read-map (ready, Some (1, verified, 1, 5)))", "FileLoadUnavailable"),
            ("query initial", plan(21, 43)),
        ], f"""
another is (7, Some name, 2, false, false, true, 0)
crossed is choose (member, (Some another, Some (intent, verified)))
grant is (21, 23, 1024)
prior is map-open (picked, (20, 23, 1024))
old is {display(stale)}
""")

    def test_open_map_hole(self):
        view = (*REGION[:4], 141, GENERATION, 1027, 0o755, 2)
        self.mapped_file([
            ("ranges (no-space, true)", display(Some((1, view, [(1024, 1027)])))),
            ("piece (read-map (no-space, call))", display(Some((view, 1, bytes(4))))),
            ("phase (read-map (no-space, stored))", "FileLoadUnavailable"),
            ("query (read-map (ready, stored))", plan(21, 43)),
        ], """
no-space is map-open (picked, (21, 21, 0))
stored is Some (1, verified, 1024, 3)
""", size=1027, sectors=2, mapping=leaf((1, 1, 150)))

    def test_open_map_overlap(self):
        view = (*REGION[:4], 141, GENERATION, 2048, 0o755, 2)
        self.mapped_file([
            ("backing picked", display(Some((1, view, view)))),
            ("pending ready", "None"),
            ("ranges (ready, true)", "None"),
            ("phase initial", "FileLoadUnavailable"),
        ], size=2048, sectors=4, mapping=leaf((0, 1, 150), (1, 1, 44)))

    def test_open_map_index(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.mapped_file([
            ("backing picked", display(Some((1, view, view)))),
            ("pending ready", plan(21, 43)),
            ("ranges (ready, true)", "None"),
            ("phase initial", "FileLoadUnavailable"),
        ], sectors=4, mapping=index((0, 151)), blocks=(150, 151))

    def member_read(self, cases, extra="", **options):
        self.member_loader(cases, """
schedule is filesystems ext4 open-member-load
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
call is Some (1, verified, 0, 2)
grant is (21, 23, 1024)
scheduled is schedule ((picked, call), grant)
ready is handoff scheduled
""" + extra, **options)

    def test_member_read(self):
        # TK-DEC-695. The bitmap and data occupy the whole two-ticket
        # grant. The collection must retain the exact open and interval.
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.member_read([
            ("pending scheduled", "None"),
            ("query ready", plan(21, 43)),
            ("query allocated", plan(22, 150)),
            ("piece offered", display(Some((view, 0, b"ab")))),
            ("phase (after (take (offered, receipt)))", "FileLoadComplete"),
            ("phase (after (take (offered, crossed)))", "FileLoadUnavailable"),
            ("phase (after (take (offered, shifted)))", "FileLoadUnavailable"),
        ], self.bind("data-head", b"abcdeTAIL") + """
payload is data-head concat (pad9 select-index (9 .. 1024))
allocated is resume (ready, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
offered is resume (allocated, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
receipt is (Some (1, 0, 2), piece offered, no-window)
crossed is (Some (2, 0, 2), piece offered, no-window)
shifted is (Some (1, 1, 2), piece offered, no-window)
""")

    def test_member_read_grant(self):
        rows = [
            (1, GENERATION, 0, 19, 1024),
            (1, GENERATION, 0, 20, 1024),
            (1, GENERATION, 0, 21, 1023),
            (2, GENERATION, 0, 21, 1024),
            (1, GENERATION + 1, 0, 21, 1024),
            (1, GENERATION, 4, 21, 1024),
            (1, GENERATION, 0, 21, 1024),
        ]
        prefix = ", ".join(map(str, REGION[:4]))
        # Check the exact phase for every call. Include a working call
        # through the same fold and check its first block separately.
        self.member_read([
            ("denied", "FileLoadUnavailable"),
            ("refusals", display([True] * 6 + [False])),
            ("query ready", plan(21, 43)),
        ], f"""
missing-call : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
denied is phase (handoff (schedule ((picked, missing-call), grant)))
checked : List (Int, Int, Int, Int, Int) is {display(rows)}
answers : List Boolean is Empty
refusals is checked fold answers {{ seen, (id, generation, position, ticket, space) }} {{
  view is ({prefix}, 141, generation, 5, {0o755}, 2)
  window is Some (id, view, position, 2)
  load is handoff (schedule ((picked, window), (ticket, 23, space)))
  seen append ((phase load) = denied)
}}
""")

    def test_member_read_hole(self):
        view = (*REGION[:4], 141, GENERATION, 1027, 0o755, 2)
        self.member_read([
            ("pending hole", "None"),
            ("piece offered", display(Some((view, 0, bytes(2))))),
            ("phase (after (take (offered, report)))", "FileLoadComplete"),
            ("phase (handoff refused)", "FileLoadUnavailable"),
            ("query (handoff stored)", plan(21, 43)),
        ], """
exhausted is (21, 21, 0)
hole is schedule ((picked, call), exhausted)
offered is handoff hole
report is (Some (1, 0, 2), piece offered, no-window)
other is Some (1, verified, 1024, 3)
refused is schedule ((picked, other), exhausted)
stored is schedule ((picked, other), grant)
""", mapping=leaf((1, 1, 150)), size=1027, sectors=2)

    def test_member_read_index(self):
        self.member_read([
            ("pending scheduled", plan(21, 43)),
            ("phase ready", "FileLoadUnavailable"),
            ("piece ready", "None"),
        ], sectors=4, mapping=index((0, 151)), blocks=(150, 151))

    def index_block(self, name, rows, *, owner=141, depth=0):
        # Keep every capacity slot in the checksum. Share the zero pad
        # only after checking the exact byte range being substituted.
        raw = external(rows, owner=owner, depth=depth)
        end = 12 * (1 + len(rows))
        self.assertEqual(raw[end:1020], bytes(1020 - end))
        return (self.bind(name + "-head", raw[:end]) + self.bind(name + "-crc", raw[1020:])
                + f"{name} is {name}-head concat (pad9 select-index ({end} .. 1020)) concat {name}-crc\n")

    def index_member(self, cases, extra="", *, blocks=(151,), middle=(127,), sectors=4, **options):
        # TK-DEC-696. The node is in group 2. Its data is in group 1.
        # Both allocation bitmaps are stored in group 0.
        self.member_loader(cases, """
schedule is filesystems ext4 open-member-load
advance-node is filesystems ext4 index-load-return
call is Some (1, verified, 1, 4)
grant is (21, 25, 1024)
scheduled is schedule ((picked, call), grant)
mask is (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap))
mapped is advance-node (scheduled, mask)
""" + extra, sectors=sectors, mapping=index((0, 151)), blocks=blocks, middle=middle, **options)

    def test_index_member(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.index_member([
            ("pending scheduled", plan(21, 43)),
            ("pending mapped", plan(22, 151)),
            ("query (handoff mapped)", "None"),
            ("pending finished", "None"),
            ("query ready", plan(23, 25)),
            ("query allocated", plan(24, 127)),
            ("piece offered", display(Some((view, 1, b"bcde")))),
            ("phase (after (take (offered, receipt)))", "FileLoadComplete"),
            ("phase (after (take (offered, crossed)))", "FileLoadUnavailable"),
        ], self.index_block("child", [(0, 1, 127)]) + self.bind("data-head", b"abcdeTAIL") + """
payload is data-head concat (pad9 select-index (9 .. 1024))
finished is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, child)))
ready is handoff finished
allocated is resume (ready, (waiting is false, delivered is Some (facts, 23, 25600, 1024, bitmap)))
offered is resume (allocated, (waiting is false, delivered is Some (facts, 24, 130048, 1024, payload)))
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
receipt is (Some (1, 1, 4), piece offered, no-window)
crossed is (Some (2, 1, 4), piece offered, no-window)
""")

    def test_index_map(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        self.mapped_file([
            ("pending ready", plan(21, 43)),
            ("pending mapped", plan(22, 151)),
            ("ranges (mapped, true)", "None"),
            ("ranges (finished, false)", "None"),
            ("ranges (finished, true)", display(Some((1, view, [(0, 5)])))),
            ("phase (read-map (finished, call))", "FileLoadUnavailable"),
            ("query (read-map (longer, call))", plan(23, 25)),
        ], self.index_block("child", [(0, 1, 127)]) + """
advance-node is filesystems ext4 index-load-return
mask is (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap))
node is (waiting is false, delivered is Some (facts, 22, 154624, 1024, child))
mapped is advance-node (ready, mask)
finished is advance-node (mapped, node)
more is map-open (picked, (21, 25, 1024))
longer is advance-node (advance-node (more, mask), node)
""", sectors=4, mapping=index((0, 151)), blocks=(151,), middle=(127,))

    def test_index_free(self):
        self.index_member([
            ("pending scheduled", plan(21, 43)),
            ("pending mapped", "None"),
            ("phase (handoff mapped)", "FileLoadUnavailable"),
        ], blocks=(150,))

    def test_index_reserved(self):
        # Block 44 holds the last group's inode bitmap in group 0.
        self.member_read([
            ("pending scheduled", "None"),
            ("phase ready", "FileLoadUnavailable"),
            ("piece ready", "None"),
        ], sectors=4, mapping=index((0, 44)), blocks=(150, 151))

    def test_index_nested(self):
        # The second child is in another group. Require a new bitmap
        # on the return to group 2 even though ticket 21 saw that map.
        # TK-DEC-830. The two groups share the file's geometry, but
        # the previous group's valid bitmap cannot authorize this data.
        self.member_loader([
            ("unavailable? reading", "true"),
            ("ask-node (opened, (20, 1024))", "None"),
            ("ask-node (opened, (21, 1024))", plan(21, 43)),
            ("ask-node (parent, (22, 1024))", plan(22, 151)),
            ("ask-node (next-node, (23, 1024))", plan(23, 25)),
            ("unavailable? (finish-file next-node)", "true"),
            ("ask-node (child, (24, 1024))", plan(24, 127)),
            ("request (cursor, (21, 1024))", "None"),
            ("request (cursor, (22, 1024))", "None"),
            ("request (cursor, (23, 1024))", "None"),
            ("request (cursor, (24, 1024))", "None"),
            ("request (cursor, (25, 1024))", plan(25, 43)),
            ("unavailable? wrong-bitmap", "true"),
            ("request (wrong-bitmap, (26, 1024))", "None"),
            ("request (allocated, (26, 1024))", plan(26, 150)),
            ("result received", display(Some((1, b"bcde")))),
        ], self.index_block("branch", [(0, 127)], depth=1)
           + self.index_block("tip", [(0, 1, 150)])
           + self.bind("data-head", b"abcdeTAIL") + """
payload is data-head concat (pad9 select-index (9 .. 1024))
opened is filesystems ext4 indexed-file (member, (1, 4))
ask-node is filesystems ext4 index-request
give is filesystems ext4 index-return
finish-file is filesystems ext4 indexed-read
parent is give ((opened, 21, 1024), Some (facts, 21, 44032, 1024, last-bitmap))
next-node is give ((parent, 22, 1024), Some (facts, 22, 154624, 1024, branch))
child is give ((next-node, 23, 1024), Some (facts, 23, 25600, 1024, bitmap))
finished is give ((child, 24, 1024), Some (facts, 24, 130048, 1024, tip))
cursor is finish-file finished
wrong-bitmap is reply ((cursor, 25, 1024), Some (facts, 25, 44032, 1024, bitmap))
allocated is reply ((cursor, 25, 1024), Some (facts, 25, 44032, 1024, last-bitmap))
received is reply ((allocated, 26, 1024), Some (facts, 26, 153600, 1024, payload))
""", mapping=index((0, 151), depth=2), sectors=6, blocks=(150, 151), middle=(127,))

    def test_index_replies(self):
        # Same data run as the control, but the wrong inode seed.
        self.index_member([
            ("pending mapped", plan(22, 151)),
            ("phase (handoff wrong-group)", "FileLoadUnavailable"),
            ("phase (handoff reused)", "FileLoadUnavailable"),
            ("phase (handoff stale)", "FileLoadUnavailable"),
            ("phase (handoff shifted)", "FileLoadUnavailable"),
            ("query (handoff accepted)", plan(23, 25)),
        ], self.index_block("prior", [(0, 1, 127)], owner=2)
           + self.index_block("current-node", [(0, 1, 127)]) + """
wrong-group is advance-node (scheduled, (waiting is false, delivered is Some (facts, 21, 25600, 1024, bitmap)))
reused is advance-node (mapped, (waiting is false, delivered is Some (facts, 21, 154624, 1024, current-node)))
stale is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, prior)))
shifted is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 153600, 1024, current-node)))
accepted is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, current-node)))
""")

    def test_index_exclusions(self):
        # A conflicting tail run outside the read must invalidate the
        # first piece too. Cover the bitmap, directory and child itself.
        self.index_member([
            ("pending mapped", plan(22, 151)),
            ("phase (handoff metadata)", "FileLoadUnavailable"),
            ("phase (handoff parent)", "FileLoadUnavailable"),
            ("phase (handoff self-reference)", "FileLoadUnavailable"),
            ("query (handoff accepted)", plan(23, 25)),
        ], self.index_block("reserved", [(0, 1, 127), (1, 1, 44)])
           + self.index_block("directory", [(0, 1, 127), (1, 1, 100)])
           + self.index_block("self-run", [(0, 1, 127), (1, 1, 151)])
           + self.index_block("valid", [(0, 1, 127), (1, 1, 150)]) + """
metadata is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, reserved)))
parent is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, directory)))
self-reference is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, self-run)))
accepted is advance-node (mapped, (waiting is false, delivered is Some (facts, 22, 154624, 1024, valid)))
""", size=2048, sectors=6, blocks=(150, 151))

    def delegated_open(self, cases, extra="", **options):
        # TK-DEC-698. Use the same search, bitmap and slot as a plain
        # component load, starting from an independent root decision.
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        route = f"""
start-open is filesystems ext4 grouped-root-open
root-view is filesystems ext4 grouped-root-view
retained is filesystems ext4 component-delegation
opening is filesystems ext4 component-open
backing is filesystems ext4 open-backing
root-id is {display(root)}
verified is {display(view)}
intent is (7, Some name, 1, false, false, true, 3)
permit is Some (intent, root-id)
delegated is start-open (done, (Some intent, permit))
"""
        self.component(cases, extra, route=route, **options)

    def test_grouped_open(self):
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        request = (7, Some(b"shell"), 1, False, False, True, 3)
        self.delegated_open([
            ("query initial", plan(17, 25)),
            ("retained searched", "None"),
            ("retained selected", "None"),
            ("retained complete", display(Some(request))),
            ("filesystems ext4 component-stat-request complete", "None"),
            ("backing picked", display(Some((1, view, view)))),
            ("backing (opening (complete, Some (other, verified)))", "None"),
            ("backing (opening (complete, permit))", "None"),
            ("ask-data (read-file ((picked, call), (20, 23, 1024)))", "None"),
            ("ask-data (read-file ((picked, call), (21, 23, 1024)))", plan(21, 43)),
        ], """
picked is opening (complete, Some (intent, verified))
other is (7, Some name, 2, false, false, true, 3)
read-file is filesystems ext4 open-file-load
ask-data is filesystems ext4 file-load-request
call is Some (1, verified, 0, 2)
""")

    def test_grouped_open_grant(self):
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        old = (*root[:5], GENERATION + 1, *root[6:])
        self.delegated_open([
            ("root-view done", display(Some(root))),
            ("root-view next", "None"),
            ("filesystems ext4 root-view entry", display(Some(root))),
            ("failed? (start-open (next, (Some intent, permit)))", "true"),
            ("failed? (start-open (done, (Some intent, stale)))", "true"),
            ("failed? (start-open (done, (Some intent, crossed)))", "true"),
            ("failed? (start-open (done, (Some intent, spelling)))", "true"),
            ("failed? (start-open (done, (Some intent, absent)))", "true"),
            ("failed? delegated", "false"),
        ], f"""
stale is Some (intent, {display(old)})
crossed is Some ((7, Some name, 1, false, false, false, 3), root-id)
spelling is Some ((7, Some (name append 47), 1, false, false, true, 3), root-id)
absent : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
""")

    def test_grouped_open_miss(self):
        intent = (7, Some(b"other"), 1, False, False, True, 3)
        self.delegated_open([
            ("phase complete", "ComponentMissing"),
            ("filesystems ext4 missed-open (miss complete)", display(Some(intent))),
            ("retained complete", "None"),
            ("early lookup-error", "None"),
            ("crossed lookup-error", "None"),
            ("confirmed lookup-error", "Some -2"),
        ], """
report is filesystems ext4 open-miss
early is report (miss mapped, (Some intent, Some 1, -2))
crossed is report (miss complete, (Some intent, Some 2, -2))
confirmed is report (miss complete, (Some intent, Some 1, -2))
""", name=b"other", stop=19)

    def test_grouped_open_free(self):
        self.delegated_open([
            ("phase searched", "ReadingComponentMap"),
            ("phase complete", "ComponentUnavailable"),
            ("retained complete", "None"),
            ("backing (opening (complete, Some (intent, verified)))", "None"),
            ("error lookup-error", "None"),
        ], """
error is filesystems ext4 open-miss (miss complete, (Some intent, Some 1, -2))
""", occupied=False)

    def delegated_stat(self, cases, extra="", *, follow=True, **options):
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        route = f"""
start-stat is filesystems ext4 grouped-root-stat
retained is filesystems ext4 component-stat-request
inspect-stat is filesystems ext4 component-stat
attributes is filesystems ext4 path-stat-fields
stat-error is filesystems ext4 path-stat-error
root-id is {display(root)}
verified is {display(view)}
intent is (7, name, {display(follow)}, 3)
permit is Some (intent, root-id)
delegated is start-stat (done, (Some intent, permit))
no-view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
"""
        self.component(cases, extra, route=route, **options)

    def test_grouped_stat(self):
        request = (7, b"shell", False, 3)
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        details = (request, 8, view, (0, 0, 1024, 2), (0,) * 6)
        self.delegated_stat([
            ("query initial", plan(17, 25)),
            ("retained searched", "None"),
            ("retained selected", "None"),
            ("retained complete", display(Some(request))),
            ("filesystems ext4 component-delegation complete", "None"),
            ("attributes result", display(Some(details))),
            ("stat-error (result, (-2, -20))", "None"),
            ("inspect-stat ((complete, Some other), (Some verified, true))", "UnavailablePathStat"),
            ("inspect-stat ((complete, Some intent), (Some root-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((complete, Some intent), (Some verified, false))", "UnavailablePathStat"),
            ("filesystems ext4 component-program-file (complete, (Some (intent, 41, verified), true))",
             "NoProgramFile"),
        ], """
result is inspect-stat ((complete, Some intent), (Some verified, true))
other is (7, name, true, 3)
""", follow=False)

    def test_grouped_stat_grant(self):
        self.delegated_stat([
            ("failed? (start-stat (next, (Some intent, permit)))", "true"),
            ("failed? (start-stat (done, (Some intent, Some (intent, verified))))", "true"),
            ("failed? (start-stat (done, (Some intent, Some (other, root-id))))", "true"),
            ("failed? (start-stat (done, (Some intent, Some (changed, root-id))))", "true"),
            ("failed? (start-stat (done, (Some intent, absent)))", "true"),
            ("failed? delegated", "false"),
        ], """
other is (8, name, true, 3)
changed is (7, name, true, 2)
absent : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
""")

    def test_grouped_stat_miss(self):
        self.delegated_stat([
            ("retained mapped", "None"),
            ("phase complete", "ComponentMissing"),
            ("retained complete", display(Some((7, b"other", True, 3)))),
            ("stat-error (result, (-2, -20))", "Some -2"),
            ("attributes result", "None"),
            ("stat-error (wrong, (-2, -20))", "None"),
        ], """
result is inspect-stat ((complete, Some intent), (no-view, true))
wrong is inspect-stat ((complete, Some intent), (Some verified, true))
""", name=b"other", stop=19)

    def test_grouped_stat_free(self):
        self.delegated_stat([
            ("phase complete", "ComponentUnavailable"),
            ("retained complete", "None"),
            ("stat-error (result, (-2, -20))", "None"),
            ("attributes result", "None"),
        ], """
result is inspect-stat ((complete, Some intent), (no-view, true))
""", occupied=False)

    def test_grouped_program_file(self):
        # A regular-file metadata answer can support a private read
        # only with a fresh decision for the same query and description.
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        last = marked({150, *range(186, 193)}, first=129)
        self.delegated_stat([
            ("retain (complete, (private-grant, false))", "NoProgramFile"),
            ("retain (complete, (Some (other, 41, verified), true))", "NoProgramFile"),
            ("retain (complete, (Some (intent, 41, root-id), true))", "NoProgramFile"),
            ("ask-data (read-file ((held, window), (20, 23, 1024)))", "None"),
            ("ask-data (read-file ((held, crossed), tickets))", "None"),
            ("ask-data planned", plan(21, 43)),
            ("ask-data allocated", plan(22, 150)),
            ("piece ready", display(Some((view, 0, b"abcde")))),
            ("phase-of (after accepted)", "FileLoadComplete"),
            ("phase-of (after rejected)", "FileLoadUnavailable"),
        ], self.bind("last-prefix", last) + self.bind("data-head", b"abcdeTAIL") + """
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
payload is data-head concat (pad9 select-index (9 .. 1024))
retain is filesystems ext4 component-program-file
read-file is filesystems ext4 program-file-load
ask-data is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
take is filesystems ext4 file-load-collect
phase-of is filesystems ext4 file-load-phase
after is filesystems ext4 file-collected-load
other is (7, name, true, 2)
private-grant is Some (intent, 41, verified)
held is retain (complete, (private-grant, true))
tickets is (21, 23, 1024)
window is Some (41, verified, 0, 5)
crossed is Some (42, verified, 0, 5)
planned is read-file ((held, window), tickets)
allocated is deliver (planned, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
ready is deliver (allocated, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
accepted is take (ready, (Some (41, 0, 5), piece ready, no-more))
rejected is take (ready, (Some (42, 0, 5), piece ready, no-more))
""", last_crc=crc32c(last, SEED))

    def grouped_storage(self, cases, extra="", **options):
        # TK-DEC-700. Reuse the checked search and grant a separate
        # private description. Keep the provider's pinned view intact.
        self.delegated_stat(cases, """
retain is filesystems ext4 component-program-file
store is filesystems ext4 program-storage
absent? is filesystems ext4 program-storage-absent?
held is retain (complete, (Some (intent, 41, verified), true))
storage is store (held, (101, 21, 23, 1024))
""" + extra, **options)

    def test_grouped_storage(self):
        # Four initial reads, two descriptors, directory bitmap and
        # data, selected inode bitmap and slot. The stop is exclusive.
        self.grouped_storage([
            ("absent? storage", "false"),
            ("absent? (store (held, (101, 10, 11, 1024)))", "false"),
            ("absent? (store (held, (101, 20, 20, 1024)))", "false"),
            ("absent? (store (held, (101, 10, 12, 1024)))", "true"),
            ("absent? (store (held, (101, 10, 21, 1024)))", "true"),
            ("absent? (store (held, (0, 21, 23, 1024)))", "true"),
            ("absent? (store (unconfirmed, (101, 21, 23, 1024)))", "true"),
            *((f"absent? (store (held, (101, {ticket}, {ticket + 1}, 1024)))", "true")
              for ticket in range(11, 21)),
        ], """
unconfirmed is retain (selected, (Some (intent, 41, verified), true))
""")

    def test_grouped_renewal(self):
        self.grouped_storage([
            ("versions (storage, current-files)", display([(101, 41, 5)])),
            ("versions (storage, stale)", "Empty"),
            ("demand ((idle storage, current-files), window)", "Some (101, 41, 21, 23, 2)"),
            ("demand ((idle renewed, current-files), window)", "Some (101, 41, 23, 25, 2)"),
            ("demand ((idle renewed, current-files), ((101, 42), (0, 5)))", "None"),
            ("absent? (renew ((storage, stale), change))", "true"),
            ("absent? (renew ((storage, current-files), (key, old, (15, 17))))", "true"),
            ("absent? (renew ((storage, current-files), (key, old, (20, 21))))", "true"),
            ("absent? (renew ((renewed, current-files), (key, fresh, old)))", "true"),
        ], """
versions is filesystems ext4 program-storage-versions
idle is filesystems ext4 program-storage-idle
demand is filesystems ext4 program-idle-demand
renew is filesystems ext4 program-storage-renew
no-pins : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
no-files : List (Int, Int, Int) is Empty
pins is no-pins append (101, 41, verified)
current-files is (pins, no-files append (101, 41, 5))
stale is (pins, no-files append (101, 41, 6))
key is (101, 41)
window is (key, (0, 5))
old is (21, 23)
fresh is (23, 25)
change is (key, old, fresh)
renewed is renew ((storage, current-files), change)
""")

    def test_grouped_storage_pair(self):
        # The second selection shares the root and descriptors but
        # uses 25..28. Neither grant may include a peer's observation.
        self.grouped_storage([
            ("absent? other", "false"),
            ("absent? early", "false"),
            ("absent? late", "false"),
            ("absent? (pair (storage, other))", "false"),
            ("absent? (pair (other, storage))", "false"),
            ("absent? (pair (storage, early))", "true"),
            ("absent? (pair (late, other))", "true"),
            ("absent? (pair (storage, overlap))", "true"),
            ("absent? (pair (storage, storage))", "true"),
        ], """
pair is filesystems ext4 program-storage-pair
second is load (delegated, (25, 29, 1024))
scanned is accept (second, (waiting is false, delivered is Some (facts, 25, 25600, 1024, bitmap)))
hit is accept (scanned, (waiting is false, delivered is Some (facts, 26, 102400, 1024, page)))
allocated is accept (hit, (waiting is false, delivered is Some (facts, 27, 45056, 8, target-map)))
got is accept (allocated, (waiting is false, delivered is Some (facts, 28, 49152, 256, object)))
peer is retain (got, (Some (intent, 42, verified), true))
other is store (peer, (101, 23, 25, 1024))
early is store (peer, (101, 20, 21, 1024))
late is store (held, (101, 28, 29, 1024))
overlap is store (peer, (101, 22, 24, 1024))
""")

    def test_grouped_storage_read(self):
        # The provider clips at EOF. The VFS must still confirm the
        # original count before any later read can use the retained map.
        view = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
        last = marked({150, *range(186, 193)}, first=129)
        self.grouped_storage([
            ("selected-block (active reading)", plan(21, 43)),
            ("selected-block (active allocated)", plan(22, 150)),
            ("offered", display(Some((view, 1, b"bcde")))),
            ("absent? resumed", "false"),
            ("absent? (finish-read (collected, clipped))", "true"),
            ("absent? (finish-read (collected, wrong))", "true"),
            ("selected-block (active again)", plan(23, 43)),
            ("selected-block (active later)", plan(24, 150)),
            ("piece (active returned)", display(Some((view, 0, b"ab")))),
            ("absent? (provide (again, allocation-report))", "true"),
        ], self.bind("last-prefix", last) + self.bind("data-head", b"abcdeTAIL") + """
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
payload is data-head concat (pad9 select-index (9 .. 1024))
start-read is filesystems ext4 program-storage-start
active is filesystems ext4 program-storage-load
provide is filesystems ext4 program-storage-return
take is filesystems ext4 program-storage-collect
finish-read is filesystems ext4 program-storage-finish
selected-block is filesystems ext4 file-load-request
piece is filesystems ext4 file-load-piece
no-bytes : Optional List Int is None
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
pending is (ticket is Some (6, 101, 41, 1, 12), bytes is no-bytes)
window is Some (41, verified, 1, 4)
reading is start-read (store (held, (101, 21, 25, 1024)), (pending, window))
allocation-report is (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap))
allocated is provide (reading, allocation-report)
first-read is provide (allocated, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
offered is piece (active first-read)
collected is take (first-read, (Some (41, 1, 4), offered, no-more))
answer is pending with (bytes is Some (payload select-index (1 .. 5)))
clipped is answer with (ticket is Some (6, 101, 41, 1, 4))
wrong is answer with (bytes is Some (payload select-index (0 .. 4)))
resumed is finish-read (collected, answer)
next-read is pending with (ticket is Some (2, 101, 41, 0, 2))
again is start-read (resumed, (next-read, Some (41, verified, 0, 2)))
later is provide (again, (waiting is false, delivered is Some (facts, 23, 44032, 1024, last-bitmap)))
returned is provide (later, (waiting is false, delivered is Some (facts, 24, 153600, 1024, payload)))
""", last_crc=crc32c(last, SEED))


if __name__ == "__main__":
    unittest.main()
