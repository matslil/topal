"""TK-VFS-NAMESPACE-001. Pure paths in the prepared Topal namespace."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


TREE = KERNEL / "kernel/vfs/namespace.t"
BOOT = KERNEL / "kernel/linux/boot-namespace.t"
LIBRARIES = LINUX_LIBRARY + VFS_LIBRARY

PREPARE = """
objects is linux boot-namespace boot-objects
make-tree is vfs namespace namespace-tree
lookup is vfs namespace namespace-lookup
observe is vfs namespace namespace-object
absent : Optional Int is None
initial is make-tree (objects (2024544, false), 255)
mounted is make-tree (objects (2024544, true), 255)
"""

OBSERVE = """
facts is vfs namespace namespace-metadata
children is vfs namespace namespace-children
stat is linux boot-namespace boot-metadata
entries is linux boot-namespace boot-dirents
"""

ROOT_ROWS = [(3, 1, 4, b"."), (3, 2, 4, b".."), (4, 3, 4, b"bin")]
EXTENDED_ROWS = [*ROOT_ROWS, (6, 4, 4, b"tmp")]
BIN_ROWS = [(4, 1, 4, b"."), (3, 2, 4, b".."), (5, 3, 8, b"busybox")]


class Namespace(PublishedComparison):
    def test_components(self):
        # TOPAL-SYSTEMS-STATIC-PROCESS-PATH-LOOKUP-001.
        self.compare_text(PREPARE + f"""
absolute : List Int is {display(b"/bin/../bin//./busybox")}
relative : List Int is {display(b"busybox")}
parent : List Int is {display(b"..")}
(
  lookup (initial, (absent, absolute)),
  lookup (initial, (Some 4, relative)),
  lookup (initial, (Some 3, relative)),
  lookup (initial, (Some 4, parent)),
  lookup (initial, (Some 3, parent)),
  lookup (initial, (Some 5, parent)),
  lookup (initial, (absent, relative)),
  observe (initial, Some 5)
)
""", LIBRARIES, [BOOT, TREE], (
            "(LocalObject 5, LocalObject 5, MissingName, LocalObject 3, LocalObject 3, "
            "NotDirectory, InvalidBase, LocalObject 5)"
        ))


    def test_delegation(self):
        # A regular child of /tmp might be missing or be a file. Walking
        # its parent in advance would silently skip that lookup.
        self.compare_text(PREPARE + OBSERVE + f"""
tmp : List Int is {display(b"/tmp")}
key : List Int is {display(b"/tmp//./a//../bin/")}
up : List Int is {display(b"../bin")}
child : List Int is {display(b"child")}
dot : List Int is {display(b"./")}
owner is lookup (mounted, (absent, tmp))
(
  lookup (initial, (absent, tmp)), owner, observe (mounted, Some 6),
  lookup (mounted, (Some 6, dot)), lookup (mounted, (Some 6, up)),
  lookup (mounted, (absent, key)), lookup (mounted, (Some 6, child)),
  stat (facts (mounted, owner)), entries (children (mounted, owner))
)
""", LIBRARIES, [BOOT, TREE], (
            "(MissingName, ExternalDirectory 6, ExternalDirectory 6, ExternalDirectory 6, "
            f"LocalObject 4, ExternalPath (6, {display(b'a//../bin/')}), "
            f"ExternalPath (6, {display(b'child')}), None, None)"
        ))

    def test_name_errors(self):
        cases = [
            (None, b"", "MissingName"), (None, b".", "InvalidBase"),
            (999, b"bin", "InvalidBase"), (5, b"/", "LocalObject 3"),
            (999, b"////", "LocalObject 3"), (4, b"../../..", "LocalObject 3"),
            (4, b"./busybox", "LocalObject 5"), (5, b".", "NotDirectory"),
            (4, b"busybox/", "NotDirectory"), (4, b"busybox/..", "NotDirectory"),
            (3, b"bin/busybox/.", "NotDirectory"), (3, b"bin/busybox/a", "NotDirectory"),
            (3, b"absent/..", "MissingName"), (3, b"bin\0/tmp", "InvalidNameBytes"),
            (3, b"Bin", "MissingName"), (3, b"binx", "MissingName"),
        ]
        lines, calls, expected = [], [], []
        for i, (base, name, answer) in enumerate(cases):
            key = self.bind_bytes(i, name, lines)
            origin = "absent" if base is None else display(Some(base))
            calls.append(f"lookup (mounted, ({origin}, {key}))")
            expected.append(answer)
        body = "\n".join([*lines, "(" + ",\n ".join(calls) + ")", ""])
        self.compare_text(PREPARE + body, LIBRARIES, [BOOT, TREE],
                          "(" + ", ".join(expected) + ")")

    def test_component_limits(self):
        # An exact 255-byte name, including a non-UTF-8 byte, is valid.
        # The first lookup error survives an overlong later component.
        bindings = []
        name = b"\xff" + b"x" * 254
        key = self.bind_bytes(0, name, bindings)
        self.compare_text(PREPARE + OBSERVE + "\n".join(bindings) + f"""
over is {key} append 120
bad : List Int is {display(b"missing/")}
file : List Int is {display(b"bin/busybox/")}
rows is (objects (2024544, false)) append (20, 3, {key}, false, false, 17, 420)
tree is make-tree (rows, 255)
smaller is make-tree (rows, 254)
found is lookup (tree, (Some 3, {key}))
(
  found, stat (facts (tree, found)), lookup (tree, (Some 3, over)),
  lookup (tree, (Some 3, bad concat over)), lookup (tree, (Some 3, file concat over)),
  lookup (tree, (absent, over)), lookup (smaller, (Some 3, {key})),
  lookup (tree, (Some 3, {key} append -1)), lookup (tree, (Some 3, {key} append 256))
)
""", LIBRARIES, [BOOT, TREE], (
            f"(LocalObject 20, Some (1, 20, {0o100644}, 1, 0, 0, 17), ComponentTooLong, "
            "MissingName, NotDirectory, InvalidBase, UnavailableTree, InvalidNameBytes, InvalidNameBytes)"
        ))

    def test_invalid_tree(self):
        # Reject the entire snapshot even when only the last entry is
        # invalid and the requested object precedes it.
        bad = [
            "none", "none append (0, 0, empty, true, false, 0, 0)",
            "none append (1, 2, empty, true, false, 0, 0)",
            "none append (1, 1, empty, false, false, 0, 0)",
            "none append (1, 1, empty, true, true, 0, 0)",
            "none append (1, 1, key, true, false, 0, 0)",
            "objects (-1, false)",
            *[f"rows append ({fields})" for fields in [
                "4, 3, key, false, false, 1, 0", "7, 3, bin, false, false, 1, 0",
                "7, 7, key, true, false, 0, 0", "7, 8, key, true, false, 0, 0",
                "7, 5, key, false, false, 1, 0", "7, 6, key, false, false, 1, 0",
                "7, 3, empty, true, false, 0, 0", "7, 3, dot, true, false, 0, 0",
                "7, 3, dot append 46, false, false, 0, 0",
                "7, 3, key append 47, false, false, 0, 0",
                "7, 3, key append 0, false, false, 0, 0",
                "7, 3, key append 256, false, false, 0, 0",
                "7, 3, key, true, false, 1, 0", "7, 3, key, false, true, 1, 0",
                "7, 3, key, false, false, 1, -1", "7, 3, key, false, false, 1, 4096",
            ]],
        ]
        inputs = [f"make-tree ({item}, 255)" for item in bad] + ["make-tree (rows, 0)"]
        calls = [f"lookup ({tree}, (absent, top))" for tree in inputs]
        self.compare_text(PREPARE + """
none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
empty : List Int is Empty
key is empty append 97
top is empty append 47
dot is empty append 46
bin : List Int is Entry (98, Entry (105, Entry (110, Empty)))
rows is objects (1, true)
(""" + ",\n ".join(calls) + ")\n", LIBRARIES, [BOOT, TREE],
                          "(" + ", ".join(["UnavailableTree"] * len(calls)) + ")")

    def test_nonstandard_tree(self):
        # Neither the root number nor the spelling of an applet may drive
        # the walk. The same child name is legal under distinct parents.
        self.compare_application(PREPARE + OBSERVE + f"""
none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
empty : List Int is Empty
key is empty append 107
sub : List Int is {display(b"sub")}
path : List Int is {display(b"/sub/k")}
root-row is none append (91, 91, empty, true, false, 0, 365)
dirs is root-row append (14, 91, sub, true, false, 0, 320)
first is dirs append (82, 91, key, false, false, 7, 256)
tree is make-tree (first append (27, 14, key, false, false, 11, 288), 255)
(
  stat (facts (tree, lookup (tree, (Some 91, key)))),
  stat (facts (tree, lookup (tree, (absent, path)))),
  entries (children (tree, observe (tree, Some 14))),
  entries (children (tree, observe (tree, Some 91)))
)
""", LIBRARIES, [BOOT, TREE], (
            Some((1, 82, 0o100400, 1, 0, 0, 7)), Some((1, 27, 0o100440, 1, 0, 0, 11)),
            Some([(14, 1, 4, b"."), (91, 2, 4, b".."), (27, 3, 8, b"k")]),
            Some([(91, 1, 4, b"."), (91, 2, 4, b".."), (14, 3, 4, b"sub"), (82, 4, 8, b"k")]),
        ))

    def test_metadata(self):
        # TOPAL-SYSTEMS-STATIC-PROCESS-PATH-METADATA-001. Both identity
        # sources must select the very same file facts, even at size zero.
        original = Some((1, 3, 0o40755, 3, 0, 0, 0))
        extended = Some((1, 3, 0o40755, 4, 0, 0, 0))
        directory = Some((1, 4, 0o40755, 2, 0, 0, 0))
        regular = Some((1, 5, 0o100755, 1, 0, 0, 2024544))
        self.compare_application(PREPARE + OBSERVE + f"""
bin-name : List Int is {display(b"/bin")}
file-name : List Int is {display(b"/bin/busybox")}
parent : List Int is {display(b"..")}
empty-file is make-tree (objects (0, false), 255)
(
  stat (facts (initial, lookup (initial, (Some 4, parent)))),
  stat (facts (initial, observe (initial, Some 3))),
  stat (facts (mounted, lookup (mounted, (Some 4, parent)))),
  stat (facts (mounted, observe (mounted, Some 3))),
  stat (facts (mounted, lookup (mounted, (absent, bin-name)))),
  stat (facts (mounted, observe (mounted, Some 4))),
  stat (facts (mounted, lookup (mounted, (absent, file-name)))),
  stat (facts (mounted, observe (mounted, Some 5))),
  stat (facts (empty-file, lookup (empty-file, (absent, file-name)))),
  stat (facts (initial, observe (initial, Some 9))),
  stat (facts (initial, observe (initial, absent)))
)
""", LIBRARIES, [BOOT, TREE], (
            original, original, extended, extended, directory, directory,
            regular, regular, Some((1, 5, 0o100755, 1, 0, 0, 0)), None, None,
        ))

    def test_listing(self):
        self.compare_application(PREPARE + OBSERVE + f"""
top : List Int is {display(b"/")}
bin-name : List Int is {display(b"/bin/")}
(
  entries (children (initial, lookup (initial, (absent, top)))),
  entries (children (mounted, lookup (mounted, (absent, top)))),
  entries (children (initial, lookup (initial, (absent, bin-name)))),
  entries (children (mounted, observe (mounted, Some 4))),
  entries (children (mounted, observe (mounted, Some 5))),
  entries (children (mounted, observe (mounted, Some 6))),
  entries (children (mounted, observe (mounted, absent)))
)
""", LIBRARIES, [BOOT, TREE], (
            Some(ROOT_ROWS), Some(EXTENDED_ROWS), Some(BIN_ROWS), Some(BIN_ROWS),
            None, None, None,
        ))


if __name__ == "__main__":
    unittest.main()
