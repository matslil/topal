"""TK-VFS-LOCAL-SEARCH-001. A local tree, link bytes and fixed search decisions."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import display
from test_namespace import TREE


BASE = f"""
make-tree is vfs namespace namespace-tree
at-root is vfs namespace cwd-root
resolve is vfs namespace cwd-resolved
after is vfs namespace cwd-state
view is vfs namespace namespace-search-view
search is vfs namespace namespace-search-file
blank : List Int is Empty
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
lib : List Int is {display(b"lib")}
usr : List Int is {display(b"usr")}
ld : List Int is {display(b"ld")}
tmp : List Int is {display(b"tmp")}
one is rows append (1, 1, blank, true, false, 0, 493)
two is one append (2, 1, lib, true, false, 0, 493)
three is two append (3, 1, usr, true, false, 0, 493)
four is three append (4, 3, lib, true, false, 0, 493)
five is four append (5, 4, ld, false, false, 64, 365)
six is five append (6, 2, ld, false, false, 31, 420)
all-rows is six append (7, 1, tmp, true, true, 0, 493)
tree is make-tree (all-rows, 8)
home is at-root tree
here is after (resolve (home, Some 2))
rights : List Int is {display([1, 2, 3, 4, 7])}
none : List (Int, List Int, List Int) is Empty
lib64 : List Int is {display(b"lib64")}
alias : List Int is {display(b"alias")}
destination : List Int is {display(b"usr/lib")}
directories is none append (1, lib64, destination)
names is directories append (4, alias, ld)
ready is view ((here, Some names), (rights, blank))
"""

FOUND = "FoundFile (5, 64, 365)"
OTHER = "FoundFile (6, 31, 420)"
UNKNOWN = "UnknownSearch"
SNAPSHOT = """
freeze is vfs namespace namespace-search-snapshot
listing is (rows is all-rows, limit is 8, cwd is Some 2, links is Some names, allowed is rights, denied is blank)
"""


class PathSearch(PublishedComparison):
    def compare_paths(self, bindings, cases):
        source, calls, expected = [], [], []
        for i, (context, path, budget, outcome) in enumerate(cases):
            key = self.bind_bytes(i, path, source)
            calls.append(f"search ({context}, ({key}, {budget}))")
            expected.append(outcome)
        body = BASE + bindings + "\n".join(source) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, VFS_LIBRARY, [TREE], "(" + ", ".join(expected) + ")", check_file=True)

    def test_follow(self):
        self.compare_paths("", [
            ("ready", b"/usr/lib/ld", 0, FOUND),
            ("ready", b"ld", 0, OTHER),
            ("ready", b"/lib64/alias", 2, FOUND),
            ("ready", b"/lib64/alias", 1, "TooManyLinks"),
        ])

    def test_components(self):
        self.compare_paths(f"""
text : List Int is {display(b"../usr/lib/alias")}
via : List Int is {display(b"via")}
absolute : List Int is {display(b"/lib64/ld")}
extra is names append (2, via, text)
extended is extra append (4, via, absolute)
both is view ((here, Some extended), (rights, blank))
""", [
            ("both", b"via", 2, FOUND),
            ("both", b"/usr/lib/via", 2, FOUND),
            ("both", b"/lib64/../lib//./ld", 1, FOUND),
            ("both", b"/lib64/alias/", 2, "DirectoryRequired"),
            ("both", b"/lib64", 1, "FoundDirectory"),
        ])

    def test_order(self):
        self.compare_paths("", [
            ("ready", b"missing/../ld", 0, "NameAbsent"),
            ("ready", b"ld/../ld", 0, "DirectoryRequired"),
            ("ready", b"../lib64/missing/..", 1, "NameAbsent"),
            ("ready", b"/../../lib/ld", 0, OTHER),
            ("ready", b"/123456789", 0, "LongComponent"),
            ("ready", b"/lib/ld\0", 0, UNKNOWN),
            ("ready", b"", 0, "NameAbsent"),
            ("ready", b"ld", -1, UNKNOWN),
        ])

    def test_search_right(self):
        self.compare_paths(f"""
parent : List Int is {display([1])}
base : List Int is {display([2])}
denied is view ((here, Some names), (parent, base))
unseen is view ((here, Some names), (parent, blank))
conflict is view ((here, Some names), (rights, base))
child is view ((here, Some names), (parent, blank append 3))
""", [
            ("denied", b"missing", 0, "DirectoryDenied"),
            ("denied", b"123456789", 0, "DirectoryDenied"),
            ("denied", b"../lib64", 1, "DirectoryDenied"),
            ("denied", b"//", 0, "FoundDirectory"),
            ("unseen", b"ld", 0, UNKNOWN),
            ("conflict", b"ld", 0, UNKNOWN),
            ("child", b"/lib64/ld", 1, "DirectoryDenied"),
        ])

    def test_inventory(self):
        # A bad unrelated row invalidates the whole view.
        self.compare_paths("""
absent : Optional List (Int, List Int, List Int) is None
unseen is view ((here, absent), (rights, blank))
clear is view ((here, Some none), (rights, blank))
conflict is view ((here, Some (names append (2, ld, ld))), (rights, blank))
twice is view ((here, Some (names append (1, lib64, ld))), (rights, blank))
foreign is view ((here, Some (names append (7, alias, ld))), (rights, blank))
file is view ((here, Some (names append (6, alias, ld))), (rights, blank))
nul is view ((here, Some (names append (2, alias, ld append 0))), (rights, blank))
empty-text is view ((here, Some (names append (2, alias, blank))), (rights, blank))
invalid is view ((here, Some (names append (2, blank append 46, ld))), (rights, blank))
""", [("clear", b"ld", 0, OTHER)] + [
            (case, b"ld", 0, UNKNOWN)
            for case in ("unseen", "conflict", "twice", "foreign", "file", "nul", "empty-text", "invalid")
        ])

    def test_loop(self):
        self.compare_paths(f"""
key : List Int is {display(b"cycle")}
broken : List Int is {display(b"broken")}
bad is names append (2, key, key)
all-names is bad append (2, broken, usr)
looped is view ((here, Some all-names), (rights, blank))
""", [
            ("looped", b"cycle", 3, "TooManyLinks"),
            ("looped", b"broken", 1, "NameAbsent"),
            ("looped", b"broken", 0, "TooManyLinks"),
            ("looped", b"/lib64/ld", 1, FOUND),
        ])

    def test_delegation(self):
        self.compare_paths(f"""
alternate is names append (1, alias, tmp)
delegated is view ((here, Some alternate), (rights, blank))
""", [
            ("delegated", b"/alias/a//../ld", 3, "OtherOwner " + display((7, b"a//../ld", 2))),
            ("delegated", b"/tmp/../lib/ld", 0, OTHER),
            ("delegated", b"/tmp/a/../../ld", 0, "OtherOwner " + display((7, b"a/../../ld", 0))),
        ])


    def test_snapshot(self):
        self.compare_paths(SNAPSHOT + """
missing : Optional Int is None
local is freeze listing
at-start is freeze (listing with (cwd is Some 1))
invalid is freeze (listing with (cwd is Some 99))
regular is freeze (listing with (cwd is Some 6))
unknown is freeze (listing with (cwd is missing))
external is freeze (listing with (cwd is Some 7))
""", [
            ("local", b"ld", 0, OTHER),
            ("local", b"/lib64/alias", 2, FOUND),
            ("external", b"a", 1, "OtherOwner " + display((7, b"a", 1))),
            ("at-start", b"usr/lib/ld", 0, FOUND),
            ("invalid", b"usr/lib/ld", 0, UNKNOWN),
            ("regular", b"usr/lib/ld", 0, UNKNOWN),
            ("unknown", b"usr/lib/ld", 0, UNKNOWN),
        ])

    def test_snapshot_checks(self):
        self.compare_paths(SNAPSHOT + """
absent : Optional List (Int, List Int, List Int) is None
no-tree is freeze (listing with (rows is rows))
no-links is freeze (listing with (links is absent))
no-limit is freeze (listing with (limit is 0))
no-rights is freeze (listing with (allowed is blank))
conflict is freeze (listing with (denied is blank append 2))
forbidden is freeze (listing with (allowed is blank, denied is blank append 2))
unlinked is freeze (listing with (links is Some none))
""", [(case, b"ld", 2, UNKNOWN)
      for case in ("no-tree", "no-links", "no-limit", "no-rights", "conflict")] + [
            ("forbidden", b"ld", 2, "DirectoryDenied"),
            ("unlinked", b"ld", 0, OTHER),
            ("unlinked", b"/lib64/alias", 2, "NameAbsent"),
        ])


if __name__ == "__main__":
    unittest.main()
