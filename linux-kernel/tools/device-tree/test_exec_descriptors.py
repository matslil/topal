"""TK-VFS-EXEC-COPY-001. Copy plans and descriptor observations as data."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import display
from test_exec_vectors import (
    AUXILIARY, COPY, LAYOUT, POLICY, PREDICATE, ROOT, ROUTE, SELECTOR, SUPPORT, VALUES,
)


INHERITANCE = ROOT / "arch/x86_64/vfs/descriptor-arguments.t"
TABLE = ROOT / "vfs/descriptors.t"
FILE = ROOT / "vfs/immutable-file.t"
MODULES = [LAYOUT, AUXILIARY, COPY, SELECTOR, PREDICATE, TABLE]
LIBRARIES = LINUX_LIBRARY + POLICY + SUPPORT + VFS_LIBRARY
SETUP = """
decision is linux exec-layout filter-for-copy
prepare is vfs descriptors slots-prepare-image
pending is vfs descriptors slots-image-releases
finish is vfs descriptors slots-finish-image
base is vfs descriptors slots-empty 16
allocate is vfs descriptors slots-open
duplicate is vfs descriptors slots-duplicate
flag is vfs descriptors slots-set-flag
entry is vfs descriptors slots-entry
ref is vfs descriptors slots-reference
table is vfs descriptors slots-state
answer is vfs descriptors slots-reply
drops is vfs descriptors slots-releases
report is vfs descriptors slots-report
note is vfs descriptors slots-note
commit is vfs descriptors slots-finish
no-ref : Optional (Int, Int) is None
no-id : Optional Int is None
none-seen is report no-ref
good is route (59, (single, null))
bad is route (59, (single, Some (one, fault)))
unknown is route (59, (single, Some (one, missing)))
other is route (60, (single, null))
"""
ONE = """
opened is allocate (base, (true, 0))
saved is table (commit (base, (opened, report (Some (1, 1)))))
prepared is prepare (saved, (Some 7, decision good))
closed is note (none-seen, (0, ref (saved, 0), Some true))
"""
FILE_SETUP = """
open-file is vfs immutable-file file-open-slot
share-file is vfs immutable-file file-copy-slot
close-file is vfs immutable-file file-close-slot
read-file is vfs immutable-file file-read-slot
owner is vfs immutable-file file-state
reply is vfs immutable-file file-reply
acquired is vfs immutable-file file-acquired
released is vfs immutable-file file-release-outcome
content is (((empty append 97) append 98) append 99) append 100
objects is (Some (5, false, 4, 493, 1), Some content)
"""
DROP = display([(0, 1, 1, True)])
MARKED = "Some (0, 1, 1, true)"


class ExecDescriptors(PublishedComparison):
    def compare_images(self, bindings, cases, modules=MODULES):
        controls = [
            ("matches (59, 59)", "true"), ("choose 59", "Execute"),
            ("copy (zero, null)", "EmptyArguments"),
        ]
        calls, replies = zip(*(controls + cases), strict=True)
        body = VALUES + ROUTE + SETUP + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, modules, "(" + ", ".join(replies) + ")", check_file=True)

    def test_copy_before_filtering(self):
        self.compare_images(ONE + """
failed is prepare (saved, (Some 7, decision bad))
unchanged is finish (saved, (failed, Some 7, none-seen))
retry is finish (table unchanged, (prepared, Some 7, closed))
""", [
            ("decision good", "Some true"), ("decision bad", "Some false"),
            ("decision unknown", "None"), ("decision other", "None"),
            ("pending failed", "Empty"), ("answer unchanged", "ImageRetained"),
            ("drops unchanged", "Empty"), ("entry (table unchanged, 0)", MARKED),
            ("pending prepared", DROP), ("answer retry", "ImageReplaced"),
            ("drops retry", DROP), ("ref (table retry, 0)", "None"),
        ])

    def test_missing_or_changed_owner(self):
        self.compare_images(ONE + """
unbound is prepare (saved, (no-id, decision good))
other-call is prepare (saved, (Some 7, decision other))
uncertain is prepare (saved, (Some 7, decision unknown))
lost is finish (saved, (unbound, Some 7, closed))
unknown-now is finish (saved, (prepared, no-id, closed))
changed is finish (saved, (prepared, Some 8, closed))
different is finish (saved, (other-call, Some 7, none-seen))
incomplete is finish (saved, (uncertain, Some 7, none-seen))
unmarked is table (flag (saved, (0, false)))
stale is finish (unmarked, (prepared, Some 7, closed))
control is finish (saved, (prepared, Some 7, closed))
""", [
            ("pending unbound", "Empty"), ("pending other-call", "Empty"),
            ("pending uncertain", "Empty"), ("answer lost", "OwnerMismatch"),
            ("answer unknown-now", "OwnerMismatch"), ("answer changed", "OwnerMismatch"),
            ("drops changed", "Empty"), ("entry (table changed, 0)", MARKED),
            ("answer different", "OwnerMismatch"), ("answer incomplete", "OwnerMismatch"),
            ("answer stale", "OwnerMismatch"), ("drops stale", "Empty"),
            ("entry (table stale, 0)", "Some (0, 1, 1, false)"),
            ("answer control", "ImageReplaced"),
        ])

    def test_private_release_reports(self):
        self.compare_images(ONE + """
failed is prepare (saved, (Some 7, decision bad))
unexpected is finish (saved, (failed, Some 7, closed))
second is duplicate (saved, (0, 0, true))
both is table (commit (saved, (second, report (Some (1, 2)))))
plan is prepare (both, (Some 7, decision good))
a is ref (both, 0)
b is ref (both, 1)
one-seen is note (none-seen, (0, a, Some false))
complete is note (one-seen, (1, b, Some true))
swapped is note (note (none-seen, (1, b, Some true)), (0, a, Some false))
wrong-last is note (one-seen, (1, b, Some false))
extra is note (note (report a, (0, a, Some false)), (1, b, Some true))
partial is finish (both, (plan, Some 7, one-seen))
reordered is finish (both, (plan, Some 7, swapped))
wrong is finish (both, (plan, Some 7, wrong-last))
added is finish (both, (plan, Some 7, extra))
ok is finish (both, (plan, Some 7, complete))
""", [
            ("answer unexpected", "OwnerMismatch"), ("entry (table unexpected, 0)", MARKED),
            ("pending plan", display([(0, 1, 1, False), (1, 1, 2, True)])),
            ("answer partial", "OwnerMismatch"), ("answer reordered", "OwnerMismatch"),
            ("answer wrong", "OwnerMismatch"), ("answer added", "OwnerMismatch"),
            ("drops partial", "Empty"), ("drops reordered", "Empty"),
            ("drops wrong", "Empty"), ("drops added", "Empty"),
            ("ref (table wrong, 0)", "Some (1, 1)"), ("ref (table added, 1)", "Some (1, 2)"),
            ("answer ok", "ImageReplaced"), ("ref (table ok, 0)", "None"),
            ("ref (table ok, 1)", "None"),
        ])

    def test_three_generations_keep_position(self):
        # A new serial on the same slot must not reset a shared position.
        self.compare_images(FILE_SETUP + """
opening is vfs descriptors slots-opening
retire is vfs descriptors slots-retire
initial is allocate (base, (true, 0))
opened is open-file ((opening initial, 9223372036854775807, 256), objects)
t0 is table (commit (base, (initial, report (acquired opened))))

pair is duplicate (t0, (0, 0, false))
shared is share-file (owner opened, ref (t0, 0))
t1 is table (commit (t0, (pair, report (acquired shared))))
a is read-file (owner shared, (ref (t1, 0), 1, Some 1))
p1 is prepare (t1, (Some 7, decision good))
d1 is close-file (owner a, ref (t1, 0))
seen1 is note (none-seen, (0, ref (t1, 0), released d1))
change1 is finish (t1, (p1, Some 7, seen1))

reuse is duplicate (table change1, (1, 0, true))
shared2 is share-file (owner d1, ref (table change1, 1))
t2 is table (commit (table change1, (reuse, report (acquired shared2))))
failed is prepare (t2, (Some 11, decision bad))
saved is finish (t2, (failed, Some 11, none-seen))
b is read-file (owner shared2, (ref (table saved, 0), 1, Some 1))
new-env is route (59, (single, single))
p2 is prepare (table saved, (Some 11, decision new-env))
d2 is close-file (owner b, ref (table saved, 0))
seen2 is note (none-seen, (0, ref (table saved, 0), released d2))
change2 is finish (table saved, (p2, Some 11, seen2))
c is read-file (owner d2, (ref (table change2, 1), 1, Some 1))

survivor is duplicate (table change2, (1, 0, false))
shared3 is share-file (owner c, ref (table change2, 1))
both is table (commit (table change2, (survivor, report (acquired shared3))))
t3 is table (flag (both, (1, true)))
new-args is route (59, (Some (one append blank, end), zero))
p3 is prepare (t3, (Some 19, decision new-args))
d3 is close-file (owner shared3, ref (t3, 1))
seen3 is note (none-seen, (1, ref (t3, 1), released d3))
change3 is finish (t3, (p3, Some 19, seen3))
live is table change3
d is read-file (owner d3, (ref (live, 0), 1, Some 1))
last-close is close-file (owner d, ref (live, 0))
last-seen is note (none-seen, (0, ref (live, 0), released last-close))
done is commit (live, (retire live, last-seen))
""", [
            ("reply a", "FileData " + display((0, b"a", 1))),
            ("answer change1", "ImageReplaced"), ("drops change1", display([(0, 1, 1, False)])),
            ("answer saved", "ImageRetained"), ("drops saved", "Empty"),
            ("entry (table saved, 0)", "Some (0, 1, 3, true)"),
            ("reply b", "FileData " + display((1, b"b", 2))),
            ("answer change2", "ImageReplaced"), ("drops change2", display([(0, 1, 3, False)])),
            ("reply c", "FileData " + display((2, b"c", 3))),
            ("answer change3", "ImageReplaced"), ("drops change3", display([(1, 1, 2, False)])),
            ("entry (live, 0)", "Some (0, 1, 4, false)"), ("ref (live, 1)", "None"),
            ("reply d", "FileData " + display((3, b"d", 4))),
            ("reply last-close", "FileReleased"), ("answer done", "TableReleased"),
            ("drops done", display([(0, 1, 4, True)])), ("table done", "RetiredTable"),
            ("answer (retire (table done))", "NoTable"),
        ], [*MODULES, FILE])

    def test_inherited_member_alias(self):
        # TK-VFS-DESCRIPTOR-HANDOFF-001. A standard slot can disappear
        # while a duplicate of the partially read member stays live.
        self.compare_images(FILE_SETUP + """
profile is vfs descriptor-arguments descriptor-inheritance ()
owners is vfs descriptor-arguments descriptor-inherited-owners
inherit is vfs descriptors slots-handoff
after is vfs descriptors slots-after-handoff
confirmed is vfs descriptors slots-handoff-reference
status-of is vfs descriptors slots-status
offer is vfs immutable-file file-prepare-handoff
receipt is vfs immutable-file file-handoff-reference
adopt is vfs immutable-file file-finish-handoff
initial is open-file ((Some 77, 9223372036854775807, 256), objects)
prefix is read-file (owner initial, (Some (77, 1), 2, Some 2))
proposal is offer ((owner prefix, (77, 1)), (profile file-owner, Some (5, false, 4, 493, 1)))
streams : List (Int, Int) is Empty
observed is streams append (1, 1) append (2, 1) append (3, 1)
reports is owners (observed, receipt proposal)
installed is inherit ((base, 16), (profile statuses, reports))
original is after installed
member is confirmed (installed, profile file-slot)
moved is adopt (proposal, member)
shared is share-file (moved, member)
pair is duplicate (original, (3, 0, false))
both is table (commit (original, (pair, report (acquired shared))))
marked is table (flag (table (flag (both, (0, true))), (3, true)))
plan is prepare (marked, (Some 9, decision good))
input-closed is note (none-seen, (0, ref (marked, 0), Some true))
incomplete is finish (marked, (plan, Some 9, input-closed))
retained is table incomplete
closed is close-file (owner shared, ref (retained, 3))
complete is note (input-closed, (3, ref (retained, 3), released closed))
change is finish (retained, (plan, Some 9, complete))
live is table change
expired is read-file (owner closed, (member, 1, Some 1))
suffix is read-file (owner expired, (ref (live, 4), 2, Some 2))
""", [
            ("reply prefix", "FileData " + display((0, b"ab", 2))),
            ("member", "Some (4, 1)"), ("pending plan", display([(0, 1, 1, True), (3, 4, 1, False)])),
            ("answer incomplete", "OwnerMismatch"), ("drops incomplete", "Empty"),
            ("entry (retained, 0)", MARKED), ("entry (retained, 3)", "Some (3, 4, 1, true)"),
            ("answer change", "ImageReplaced"),
            ("drops change", display([(0, 1, 1, True), (3, 4, 1, False)])),
            ("ref (live, 0)", "None"), ("ref (live, 3)", "None"),
            ("entry (live, 1)", "Some (1, 2, 1, false)"),
            ("entry (live, 2)", "Some (2, 3, 1, false)"),
            ("entry (live, 4)", "Some (4, 4, 2, false)"),
            ("status-of (live, 1)", "Some 1"), ("status-of (live, 2)", "Some 1"),
            ("status-of (live, 4)", "Some 32768"), ("reply expired", "NoFileReference"),
            ("reply suffix", "FileData " + display((2, b"cd", 4))),
        ], [LAYOUT, AUXILIARY, COPY, SELECTOR, PREDICATE, INHERITANCE, TABLE, FILE])


if __name__ == "__main__":
    unittest.main()
