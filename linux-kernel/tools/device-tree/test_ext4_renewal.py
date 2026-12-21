"""TK-EXT4-PROGRAM-RENEW-001. Replace an idle file's ticket interval."""

import unittest

from test_device_tree import display
from test_ext4_iteration import plan
from test_ext4_storage import START, STORAGE, STORAGE_SOURCE, refusals
from test_ext4_storage_pair import PAIR, RootFileComparison


OBSERVE = """
renew is filesystems ext4 program-storage-renew
versions is filesystems ext4 program-storage-versions
no-views : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
no-files : List (Int, Int, Int) is Empty
one-view is no-views append (101, 41, file-id)
one-file is no-files append (101, 41, 120)
both-views is one-view append (101, 42, file-id)
both-files is one-file append (101, 42, 120)
single is (one-view, one-file)
both is (both-views, both-files)
"""


class Ext4Renewal(RootFileComparison):
    def test_history(self):
        # All three intervals of the main file must remain excluded
        # at a late join, even though its current interval is [30, 34).
        self.compare_root_file([
            ("absent? replaced", "false"),
            ("absent? again", "false"),
            ("select-block (load (start-read (again, (pending, window))))", plan(30, 3)),
            ("versions (joined, both)", display([(101, 41, 120), (101, 42, 120)])),
            ("overlaps", display([False, True, True, False, True, False, True, False])),
            ("changed", display([True] * 8 + [False])),
            *refusals(
                "renew ((reading, single), proposal)",
                "renew ((storage, both), proposal)",
                "renew ((storage, (no-views, one-file)), proposal)",
                "renew ((storage, (one-view, no-files)), proposal)",
                "renew ((replaced, single), proposal)",
                "renew ((again, single), (primary-id, (30, 34), (22, 23)))",
                "renew ((joined, both), (peer-id, (25, 27), (27, 29)))",
                "renew ((joined, both), (primary-id, (30, 34), (26, 28)))",
            ),
        ], STORAGE + START + PAIR + OBSERVE + f"""
primary-id is (101, 41)
peer-id is (101, 42)
proposal is (primary-id, (21, 25), (27, 29))
replaced is renew ((storage, single), proposal)
again is renew ((replaced, single), (primary-id, (27, 29), (30, 34)))
joined is join-files (again, second-store)
answers : List Boolean is Empty
intervals : List (Int, Int) is {display([(18, 21), (20, 22), (24, 25), (25, 27), (28, 29), (29, 30), (33, 34), (34, 36)])}
overlaps is intervals fold answers {{ seen, (low, high) }} seen append (absent? (join-files (store (peer, (101, low, high, 1024)), again)))
edits : List (Int, Int, Int, Int, Int, Int) is {display([
    (102, 41, 21, 25, 27, 29), (101, 42, 21, 25, 27, 29),
    (101, 41, 22, 25, 27, 29), (101, 41, 21, 24, 27, 29),
    (101, 41, 21, 25, 0, 1), (101, 41, 21, 25, 29, 29),
    (101, 41, 21, 25, 29, 27), (101, 41, 21, 25, 17, 19),
    (101, 41, 21, 25, 18, 21),
])}
changed is edits fold answers {{ seen, (object, id, first, stop, low, high) }} seen append (absent? (renew ((storage, single), ((object, id), (first, stop), (low, high)))))
""")

    def test_searches(self):
        # Each proposed grant fits its own search. Check the other
        # lookup too, both at renewal and after a later join.
        self.compare_root_file([
            ("absent? paired", "false"),
            ("absent? held", "false"),
            ("absent? moved", "false"),
            ("versions (swapped, both)", display([(101, 41, 120), (101, 42, 120)])),
            ("absent? retired", "false"),
            *refusals(
                "renew ((paired, both), early)",
                "renew ((paired, both), late)",
                "join-files (retired, other)",
                "join-files (other, retired)",
                "renew ((swapped, both), (peer-id, (25, 27), (18, 19)))",
                "renew ((swapped, both), (primary-id, (27, 29), (23, 24)))",
            ),
        ], self.second_search() + STORAGE_SOURCE + OBSERVE + """
peer is program (got-file, (Some (alias, 42, file-id), true))
join-files is filesystems ext4 program-storage-pair
main is store (provider, (101, 18, 20, 1024))
other is store (peer, (101, 23, 25, 1024))
paired is join-files (other, main)
primary-id is (101, 41)
peer-id is (101, 42)
early is (peer-id, (23, 25), (17, 18))
late is (primary-id, (18, 20), (22, 23))
held is renew ((main, single), late)
retired is renew ((held, single), (primary-id, (22, 23), (27, 29)))
moved is renew ((paired, both), (primary-id, (18, 20), (27, 29)))
swapped is renew ((moved, both), (peer-id, (23, 25), (25, 27)))
""")


if __name__ == "__main__":
    unittest.main()
