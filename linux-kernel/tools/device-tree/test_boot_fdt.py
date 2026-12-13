"""LK-DT-006 and TK-LINUX-BOOT-FDT-001. Synthetic, immutable DTBs only."""

import binascii
import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import BOARD_SHA256, fixed_board_bytes
from test_device_tree import (
    CLOSE, END, NOP, SOURCE as FIRMWARE, Some, blob, board_fields, display, node, prop,
)
from test_namespace import BOOT, TREE


RAW = FIRMWARE.parents[1] / "linux/boot-fdt.t"
FILE = TREE.with_name("immutable-file.t")
IDENTITIES = TREE.with_name("firmware-identities.t")
MODULES = [FIRMWARE, RAW]
LIBRARIES = FIRMWARE_LIBRARY + LINUX_LIBRARY
START = """
decode is firmware device-tree decode
crc is linux boot-fdt fdt-crc
check is linux boot-fdt boot-fdt
no-crc : Optional Int is None
no-blob : Optional List Int is None
empty : List Int is Empty
"""
VIEW = f"""
object-of is linux boot-fdt fdt-object
backing is linux boot-fdt fdt-backing
objects is linux boot-namespace boot-objects
sysfs is linux boot-namespace boot-with-sysfs
attach is linux boot-namespace boot-with-fdt
validate is vfs namespace namespace-candidate
lookup is vfs namespace namespace-lookup
metadata is vfs namespace namespace-metadata
boot is objects (2024544, false)
prefix is Some (sysfs (boot, 18, 19))
path : List Int is {display(b"/sys/firmware/fdt")}
file is check (11, (saved, Some sample0))
identity is object-of file
rows is attach (prefix, (18, 19, identity))
view is validate (rows, 255)
no-base : Optional Int is None
found is lookup (view, (no-base, path))
facts is metadata (view, found)
allow is Some (11, true)
"""


def reverse(value, width):
    return int(f"{value:0{width}b}"[::-1], 2)


def expected_crc(data):
    # Independent reference via the reflected, complemented library CRC.
    reflected = bytes(reverse(octet, 8) for octet in data)
    return reverse(binascii.crc32(reflected) ^ 0xFFFFFFFF, 32)


class BootFdt(PublishedComparison):
    def compare_fdt(self, samples, bindings, cases, modules=MODULES, libraries=LIBRARIES):
        source = [START]
        for i, sample in enumerate(samples):
            self.bind_bytes(i, sample, source)
        # Select the decoder directly in the compiler's application graph.
        calls, replies = zip(("decode empty", "None"), *cases, strict=True)
        body = "\n".join(source) + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules, "(" + ", ".join(replies) + ")", check_file=True)

    def compare_view(self, image, bindings, cases, extra=()):
        saved = f"\nsaved is Some {expected_crc(image)}\n"
        self.compare_fdt([image], saved + VIEW + bindings, cases,
                         [*MODULES, BOOT, *extra, TREE], LIBRARIES + VFS_LIBRARY)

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

    def test_raw_only(self):
        image = blob(NOP + node() + prop(b"\x00\xff") + CLOSE + END, b"example\0")
        self.compare_view(image, f"""
tree-path : List Int is {display(b"/sys/firmware/devicetree")}
open-file is vfs immutable-file file-open
state is vfs immutable-file file-state
reply is vfs immutable-file file-reply
read-file is vfs immutable-file file-read
content is backing (file, (facts, allow))
opened is open-file ((42, 9223372036854775807, 256), (facts, content))
cursor : Optional Int is None
first is read-file (state opened, ((42, 1), cursor, 4, Some 4))
last is read-file (state first, ((42, 1), Some {len(image) - 5}, 12, Some 5))
second is read-file (state last, ((42, 1), cursor, 4, Some 4))
""", [
            ("identity", display(Some((11, len(image))))),
            ("found", "LocalObject 11"), ("lookup (view, (no-base, tree-path))", "MissingName"),
            ("facts", display(Some((11, False, len(image), 0o400, 1)))),
            ("content", display(Some(image))), ("reply opened", "FileReference (42, 1)"),
            ("reply first", "FileData " + display((0, image[:4], 4))),
            ("reply last", "FileData " + display((len(image) - 5, image[-5:], 4))),
            ("reply second", "FileData " + display((4, image[4:8], 8))),
        ], [FILE])

    def test_denied_or_mismatched_reads(self):
        image = blob()
        self.compare_view(image, """
no-decision : Optional (Int, Boolean) is None
no-facts : Optional (Int, Boolean, Int, Int, Int) is None
changed is check (11, (Some 0, Some sample0))
""", [
            ("backing (file, (facts, no-decision))", "None"),
            ("backing (file, (facts, Some (11, false)))", "None"),
            ("backing (file, (facts, Some (12, true)))", "None"),
            ("backing (file, (no-facts, allow))", "None"),
            ("backing (file, (Some (12, false, 72, 256, 1), allow))", "None"),
            ("backing (file, (Some (11, true, 72, 256, 1), allow))", "None"),
            ("backing (file, (Some (11, false, 71, 256, 1), allow))", "None"),
            ("backing (file, (Some (11, false, 72, 292, 1), allow))", "None"),
            ("backing (file, (Some (11, false, 72, 256, 2), allow))", "None"),
            ("changed", "ChangedFdt"), ("backing (changed, (facts, allow))", "None"),
            ("backing (file, (facts, allow))", display(Some(image))),
        ])

    def test_board(self):
        # FileFixture checks dtc output separately. Only fixed constants
        # become literals in this published Topal application.
        image = fixed_board_bytes(board_fields(), BOARD_SHA256)
        self.assertEqual(len(image), 546)
        self.compare_view(image, "\n", [
            ("found", "LocalObject 11"),
            ("facts", display(Some((11, False, 546, 0o400, 1)))),
            ("backing (file, (facts, allow))", display(Some(image))),
        ])

    def test_unavailable_or_conflicting_file(self):
        self.compare_view(blob(), f"""
busybox : List Int is {display(b"/bin/busybox")}
changed is check (11, (Some 0, Some sample0))
unchanged is validate (attach (prefix, (18, 19, object-of changed)), 255)
clash is validate (attach (rows, (18, 19, Some (12, 72))), 255)
duplicate is validate (attach (prefix, (18, 19, Some (5, 72))), 255)
foreign is validate (attach (prefix, (18, 4, identity)), 255)
unrelated is validate (attach (prefix, (4, 19, identity)), 255)
""", [
            ("object-of changed", "None"), ("lookup (unchanged, (no-base, path))", "MissingName"),
            ("lookup (unchanged, (no-base, busybox))", "LocalObject 5"),
            ("lookup (clash, (no-base, busybox))", "UnavailableTree"),
            ("lookup (duplicate, (no-base, busybox))", "UnavailableTree"),
            ("lookup (foreign, (no-base, path))", "UnavailableTree"),
            ("lookup (unrelated, (no-base, path))", "UnavailableTree"),
            ("lookup (view, (no-base, busybox))", "LocalObject 5"),
        ])

    def test_alongside_properties(self):
        image = blob(node() + prop(b"\0\xff") + CLOSE + END, b"property\0")
        self.compare_view(image, f"""
assign is vfs firmware-identities firmware-identities
project is vfs firmware-identities firmware-subtree
contents is vfs firmware-identities indexed-property
tree-view is linux boot-namespace system-tree-view
combine is linux boot-namespace boot-with-firmware
decoded is decode sample0
short is assign (decoded, (101, 102, 20))
index is assign (decoded, (101, 103, 20))
partial is combine ((boot, 18, 19), project (short, tree-view (365, 292)))
refused is validate (attach (partial, (18, 19, identity)), 255)
subtree is project (index, tree-view (365, 292))
joined is combine ((boot, 18, 19), subtree)
both is validate (attach (joined, (18, 19, identity)), 255)
key : List Int is {display(b"/sys/firmware/devicetree/base/property")}
current is metadata (both, lookup (both, (no-base, path)))
property is metadata (both, lookup (both, (no-base, key)))
changed is check (11, (Some 0, Some sample0))
only-tree is validate (attach (joined, (18, 19, object-of changed)), 255)
""", [
            ("lookup (refused, (no-base, path))", "UnavailableTree"),
            ("current", display(Some((11, False, len(image), 0o400, 1)))),
            ("property", display(Some((102, False, 2, 0o444, 1)))),
            ("contents (index, property)", display(Some(b"\0\xff"))),
            ("contents (index, current)", "None"),
            ("backing (file, (property, allow))", "None"),
            ("backing (file, (current, allow))", display(Some(image))),
            ("lookup (only-tree, (no-base, path))", "MissingName"),
            ("lookup (only-tree, (no-base, key))", "LocalObject 102"),
        ], [IDENTITIES])


if __name__ == "__main__":
    unittest.main()
