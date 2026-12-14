"""TK-EXT4-LINK-001. A delegated readlink on an invented mount."""

import unittest

from published_directory import VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_descent import directory
from test_ext4_inode import GENERATION
from test_ext4_link import link_inode
from test_ext4_search import SearchComparison


TEXT = b"../lib/tool"
VERSION = (*REGION[:4], 13, GENERATION, len(TEXT), 0o777, 1)
KEY = b"shell"
NESTED = b"bin/shell"
WORDS = KERNEL / "kernel/arch/x86_64/vfs/descriptor-arguments.t"
TREE = KERNEL / "kernel/vfs/namespace.t"

LINK = f"""
observe-link is filesystems ext4 member-link
identity is filesystems ext4 link-view
answer is filesystems ext4 link-reply
source is observe-link object
version is {display(VERSION)}
authority is Some (7, key, version)
"""


class Ext4LinkReply(SearchComparison):
    def at_root(self, cases, extra="", *, item=None):
        source = self.bind("record", link_inode(TEXT) if item is None else item)
        source += self.bind("key", KEY) + """
inspect-target is filesystems ext4 member-target
object is inspect-target ((match-name read-one, 17, 256), Some (facts, 17, 11264, 256, record))
""" + LINK + """
request is Some (7, key, 0, 3)
offered? is fn (response : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int))) -> Boolean
  response
    None then false
    Some reply then true
empty : List Boolean is Empty
"""
        self.search(cases, source + extra, name=KEY)

    def test_text(self):
        # A regular-file hint cannot override the symbolic link mode.
        self.at_root([
            ("identity source", display(Some((KEY, VERSION)))),
            ("filesystems ext4 member-view object", "None"),
            ("filesystems ext4 directory-view object", "None"),
            ("answer (source, (authority, request))",
             display(Some(((7, KEY, 0, 3), 0, Some(TEXT), None)))),
        ])

    def test_malformed(self):
        # This inode is checksummed, but the first zero comes too soon.
        self.at_root([
            ("filesystems ext4 target-path object", display(Some(KEY))),
            ("identity source", "None"),
            ("answer (source, (authority, request))", "None"),
        ], item=link_inode(b"bad\0payload"))

    def test_binding(self):
        old = (*VERSION[:5], GENERATION + 1, *VERSION[6:])
        self.at_root([
            ("answers", display([False] * 9 + [True])),
        ], self.bind("alias", b"alt") + f"""
old is Some (7, key, {display(old)})
no-grant : Optional (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
no-request : Optional (Int, List Int, Int, Int) is None
inputs : List (Optional (Int, List Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), Optional (Int, List Int, Int, Int)) is Empty
missing is inputs append (no-grant, request) append (authority, no-request)
stale is missing append (old, request) append (Some (7, alias, version), request)
wrong-name is stale append (Some (7, alias, version), Some (7, alias, 0, 3))
wrong-mount is wrong-name append (authority, Some (8, key, 0, 3))
invalid is wrong-mount append (Some (0, key, version), Some (0, key, 0, 3))
bad-counts is invalid append (authority, Some (7, key, -1, 3)) append (authority, Some (7, key, 0, 0))
control is bad-counts append (authority, request)
answers is control fold empty {{ results, pair }} results append (offered? (answer (source, pair)))
""")

    def test_version(self):
        # Change only one grant field at a time. Keep the requested
        # mount and exact suffix identical, including the final control.
        versions = [(*VERSION[:i], value + 1, *VERSION[i + 1:])
                    for i, value in enumerate(VERSION)]
        self.at_root([
            ("answers", display([False] * len(versions) + [True])),
        ], f"""
versions : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is {display(versions)}
control is versions append version
answers is control fold empty {{ results, v }} results append (offered? (answer (source, (Some (7, key, v), request))))
""")


class Ext4LinkTransfer(SearchComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, WORDS, TREE],
                             answer, check_file=check_file)

    def transferred(self, cases, extra=""):
        source = (self.bind("record", link_inode(TEXT)) + self.bind("key", NESTED)
                  + self.bind("mount", b"disk") + self.bind("path", b"/disk/bin/shell")
                  + self.bind("clipped", TEXT[:6]) + """
object is inspect-target ((file, 20, 256), Some (facts, 20, 11264, 256, record))
""" + LINK + """
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
empty : List Int is Empty
base is rows append (1, 1, empty, true, false, 0, 493)
entries is base append (7, 1, mount, true, true, 0, 493)
tree is vfs namespace namespace-tree (entries, 255)
no-link : Optional (Int, List Int, List Int, Int, List Int) is None
mounted is vfs namespace namespace-link-view (tree, no-link)
absent : Optional Int is None
size is vfs descriptor-arguments decode-link-size
errors is vfs descriptor-arguments link-read-errors
prepare is vfs namespace namespace-link-request
handoff is vfs namespace namespace-link-delegation
resume is vfs namespace namespace-resume-link
payload is vfs namespace namespace-link-payload
finish is vfs namespace namespace-link-complete
number is vfs namespace namespace-link-number
codes is errors ()
permit is Some (7, key, true)
requested is prepare ((mounted, absent, path append 0), (4096, size 4294967302, 0))
reply is answer (source, (authority, handoff requested))
returned is resume (requested, reply)
""")
        self.child(cases, source + extra, data=directory())

    def test_copy(self):
        self.transferred([
            ("handoff requested", display(Some((7, NESTED, 0, 6)))),
            ("identity source", display(Some((NESTED, VERSION)))),
            ("payload (returned, permit)", display(Some(TEXT[:6]))),
            ("number (finish (returned, (permit, Some clipped, false)), codes)", "Some 6"),
        ])

    def test_delivery(self):
        self.transferred([
            ("payload (returned, denied)", "None"),
            ("payload (returned, wrong-key)", "None"),
            ("number (finish (returned, (permit, Some other, false)), codes)", "None"),
            ("number (finish (returned, (permit, Some clipped, true)), codes)", "None"),
            ("number (finish (returned, (permit, no-bytes, true)), codes)", "Some -14"),
        ], self.bind("other", b"../bin") + """
denied is Some (7, key, false)
wrong-key is Some (7, shell, true)
no-bytes : Optional List Int is None
""")


if __name__ == "__main__":
    unittest.main()
