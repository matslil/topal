"""TK-VFS-IMMUTABLE-DELIVERY-001 and TK-X64-DESCRIPTOR-READ-001."""

import unittest

from published_directory import FIRMWARE_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_handoff import INITIAL, MODULES
from test_descriptor_seek import MEMBER, TABLE_ONLY
from test_descriptors import TABLE, answers
from test_device_tree import display
from test_firmware_namespace import FIRMWARE, IDENTITIES, MOUNT
from test_immutable_file import FILE, MAX, OPEN, SERVICE, data
from test_namespace import BOOT, TREE
from test_open_path import COPY, DECIDE, FILE_OWNER, LIBRARIES, POLICY


# LK-X64-READ-RANGE-002 through 004. Four-level paging reserves the last page.
END = 2**47 - 4096
ARGUMENTS = """
words is vfs descriptor-arguments decode-read
select-slot is vfs descriptor-arguments read-descriptor
check is vfs descriptors slots-io-source
route is vfs descriptor-arguments descriptor-read
command is vfs descriptor-arguments descriptor-read-request
number is vfs descriptor-arguments descriptor-read-result
"""
DELIVERY = """
stage-read is vfs immutable-file file-prepare-read
transfer is vfs immutable-file file-read-transfer
complete-read is vfs immutable-file file-finish-read
completed is vfs immutable-file file-completed-read
observed is vfs immutable-file file-read-outcome
no-receipt : Optional List Int is None
"""
LOCAL = SERVICE + OPEN + DELIVERY + """
pair is Some (11, 2)
sequential is (reference is pair, offset is none, count is 10)
positional is (reference is pair, offset is Some 2, count is 10)
"""
READ = MEMBER + ARGUMENTS + DELIVERY


class DescriptorRead(PublishedComparison):
    def test_precedence(self):
        self.compare_text(TABLE_ONLY + ARGUMENTS + f"""
a is words ({WORD}, {WORD}, {WORD}, Some {MAX + 1})
b is words (7, {WORD}, {WORD}, Some 0)
c is words (1, {WORD}, {WORD}, Some 0)
d is words (1, {WORD}, {WORD}, nothing)
e is words ({HIGH}, {END}, 1, nothing)
f is words (0, {END}, 0, nothing)
g is words (0, 0, 3, nothing)
absent is check ((live, limit), (select-slot b, no-ref))
output is check ((live, limit), (select-slot c, ref (live, 1)))
input is check ((live, limit), (select-slot e, ref (live, 0)))
(
  select-slot a, select-slot b, select-slot e, route (a, (empty, absent)),
  route (b, (initial-owners, absent)), route (c, (initial-owners, output)),
  route (d, (initial-owners, output)), route (e, (initial-owners, input)),
  route (f, (initial-owners, input)), route (g, (initial-owners, input))
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            "None", "Some 7", "Some 0", "ImmediateRead -22", "ImmediateRead -9",
            "ImmediateRead -29", "ImmediateRead -9", "ImmediateRead -14",
            "ImmediateRead 0", "InputRead ((1, 1), 3)",
        ))

    def test_alias(self):
        self.compare_text(READ + f"""
copy-plan is copy (live, (3, 0, false))
shared is share-file (moved, ref (live, 3))
both is table (commit (live, (copy-plan, report (acquired shared))))
first is words ({HIGH + 4}, 0, 1, Some 0)
second is words (3, 0, 1, nothing)
alias is check ((both, limit), (select-slot first, ref (both, 4)))
source is check ((both, limit), (select-slot second, ref (both, 3)))
a is route (first, (initial-owners, alias))
b is route (second, (initial-owners, source))
c is route (words (4, 0, 9, nothing), (initial-owners, alias))
s is stage-read (owner shared, (command a, Some 1))
x is complete-read (s, transfer s)
t is stage-read (owner (completed x), (command b, Some 1))
y is complete-read (t, transfer t)
u is stage-read (owner (completed y), (command c, Some 1))
z is complete-read (u, transfer u)
(
  number (a, observed x), reply (completed x), number (b, observed y), reply (completed y),
  number (c, observed z), reply (completed z), number (a, observed y), number (b, observed x)
)
""", VFS_LIBRARY, MODULES, answers(
            "Some 1", data(0, b"a", 2), "Some 1", data(2, b"c", 3),
            "Some 1", data(3, b"d", 4), "None", "None",
        ))

    def test_delivery(self):
        self.compare_text(LOCAL + """
a is stage-read (state shared, (positional, Some 2))
offered is transfer a
b is complete-read (a, offered)
c is stage-read (state (completed b), (sequential, Some 3))
d is complete-read (c, no-receipt)
e is stage-read (state (completed d), (sequential, Some 5))
f is complete-read (e, Some payload)
g is stage-read (state (completed f), (sequential, none))
h is complete-read (g, no-receipt)
i is stage-read (state (completed h), (positional, Some 2))
j is complete-read (i, transfer i)
(
  offered, reply (completed b), transfer c, reply (completed d), reply (completed f),
  transfer g, reply (completed h), reply (completed j)
)
""", VFS_LIBRARY, [FILE], answers(
            "Some " + display(b"cd"), data(2, b"cd", 0), "None",
            "TransferRefused", data(0, b"abcd", 4), "None",
            data(4, b"", 4), data(2, b"cd", 4),
        ))

    def test_receipts(self):
        self.compare_text(LOCAL + f"""
short : List Int is {display(b"abc")}
wrong : List Int is {display(b"abce")}
long : List Int is {display(b"abcde")}
extra : List Int is {display(b"a")}
a is stage-read (state shared, (sequential, Some 4))
b is complete-read (a, no-receipt)
c is stage-read (state (completed b), (sequential, Some 4))
d is complete-read (c, Some short)
e is stage-read (state (completed d), (sequential, Some 4))
f is complete-read (e, Some wrong)
g is stage-read (state (completed f), (sequential, Some 4))
h is complete-read (g, Some long)
i is stage-read (state (completed h), (sequential, Some 4))
j is complete-read (i, transfer i)
k is stage-read (state (completed j), (sequential, Some 4))
l is complete-read (k, Some extra)
m is read (state (completed l), ((11, 1), none, 1, none))
(reply (completed b), reply (completed d), reply (completed f), reply (completed h), reply (completed j), reply (completed l), reply m)
""", VFS_LIBRARY, [FILE], answers(
            *(["UnconfirmedFileRead"] * 4), data(0, b"abcd", 4),
            "UnconfirmedFileRead", data(4, b"", 4),
        ))

    def test_quantum(self):
        bindings = []
        sample = self.bind_bytes(0, bytes(range(256)) + b"ab", bindings)
        self.compare_text(SERVICE + DELIVERY + "\n".join(bindings) + f"""
facts is Some (5, false, 258, 493, 1)
member is begin ((12, maximum, 256), (facts, Some {sample}))
pair is Some (12, 1)
all is (reference is pair, offset is none, count is 258)
part is (reference is pair, offset is Some 255, count is 99)
a is stage-read (state member, (all, Some 255))
b is complete-read (a, no-receipt)
c is stage-read (state (completed b), (all, Some 256))
d is complete-read (c, transfer c)
e is stage-read (state (completed d), (part, Some 3))
f is complete-read (e, transfer e)
g is stage-read (state (completed f), (all, Some 2))
h is complete-read (g, transfer g)
(transfer a, reply (completed b), reply (completed d), reply (completed f), reply (completed h))
""", VFS_LIBRARY, [FILE], answers(
            "None", "TransferRefused", data(0, bytes(range(256)), 256),
            data(255, b"\xffab", 256), data(256, b"ab", 258),
        ))

    def test_intervals(self):
        # Numerical admission precedes signed interval and EOF checks.
        self.compare_text(READ + f"""
source is check ((live, limit), (decode 3, ref (live, 3)))
selected is (initial-owners, source)
a is route (words (3, {END}, 1, Some {MAX}), selected)
b is route (words (3, {END - 1}, 1, Some {MAX}), selected)
c is route (words (3, {END}, 0, Some {MAX}), selected)
d is route (words (3, {END + 1}, 0, nothing), selected)
e is route (words (3, {WORD}, 2, Some 9), selected)
f is route (words (3, 0, {WORD}, nothing), selected)
g is route (words (3, 0, 1, Some 4), selected)
p is complete-read (stage-read (moved, (command a, nothing)), no-receipt)
q is complete-read (stage-read (owner (completed p), (command b, nothing)), no-receipt)
r is complete-read (stage-read (owner (completed q), (command c, nothing)), no-receipt)
s is complete-read (stage-read (owner (completed r), (command g, nothing)), no-receipt)
t is read-file (owner (completed s), (ref (live, 3), 1, Some 1))
(
  number (a, observed p), number (b, observed q), number (c, observed r),
  d, e, f, number (g, observed s), reply (completed r), reply (completed s), reply t
)
""", VFS_LIBRARY, MODULES, answers(
            "Some -14", "Some -22", "Some 0", *(["ImmediateRead -14"] * 3),
            "Some 0", data(MAX, b"", 2), data(4, b"", 2), data(2, b"c", 3),
        ))

    def test_observation(self):
        self.compare_text(TABLE_ONLY + ARGUMENTS + f"""
a is words (3, 0, 1, nothing)
file is check ((live, limit), (select-slot a, ref (live, 3)))
other is check ((live, limit), (decode 1, ref (live, 1)))
gone is check ((live, limit), (decode 5, no-ref))
wrong is check ((live, limit), (select-slot a, Some (4, 2)))
small is check ((live, 15), (select-slot a, ref (live, 3)))
(
  route (a, (initial-owners, other)), route (a, (initial-owners, gone)),
  route (a, (initial-owners, wrong)), route (a, (initial-owners, small)),
  route (a, (empty, file)), route (a, (initial-owners, file)),
  words (-1, 0, 1, nothing), words (3, {WORD + 1}, 0, nothing),
  words (3, 0, -1, nothing), words (3, 0, 0, Some {WORD + 1})
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            *(["ReadUnavailable"] * 5), "OwnerRead ((4, 1), None, 1)",
            *(["InvalidReadWords"] * 4),
        ))

    def test_maximum(self):
        # A supplied position can still read when a shared read would overflow.
        self.compare_text(READ + f"""
pair is ref (live, 3)
source is check ((live, limit), (decode 3, pair))
selected is (initial-owners, source)
seek-source is observe ((live, limit), (decode 3, pair))
move is prepare ((initial-owners, seek-source), ({MAX}, 0))
at-limit is seek (moved, request move)
a is route (words (3, 0, 1, nothing), selected)
b is route (words (3, 0, 2, Some 1), selected)
c is route (words (3, 0, 0, nothing), selected)
x is complete-read (stage-read (owner at-limit, (command a, Some 1)), no-receipt)
s is stage-read (owner (completed x), (command b, Some 2))
y is complete-read (s, transfer s)
z is complete-read (stage-read (owner (completed y), (command c, nothing)), no-receipt)
(
  reply at-limit, number (a, observed x), number (b, observed y),
  reply (completed y), number (c, observed z), reply (completed z)
)
""", VFS_LIBRARY, MODULES, answers(
            f"FilePosition {MAX}", "Some -22", "Some 2",
            data(1, b"bc", MAX), "Some 0", data(MAX, b"", MAX),
        ))

    def test_failures(self):
        self.compare_text(READ + f"""
wrong : List Int is {display(b"ce")}
source is check ((live, limit), (decode 3, ref (live, 3)))
selected is (initial-owners, source)
a is route (words (3, 0, 4, nothing), selected)
b is route (words (3, {WORD}, 2, nothing), selected)
s is stage-read (moved, (command a, Some 1))
x is complete-read (s, no-receipt)
t is stage-read (owner (completed x), (command a, Some 2))
y is complete-read (t, Some wrong)
u is stage-read (owner (completed y), (command b, Some 2))
z is complete-read (u, Some wrong)
v is stage-read (owner (completed z), (command a, Some 2))
ok is complete-read (v, transfer v)
foreign is complete-read (stage-read (previous, (command a, Some 2)), no-receipt)
(
  transfer s, number (a, observed x), number (a, observed y),
  number (b, observed z), number (b, observed ok), number (a, observed foreign),
  number (a, observed ok), reply (completed ok)
)
""", VFS_LIBRARY, MODULES, answers(
            "None", "Some -14", *(["None"] * 4), "Some 2", data(2, b"cd", 4),
        ))

    def test_capacity(self):
        self.compare_text(READ + """
source is check ((live, limit), (decode 3, ref (live, 3)))
plan is route (words (3, 0, 2, nothing), (initial-owners, source))
request-bytes is command plan
a is stage-read (moved, (request-bytes, nothing))
b is complete-read (a, no-receipt)
c is stage-read (owner (completed b), (request-bytes, Some (-1)))
d is complete-read (c, no-receipt)
e is stage-read (owner (completed d), (request-bytes, Some 0))
f is complete-read (e, no-receipt)
g is stage-read (owner (completed f), (request-bytes, Some 2))
h is complete-read (g, transfer g)
(
  transfer a, number (plan, observed b), transfer c, number (plan, observed d),
  transfer e, number (plan, observed f), number (plan, observed h), reply (completed h)
)
""", VFS_LIBRARY, MODULES, answers(
            *(["None"] * 5), "Some -14", "Some 2", data(2, b"cd", 4),
        ))

    def test_binding(self):
        # Change only one field at a time, keeping the returned bytes.
        self.compare_text(READ + """
args is words (3, 0, 3, Some 2)
source is check ((live, limit), (select-slot args, ref (live, 3)))
plan is route (args, (initial-owners, source))
pending-read is stage-read (moved, (command plan, Some 2))
done-read is complete-read (pending-read, transfer pending-read)
report-read is observed done-read
(
  number (plan, report-read),
  number (plan, report-read with (reference is Some (4, 2))),
  number (plan, report-read with (reference is Some (5, 1))),
  number (plan, report-read with (offset is nothing)),
  number (plan, report-read with (offset is Some 1)),
  number (plan, report-read with (count is 2)),
  number (plan, report-read with (refused is true)),
  number (plan, report-read with (invalid is true)),
  number (plan, report-read with (untouched is true))
)
""", VFS_LIBRARY, MODULES, answers("Some 2", *(["None"] * 8)))

    def test_device_tree(self):
        # A newly opened property has a different owner from the inherited member.
        source = self.snapshot_source() + MOUNT + COPY + DECIDE + FILE_OWNER
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, IDENTITIES, FILE, TREE]
        self.compare_text(source + INITIAL + ARGUMENTS + DELIVERY + f"""
origins is vfs descriptors slots-inherited-descriptions
propose is vfs descriptors slots-open-path
resolve is vfs namespace namespace-open
inputs is vfs namespace namespace-open-facts
access is vfs namespace namespace-access
selected-id is vfs namespace namespace-opening
metadata is vfs namespace namespace-file-metadata
backing is vfs namespace namespace-backing
indexed is vfs firmware-identities indexed-member
done is inherit ((original, limit), (statuses, receipts))
live is after done
initial-owners is origins (done, limit)
suffix : List Int is {display(b"/zero")}
path is copy-name ((base-path concat suffix) append 0, 4096)
slot is propose ((live, Some 32768), (ready? path, false))
target is resolve ((attached, absent, path), (opening slot, false, false))
allowed is access (target, offered? (inputs target))
row is metadata allowed
member is indexed (index, row)
opened is open-file ((selected-id allowed, maximum, 256), backing (allowed, member))
installed is commit (live, (slot, report (acquired opened)))
current is table installed
args is words ({HIGH + 4}, 0, 2, Some 0)
seen is check ((current, limit), (select-slot args, ref (current, 4)))
first-plan is route (args, (initial-owners, seen))
next-plan is route (words (4, 0, 2, absent), (initial-owners, seen))
a is stage-read (owner opened, (command first-plan, Some 1))
b is complete-read (a, transfer a)
c is stage-read (owner (completed b), (command next-plan, Some 1))
d is complete-read (c, transfer c)
e is stage-read (owner (completed d), (command next-plan, absent))
f is complete-read (e, no-receipt)
(
  row, answer installed, number (first-plan, observed b), reply (completed b),
  number (next-plan, observed d), reply (completed d),
  number (next-plan, observed f), reply (completed f)
)
""", FIRMWARE_LIBRARY + LIBRARIES, modules, answers(
            "Some (104, false, 1, 292, 1)", "Assigned (4, 5, 1)",
            "Some 1", data(0, bytes(1), 0), "Some 1", data(0, bytes(1), 1),
            "Some 0", data(1, b"", 1),
        ))

    def test_arithmetic(self):
        cases = [
            (0, 0), (0, END), (END, 0), (END - 1, 1), (END, 1),
            (END + 1, 0), (2**47, 0), (END - 128, 128), (END - 127, 128),
            (WORD, 1), (WORD, WORD), (1, WORD),
        ]
        expressions = [f"fits ({start}, {count})" for start, count in cases]
        expected = tuple(start <= END and count <= END - start for start, count in cases)
        self.compare_application(
            "fits is vfs descriptor-arguments read-range-fits?\n" + answers(*expressions) + "\n",
            VFS_LIBRARY, [ADAPTER], expected,
        )


if __name__ == "__main__":
    unittest.main()
