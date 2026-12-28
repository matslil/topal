"""TK-DEC-719. Follow an indexed child to a synthetic x86-64 stat receipt."""

import unittest

from published_directory import VFS_LIBRARY
from test_boot_stat import STAT as STAT_MODULE
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_group_child import FILE, FOLDER
from test_ext4_group_path import STAT, STAT_ROUTE, GroupPathComparison
from test_ext4_indirect_directory import interior, root
from test_ext4_inode import GENERATION, inode_seed
from test_ext4_iteration import plan
from test_ext4_lookup import LookupComparison
from test_immutable_file import FILE as FILE_MODULE
from test_mounted_stat import packed


CHILD = (*FOLDER[:6], 3072, *FOLDER[7:])
SEED = inode_seed(141, GENERATION)
TOP = root((2,), (), pair=(141, 2), seed=SEED)
PAGE = sealed_leaf(record(75, b"sh", 1, 1012), SEED)
NODE = interior((1,), (), seed=SEED)
FINISH = """
leaf-map is accept (found, (waiting is false, delivered is Some (facts, 23, 25600, 1024, middle-bitmap)))
hit is accept (leaf-map, (waiting is false, delivered is Some (facts, 24, 103424, 1024, data-leaf)))
node-map is accept (hit, (waiting is false, delivered is Some (facts, 25, 44032, 1024, last-bitmap)))
verified is accept (node-map, (waiting is false, delivered is Some (facts, 26, 155648, 1024, interior)))
allocated is accept (verified, (waiting is false, delivered is Some (facts, 27, 26624, 8, middle-inodes)))
complete is accept (allocated, (waiting is false, delivered is Some (facts, 28, 30208, 256, file-data)))
"""


class Ext4IndirectStat(GroupPathComparison, LookupComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        sources = [*modules, FILE_MODULE, STAT_MODULE]
        super().compare_text(body, libraries + VFS_LIBRARY, sources, answer, check_file=check_file)

    def test_delivery(self):
        header = (0x12345678, 75, 0o100555, 2, 0, 0, 5, 1024, 2)
        times = (0,) * 6
        expected = packed(header, times)
        self.assertEqual(len(expected), 144)
        setup = (self.bind_block("data-leaf", PAGE) + self.bind_block("interior", NODE)
                 + FINISH + self.bind("receipt", expected))
        self.delegated(STAT_ROUTE, [
            ("query checked", plan(22, 150)),
            ("query leaf-map", plan(24, 101)),
            ("request hit", "None"),
            ("query hit", plan(25, 43)),
            ("query node-map", plan(26, 152)),
            ("query verified", display(Some((REGION, (27, 26624, 8, 1024))))),
            ("request complete", display(Some(STAT))),
            ("path (target complete)", display(Some(b"bin/sh"))),
            ("attributes", display(Some((header, times)))),
            ("wrong-path", "None"),
            ("offer staged", display(Some(expected))),
            ("confirmed number", "Some 0"),
            ("confirmed bytes", display(Some(expected))),
            ("short number", "Some -14"),
            ("short bytes", "None"),
            ("changed number", "None"),
            ("changed bytes", "None"),
        ], """
answer is inspect-stat ((complete, Some q), (Some file-id, true))
details is fields answer
confirm is vfs immutable-file range-path-stat
attributes is confirm (details, Some (q, 8, file-id, 305419896, 0, 0))
wrong-path is confirm (details, Some (altered, 8, file-id, 305419896, 0, 0))
failure is stat-error (answer, (-2, -20))
prepare is vfs stat boot-prepare-mounted-stat
offer is vfs stat boot-stat-transfer
deliver is vfs stat boot-finish-stat
staged is prepare ((failure, attributes), Some 144)
confirmed is deliver (staged, Some receipt)
no-copy : Optional List Int is None
short is deliver (prepare ((failure, attributes), Some 143), no-copy)
changed is deliver (staged, Some ((receipt select-index (0 .. 143)) append 1))
""", stop=29, finish=setup, folder_id=CHILD, child_block=TOP,
                       directory_size=3072, flags=0x81000, sectors=6, extra_last=(152,),
                       mapping=leaf((0, 1, 150), (1, 1, 101), (2, 1, 152)))


if __name__ == "__main__":
    unittest.main()
