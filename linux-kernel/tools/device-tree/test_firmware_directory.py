"""TK-LINUX-FIRMWARE-DIRECTORY-001. Match first-party metadata to a listing."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import CLOSE, END, NOP, SOURCE as FIRMWARE, Some, blob, display, node, prop
from test_dirent64 import CURSOR, SOURCE as ENCODER, record


SOURCE = KERNEL / "kernel/linux/firmware-directory.t"


class FirmwareObjects(PublishedComparison):
    def test_decoded_listing_to_records(self):
        # Keep the four sources separate. Use only the fixed table below
        # and a synthetic tree for the caller's byte literals.
        modules = [FIRMWARE, SOURCE, CURSOR, ENCODER]
        block = NOP + node() + prop(b"") + prop(b"\0", 5)
        tree = blob(block + node(b"port@2") + CLOSE + CLOSE + END, b"flag\0zero\0")
        bindings = []
        sample = self.bind_bytes(0, tree, bindings)
        dot, parent, flag, zero, port, missing = (
            self.bind_bytes(i, name, bindings)
            for i, name in enumerate((b".", b"..", b"flag", b"zero", b"port@2", b"missing"), 1)
        )
        program = self.page_reader() + "\n".join(bindings)
        expected = [
            (101, 93, 4, b"."), (20, 47, 4, b".."), (102, 301, 8, b"flag"),
            (103, 991, 8, b"zero"), (104, 713, 4, b"port@2"),
        ]
        data = b"".join(record(*entry) for entry in expected)
        self.assertEqual(len(data), 128)
        body = program + f"""
decode is firmware device-tree decode
listing is firmware device-tree firmware-list

objects-for is fn (snapshot : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), (parts : List List Int, ids : List (Int, List Int, Int, Int))) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  listing (snapshot, parts)
    DirectoryEntries data then bind (data, (4, ids))
    otherwise absent

decoded is decode {sample}
parts : List List Int is Empty
unknown is parts append {missing}
none : List (Int, List Int, Int, Int) is Empty
here is none append (4, {dot}, 101, 93)
parent is here append (4, {parent}, 20, 47)
flag is parent append (4, {flag}, 102, 301)
zero is flag append (4, {zero}, 103, 991)
ids is zero append (40, {port}, 104, 713)
stale is zero append (44, {port}, 104, 713)
bound is objects-for (decoded, (parts, ids))
(
  bound,
  read-page (bound, (0, 128)),
  read-page (bound, (0, 95)),
  read-page (bound, (3, 56)),
  read-page (objects-for (decoded, (parts, stale)), (0, 48)),
  read-page (objects-for (decoded, (unknown, ids)), (0, 48))
)
"""
        self.compare_application(body, FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY, modules, (
            Some(expected), Some(data), Some(data[:72]), Some(data[72:]), None, None,
        ))

    def test_refused_bindings(self):
        self.compare(SOURCE, """
empty : List Int is Empty
dot is empty append 46
dots is dot append 46
key is empty append 97
other is empty append 98
missing : Optional Int is None
none : List (Int, List Int, Optional Int) is Empty
rows is none append (9, key, missing)
both is rows append (10, other, missing)
duplicate is rows append (10, key, missing)
start : List (Int, List Int, Int, Int) is Empty
here is start append (4, dot, 200, 61)
base is here append (4, dots, 201, 62)
one is base append (9, key, 202, 63)
two is base append (10, other, 203, 64)
(
  firmware-dirents ((4, rows), (4, base append (9, key, 202, 63))),
  firmware-dirents ((4, rows), (4, base append (9, key, 200, 63))),
  firmware-dirents ((4, rows), (4, base append (9, key, 201, 63))),
  firmware-dirents ((4, rows), (4, base append (9, key, 202, 61))),
  firmware-dirents ((4, rows), (4, base append (9, key, 0, 63))),
  firmware-dirents ((4, rows), (4, base append (9, other, 202, 63))),
  firmware-dirents ((4, rows), (4, base append (8, key, 202, 63))),
  firmware-dirents ((4, none), (4, here append (4, dot, 201, 62))),
  firmware-dirents ((4, none), (4, here append (4, dots, 201, 61))),
  firmware-dirents ((4, none), (4, here append (5, dots, 201, 62))),
  firmware-dirents ((4, both), (4, two append (9, key, 202, 63))),
  firmware-dirents ((4, duplicate), (4, one append (10, key, 203, 64))),
  firmware-dirents ((4, both), (4, one append (10, other, 203, 63))),
  firmware-dirents ((4, both), (4, one append (10, other, 202, 64)))
)
""", display((Some([(200, 61, 4, b"."), (201, 62, 4, b".."), (202, 63, 4, b"a")]),)
             + (None,) * 13))

    def test_dot_entries_and_flag(self):
        self.compare(SOURCE, """
empty : List Int is Empty
dot is empty append 46
dots is dot append 46
flag is empty append 97
child is empty append 98
missing : Optional Int is None
length : Optional Int is Some 0
none : List (Int, List Int, Optional Int) is Empty
file is none append (4, flag, length)
entries is file append (40, child, missing)
start : List (Int, List Int, Int, Int) is Empty
here is start append (4, dot, 200, 61)
parent is here append (4, dots, 200, 62)
one is parent append (4, flag, 201, 63)
ids is one append (40, child, 202, 64)
(
  firmware-dirents ((4, none), (4, parent)),
  firmware-dirents ((4, entries), (4, ids)),
  firmware-dirents ((4, entries), (0, ids)),
  firmware-dirents ((4, entries), (4, one)),
  firmware-dirents ((4, file), (4, ids))
)
""", display((
            Some([(200, 61, 4, b"."), (200, 62, 4, b"..")]),
            Some([(200, 61, 4, b"."), (200, 62, 4, b".."),
                  (201, 63, 8, b"a"), (202, 64, 4, b"b")]),
            None, None, None,
        )))


if __name__ == "__main__":
    unittest.main()
