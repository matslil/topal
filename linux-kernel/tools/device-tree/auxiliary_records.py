"""Fixed procfs caller and independent x86-64 auxiliary byte expectations."""

import struct

from test_device_tree import display


def encoded(pairs):
    return b"".join(struct.pack("<QQ", tag, value) for tag, value in pairs)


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
