"""TK-LINUX-FIRMWARE-DIRECTORY-001. Match first-party metadata to a listing."""

import unittest

from test_compiled_policy import BytesComparison, KERNEL
from test_device_tree import CLOSE, END, NOP, SOURCE as FIRMWARE, Some, blob, display, node, prop
from test_dirent64 import PREAMBLE, SOURCE as ENCODER, page_source, record


SOURCE = KERNEL / "kernel/linux/firmware-directory.t"


class FirmwareObjects(BytesComparison):
    def test_decoded_listing_to_records(self):
        # Use the same reviewed sources as the standalone hosted checks.
        # Only the fixed table below and the synthetic tree become literals.
        objects = SOURCE.read_text(encoding="utf-8")
        firmware = FIRMWARE.read_text(encoding="utf-8")
        self.assertTrue(objects.startswith(PREAMBLE))
        self.assertTrue(firmware.startswith(PREAMBLE))
        modules = page_source() + objects.removeprefix(PREAMBLE) + firmware.removeprefix(PREAMBLE)
        block = NOP + node() + prop(b"") + prop(b"\0", 5)
        tree = blob(block + node(b"port@2") + CLOSE + CLOSE + END, b"flag\0zero\0")
        bindings = []
        sample = self.bind_bytes(0, tree, bindings)
        program = modules + "\n" + "\n".join(bindings)
        expected = [
            (101, 93, 4, b"."), (20, 47, 4, b".."), (102, 301, 8, b"flag"),
            (103, 991, 8, b"zero"), (104, 713, 4, b"port@2"),
        ]
        data = b"".join(record(*entry) for entry in expected)
        self.assertEqual(len(data), 128)
        self.compare(ENCODER, program + f"""
objects-for is fn (listing : FirmwareDirectory, ids : List (Int, List Int, Int, Int)) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  listing
    DirectoryEntries data then firmware-dirents (data, (4, ids))
    DirectoryFailure reason then absent

read-page is fn (objects : Optional List (Int, Int, Int, List Int), (start : Int, count : Int)) -> Optional List Int
  absent : Optional List Int is None
  objects
    Some active then page (active, start, count, 128)
    None then absent

decoded is decode {sample}
parts : List List Int is Empty
listing is firmware-list (decoded, parts)
unknown is firmware-list (decoded, parts append (literal "missing"))
none : List (Int, List Int, Int, Int) is Empty
here is none append (4, literal ".", 101, 93)
parent is here append (4, literal "..", 20, 47)
flag is parent append (4, literal "flag", 102, 301)
zero is flag append (4, literal "zero", 103, 991)
ids is zero append (40, literal "port@2", 104, 713)
stale is zero append (44, literal "port@2", 104, 713)
bound is objects-for (listing, ids)
(
  bound,
  read-page (bound, (0, 128)),
  read-page (bound, (0, 95)),
  read-page (bound, (3, 56)),
  read-page (objects-for (listing, stale), (0, 48)),
  read-page (objects-for (unknown, ids), (0, 48))
)
""", display((Some(expected), Some(data), Some(data[:72]), Some(data[72:]), None, None)))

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
