"""TK-X64-RANGE-STAT-AT-001. Resolve fixed names against an invented table."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_boot_stat import STAT
from test_descriptor_arguments import HIGH
from test_descriptor_handoff import MODULES
from test_descriptor_seek import TABLE_ONLY
from test_device_tree import Some, display
from test_immutable_file import replies
from test_mounted_stat import packed
from test_namespace import TREE
from test_open_flags import FLAGS
from test_range_descriptor import (
    ALIASES, CLOSE, STAT_FACTS, STAT_OBSERVATION, STAT_TIMES, range_source,
)


NAMES = """
blank : List Int is Empty
roots : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
root-row is roots append (1, 1, blank, true, false, 0, 493)
entries is root-row append (7, 1, blank append 120, true, true, 0, 493)
tree is vfs namespace namespace-tree (entries, 255)
home is vfs namespace cwd-root tree
null-path : Optional List Int is None
zero is Some (blank append 0)
relative is Some (blank append 120 append 0)
absolute is Some (blank append 47 append 120 append 0)
at is vfs open-flags boot-openat-base
options is vfs stat boot-linked-stat-at
begin-stat is vfs namespace namespace-begin-linked-stat
choose is vfs namespace namespace-linked-stat-selection
check is vfs descriptors slots-io-source
stage-stat is vfs stat boot-prepare-range-stat-at
offer-stat is vfs stat boot-stat-transfer
finish-stat is vfs stat boot-finish-stat
no-copy : Optional List Int is None
no-data : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
"""


class RangeStatAt(PublishedComparison):
    show_stages = True

    def compare_slots(self, body, *expected):
        source = TABLE_ONLY + range_source(5) + ALIASES + CLOSE + STAT_OBSERVATION + NAMES
        self.compare_text(source + body, VFS_LIBRARY, [*MODULES, TREE, FLAGS, STAT],
                          replies(*expected), check_file=True)

    def test_empty(self):
        record = display(Some(packed(STAT_FACTS, STAT_TIMES)))
        self.compare_slots(f"""
empty-name is choose (begin-stat ((home, zero, 4096), options (at 4, 4096)))
null-name is choose (begin-stat ((home, null-path, 4096), options (at {HIGH + 5}, {HIGH + 4097})))
original-slot is check ((both, limit), (empty-name descriptor, observed (file, pair)))
alias-slot is check ((kept, limit), (null-name descriptor, observed (remaining, alias)))
primary is attributes ((file, original-slot reference), (inode, permission))
retained is attributes ((remaining, alias-slot reference), (inode, permission))
left is stage-stat ((empty-name, original-slot), (primary, Some 144))
right is stage-stat ((null-name, alias-slot), (retained, Some 144))
complete is finish-stat (right, offer-stat right)
short is finish-stat (stage-stat ((null-name, alias-slot), (retained, Some 143)), no-copy)
(empty-name descriptor, empty-name direct, null-name descriptor, null-name direct,
 offer-stat left, complete number, complete bytes, short number, short bytes,
 stage-stat ((empty-name, alias-slot), (retained, Some 144)),
 stage-stat ((null-name, original-slot), (primary, Some 144)))
""", "Some 4", "true", "Some 5", "true", record, "Some 0", record,
                           "Some -14", "None", "NoStatRecord", "NoStatRecord")

    def test_relative(self):
        self.compare_slots("""
child is choose (begin-stat ((home, relative, 4096), options (at 4, 4096)))
direct is choose (begin-stat ((home, zero, 4096), options (at 4, 4096)))
regular is check ((both, limit), (child descriptor, observed (file, pair)))
closed-slot is check ((kept, limit), (child descriptor, ref (kept, 4)))
stale is check ((kept, limit), (child descriptor, pair))
facts is attributes ((file, regular reference), (inode, permission))
base-error is finish-stat (stage-stat ((child, regular), (no-data, nothing)), no-copy)
bad is finish-stat (stage-stat ((child, closed-slot), (no-data, Some 0)), no-copy)
missing is finish-stat (stage-stat ((direct, closed-slot), (no-data, Some 0)), no-copy)
(child descriptor, child direct, base-error number, base-error bytes, bad number,
 missing number, stage-stat ((child, stale), (no-data, Some 0)),
 stage-stat ((child, regular), (facts, Some 0)),
 stage-stat ((direct, regular), (no-data, Some 0)))
""", "Some 4", "false", "Some -20", "None", "Some -9", "Some -9",
                           "NoStatRecord", "NoStatRecord", "NoStatRecord")

    def test_unselected(self):
        # Absolute paths, cwd, bad flags and incomplete copies belong
        # to their original route, even with a complete file observation.
        self.compare_slots("""
rooted is choose (begin-stat ((home, absolute, 4096), options (at 4, 0)))
cwd is choose (begin-stat ((home, zero, 4096), options (at 4294967196, 4096)))
rejected is choose (begin-stat ((home, relative, 4096), options (at 4, 4097)))
incomplete is choose (begin-stat ((home, Some blank, 4096), options (at 4, 4096)))
disallowed is choose (begin-stat ((home, zero, 4096), options (at 4, 0)))
regular is check ((both, limit), (decode 4, observed (file, pair)))
not-selected is check ((both, limit), (nothing, no-ref))
facts is attributes ((file, regular reference), (inode, permission))
(rooted descriptor, cwd descriptor, rejected descriptor, incomplete descriptor, disallowed descriptor,
 stage-stat ((rooted, regular), (no-data, Some 0)),
 stage-stat ((cwd, regular), (facts, Some 144)),
 stage-stat ((rejected, not-selected), (no-data, Some 0)),
 stage-stat ((incomplete, regular), (facts, Some 144)),
 stage-stat ((disallowed, regular), (facts, Some 144)))
""", *(["None"] * 5), *(["NoStatRecord"] * 5))


if __name__ == "__main__":
    unittest.main()
