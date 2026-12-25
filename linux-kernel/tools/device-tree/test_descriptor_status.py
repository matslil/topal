"""TK-VFS-DESCRIPTION-STATUS-001. Ordinary slot and description values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptors import SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_immutable_file import FILE, data
from test_namespace import BOOT, TREE
from test_open_flags import ADMIT, CLOEXEC, FLAGS, LARGEFILE, NOCTTY, NOFOLLOW, NONBLOCK
from test_open_path import FILES, LIBRARIES, POLICY


class DescriptionStatus(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(SLOTS + body, VFS_LIBRARY, [TABLE], answers(*expected))

    def test_capacity(self):
        # Write intent on the immutable view has no status candidate.
        self.compare("""
plan is vfs descriptors slots-open-path
none : Optional Int is None
base is empty-table 1
bad is allocate (base, (true, -1))
pending is plan ((base, none), (true, true))
incorrect is commit (base, (pending, report (Some (1, 1))))
empty is commit (base, (pending, report no-ref))
ready is plan ((table incorrect, Some 0), (true, false))
live is table (commit (base, (ready, report (Some (1, 1)))))
full is plan ((live, none), (true, true))
(
  answer bad, answer pending, opening pending, ref (table pending, 0),
  status-of (table pending, 0), answer incorrect, answer empty, answer ready,
  flag-of (live, 0), status-of (live, 0), answer full, status-of (table full, 0)
)
""", "BadArgument", "CheckOnly 1", "Some 1", "None", "None",
            "OwnerMismatch", "OwnerMismatch", "Assigned (0, 1, 1)", "Some false",
            "Some 0", "NoFreeSlot", "Some 0")

    def test_stale_status(self):
        self.compare("""
base is empty-table 2
a is table (allocate (base, (false, 0)))
b is table (allocate (base, (false, 1)))
proposal is copy (a, (0, 1, false))
receipt is report (Some (1, 2))
bad is commit (b, (proposal, receipt))
good is commit (a, (proposal, receipt))
(
  entry (a, 0), entry (b, 0), answer bad, ref (table bad, 1),
  status-of (table bad, 0), answer good, status-of (table good, 1)
)
""", display(Some((0, 1, 1, False))), display(Some((0, 1, 1, False))),
            "OwnerMismatch", "None", "Some 1", "Assigned (1, 1, 2)", "Some 0")

    def test_replacement(self):
        # The target has a different status and a surviving alias.
        self.compare("""
a is table (allocate (empty-table 4, (true, 34816)))
b is table (allocate (a, (false, 32768)))
both is table (copy (b, (1, 2, true)))
change is replace (both, (0, 1))
recorded is note (report (Some (1, 2)), (1, ref (both, 1), Some false))
live is table (commit (both, (change, recorded)))
replaced is replace (live, (1, 0))
after is table replaced
closed is release (after, 2)
new is table (allocate (table closed, (false, 1)))
end is table (retire new)
(
  drops change, status-of (live, 0), status-of (live, 1), status-of (live, 2),
  flag-of (live, 0), flag-of (live, 1), flag-of (live, 2),
  drops replaced, status-of (after, 0), drops closed, status-of (table closed, 2),
  status-of (new, 2), status-of (new, 0), status-of (end, 0), flag-of (end, 0)
)
""", display([(1, 2, 1, False)]), "Some 34816", "Some 34816", "Some 32768",
            "Some true", "Some false", "Some true", display([(0, 1, 1, False)]),
            "Some 34816", display([(2, 2, 2, True)]), "None",
            "Some 1", "Some 34816", "None", "None")

    def test_shared_position(self):
        word = NOCTTY | NONBLOCK | NOFOLLOW | CLOEXEC
        self.compare_text(ADMIT + FILES + f"""
share-file is vfs immutable-file file-copy-slot
close-file is vfs immutable-file file-close-slot
released is vfs immutable-file file-release-outcome
start is empty-table 3
name : List Int is {display(b"/bin/busybox")}
mode is decode {word}
request is prepare ((name append 0, 4096), intent mode)
slot is plan ((start, status mode), select-slot request)
target is check ((tree, absent), (request, opening slot))
result is access (target, offered? (inputs target))
opened is open-file ((selected-id result, maximum, 256), backing (result, member))
one is table (commit (start, (slot, report (acquired opened))))
p is copy (one, (0, 1, false))
shared is share-file (owner opened, ref (one, 0))
two is table (commit (one, (p, report (acquired shared))))
a is read-file (owner shared, (ref (two, 0), 2, Some 2))
clear is table (mark (two, (0, false)))
marked is table (mark (clear, (1, true)))
saved is table (replace-image (marked, false))
lost is ref (saved, 1)
closed is close-file (owner a, lost)
seen is note (report no-ref, (1, lost, released closed))
after is commit (saved, (replace-image (saved, true), seen))
live is table after
b is read-file (owner closed, (ref (live, 0), 2, Some 2))
last is close-file (owner b, ref (live, 0))
receipt is note (report no-ref, (0, ref (live, 0), released last))
finished is commit (live, (release (live, 0), receipt))
reused is table (allocate (table finished, (false, 32768)))
(
  status-of (two, 0), status-of (two, 1), flag-of (two, 0), flag-of (two, 1), reply a,
  flag-of (saved, 0), flag-of (saved, 1), status-of (saved, 1),
  answer after, status-of (live, 1), status-of (live, 0), reply b,
  answer finished, status-of (table finished, 0), ref (reused, 0), status-of (reused, 0)
)
""", LIBRARIES, [BOOT, POLICY, TABLE, FILE, TREE, FLAGS], answers(
            "Some 165888", "Some 165888", "Some true", "Some false", data(0, b"ab", 2),
            "Some false", "Some true", "Some 165888", "ImageReplaced", "None",
            "Some 165888", data(2, b"cd", 4), "SlotClosed", "None", "Some (2, 1)",
            display(Some(LARGEFILE)),
        ))


if __name__ == "__main__":
    unittest.main()
