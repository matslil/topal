"""TK-EXT4-PRIMARY-001. Synthetic geometry, without a disk or a mount."""

import unittest

from published_directory import PublishedComparison
from test_block_read import (
    BLOCK, BOARD, DRIVERS, KERNEL, PROFILE, Q35, START, TRANSPORT, VIRTIO, request,
)
from test_block_tickets import TICKETS
from test_crc32c import CHECKSUMS, CRC
from test_device_tree import display


EXT4 = KERNEL / "kernel/filesystems/ext4.t"
DIRECTORY = KERNEL / "kernel/filesystems/ext4-directory.t"
EXTENTS = KERNEL / "kernel/filesystems/ext4-extents.t"
FILESYSTEMS = "use library filesystems (version is v0.1)\n"
REGION = (7, 3, 1048576, 2097152, 512, 512)
LARGE = (7, 3, 1048576, 2097152, 4096, 4096)
ABSENT = "UnavailablePrimary"
BAD = "InvalidGeometry"
HEADER = """
plan is filesystems ext4 primary-read
decode is filesystems ext4 primary-geometry
zero : List Int is Entry ( 0, Empty )
""" + "".join(
    f"pad{i} is {prior} concat {prior}\n"
    for i, prior in enumerate(["zero"] + [f"pad{j}" for j in range(9)])
)
DATA = f"""
facts is {display(REGION)}
current is (Some facts, 11)
"""
ROOT = START + Q35 + """
deliver is drivers block-read block-delivery
"""


PRIMARY_READ = """
current is (volume, 11)
window is read (volume, plan (11, 1024))
first-read is ask window
left is header select-index (0 .. 512)
right is header select-index (512 .. 1024)
one is receive ((first-read, project first-read), (Some 0, left))
again is finish (window, one)
second-read is ask again
two is receive ((second-read, project second-read), (Some 0, right))
done is finish (again, two)
"""


def geometry(region=REGION, *, size=4096, blocks=512, first=0, groups=4,
             span=128, inode=256, descriptor=64, incompatible=0xC2):
    return "PrimaryGeometry " + display((
        region, 11, size, blocks, first, groups, span, 64, inode, descriptor,
        0x3C, incompatible, 0x6B,
    ))


# The base record has no metadata check. Integrity tests populate the
# UUID, algorithm and checksum independently before staging the source.
FIELDS = {
    0: 256, 4: 512, 20: 0, 24: 2, 28: 2, 32: 128, 36: 128, 40: 64,
    56: 0xEF53, 76: 1, 84: 11, 88: 256, 92: 0x3C, 96: 0xC2, 100: 0x6B,
    254: 64, 336: 0,
}


def header_bytes(changes):
    # Fixed offsets from the storage layout, independent of the decoder.
    values = bytearray(1024)
    for offset, value in (FIELDS | changes).items():
        size = {56: 2, 58: 2, 88: 2, 206: 2, 254: 2, 373: 1, 1019: 1}.get(offset, 4)
        values[offset:offset + size] = value.to_bytes(size, "little")
    return bytes(values)


class HeaderComparison(PublishedComparison):
    def bind(self, name, data):
        bindings = []
        sample = self.bind_bytes(name, data, bindings)
        bindings.append(f"{name} is {sample}")
        return "\n".join(bindings) + "\n"

    def header(self, name, changes):
        values = header_bytes(changes)
        bindings, parts = [], []
        # Share the zero padding, keeping all 1024 bytes in each comparison.
        position = 0
        spans = [(0, 120), (206, 208), (254, 256), (336, 340), (373, 374),
                 (624, 628), (1019, 1024)]
        for start, stop in ((208, 224), (224, 228), (228, 236),
                            (576, 584), (620, 624), (640, 644)):
            if any(values[start:stop]):
                spans.append((start, stop))
        for start, stop in sorted(spans):
            if start > position:
                self.assertFalse(any(values[position:start]))
                parts.append(f"(pad9 select-index ({position} .. {start}))")
            parts.append(self.bind_bytes(f"{name}p{start}", values[start:stop], bindings))
            position = stop
        bindings.append(f"{name} is " + " concat ".join(parts))
        return "\n".join(bindings) + "\n"

    def compare_headers(self, cases, setup="", *, fields=None, board=False, tickets=False):
        source = HEADER + (ROOT if board else DATA)
        for label, changes in (fields or {"header": {}}).items():
            source += self.header(label, changes)
        # Select all dependencies explicitly in both interpreter modes.
        control = ("checksums crc32c crc32c (0, zero)", "Some 0")
        leaf = ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None")
        directory = ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)",
                     "InvalidBlock")
        calls, expected = zip(control, leaf, directory, *cases, strict=True)
        body = source + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = CHECKSUMS + FILESYSTEMS
        modules = [CRC, EXT4, DIRECTORY, EXTENTS]
        if board:
            libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
            modules = [BOARD, CRC, BLOCK, EXT4, DIRECTORY, EXTENTS, VIRTIO]
        if tickets:
            if not board:
                libraries = CHECKSUMS + DRIVERS + FILESYSTEMS
            modules.insert(modules.index(EXT4), TICKETS)
        self.compare_text(body, libraries, modules, "(" + ", ".join(expected) + ")",
                          check_file=True)


class Ext4(HeaderComparison):
    def test_primary(self):
        self.compare_headers([
            ("plan (11, 1024)", "(11, 1024, 1024, 1024)"),
            ("project first-read", request(2050, 1)),
            ("project second-read", request(2051, 1)),
            ("decode (current, deliver (again, owner))", ABSENT),
            ("decode (current, deliver (failed, owner))", ABSENT),
            ("decode (current, deliver (done, owner))", geometry()),
            ("decode ((volume, 12), deliver (done, owner))", ABSENT),
            ("ask (read (volume, plan (11, 1023)))", "None"),
        ], PRIMARY_READ + """
failed is finish (again, two with (status is Some 1))
""", board=True)

    def test_four_k(self):
        self.compare_headers([
            ("project initial", request(2048, 8)),
            ("decode ((large, 11), deliver (done, owner))", geometry(LARGE)),
            ("decode ((volume, 11), deliver (done, owner))", ABSENT),
            ("decode ((large, 11), deliver (done, (7, 2, 11)))", ABSENT),
        ], """
large-disk is (7, 3, 25165824, 4096, 4096)
large is select-volume (device, (large-disk, 1, location))
window is read (large, plan (11, 1024))
initial is ask window
payload is pad9 concat header concat (pad9 concat pad9)
reply is receive ((initial, project initial), (Some 0, payload))
done is finish (window, reply)
""", board=True)

    def test_identity(self):
        cases = []
        for i in range(len(REGION)):
            changed = list(REGION)
            changed[i] += 1
            cases.append((f"decode (current, Some ({display(tuple(changed))}, "
                          "11, 1024, 1024, header))", ABSENT))
        self.compare_headers(cases + [
            ("decode (current, Some (facts, 12, 1024, 1024, header))", ABSENT),
            ("decode (current, Some (facts, 11, 0, 1024, header))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1023, header))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1024, header))", geometry()),
        ])

    def test_shape(self):
        self.compare_headers([
            ("decode (current, Some (facts, 11, 1024, 1024, short))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1024, header append 0))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1024, short append 256))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1024, short append (-1)))", ABSENT),
            ("decode (current, Some (facts, 11, 1024, 1024, swapped))", "DifferentFormat"),
            ("decode (current, Some (facts, 11, 1024, 1024, header))", geometry()),
        ], "short is header select-index (0 .. 1023)\n",
            fields={"header": {}, "swapped": {56: 0x53EF}})

    def compare_fields(self, cases):
        # Compare at most three complete records per application.
        for start in range(0, len(cases), 3):
            if start:
                self.new_workspace()
            fields, queries = {}, []
            for i, (changes, outcome) in enumerate(cases[start:start + 3], start):
                key = f"item{i}"
                fields[key] = changes
                queries.append((f"decode (current, Some (facts, 11, 1024, 1024, {key}))",
                                outcome))
            try:
                self.compare_headers(queries, fields=fields)
            except Exception as error:
                error.add_note(f"ext4 fields starting at row {start}")
                raise

    def test_legacy(self):
        self.compare_fields([
            ({20: 1, 24: 0, 28: 0, 76: 0, 84: 0, 88: 0, 96: 0, 254: 0, 336: 99},
             geometry(size=1024, first=1, inode=128, descriptor=32, incompatible=0)),
            ({4: 385, 96: 0x42, 336: 1}, geometry(blocks=385, descriptor=32,
                                                   incompatible=0x42)),
            ({24: 0, 28: 0}, BAD),
        ])

    def test_wide(self):
        blocks = 2**32 + 512
        region = (7, 3, 1048576, blocks * 4096, 512, 512)
        self.compare_headers([
            ("decode (current, Some (facts, 11, 1024, 1024, header))", BAD),
            # Only byte 339 differs from the ordinary 512-block volume.
            # Dropping the last byte of the geometry would admit it.
            ("decode (current, Some (facts, 11, 1024, 1024, upper))", BAD),
            ("decode ((Some huge, 11), Some (huge, 11, 1024, 1024, header))",
             geometry(region, blocks=blocks, groups=131073, span=32768)),
        ], f"huge is {display(region)}\n", fields={
            "header": {0: 8388672, 32: 32768, 36: 32768, 336: 1},
            "upper": {336: 0x01000000},
        })

    def test_geometry(self):
        self.compare_fields([
            ({4: 513}, BAD),
            ({4: 0}, BAD),
            ({24: 7}, BAD),
            ({20: 512}, BAD),
            ({100: 0x26B}, "UnsupportedLayout"),
            ({}, geometry()),
        ])

    def test_groups(self):
        self.compare_fields([
            ({32: 0, 36: 0}, BAD),
            ({28: 1}, BAD),
            ({36: 129}, BAD),
            ({0: 255}, BAD),
            ({32: 32769, 36: 32769, 0: 64}, BAD),
            ({4: 384, 0: 192}, geometry(blocks=384, groups=3)),
        ])

    def test_records(self):
        self.compare_fields([
            ({88: 192}, BAD),
            ({84: 10}, BAD),
            ({254: 32}, BAD),
            ({254: 96}, BAD),
            ({40: 15, 0: 60}, BAD),
            ({}, geometry()),
        ])


if __name__ == "__main__":
    unittest.main()
