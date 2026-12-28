"""TK-EXT4-PATH-001 and TK-EXT4-STAT-PATH-001. A delegated path across groups."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_directory import DirectoryComparison
from test_ext4_extents import leaf
from test_ext4_group_child import FILE, FOLDER, GroupChildComparison, directory_page
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan


ROOT = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
PATH = b"bin//sh"
STAT = (7, PATH, True, 3)
OPEN = (7, Some(PATH), 1, False, False, True, 3)
STAT_ROUTE = """
start-path is filesystems ext4 grouped-root-stat
descend is filesystems ext4 component-stat-descend
request is filesystems ext4 component-stat-request
inspect-stat is filesystems ext4 component-stat
fields is filesystems ext4 path-stat-fields
stat-error is filesystems ext4 path-stat-error
no-view : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
q is (7, suffix, true, 3)
altered is (7, normalized, true, 3)
"""
OPEN_ROUTE = """
start-path is filesystems ext4 grouped-root-open
descend is filesystems ext4 component-descend
request is filesystems ext4 component-delegation
opening is filesystems ext4 component-open
backing is filesystems ext4 open-backing
q is (7, Some suffix, 1, false, false, true, 3)
altered is (7, Some normalized, 1, false, false, true, 3)
"""
FINISH = """
allocated is accept (found, (waiting is false, delivered is Some (facts, 23, 26624, 8, middle-inodes)))
complete is accept (allocated, (waiting is false, delivered is Some (facts, 24, 30208, 256, file-data)))
"""


class GroupPathComparison(GroupChildComparison):
    def delegated(self, route, cases, extra="", *, stop=25, suffix=PATH, finish=FINISH,
                  folder_id=FOLDER, **options):
        setup = self.bind("suffix", suffix) + self.bind("normalized", b"bin/sh")
        self.tree(cases, setup + route + f"""
load is filesystems ext4 component-load
query is filesystems ext4 component-request
accept is filesystems ext4 component-return
phase is filesystems ext4 component-phase
target is filesystems ext4 component-target
path is filesystems ext4 target-path
root-id is {display(ROOT)}
folder-id is {display(folder_id)}
file-id is {display(FILE)}
permit is Some (q, root-id)
walk is start-path (done, (Some q, permit))
initial is load (walk, (17, {stop}, 1024))
mapped is accept (initial, (waiting is false, delivered is Some (facts, 17, 25600, 1024, middle-bitmap)))
searched is accept (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, root-page)))
selected is accept (searched, (waiting is false, delivered is Some (facts, 19, 45056, 8, last-inodes)))
folder is accept (selected, (waiting is false, delivered is Some (facts, 20, 49152, 256, directory)))
child is descend (folder, Some (q, folder-id))
checked is accept (child, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
found is accept (checked, (waiting is false, delivered is Some (facts, 22, 153600, 1024, child-page)))
""" + finish + extra, **options)


class Ext4GroupPath(GroupPathComparison):
    def test_stat(self):
        details = (STAT, 8, FILE, (0, 0, 1024, 2), (0,) * 6)
        self.delegated(STAT_ROUTE, [
            ("request folder", display(Some(STAT))),
            ("query child", plan(21, 43)),
            ("query checked", plan(22, 150)),
            ("request found", "None"),
            ("query found", display(Some((REGION, (23, 26624, 8, 1024))))),
            ("query allocated", display(Some((REGION, (24, 30208, 256, 1024))))),
            ("request complete", display(Some(STAT))),
            ("filesystems ext4 component-delegation complete", "None"),
            ("path (target complete)", display(Some(b"bin/sh"))),
            ("fields answer", display(Some(details))),
            ("stat-error (answer, (-2, -20))", "None"),
            ("fields (inspect-stat ((complete, Some altered), (Some file-id, true)))", "None"),
            ("fields (inspect-stat ((complete, Some q), (Some folder-id, true)))", "None"),
        ], """
answer is inspect-stat ((complete, Some q), (Some file-id, true))
""")

    def test_open(self):
        # TK-DEC-831. The component path advances while the request
        # keeps its exact spelling and flags at both selections.
        self.delegated(OPEN_ROUTE, [
            ("path (target folder)", display(Some(b"bin"))),
            ("request folder", display(Some(OPEN))),
            ("query child", plan(21, 43)),
            ("request allocated", "None"),
            ("request complete", display(Some(OPEN))),
            ("filesystems ext4 component-stat-request complete", "None"),
            ("path (target complete)", display(Some(b"bin/sh"))),
            ("backing picked", display(Some((1, FILE, FILE)))),
            ("backing (opening (complete, Some (altered, file-id)))", "None"),
            ("backing (opening (complete, Some (changed, file-id)))", "None"),
            ("backing (opening (complete, Some (q, folder-id)))", "None"),
            ("ask-data (read-file ((picked, call), (24, 27, 1024)))", "None"),
            ("ask-data (read-file ((picked, call), (25, 27, 1024)))", plan(25, 43)),
        ], """
picked is opening (complete, Some (q, file-id))
changed is (7, Some suffix, 1, false, false, false, 3)
read-file is filesystems ext4 open-file-load
ask-data is filesystems ext4 file-load-request
call is Some (1, file-id, 0, 5)
""")

    def test_stat_grants(self):
        self.delegated(STAT_ROUTE, [
            ("phase (descend (folder, absent))", "ComponentUnavailable"),
            ("phase (descend (folder, permit))", "ComponentUnavailable"),
            ("phase (descend (folder, Some (altered, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (folder, Some (changed, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (selected, Some (q, folder-id)))", "ComponentUnavailable"),
            ("query child", plan(21, 43)),
        ], """
absent : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
changed is (7, suffix, true, 2)
""")

    def test_open_grants(self):
        self.delegated(OPEN_ROUTE, [
            ("phase (descend (folder, absent))", "ComponentUnavailable"),
            ("phase (descend (folder, permit))", "ComponentUnavailable"),
            ("phase (descend (folder, Some (altered, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (folder, Some (changed, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (selected, Some (q, folder-id)))", "ComponentUnavailable"),
            ("query child", plan(21, 43)),
        ], """
absent : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
changed is (7, Some suffix, 2, false, false, true, 3)
""")

    def test_stat_miss(self):
        self.delegated(STAT_ROUTE, [
            ("phase found", "ComponentMissing"),
            ("request found", display(Some(STAT))),
            ("query found", "None"),
            ("stat-error (answer, (-2, -20))", "Some -2"),
            ("stat-error (other, (-2, -20))", "None"),
        ], """
answer is inspect-stat ((found, Some q), (no-view, true))
other is inspect-stat ((found, Some altered), (no-view, true))
""", child_block=directory_page(name=b"no"), stop=23)

    def test_stat_free(self):
        self.delegated(STAT_ROUTE, [
            ("phase found", "ReadingComponentMap"),
            ("phase allocated", "ComponentUnavailable"),
            ("request allocated", "None"),
            ("stat-error (answer, (-2, -20))", "None"),
            ("query allocated", "None"),
        ], """
answer is inspect-stat ((allocated, Some q), (no-view, true))
""", occupied=False)

    def test_open_interval(self):
        # The allocation reply is in bounds. No ticket remains for
        # the slot, so a later delivery cannot complete this open.
        self.delegated(OPEN_ROUTE, [
            ("phase found", "ReadingComponentMap"),
            ("phase allocated", "ComponentUnavailable"),
            ("query allocated", "None"),
            ("request complete", "None"),
            ("backing (opening (complete, Some (q, file-id)))", "None"),
        ], stop=24)

    def test_two_directories(self):
        # Both subdirectories use the same inode bitmap. The second
        # directory uses a different physical group for its block.
        second_id = (*REGION[:4], 142, GENERATION, 1024, 0o755, 2)
        second = inode(142, size=1024, sectors=2, mapping=leaf((0, 1, 101)))
        page = directory_page(current=142, parent=141, owner=142)
        suffix = b"bin//tools///sh"
        intent = (7, suffix, True, 3)
        setup = self.bind("second", second) + DirectoryComparison.bind_block(self, "second-page", page)
        self.delegated(STAT_ROUTE, [
            ("query found", display(Some((REGION, (23, 45056, 8, 1024))))),
            ("query second-map", display(Some((REGION, (24, 49408, 256, 1024))))),
            ("path (target tools)", display(Some(b"bin/tools"))),
            ("request tools", display(Some(intent))),
            ("phase (descend (tools, Some (q, folder-id)))", "ComponentUnavailable"),
            ("query inner", plan(25, 25)),
            ("query inner-map", plan(26, 101)),
            ("query inner-hit", display(Some((REGION, (27, 26624, 8, 1024))))),
            ("path (target final)", display(Some(b"bin/tools/sh"))),
            ("request final", display(Some(intent))),
            ("fields answer", display(Some((intent, 8, FILE, (0, 0, 1024, 2), (0,) * 6)))),
        ], setup + f"""
second-id is {display(second_id)}
second-map is accept (found, (waiting is false, delivered is Some (facts, 23, 45056, 8, last-inodes)))
tools is accept (second-map, (waiting is false, delivered is Some (facts, 24, 49408, 256, second)))
inner is descend (tools, Some (q, second-id))
inner-map is accept (inner, (waiting is false, delivered is Some (facts, 25, 25600, 1024, middle-bitmap)))
inner-hit is accept (inner-map, (waiting is false, delivered is Some (facts, 26, 103424, 1024, second-page)))
inner-selected is accept (inner-hit, (waiting is false, delivered is Some (facts, 27, 26624, 8, middle-inodes)))
final is accept (inner-selected, (waiting is false, delivered is Some (facts, 28, 30208, 256, file-data)))
answer is inspect-stat ((final, Some q), (Some file-id, true))
""", suffix=suffix, stop=29, child_block=directory_page(number=142, name=b"tools", kind=2),
            finish="")


if __name__ == "__main__":
    unittest.main()
