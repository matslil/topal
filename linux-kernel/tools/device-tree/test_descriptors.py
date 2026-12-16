"""TK-VFS-DESCRIPTOR-001. Slot numbers here are ordinary Topal values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import FILE, MAX, data
from test_namespace import BIN_ROWS


TABLE = KERNEL / "kernel/vfs/descriptors.t"
SLOTS = """
empty-table is vfs descriptors slots-empty
allocate is vfs descriptors slots-open
release is vfs descriptors slots-close
entry is vfs descriptors slots-entry
flag-of is vfs descriptors slots-flag
status-of is vfs descriptors slots-status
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
opening is vfs descriptors slots-opening
no-ref : Optional (Int, Int) is None
no-drop : Optional Boolean is None
"""


FILES = f"""
open-file is vfs immutable-file file-open-slot
share-file is vfs immutable-file file-copy-slot
close-file is vfs immutable-file file-close-slot
read-file is vfs immutable-file file-read-slot
owner is vfs immutable-file file-state
reply is vfs immutable-file file-reply
acquired is vfs immutable-file file-acquired
released is vfs immutable-file file-release-outcome
bytes : List Int is {display(b"abcd")}
objects is (Some (5, false, 4, 493, 1), Some bytes)
maximum : Int is {MAX}
base is empty-table 16
first-plan is allocate (base, (true, 0))
opened is open-file ((opening first-plan, maximum, 256), objects)
first-table is table (commit (base, (first-plan, report (acquired opened))))
"""

DIRECTORIES = """
measure is vfs dirent64 dirent64-listing
open-dir is vfs directory directory-open-slot
share-dir is vfs directory directory-copy-slot
close-dir is vfs directory directory-close-slot
read-dir is vfs directory directory-read-slot
dir-state is vfs directory directory-state
dir-reply is vfs directory directory-reply
dir-acquired is vfs directory directory-acquired
dir-released is vfs directory directory-release-outcome
"""


def answers(*items):
    return "(" + ", ".join(items) + ")"


class Descriptors(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(SLOTS + body, VFS_LIBRARY, [TABLE], answers(*expected))

    def test_allocation(self):
        self.compare("""
a is allocate (empty-table 2, (true, 0))
b is allocate (table a, (false, 0))
full is allocate (table b, (false, 0))
first-close is release (table full, 0)
again is release (table first-close, 0)
reused is allocate (table again, (false, 0))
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
a is allocate (empty-table 4, (true, 0))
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
a is allocate (empty-table 3, (true, 0))
b is allocate (table a, (true, 0))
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
a is allocate (empty-table 3, (true, 0))
b is table a
(
  answer (copy (b, (8, -1, false))), answer (copy (b, (0, -1, false))),
  answer (copy (b, (0, 3, true))), answer (replace (b, (-1, 0))),
  answer (replace (b, (0, -1))), answer (replace (b, (0, 3))),
  answer (replace (b, (2, 2))), answer (distinct (b, (2, 2, false))),
  answer (mark (b, (2, true))), answer (release (b, -1)),
  answer (allocate (empty-table 0, (true, 0))), answer (allocate (empty-table -1, (false, 0)))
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
            lines.append(f"item{i} is allocate ({previous}, (false, 0))")
        self.compare("\n".join(lines) + """
full is allocate (table item15, (false, 0))
gone is release (table full, 7)
a is copy (table gone, (0, 8, false))
b is copy (table a, (15, 7, false))
first-close is release (table b, 0)
c is allocate (table first-close, (true, 0))
(
  answer item15, answer full, answer a, answer b, answer c,
  ref (table c, 6), ref (table c, 7), ref (table c, 8), ref (table c, 15)
)
""", "Assigned (15, 16, 1)", "NoFreeSlot", "NoFreeSlot", "Assigned (7, 16, 2)",
            "Assigned (0, 17, 1)", "Some (7, 1)", "Some (16, 2)", "Some (9, 1)", "Some (16, 1)")

    def test_exec(self):
        self.compare("""
a is allocate (empty-table 6, (false, 0))
b is allocate (table a, (true, 0))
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
proposed is allocate (base, (true, 0))
absent is report no-ref
missing is commit (base, (proposed, absent))
wrong is commit (base, (proposed, report (Some (2, 1))))
a is commit (base, (proposed, report (Some (1, 1))))
b is commit (table a, (allocate (table a, (true, 0)), report (Some (2, 1))))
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
a is allocate (empty-table 4, (true, 0))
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
wrong-slot is note (first-row, (2, last-ref, Some true))
wrong-ref is note (first-row, (1, first-ref, Some true))
missing is note (none, (2, no-ref, Some true))
unconfirmed is note (none, (0, first-ref, no-drop))
bad is note (unconfirmed, (1, last-ref, Some true))
accepted is commit (base, (plan, ok))
(
  answer (commit (base, (plan, first-row))), answer (commit (base, (plan, backwards))),
  answer (commit (base, (plan, extra))), answer (commit (base, (plan, missing))),
  answer (commit (base, (plan, wrong-slot))), answer (commit (base, (plan, wrong-ref))),
  answer (commit (base, (plan, bad))), answer accepted, drops accepted,
  ref (table accepted, 0), ref (table accepted, 1)
)
""", *(["OwnerMismatch"] * 7), "ImageReplaced",
            display([(0, 1, 1, False), (1, 1, 2, True)]), "None", "None")

    def test_stale(self):
        # Even a correct receipt must not overwrite an intervening change.
        self.compare("""
opened is allocate (empty-table 4, (false, 0))
base is table opened
proposed is copy (base, (0, 0, true))
expected is report (Some (1, 2))
updated is table (mark (base, (0, true)))
changed is commit (updated, (proposed, expected))
held is table proposed
removed is table (release (held, 1))
old-serial is commit (removed, (proposed, expected))
other is table (release (table (allocate (base, (false, 0))), 1))
old-owner is commit (other, (proposed, expected))
good is commit (base, (proposed, expected))
larger is table (allocate (empty-table 5, (false, 0)))
(
  answer changed, entry (table changed, 0), ref (table changed, 1),
  answer old-serial, answer (copy (table old-serial, (0, 0, true))),
  answer old-owner, answer (allocate (table old-owner, (false, 0))),
  answer good, answer (commit (table good, (proposed, expected))),
  answer (commit (larger, (proposed, expected)))
)
""", "OwnerMismatch", display(Some((0, 1, 1, True))), "None",
            "OwnerMismatch", "Assigned (1, 1, 3)", "OwnerMismatch", "Assigned (1, 3, 1)",
            "Assigned (1, 1, 2)", "OwnerMismatch", "OwnerMismatch")

    def test_file_owners(self):
        # Independent opens begin at zero. Only the duplicate sees the
        # first read, and successful exec preserves that alias's position.
        self.compare_text(SLOTS + FILES + """
second-plan is allocate (first-table, (false, 0))
other is open-file ((opening second-plan, maximum, 256), objects)
two is table (commit (first-table, (second-plan, report (acquired other))))
third-plan is copy (two, (0, 0, false))
shared is share-file (owner opened, ref (two, 0))
three is table (commit (two, (third-plan, report (acquired shared))))
a is read-file (owner shared, (ref (three, 0), 2, Some 2))
b is read-file (owner other, (ref (three, 1), 1, Some 1))
c is read-file (owner a, (ref (three, 2), 1, Some 1))
old is ref (three, 0)
closed is close-file (owner c, old)
seen is note (report no-ref, (0, old, released closed))
after is commit (three, (replace-image (three, true), seen))
live is table after
stale is read-file (owner closed, (old, 1, Some 1))
missing is read-file (owner stale, (ref (live, 0), 1, Some 1))
d is read-file (owner missing, (ref (live, 2), 1, Some 1))
e is read-file (owner b, (ref (live, 1), 2, Some 2))
(
  ref (three, 0), ref (three, 1), ref (three, 2), opening third-plan,
  reply a, reply b, reply c, reply closed, answer after, drops after,
  reply stale, reply missing, reply d, reply e
)
""", VFS_LIBRARY, [TABLE, FILE], answers(
            "Some (1, 1)", "Some (2, 1)", "Some (1, 2)", "None",
            data(0, b"ab", 2), data(0, b"a", 1), data(2, b"c", 3), "FileClosed",
            "ImageReplaced", display([(0, 1, 1, False)]), "NoFileReference",
            "NoFileReference", data(3, b"d", 4), data(1, b"bc", 3),
        ))

    def test_cross_owner_replacement(self):
        # Replace an occupied file slot with an alias of a directory whose
        # first two records have already been read. Check final close on both.
        self.compare_text(SLOTS + FILES + DIRECTORIES + f"""
{self.bind_rows("rows", BIN_ROWS)}
second-plan is allocate (first-table, (false, 0))
dir is open-dir (opening second-plan, measure rows)
two is table (commit (first-table, (second-plan, report (dir-acquired dir))))
file-ref is ref (two, 0)
dir-ref is ref (two, 1)
prefix is read-dir (dir-state dir, (dir-ref, (48, 48, true)))
swap is replace (two, (1, 0))
alias is share-dir (dir-state prefix, dir-ref)
closed is close-file (owner opened, file-ref)
both is note (report (dir-acquired alias), (0, file-ref, released closed))
swapped is commit (two, (swap, both))
live is table swapped
old is read-file (owner closed, (file-ref, 1, Some 1))
copied is ref (live, 0)
suffix is read-dir (dir-state alias, (copied, (32, 32, true)))
last is read-dir (dir-state suffix, (dir-ref, (32, 32, true)))
first-close is close-dir (dir-state last, copied)
final-close is close-dir (dir-state first-close, dir-ref)
first-row is note (report no-ref, (0, copied, dir-released first-close))
done is note (first-row, (1, dir-ref, dir-released final-close))
end is commit (live, (retire live, done))
(
  dir-reply prefix, reply closed, answer swapped, drops swapped, entry (live, 0),
  reply old, dir-reply suffix, dir-reply last, dir-reply first-close,
  dir-reply final-close, answer end, table end, drops end
)
""", VFS_LIBRARY, [TABLE, CURSOR, ENCODER, FILE], answers(
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)", "FileReleased",
            "Assigned (0, 2, 2)", display([(0, 1, 1, True)]), display(Some((0, 2, 2, False))),
            "NoFileReference", "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)",
            "DirectoryRead Retained (DirectoryEnd, 3)", "ReferenceClosed", "DirectoryReleased",
            "TableReleased", "RetiredTable", display([(0, 2, 2, False), (1, 2, 1, True)]),
        ))

    def test_refused_owner(self):
        # The file owner rejects a size mismatch. Keep the existing description
        # and both counters. No unconfirmed close can remove the survivor.
        self.compare_text(SLOTS + FILES + """
p is allocate (first-table, (false, 0))
bad is open-file ((opening p, maximum, 256), (Some (5, false, 5, 493, 1), Some bytes))
rejected is commit (first-table, (p, report (acquired bad)))
original is table rejected
wrong is close-file (owner opened, ref (original, 1))
ignored is note (report no-ref, (0, ref (original, 0), released wrong))
unconfirmed is commit (original, (release (original, 0), ignored))
live is table unconfirmed
a is read-file (owner opened, (ref (live, 0), 2, Some 2))
retry is allocate (live, (false, 0))
good is open-file ((opening retry, maximum, 256), objects)
after is commit (live, (retry, report (acquired good)))
b is read-file (owner good, (ref (table after, 1), 2, Some 2))
(
  reply bad, answer rejected, ref (original, 1), reply wrong, answer unconfirmed,
  reply a, answer after, reply b
)
""", VFS_LIBRARY, [TABLE, FILE], answers(
            "InvalidBacking", "OwnerMismatch", "None", "NoFileReference", "OwnerMismatch",
            data(0, b"ab", 2), "Assigned (1, 2, 1)", data(0, b"ab", 2),
        ))


if __name__ == "__main__":
    unittest.main()
