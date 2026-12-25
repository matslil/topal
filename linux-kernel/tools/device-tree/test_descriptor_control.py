"""TK-X64-FCNTL-001 and TK-VFS-DESCRIPTOR-CONTROL-001 on fixed arguments."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_descriptors import FILES, SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_immutable_file import FILE, data


ADAPTER = KERNEL / "kernel/arch/x86_64/vfs/fcntl.t"
CONTROL = SLOTS + """
decode is vfs fcntl decode-fcntl
control is vfs descriptors slots-control
"""
HIGH = 0xFFFFFFFF00000000
MAX = 2**64 - 1


class DescriptorControl(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(CONTROL + body, VFS_LIBRARY, [TABLE, ADAPTER], answers(*expected))

    def test_argument_widths(self):
        self.compare(f"""
a is decode ({MAX}, {HIGH}, {HIGH | 2147483647})
b is decode ({HIGH}, {HIGH | 1030}, {HIGH | 2147483648})
c is decode (1, 0, {MAX})
(
  a descriptor, a duplicate, b descriptor, b duplicate, c duplicate
)
""", "Some 4294967295", "Some (2147483647, false)", "Some 0",
            "Some (-2147483648, true)", "Some (-1, false)")

    def test_flag_and_status(self):
        self.compare(f"""
first is table (allocate (empty-table 4, (false, 34816)))
flag is decode ({HIGH}, {HIGH | 1}, {MAX})
status is decode (0, 3, {MAX})
a is control (first, decode (0, 2, {MAX}))
b is control (table a, decode ({HIGH}, {HIGH | 2}, {MAX - 1}))
(
  answer (control (first, flag)), answer a, answer (control (table a, flag)),
  answer (control (table a, status)), answer b, answer (control (table b, flag)),
  answer (control (table b, status)), entry (table b, 0), drops b
)
""", "SlotFlag false", "FlagChanged", "SlotFlag true", "DescriptionStatus 34816",
            "FlagChanged", "SlotFlag false", "DescriptionStatus 34816",
            display(Some((0, 1, 1, False))), "Empty")


    def test_precedence(self):
        # Liveness takes precedence over an unknown command or bad minimum.
        self.compare(f"""
one is table (allocate (empty-table 3, (true, 34816)))
closed is table (release (one, 0))
unknown is decode (0, 4, 0)
bad-min is decode (0, 0, {MAX})
pipe is decode (0, 1032, 0)
wrong is control (one, unknown)
(
  answer wrong, answer (control (closed, unknown)), answer (control (closed, bad-min)),
  answer (control (one, bad-min)), answer (control (one, decode (0, 1030, 3))),
  answer (control (one, decode ({MAX}, 1, 0))),
  answer (control (closed, pipe)), answer (control (one, pipe)),
  entry (table wrong, 0), status-of (table wrong, 0), ref (table wrong, 1)
)
""", "BadArgument", "BadDescriptor", "BadDescriptor", "BadArgument", "BadArgument",
            "BadDescriptor", "BadDescriptor", "CapacityRequest (1, 1)",
            display(Some((0, 1, 1, True))), "Some 34816", "None")

    def test_minimum(self):
        # Low 32 bits of the command select the duplication variant.
        self.compare(f"""
one is table (allocate (empty-table 4, (true, 1)))
high is control (one, decode ({HIGH}, {HIGH}, {HIGH | 2}))
two is table high
next is control (two, decode (0, {HIGH | 1030}, 2))
three is table next
full is control (three, decode (2, 0, 2))
low is control (table full, decode (3, 0, 0))
four is table low
(
  answer high, answer next, answer full, answer low,
  answer (control (four, decode (2, 1, 0))),
  answer (control (four, decode (3, 1, 0))),
  answer (control (four, decode (1, 3, 0))),
  answer (control (four, decode (2, 1032, 0))),
  answer (control (four, decode (0, 1030, 4))),
  answer (control (four, decode (0, 0, 0)))
)
""", "Assigned (2, 1, 2)", "Assigned (3, 1, 3)", "NoFreeSlot", "Assigned (1, 1, 4)",
            "SlotFlag false", "SlotFlag true", "DescriptionStatus 1", "CapacityRequest (1, 2)",
            "BadArgument", "NoFreeSlot")

    def test_malformed(self):
        # A conflicting record must never turn a query into a mutation.
        self.compare(f"""
live is table (allocate (empty-table 3, (false, 0)))
query is decode (0, 1, 0)
change is decode (0, 2, 1)
duplicate is decode (0, 1030, 1)
a is control (live, query with (read-status is true))
b is control (table a, change with (capacity is true))
c is control (table b, duplicate with (write-flag is Some false))
d is control (table c, query with (descriptor is Some 2, read-status is true))
(
  answer a, answer b, answer c, answer d, flag-of (table d, 0), ref (table d, 1),
  answer (control (live, decode (-1, 1, 0))),
  answer (control (live, decode (0, {MAX + 1}, 0))),
  answer (control (live, decode (0, 2, -1))),
  answer (control (table d, duplicate))
)
""", "BadArgument", "BadArgument", "BadArgument", "BadDescriptor",
            "Some false", "None", "InvalidControlWords", "InvalidControlWords",
            "InvalidControlWords", "Assigned (1, 1, 2)")

    def test_owner(self):
        # The duplication request cannot publish without the matching
        # acquisition. Both reads then share one position.
        self.compare_text(CONTROL + FILES + """
p is control (first-table, decode (0, 1030, 2))
refused is commit (first-table, (p, report no-ref))
rejected is control (table refused, decode (2, 1, 0))
alias is share-file (owner opened, ref (first-table, 0))
after is commit (table refused, (p, report (acquired alias)))
live is table after
a is read-file (owner alias, (ref (live, 2), 1, Some 1))
updated is control (live, decode (2, 2, 4))
changed is table (commit (live, (updated, report no-ref)))
b is read-file (owner a, (ref (changed, 0), 2, Some 2))
(
  answer refused, answer rejected, answer after, reply a, answer updated,
  answer (control (changed, decode (0, 1, 0))),
  answer (control (changed, decode (2, 1, 0))),
  answer (control (changed, decode (2, 3, 0))), reply b
)
""", VFS_LIBRARY, [TABLE, ADAPTER, FILE], answers(
            "OwnerMismatch", "BadDescriptor", "Assigned (2, 1, 2)", data(0, b"a", 1),
            "FlagChanged", "SlotFlag true", "SlotFlag false", "DescriptionStatus 0",
            data(1, b"bc", 3),
        ))


if __name__ == "__main__":
    unittest.main()
