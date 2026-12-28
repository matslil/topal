"""TK-EXT4-PATH-001. Resolve synthetic delegated suffixes as byte lists."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import CHILD, directory
from test_ext4_directory import DirectoryComparison
from test_ext4_extents import leaf
from test_ext4_follow import PAIR, checked_page, page
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_lookup import MEMBERS, ONE, LookupComparison, request
from test_ext4_walk import VERSION as CHILD_VIEW


def route(tail):
    return display(Some((7, 9, False, True, 40, tail)))


PATH = """
route is filesystems ext4-directory open-route
first-name is filesystems ext4-directory relative-name
next-name is filesystems ext4-directory next-name
empty : List Int is Empty
"""


class Ext4Path(DirectoryComparison):
    show_stages = True

    def test_components(self):
        setup = (self.bind("full", b"usr///bin//sh/") + self.bind("parent", b"usr")
                 + self.bind("bin", b"usr/bin") + self.bind("shell", b"usr/bin/sh")
                 + self.bind("ordinary", b"usr/bin/sh/") + self.bind("other", b"usr/lib")
                 + self.bind("partial", b"usr/bi") + self.bind("short", b"usr/bin/sh") + PATH)
        self.compare_directory([
            ("route ((empty, Some q), q)", route(b"usr///bin//sh/")),
            ("route ((parent, Some q), q)", route(b"///bin//sh/")),
            ("route ((bin, Some q), q)", route(b"//sh/")),
            ("route ((shell, Some q), q)", route(b"/")),
            ("route ((shell, Some exact), exact)", route(b"")),
            ("route ((partial, Some q), q)", "None"),
            ("route ((other, Some q), q)", "None"),
            ("route ((shell, Some q), changed)", "None"),
            ("route ((shell, Some shorter), shorter)", "None"),
        ], setup + """
q is (7, Some full, 9, false, false, true, 40)
exact is (7, Some short, 9, false, false, true, 40)
changed is (7, Some ordinary, 9, false, false, true, 40)
shorter is (7, Some bin, 9, false, false, true, 40)
""")

    def test_refusals(self):
        setup = self.bind("key", b"sh") + PATH
        checks = []
        for i, expression in enumerate(("empty", "key prepend 47", "key append 0",
                                        "key append 256", "key append (-1)", "key")):
            setup += f"q{i} is (7, Some ({expression}), 9, false, false, true, 40)\n"
            checks.append((f"route ((key, Some q{i}), q{i})", "None" if i < 5 else route(b"")))
        self.compare_directory(checks, setup)

    def test_next(self):
        setup = PATH
        checks = []
        for i, (text, name) in enumerate((
            (b"bin//sh", b"bin"), (b"///bin/sh", b"bin"), (b"/x\xff/", b"x\xff"),
            (b"/bin/..", b"bin"), (b"../bin", None), (b".", None), (b"///", None),
            (b"sh", b"sh"), (b"", None), (b"bad\0name", None),
        )):
            setup += self.bind(f"name{i}", text)
            expected = "None" if name is None else display(Some(name))
            checks.append((f"next-name name{i}", expected))
            checks.append((f"first-name name{i}", "None" if text.startswith(b"/") else expected))
        self.compare_directory(checks, setup)


ROOT_VIEW = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
BEGIN = f"""
start is filesystems ext4 open-root
child-search is filesystems ext4 open-child
ask is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
failed? is filesystems ext4 root-walk-failed?
found? is filesystems ext4 member-found?
result is filesystems ext4 search-result
inspect-target is filesystems ext4 member-target
slot is filesystems ext4 member-read
root-id is {display(ROOT_VIEW)}
version is {display(CHILD_VIEW)}
q is (7, Some path, 9, false, false, false, 0)
grant is Some (q, root-id)
"""
START = """
pending is start (entry, (Some q, grant))
""" + PAIR + page("complete", "pending", 15, 25600, "first") + """
folder is inspect-target ((result complete, 17, 256), Some (facts, 17, 10752, 256, folder-data))
"""


class DirectoryPath(LookupComparison):
    show_stages = True

    def mounted(self, cases, extra="", *, path=b"bin//shell", compatible=0x3C):
        self.root_entry(cases, bits=MEMBERS, prefix=marked(USED | {27}), compatible=compatible,
                        extra=self.bind("path", path) + BEGIN + extra)

    def child(self, cases, extra="", **options):
        item = inode(CHILD, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        source = self.bind("folder-data", item) + self.bind_block("first", ONE)
        self.mounted(cases, source + START + extra, **options)


class Ext4DirectoryPath(DirectoryPath):
    def test_root(self):
        self.mounted([
            ("filesystems ext4 inode-allocated? (observed, 2)", "Some true"),
            ("filesystems ext4 root-read (observed, (14, 256))", request(2, 14)),
            ("filesystems ext4 inode-summary record",
             display(Some((4, 0o40755, 2, 1024, 0x80000, GENERATION)))),
            ("failed? (filesystems ext4 root-search (entry, name))", "false"),
            ("filesystems ext4 root-view entry", display(Some(ROOT_VIEW))),
            ("failed? (start (entry, (Some q, wrong)))", "true"),
            ("failed? (start (entry, (Some q, old)))", "true"),
            ("failed? (start (entry, (Some q, missing)))", "true"),
            ("ask (pending, (14, 1024))", "None"),
            ("ask (pending, (15, 1024))", plan(15, 3)),
        ], self.bind("other", b"bin/shell") + self.bind("name", b"bin") + """
record is filesystems ext4 allocated-inode ((observed, 2, 14, 256), Some (facts, 14, 8448, 256, item))
missing : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
wrong is Some ((7, Some other, 9, false, false, false, 0), root-id)
old is Some (q, version)
pending is start (entry, (Some q, grant))
""")

    def test_descend(self):
        self.child([
            ("slot (result complete, (17, 256))", request(11, 17)),
            ("filesystems ext4 target-path folder", display(Some(b"bin"))),
            ("ask (next, (17, 1024))", "None"),
            ("found? (result answered)", "Some true"),
            ("slot (result answered, (20, 256))", request(13, 20)),
        ], self.bind_block("child-data", directory()) + """
next is child-search (folder, (Some q, Some (q, version)))
""" + checked_page("answered", "next", 18, 27648, "child-data"))

    def test_directory_grant(self):
        # A grant for the first directory cannot be used for the second.
        self.child([
            ("refusals", display([True] * 4 + [False])),
        ], self.bind("short-name", b"bin/") + self.bind("long-name", b"binary/sh") + """
different is Some ((7, Some path, 9, false, false, true, 0), version)
short is (7, Some short-name, 9, false, false, true, 0)
longer is (7, Some long-name, 9, false, false, true, 0)
inputs : List (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))) is Empty
wrong is inputs append (Some q, grant) append (Some q, different)
names is wrong append (Some short, Some (short, version)) append (Some longer, Some (longer, version))
all is names append (Some q, Some (q, version))
initial : List Boolean is Empty
refusals is all fold initial { seen, pair } seen append (failed? (child-search (folder, pair)))
""")


if __name__ == "__main__":
    unittest.main()
