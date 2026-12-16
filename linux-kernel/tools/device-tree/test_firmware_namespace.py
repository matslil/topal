"""TK-VFS-FIRMWARE-NAMESPACE-001. All paths are values in a synthetic tree."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import CLOSE, END, SOURCE as FIRMWARE, Some, blob, display, node, prop
from test_firmware_identities import SOURCE as IDENTITIES
from test_namespace import BOOT, TREE


LIBRARIES = FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY
MODULES = [FIRMWARE, BOOT, IDENTITIES, TREE]
BASE = b"/sys/firmware/devicetree/base"
BASE_ROWS = [
    (101, 1, 4, b"."), (20, 2, 4, b".."), (103, 3, 8, b"flag"),
    (104, 4, 8, b"zero"), (102, 5, 4, b"port@2"),
]

MOUNT = f"""
objects is linux boot-namespace boot-objects
make-view is linux boot-namespace system-tree-view
combine is linux boot-namespace boot-with-firmware
project is vfs firmware-identities firmware-subtree
validate is vfs namespace namespace-candidate
lookup is vfs namespace namespace-lookup
facts is vfs namespace namespace-metadata
children is vfs namespace namespace-children
entries is linux boot-namespace boot-dirents
contents is vfs firmware-identities indexed-property
read-property is firmware device-tree firmware-read-indexed
absent : Optional Int is None
boot is objects (2024544, true)
view is make-view (365, 292)
subtree is project (index, view)
candidate is combine ((boot, 18, 19), subtree)
attached is validate (candidate, 255)
base-path : List Int is {display(BASE)}
base-object is lookup (attached, (absent, base-path))
"""


class FirmwareNamespace(PublishedComparison):
    def test_paths(self):
        self.compare_text(self.snapshot_source() + MOUNT + f"""
parent : List Int is {display(b"/..")}
nested : List Int is {display(b"/port@2/../zero")}
relative : List Int is {display(b"../flag")}
bad : List Int is {display(b"flag/..")}
unknown : List Int is {display(b"unknown")}
(
  base-object,
  lookup (attached, (absent, base-path concat parent)),
  lookup (attached, (absent, base-path concat nested)),
  lookup (attached, (Some 102, relative)),
  lookup (attached, (Some 101, bad)),
  lookup (attached, (Some 101, unknown))
)
""", LIBRARIES, MODULES, (
            "(LocalObject 101, LocalObject 20, LocalObject 104, LocalObject 103, "
            "NotDirectory, MissingName)"
        ))

    def test_metadata_and_children(self):
        self.compare_application(self.snapshot_source() + MOUNT + f"""
flag : List Int is {display(b"flag")}
zero : List Int is {display(b"zero")}
port : List Int is {display(b"port@2")}
child is lookup (attached, (Some 101, port))
file is lookup (attached, (Some 101, flag))
(
  facts (attached, base-object), facts (attached, child),
  facts (attached, file), facts (attached, lookup (attached, (Some 101, zero))),
  entries (children (attached, base-object)), entries (children (attached, child)),
  entries (children (attached, file))
)
""", LIBRARIES, MODULES, (
            Some((101, True, 0, 365, 3)), Some((102, True, 0, 365, 2)),
            Some((103, False, 0, 292, 1)), Some((104, False, 1, 292, 1)),
            Some(BASE_ROWS), Some([(102, 1, 4, b"."), (101, 2, 4, b"..")]), None,
        ))

    def test_reads(self):
        self.compare_text(self.snapshot_source() + MOUNT + f"""
flag : List Int is {display(b"flag")}
zero : List Int is {display(b"zero")}
unknown : List Int is {display(b"unknown")}
other : List Int is {display(b"/bin/busybox")}
empty-file is contents (index, facts (attached, lookup (attached, (Some 101, flag))))
one-byte is contents (index, facts (attached, lookup (attached, (Some 101, zero))))
not-found is contents (index, facts (attached, lookup (attached, (Some 101, unknown))))
member is contents (index, facts (attached, lookup (attached, (absent, other))))
directory is contents (index, facts (attached, base-object))
(
  read-property (empty-file, (0, 9)), read-property (one-byte, (0, 9)),
  read-property (one-byte, (1, 9)), read-property (one-byte, (-1, 1)),
  read-property (not-found, (0, 9)), read-property (directory, (0, 9)),
  read-property (member, (0, 9))
)
""", LIBRARIES, MODULES, (
            f"(FileBytes (0, Empty), FileBytes (1, {display(bytes(1))}), FileBytes (1, Empty), "
            "InvalidInterval, NotProperty, NotProperty, NotProperty)"
        ))

    def test_nested_properties(self):
        # Both directories have a four-byte value under the same name.
        # Check owner selection, exact bytes and a short final interval.
        block = node() + prop(b"data") + node(b"port@2") + prop(b"\0\xff\x80\0")
        bindings = []
        sample = self.bind_bytes(1, blob(block + CLOSE + CLOSE + END, b"raw\0"), bindings)
        self.compare_text(self.snapshot_source() + MOUNT + "\n".join(bindings) + f"""
other is assign (decode {sample}, (201, 205, 20))
other-view is validate (combine ((boot, 18, 19), project (other, view)), 255)
key : List Int is {display(b"raw")}
path : List Int is {display(b"/port@2/raw")}
parent is facts (other-view, lookup (other-view, (Some 201, key)))
child is facts (other-view, lookup (other-view, (absent, base-path concat path)))
(
  parent, child, read-property (contents (other, parent), (0, 4)),
  read-property (contents (other, child), (1, 8))
)
""", LIBRARIES, MODULES, (
            "(Some (203, false, 4, 292, 1), Some (204, false, 4, 292, 1), "
            f"FileBytes (4, {display(b'data')}), FileBytes (4, {display(bytes([255, 128, 0]))}))"
        ))

    def test_inconsistent_metadata(self):
        self.compare_application(self.snapshot_source() + MOUNT + f"""
key : List Int is {display(b"zero")}
observed is facts (attached, lookup (attached, (Some 101, key)))
(
  contents (index, observed), contents (short, observed),
  contents (index, Some (104, false, 0, 292, 1)),
  contents (index, Some (104, true, 1, 292, 1)),
  contents (index, Some (104, false, 1, 292, 2))
)
""", LIBRARIES, MODULES, (Some(b"\0"), None, None, None, None))

    def test_rejected_view(self):
        # An invalid addition leaves even its well-formed prefix unavailable.
        self.compare_text(self.snapshot_source() + MOUNT + f"""
system : List Int is {display(b"sys")}
member : List Int is {display(b"/bin/busybox")}
previous is validate (Some boot, 255)
empty : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
clash is boot append (12, 3, system, true, false, 0, 365)
self-parent is assign (tree, (101, 105, 101))
a is combine ((boot, 18, 19), project (short, view))
b is combine ((boot, 4, 19), subtree)
c is combine ((boot, 18, 19), project (self-parent, view))
d is combine ((clash, 18, 19), subtree)
e is combine ((boot, 18, 19), project (index, make-view (365, -1)))
f is combine ((boot, 18, 19), Some (20, empty))
(
  lookup (validate (a, 255), (absent, member)),
  lookup (validate (b, 255), (absent, member)),
  lookup (validate (c, 255), (absent, member)),
  lookup (validate (d, 255), (absent, member)),
  lookup (validate (e, 255), (absent, member)),
  lookup (validate (f, 255), (absent, member)),
  lookup (previous, (absent, member)), lookup (previous, (absent, base-path))
)
""", LIBRARIES, MODULES, (
            "(UnavailableTree, UnavailableTree, UnavailableTree, UnavailableTree, "
            "UnavailableTree, UnavailableTree, LocalObject 5, MissingName)"
        ))

    def test_conflicting_names(self):
        # A late collision must also prevent publication of the root.
        block = node() + node(b"port@2") + prop(b"abc") + node(b"clock") + CLOSE * 3 + END
        bindings = []
        sample = self.bind_bytes(1, blob(block, b"clock\0"), bindings)
        self.compare_text(self.snapshot_source() + MOUNT + "\n".join(bindings) + f"""
ambiguous is decode {sample}
conflict is assign (ambiguous, (101, 105, 20))
attempt is combine ((boot, 18, 19), project (conflict, view))
rejected is validate (attempt, 255)
direct is firmware device-tree firmware-lookup
parts : List List Int is Empty
port : List Int is {display(b"port@2")}
key : List Int is {display(b"clock")}
(
  direct (ambiguous, (parts append port) append key),
  lookup (rejected, (absent, base-path)), facts (rejected, base-object),
  children (rejected, base-object)
)
""", LIBRARIES, MODULES, "(TreeConflict, UnavailableTree, None, None)")


if __name__ == "__main__":
    unittest.main()
