"""TK-DEC-510, TK-DEC-563. Open, observe and enumerate fixed directory values."""

import unittest

from published_directory import VFS_LIBRARY
from test_boot_stat import STAT
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER, record
from test_ext4_blocks import USED, marked
from test_ext4_descent import CHILD, directory
from test_ext4_extents import leaf
from test_ext4_follow import PAIR, page
from test_ext4_inode import inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison
from test_ext4_open import MOUNT_PROPOSAL, MOUNT_REQUEST
from test_ext4_path import CHILD_VIEW, ROOT_VIEW
from test_immutable_file import FILE
from test_mounted_stat import packed
from test_namespace import TREE
from test_open_flags import CLOEXEC, DIRECTORY, FLAGS, NOFOLLOW


ROOT_ROWS = [(2, 12, 4, b"."), (2, 24, 4, b".."), (11, 36, 4, b"bin"),
             (13, 52, 8, b"shell"), (13, 1024, 0, b"alt")]
CHILD_ROWS = [(11, 12, 4, b"."), (2, 24, 0, b".."), (13, 1024, 8, b"shell")]
# The x86-64 listing adapter reserves owner identities 1 through 4
# for the inherited streams and executable. Keep those slots live.
INHERITED = """
profile is vfs descriptor-arguments descriptor-inheritance ()
vacant is vfs descriptors slots-empty (codes limit)
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((vacant, codes limit), (profile statuses, receipts))
original is vfs descriptors slots-after-handoff inherited
initial-owners is vfs descriptors slots-inherited-descriptions (inherited, codes limit)
"""
READ = PAIR + """
receive is filesystems ext4 root-walk-return
choose is filesystems ext4 listing-open
listing is filesystems ext4 open-rows
outcome is filesystems ext4 open-outcome
"""
OPEN = """
picked is choose (ready, (delegated, opening))
errors is vfs descriptor-arguments link-read-errors ()
choice is outcome (picked, (errors exhausted, errors not-directory))
measured is vfs dirent64 measure-listing64 (listing picked)
opened is vfs directory directory-open-slot (choice selected, measured)
acquired is vfs directory directory-acquired opened
report is vfs descriptors slots-report
commit is vfs descriptors slots-open-return
installed is commit ((original, proposal, report acquired), (choice, codes))
number is vfs descriptors slots-return-value
table is vfs descriptors slots-return-state installed
reference is vfs descriptors slots-reference (table, 4)
"""


def stat_source(view, cursor):
    return f"""
stat-cursor is {cursor}
stat-observation is filesystems ext4 listing-stat (picked, true)
stat-number is vfs descriptor-arguments decode-descriptor 4
stat-slot is vfs descriptors slots-base-reference (table, stat-number)
stat-live is vfs directory directory-io-reference (stat-cursor, stat-slot)
stat-source is vfs descriptors slots-seek-source ((table, codes limit), (stat-number, stat-live))
stat-rows is vfs directory directory-cwd-observation (stat-cursor, (stat-source reference, measured))
confirm-stat is vfs directory directory-stat-observation
stat-details is confirm-stat ((stat-source reference, stat-rows), stat-observation)
stat-grant is Some (7, {display(view)}, 305419896, 0, 0)
observe-stat is vfs immutable-file range-directory-stat
stat-fields is observe-stat (stat-details, stat-grant)
stage-stat is vfs stat boot-prepare-directory-stat
finish-stat is vfs stat boot-finish-stat
offer-stat is vfs stat boot-stat-transfer
exact-stat is stage-stat ((stat-source, stat-fields), Some 144)
accepted-stat is finish-stat (exact-stat, offer-stat exact-stat)
no-stat-copy : Optional List Int is None
lost-stat is finish-stat (exact-stat, no-stat-copy)
short-stat is finish-stat (stage-stat ((stat-source, stat-fields), Some 143), no-stat-copy)
stat-base is vfs open-flags boot-openat-base 4
stat-options is vfs stat boot-linked-stat-at (stat-base, 4096)
begin-stat is vfs namespace namespace-begin-linked-stat
select-stat is vfs namespace namespace-linked-stat-selection
empty-choice is select-stat (begin-stat ((home, Some zero, 4096), stat-options))
empty-source is vfs descriptors slots-io-source ((table, codes limit), (empty-choice descriptor, stat-live))
empty-details is confirm-stat ((empty-source reference, stat-rows), stat-observation)
empty-fields is observe-stat (empty-details, stat-grant)
stage-at is vfs stat boot-prepare-directory-stat-at
empty-stat is stage-at ((empty-choice, empty-source), (empty-fields, Some 144))
empty-result is finish-stat (empty-stat, offer-stat empty-stat)
child-choice is select-stat (begin-stat ((home, Some (mount append 0), 4096), stat-options))
other-options is vfs stat boot-linked-stat-at (vfs open-flags boot-openat-base 5, 4096)
other-choice is select-stat (begin-stat ((home, Some zero, 4096), other-options))
other-ref is vfs descriptors slots-base-reference (table, other-choice descriptor)
other-source is vfs descriptors slots-io-source ((table, codes limit), (other-choice descriptor, other-ref))
other-details is confirm-stat ((other-source reference, stat-rows), stat-observation)
other-fields is observe-stat (other-details, stat-grant)
missing-stat is finish-stat (stage-at ((other-choice, other-source), (other-fields, Some 0)), no-stat-copy)
regular-stat is Some ((305419896, {view[4]}, 33261, 2, 0, 0, 1024, 1024, 2), (0, 0, 0, 0, 0, 0))
"""


def stat_checks(view):
    fields = (0x12345678, view[4], 0o40755, 2, 0, 0, 1024, 1024, 2)
    expected = display(Some(packed(fields, (0,) * 6)))
    return [
        ("stat-live", "Some (5, 1)"),
        ("accepted-stat number", "Some 0"),
        ("accepted-stat bytes", expected),
        ("empty-result number", "Some 0"),
        ("empty-result bytes", expected),
        ("lost-stat number", "None"),
        ("lost-stat bytes", "None"),
        ("short-stat number", "Some -14"),
        ("short-stat bytes", "None"),
        ("other-choice descriptor", "Some 5"),
        ("missing-stat number", "Some -9"),
        ("missing-stat bytes", "None"),
        ("child-choice descriptor", "Some 4"),
        ("child-choice direct", "false"),
        ("stage-at ((other-choice, empty-source), (empty-fields, Some 144))", "NoStatRecord"),
        ("stage-at ((child-choice, empty-source), (empty-fields, Some 144))", "NoStatRecord"),
        ("stage-stat ((stat-source, regular-stat), Some 0)", "NoStatRecord"),
        ("vfs stat boot-prepare-range-stat ((stat-source, stat-fields), Some 0)", "NoStatRecord"),
    ]


class DirectorySlot(LookupComparison):
    show_stages = True

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        vfs = [ADAPTER, TABLE, CURSOR, ENCODER, FILE, TREE, FLAGS, STAT]
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *vfs],
                             answer, check_file=check_file)

    def mounted(self, path, word):
        return (self.bind("mount", b"disk") + self.bind("path", path)
                + self.bind_block("first", ONE) + f"word is {word}\nbudget is 0\n"
                + MOUNT_REQUEST + INHERITED + MOUNT_PROPOSAL + READ)

    def test_mount(self):
        setup = self.mounted(b"/disk", CLOEXEC | DIRECTORY | NOFOLLOW)
        self.root_entry([
            ("delegated", display(Some((7, None, 5, False, True, False, 0)))),
            ("listing picked", display(Some(ROOT_ROWS))),
            ("filesystems ext4 open-backing picked", "None"),
            ("acquired", "Some (5, 1)"),
            ("number installed", "Some 4"),
            ("vfs descriptors slots-entry (table, 4)", "Some (4, 5, 1, true)"),
            ("vfs descriptors slots-status (table, 4)", f"Some {32768 | DIRECTORY | NOFOLLOW}"),
            ("number refused", "None"),
            ("vfs descriptors slots-reference (unchanged, 4)", "None"),
            *stat_checks(ROOT_VIEW),
        ], bits=MEMBERS, compatible=0x1C, extra=setup + f"""
key : Optional List Int is None
expected is (7, key, 5, false, true, false, 0)
reading is filesystems ext4 open-root-listing (entry, (delegated, Some (expected, {display(ROOT_VIEW)})))
""" + page("ready", "reading", 15, 25600, "first") + OPEN + """
no-pair : Optional (Int, Int) is None
refused is commit ((original, proposal, report no-pair), (choice, codes))
unchanged is vfs descriptors slots-return-state refused
""" + stat_source(ROOT_VIEW, "vfs directory directory-state opened"))

    def test_child(self):
        child = inode(CHILD, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        setup = (self.mounted(b"/disk/bin//", 0) + self.bind("key", b"bin//")
                 + self.bind_block("second", directory()) + self.bind("folder-data", child))
        first = b"".join(record(*row) for row in CHILD_ROWS[:2])
        last = record(*CHILD_ROWS[-1])
        self.root_entry([
            ("delegated", display(Some((7, Some(b"bin//"), 5, False, False, True, 0)))),
            ("number installed", "Some 4"),
            ("reference", "Some (5, 1)"),
            ("payload", display(Some(first))),
            ("delivered", "Some 48"),
            *stat_checks(CHILD_VIEW),
            ("remaining", display(Some(last))),
            ("returned (accepted, completed moved)", "Some 32"),
            ("page-bytes (offer at-end)", "None"),
            ("returned (no-delivery, completed ended)", "Some 0"),
        ], bits=MEMBERS, prefix=marked(USED | {27}), compatible=0x1C, extra=setup + f"""
expected is (7, Some key, 5, false, false, true, 0)
pending is filesystems ext4 open-root (entry, (delegated, Some (expected, {display(ROOT_VIEW)})))
""" + page("complete", "pending", 15, 25600, "first") + f"""
lookup is filesystems ext4 search-result complete
folder is filesystems ext4 member-target ((lookup, 17, 256), Some (facts, 17, 10752, 256, folder-data))
reading is filesystems ext4 open-child-listing (folder, (delegated, Some (expected, {display(CHILD_VIEW)})))
""" + page("ready", "reading", 18, 27648, "second") + OPEN + """
state is vfs directory directory-state
prepare is vfs directory directory-prepare-slot
stage is vfs directory directory-staging
initial is state opened
args is vfs descriptor-arguments decode-listing (4, 48)
fd is vfs descriptor-arguments listing-descriptor args
source is vfs descriptors slots-io-source ((table, codes limit), (fd, reference))
selected is vfs descriptor-arguments descriptor-listing (args, (initial-owners, source))
checked is vfs directory directory-io-reference (initial, vfs descriptor-arguments listing-reference selected)
no-file : Optional (Int, Int) is None
call is vfs descriptor-arguments confirm-listing (selected, (no-file, checked))
request is vfs descriptor-arguments listing-request call
offer is vfs dirent64 prepare-dirents64
page-bytes is vfs dirent64 dirent64-transfer
page-delivery is vfs dirent64 dirent64-delivery
amount is vfs dirent64 dirent64-confirmation
advance is vfs directory directory-finish
completed is vfs directory directory-completion
returned is vfs dirent64 dirent64-result
leading is prepare (initial, (request, 80))
head-page is (stage (initial, leading), Some 48)
payload is page-bytes (offer head-page)
receipt is page-delivery (head-page, payload)
finished is advance (initial, (leading, amount receipt))
delivered is returned (receipt, completed finished)
next is state finished
""" + stat_source(CHILD_VIEW, "next") + """
tail is prepare (next, (request, 80))
tail-page is (stage (next, tail), Some 48)
remaining is page-bytes (offer tail-page)
accepted is page-delivery (tail-page, remaining)
moved is advance (next, (tail, amount accepted))
last is state moved
terminal is prepare (last, (request, 80))
at-end is (stage (last, terminal), absent)
no-copy : Optional List Int is None
no-delivery is page-delivery (at-end, no-copy)
ended is advance (last, (terminal, amount no-delivery))
""")


if __name__ == "__main__":
    unittest.main()
