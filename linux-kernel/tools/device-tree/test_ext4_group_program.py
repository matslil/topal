"""TK-EXT4-PROGRAM-SEARCH-001. A namespace mount backed by a full group scan."""

import unittest

from test_device_tree import Some, display
from test_exec_lookup import LIBRARIES, LOOKUP, TREE
from test_ext4 import REGION
from test_ext4_extents import leaf
from test_ext4_groups import GroupVolume
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_program_search import ADMIT, FINISH, MAIN, START, rejected


ROOT = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
FILE = (*REGION[:4], 141, GENERATION, 5, 0o555, 2)
MOUNT = f"""
blank : List Int is Empty
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
local is rows append (1, 1, blank, true, false, 0, 493)
mount : List Int is {display(b"tmp")}
mounted is local append (7, 1, mount, true, true, 0, 493)
home is vfs namespace cwd-root (vfs namespace namespace-tree (mounted, 8))
links : List (Int, List Int, List Int) is Empty
rights : List Int is {display([1, 7])}
ready is vfs namespace namespace-search-view ((home, Some links), (rights, blank))
"""
WALK = f"""
pending is first-walk
requested is vfs namespace namespace-search-request pending
open-search is filesystems ext4 grouped-program-search-begin
component is filesystems ext4 program-search-load
query is filesystems ext4 component-request
phase is filesystems ext4 component-phase
advance is filesystems ext4 program-search-return
observe is filesystems ext4 program-search-failure
describe is filesystems ext4 program-search-member
root-id is {display(ROOT)}
file-id is {display(FILE)}
q is (7, name, true, 40)
root-grant is Some (q, root-id)
budget is (17, 21, 1024)
initial is open-search ((done, requested), (root-grant, budget))
mapped is advance (initial, (waiting is false, delivered is Some (facts, 17, 25600, 1024, bitmap)))
searched is advance (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, page)))
allocated is advance (searched, (waiting is false, delivered is Some (facts, 19, 45056, 8, target-map)))
selected is advance (allocated, (waiting is false, delivered is Some (facts, 20, 49152, 256, data)))
no-grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
stable is (no-grant, true)
"""


class GroupProgramComparison(GroupVolume):
    sources = [LOOKUP, TREE]

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + LIBRARIES, [*modules, *self.sources],
                             answer, check_file=check_file)

    def compare_program(self, cases, extra="", *, name=b"shell", **options):
        item = inode(141, mode=0o100555, size=5, sectors=2, mapping=leaf((0, 1, 150)))
        setup = self.bind("spelling", b"/tmp/" + name) + self.bind("data", item)
        self.search(cases, setup + MOUNT + ADMIT + START + WALK + extra, name=name, **options)


class Ext4GroupProgram(GroupProgramComparison):
    def test_request(self):
        request = (Some((31, 7, b"/tmp/shell")), 40, (7, b"shell", True, 40))
        self.compare_program([
            ("requested", display(Some(request))),
            ("query (component initial)", plan(17, 25)),
            ("query (component mapped)", plan(18, 100)),
            ("query (component partial)", "None"),
            ("query (component missing)", "None"),
            ("query (component no-identity)", "None"),
            ("query (component short)", "None"),
            ("query (component ungranted)", "None"),
            ("query (component unfollowed)", "None"),
            ("query (component changed)", "None"),
        ], """
nothing : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
no-origin : Optional (Int, Int, List Int) is None
other is (7, name, false, 40)
partial is open-search ((next, requested), (root-grant, budget))
missing is open-search ((done, nothing), (root-grant, budget))
no-identity is open-search ((done, Some (no-origin, 40, q)), (root-grant, budget))
short is open-search ((done, Some (task origin, 39, q)), (root-grant, budget))
ungranted is open-search ((done, requested), (Some (q, file-id), budget))
unfollowed is open-search ((done, Some (task origin, 40, other)), (Some (other, root-id), budget))
changed is open-search ((done, requested), (Some (other, root-id), budget))
""")

    def test_selection(self):
        details = ((7, b"shell", True, 40), 8, FILE, (0, 0, 1024, 2), (0,) * 6)
        self.compare_program([
            ("query (component searched)", display(Some((REGION, (19, 45056, 8, 1024))))),
            ("query (component allocated)", display(Some((REGION, (20, 49152, 256, 1024))))),
            ("phase (component selected)", "ComponentReady"),
            ("describe ((allocated, requested), permission)", "None"),
            ("describe ((selected, requested), permission)", display(Some(details))),
            ("describe ((selected, crossed), permission)", "None"),
            ("describe ((selected, rewritten), permission)", "None"),
            ("describe ((selected, revised), permission)", "None"),
            ("describe ((selected, requested), (Some root-id, true))", "None"),
            ("describe ((selected, requested), (Some file-id, false))", "None"),
            ("decision request", "None"),
        ], """
permission is (Some file-id, true)
crossed is Some (Some (31, 8, spelling), 40, q)
rewritten is Some (Some (31, 7, name), 40, q)
revised is Some (task origin, 41, q)
decision is observe (selected, stable)
""")

    def test_missing(self):
        request = (Some((31, 7, b"/tmp/lost")), 40, (7, b"lost", True, 40))
        self.compare_program([
            ("phase (component searched)", "ComponentMissing"),
            ("decision request", display(Some(request))),
            ("decision missing", "true"),
            ("early request", "None"),
            ("wrong request", "None"),
            ("unstable request", "None"),
            *rejected(-2),
        ], """
early is observe (mapped, stable)
wrong is observe (searched, (Some root-id, true))
unstable is observe (searched, (no-grant, false))
decision is observe (searched, stable)
""" + FINISH + MAIN, name=b"lost")

    def test_unavailable(self):
        self.compare_program([
            ("phase (component selected)", "ComponentUnavailable"),
            ("decision request", "None"),
            ("describe ((selected, requested), (Some file-id, true))", "None"),
            ("phase (component cancelled)", "ComponentCancelled"),
            ("cancelled-result request", "None"),
        ], """
decision is observe (selected, stable)
cancelled is filesystems ext4 program-search-cancel searched
cancelled-result is observe (cancelled, stable)
""", occupied=False)


if __name__ == "__main__":
    unittest.main()
