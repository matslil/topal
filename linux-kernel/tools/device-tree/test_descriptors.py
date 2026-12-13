"""TK-VFS-DESCRIPTOR-001. Slot numbers here are ordinary Topal values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


TABLE = KERNEL / "kernel/vfs/descriptors.t"
SLOTS = """
empty-table is vfs descriptors slots-empty
allocate is vfs descriptors slots-open
release is vfs descriptors slots-close
entry is vfs descriptors slots-entry
ref is vfs descriptors slots-reference
mark is vfs descriptors slots-set-flag
replace-image is vfs descriptors slots-exec
retire is vfs descriptors slots-retire
table is vfs descriptors slots-state
answer is vfs descriptors slots-reply
drops is vfs descriptors slots-releases
copy is vfs descriptors slots-duplicate
replace is vfs descriptors slots-replace
distinct is vfs descriptors slots-replace-distinct
report is vfs descriptors slots-report
note is vfs descriptors slots-note
commit is vfs descriptors slots-finish
no-ref : Optional (Int, Int) is None
no-drop : Optional Boolean is None
"""


def answers(*items):
    return "(" + ", ".join(items) + ")"


class Descriptors(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(SLOTS + body, VFS_LIBRARY, [TABLE], answers(*expected))

    def test_allocation(self):
        self.compare("""
a is allocate (empty-table 2, true)
b is allocate (table a, false)
full is allocate (table b, false)
first-close is release (table full, 0)
again is release (table first-close, 0)
reused is allocate (table again, false)
(
  answer a, answer b, answer full, answer first-close, drops first-close,
  answer again, answer reused, entry (table reused, 0), ref (table reused, 1),
  entry (table reused, -1), entry (table reused, 2)
)
""", "Assigned (0, 1, 1)", "Assigned (1, 2, 1)", "NoFreeSlot", "SlotClosed",
            display([(0, 1, 1, True)]), "BadDescriptor", "Assigned (0, 3, 1)",
            display(Some((0, 3, 1, False))), "Some (2, 1)", "None", "None")

    def test_duplicates(self):
        self.compare("""
a is allocate (empty-table 4, true)
b is copy (table a, (0, 2, false))
c is copy (table b, (2, 0, true))
d is copy (table c, (1, 2, true))
full is copy (table d, (2, 1, false))
gone is release (table full, 1)
high is copy (table gone, (0, 2, false))
back is copy (table high, (2, 1, false))
(
  answer b, answer c, answer d, answer full, drops gone, answer high, answer back,
  entry (table back, 0), entry (table back, 1), entry (table back, 2), entry (table back, 3)
)
""", "Assigned (2, 1, 2)", "Assigned (1, 1, 3)", "Assigned (3, 1, 4)",
            "NoFreeSlot", display([(1, 1, 3, False)]), "NoFreeSlot", "Assigned (1, 1, 5)",
            *(display(Some(row)) for row in [
                (0, 1, 1, True), (1, 1, 5, False), (2, 1, 2, False), (3, 1, 4, True),
            ]))

    def test_replacement(self):
        self.compare("""
a is allocate (empty-table 3, true)
b is allocate (table a, true)
bad is replace (table b, (2, 1))
same is replace (table bad, (1, 1))
strict is distinct (table same, (1, 1, false))
swapped is replace (table strict, (0, 1))
alias is distinct (table swapped, (0, 1, true))
extra is replace (table alias, (1, 2))
(
  answer bad, drops bad, answer same, answer strict, entry (table strict, 1),
  answer swapped, drops swapped, entry (table swapped, 1),
  answer alias, drops alias, entry (table alias, 1),
  answer extra, drops extra, ref (table extra, 2)
)
""", "BadDescriptor", "Empty", "KeptSlot 1", "BadArgument",
            display(Some((1, 2, 1, True))), "Assigned (1, 1, 2)", display([(1, 2, 1, True)]),
            display(Some((1, 1, 2, False))), "Assigned (1, 1, 3)", display([(1, 1, 2, False)]),
            display(Some((1, 1, 3, True))), "Assigned (2, 1, 4)", "Empty", "Some (1, 4)")

    def test_bounds(self):
        self.compare("""
a is allocate (empty-table 3, true)
b is table a
(
  answer (copy (b, (8, -1, false))), answer (copy (b, (0, -1, false))),
  answer (copy (b, (0, 3, true))), answer (replace (b, (-1, 0))),
  answer (replace (b, (0, -1))), answer (replace (b, (0, 3))),
  answer (replace (b, (2, 2))), answer (distinct (b, (2, 2, false))),
  answer (mark (b, (2, true))), answer (release (b, -1)),
  answer (allocate (empty-table 0, true)), answer (allocate (empty-table -1, false))
)
""", "BadDescriptor", "BadArgument", "BadArgument", "BadDescriptor",
            "BadDescriptor", "BadDescriptor", "BadDescriptor", "BadArgument",
            "BadDescriptor", "BadDescriptor", "NoTable", "NoTable")

    def test_sixteen(self):
        # The selected x86-64 limit. Fill every slot, then reuse a middle
        # slot and finally a standard slot without reordering the survivors.
        lines = ["base is empty-table 16"]
        for i in range(16):
            previous = "base" if i == 0 else f"table item{i - 1}"
            lines.append(f"item{i} is allocate ({previous}, false)")
        self.compare("\n".join(lines) + """
full is allocate (table item15, false)
gone is release (table full, 7)
a is copy (table gone, (0, 8, false))
b is copy (table a, (15, 7, false))
first-close is release (table b, 0)
c is allocate (table first-close, true)
(
  answer item15, answer full, answer a, answer b, answer c,
  ref (table c, 6), ref (table c, 7), ref (table c, 8), ref (table c, 15)
)
""", "Assigned (15, 16, 1)", "NoFreeSlot", "NoFreeSlot", "Assigned (7, 16, 2)",
            "Assigned (0, 17, 1)", "Some (7, 1)", "Some (16, 2)", "Some (9, 1)", "Some (16, 1)")

    def test_exec(self):
        self.compare("""
a is allocate (empty-table 6, false)
b is allocate (table a, true)
c is copy (table b, (0, 0, true))
d is copy (table c, (1, 0, true))
e is copy (table d, (0, 0, false))
marked is mark (table e, (0, true))
saved is replace-image (table marked, false)
changed is replace-image (table saved, true)
new is copy (table changed, (4, 0, false))
end is retire (table new)
(
  answer marked, entry (table marked, 0), entry (table marked, 4),
  answer saved, drops saved, ref (table saved, 1), answer changed, drops changed,
  ref (table changed, 0), ref (table changed, 1), ref (table changed, 4),
  answer new, answer end, table end, drops end, answer (retire (table end))
)
""", "FlagChanged", display(Some((0, 1, 1, True))), display(Some((4, 1, 3, False))),
            "ImageRetained", "Empty", "Some (2, 1)", "ImageReplaced",
            display([(0, 1, 1, False), (1, 2, 1, False), (2, 1, 2, False), (3, 2, 2, True)]),
            "None", "None", "Some (1, 3)", "Assigned (0, 1, 4)", "TableReleased",
            "RetiredTable", display([(0, 1, 4, False), (4, 1, 3, True)]), "NoTable")

    def test_owner_replies(self):
        self.compare("""
base is empty-table 3
proposed is allocate (base, true)
absent is report no-ref
missing is commit (base, (proposed, absent))
wrong is commit (base, (proposed, report (Some (2, 1))))
a is commit (base, (proposed, report (Some (1, 1))))
b is commit (table a, (allocate (table a, true), report (Some (2, 1))))
current is table b
swap is replace (current, (0, 1))
acquired is report (Some (1, 2))
target is ref (current, 1)
refused is commit (current, (swap, note (acquired, (1, target, Some false))))
accepted is commit (current, (swap, note (acquired, (1, target, Some true))))
(
  answer missing, ref (table missing, 0), answer wrong, answer a, answer b,
  answer (commit (current, (swap, acquired))), answer refused, drops refused,
  ref (table refused, 1), answer accepted, drops accepted, ref (table accepted, 1)
)
""", "OwnerMismatch", "None", "OwnerMismatch", "Assigned (0, 1, 1)", "Assigned (1, 2, 1)",
            "OwnerMismatch", "OwnerMismatch", "Empty", "Some (2, 1)", "Assigned (1, 1, 2)",
            display([(1, 2, 1, True)]), "Some (1, 2)")

    def test_release_order(self):
        self.compare("""
a is allocate (empty-table 4, true)
b is copy (table a, (0, 0, true))
base is table b
plan is replace-image (base, true)
first-ref is ref (base, 0)
last-ref is ref (base, 1)
none is report no-ref
first-row is note (none, (0, first-ref, Some false))
last-row is note (none, (1, last-ref, Some true))
ok is note (first-row, (1, last-ref, Some true))
backwards is note (last-row, (0, first-ref, Some false))
extra is note (ok, (1, last-ref, Some true))
missing is note (none, (2, no-ref, Some true))
unconfirmed is note (none, (0, first-ref, no-drop))
bad is note (unconfirmed, (1, last-ref, Some true))
accepted is commit (base, (plan, ok))
(
  answer (commit (base, (plan, first-row))), answer (commit (base, (plan, backwards))),
  answer (commit (base, (plan, extra))), answer (commit (base, (plan, missing))),
  answer (commit (base, (plan, bad))), answer accepted, drops accepted,
  ref (table accepted, 0), ref (table accepted, 1)
)
""", *(["OwnerMismatch"] * 5), "ImageReplaced",
            display([(0, 1, 1, False), (1, 1, 2, True)]), "None", "None")

    def test_stale(self):
        # Even a correct receipt must not overwrite an intervening change.
        self.compare("""
opened is allocate (empty-table 4, false)
base is table opened
proposed is copy (base, (0, 0, true))
expected is report (Some (1, 2))
updated is table (mark (base, (0, true)))
changed is commit (updated, (proposed, expected))
held is table proposed
removed is table (release (held, 1))
old-serial is commit (removed, (proposed, expected))
other is table (release (table (allocate (base, false)), 1))
old-owner is commit (other, (proposed, expected))
good is commit (base, (proposed, expected))
(
  answer changed, entry (table changed, 0), ref (table changed, 1),
  answer old-serial, answer (copy (table old-serial, (0, 0, true))),
  answer old-owner, answer (allocate (table old-owner, false)),
  answer good, answer (commit (table good, (proposed, expected)))
)
""", "OwnerMismatch", display(Some((0, 1, 1, True))), "None",
            "OwnerMismatch", "Assigned (1, 1, 3)", "OwnerMismatch", "Assigned (1, 3, 1)",
            "Assigned (1, 1, 2)", "OwnerMismatch")


if __name__ == "__main__":
    unittest.main()
