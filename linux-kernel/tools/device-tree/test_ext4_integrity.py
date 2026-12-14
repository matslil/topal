"""TK-EXT4-CHECKSUM-001. Invented UUIDs, dimensions and superblock bytes."""

import unittest

from test_block_read import request
from test_crc32c import crc32c
from test_device_tree import display
from test_ext4 import (
    ABSENT, BAD, PRIMARY_READ, REGION, HeaderComparison, geometry, header_bytes,
)


METADATA = {
    100: 0x46B,
    104: 0x33221100, 108: 0x77665544, 112: 0xBBAA9988, 116: 0xFFEEDDCC,
    373: 1, 1019: 0xA5,
}
MISMATCH = "BadPrimaryChecksum"


def sealed(changes=None):
    fields = METADATA | (changes or {})
    return fields | {1020: crc32c(header_bytes(fields)[:1020])}


def decode(name):
    return f"decode (current, Some (facts, 11, 1024, 1024, {name}))"


ORDINARY = (11, 0, 0, 0, 0, 0)


def checksummed(seed, incompatible=0xC2, *, creator=0, reserved=0, bounds=ORDINARY):
    facts = (REGION, 11, 4096, 512, 0, 4, 128, 64, 256, 64, 0x3C, incompatible, 0x46B)
    return "ChecksummedGeometry " + display((facts, seed, creator, reserved, bounds))


class Ext4Integrity(HeaderComparison):
    def test_unsupported(self):
        self.compare_headers([
            (decode("unknown"), "UnknownPrimaryAlgorithm"),
            (decode("zero-type"), "UnknownPrimaryAlgorithm"),
            (decode("legacy"), geometry()),
        ], fields={
            "unknown": sealed({373: 2}),
            "zero-type": METADATA | {373: 0},
            "legacy": {373: 2, 1020: 0x89ABCDEF},
        })

    def test_checksum(self):
        valid = sealed()
        self.assertNotEqual(valid[1020], 0)
        self.compare_headers([(decode("wrong"), MISMATCH)], fields={
            "wrong": valid | {1020: valid[1020] ^ 1},
        })

    def test_covered(self):
        # The last covered octet is outside the fields used for geometry.
        self.compare_headers([(decode("changed"), MISMATCH)], fields={
            "changed": sealed() | {1019: 0xA4},
        })

    def test_order(self):
        bad = sealed() | {24: 7}
        self.compare_headers([
            ("decode ((Some facts, 12), Some (facts, 11, 1024, 1024, bad))", ABSENT),
            (decode("other"), "DifferentFormat"),
            (decode("bad"), MISMATCH),
        ], fields={"bad": bad, "other": bad | {56: 0}})

    def test_layout(self):
        # A matching checksum cannot admit a record larger than the partition.
        self.compare_headers([(decode("oversized"), BAD)], fields={
            "oversized": sealed({4: 513}),
        })

    def test_uuid(self):
        # The stored seed field is covered, but its value is unused here.
        uuid = bytes.fromhex("00112233445566778899aabbccddeeff")
        expected = checksummed(crc32c(uuid), creator=1, reserved=0x102)
        self.compare_headers([(decode("valid"), expected)], fields={
            "valid": sealed({72: 1, 206: 0x102, 624: 0x10203040}),
        })

    def test_explicit(self):
        self.compare_headers([(decode("valid"), checksummed(0x89ABCDEF, 0x20C2))],
                             fields={"valid": sealed({96: 0x20C2, 624: 0x89ABCDEF})})

    def test_zero(self):
        self.compare_headers([(decode("valid"), checksummed(0, 0x20C2))],
                             fields={"valid": sealed({96: 0x20C2, 624: 0})})

    def test_seed_change(self):
        # The checksum cannot be reused after changing a covered field.
        self.compare_headers([(decode("changed"), MISMATCH)], fields={
            "changed": sealed({96: 0x20C2, 624: 0xFFFFFFFF}) | {624: 0},
        })

    def test_board(self):
        uuid = bytes.fromhex("00112233445566778899aabbccddeeff")
        self.compare_headers([
            ("project first-read", request(2050, 1)),
            ("project second-read", request(2051, 1)),
            ("decode (current, deliver (again, owner))", ABSENT),
            ("decode (current, deliver (done, owner))", checksummed(crc32c(uuid))),
            ("decode (current, deliver (done, (7, 4, 11)))", ABSENT),
        ], PRIMARY_READ, fields={"header": sealed()}, board=True)


if __name__ == "__main__":
    unittest.main()
