"""TK-EXT4-INODE-001. Invented records for one selected ext4 group."""

import unittest

from test_block_read import request
from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import PRIMARY_READ, REGION, HeaderComparison
from test_ext4_descriptor import CHECK, LOCATE, SEED, observation
from test_ext4_integrity import sealed


TABLE = "table is filesystems ext4 inode-table\n"
ROOT_TABLE = 8
INVALID = "InvalidTable"
UNSUPPORTED = "UnsupportedTable"
UNAVAILABLE = "UnavailableTable"


def descriptor(group=0, *, bitmap=2, allocation=3, start=ROOT_TABLE, flags=4,
               width=64, seed=SEED, bitmap_crc=0, block_crc=0):
    data = bytearray(width)
    for offset, block in ((0, bitmap), (4, allocation), (8, start)):
        data[offset:offset + 4] = (block % 2**32).to_bytes(4, "little")
        if width >= 64:
            data[offset + 32:offset + 36] = (block >> 32).to_bytes(4, "little")
    data[18:20] = flags.to_bytes(2, "little")
    data[24:26] = (block_crc & 0xFFFF).to_bytes(2, "little")
    data[26:28] = (bitmap_crc & 0xFFFF).to_bytes(2, "little")
    if width >= 64:
        data[56:58] = (block_crc >> 16).to_bytes(2, "little")
        data[58:60] = (bitmap_crc >> 16).to_bytes(2, "little")
    residue = crc32c(group.to_bytes(4, "little") + data, seed)
    data[30:32] = (residue & 0xFFFF).to_bytes(2, "little")
    return bytes(data)


def table_fields(start=ROOT_TABLE, *, group=0, size=4096, per_group=64,
                 width=256, incompatible=0xC2, readonly=0x46B, seed=SEED, region=REGION):
    return (region, (11, 12, group), (start * size, per_group, width),
            (size, incompatible, readonly, seed))


def ready(*args, **kwargs):
    return "ReadyTable " + display(table_fields(*args, **kwargs))


def slot_at(offset, width=256, space=256):
    return display(Some((REGION, (13, offset, width, space))))


READ = "inspect-inode is filesystems ext4 inode-record\n"
NO_INODE = "UnavailableInode"
MISMATCH = "BadInodeChecksum"
BAD_EXTRA = "InvalidInodeExtension"
GENERATION = 0x1234ABCD


def inode_seed(number, generation, seed=SEED):
    return crc32c(number.to_bytes(4, "little") + generation.to_bytes(4, "little"), seed)


def inode(number=2, *, width=256, extra=32, generation=GENERATION, seed=SEED,
          mode=0o40755, links=2, size=4096, sectors=8, flags=0x80000, mapping=None,
          uid=0, gid=0, times=None):
    raw = bytearray(width)
    for offset, length, value in (
        (0, 2, mode), (4, 4, size % 2**32), (26, 2, links),
        (28, 4, sectors % 2**32), (32, 4, flags), (100, 4, generation),
        (108, 4, size >> 32), (116, 2, sectors >> 32),
        (2, 2, uid & 0xFFFF), (120, 2, uid >> 16),
        (24, 2, gid & 0xFFFF), (122, 2, gid >> 16),
    ):
        raw[offset:offset + length] = value.to_bytes(length, "little")
    if times is not None:
        # Supply raw words, including ignored extension bytes, before sealing.
        for (base, extension), (seconds, packed) in zip(
                ((8, 140), (16, 136), (12, 132)), times, strict=True):
            raw[base:base + 4] = seconds.to_bytes(4, "little", signed=True)
            if width >= extension + 4:
                raw[extension:extension + 4] = packed.to_bytes(4, "little")
    if width > 128:
        raw[128:130] = extra.to_bytes(2, "little")
        if not extra:
            raw[130:132] = b"\x7f\x87"
    if mapping is not None:
        if len(mapping) != 60:
            raise ValueError("the inode block map occupies 60 bytes")
        raw[40:100] = mapping
    raw[-1] = 0x53
    checksum = crc32c(raw, inode_seed(number, generation, seed))
    raw[124:126] = (checksum & 0xFFFF).to_bytes(2, "little")
    if width > 128 and extra >= 4:
        raw[130:132] = (checksum >> 16).to_bytes(2, "little")
    return bytes(raw)


def accepted(data, number=2, *, generation=GENERATION, ticket=13, **fields):
    seed = inode_seed(number, generation, fields.get("seed", SEED))
    return f"ChecksummedInode ({ready(**fields)}, {number}, {ticket}, {seed}, {display(data)})"


def delivered(name, *, number=2, ticket=13, offset=33024, count=256, region="facts"):
    return (f"inspect-inode ((selected, {number}, 13, 256), "
            f"Some ({region}, {ticket}, {offset}, {count}, {name}))")


def changed(data, offset):
    row = bytearray(data)
    row[offset] ^= 1
    return bytes(row)


GROUP_READ = PRIMARY_READ + CHECK + """
primary is decode (current, deliver (done, owner))
start is drivers block-read selected-read
descriptor-window is start (filesystems ext4 descriptor-read (primary, (0, 12, 64)))
descriptor-request is ask descriptor-window
descriptor-sector is desc concat pad7 concat pad6 concat pad5
group-reply is receive ((descriptor-request, project descriptor-request), (Some 0, descriptor-sector))
descriptor-done is finish (descriptor-window, group-reply)
group-owner is (7, 3, 12)
group is check ((primary, 0, 12, 64), deliver (descriptor-done, group-owner))
"""
SLOT_READ = """
inode-window is start slot
inode-request is ask inode-window
inode-sector is pad7 concat item
inode-reply is receive ((inode-request, project inode-request), (Some 0, inode-sector))
inode-done is finish (inode-window, inode-reply)
failed is finish (inode-window, inode-reply with (status is Some 1))
"""

ROOT = READ + "read-root is filesystems ext4 root-directory\n"


def directory(data, *, length=4096, sectors=8, flags=0x80000, **fields):
    inode_text = accepted(data, **fields)
    return (f"DirectoryRoot ({inode_text}, {0o40755}, 2, {length}, {sectors}, "
            f"{flags}, {GENERATION})")


class TableComparison(HeaderComparison):
    def with_table(self, cases, setup="", *, changes=None, data=None, group=0,
                   offset=4096):
        data = descriptor(group) if data is None else data
        source = LOCATE + CHECK + TABLE + self.bind("desc", data)
        row = observation("desc", group=group, offset=offset, count=len(data))
        source += f"selected is table ({row})\n"
        source += "plan-slot is filesystems ext4 inode-read\n"
        self.compare_headers(cases, source + setup, fields={"header": sealed(changes)})


class Ext4Inode(TableComparison):
    def tables(self, rows, *, changes=None, group=0, offset=4096):
        source = LOCATE + CHECK + TABLE
        cases = []
        for i, (data, expected) in enumerate(rows):
            name = f"desc{i}"
            source += self.bind(name, data)
            value = observation(name, group=group, offset=offset, count=len(data))
            cases.append((f"table ({value})", expected))
        self.compare_headers(cases, source, fields={"header": sealed(changes)})

    def test_bounds(self):
        self.tables([
            (descriptor(), ready()),
            (descriptor(start=124), ready(124)),
            (descriptor(start=125), INVALID),
            (descriptor(start=2**32 + 8), INVALID),
            (descriptor(bitmap=0), INVALID),
            (descriptor(allocation=1), INVALID),
        ])

    def test_overlap(self):
        self.tables([
            (descriptor(bitmap=3), INVALID),
            (descriptor(bitmap=8), INVALID),
            (descriptor(allocation=11), INVALID),
            (descriptor(bitmap=7, allocation=12), ready()),
            (descriptor(flags=1), UNSUPPORTED),
            (descriptor(1), UNAVAILABLE),
        ])

    def test_reservation(self):
        self.tables([
            (descriptor(), INVALID),
            (descriptor(bitmap=6, allocation=7), ready()),
            (descriptor(bitmap=12, allocation=13, start=5), INVALID),
        ], changes={206: 4})

    def test_creator(self):
        self.tables([(descriptor(), UNSUPPORTED)], changes={72: 1})

    def test_fraction(self):
        self.tables([(descriptor(), INVALID)], changes={0: 260, 40: 65})

    def test_flexible(self):
        self.tables([
            (descriptor(1), ready(group=1, incompatible=0x2C2)),
            (descriptor(1, start=508), ready(508, group=1, incompatible=0x2C2)),
            (descriptor(1, start=509), INVALID),
        ], group=1, offset=4160, changes={96: 0x2C2})

    def test_last(self):
        # The last group occupies blocks [384, 396) even though its span is 128.
        self.tables([
            (descriptor(3, bitmap=384, allocation=385, start=392), ready(392, group=3)),
            (descriptor(3, bitmap=383, allocation=385, start=392), INVALID),
            (descriptor(3, bitmap=384, allocation=385, start=393), INVALID),
        ], group=3, offset=4288, changes={4: 396})

    def test_small(self):
        self.tables([
            (descriptor(bitmap=3, allocation=4, width=32),
             ready(size=1024, width=128, incompatible=0x42)),
            (descriptor(bitmap=3, allocation=4, start=122, width=32), INVALID),
        ], changes={20: 1, 24: 0, 28: 0, 88: 128, 96: 0x42}, offset=2048)

    def test_positions(self):
        self.with_table([
            ("plan-slot (selected, (1, 13, 256))", slot_at(32768)),
            ("plan-slot (selected, (2, 13, 512))", slot_at(33024, space=512)),
            ("plan-slot (selected, (64, 13, 256))", slot_at(48896)),
            ("plan-slot (selected, (65, 13, 256))", "None"),
            ("plan-slot (selected, (0, 13, 256))", "None"),
            ("plan-slot (selected, (2, 13, 255))", "None"),
            ("plan-slot (selected, (2, 11, 256))", "None"),
            ("plan-slot (selected, (2, 12, 256))", "None"),
            ("plan-slot (selected, (2, 0, 256))", "None"),
        ])

    def test_next(self):
        self.with_table([
            ("plan-slot (selected, (64, 13, 256))", "None"),
            ("plan-slot (selected, (65, 13, 256))", slot_at(557056)),
            ("plan-slot (selected, (128, 13, 256))", slot_at(573184)),
            ("plan-slot (selected, (129, 13, 256))", "None"),
        ], data=descriptor(1, bitmap=129, allocation=130, start=136), group=1, offset=4160)

    def test_refused(self):
        self.with_table([
            ("selected", INVALID),
            ("plan-slot (selected, (2, 13, 256))", "None"),
        ], data=descriptor(start=1))

    def test_checksum(self):
        data = inode()
        self.with_table([
            (delivered("item"), accepted(data)),
            (delivered("low"), MISMATCH),
            (delivered("high"), MISMATCH),
            (delivered("last"), MISMATCH),
        ], READ + self.bind("item", data) + self.bind("low", changed(data, 124))
            + self.bind("high", changed(data, 131)) + self.bind("last", changed(data, 255)))

    def test_extension(self):
        edge = inode(extra=128)
        small = inode(extra=4)
        self.with_table([
            (delivered("edge"), accepted(edge)),
            (delivered("small"), accepted(small)),
            (delivered("large"), BAD_EXTRA),
            (delivered("odd"), BAD_EXTRA),
        ], READ + self.bind("edge", edge) + self.bind("small", small)
            + self.bind("large", inode(extra=132)) + self.bind("odd", inode(extra=6)))

    def test_low(self):
        data = inode(extra=0)
        self.with_table([
            (delivered("item"), accepted(data)),
            (delivered("changed"), MISMATCH),
        ], READ + self.bind("item", data) + self.bind("changed", changed(data, 130)))

    def test_legacy(self):
        data = inode(width=128)
        self.with_table([
            (delivered("item", offset=32896, count=128), accepted(data, width=128)),
            (delivered("changed", offset=32896, count=128), MISMATCH),
        ], READ + self.bind("item", data) + self.bind("changed", changed(data, 127)),
            changes={88: 128})

    def test_delivery(self):
        data = inode()
        self.with_table([
            (delivered("short"), NO_INODE),
            (delivered("item append 0"), NO_INODE),
            (delivered("short append (-1)"), NO_INODE),
            (delivered("broken"), NO_INODE),
            ("inspect-inode ((selected, 2, 13, 256), missing)", NO_INODE),
            (delivered("item"), accepted(data)),
        ], READ + self.bind("item", data) + """
short is item select-index (0 .. 255)
broken is ((item select-index (0 .. 124)) append 256) concat (item select-index (125 .. 256))
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
""")

    def test_identity(self):
        data = inode()
        cases = []
        for i in range(len(REGION)):
            different = list(REGION)
            different[i] += 1
            cases.append((delivered("item", region=display(tuple(different))), NO_INODE))
        self.with_table(cases + [
            (delivered("item", ticket=12), NO_INODE),
            (delivered("item", count=128), NO_INODE),
            (delivered("item", offset=32768), NO_INODE),
            (delivered("item", number=3, offset=33280), MISMATCH),
            (delivered("item"), accepted(data)),
        ], READ + self.bind("item", data))

    def test_generation(self):
        generation = 0x81000204
        data = inode(generation=generation, seed=0)
        answer = accepted(data, generation=generation, seed=0, incompatible=0x20C2)
        self.with_table([
            (delivered("item"), answer),
            (delivered("other"), MISMATCH),
            (delivered("changed"), MISMATCH),
        ], READ + self.bind("item", data) + self.bind("other", inode(generation=generation))
            + self.bind("changed", changed(data, 100)),
            data=descriptor(seed=0), changes={96: 0x20C2, 624: 0})

    def test_directory(self):
        data = inode()
        self.with_table([
            (f"read-root ({delivered('item')})", directory(data)),
            (f"read-root ({delivered('file')})", "InvalidRoot"),
            (f"read-root ({delivered('unlinked')})", "InvalidRoot"),
            (f"read-root ({delivered('other', number=3, offset=33280)})", "InvalidRoot"),
            (f"read-root ({delivered('item', ticket=14)})", "UnavailableRoot"),
        ], ROOT + self.bind("item", data) + self.bind("file", inode(mode=0o100755))
            + self.bind("unlinked", inode(links=0)) + self.bind("other", inode(3)))

    def test_empty(self):
        self.with_table([
            (f"read-root ({delivered('empty')})", "InvalidRoot"),
            (f"read-root ({delivered('zero-blocks')})", "InvalidRoot"),
            (f"read-root ({delivered('high')})", "InvalidRoot"),
        ], ROOT + self.bind("empty", inode(size=0)) + self.bind("zero-blocks", inode(sectors=0))
            + self.bind("high", inode(size=2**32)))

    def test_counts(self):
        # Without HUGE_FILE the high sector field and the unit flag are inactive.
        data = inode(size=2**32 + 64, flags=0xC0000, sectors=2**32 + 4)
        self.with_table([
            (f"read-root ({delivered('item')})",
             directory(data, length=64, sectors=4, flags=0xC0000, readonly=0x463)),
        ], ROOT + self.bind("item", data), changes={100: 0x463})

    def test_wide(self):
        data = inode(size=2**32 + 64, flags=0xC0000, sectors=2**32 + 4)
        high = inode(size=2**63)
        self.with_table([
            (f"read-root ({delivered('item')})",
             directory(data, length=2**32 + 64, sectors=(2**32 + 4) * 8,
                       flags=0xC0000, incompatible=0x40C2)),
            (f"read-root ({delivered('high')})", "InvalidRoot"),
        ], ROOT + self.bind("item", data) + self.bind("high", high), changes={96: 0x40C2})

    def test_board(self):
        data = inode()
        self.compare_headers([
            ("project first-read", request(2050, 1)),
            ("project second-read", request(2051, 1)),
            ("project descriptor-request", request(2056, 1, ticket=12)),
            ("slot", slot_at(33024)),
            ("project inode-request", request(2112, 1, ticket=13)),
            ("read-root (inspect-inode (key, deliver (inode-done, group-owner)))", "UnavailableRoot"),
            ("read-root (inspect-inode (key, deliver (failed, inode-owner)))", "UnavailableRoot"),
            ("read-root (inspect-inode (key, deliver (inode-done, inode-owner)))", directory(data)),
        ], TABLE + ROOT + self.bind("desc", descriptor()) + GROUP_READ + """
selected is table group
slot is filesystems ext4 inode-read (selected, (2, 13, 256))
""" + self.bind("item", data) + SLOT_READ + """
inode-owner is (7, 3, 13)
key is (selected, 2, 13, 256)
""", fields={"header": sealed()}, board=True)

    def summaries(self, rows, *, changes=None):
        setup = READ + "summary is filesystems ext4 inode-summary\n"
        cases = []
        for i, (fields, expected) in enumerate(rows):
            name = f"object{i}"
            setup += self.bind(name, inode(**fields))
            answer = "None" if expected is None else display(Some(expected))
            cases.append((f"summary ({delivered(name)})", answer))
        self.with_table(cases, setup, changes=changes)

    def test_summary(self):
        # The regular-file high word applies even without LARGEDIR.
        # All rows have valid checksums, including the refused ones.
        regular = dict(mode=0o100640, size=2**63 - 1)
        self.summaries([
            (regular, (8, 0o100640, 2, 2**63 - 1, 0x80000, GENERATION)),
            (regular | dict(size=2**63), None),
            (regular | dict(links=0), None),
            (regular | dict(mode=0o30000), None),
            (regular | dict(flags=0x280000), None),
        ])

    def test_types(self):
        # Classify the metadata only. No device or link is followed.
        self.summaries([
            (dict(mode=mode, size=2**32 + 3, flags=0),
             (kind, mode, 2, 3, 0, GENERATION))
            for mode, kind in ((0o10600, 1), (0o20600, 2), (0o40755, 4),
                               (0o60600, 6), (0o120777, 10), (0o140600, 12))
        ])

    def test_large_directory(self):
        self.summaries([
            (dict(size=2**32 + 64), (4, 0o40755, 2, 2**32 + 64, 0x80000, GENERATION)),
            (dict(size=2**63), None),
        ], changes={96: 0x40C2})


if __name__ == "__main__":
    unittest.main()
