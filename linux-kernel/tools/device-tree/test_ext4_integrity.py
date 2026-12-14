"""TK-EXT4-CHECKSUM-001. Invented UUIDs, dimensions and superblock bytes."""

import unittest

from test_crc32c import crc32c
from test_ext4 import ABSENT, BAD, HeaderComparison, geometry, header_bytes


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


if __name__ == "__main__":
    unittest.main()
