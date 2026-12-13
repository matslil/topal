"""TK-X64-DESCRIPTOR-ARGUMENTS-001 on synthetic register and table values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_descriptors import FILES, SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_immutable_file import FILE, data


ADAPTER = KERNEL / "kernel/arch/x86_64/vfs/descriptor-arguments.t"
ARGS = SLOTS + """
fd is vfs descriptor-arguments decode-descriptor
dup-two is vfs descriptor-arguments decode-dup2
dup-three is vfs descriptor-arguments decode-dup3
selected-copy is vfs descriptors slots-copy-selected
selected-close is vfs descriptors slots-close-selected
selected-replace is vfs descriptors slots-replace-selected
"""
HIGH = 0xFFFFFFFF00000000
MAX = 2**64 - 1
CLOEXEC = 0x80000


class DescriptorArguments(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(ARGS + body, VFS_LIBRARY, [ADAPTER, TABLE], answers(*expected))

    def test_equal(self):
        self.compare(f"""
one is table (allocate (empty-table 2, (true, 34816)))
same is selected-replace (one, dup-two (0, {HIGH}))
equal is selected-replace (table same, dup-three ({HIGH}, 0, {CLOEXEC}))
missing is selected-replace (one, dup-two ({MAX}, 4294967295))
invalid is selected-replace (one, dup-three ({MAX}, 4294967295, 0))
next is selected-copy (table equal, fd {HIGH})
(
  answer same, entry (table same, 0), drops same, answer equal,
  answer missing, answer invalid, answer next, entry (table next, 1),
  status-of (table next, 1)
)
""", "KeptSlot 0", display(Some((0, 1, 1, True))), "Empty", "BadArgument",
            "BadDescriptor", "BadArgument", "Assigned (1, 1, 2)",
            display(Some((1, 1, 2, False))), "Some 34816")

    def test_priority(self):
        self.compare(f"""
base is table (allocate (empty-table 2, (true, 1)))
bad-bits is selected-replace (base, dup-three (1, 2, {CLOEXEC | 1}))
bad-slot is selected-replace (base, dup-three (0, 2, {HIGH | CLOEXEC}))
bad-source is selected-replace (base, dup-two (1, 0))
high is selected-replace (base, dup-three ({HIGH}, {HIGH | 1}, {HIGH | CLOEXEC}))
other is selected-replace (table high, dup-three (0, 1, {HIGH}))
further is selected-copy (table other, fd 1)
(
  answer bad-bits, answer bad-slot, answer bad-source, drops bad-source,
  entry (table bad-source, 0), answer high, flag-of (table high, 1),
  answer other, flag-of (table other, 1), drops other, answer further
)
""", "BadArgument", "BadDescriptor", "BadDescriptor", "Empty",
            display(Some((0, 1, 1, True))), "Assigned (1, 1, 2)", "Some true",
            "Assigned (1, 1, 3)", "Some false", display([(1, 1, 2, False)]), "NoFreeSlot")

    def test_invalid_inputs(self):
        self.compare(f"""
one is table (allocate (empty-table 2, (false, 0)))
request is dup-two (0, 1)
bad is selected-replace (one, request with (close is Some true))
(
  answer (selected-close (one, fd (-1))),
  answer (selected-copy (one, fd {MAX + 1})),
  answer (selected-replace (one, dup-two ({MAX + 1}, 0))),
  answer (selected-replace (one, dup-three (0, 1, -1))),
  answer bad, ref (table bad, 1), answer (selected-copy (table bad, fd 0))
)
""", *(["InvalidControlWords"] * 4), "BadArgument", "None", "Assigned (1, 1, 2)")

    def test_flag_bits(self):
        # O_CLOEXEC is the sole allowed low-word flag. Check each low bit
        # and a high-only word independently of the table.
        words = [0, HIGH, HIGH | CLOEXEC, MAX] + [1 << i for i in range(32)]
        calls = [f"valid? (0, 1, {word})" for word in words]
        expected = [display((word & 0xFFFFFFFF) in (0, CLOEXEC)) for word in words]
        body = "valid? is vfs descriptor-arguments dup3-valid?\n" + answers(*calls) + "\n"
        self.compare_text(body, VFS_LIBRARY, [ADAPTER], answers(*expected))

    def test_owners(self):
        # Replace an independent file after the first read. A missing
        # release must leave the target available and the source unchanged.
        self.compare_text(ARGS + FILES + f"""
p is allocate (first-table, (false, 34816))
other is open-file ((opening p, maximum, 256), objects)
live is table (commit (first-table, (p, report (acquired other))))
old is ref (live, 1)
source is ref (live, 0)
a is read-file (owner opened, (source, 1, Some 1))
swap is selected-replace (live, dup-three ({HIGH}, {HIGH | 1}, {HIGH | CLOEXEC}))
alias is share-file (owner a, source)
receipt is report (acquired alias)
refused is commit (live, (swap, receipt))
b is read-file (owner other, (ref (table refused, 1), 2, Some 2))
gone is close-file (owner b, old)
confirmed is note (receipt, (1, old, released gone))
change is commit (table refused, (swap, confirmed))
pair is table change
original is selected-close (pair, fd {HIGH})
without is close-file (owner alias, source)
retained is note (report no-ref, (0, source, released without))
one is table (commit (pair, (original, retained)))
current is ref (one, 1)
c is read-file (owner without, (current, 2, Some 2))
last is close-file (owner c, current)
done is note (report no-ref, (1, current, released last))
empty is table (commit (one, (selected-close (one, fd {HIGH | 1}), done)))
(
  reply a, answer refused, ref (table refused, 1), reply b,
  answer change, drops change, entry (pair, 1), status-of (pair, 1),
  answer (selected-close (one, fd 0)), reply c, reply last, ref (empty, 1),
  answer (selected-copy (empty, fd 1))
)
""", VFS_LIBRARY, [ADAPTER, TABLE, FILE], answers(
            data(0, b"a", 1), "OwnerMismatch", "Some (2, 1)", data(0, b"ab", 2),
            "Assigned (1, 1, 2)", display([(1, 2, 1, True)]),
            display(Some((1, 1, 2, True))), "Some 0", "BadDescriptor",
            data(1, b"bc", 3), "FileReleased", "None", "BadDescriptor",
        ))


if __name__ == "__main__":
    unittest.main()
