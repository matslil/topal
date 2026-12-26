"""TK-EXT4-PROGRAM-ATTACH-001. Match the retained key before pairing reads."""

import unittest

from test_device_tree import display
from test_ext4_blocks import USED, marked
from test_ext4_component_continue import ROOT
from test_ext4_component_load import PAGE
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import VIEW
from test_ext4_iteration import plan
from test_ext4_lookup import MEMBERS, ONE
from test_ext4_storage import DELIVERY, START, STORAGE, StorageComparison, refusals


class Ext4ProgramAttach(StorageComparison):
    def test_selection(self):
        # Two private descriptions of inode 13. The original spelling
        # is deliberately different from the final delegated name.
        data = inode(13, mode=0o100555, size=120, sectors=2, mapping=leaf((0, 1, 30)))
        setup = (self.bind_block("first", ONE) + self.bind("data", data)
                 + self.bind("path", b"shell") + self.bind("spelling", b"/tmp/link")
                 + self.numbered_block() + f"""
q is (7, path, true, 39)
root-id is {display(ROOT)}
file-id is {display(VIEW)}
source is Some (101, 41, spelling)
requested is Some (source, 40, q)
initial is filesystems ext4 program-search-begin ((entry, requested), (Some (q, root-id), (15, 18, 1024)))
accept is filesystems ext4 program-search-return
mask is (waiting is false, delivered is Some (facts, 15, 3072, 1024, bitmap))
""" + PAGE + """
selected is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
complete is filesystems ext4 program-search-load selected
""" + STORAGE + START + DELIVERY + """
attach is filesystems ext4 program-search-attach
reader is Some (source, q, 101, 42, file-id)
key is Some (101, 41, spelling, 101, 120, 365, 42)
grant is (confirmed is Some (101, 42, file-id), stable is true, first is 25, stop is 27, capacity is 1024)
peer is (selected, requested, reader, grant)
joined is attach ((resumed, key), peer)
different is store (provider, (103, 21, 25, 1024))
changed is store (program (complete, (Some (q, 40, file-id), true)), (101, 21, 25, 1024))
missing : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
absent : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
next-peer is later with (ticket is Some (4, 101, 42, 64, 56))
peer-window is Some (42, file-id, 64, 56)
""")
        # Change only one field at a time. The unchanged search, grant
        # and provider would still be accepted by independent acquisition.
        setup += """
empty-keys : List (Int, Int, List Int, Int, Int, Int, Int) is Empty
sources is empty-keys append (103, 41, spelling, 101, 120, 365, 42) append (101, 40, spelling, 101, 120, 365, 42)
names is sources append (101, 41, path, 101, 120, 365, 42) append (101, 41, spelling, 102, 120, 365, 42)
views is names append (101, 41, spelling, 101, 119, 365, 42) append (101, 41, spelling, 101, 120, 493, 42)
changes is views append (101, 41, spelling, 101, 120, 365, 43) append (101, 41, spelling, 101, 120, 365, 42)
answers : List Boolean is Empty
refused is changes fold answers { seen, k } seen append (absent? (attach ((resumed, Some k), peer)))
"""
        self.root_entry([
            ("absent? joined", "false"),
            ("refused", display([True] * 7 + [False])),
            ("select-block (load (start-read (joined, (later, tail-window))))", plan(23, 3)),
            ("select-block (load (start-read (joined, (next-peer, peer-window))))", plan(25, 3)),
            *refusals(
                "attach ((resumed, missing), peer)",
                "attach ((reading, key), peer)",
                "attach ((different, key), peer)",
                "attach ((changed, key), peer)",
                "attach ((joined, key), peer)",
                "attach ((resumed, key), (searched, requested, reader, grant))",
                "attach ((resumed, key), (selected, Some (source, 39, q), reader, grant))",
                "attach ((resumed, key), (selected, requested, absent, grant))",
                "attach ((resumed, key), (selected, requested, reader, grant with (stable is false)))",
                "attach ((resumed, key), (selected, requested, reader, grant with (first is 21)))",
            ),
        ], bits=MEMBERS, prefix=marked(USED | {30}), extra=setup)


if __name__ == "__main__":
    unittest.main()
