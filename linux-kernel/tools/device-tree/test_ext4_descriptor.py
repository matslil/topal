"""TK-EXT4-DESCRIPTOR-001. Synthetic primary and group records only."""

import unittest

from test_block_read import request
from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import PRIMARY_READ, REGION, HeaderComparison
from test_ext4_integrity import ORDINARY, checksummed, decode, sealed


LOCATE = f"""
locate is filesystems ext4 descriptor-read
primary is {decode("header")}
"""


def read_at(offset, width=64, space=64):
    return display(Some((REGION, (12, offset, width, space))))


CHECK = "check is filesystems ext4 group-descriptor\n"
SEED = crc32c(bytes.fromhex("00112233445566778899aabbccddeeff"))
ABSENT = "UnavailableDescriptor"
BAD = "BadDescriptorChecksum"


def record(group, seed=SEED, width=64):
    # Compute independently with polynomial division in test_crc32c.
    raw = bytearray((i * 13 + 19) % 256 for i in range(width))
    raw[30:32] = bytes(2)
    residue = crc32c(group.to_bytes(4, "little") + raw, seed)
    raw[30:32] = (residue & 0xFFFF).to_bytes(2, "little")
    return bytes(raw)


def checked(data, primary, group):
    return f"ChecksummedDescriptor ({primary}, {group}, 12, {display(data)})"


def observation(name, *, group=0, region="facts", ticket=12, offset=4096, count=64):
    return (f"check ((primary, {group}, 12, 64), "
            f"Some ({region}, {ticket}, {offset}, {count}, {name}))")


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
            ("primary", "ChecksummedGeometry " + display((facts, 0, 0, 0, ORDINARY))),
            ("locate (primary, (0, 12, 1024))", "None"),
        ], {0: 128, 4: 3, 20: 1, 24: 0, 28: 0, 32: 1, 36: 1, 96: 0x20C2, 254: 1024})

    def bind_record(self, name, data):
        bindings = []
        sample = self.bind_bytes(name, data, bindings)
        bindings.append(f"{name} is {sample}")
        return "\n".join(bindings) + "\n"

    def test_checksum(self):
        data = record(0)
        self.assertNotEqual(data[30:32], bytes(2))
        self.compare_headers([
            (observation("item"), checked(data, checksummed(SEED), 0)),
            (observation("item", group=1, offset=4160), BAD),
            (observation("changed"), BAD),
            (observation("cleared"), BAD),
        ], LOCATE + CHECK + self.bind_record("item", data) + f"""
changed is (item select-index (0 .. 63)) append {data[63] ^ 1}
cleared is (item select-index (0 .. 30)) concat pad0 concat (item select-index (32 .. 64))
""", fields={"header": sealed()})

    def test_identity(self):
        data = record(0)
        cases = []
        for i in range(len(REGION)):
            changed = list(REGION)
            changed[i] += 1
            cases.append((observation("item", region=display(tuple(changed))), ABSENT))
        self.compare_headers(cases + [
            ("check ((primary, 0, 12, 64), missing)", ABSENT),
            (observation("item", ticket=11), ABSENT),
            (observation("item", offset=4160), ABSENT),
            (observation("item", count=63), ABSENT),
            (observation("item"), checked(data, checksummed(SEED), 0)),
        ], LOCATE + CHECK + self.bind_record("item", data) + """
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
""", fields={"header": sealed()})

    def test_shape(self):
        data = record(0)
        self.compare_headers([
            (observation("short"), ABSENT),
            (observation("item append 0"), ABSENT),
            (observation("short append (-1)"), ABSENT),
            (observation("broken"), ABSENT),
            (observation("item"), checked(data, checksummed(SEED), 0)),
        ], LOCATE + CHECK + self.bind_record("item", data) + """
short is item select-index (0 .. 63)
broken is ((item select-index (0 .. 30)) append 256) concat (item select-index (31 .. 64))
""", fields={"header": sealed()})

    def test_explicit(self):
        data = record(3, seed=0)
        other = record(3)
        self.assertNotEqual(data, other)
        self.compare_headers([
            (observation("item", group=3, offset=4288), checked(data, checksummed(0, 0x20C2), 3)),
            (observation("other", group=3, offset=4288), BAD),
        ], LOCATE + CHECK + self.bind_record("item", data) + self.bind_record("other", other),
            fields={"header": sealed({96: 0x20C2, 624: 0})})

    def test_compact(self):
        data = record(1, width=32)
        facts = (REGION, 11, 1024, 512, 1, 4, 128, 64, 256, 32, 60, 0x42, 0x46B)
        primary = "ChecksummedGeometry " + display((facts, SEED, 0, 0, ORDINARY))
        self.compare_headers([
            (observation("item", group=1, offset=2080, count=32), checked(data, primary, 1)),
            (observation("changed", group=1, offset=2080, count=32), BAD),
        ], LOCATE + CHECK + self.bind_record("item", data) + """
changed is zero concat (item select-index (1 .. 32))
""", fields={"header": sealed({20: 1, 24: 0, 28: 0, 96: 0x42})})

    def test_distributed(self):
        self.compare_headers([
            (observation("item"), "UnsupportedDescriptorLayout"),
            ("locate (primary, (0, 12, 64))", "None"),
        ], LOCATE + CHECK + self.bind_record("item", record(0)),
            fields={"header": sealed({96: 0xD2})})

    def test_order(self):
        # Four different octets exercise the entire group prefix.
        group = 0x01020304
        groups = group + 1
        blocks = 1 + groups * 8
        offset = 2048 + group * 64
        huge = (7, 3, 1048576, blocks * 1024, 512, 512)
        facts = (huge, 11, 1024, blocks, 1, groups, 8, 4, 256, 64, 60, 0xC2, 0x46B)
        primary = "ChecksummedGeometry " + display((facts, SEED, 0, 0, ORDINARY))
        data = record(group)
        self.compare_headers([
            (observation("item", group=group, region="huge", offset=offset),
             checked(data, primary, group)),
        ], CHECK + self.bind_record("item", data) + f"""
huge is {display(huge)}
primary is decode ((Some huge, 11), Some (huge, 11, 1024, 1024, header))
""", fields={"header": sealed({
            0: groups * 4, 4: blocks, 20: 1, 24: 0, 28: 0, 32: 8, 36: 8, 40: 4,
        })})

    def test_board(self):
        # The second record shares a sector with seven neighbors.
        data = record(1)
        self.compare_headers([
            ("project first-read", request(2050, 1)),
            ("project second-read", request(2051, 1)),
            ("ask (start rejected)", "None"),
            ("chosen", read_at(4160)),
            ("project next-read", request(2056, 1, ticket=12)),
            ("deliver complete-read", display(Some((REGION, 12, 4160, 64, data)))),
            ("check (key, deliver (before, next-owner))", ABSENT),
            ("check (key, deliver (complete, owner))", ABSENT),
            ("check (key, deliver (failed, next-owner))", ABSENT),
            ("check (key, deliver complete-read)", checked(data, checksummed(SEED), 1)),
        ], PRIMARY_READ + CHECK + self.bind_record("item", data) + """
primary is decode (current, deliver (done, owner))
locate is filesystems ext4 descriptor-read
start is drivers block-read selected-read
rejected is locate (primary, (4, 12, 64))
chosen is locate (primary, (1, 12, 64))
before is start chosen
next-read is ask before
sector is pad5 concat item concat pad7 concat pad6
returned is receive ((next-read, project next-read), (Some 0, sector))
complete is finish (before, returned)
failed is finish (before, returned with (status is Some 1))
next-owner is (7, 3, 12)
complete-read is (complete, next-owner)
key is (primary, 1, 12, 64)
""", fields={"header": sealed()}, board=True)


if __name__ == "__main__":
    unittest.main()
