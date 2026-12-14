"""TK-EXT4-DIRECTORY-001. Plain directory blocks built entirely from invented bytes."""

import struct
import unittest

from test_compiled_policy import KERNEL
from test_crc32c import CHECKSUMS, CRC, crc32c
from test_device_tree import Some, display
from test_ext4 import FILESYSTEMS, HeaderComparison
from test_ext4_inode import GENERATION, inode_seed


DIRECTORY = KERNEL / "kernel/filesystems/ext4-directory.t"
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


class DirectoryComparison(HeaderComparison):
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


if __name__ == "__main__":
    unittest.main()
