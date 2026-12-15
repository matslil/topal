"""TK-GPT-READ-001. Invented primary tables, with no disk or image input."""

import re
from struct import pack_into
import unittest
from zlib import crc32

from published_directory import PublishedComparison
from test_block_read import DRIVERS
from test_compiled_policy import KERNEL
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display


GPT = KERNEL / "kernel/drivers/gpt.t"
SIZE = 12 * 1024**3
PAD = "z0 : List Int is Entry ( 0, Empty )\n" + "".join(
    f"z{i+1} is z{i} concat z{i}\n" for i in range(12)
)
CHECK = """
protective? is drivers gpt protective?
inspect is drivers gpt primary-array
"""


def mbr(slot=0, kind=0xEE, first=1, length=SIZE // 512 - 1):
    data = bytearray(512)
    data[510:] = b"\x55\xaa"
    if slot is not None:
        pack_into("<B3xII", data, 450 + 16 * slot, kind, first, length)
    return bytes(data)


def header(*, unit=512, count=128, start=2, first=256, last=None, alternate=None,
           size=SIZE, checksum=0x89ABCDEF, signature=b"EFI PART", revision=65536,
           length=92, reserved=0, current=1, width=128, guid=bytes(range(16))):
    if alternate is None:
        alternate = size // unit - 1
    if last is None:
        last = alternate - 257
    data = bytearray(unit)
    pack_into("<8sIIIIQQQQ16sQIII", data, 0, signature, revision, length, 0, reserved,
              current, alternate, first, last, guid, start, count, width, checksum)
    pack_into("<I", data, 16, crc32(data[:length]))
    return bytes(data)


def changed(data, index):
    return data[:index] + bytes([data[index] ^ 1]) + data[index+1:]


class GptComparison(PublishedComparison):
    show_stages = True

    def bind(self, label, data):
        # Share long spans of empty slots and reserved space. Source
        # literals come exclusively from the test records above.
        self.assertIs(type(data), bytes)
        bindings, parts = [], []
        offset = 0
        for match in re.finditer(rb"\0{8,}", data):
            if match.start() > offset:
                parts.append(self.bind_bytes(f"{label}r{offset}", data[offset:match.start()], bindings))
            length = match.end() - match.start()
            self.assertLessEqual(length, 4096)
            parts.extend(f"z{i}" for i in range(13) if length & (1 << i))
            offset = match.end()
        if offset < len(data):
            parts.append(self.bind_bytes(f"{label}r{offset}", data[offset:], bindings))
        bindings.append(f"{label} is " + " concat ".join(parts))
        return "\n".join(bindings) + "\n"

    def compare(self, pairs, setup, *, libraries=CHECKSUMS + DRIVERS, modules=(CRC32, GPT)):
        # Select the checksum dependency explicitly in both source modes.
        control = ("checksums crc32 crc32 (0, z0)", Some(crc32(bytes(1))))
        calls, expected = zip(control, *pairs, strict=True)
        body = PAD + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules, display(expected), check_file=True)


class GptHeader(GptComparison):
    def test_protective(self):
        image = mbr()
        other = mbr(1, kind=0x83)
        hybrid = image[:462] + other[462:]
        double = image[:462] + mbr(1)[462:]
        cases = [(image, True), (mbr(3, length=100), True), (mbr(None), False),
                 (mbr(first=2), False), (other, False), (double, False),
                 (hybrid, False), (changed(image, 510), False), (image[:-1], False)]
        setup = CHECK
        checks = []
        for i, (data, expected) in enumerate(cases):
            setup += self.bind(f"m{i}", data)
            checks.append((f"protective? m{i}", expected))
        self.compare(checks + [("protective? (m8 append 426)", False)], setup)

    def test_dimensions(self):
        expected = Some((1024, 128, 256, SIZE // 512 - 258, 0x89ABCDEF))
        cases = [
            ((SIZE, 512, 1, 128), expected), ((SIZE, 512, 128, 128), expected),
            ((SIZE, 512, 0, 128), None), ((SIZE, 512, 129, 256), None),
            ((SIZE, 512, 1, 127), None), ((SIZE, 512, 1, 0), None),
            ((SIZE - 512, 512, 1, 128), None), ((SIZE + 1, 512, 1, 128), None),
            ((SIZE * 2, 512, 1, 128), expected), ((SIZE, 4096, 1, 128), None),
            ((SIZE, 0, 1, 128), None),
        ]
        self.compare([(f"inspect ({display(dims)}, primary)", result) for dims, result in cases],
                     CHECK + self.bind("primary", header()))

    def check_headers(self, cases, unit=512, size=SIZE):
        setup = CHECK + f"dimensions is ({size}, {unit}, 1, 256)\n"
        checks = []
        for i, (data, expected) in enumerate(cases):
            setup += self.bind(f"h{i}", data)
            checks.append((f"inspect (dimensions, h{i})", expected))
        self.compare(checks, setup)

    def test_integrity(self):
        good = header()
        self.check_headers([(changed(good, i), None) for i in (0, 16, 57, 91, 511)]
                           + [(good[:-1], None), (good + b"\x00", None)])

    def test_format(self):
        # Recompute the header checksum after every semantic change.
        for i, cases in enumerate(([
            dict(signature=b"GPT DATA"), dict(revision=1), dict(length=96),
            dict(reserved=1), dict(current=2),
        ], [
            dict(guid=bytes(16)), dict(count=0), dict(width=256), dict(count=257),
        ])):
            if i:
                self.new_workspace()
            self.check_headers([(header(**options), None) for options in cases])

    def test_placement(self):
        self.check_headers([(header(**options), None) for options in (
            dict(start=1), dict(first=33), dict(count=129, first=34),
            dict(first=1000, last=999), dict(start=2**64 - 1),
        )])

    def test_backup(self):
        end = SIZE // 512 - 1
        self.check_headers([
            (header(last=end-33), Some((1024, 128, 256, end-33, 0x89ABCDEF))),
            (header(last=end-32), None), (header(alternate=end+1), None),
            (header(last=2**64-1), None), (header(alternate=256, last=256), None),
        ])

    def test_large_blocks(self):
        size = 2**46
        end = size // 4096 - 1
        cases = [
            (header(unit=4096, first=6, last=end-5, size=size),
             Some((8192, 128, 6, end-5, 0x89ABCDEF))),
            (header(unit=4096, first=5, size=size), None),
            (header(unit=4096, last=end-4, size=size), None),
        ]
        # Bound each application to one full 4 KiB record.
        for i, case in enumerate(cases):
            if i:
                self.new_workspace()
            self.check_headers([case], 4096, size)


if __name__ == "__main__":
    unittest.main()
