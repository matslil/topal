"""TK-DEC-715. Follow an indexed child on a scanned ext4 volume."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_directory import record, sealed_leaf
from test_ext4_directory_index import index_block
from test_ext4_extents import leaf
from test_ext4_group_child import FILE, FOLDER
from test_ext4_group_path import OPEN, OPEN_ROUTE, STAT, STAT_ROUTE, GroupPathComparison
from test_ext4_inode import GENERATION, inode_seed
from test_ext4_iteration import plan
from test_ext4_lookup import LookupComparison


CHILD = (*FOLDER[:6], 2048, *FOLDER[7:])
SEED = inode_seed(141, GENERATION)
NODE = index_block(pair=(141, 2), pointers=(1,), bounds=(), seed=SEED)
PAGE = sealed_leaf(record(75, b"sh", 1, 1012), SEED)
LEAF = """
allocated-leaf is accept (found, (waiting is false, delivered is Some (facts, 23, 25600, 1024, middle-bitmap)))
searched-leaf is accept (allocated-leaf, (waiting is false, delivered is Some (facts, 24, 103424, 1024, data-leaf)))
allocated is accept (searched-leaf, (waiting is false, delivered is Some (facts, 25, 26624, 8, middle-inodes)))
complete is accept (allocated, (waiting is false, delivered is Some (facts, 26, 30208, 256, file-data)))
"""


class Ext4IndexPath(GroupPathComparison, LookupComparison):
    def indexed(self, route, cases, extra="", *, node=NODE, page=PAGE, **changes):
        setup = self.bind_block("data-leaf", page) + LEAF
        self.delegated(route, cases, extra, stop=27, finish=setup, folder_id=CHILD,
                       child_block=node, directory_size=2048, flags=0x81000, sectors=4,
                       mapping=leaf((0, 1, 150), (1, 1, 101)), **changes)

    def test_stat(self):
        details = (STAT, 8, FILE, (0, 0, 1024, 2), (0,) * 6)
        self.indexed(STAT_ROUTE, [
            ("request folder", display(Some(STAT))),
            ("query child", plan(21, 43)),
            ("query checked", plan(22, 150)),
            ("request found", "None"),
            ("query found", plan(23, 25)),
            ("query allocated-leaf", plan(24, 101)),
            ("query searched-leaf", display(Some((REGION, (25, 26624, 8, 1024))))),
            ("query allocated", display(Some((REGION, (26, 30208, 256, 1024))))),
            ("request complete", display(Some(STAT))),
            ("path (target complete)", display(Some(b"bin/sh"))),
            ("fields answer", display(Some(details))),
            ("fields (inspect-stat ((complete, Some altered), (Some file-id, true)))", "None"),
            ("phase (descend (folder, Some (q, short-id)))", "ComponentUnavailable"),
        ], f"""
short-id is {display(FOLDER)}
answer is inspect-stat ((complete, Some q), (Some file-id, true))
""")

    def test_open_read(self):
        self.indexed(OPEN_ROUTE, [
            ("request complete", display(Some(OPEN))),
            ("backing picked", display(Some((1, FILE, FILE)))),
            ("backing (opening (complete, Some (altered, file-id)))", "None"),
            ("ask-data (read-file ((picked, call), (24, 27, 1024)))", "None"),
            ("ask-data (read-file ((picked, call), (26, 29, 1024)))", "None"),
            ("ask-data reading", plan(27, 43)),
            ("ask-data confirmed", plan(28, 151)),
            ("piece confirmed", "None"),
            ("piece offered", display(Some((FILE, 0, b"hello")))),
            ("state (after accepted)", "FileLoadComplete"),
        ], self.bind("data-head", b"helloTAIL") + """
picked is opening (complete, Some (q, file-id))
read-file is filesystems ext4 open-file-load
ask-data is filesystems ext4 file-load-request
receive is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
state is filesystems ext4 file-load-phase
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
call is Some (1, file-id, 0, 5)
reading is read-file ((picked, call), (27, 29, 1024))
confirmed is receive (reading, (waiting is false, delivered is Some (facts, 27, 44032, 1024, last-bitmap)))
payload is data-head concat (pad9 select-index (9 .. 1024))
offered is receive (confirmed, (waiting is false, delivered is Some (facts, 28, 154624, 1024, payload)))
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
accepted is take (offered, (Some (1, 0, 5), piece offered, no-window))
""")

    def test_parent(self):
        wrong = index_block(pair=(141, 11), pointers=(1,), bounds=(), seed=SEED)
        self.indexed(STAT_ROUTE, [
            ("query checked", plan(22, 150)),
            ("phase found", "ComponentUnavailable"),
            ("query found", "None"),
            ("request complete", "None"),
        ], node=wrong)

    def test_leaf_seed(self):
        wrong = sealed_leaf(record(75, b"sh", 1, 1012))
        self.indexed(STAT_ROUTE, [
            ("query allocated-leaf", plan(24, 101)),
            ("phase searched-leaf", "ComponentUnavailable"),
            ("query searched-leaf", "None"),
            ("request complete", "None"),
        ], page=wrong)


if __name__ == "__main__":
    unittest.main()
