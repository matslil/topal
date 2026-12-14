"""TK-EXT4-DIRECTORY-001. Plain directory blocks built entirely from invented bytes."""

import struct
import unittest

from test_block_read import request
from test_crc32c import CHECKSUMS, CRC, crc32c
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, FILESYSTEMS
from test_ext4_blocks import (
    FETCH, FULL_CRC, PRESENT, USED, BlockComparison, data_receipt, marked, receipt, sectors,
)
from test_ext4_extents import leaf as extent
from test_ext4_inode import GENERATION, inode, inode_seed


INITIAL = inode_seed(2, GENERATION)
GOOD = "VerifiedLeaf"
BAD = "InvalidBlock"
TAIL = "InvalidTail"
MISMATCH = "WrongChecksum"
OTHER = "UnsupportedDirectory"
START = """
inspect is filesystems ext4-directory inspect
zero : List Int is Entry ( 0, Empty )
""" + "".join(
    f"pad{i} is {prior} concat {prior}\n"
    for i, prior in enumerate(["zero"] + [f"pad{j}" for j in range(11)])
)


def record(number, name, kind, width=None):
    if width is None:
        width = (8 + len(name) + 3) & ~3
    return struct.pack("<IHBB", number, width, len(name), kind) + name + bytes(width - 8 - len(name))


def entries(size=1024):
    return (record(2, b".", 2) + record(2, b"..", 2) + record(11, b"bin", 2)
            + record(13, b"shell", 1, size - 48))


def sealed_leaf(body, seed=INITIAL):
    return body + struct.pack("<IHBBI", 0, 12, 0, 0xDE, crc32c(body, seed))


def change(data, at):
    modified = bytearray(data)
    modified[at] ^= 1
    return bytes(modified)


def inspect(label, *, size=1024, features=0x42, flags=0x80000, seed=INITIAL):
    return f"inspect (({size}, {features}, {flags}, {seed}), {label})"


def first(label, *, size=1024, logical=0, inodes=64, features=0x42,
          flags=0x80000, seed=INITIAL):
    return (f"filesystems ext4-directory first-entries (({size}, {features}, {flags}, {seed}), "
            f"({inodes}, {logical}, {label}))")


DOTS = [(2, 12, 2, b"."), (2, 24, 2, b"..")]


def expected(size=1024):
    return display(Some(DOTS + [(11, 36, 2, b"bin"), (13, size - 12, 1, b"shell")]))


class DirectoryComparison(BlockComparison):
    def bind_block(self, label, data):
        # The middle of this invented block contains only zero padding.
        self.assertIn(len(data), (1024, 4096))
        end = len(data) - 16
        self.assertEqual(data[64:end], bytes(end - 64))
        pad = "pad9" if len(data) == 1024 else "pad11"
        return (self.bind(label + "head", data[:64]) + self.bind(label + "tail", data[end:])
                + f"{label} is {label}head concat ({pad} select-index (64 .. {end})) "
                  f"concat {label}tail\n")

    def compare_directory(self, cases, setup):
        control = ("checksums crc32c crc32c (0, zero)", "Some 0")
        calls, expected = zip(control, *cases, strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS + FILESYSTEMS, [CRC, DIRECTORY],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def leaves(self, cases, **blocks):
        setup = "".join(self.bind_block(key, value) for key, value in blocks.items())
        self.compare_directory(cases, setup)


class Ext4Directory(DirectoryComparison):
    def test_checksum(self):
        data = sealed_leaf(entries())
        self.leaves([
            (inspect("correct"), GOOD),
            (inspect("altered"), MISMATCH),
        ], correct=data, altered=change(data, -1))

    def test_coverage(self):
        data = sealed_leaf(entries())
        self.leaves([
            (inspect("changed-name"), MISMATCH),
            (inspect("changed-padding"), MISMATCH),
        ], **{"changed-name": change(data, 32), "changed-padding": change(data, -13)})

    def test_seed(self):
        self.leaves([
            (inspect("item", seed=inode_seed(3, GENERATION)), MISMATCH),
            (inspect("item", seed=inode_seed(2, GENERATION + 1)), MISMATCH),
        ], item=sealed_leaf(entries()))

    def test_marker(self):
        data = sealed_leaf(entries())
        blocks = {f"field{i}": change(data, i - 12) for i in range(8)}
        self.leaves([(inspect(key), TAIL) for key in blocks], **blocks)

    def test_shape(self):
        self.compare_directory([
            (inspect("item", size=2048), BAD),
            (inspect("item append 0"), BAD),
            (inspect("truncated"), BAD),
            (inspect("truncated append 256"), TAIL),
            (inspect("truncated append (-1)"), TAIL),
            (inspect("damaged"), BAD),
            (inspect("item", seed=-1), BAD),
            (inspect("item", seed=2**32), BAD),
        ], self.bind_block("item", sealed_leaf(entries())) + """
truncated is item select-index (0 .. 1023)
invalid : List Int is Entry ( 256, Empty )
damaged is invalid concat (item select-index (1 .. 1024))
""")

    def test_format(self):
        self.leaves([
            (inspect("item", flags=0x80000 | flag), OTHER)
            for flag in (0x800, 0x1000, 0x10000000, 0x40000000)
        ] + [
            (inspect("item", features=0x40), OTHER),
            (inspect("item", features=0x1042), OTHER),
            (inspect("item", flags=-1), BAD),
            (inspect("item", features=2**32), BAD),
            (inspect("item", flags=0x90000), GOOD),
        ], item=sealed_leaf(entries()))

    def test_large(self):
        self.show_stages = True
        self.leaves([
            (inspect("item", size=4096, features=0xC2), GOOD),
        ], item=sealed_leaf(entries(4096)))

    def record_cases(self, rows, *, inodes=64):
        calls, bindings = [], ["read is filesystems ext4-directory records"]
        for i, (data, expected) in enumerate(rows):
            sample = self.bind_bytes(i, data, bindings)
            answer = "None" if expected is None else display(Some(expected))
            calls.append((f"read ({inodes}, {sample})", answer))
        self.compare_directory(calls, "\n".join(bindings))

    def test_records(self):
        first = record(2, b".", 2) + record(2, b"..", 2)
        last = record(64, b"a\\b\xff", 7, 24)
        self.record_cases([
            (first + last, [(2, 12, 2, b"."), (2, 24, 2, b".."), (64, 48, 7, b"a\\b\xff")]),
            (record(64, b"leaf", 0), [(64, 12, 0, b"leaf")]),
            (record(65, b"leaf", 0), None),
            (record(64, b"leaf", 8), None),
            (record(64, b"leaf", 0xDE), None),
        ])

    def test_unused(self):
        # Deleted entries can still hold stale name and type bytes.
        gap = record(0, b"/\0", 0xFA, 16)
        self.record_cases([
            (gap + record(7, b"x", 1), [(0, 16, 0, b""), (7, 28, 1, b"x")]),
            (record(0, b"", 0, 12), [(0, 12, 0, b"")]),
            (gap[:6] + b"\x09" + gap[7:], None),
            (gap[:-1], None),
        ])

    def test_lengths(self):
        good = record(14, b"abc", 1)
        self.record_cases([
            (good[:4] + struct.pack("<H", width) + good[6:], None)
            for width in (0, 4, 8, 11, 13, 14, 15, 16, 65535)
        ] + [
            (record(17, b"abc", 1, 13), None),
            (good[:6] + b"\x05" + good[7:], None),
            (good + bytes(8), None),
        ])

    def test_names(self):
        self.record_cases([
            (record(2, name, 1, 12), None)
            for name in (b"", b"\0", b"/", b"a/b", b"b\0c")
        ] + [
            (record(14, b"x", 1)[:-3] + b"/\0/", [(14, 12, 1, b"x")]),
            (record(14, b"ABCDE", 1), [(14, 16, 1, b"ABCDE")]),
        ])

    def test_last(self):
        good = record(19, b"valid", 1)
        self.record_cases([
            (b"", None),
            (good, [(19, 16, 1, b"valid")]),
            (good + good[:-1], None),
            (good + good[:4], None),
            (good + record(5, b"bad/", 1), None),
            (good + record(65, b"past", 1), None),
        ])

    def test_maximum(self):
        name = bytes(range(128, 256)) + b"x" * 127
        data = record(0xFFFFFFFF, name, 6)
        self.record_cases([
            (data, [(0xFFFFFFFF, 264, 6, name)]),
            (data[:-4], None),
        ], inodes=0xFFFFFFFF)

    def test_octets(self):
        self.compare_directory([
            ("read (64, item)", display(Some([(2, 12, 2, b".")]))),
            ("read (1, item)", "None"),
            ("read (4294967296, item)", "None"),
            ("read (64, partial append 256)", "None"),
            ("read (64, partial append (-1))", "None"),
        ], self.bind("item", record(2, b".", 2)) + """
read is filesystems ext4-directory records
partial is item select-index (0 .. 11)
""")

    def test_root(self):
        self.leaves([
            (first("item", logical=1), "None"),
            (first("item", logical=-1), "None"),
            (first("item"), expected()),
        ], item=sealed_leaf(entries()))

    def test_anchors(self):
        valid = entries()
        for i, body in enumerate((
            change(valid, 0), change(valid, 12), change(valid, 20),
            change(valid, 7), record(0, b"", 0, 12) + valid[12:],
            record(2, b".", 2, 1012),
        )):
            if i:
                self.new_workspace()
            try:
                self.leaves([(first("item"), "None")], item=sealed_leaf(body))
            except Exception as error:
                error.add_note(f"root positions, row {i}")
                raise

    def test_duplicates(self):
        base = entries()[:36]
        self.leaves([
            (first("ordinary"), "None"),
            (first("special"), "None"),
        ], ordinary=sealed_leaf(base + record(20, b"bin", 1, 976)),
            special=sealed_leaf(base + record(2, b".", 2, 976)))

    def test_aliases(self):
        body = (record(2, b".", 0) + record(2, b"..", 0) + record(7, b"a", 1)
                + record(0, b"a", 1) + record(7, b"A", 1, 964))
        self.leaves([
            (first("item"), display(Some([
                (2, 12, 0, b"."), (2, 24, 0, b".."), (7, 36, 1, b"a"), (7, 1012, 1, b"A"),
            ]))),
        ], item=sealed_leaf(body))

    def test_late(self):
        # The checksum is correct in each case.
        self.leaves([
            (first("short"), "None"),
            (first("outside"), "None"),
        ], short=sealed_leaf(change(entries(), 40)),
            outside=sealed_leaf(entries()[:36] + record(65, b"late", 1, 976)))

    def test_damaged(self):
        self.leaves([
            (first("broken"), "None"),
            (first("item", seed=inode_seed(2, GENERATION + 1)), "None"),
        ], broken=change(sealed_leaf(entries()), 32), item=sealed_leaf(entries()))

    def test_profile(self):
        self.leaves([
            (first("item", features=0x40), "None"),
            (first("item", flags=0x81000), "None"),
            (first("item", inodes=12), "None"),
            (first("item", inodes=13), expected()),
        ], item=sealed_leaf(entries()))

    def test_root_large(self):
        self.show_stages = True
        self.leaves([
            (first("item", size=4096, features=0xC2), expected(4096)),
        ], item=sealed_leaf(entries(4096)))

    def selected(self, cases, data, **changes):
        self.show_stages = True
        source = FETCH + self.bind_block("leaf", data) + f"""
verified is {receipt()}
probe is (verified, 16, 1024)
directory is {data_receipt("leaf")}
listing is filesystems ext4 root-listing
page is listing directory
rows is filesystems ext4 root-rows
"""
        self.small(cases, extra=source, **changes)

    def test_selected(self):
        data = sealed_leaf(entries())
        retained = f"ObservedDirectoryBlock ({PRESENT}, 16, {display(data)})"
        self.selected([
            (f"listing ({data_receipt('leaf', ticket=15)})", "UnavailableListing"),
            ("rows page", expected()),
            ("page", f"ListedRootBlock ({retained}, {expected().removeprefix('Some ')})"),
        ], data)

    def test_count(self):
        # The primary declares 64 inodes, even with a correct CRC for 65.
        bad = entries()[:36] + record(65, b"shell", 1, 976)
        self.selected([("rows page", "None")], sealed_leaf(bad))

    def test_missing_type(self):
        self.selected([("page", "UnavailableListing")], sealed_leaf(entries()),
                      features=0x40)

    def test_wrong_seed(self):
        self.selected([("page", "UnavailableListing")], sealed_leaf(entries(), 0))

    def test_released(self):
        self.selected([
            ("verified", "FreeRootBlock"),
            ("directory", "UnavailableDirectoryBlock"),
            ("page", "UnavailableListing"),
            ("rows page", "None"),
        ], sealed_leaf(entries()), prefix=marked(USED - {25}))

    def test_board(self):
        data = sealed_leaf(entries(4096))
        self.assertEqual(data[64:-12], bytes(4096 - 76))
        setup = (self.bitmap_transfer() + self.bind("beginning", data[:64])
                 + self.bind("checksum", data[-12:]) + """
first-data is beginning concat (pad8 select-index (64 .. 512))
last-data is (pad8 select-index (0 .. 500)) concat checksum
""")
        setup += sectors("data", "data-plan", "first-data", "pad8", "last-data", 16, 2208)
        setup += """
data-key is (verified, 16, 4096)
data-owner is (7, 3, 16)
listing is filesystems ext4 root-listing
rows is filesystems ext4 root-rows
missing is inspect-data (data-key, deliver (data7, data-owner))
received is inspect-data (data-key, deliver (data8, data-owner))
"""
        self.root_cases([
            ("project (ask data0)", request(2208, 1, ticket=16)),
            ("project dataq", request(2215, 1, ticket=16)),
            ("rows (listing missing)", "None"),
            ("rows (listing received)", expected(4096)),
        ], inode(mapping=extent((0, 1, 20))), setup=setup, block_crc=FULL_CRC)


if __name__ == "__main__":
    unittest.main()
