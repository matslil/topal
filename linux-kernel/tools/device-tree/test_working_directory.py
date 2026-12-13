"""TK-VFS-CWD-001 and TK-LINUX-BOOT-CWD-001 on immutable source data."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_firmware_namespace import BASE, LIBRARIES as FIRMWARE_LIBRARIES, MODULES, MOUNT
from test_namespace import BOOT, LIBRARIES, PREPARE, TREE


CWD = """
start is vfs namespace cwd-root
change is vfs namespace cwd-change
resolve is vfs namespace cwd-resolved
state is vfs namespace cwd-state
result is vfs namespace cwd-result
here is vfs namespace cwd-name
find is vfs namespace cwd-lookup
send is linux boot-namespace boot-getcwd
"""


def answers(*items):
    return "(" + ", ".join(items) + ")"


def path(name):
    return display(Some(name))


def delivered(name):
    return "CurrentName " + display((len(name) + 1, name + b"\0"))


class WorkingDirectory(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(PREPARE + CWD + body, LIBRARIES, [BOOT, TREE], answers(*expected))

    def test_change(self):
        # TOPAL-SYSTEMS-STATIC-PROCESS-CWD-001. A regular file and a
        # missing name must leave the preceding successful selection intact.
        self.compare(f"""
bin : List Int is {display(b"bin/../bin//.")}
file : List Int is {display(b"busybox")}
missing : List Int is {display(b"x/..")}
up : List Int is {display(b"../..")}
base is start initial
entered is change (base, bin)
denied is change (state entered, file)
failed is change (state denied, missing)
parent is change (state failed, up)
(
  here base, result entered, here (state entered),
  result denied, result failed, here (state failed), find (state failed, file),
  result parent, here (state parent), find (state parent, file)
)
""", path(b"/"), "LocalObject 4", path(b"/bin"), "NotDirectory",
            "MissingName", path(b"/bin"), "LocalObject 5",
            "LocalObject 3", path(b"/"), "MissingName")

    def test_resolved(self):
        # The caller supplies already resolved object identities or absence.
        self.compare("""
base is start initial
bin is resolve (base, Some 4)
missing is resolve (state bin, absent)
unknown is resolve (state missing, Some 40)
file is resolve (state unknown, Some 5)
parent is resolve (state file, Some 3)
(
  result bin, result missing, here (state missing),
  result unknown, here (state unknown), result file, here (state file),
  result parent, here (state parent), here (state bin)
)
""", "LocalObject 4", "InvalidBase", path(b"/bin"), "InvalidBase", path(b"/bin"),
            "NotDirectory", path(b"/bin"), "LocalObject 3", path(b"/"), path(b"/bin"))

    def test_delegation(self):
        self.compare(f"""
tmp : List Int is {display(b"/tmp")}
child : List Int is {display(b"x//../bin")}
up : List Int is {display(b"..")}
absolute : List Int is {display(b"/bin")}
chosen is change (start mounted, tmp)
pending is change (state chosen, child)
after is state pending
(
  result chosen, result pending, here after, find (after, up),
  here (state (change (after, absolute))), here (state (change (after, up))),
  here (state (resolve (start mounted, Some 6)))
)
""", "ExternalDirectory 6", "ExternalPath " + display((6, b"x//../bin")),
            path(b"/tmp"), "LocalObject 3", path(b"/bin"), path(b"/"), path(b"/tmp"))

    def test_unavailable(self):
        self.compare(f"""
none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
bad is start (make-tree (none, 255))
absolute : List Int is {display(b"/bin")}
first-change is change (bad, absolute)
second-change is resolve (state first-change, Some 3)
name is here (state second-change)
(
  here bad, find (bad, absolute), result first-change,
  result second-change, name, send (name, (2, Some 2))
)
""", "None", "UnavailableTree", "UnavailableTree", "UnavailableTree", "None", "NameUnavailable")

    def test_bytes(self):
        # Root, parent, child and sibling order deliberately differ from inode order.
        self.compare(f"""
none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
empty : List Int is Empty
leaf : List Int is {display(bytes([255, 254]))}
sub : List Int is {display(b"sub")}
top is none append (91, 91, empty, true, false, 0, 365)
dirs is top append (80, 91, sub, true, false, 0, 365)
nested is dirs append (14, 80, leaf, true, false, 0, 365)
other is nested append (7, 91, leaf, true, false, 0, 365)
base is start (make-tree (other, 255))
name is here (state (resolve (base, Some 14)))
sibling is change (base, leaf)
(
  name, send (name, (7, Some 8)), send (name, (8, Some 8)),
  result sibling, here (state sibling), here base
)
""", path(b"/sub/\xff\xfe"), "NameTooLarge", delivered(b"/sub/\xff\xfe"), "LocalObject 7",
            path(b"/\xff\xfe"), path(b"/"))

    def test_system_tree(self):
        nested = BASE + b"/port@2"
        size = len(nested) + 1
        self.compare_text(self.snapshot_source() + MOUNT + CWD + f"""
port : List Int is {display(b"port@2")}
key : List Int is {display(b"../flag")}
parent is change (start attached, base-path)
child is change (state parent, port)
flag is change (state child, key)
name is here (state flag)
(
  result parent, result child, result flag, find (state flag, key),
  send (name, ({size}, Some {size})), here (state parent)
)
""", FIRMWARE_LIBRARIES, MODULES, answers(
            "LocalObject 101", "LocalObject 102", "NotDirectory", "LocalObject 103",
            delivered(nested), path(BASE),
        ))

    def test_delivery(self):
        self.compare("""
base is start initial
bin is state (resolve (base, Some 4))
name is here bin
(
  send (here base, (2, Some 2)),
  send (name, (4, absent)), send (name, (4, Some 5)),
  send (name, (5, absent)), send (name, (5, Some 4)), send (name, (6, Some 6)),
  send (name, (5, Some 5)), send (name, (18446744073709551615, Some 5)),
  here bin
)
""", delivered(b"/"), "NameTooLarge", "NameTooLarge", "NameRefused",
            "NameRefused", "NameRefused", delivered(b"/bin"), delivered(b"/bin"), path(b"/bin"))


if __name__ == "__main__":
    unittest.main()
