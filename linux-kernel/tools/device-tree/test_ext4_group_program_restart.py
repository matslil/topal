"""TK-DEC-709. Follow an absolute program link to a scanned mount."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_group_child import GroupChildComparison
from test_ext4_group_restart import DESTINATION
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import LookupComparison


PAGE = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                   + record(141, b"shell", 7) + record(142, b"busybox", 1, 972))
PATH = b"/tmp/shell"
TEXT = b"/usr/busybox"
ORIGIN = Some((31, 7, PATH))
PRIOR = (7, b"shell", True, 40)
AFTER = (8, b"busybox", True, 39)
LINK = (*REGION[:4], 141, GENERATION, len(TEXT), 0o777, 1)
FILE = (*REGION[:4], 142, GENERATION, 5, 0o555, 2)

SOURCE = f"""
intent is (7, name, true, 40)
link-id is {display(LINK)}
file-id is {display(FILE)}
start-program is filesystems ext4 grouped-program-search-begin
component is filesystems ext4 program-search-load
ask-component is filesystems ext4 component-request
advance is filesystems ext4 program-search-return
redirect is filesystems ext4 program-search-redirect
report is filesystems ext4 program-search-continuation
again is filesystems ext4 grouped-program-search-restart
describe is filesystems ext4 program-search-member
initial is start-program ((done, original), (Some (intent, root-id), (17, 21, 1024)))
mapped is advance (initial, (waiting is false, delivered is Some (facts, 17, 25600, 1024, middle-bitmap)))
searched is advance (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, root-page)))
link-map is advance (searched, (waiting is false, delivered is Some (facts, 19, 45056, 8, last-inodes)))
linked is advance (link-map, (waiting is false, delivered is Some (facts, 20, 49152, 256, link-data)))
step is redirect ((linked, original), (Some (intent, link-id), true))
reply is report step
q is (8, key, true, 39)
permit is Some (q, root-id)
budget is (52, 56, 1024)
"""
RESTART = """
continued is again ((step, destination, requested), (permit, budget))
"""
BLOCKED = """
phase is filesystems ext4 component-phase
blocked? is fn (item : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  item
    None then true
    Some fields then false
answers : List Boolean is Empty
"""
TARGET = """
confirmed is advance (continued, (waiting is false, delivered is Some (facts, 52, 25600, 1024, middle-bitmap)))
matched is advance (confirmed, (waiting is false, delivered is Some (facts, 53, 102400, 1024, root-page)))
allocated is advance (matched, (waiting is false, delivered is Some (facts, 54, 45056, 8, last-inodes)))
selected is advance (allocated, (waiting is false, delivered is Some (facts, 55, 49408, 256, data)))
"""


class GroupProgramRestartComparison(GroupChildComparison, LookupComparison):
    # The boundary tests supply both namespace decisions. Integration
    # callers can instead derive the decisions from the retained view.
    original = """
origin is Some (31, 7, spelling)
original is Some (origin, 40, (7, name, true, 40))
"""
    returned = """
requested is Some (origin, 40, q)
"""

    def program(self, cases, extra=""):
        item = inode(142, mode=0o100555, size=5, sectors=2, mapping=leaf((0, 1, 151)))
        setup = (self.bind("link-data", link_inode(TEXT, number=141)) + self.bind("data", item)
                 + self.bind("spelling", PATH) + self.bind("name", PRIOR[1]) + self.bind("key", AFTER[1]))
        self.tree(cases, setup + DESTINATION + self.original + SOURCE + self.returned + RESTART + extra,
                  root_block=PAGE)


class Ext4GroupProgramRestart(GroupProgramRestartComparison):
    def test_member(self):
        details = (AFTER, 8, FILE, (0, 0, 1024, 2), (0,) * 6)
        self.program([
            ("reply", display(Some((PRIOR, TEXT, b"")))),
            ("ask-component (component continued)", plan(52, 25)),
            ("ask-component (component confirmed)", plan(53, 100)),
            ("ask-component (component matched)", display(Some((REGION, (54, 45056, 8, 1024))))),
            ("ask-component (component allocated)", display(Some((REGION, (55, 49408, 256, 1024))))),
            ("describe ((selected, original), stable)", "None"),
            ("describe ((selected, requested), (Some link-id, true))", "None"),
            ("describe ((selected, requested), (Some file-id, false))", "None"),
            ("describe ((selected, requested), stable)", display(Some(details))),
        ], TARGET + """
stable is (Some file-id, true)
""")

    def test_identity(self):
        # Even a correct root grant cannot replace the namespace reply.
        self.program([
            ("ask-component (component (again ((step, destination, absent), (permit, budget))))", "None"),
            ("blocked", display([True] * 5 + [False])),
            ("ask-component (component continued)", plan(52, 25)),
        ], BLOCKED + """
absent : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
missing : Optional (Int, Int, List Int) is None
requests : List (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is Empty
unknown is requests append (missing, 40, q)
owners is unknown append (Some (32, 7, spelling), 40, q) append (Some (31, 8, spelling), 40, q)
paths is owners append (Some (31, 7, spelling append 47), 40, q)
all is paths append (origin, 39, q) append (origin, 40, q)
blocked is all fold answers { seen, request } seen append (blocked? (ask-component (component (again ((step, destination, Some request), (permit, budget))))))
""")

    def test_grants(self):
        self.program([
            ("ask-component (component incomplete)", "None"),
            ("ask-component (component crossed)", "None"),
            ("ask-component (component stale)", "None"),
            ("ask-component (component unfollowed)", "None"),
            ("ask-component (component unchanged)", "None"),
            ("ask-component (component continued)", plan(52, 25)),
        ], """
incomplete is again ((step, partial, requested), (permit, budget))
crossed is again ((step, destination, requested), (Some (intent, root-id), budget))
stale is again ((step, destination, requested), (Some (q, link-id), budget))
other is (8, key, false, 39)
same is (8, key, true, 40)
unfollowed is again ((step, destination, Some (origin, 40, other)), (Some (other, root-id), budget))
unchanged is again ((step, destination, Some (origin, 40, same)), (Some (same, root-id), budget))
""")

    def test_history(self):
        self.program([
            ("blocked", display([True] * 5 + [False])),
            ("ask-component (component continued)", plan(52, 25)),
            ("phase (component replayed)", "ComponentUnavailable"),
            ("phase (component cancelled)", "ComponentCancelled"),
        ], BLOCKED + """
ids : List Int is Empty
tickets is ids append 15 append 19 append 20 append 50 append 51 append 52
blocked is tickets fold answers { seen, n } seen append (blocked? (ask-component (component (again ((step, destination, requested), (permit, (n, 56, 1024)))))))
old is (waiting is false, delivered is Some (facts, 17, 25600, 1024, middle-bitmap))
replayed is advance (continued, old)
cancelled is advance (filesystems ext4 program-search-cancel continued, old)
""")


if __name__ == "__main__":
    unittest.main()
