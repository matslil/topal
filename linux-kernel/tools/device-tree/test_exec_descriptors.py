"""TK-VFS-EXEC-COPY-001. Copy plans and descriptor observations as data."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import display
from test_exec_vectors import (
    COPY, LAYOUT, POLICY, PREDICATE, ROOT, ROUTE, SELECTOR, SUPPORT, VALUES,
)


TABLE = ROOT / "vfs/descriptors.t"
FILE = ROOT / "vfs/immutable-file.t"
MODULES = [LAYOUT, COPY, SELECTOR, PREDICATE, TABLE]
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
        self.compare_images("""
open-file is vfs immutable-file file-open-slot
share-file is vfs immutable-file file-copy-slot
close-file is vfs immutable-file file-close-slot
read-file is vfs immutable-file file-read-slot
owner is vfs immutable-file file-state
reply is vfs immutable-file file-reply
acquired is vfs immutable-file file-acquired
released is vfs immutable-file file-release-outcome
opening is vfs descriptors slots-opening
retire is vfs descriptors slots-retire
content is (((empty append 97) append 98) append 99) append 100
objects is (Some (5, false, 4, 493, 1), Some content)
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


if __name__ == "__main__":
    unittest.main()
