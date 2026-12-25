"""TK-VFS-FIRMWARE-IDENTITY-001. One reservation per immutable tree."""

import unittest

from test_compiled_policy import BytesComparison, KERNEL
from test_device_tree import (
    CLOSE, END, NOP, SOURCE as FIRMWARE, Some, blob, board_fields, display, node, prop,
)
from test_dirent64 import PREAMBLE
from test_firmware_directory import SOURCE as BINDING


SOURCE = KERNEL / "kernel/vfs/firmware-identities.t"


class FirmwareIdentities(BytesComparison):
    def test_reservation(self):
        # A leading NOP can move the sole root off zero. The first
        # reservation includes the largest representable x86-64 inode.
        last = 2**64 - 1
        self.compare(SOURCE, f"""
rejected? is fn (index : FirmwareIndex) -> Boolean
  index
    NoIndex then true
    Indexed data then false

empty : List Int is Empty
ranges : List (Int, Int) is Empty
nodes : List (Int, Int, List Int) is Empty
files : List (Int, List Int, List Int) is Empty
missing : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)) is None
roots is nodes append (4, -1, empty)
tree is Some (0, ranges, roots, files)
blank is Some (0, ranges, nodes, files)
standalone is firmware-identities (tree, ({last}, {last + 1}, {last}))
moved is firmware-identities (tree, (19, 21, 21))
no-dirs : List (Int, Int, List Int, Int) is Empty
no-files : List (Int, List Int, Int, List Int) is Empty
unattached is Indexed (21, no-dirs append (40, 4, empty append 97, 19), no-files)
(
  directory-identities (standalone, 4),
  directory-identities (moved, 4),
  directory-identities (moved, 0),
  rejected? (firmware-identities (missing, (19, 21, 2))),
  rejected? (firmware-identities (blank, (19, 21, 2))),
  rejected? (firmware-identities (tree, (0, 1, 2))),
  rejected? (firmware-identities (tree, (-1, 1, 2))),
  rejected? (firmware-identities (tree, (19, 19, 2))),
  rejected? (firmware-identities (tree, (19, 18, 2))),
  rejected? (firmware-identities (tree, (19, 21, 20))),
  rejected? (firmware-identities (tree, (19, 21, 0))),
  directory-identities (NoIndex, 4),
  property-inode (NoIndex, (4, empty)),
  directory-identities (unattached, 40)
)
""", display((
            Some([(4, b".", last, 1), (4, b"..", last, 2)]),
            Some([(4, b".", 19, 1), (4, b"..", 21, 2)]), None,
        ) + (True,) * 8 + (None, None, None)))

    def test_decoded_listing(self):
        # Only the three reviewed first-party sources are used here.
        # The fixed tree has two properties and an empty child directory.
        self.assertTrue(FIRMWARE.read_text(encoding="utf-8").startswith(PREAMBLE))
        modules = []
        for source in (SOURCE, BINDING):
            content = source.read_text(encoding="utf-8")
            self.assertTrue(content.startswith(PREAMBLE))
            modules.append(content.removeprefix(PREAMBLE))
        block = NOP + node() + prop(b"") + prop(b"\0", 5)
        tree = blob(block + node(b"port@2") + CLOSE + CLOSE + END, b"flag\0zero\0")
        sample = self.bind_bytes(0, tree, modules)
        self.compare(FIRMWARE, "\n".join(modules) + f"""
match-identities is fn ((owner : Int, rows : List (Int, List Int, Optional Int)), index : FirmwareIndex) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  directory-identities (index, owner)
    None then absent
    Some ids then firmware-dirents ((owner, rows), (owner, ids))

bound-list is fn (index : FirmwareIndex, entries : FirmwareDirectory) -> Optional List (Int, Int, Int, List Int)
  absent : Optional List (Int, Int, Int, List Int) is None
  entries
    DirectoryFailure reason then absent
    DirectoryEntries data then match-identities (data, index)

decoded is decode {sample}
parts : List List Int is Empty
top is firmware-list (decoded, parts)
child is firmware-list (decoded, parts append (literal "port@2"))
unknown is firmware-list (decoded, parts append (literal "missing"))
index is firmware-identities (decoded, (101, 105, 20))
short is firmware-identities (decoded, (101, 104, 20))
(
  bound-list (index, child),
  bound-list (index, top),
  bound-list (index, unknown),
  bound-list (short, top)
)
""", display((
            Some([(102, 1, 4, b"."), (101, 2, 4, b"..")]),
            Some([(101, 1, 4, b"."), (20, 2, 4, b".."), (103, 3, 8, b"flag"),
                  (104, 4, 8, b"zero"), (102, 5, 4, b"port@2")]),
            None, None,
        )))

    def test_board(self):
        # Only the hand-written expected fields become literals. This test
        # consumes no dtc output. Ask for the leaf first, then its ancestors.
        fields = board_fields()
        bindings = [
            "ranges : List (Int, Int) is Empty",
            "dirs : List (Int, Int, List Int) is Empty",
            "files : List (Int, List Int, List Int) is Empty",
        ]
        nodes, properties = "dirs", "files"
        for index, (owner, parent, name) in enumerate(fields["nodes"]):
            key = self.bind_bytes(index, name, bindings)
            bindings.append(f"n{index} is {nodes} append ({owner}, {parent}, {key})")
            nodes = f"n{index}"
        for index, (owner, key, data) in enumerate(fields["properties"]):
            name = self.bind_bytes(10 + index, key, bindings)
            value = self.bind_bytes(30 + index, data, bindings)
            bindings.append(f"p{index} is {properties} append ({owner}, {name}, {value})")
            properties = f"p{index}"
        self.compare(SOURCE, "\n".join(bindings) + f"""
compatible-key is sample10
flag-key is sample22
data-key is sample23
child-key is sample3
tree is Some (0, ranges, {nodes}, {properties})
snapshot is firmware-identities (tree, (101, 119, 20))
short is firmware-identities (tree, (101, 118, 20))
collision is firmware-identities (tree, (101, 119, 104))
(
  directory-identities (snapshot, 252),
  directory-identities (snapshot, 128),
  directory-identities (snapshot, 0),
  directory-identities (snapshot, 80),
  directory-identities (snapshot, 252),
  directory-identities (snapshot, 4),
  directory-identities (short, 0),
  directory-identities (collision, 0),
  property-inode (snapshot, (0, compatible-key)),
  property-inode (snapshot, (128, compatible-key)),
  property-inode (snapshot, (252, compatible-key)),
  property-inode (snapshot, (80, compatible-key)),
  property-inode (snapshot, (252, flag-key)),
  property-inode (snapshot, (252, data-key)),
  property-inode (snapshot, (128, child-key))
)
""", display(self.board_answer()))

    @staticmethod
    def board_answer():
        leaf = Some([
            (252, b".", 104, 1), (252, b"..", 103, 2),
            (252, b"compatible", 114, 3), (252, b"reg", 115, 4),
            (252, b"status", 116, 5), (252, b"topal,flag", 117, 6),
            (252, b"topal,data", 118, 7),
        ])
        bus = Some([
            (128, b".", 103, 1), (128, b"..", 101, 2),
            (128, b"compatible", 109, 3), (128, b"reg", 110, 4),
            (128, b"#address-cells", 111, 5), (128, b"#size-cells", 112, 6),
            (128, b"ranges", 113, 7), (252, b"serial@8", 104, 8),
        ])
        top = Some([
            (0, b".", 101, 1), (0, b"..", 20, 2), (0, b"compatible", 105, 3),
            (0, b"#address-cells", 106, 4), (0, b"#size-cells", 107, 5),
            (80, b"aliases", 102, 6), (128, b"bus@1000", 103, 7),
        ])
        aliases = Some([(80, b".", 102, 1), (80, b"..", 101, 2), (80, b"serial0", 108, 3)])
        return (
            leaf, bus, top, aliases, leaf, None, None, None,
            Some(105), Some(109), Some(114), None, Some(117), Some(118), None,
        )


if __name__ == "__main__":
    unittest.main()
