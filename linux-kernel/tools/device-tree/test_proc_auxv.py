"""LK-PROC-AUXV-001. All process data, IDs and access reports are fixtures."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_descriptor_arguments import ADAPTER
from test_descriptor_read import DELIVERY
from test_device_tree import Some, display
from test_exec_descriptors import LIBRARIES, MODULES, TABLE
from test_exec_startup import EMPTY_FIRST, PAIRS, REPLACE, SETUP, STARTUP
from test_exec_vectors import AUXILIARY, POLICY
from test_immutable_file import FILE, MAX
from test_namespace import BOOT, TREE
from test_open_flags import FLAGS, NOFOLLOW


def encoded(pairs):
    return b"".join(struct.pack("<QQ", tag, value) for tag, value in pairs)


VECTOR = encoded(PAIRS)
SAVE = EMPTY_FIRST + REPLACE + """
save is linux exec-layout exec-auxv
startup is start (inputs, received)
saved is save startup
running is confirm (waiting, (31, 8, true))
"""
RESTORED = SETUP + SAVE


GROUP = (7, 9, 42, 42, 5, False)
THREAD = (*GROUP[:-1], True)
CALLER = f"""
inventory is linux boot-namespace boot-proc-root
caller is linux boot-namespace boot-proc-caller
select-file is linux boot-namespace boot-proc-auxv
identify is linux boot-namespace boot-proc-auxv-target
authorize is linux boot-namespace boot-proc-auxv-open
backing is linux boot-namespace boot-proc-auxv-file
outcome-for is linux boot-namespace boot-proc-auxv-outcome
unpublished : Optional (Int, Int) is None
stat-name : List Int is {display(b"stat")}
defaults : List (Int, Int, List Int) is Empty
groups : List (Int, Int) is Empty
view is inventory ((7, 9, 4194304, unpublished), (defaults append (8, 8, stat-name), 40, 41, groups append (42, 51)))
current-task is caller (view, (9, Some (42, 42, 1)))
self-name : List Int is {display(b"self/auxv")}
delegation is Some (7, Some self-name, 5, false, false, true, 40)
selected is select-file (current-task, delegation)
"""
ACCESS = f"""
image is Some (31, 8, 42, 42, 5, 2024544)
access is Some ({display(GROUP)}, (31, 8, 72, true))
missing-access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)) is None
missing-record : Optional (Int, Int, List Int) is None
"""


# Preserve the four inherited descriptions across exec. The next open
# must come from the same table used to commit the successful copy.
INHERIT = """
profile is vfs descriptor-arguments descriptor-inheritance ()
slot-codes is vfs descriptor-arguments descriptor-results ()
limit is slot-codes limit
original is vfs descriptors slots-empty limit
streams : List (Int, Int) is Empty
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams append (1, 1) append (2, 1) append (3, 1), Some (4, 1))
inherited is vfs descriptors slots-handoff ((original, limit), (profile statuses, receipts))
table is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, limit)
"""
OPEN = STARTUP + INHERIT + SAVE + CALLER + ACCESS + f"""
active-table is vfs descriptors slots-state (vfs descriptors slots-result-plan outcome)
attached is linux boot-namespace boot-proc-attach (view, (9, Some (objects (2024544, false))))
system is vfs namespace namespace-candidate (attached, 255)
home is vfs namespace cwd-root system
published is linux boot-namespace boot-proc-binding view
namespace is vfs namespace namespace-link-view (system, published)
name : List Int is {display(b"/proc/self/auxv")}
flags is vfs open-flags boot-open-flags {NOFOLLOW}
intent is vfs open-flags boot-linked-intent {NOFOLLOW}
status is vfs open-flags boot-open-status flags
q is vfs namespace namespace-linked-request ((name append 0, 4096), intent)
slot is vfs descriptors slots-open-path ((active-table, status), vfs namespace namespace-linked-slot q)
opening is vfs descriptors slots-opening slot
base is vfs open-flags boot-open-base ()
begin is vfs namespace namespace-begin-linked ((home, q), (opening, base))
ignored is (descriptor is absent, object is absent)
prepared is vfs namespace namespace-prepare-linked (begin, (ignored, namespace))
path-result is vfs namespace namespace-finish-linked (prepared, linux boot-namespace boot-link-budget ())
delegated is vfs namespace namespace-open-delegation path-result
resolved is select-file (current-task, delegated)
allowed is authorize (resolved, (visible running, access, saved))
opened is vfs immutable-file file-open-snapshot (({MAX}, 256), backing allowed)
errors is vfs descriptor-arguments link-read-errors ()
result is outcome-for (allowed, (errors exhausted, errors not-directory))
receipt is vfs descriptors slots-report (vfs immutable-file file-acquired opened)
complete is vfs descriptors slots-open-return
installed is complete ((active-table, slot, receipt), (result, slot-codes))
returned is vfs descriptors slots-return-value
live is vfs descriptors slots-return-state installed
ref is vfs descriptors slots-reference
pair is ref (live, 4)
owner is vfs immutable-file file-state
description is owner opened
"""
READ = DELIVERY + """
words is vfs descriptor-arguments decode-read
read-plan is vfs descriptor-arguments descriptor-read
command is vfs descriptor-arguments descriptor-read-request
number is vfs descriptor-arguments descriptor-read-result
check-slot is vfs descriptors slots-io-source
select-slot is vfs descriptor-arguments read-descriptor
"""
OPEN_MODULES = [BOOT, *MODULES[:-1], ADAPTER, TABLE, FILE, TREE, FLAGS]

class ProcAuxv(PublishedComparison):
    def test_encoding(self):
        # The value zero is ordinary data. References contribute just one word.
        self.compare_text("""
pairs is policy exec-auxiliary auxiliary ()
encode is policy exec-auxiliary encode-auxv
(encode pairs, policy exec-auxiliary auxiliary-size ())
""", POLICY, [AUXILIARY], display((Some(VECTOR), 304)), check_file=True)

    def test_boundaries(self):
        high = 2**64 - 1
        self.compare_text(f"""
encode is policy exec-auxiliary encode-auxv
empty : List (Int, Int) is Empty
finish is empty append (0, 0)
pair is empty append ({high}, 0) append (6, {high})
(
  encode empty, encode pair, encode (pair append (0, 1)),
  encode (finish append (6, 1)), encode (finish append (0, 0)),
  encode (empty append ((-1), 0) append (0, 0)),
  encode (empty append (1, (-1)) append (0, 0)),
  encode (empty append ({high + 1}, 0) append (0, 0)),
  encode (empty append (1, {high + 1}) append (0, 0)),
  encode (pair append (0, 0)), encode finish
)
""", POLICY, [AUXILIARY], display((*(None,) * 9, Some(encoded([(high, 0), (6, high), (0, 0)])),
                                    Some(bytes(16)))), check_file=True)

    def test_saved(self):
        self.compare_text(RESTORED + """
absent-report : Optional (Int, Int, List Int) is None
(save (start (inputs, absent-report)), saved, visible running)
""", LIBRARIES, [BOOT, *MODULES, TREE],
                          display((None, Some((31, 8, VECTOR)), Some((31, 8, 42, 42, 5, 2024544)))),
                          check_file=True)

    def test_names(self):
        bindings = []
        calls = []
        expected = []
        for index, (suffix, budget, target) in enumerate([
            (b"self/auxv", 1, GROUP), (b"42/auxv", 0, GROUP),
            (b"thread-self/auxv", 1, THREAD), (b"42/task/42/auxv", 0, THREAD),
            (b"self/task/42/auxv", 1, THREAD), (b"42/task/41/auxv", 1, None),
            (b"042/auxv", 40, None), (b"43/auxv", 40, None),
            (b"self/exe", 40, None), (b"self/auxv/x", 40, None),
        ]):
            bindings.append(f"suffix{index} : List Int is {display(suffix)}")
            request = f"Some (7, Some suffix{index}, 5, false, false, false, {budget})"
            calls.append(f"identify (select-file (current-task, {request}))")
            expected.append(Some(target) if target else None)
        body = CALLER + "\n".join(bindings) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LINUX_LIBRARY, [BOOT], display(tuple(expected)), check_file=True)

    def test_open(self):
        self.compare_text(RESTORED + CALLER + ACCESS + """
granted is authorize (selected, (visible running, access, saved))
early is authorize (selected, (visible waiting, access, saved))
expired is authorize (selected, (visible process, access, saved))
result is outcome-for (granted, ((-40), (-20)))
(identify selected, backing granted, result selected, backing early, backing expired)
""", LIBRARIES, [BOOT, *MODULES, TREE],
                          display((Some(GROUP), Some((5, 72, VECTOR)), Some(5), None, None)),
                          check_file=True)

    def test_selection(self):
        self.compare_text(CALLER + """
no-child : Optional List Int is None
stale is caller (view, (8, Some (42, 42, 1)))
other is caller (view, (9, Some (43, 43, 1)))
short is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 0))
directory is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 1))
codes is ((-40), (-20))
limit-result is outcome-for (short, codes)
directory-result is outcome-for (directory, codes)
(
  limit-result lookup-error, directory-result lookup-error,
  identify (select-file (stale, delegation)), identify (select-file (other, delegation)),
  identify (select-file (current-task, Some (8, Some self-name, 5, false, false, true, 40))),
  identify (select-file (current-task, Some (7, no-child, 5, false, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 0, false, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 5, true, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 5, false, false, true, 41))),
  identify (select-file (current-task, Some (7, Some self-name, 5, false, false, true, (-1)))),
  identify selected, backing selected
)
""", LINUX_LIBRARY, [BOOT], display((Some(-40), Some(-20), *(None,) * 8, Some(GROUP), None)),
                          check_file=True)

    def test_access(self):
        # Vary each part of the approval while keeping the open unchanged.
        approval = (GROUP, (31, 8, 72, True))
        changes = [(8, 10, 43, 43, 6, True), (32, 9, 0, False)]
        cases = []
        for part, replacements in enumerate(changes):
            for index, value in enumerate(replacements):
                fields = list(approval)
                row = list(fields[part])
                row[index] = value
                fields[part] = tuple(row)
                cases.append(f"image, {display(Some(tuple(fields)))}, saved")
        cases.extend([
            "image, missing-access, saved", "image, access, missing-record",
            "image, access, Some (30, 8, sample)", "image, access, Some (31, 7, sample)",
            "Some (31, 8, 41, 42, 5, 2024544), access, saved",
            "Some (31, 8, 42, 41, 5, 2024544), access, saved",
            "Some (31, 8, 42, 42, 0, 2024544), access, saved",
            "Some (31, 8, 42, 42, 5, 0), access, saved",
        ])
        expressions = [f"backing (authorize (selected, ({args})))" for args in cases]
        expressions.append("backing (authorize (selected, (image, access, saved)))")
        body = CALLER + ACCESS + f"""
sample : List Int is {display(bytes(16))}
saved is Some (31, 8, sample)
""" + "(\n  " + ",\n  ".join(expressions) + "\n)\n"
        self.compare_text(body, LINUX_LIBRARY, [BOOT],
                          display((*(None,) * len(cases), Some((5, 72, bytes(16))))), check_file=True)

    def test_descriptor(self):
        self.compare_text(OPEN + READ + """
wrong is vfs descriptors slots-report (Some (5, 2))
unconfirmed is complete ((active-table, slot, wrong), (result, slot-codes))
current is vfs descriptors slots-return-state unconfirmed
metadata is vfs immutable-file file-slot-metadata (description, pair)
args is words (4, 0, 304, absent)
source is check-slot ((live, limit), (select-slot args, pair))
plan-read is read-plan (args, (origins, source))
a is stage-read (description, (command plan-read, Some 256))
x is complete-read (a, transfer a)
b is stage-read (owner (completed x), (command plan-read, Some 48))
y is complete-read (b, transfer b)
c is stage-read (owner (completed y), (command plan-read, absent))
z is complete-read (c, no-receipt)
(
  delegated, identify resolved, returned unconfirmed, ref (current, 4),
  returned installed, pair, metadata, number (plan-read, observed x), transfer a,
  number (plan-read, observed y), transfer b, number (plan-read, observed z), transfer c
)
""", LIBRARIES, OPEN_MODULES, display((
            Some((7, Some(b"self/auxv"), 5, False, False, False, 40)),
            Some(GROUP), None, None, Some(4), Some((5, 1)), Some((72, False, 0, 256, 1)),
            Some(256), Some(VECTOR[:256]), Some(48), Some(VECTOR[256:]), Some(0), None,
        )), check_file=True)

    def test_replacement(self):
        # A surviving descriptor retains its own position and bytes. A new
        # open still needs the successor's saved record and authorization.
        self.compare_text(OPEN + READ + """
first is words (4, 0, 7, absent)
chosen-slot is check-slot ((live, limit), (select-slot first, pair))
a is read-plan (first, (origins, chosen-slot))
s is stage-read (description, (command a, Some 7))
x is complete-read (s, transfer s)
target2 is (59, visible running, absent, member chosen, binding)
request2 is submit (target2, (single, null))
proposal2 is stage ((running, live), offer request2)
outcome2 is resolve ((running, live), (proposal2, none-seen, Some (31, 8, 5, 2024544, 9)))
table2 is vfs descriptors slots-state (vfs descriptors slots-result-plan outcome2)
waiting2 is after outcome2
next-sample is sample fold empty { result, b } result append (255 - b)
record2 is start ((request2, transition waiting2), Some (31, 9, next-sample))
running2 is confirm (waiting2, (31, 9, true))
remains is ref (table2, 4)
observed2 is check-slot ((table2, limit), (select-slot first, remains))
b is read-plan (words (4, 0, 6, Some 15), (origins, observed2))
t is stage-read (owner (completed x), (command b, Some 6))
y is complete-read (t, transfer t)
c is read-plan (words (4, 0, 10, absent), (origins, observed2))
u is stage-read (owner (completed y), (command c, Some 10))
z is complete-read (u, transfer u)
slot2 is vfs descriptors slots-open-path ((table2, status), vfs namespace namespace-linked-slot q)
opening2 is vfs descriptors slots-opening slot2
begin2 is vfs namespace namespace-begin-linked ((home, q), (opening2, base))
prepared2 is vfs namespace namespace-prepare-linked (begin2, (ignored, namespace))
path2 is vfs namespace namespace-finish-linked (prepared2, linux boot-namespace boot-link-budget ())
retried is select-file (current-task, vfs namespace namespace-open-delegation path2)
approved2 is Some ((7, 9, 42, 42, 6, false), (31, 9, 72, true))
old-record is authorize (retried, (visible running2, approved2, saved))
new-record is authorize (retried, (visible running2, approved2, save record2))
new-file is vfs immutable-file file-open-snapshot ((9223372036854775807, 256), backing new-record)
acquisition2 is vfs immutable-file file-acquired new-file
receipt2 is vfs descriptors slots-report acquisition2
result2 is outcome-for (new-record, (errors exhausted, errors not-directory))
reopened is complete ((table2, slot2, receipt2), (result2, slot-codes))
(
  number (a, observed x), transfer s, remains, number (b, observed y), transfer t,
  number (c, observed z), transfer u, backing old-record, acquisition2, returned reopened
)
""", LIBRARIES, OPEN_MODULES, display((
            Some(7), Some(VECTOR[:7]), Some((5, 1)), Some(6), Some(VECTOR[15:21]),
            Some(10), Some(VECTOR[7:17]), None, Some((6, 1)), Some(5),
        )), check_file=True)

    def test_open_errors(self):
        # The same completion path handles success and known lookup errors.
        self.compare_text(CALLER + ACCESS + INHERIT + """
slot is vfs descriptors slots-open-path ((table, Some 32768), (true, false))
limit-case is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 0))
directory is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 1))
nothing is (image, missing-access, missing-record)
short is authorize (limit-case, nothing)
file is authorize (directory, nothing)
unexpected is authorize (directory, (image, access, missing-record))
codes is vfs descriptor-arguments link-read-errors ()
errors is (codes exhausted, codes not-directory)
empty-ref : Optional (Int, Int) is None
report is vfs descriptors slots-report
complete is vfs descriptors slots-open-return
returned is vfs descriptors slots-return-value
without is (table, slot, report empty-ref)
limited is complete (without, (outcome-for (short, errors), slot-codes))
wrong-type is complete (without, (outcome-for (file, errors), slot-codes))
extra is complete (without, (outcome-for (unexpected, errors), slot-codes))
conflict is complete ((table, slot, report (Some (5, 1))), (outcome-for (file, errors), slot-codes))
after is vfs descriptors slots-return-state
ref is vfs descriptors slots-reference
(
  returned limited, returned wrong-type, returned extra, returned conflict,
  ref (after limited, 4), ref (after wrong-type, 4), ref (after wrong-type, 3)
)
""", LINUX_LIBRARY + VFS_LIBRARY, [BOOT, ADAPTER, TABLE],
                          display((Some(-40), Some(-20), None, None, None, None, Some((4, 1)))),
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
