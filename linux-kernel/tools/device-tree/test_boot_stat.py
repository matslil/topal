"""LK-X64-STAT-LAYOUT-001. Compare ordinary Topal values with fixed LP64 records."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_immutable_file import FILE, SEEK, SERVICE, data, replies
from test_namespace import BOOT, LIBRARIES, PREPARE, TREE


STAT = KERNEL / "kernel/arch/x86_64/vfs/stat.t"
LAYOUT = struct.Struct("<QQQIII4xQqqq6Q24x")
BIND = """
facts is vfs namespace namespace-metadata
attributes is linux boot-namespace boot-stat
encode is vfs stat encode-boot-stat
"""


def record(device, inode, mode, links, uid, gid, size, preferred, blocks):
    return LAYOUT.pack(
        device, inode, links, mode, uid, gid, 0, size, preferred, blocks,
        0, 0, 0, 0, 0, 0,
    )


class BootStat(PublishedComparison):
    def test_record(self):
        # Distinct bits in every supplied field expose wrong widths,
        # ordering, byte order, signed conversion and misplaced padding.
        fields = (
            0x8899AABBCCDDEEFF, 2**64 - 1, 0x10203040, 0x1020304050607080,
            0xFFEEDDCC, 2**32 - 1, 2**63 - 1, 0x0123456789ABCDEF, 0x76543210,
        )
        self.assertEqual(LAYOUT.size, 144)
        self.compare_application(f"""
encode is vfs stat encode-boot-stat
encode (Some {display(fields)})
""", VFS_LIBRARY, [STAT], Some(record(*fields)))

    def test_paths(self):
        self.compare_application(PREPARE + BIND + f"""
member : List Int is {display(b"/bin/busybox")}
temporary : List Int is {display(b"/tmp")}
unknown : List Int is {display(b"/missing")}
(
  encode (attributes (facts (initial, observe (initial, Some 3)), 4096)),
  encode (attributes (facts (mounted, observe (mounted, Some 3)), 4096)),
  encode (attributes (facts (mounted, observe (mounted, Some 4)), 4096)),
  encode (attributes (facts (mounted, lookup (mounted, (absent, member))), 4096)),
  encode (attributes (facts (mounted, lookup (mounted, (absent, temporary))), 4096)),
  encode (attributes (facts (mounted, lookup (mounted, (absent, unknown))), 4096))
)
""", LIBRARIES, [BOOT, TREE, STAT], (
            Some(record(1, 3, 0o40755, 3, 0, 0, 0, 4096, 0)),
            Some(record(1, 3, 0o40755, 4, 0, 0, 0, 4096, 0)),
            Some(record(1, 4, 0o40755, 2, 0, 0, 0, 4096, 0)),
            Some(record(1, 5, 0o100755, 1, 0, 0, 2024544, 4096, 3955)), None, None,
        ))

    def test_description(self):
        # A synthetic four-byte member allows a full read after observation.
        # The production member size is covered by the pathname test.
        expected = Some(record(1, 5, 0o100755, 1, 0, 0, 4, 4096, 1))
        self.compare_application(PREPARE + BIND + SERVICE + SEEK + f"""
describe is vfs immutable-file file-metadata
small is make-tree (objects (4, false), 255)
name : List Int is {display(b"/bin/busybox")}
bytes : List Int is {display(b"abcd")}
path is facts (small, lookup (small, (absent, name)))
opened is begin ((11, maximum, 256), (path, Some bytes))
shared is share (state opened, (11, 1))
moved is end (state shared, ((11, 2), -2))
first is describe (state moved, (11, 1))
second is describe (state moved, (11, 2))
progress is read (state moved, ((11, 2), none, 2, Some 2))
closed is drop (state progress, (11, 1))
released is drop (state closed, (11, 2))
(
  encode (attributes (path, 4096)),
  encode (attributes (first, 4096)), encode (attributes (second, 4096)),
  encode (attributes (describe (state closed, (11, 1)), 4096)),
  encode (attributes (describe (state closed, (11, 2)), 4096)),
  encode (attributes (describe (state closed, (12, 2)), 4096)),
  encode (attributes (describe (state released, (11, 2)), 4096))
)
""", LIBRARIES, [BOOT, FILE, TREE, STAT], (
            expected, expected, expected, None, expected, None, None,
        ))

    def test_retained_facts(self):
        # A nonstandard mode guards against reconstructing boot defaults.
        self.compare_text(SERVICE + SEEK + f"""
describe is vfs immutable-file file-metadata
bytes : List Int is {display(b"abcd")}
facts is Some (57, false, 4, 288, 1)
opened is begin ((19, maximum, 256), (facts, Some bytes))
shared is share (state opened, (19, 1))
chosen is current (state shared, ((19, 2), 1))
observed is describe (state chosen, (19, 1))
progress is read (state chosen, ((19, 2), none, 2, Some 2))
again is describe (state progress, (19, 2))
bad is begin ((20, maximum, 256), (Some (57, false, 4, -1, 1), Some bytes))
outside is begin ((21, maximum, 256), (Some (57, false, 4, 4096, 1), Some bytes))
(
  observed, reply progress, again,
  reply (current (state progress, ((19, 1), 0))), bad, outside
)
""", VFS_LIBRARY, [FILE], replies(
            "Some (57, false, 4, 288, 1)", data(1, b"bc", 3),
            "Some (57, false, 4, 288, 1)", "FilePosition 3",
            "FileResult (InactiveFile, InvalidBacking)", "FileResult (InactiveFile, InvalidBacking)",
        ))

    def test_sizes(self):
        # Allocation accounting is independent of the preferred I/O size.
        lengths = [0, 1, 511, 512, 513, 2**63 - 1]
        cases = [
            f"attributes (Some (5, false, {size}, 493, 1), 8192)" for size in lengths
        ]
        expected = [
            Some((1, 5, 0o100755, 1, 0, 0, size, 8192, (size + 511) // 512))
            for size in lengths
        ]
        self.compare_application("""
attributes is linux boot-namespace boot-stat
(
  attributes (Some (5, false, 1, 493, 1), 0),
  attributes (Some (5, false, -1, 493, 1), 4096),
  """ + ",\n  ".join(cases) + "\n)\n", LINUX_LIBRARY, [BOOT], (None, None, *expected))

    def test_unrepresentable(self):
        widths = [64, 64, 32, 64, 32, 32, 63, 63, 63]
        expressions = ["encode absent"]
        for index, bits in enumerate(widths):
            for bad in (-1, 2**bits):
                fields = [1, 5, 0o100755, 1, 0, 0, 512, 4096, 1]
                fields[index] = bad
                expressions.append(f"encode (Some {display(tuple(fields))})")
        expressions.append("encode (Some (1, 5, 33261, 1, 0, 0, 512, 0, 1))")
        self.compare_application("""
encode is vfs stat encode-boot-stat
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
(
  """ + ",\n  ".join(expressions) + "\n)\n", VFS_LIBRARY, [STAT], (None,) * len(expressions))


if __name__ == "__main__":
    unittest.main()
