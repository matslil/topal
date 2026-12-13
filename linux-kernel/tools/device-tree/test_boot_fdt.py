"""LK-DT-006 and TK-LINUX-BOOT-FDT-001. Synthetic, immutable DTBs only."""

import binascii
import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, PublishedComparison
from test_device_tree import SOURCE as FIRMWARE, Some, blob, display


RAW = FIRMWARE.parents[1] / "linux/boot-fdt.t"
LIBRARIES = FIRMWARE_LIBRARY + LINUX_LIBRARY
START = """
decode is firmware device-tree decode
crc is linux boot-fdt fdt-crc
check is linux boot-fdt boot-fdt
no-crc : Optional Int is None
no-blob : Optional List Int is None
empty : List Int is Empty
"""


def reverse(value, width):
    return int(f"{value:0{width}b}"[::-1], 2)


def expected_crc(data):
    # Independent reference via the reflected, complemented library CRC.
    reflected = bytes(reverse(octet, 8) for octet in data)
    return reverse(binascii.crc32(reflected) ^ 0xFFFFFFFF, 32)


class BootFdt(PublishedComparison):
    def compare_fdt(self, samples, bindings, cases):
        source = [START]
        for i, sample in enumerate(samples):
            self.bind_bytes(i, sample, source)
        # Select the decoder directly in the compiler's application graph.
        calls, replies = zip(("decode empty", "None"), *cases, strict=True)
        body = "\n".join(source) + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [FIRMWARE, RAW], "(" + ", ".join(replies) + ")", check_file=True)

    def test_checksum(self):
        samples = [b"123456789", bytes([0, 0x80, 1, 0xFF]), blob()]
        self.assertEqual(expected_crc(samples[0]), 0x0376E6E7)
        self.compare_fdt(samples, "\n", [
            ("crc empty", "Some 4294967295"),
            ("decode sample2", display(Some((0, [], [(0, -1, b"")], [])))),
            *((f"crc sample{i}", display(Some(expected_crc(data)))) for i, data in enumerate(samples)),
            ("crc (empty append 256)", "None"), ("crc (empty append (-1))", "None"),
        ])

    def test_reference_required(self):
        image = blob()
        self.compare_fdt([image], f"""
saved is Some {expected_crc(image)}
current is Some sample0
""", [
            ("check (11, (no-crc, no-blob))", "NoBootFdt"),
            ("check (11, (saved, no-blob))", "NoBootFdt"),
            ("check (11, (no-crc, current))", "MissingFdtEvidence"),
            ("check (11, (Some (-1), current))", "MissingFdtEvidence"),
            ("check (11, (Some 4294967296, current))", "MissingFdtEvidence"),
            ("check (0, (saved, current))", "MissingFdtEvidence"),
            ("check (11, (saved, Some (empty append 256)))", "InvalidFdt"),
            ("check (11, (saved, current))", "BootFdtFile " + display((11, image))),
        ])

    def test_integrity_and_structure(self):
        # A name in unused string-table space changes only the wire image.
        original = blob(names=b"a\0")
        changed = blob(names=b"b\0")
        malformed = blob(total=73)
        self.assertNotEqual(expected_crc(original), expected_crc(changed))
        tree = display(Some((0, [], [(0, -1, b"")], [])))
        self.compare_fdt([original, changed, malformed], f"""
saved is Some {expected_crc(original)}
correct is Some {expected_crc(malformed)}
""", [
            ("decode sample0", tree), ("decode sample1", tree),
            ("check (11, (saved, Some sample0))", "BootFdtFile " + display((11, original))),
            ("check (11, (saved, Some sample1))", "ChangedFdt"),
            ("check (11, (correct, Some sample2))", "InvalidFdt"),
        ])


if __name__ == "__main__":
    unittest.main()
