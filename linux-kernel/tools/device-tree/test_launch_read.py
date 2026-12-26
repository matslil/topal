"""TK-LINUX-PROC-AUXV-001. Read a confirmed launch through an inherited table."""

import unittest

from auxiliary_records import CALLER, GROUP, INHERIT
from published_directory import LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL
from test_elf_stack import auxiliary
from test_exec_commit import DESCRIPTORS, KEY, NEW, ORIGINAL
from test_launch import OWNER, REQUEST, VECTOR


ADAPTER = KERNEL / "kernel/arch/x86_64/vfs/descriptor-arguments.t"
FILE = KERNEL / "kernel/vfs/immutable-file.t"
MODULES = [BOOT, ADAPTER, DESCRIPTORS, FILE]
SETUP = INHERIT + CALLER + f"""
prepare is vfs descriptors slots-prepare-installation
launch is vfs descriptors slots-finish-launch
start is vfs descriptors slots-confirm-launch
after is vfs descriptors slots-result-image
state is vfs descriptors slots-state
decision is vfs descriptors slots-result-plan
visible is vfs descriptors slots-executable
saved is vfs descriptors slots-launch-auxv
report is vfs descriptors slots-report
no-ref : Optional (Int, Int) is None
unchanged is report no-ref
initial is vfs descriptors slots-running-image ({display(ORIGINAL)}, Some (5, false, 2024544, 493, 1))
program is {display(KEY)}
construction is {display(OWNER)}
vector : List Int is {display(VECTOR)}
held is prepare ((initial, table), (Some program, construction))
approved is Some (program, construction, 28674, 56848, vector)
outcome is launch ((initial, table), (held, unchanged, approved))
running is start (after outcome, ({display(REQUEST)}, true))
current is state (decision outcome)

allocate is vfs descriptors slots-open
slot is allocate (current, (false, 32768))
access is Some ({display(GROUP)}, (31, 8, 72, true))
allowed is authorize (selected, (visible running, access, saved running))
snapshot is vfs immutable-file file-open-snapshot
acquired is vfs immutable-file file-acquired
owner is vfs immutable-file file-state
limits is (9223372036854775807, 256)
opened is snapshot (limits, backing allowed)
errors is vfs descriptor-arguments link-read-errors ()
lookup-errors is (errors exhausted, errors not-directory)
install is vfs descriptors slots-open-return
installed is install ((current, slot, report (acquired opened)), (outcome-for (allowed, lookup-errors), slot-codes))
returned is vfs descriptors slots-return-value
live is vfs descriptors slots-return-state installed
ref is vfs descriptors slots-reference
pair is ref (live, 4)

words is vfs descriptor-arguments decode-read
select-slot is vfs descriptor-arguments read-descriptor
check-slot is vfs descriptors slots-io-source
read-plan is vfs descriptor-arguments descriptor-read
command is vfs descriptor-arguments descriptor-read-request
decide is vfs descriptor-arguments descriptor-snapshot-return
offer is vfs immutable-file file-prepare-snapshot
pieces is vfs immutable-file file-snapshot-transfer
finish is vfs immutable-file file-finish-snapshot
check is vfs immutable-file file-snapshot-outcome
publish is vfs immutable-file file-publish-snapshot
value is vfs immutable-file file-snapshot-value
completed is vfs immutable-file file-completed-snapshot
sequential : Optional Int is None
args is words (4, 0, 400, sequential)
source is check-slot ((live, limit), (select-slot args, pair))
plan is read-plan (args, (origins, source))
"""


class LaunchRead(PublishedComparison):
    show_stages = True

    def compare_rows(self, body, expected):
        self.compare_text(SETUP + body, LINUX_LIBRARY + VFS_LIBRARY, MODULES,
                          display(expected), check_file=True)

    def test_delivery(self):
        # A partial receipt cannot publish a count or advance the cursor.
        self.compare_rows("""
first-read is offer (owner opened, (command plan, Some 384))
short is finish (first-read, (pieces first-read) select-index (0 .. 1))
lost is publish (short, decide (plan, check short))
retry is offer (owner (completed lost), (command plan, Some 384))
full is finish (retry, pieces retry)
done is publish (full, decide (plan, check full))
end is offer (owner (completed done), (command plan, sequential))
empty is finish (end, pieces end)
eof is publish (empty, decide (plan, check empty))
(
  returned installed, pair, value lost, pieces retry, value done, pieces end, value eof
)
""", (Some(4), Some((5, 1)), None, [(0, VECTOR[:256]), (256, VECTOR[256:])],
      Some(384), [], Some(0)))

    def test_next_image(self):
        # The old open file description keeps its own vector and offset.
        later = auxiliary(FULL)
        self.assertNotEqual(VECTOR[201:], later[201:])
        self.compare_rows(f"""
first-plan is read-plan (words (4, 0, 201, sequential), (origins, source))
front is offer (owner opened, (command first-plan, Some 201))
partial is finish (front, pieces front)
published is publish (partial, decide (first-plan, check partial))
next is ({display(NEW.value)}, 10, 43, 1024, 9)
space is (31, 9, 21, 73, 92)
change is prepare ((running, live), (Some next, space))
new-vector : List Int is {display(later)}
another is Some (next, space, 32768, 65040, new-vector)
result is launch ((running, live), (change, unchanged, another))
next-table is state (decision result)
started is start (after result, ((space, 32768, 65040), true))
remains is ref (next-table, 4)
observed is check-slot ((next-table, limit), (select-slot args, remains))
continued is read-plan (args, (origins, observed))
tail is offer (owner (completed published), (command continued, Some 183))
rest is finish (tail, pieces tail)
done is publish (rest, decide (continued, check rest))

fresh is allocate (next-table, (false, 32768))
opening is vfs descriptors slots-opening fresh
retried is select-file (current-task, Some (7, Some self-name, 6, false, false, true, 40))
permission is Some ((7, 9, 42, 42, 6, false), (31, 9, 72, true))
stale is authorize (retried, (visible started, permission, saved running))
new-file is authorize (retried, (visible started, permission, saved started))
new-open is snapshot (limits, backing new-file)
reopened is install ((next-table, fresh, report (acquired new-open)), (outcome-for (new-file, lookup-errors), slot-codes))
(
  value published, pieces front, remains, pieces tail, value done, opening,
  backing stale, backing new-file, returned reopened, acquired new-open
)
""", (Some(201), [(0, VECTOR[:201])], Some((5, 1)), [(0, VECTOR[201:])],
      Some(183), Some(6), None, Some((6, 72, later)), Some(5), Some((6, 1))))


if __name__ == "__main__":
    unittest.main()
