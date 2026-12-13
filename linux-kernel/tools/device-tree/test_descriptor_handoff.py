"""TK-VFS-DESCRIPTOR-HANDOFF-001 and TK-X64-DESCRIPTOR-HANDOFF-001."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptors import SLOTS, TABLE, answers
from test_device_tree import display
from test_immutable_file import FILE, MAX, data
from test_namespace import BOOT, LIBRARIES, TREE


INITIAL = SLOTS + """
layout is vfs descriptor-arguments descriptor-inheritance
owners is vfs descriptor-arguments descriptor-inherited-owners
binding is vfs descriptor-arguments descriptor-results
inherit is vfs descriptors slots-handoff
after is vfs descriptors slots-after-handoff
confirmed is vfs descriptors slots-handoff-reference
profile is layout ()
codes is binding ()
limit is codes limit
statuses is profile statuses
original is empty-table limit
empty : List (Int, Int) is Empty
streams is empty append (1, 1) append (2, 1) append (3, 1)
receipts is owners (streams, Some (4, 1))
"""
FILE_OWNER = f"""
open-file is vfs immutable-file file-open-slot
read-file is vfs immutable-file file-read-slot
share-file is vfs immutable-file file-copy-slot
close-file is vfs immutable-file file-close-slot
owner is vfs immutable-file file-state
reply is vfs immutable-file file-reply
offer is vfs immutable-file file-prepare-handoff
receipt is vfs immutable-file file-handoff-reference
finish is vfs immutable-file file-finish-handoff
describe is vfs immutable-file file-slot-metadata
bytes : List Int is {display(b"abcd")}
facts is Some (5, false, 4, 493, 1)
old is Some (77, 1)
opened is open-file ((Some 77, {MAX}, 256), (facts, Some bytes))
prefix is read-file (owner opened, (old, 2, Some 2))
previous is owner prefix
"""
MODULES = [ADAPTER, TABLE, FILE]


class DescriptorHandoff(PublishedComparison):
    def test_table(self):
        self.compare_text(INITIAL + """
done is inherit ((original, limit), (statuses, receipts))
current is after done
next-slot is allocate (current, (false, 0))
(
  limit, profile file-slot, profile file-owner,
  entry (current, 0), entry (current, 1), entry (current, 2), entry (current, 3),
  status-of (current, 0), status-of (current, 1), status-of (current, 2), status-of (current, 3),
  confirmed (done, 3), confirmed (done, 4), answer next-slot
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            "16", "3", "4", *(f"Some ({i}, {i + 1}, 1, false)" for i in range(4)),
            "Some 0", "Some 1", "Some 1", "Some 32768", "Some (4, 1)",
            "None", "Assigned (4, 5, 1)",
        ))

    def test_transfer(self):
        self.compare_text(INITIAL + FILE_OWNER + """
objects is linux boot-namespace boot-objects
make-tree is vfs namespace namespace-tree
observe is vfs namespace namespace-object
metadata is vfs namespace namespace-metadata
tree is make-tree (objects (entry-count bytes, false), 255)
member is metadata (tree, observe (tree, Some 5))
pending is offer ((previous, (77, 1)), (profile file-owner, member))
reports is owners (streams, receipt pending)
done is inherit ((original, limit), (statuses, reports))
current is after done
pair is confirmed (done, profile file-slot)
moved is finish (pending, pair)
foreign is read-file (moved, (old, 1, Some 1))
progress is read-file (owner foreign, (ref (current, 3), 2, Some 2))
(
  reply prefix, receipt pending, pair, describe (moved, pair), describe (moved, old),
  reply foreign, reply progress, status-of (current, 3), flag-of (current, 3)
)
""", LIBRARIES, [BOOT, *MODULES, TREE], answers(
            data(0, b"ab", 2), "Some (4, 1)", "Some (4, 1)", "Some (5, false, 4, 493, 1)",
            "None", "NoFileReference", data(2, b"cd", 4), "Some 32768", "Some false",
        ))

    def test_rejection(self):
        self.compare_text(INITIAL + """
start is (original, limit)
absent is inherit (start, (statuses, owners (streams, no-ref)))
short is inherit (start, (statuses, streams))
long is inherit (start, (statuses, receipts append (5, 1)))
repeated is inherit (start, (statuses, streams append (3, 1)))
stale is inherit (start, (statuses, streams append (4, 2)))
none : List Int is Empty
invalid is none append 0 append 1 append 1 append (-1)
bad is inherit (start, (invalid, receipts))
unused is inherit (start, (none, empty))
(
  confirmed (absent, 0), confirmed (short, 0), confirmed (long, 0),
  confirmed (repeated, 0), confirmed (stale, 0), confirmed (stale, 3),
  entry (after stale, 0), entry (after stale, 3), entry (after bad, 0),
  entry (after repeated, 0), entry (after short, 0), entry (after long, 0),
  answer (allocate (after stale, (false, 0))), unused
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            *(["None"] * 12), "Assigned (0, 1, 1)", "OriginalSlots Slots (16, 1, Empty, Empty)",
        ))

    def test_used(self):
        self.compare_text(INITIAL + """
request is (statuses, receipts)
done is inherit ((original, limit), request)
second is inherit ((after done, limit), request)
used is table (allocate (original, (false, 0)))
cleared is table (release (used, 0))
retry is inherit ((cleared, limit), request)
retired is inherit ((table (retire original), limit), request)
different is inherit ((original, 15), request)
small is inherit ((empty-table 3, 3), request)
(
  confirmed (second, 3), ref (after second, 3), status-of (after second, 3),
  answer (allocate (after second, (false, 0))),
  confirmed (retry, 0), answer (allocate (after retry, (false, 0))),
  confirmed (retired, 0), answer (allocate (after retired, (false, 0))),
  entry (after different, 0), entry (after small, 0)
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            "None", "Some (4, 1)", "Some 32768", "Assigned (4, 5, 1)",
            "None", "Assigned (0, 2, 1)", "None", "NoTable", "None", "None",
        ))

    def test_file_rejection(self):
        self.compare_text(FILE_OWNER + """
prior is (previous, (77, 1))
missing : Optional (Int, Boolean, Int, Int, Int) is None
shared is owner (share-file (previous, old))
alone is owner (close-file (shared, Some (77, 2)))
closed is owner (close-file (previous, old))
expected is (4, facts)
wrong is offer (prior, (4, Some (9, false, 4, 493, 1)))
pending is offer (prior, expected)
unconfirmed : Optional (Int, Int) is None
retained is finish (wrong, Some (4, 1))
mismatch is finish (pending, Some (4, 2))
(
  receipt (offer ((previous, (76, 1)), expected)),
  receipt (offer ((previous, (77, 2)), expected)),
  receipt (offer ((shared, (77, 1)), expected)),
  receipt (offer ((alone, (77, 1)), expected)),
  receipt (offer ((closed, (77, 1)), expected)),
  receipt (offer (prior, (0, facts))), receipt (offer (prior, (4, missing))),
  receipt wrong, receipt (offer (prior, (4, Some (5, true, 4, 493, 1)))),
  receipt (offer (prior, (4, Some (5, false, 5, 493, 1)))),
  receipt (offer (prior, (4, Some (5, false, 4, 420, 1)))),
  receipt (offer (prior, (4, Some (5, false, 4, 493, 2)))),
  receipt pending, describe (retained, old), describe (mismatch, old),
  describe (finish (pending, Some (5, 1)), old),
  reply (read-file (finish (pending, unconfirmed), (old, 2, Some 2)))
)
""", VFS_LIBRARY, [FILE], answers(
            *(["None"] * 12), "Some (4, 1)", *(["Some (5, false, 4, 493, 1)"] * 3),
            data(2, b"cd", 4),
        ))

    def test_limits(self):
        # A two-byte quantum and a five-byte offset limit distinguish
        # preservation from silently applying the usual target defaults.
        self.compare_text(FILE_OWNER + """
small is open-file ((Some 77, 5, 2), (facts, Some bytes))
pending is offer ((owner small, (77, 1)), (4, facts))
selected is Some (4, 1)
moved is finish (pending, selected)
a is read-file (moved, (selected, 4, Some 2))
b is read-file (owner a, (selected, 4, Some 2))
c is read-file (owner b, (selected, 2, Some 2))
(reply a, reply b, reply c)
""", VFS_LIBRARY, [FILE], answers(
            data(0, b"ab", 2), "InvalidFileInterval", data(2, b"cd", 4),
        ))

    def test_rollback(self):
        self.compare_text(INITIAL + FILE_OWNER + """
acquired is vfs immutable-file file-acquired
pending is offer ((previous, (77, 1)), (profile file-owner, facts))
out-of-order is empty append (1, 1) append (3, 1) append (2, 1)
wrong is owners (out-of-order, receipt pending)
failed is inherit ((original, limit), (statuses, wrong))
rolled is finish (pending, confirmed (failed, profile file-slot))
again is offer ((rolled, (77, 1)), (profile file-owner, facts))
correct is owners (streams, receipt again)
done is inherit ((after failed, limit), (statuses, correct))
current is after done
moved is finish (again, confirmed (done, profile file-slot))
plan is copy (current, (3, 0, false))
shared is share-file (moved, ref (current, 3))
live is table (commit (current, (plan, report (acquired shared))))
a is read-file (owner shared, (ref (live, 4), 1, Some 1))
b is read-file (owner a, (ref (live, 3), 1, Some 1))
(
  confirmed (failed, 0), ref (after failed, 3), describe (rolled, old),
  describe (rolled, Some (4, 1)), ref (live, 4), status-of (live, 4),
  reply a, reply b
)
""", VFS_LIBRARY, MODULES, answers(
            "None", "None", "Some (5, false, 4, 493, 1)", "None", "Some (4, 2)",
            "Some 32768", data(2, b"c", 3), data(3, b"d", 4),
        ))


if __name__ == "__main__":
    unittest.main()
