"""TK-VFS-DESCRIPTOR-RESULT-001 and TK-X64-DESCRIPTOR-RESULT-001 on fixed tables."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, ARGS
from test_descriptor_control import ADAPTER as FCNTL
from test_descriptors import FILES, TABLE, answers
from test_immutable_file import FILE, data


RESULTS = ARGS + """
decode is vfs fcntl decode-fcntl
control is vfs descriptors slots-control
codes-for is vfs descriptor-arguments descriptor-results
codes is codes-for ()
finish is vfs descriptors slots-return
state is vfs descriptors slots-return-state
result is vfs descriptors slots-return-value
nothing is report no-ref
start is empty-table 16
"""


class DescriptorResults(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(RESULTS + body, VFS_LIBRARY, [ADAPTER, TABLE, FCNTL], answers(*expected))

    def test_assignment(self):
        self.compare("""
p is allocate (start, (true, 34816))
missing is finish ((start, p, nothing), codes)
good is finish ((start, p, report (Some (1, 1))), codes)
live is state good
same is finish ((live, selected-replace (live, dup-two (0, 4294967296)), nothing), codes)
change is control (live, decode (0, 2, 0))
cleared is finish ((live, change, nothing), codes)
after is state cleared
before is finish ((live, control (live, decode (0, 1, 0)), nothing), codes)
flag is finish ((after, control (after, decode (0, 1, 0)), nothing), codes)
status is finish ((after, control (after, decode (0, 3, 0)), nothing), codes)
(
  result missing, ref (state missing, 0), result good, result same,
  flag-of (state same, 0), result before, result cleared, result flag, result status
)
""", "None", "None", "Some 0", "Some 0", "Some true", "Some 1", "Some 0",
            "Some 0", "Some 34816")

    def test_errors(self):
        # Occupy slot 15. A valid minimum of 15 has no space above it.
        self.compare("""
one is table (allocate (start, (false, 0)))
last is control (one, decode (0, 1030, 15))
placed is finish ((one, last, report (Some (1, 2))), codes)
live is state placed
full is control (live, decode (0, 0, 15))
bad is control (live, decode (0, 0, 16))
dead is control (live, decode (2, 0, 16))
equal is selected-replace (live, dup-three (2, 2, 0))
unknown is control (live, decode (0, 4, 0))
outside is selected-replace (live, dup-two (0, 16))
failed is finish ((live, selected-replace (live, dup-two (1, 15)), nothing), codes)
(
  result placed, result (finish ((live, full, nothing), codes)),
  result (finish ((live, bad, nothing), codes)), result (finish ((live, dead, nothing), codes)),
  result (finish ((live, equal, nothing), codes)), result (finish ((live, unknown, nothing), codes)),
  result (finish ((live, outside, nothing), codes)), result failed, entry (state failed, 15)
)
""", "Some 15", "Some -24", "Some -22", "Some -9", "Some -22", "Some -22",
            "Some -9", "Some -9", "Some (15, 1, 2, true)")

    def test_private(self):
        # A complete lifecycle receipt still cannot return a descriptor
        # result. The ordinary exec owner remains responsible for it.
        self.compare("""
live is table (allocate (start, (true, 0)))
old is ref (live, 0)
confirmed is note (nothing, (0, old, Some true))
filtered is finish ((live, replace-image (live, true), confirmed), codes)
done is finish ((live, retire live, confirmed), codes)
pipe is control (live, decode (0, 1032, 0))
invalid is selected-copy (live, fd (-1))
request is vfs descriptors slots-open-path
no-status : Optional Int is None
check is request ((live, no-status), (true, false))
absent is request ((live, Some 0), (false, false))
small is empty-table 1
wrong is finish ((small, allocate (small, (false, 0)), report (Some (1, 1))), codes)
(
  result filtered, ref (state filtered, 0), result done, ref (state done, 0),
  result (finish ((live, pipe, nothing), codes)), result (finish ((live, invalid, nothing), codes)),
  result (finish ((live, check, report (Some (2, 1))), codes)),
  result (finish ((live, absent, nothing), codes)), result wrong, ref (state wrong, 0)
)
""", "None", "Some (1, 1)", "None", "Some (1, 1)", *(["None"] * 6))

    def test_status(self):
        # Synthetic width boundaries alone do not admit these flags for open.
        self.compare("""
maximum is table (allocate (start, (false, 4294967295)))
wide is allocate (start, (false, 4294967296))
refused is finish ((start, wide, report (Some (1, 1))), codes)
larger is table wide
query is decode (0, 3, 0)
a is finish ((maximum, control (maximum, query), nothing), codes)
b is finish ((larger, control (larger, query), nothing), codes)
stale is finish ((larger, control (maximum, query), nothing), codes)
(
  result a, result b, status-of (state b, 0), result stale, status-of (state stale, 0),
  result refused, ref (state refused, 0)
)
""", "Some 4294967295", "None", "Some 4294967296", "None", "Some 4294967296", "None", "None")

    def test_replacement(self):
        self.compare("""
one is table (allocate (start, (false, 34816)))
live is table (allocate (one, (false, 0)))
p is selected-replace (live, dup-three (0, 1, 524288))
retain is report (Some (1, 2))
old is ref (live, 1)
missing is finish ((live, p, retain), codes)
wrong is finish ((live, p, note (retain, (1, old, Some false))), codes)
good is finish ((live, p, note (retain, (1, old, Some true))), codes)
(
  result missing, ref (state missing, 1), result wrong, ref (state wrong, 1),
  result good, entry (state good, 1), status-of (state good, 1)
)
""", "None", "Some (2, 1)", "None", "Some (2, 1)",
            "Some 1", "Some (1, 1, 2, true)", "Some 34816")

    def test_owner(self):
        self.compare_text(RESULTS + FILES + """
p is selected-copy (first-table, fd 0)
alias is share-file (owner opened, ref (first-table, 0))
bad is finish ((first-table, p, report (Some (1, 3))), codes)
good is finish ((first-table, p, report (acquired alias)), codes)
live is state good
stale is finish ((live, p, report (acquired alias)), codes)
a is read-file (owner alias, (ref (live, 1), 1, Some 1))
drop is selected-close (live, fd 1)
refused is finish ((live, drop, nothing), codes)
old is ref (state refused, 1)
closed is close-file (owner a, old)
receipt is note (nothing, (1, old, released closed))
change is finish ((live, drop, receipt), codes)
one is state change
again is finish ((one, selected-close (one, fd 1), nothing), codes)
b is read-file (owner closed, (ref (one, 0), 2, Some 2))
(
  result bad, ref (state bad, 1), result good, result stale, ref (state stale, 1),
  reply a, result refused, old, result change, ref (one, 1), result again, reply b
)
""", VFS_LIBRARY, [ADAPTER, TABLE, FCNTL, FILE], answers(
            "None", "None", "Some 1", "None", "Some (1, 2)", data(0, b"a", 1),
            "None", "Some (1, 2)", "Some 0", "None", "Some -9", data(1, b"bc", 3),
        ))


if __name__ == "__main__":
    unittest.main()
