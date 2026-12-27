"""TK-EXT4-INDEXED-FILE-001. A checked synthetic member and full block receipts."""

import struct
import unittest

from published_directory import VFS_LIBRARY
from test_crc32c import crc32c
from test_descriptor_arguments import ADAPTER
from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_file import READ, plan, result
from test_ext4_file_load import version
from test_ext4_inode import GENERATION, inode, inode_seed
from test_ext4_lookup import LookupComparison
from test_ext4_tree import TREE, index, prefix
from test_immutable_file import FILE, MAX, data


START = """
open-index is filesystems ext4 indexed-file
query is filesystems ext4 index-request
give is filesystems ext4 index-return
finish is filesystems ext4 indexed-read
no-ranges : List (Int, Int) is Empty
invalid is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
"""
MAP = """
checked is give ((opened, 18, 1024), Some (facts, 18, 3072, 1024, bitmap))
"""
NODE = """
loaded is give ((checked, 19, 1024), Some (facts, 19, 32768, 1024, child))
reading is finish loaded
"""
DATA = """
allocated is reply ((reading, 20, 1024), Some (facts, 20, 3072, 1024, bitmap))
received is reply ((allocated, 21, 1024), Some (facts, 21, 30720, 1024, payload))
"""


def external(rows, *, depth=0, owner=13):
    data = prefix(depth, rows, 84)
    seed = inode_seed(owner, GENERATION)
    return data + struct.pack("<I", crc32c(data, seed))


class IndexedComparison(LookupComparison):
    with_vfs = False
    with_adapter = False

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        sources = [*modules, TREE]
        if self.with_adapter:
            sources.append(ADAPTER)
        if self.with_vfs:
            sources.append(FILE)
            libraries += VFS_LIBRARY
        super().compare_text(body, libraries, sources, answer, check_file=check_file)

    def compare_member(self, cases, extra="", *, mapping=None, blocks=(30, 32),
                       position=1, count=10, length=5, child=None, mode=0o100644):
        if mapping is None:
            mapping = index((0, 32))
        if child is None:
            child = external([(0, 1, 30)])
        item = inode(13, mode=mode, size=length, sectors=4, mapping=mapping)
        source = self.bind("object", item) + READ + START
        source += self.bind("child", child)
        source += self.bind("payload", b"abcdeAFTER" + bytes(1014))
        source += f"opened is open-index (member, ({position}, {count}))\n"
        control = ("filesystems ext4-tree tree-request invalid", "None")
        self.selected([control, *cases], source + extra, blocks=blocks)


class IndexedFile(IndexedComparison):
    def test_delivery(self):
        # TK-DEC-829. At each handoff the next block keeps its mapping
        # but requires a fresh ticket and the address for the new stage.
        self.compare_member([
            ("ask (mapped-one, (15, 1024))", "None"),
            ("ask (mapped-one, (16, 1024))", plan(16, 25)),
            ("failed? (receive ((mapped-one, 16, 1024), Some (facts, 16, 3072, 1024, bitmap)))",
             "true"),
            ("unavailable? (read-file (member, (1, 10)))", "true"),
            ("query (opened, (17, 1024))", "None"),
            ("query (opened, (18, 1023))", "None"),
            ("query (opened, (18, 1024))", plan(18, 3)),
            ("unavailable? (finish opened)", "true"),
            ("query (checked, (18, 1024))", "None"),
            ("query (checked, (19, 1024))", plan(19, 32)),
            ("query (repeat-map, (20, 1024))", "None"),
            ("unavailable? (finish repeat-map)", "true"),
            ("unavailable? (finish checked)", "true"),
            ("query (loaded, (20, 1024))", "None"),
            # TK-DEC-838. The completed cursor belongs to the data
            # reader. Even its expected bitmap cannot resume the tree.
            ("unavailable? (finish late-bitmap)", "true"),
            ("query (late-bitmap, (21, 1024))", "None"),
            ("request (reading, (18, 1024))", "None"),
            ("request (reading, (19, 1024))", "None"),
            ("request (reading, (20, 1024))", plan(20, 3)),
            ("unavailable? (reply ((reading, 20, 1024), Some (facts, 20, 30720, 1024, payload)))",
             "true"),
            ("request (allocated, (20, 1024))", "None"),
            ("request (allocated, (21, 1024))", plan(21, 30)),
            ("unavailable? (reply ((allocated, 21, 1024), Some (facts, 21, 3072, 1024, bitmap)))",
             "true"),
            ("result received", result(1, b"bcde")),
        ], MAP + NODE + DATA + """
repeat-map is give ((checked, 19, 1024), Some (facts, 19, 3072, 1024, bitmap))
late-bitmap is give ((loaded, 20, 1024), Some (facts, 20, 3072, 1024, bitmap))
""")

    def test_free(self):
        # The checked bitmap contains file data at 30, but no node at 32.
        self.compare_member([
            ("query (opened, (18, 1024))", plan(18, 3)),
            ("query (checked, (19, 1024))", "None"),
            ("unavailable? (finish checked)", "true"),
            ("unavailable? (finish loaded)", "true"),
            ("result reading", "None"),
        ], MAP + NODE, blocks=(30,))

    def test_origin(self):
        extra, cases = "", []
        metadata = (8, 0o100644, 2, 5, 0x80000, GENERATION)
        for i, block in enumerate([2, 3, 4, 10, 25, 58]):
            # Superblock/descriptor area, bitmaps, inode table, directory
            # data and the first block beyond this group are unavailable.
            item = inode(13, mode=0o100644, size=5, mapping=index((0, block)))
            extra += self.bind(f"record{i}", item)
            extra += (f"target{i} is inspect-target ((selected, 17, 256), "
                      f"Some (facts, 17, 11264, 256, record{i}))\n")
            extra += f"attempt{i} is open-index (target{i}, (1, 10))\n"
            cases.extend([(f"filesystems ext4 target-info target{i}",
                           display(Some((b"shell", 13, 8, metadata)))),
                          (f"query (attempt{i}, (18, 1024))", "None"),
                          (f"unavailable? (finish attempt{i})", "true")])
        for at, amount in [(-1, 1), (2**63, 1), (1, -1)]:
            cases.append((f"query (open-index (member, ({at}, {amount})), (18, 1024))", "None"))
        cases.append(("query (opened, (18, 1024))", plan(18, 3)))
        self.compare_member(cases, extra)

    def test_receipts(self):
        self.compare_member([
            ("query (checked, (19, 1024))", plan(19, 32)),
            ("query (wrong, (19, 1024))", "None"),
            ("query (reused, (19, 1024))", "None"),
            ("query (bad, (19, 1024))", "None"),
            ("unavailable? (finish crossed)", "true"),
            ("unavailable? (finish offset)", "true"),
            ("unavailable? (finish short)", "true"),
            ("unavailable? (finish earlier)", "true"),
            ("unavailable? (finish damaged)", "true"),
            ("unavailable? (finish reserved)", "true"),
            ("unavailable? (finish parent)", "true"),
            ("unavailable? (finish extra)", "true"),
            ("request (reading, (20, 1024))", plan(20, 3)),
        ], MAP + NODE + self.bind("old", external([(0, 1, 30)], owner=12))
           + self.bind("table", external([(0, 1, 10)]))
           + self.bind("directory", external([(0, 1, 25)])) + """
wrong is give ((opened, 18, 1024), Some (facts, 18, 4096, 1024, bitmap))
reused is give ((opened, 17, 1024), Some (facts, 17, 3072, 1024, bitmap))
bad is give ((opened, 18, 1024), Some (facts, 18, 3072, 1024, pad9))
crossed is give ((checked, 19, 1024), Some ((7, 4, 1048576, 2097152, 512, 512), 19, 32768, 1024, child))
offset is give ((checked, 19, 1024), Some (facts, 19, 33792, 1024, child))
short is give ((checked, 19, 1024), Some (facts, 19, 32768, 1024, child select-index (0 .. 1023)))
earlier is give ((checked, 18, 1024), Some (facts, 18, 32768, 1024, child))
damaged is give ((checked, 19, 1024), Some (facts, 19, 32768, 1024, old))
reserved is give ((checked, 19, 1024), Some (facts, 19, 32768, 1024, table))
parent is give ((checked, 19, 1024), Some (facts, 19, 32768, 1024, directory))
extra is give ((loaded, 20, 1024), Some (facts, 20, 32768, 1024, child))
""")

    def test_sparse(self):
        # A leading hole cannot become visible after just the first leaf.
        # The second branch still needs its own fresh allocation receipt.
        self.compare_member([
            ("query (loaded, (18, 1024))", "None"),
            ("query (loaded, (20, 1024))", plan(20, 3)),
            ("unavailable? reading", "true"),
            ("result reading", "None"),
            ("query (next-map, (21, 1024))", plan(21, 33)),
            ("result (finish next-map)", "None"),
            ("result (finish broken)", "None"),
            ("unavailable? (finish broken)", "true"),
            ("result hole", result(1022, bytes(2))),
            ("request (later, (18, 1024))", "None"),
            ("request (later, (21, 1024))", "None"),
            ("request (later, (22, 1024))", plan(22, 3)),
            ("request (allocated, (23, 1024))", plan(23, 30)),
            ("result received", result(1024, b"abcd")),
            ("result (advance received)", result(1028, b"")),
        ], MAP + NODE + self.bind("sibling-leaf", external([(3, 1, 29)])) + """
advance is filesystems ext4 file-next
next-map is give ((loaded, 20, 1024), Some (facts, 20, 3072, 1024, bitmap))
broken is give ((next-map, 21, 1024), Some (facts, 21, 33792, 1024, child))
complete-map is give ((next-map, 21, 1024), Some (facts, 21, 33792, 1024, sibling-leaf))
hole is finish complete-map
later is advance hole
allocated is reply ((later, 22, 1024), Some (facts, 22, 3072, 1024, bitmap))
received is reply ((allocated, 23, 1024), Some (facts, 23, 30720, 1024, payload))
""", mapping=index((1, 32), (3, 33)), child=external([(1, 1, 30)]),
                            blocks=(29, 30, 32, 33), position=1022, count=6, length=4096)


# TK-DEC-672. The metadata owner spends the first two tickets, then
# the existing file loader checks the VFS receipts and storage reports.
SCHEDULE = """
schedule is filesystems ext4 index-load
pending is filesystems ext4 index-load-request
advance-index is filesystems ext4 index-load-return
cancel-index is filesystems ext4 cancel-index-load
handoff is filesystems ext4 index-load-file
phase is filesystems ext4 file-load-phase
ask-block is filesystems ext4 file-load-request
resume is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
confirm is filesystems ext4 file-load-accept
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
mask is (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap))
node is (waiting is false, delivered is Some (facts, 19, 32768, 1024, child))
"""
STEPS = """
scheduled is schedule ((member, interval), (18, 22, 1024))
mapped is advance-index (scheduled, mask)
completed is advance-index (mapped, node)
ready is handoff completed
"""


class IndexedLoad(IndexedComparison):
    with_vfs = True

    def test_vfs(self):
        view = version(1027)
        wanted = bytes(2) + b"abc"
        source = SCHEDULE + f"""
member-view is filesystems ext4 member-view
attach is vfs immutable-file range-open
prepare is vfs immutable-file range-prepare
state is vfs immutable-file range-state
window is vfs immutable-file range-request
collect-piece is vfs immutable-file range-receive
offer is vfs immutable-file range-transfer
publish is vfs immutable-file range-finish
answer is vfs immutable-file range-reply
attached is attach ((42, {MAX}, 256), (member-view member, Some {display(view)}))
planned is prepare (state attached, ((42, 1), Some 1022, 10, Some 5))
interval is window planned
""" + STEPS + f"""
partial is collect-piece (planned, piece ready)
later is confirm (ready, (piece ready, window partial))
mask-data is (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap))
next-block is resume (later, mask-data)
content is (waiting is false, delivered is Some (facts, 21, 30720, 1024, payload))
offered is resume (next-block, content)
all-pieces is collect-piece (partial, piece offered)
done is confirm (offered, (piece offered, window all-pieces))
copied : List Int is {display(wanted)}
published is publish (all-pieces, Some copied)
"""
        self.compare_member([
            ("interval", display(Some((view, 1022, 5)))),
            ("pending scheduled", plan(18, 3)),
            ("pending mapped", plan(19, 32)),
            ("pending completed", "None"),
            ("phase ready", "FileLoadOffering"),
            ("piece ready", display(Some((view, 1022, bytes(2))))),
            ("offer partial", "None"),
            ("window partial", display(Some((view, 1024, 3)))),
            ("ask-block later", plan(20, 3)),
            ("ask-block next-block", plan(21, 30)),
            ("piece offered", display(Some((view, 1024, b"abc")))),
            ("phase done", "FileLoadComplete"),
            ("offer all-pieces", display(Some(wanted))),
            ("answer published", data(1022, wanted, 0)),
        ], source, mapping=index((1, 32)), child=external([(1, 1, 30)]), length=1027)


class IndexGrants(IndexedComparison):
    def test_schedule(self):
        view = version(5)
        old = (*view[:5], view[5] + 1, *view[6:])
        setup = SCHEDULE + f"""
verified is {display(view)}
interval is Some (verified, 0, 5)
stale is Some ({display(old)}, 0, 5)
grant is (18, 22, 1024)
absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
""" + STEPS + """
contradiction is (waiting is true, delivered is Some (facts, 18, 3072, 1024, bitmap))
stopped is cancel-index mapped
exhausted is schedule ((member, interval), (18, 19, 1024))
no-data is schedule ((member, interval), (18, 20, 1024))
no-next is advance-index (exhausted, mask)
no-block is advance-index (advance-index (no-data, mask), node)
"""
        unavailable = [
            "schedule ((member, absent), grant)",
            "schedule ((member, stale), grant)",
            "schedule ((member, Some (verified, 1, 5)), grant)",
            "schedule ((member, Some (verified, 0, 0)), grant)",
            "schedule ((member, interval), (17, 22, 1024))",
            "schedule ((member, interval), (18, 18, 1024))",
            "schedule ((member, interval), (18, 22, 1023))",
            "advance-index (scheduled, node)",
            "no-next", "no-block",
        ]
        self.compare_member([
            *((f"phase (handoff ({expr}))", "FileLoadUnavailable") for expr in unavailable),
            ("pending scheduled", plan(18, 3)),
            ("pending (advance-index (scheduled, waiting))", plan(18, 3)),
            ("pending (advance-index (mapped, waiting))", plan(19, 32)),
            ("pending no-next", "None"),
            ("pending no-block", "None"),
            ("phase (handoff (advance-index (scheduled, contradiction)))", "FileLoadReadFailed"),
            ("phase (handoff (advance-index (mapped, failure)))", "FileLoadReadFailed"),
            ("phase (handoff stopped)", "FileLoadCancelled"),
            ("phase (handoff (advance-index (stopped, node)))", "FileLoadCancelled"),
            ("phase ready", "FileLoadWaiting"),
            ("ask-block ready", plan(20, 3)),
            ("ask-block (handoff (advance-index (completed, failure)))", plan(20, 3)),
        ], setup)


# TK-DEC-673. Both opens refer to the same member and interval.
def opened_source(size, description=1):
    return SCHEDULE + f"""
verified is {display(version(size))}
intent is (7, Some shell, {description}, false, false, true, 0)
other-intent is (7, Some shell, 2, false, false, true, 0)
choose is filesystems ext4 member-open
picked is choose (member, (Some intent, Some (intent, verified)))
reopened is choose (member, (Some other-intent, Some (other-intent, verified)))
schedule-open is filesystems ext4 open-member-load
take is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
answer is filesystems ext4 file-collection-reply
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
"""


class MemberSchedule(IndexedComparison):
    def test_binding(self):
        old = (*version(5)[:5], GENERATION + 1, *version(5)[6:])
        setup = opened_source(5) + f"""
missing-call : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
first-call is Some (1, verified, 0, 5)
second-call is Some (2, verified, 0, 5)
stale is Some (1, {display(old)}, 0, 5)
refused is choose (member, (Some other-intent, Some (intent, verified)))
grant is (18, 22, 1024)
scheduled is schedule-open ((picked, first-call), grant)
mapped is advance-index (advance-index (scheduled, waiting), mask)
completed is advance-index (advance-index (mapped, waiting), node)
ready is handoff completed
data-map is (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap))
content is (waiting is false, delivered is Some (facts, 21, 30720, 1024, payload))
offered is resume (resume (ready, data-map), content)
checked-piece is piece offered
key is Some (1, 0, 5)
report is (key, checked-piece, no-window)
"""
        invalid = [
            "(picked, missing-call), grant", "(picked, stale), grant",
            "(picked, second-call), grant", "(reopened, first-call), grant", "(refused, first-call), grant",
            "(picked, Some (1, verified, 1, 5)), grant",
            "(picked, Some (1, verified, 0, 0)), grant",
            "(picked, first-call), (17, 22, 1024)", "(picked, first-call), (18, 18, 1024)",
            "(picked, first-call), (18, 22, 1023)",
        ]
        self.compare_member([
            *((f"pending (schedule-open ({args}))", "None") for args in invalid),
            ("pending scheduled", plan(18, 3)),
            ("pending (schedule-open ((reopened, second-call), grant))", plan(18, 3)),
            ("pending mapped", plan(19, 32)),
            ("ask-block ready", plan(20, 3)),
            ("checked-piece", display(Some((version(5), 0, b"abcde")))),
            ("phase (confirm (offered, (checked-piece, no-window)))", "FileLoadUnavailable"),
            ("answer (take (offered, (Some (2, 0, 5), checked-piece, no-window)))",
             "(None, None, None)"),
            ("answer (take (offered, (Some (1, 1, 5), checked-piece, no-window)))",
             "(None, None, None)"),
            ("answer (take (offered, (Some (1, 0, 4), checked-piece, no-window)))",
             "(None, None, None)"),
            ("phase (after (take (offered, report)))", "FileLoadComplete"),
        ], setup)

    def test_remaining(self):
        view = version(3072)
        old = (*view[:5], view[5] + 1, *view[6:])
        setup = opened_source(3072) + f"""
initial is Some (1, verified, 0, 2)
scheduled is schedule-open ((picked, initial), (18, 20, 1024))
mapped is advance-index (scheduled, mask)
offered is handoff (advance-index (mapped, node))
report is (Some (1, 0, 2), piece offered, no-window)
accepted is take (offered, report)
next-load is filesystems ext4 file-collection-next
stored is Some (1, verified, 1024, 3)
more is Some (1, verified, 2048, 3)
another is next-load (accepted, more)
changed is Some (1, {display(old)}, 2048, 3)
"""
        self.compare_member([
            ("phase (after accepted)", "FileLoadComplete"),
            ("phase (next-load (accepted, stored))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, changed))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, Some (2, verified, 2048, 3)))", "FileLoadUnavailable"),
            ("phase (next-load (accepted, Some (1, verified, 3071, 2)))", "FileLoadUnavailable"),
            ("piece another", display(Some((view, 2048, bytes(3))))),
            ("answer (take (another, report))", "(None, None, None)"),
            ("phase (after (take (another, (Some (1, 2048, 3), piece another, no-window))))",
             "FileLoadComplete"),
        ], setup, mapping=index((1, 32)), child=external([(1, 1, 30), (2, 0x8001, 31)]),
                            blocks=(30, 31, 32), length=3072)

    def test_leaf(self):
        setup = opened_source(1027) + """
hole is schedule-open ((picked, Some (1, verified, 1022, 2)), (18, 18, 0))
data-load is schedule-open ((picked, Some (1, verified, 1024, 3)), (18, 20, 1024))
offered is handoff hole
report is (Some (1, 1022, 2), piece offered, no-window)
"""
        self.compare_member([
            ("pending hole", "None"),
            ("piece offered", display(Some((version(1027), 1022, bytes(2))))),
            ("phase (after (take (offered, report)))", "FileLoadComplete"),
            ("pending data-load", "None"),
            ("ask-block (handoff data-load)", plan(18, 3)),
        ], setup, mapping=leaf((1, 1, 30)), length=1027, blocks=(30,))


PROVIDER = f"""
attach-member is vfs immutable-file range-open-member
backing is filesystems ext4 open-backing
acquired is attach-member ((Some 1, {MAX}, 256), backing picked)
installed is vfs immutable-file range-installed (acquired, Some (1, 1))
invoke is vfs immutable-file range-call
provider is vfs immutable-file range-provider-request
propose is vfs immutable-file range-provider-collect
feedback is vfs immutable-file range-provider-report
advance is vfs immutable-file range-provider-advance
transfer is vfs immutable-file range-call-transfer
finish-copy is vfs immutable-file range-confirm
outcome is vfs immutable-file range-outcome
"""


class MemberProvider(IndexedComparison):
    with_vfs = True

    def test_series(self):
        # TK-DEC-674. The alias sees the first read's published position.
        # The second window has just enough tickets for bitmap and data.
        view = version(5)
        setup = opened_source(5) + PROVIDER + f"""
shared is vfs immutable-file range-duplicate (installed, (1, 1))
both is vfs immutable-file range-state shared
alias is vfs immutable-file range-acquired shared
sequential : Optional Int is None
call is (reference is Some (1, 1), offset is sequential, count is 2)
initial is invoke (both, (call, Some 2))
scheduled is schedule-open ((picked, provider initial), (18, 24, 1024))
mapped is advance-index (scheduled, mask)
ready is handoff (advance-index (mapped, node))
data-map is (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap))
content is (waiting is false, delivered is Some (facts, 21, 30720, 1024, payload))
offered is resume (resume (ready, data-map), content)
head-piece is propose (initial, piece offered)
accepted is take (offered, feedback head-piece)
prepared is advance (head-piece, answer accepted)
copied : List Int is {display(b"ab")}
receipt is finish-copy (prepared, Some copied)
checked is (reference is Some (1, 1), offset is sequential, count is 2, bytes is Some copied, invalid is false, refused is false, untouched is false, value is Some 2)
publish is vfs immutable-file range-publish
published-state is vfs immutable-file range-published-state
returned is vfs immutable-file range-published-value
committed is publish (receipt, checked)
crossed is publish (receipt, checked with (reference is alias))
later is (reference is alias, offset is sequential, count is 10)
alias-call is invoke (published-state committed, (later, Some 3))
next-load is filesystems ext4 file-collection-next
reading is next-load (accepted, provider alias-call)
fresh is resume (reading, (waiting is false, delivered is Some (facts, 22, 3072, 1024, bitmap)))
last is resume (fresh, (waiting is false, delivered is Some (facts, 23, 30720, 1024, payload)))
tail-piece is propose (alias-call, piece last)
collected is take (last, feedback tail-piece)
completed is advance (tail-piece, answer collected)
"""
        self.compare_member([
            ("alias", "Some (1, 2)"),
            ("provider initial", display(Some((1, view, 0, 2)))),
            ("transfer prepared", display(Some(b"ab"))),
            ("returned crossed", "None"),
            ("provider (invoke (published-state crossed, (call, Some 2)))", display(Some((1, view, 0, 2)))),
            ("returned committed", "Some 2"),
            ("provider alias-call", display(Some((1, view, 2, 3)))),
            ("ask-block reading", plan(22, 3)),
            ("phase (resume (reading, data-map))", "FileLoadUnavailable"),
            ("ask-block fresh", plan(23, 30)),
            ("phase (resume (fresh, content))", "FileLoadUnavailable"),
            ("phase (after collected)", "FileLoadComplete"),
            ("transfer completed", display(Some(b"cde"))),
            ("phase (next-load (collected, provider initial))", "FileLoadUnavailable"),
        ], setup)

    def test_partial(self):
        view = version(1027)
        wanted = bytes(2) + b"abc"
        setup = opened_source(1027) + PROVIDER + f"""
call is (reference is Some (1, 1), offset is Some 1022, count is 10)
initial is invoke (installed, (call, Some 5))
scheduled is schedule-open ((picked, provider initial), (18, 22, 1024))
mapped is advance-index (scheduled, mask)
offered is handoff (advance-index (mapped, node))
head-piece is propose (initial, piece offered)
accepted is take (offered, feedback head-piece)
partial is advance (head-piece, answer accepted)
more is after accepted
data-map is (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap))
content is (waiting is false, delivered is Some (facts, 21, 30720, 1024, payload))
checked is resume (more, data-map)
last is resume (checked, content)
tail-piece is propose (partial, piece last)
collected is take (last, feedback tail-piece)
completed is advance (tail-piece, answer collected)
copied : List Int is {display(wanted)}
published is outcome (finish-copy (completed, Some copied))
"""
        key = Some((1, 1022, 5))
        self.compare_member([
            ("provider initial", display(Some((1, view, 1022, 5)))),
            ("pending scheduled", plan(18, 3)),
            ("pending mapped", plan(19, 32)),
            ("answer accepted", display((key, Some((view, 1022, bytes(2))), Some((view, 1024, 3))))),
            ("provider partial", "None"),
            ("transfer partial", "None"),
            ("ask-block more", plan(20, 3)),
            ("ask-block checked", plan(21, 30)),
            ("answer collected", display((key, Some((view, 1024, b"abc")), None))),
            ("phase (after collected)", "FileLoadComplete"),
            ("transfer completed", display(Some(wanted))),
            ("published bytes", display(Some(wanted))),
            ("published count", "10"),
            ("published offset", "Some 1022"),
            ("published reference", "Some (1, 1)"),
        ], setup, mapping=index((1, 32)), child=external([(1, 1, 30)]), length=1027)


# TK-DEC-675. Resolve the map on an open without asking for file
# data. The storage grant and the application's seek are separate.
MAP_CALLS = """
map-open is filesystems ext4 open-member-map
intervals is filesystems ext4 mapped-data-ranges
read-map is filesystems ext4 mapped-file-load
after-read is filesystems ext4 file-collection-map
"""
MAP_WALK = """
preparing is map-open (picked, (18, 22, 1024))
allocated is advance-index (preparing, mask)
mapped is advance-index (allocated, node)
"""


class OpenMap(IndexedComparison):
    def test_map(self):
        size = 4099
        view = version(size)
        ranges = [(0, 1024), (1024, 2048), (4096, 4099)]
        setup = opened_source(size) + MAP_CALLS + MAP_WALK + """
call is Some (1, verified, 4096, 3)
reading is read-map (mapped, call)
checked is resume (reading, (waiting is false, delivered is Some (facts, 20, 3072, 1024, bitmap)))
offered is resume (checked, (waiting is false, delivered is Some (facts, 21, 34816, 1024, payload)))
accepted is take (offered, (Some (1, 4096, 3), piece offered, no-window))
rejected is take (offered, (Some (2, 4096, 3), piece offered, no-window))
"""
        rows = [(0, 1, 30), (1, 1, 27), (2, 0x8001, 31), (4, 2, 34)]
        self.compare_member([
            ("pending preparing", plan(18, 3)),
            ("pending allocated", plan(19, 32)),
            ("pending mapped", "None"),
            ("piece (handoff mapped)", "None"),
            ("phase (handoff mapped)", "FileLoadUnavailable"),
            ("intervals (preparing, true)", "None"),
            ("intervals (allocated, true)", "None"),
            ("intervals (mapped, false)", "None"),
            ("intervals (mapped, true)", display(Some((1, view, ranges)))),
            ("phase (read-map (allocated, call))", "FileLoadUnavailable"),
            ("ask-block reading", plan(20, 3)),
            ("ask-block checked", plan(21, 34)),
            ("piece offered", display(Some((view, 4096, b"abc")))),
            ("intervals (after-read accepted, true)", display(Some((1, view, ranges)))),
            ("intervals (after-read rejected, true)", "None"),
            ("phase (read-map (after-read accepted, call))", "FileLoadUnavailable"),
        ], setup, child=external(rows), blocks=(27, 30, 31, 32, 34, 35), length=size)

    def test_refusals(self):
        setup = opened_source(5) + MAP_CALLS + MAP_WALK + """
refused is choose (member, (Some other-intent, Some (intent, verified)))
short is map-open (picked, (18, 19, 1024))
stopped is cancel-index allocated
"""
        self.compare_member([
            ("pending (map-open (refused, (18, 22, 1024)))", "None"),
            ("pending (map-open (picked, (18, 22, 1023)))", "None"),
            ("pending (map-open (picked, (17, 22, 1024)))", "None"),
            ("pending (advance-index (allocated, waiting))", plan(19, 32)),
            ("intervals (advance-index (short, mask), true)", "None"),
            ("intervals (advance-index (preparing, node), true)", "None"),
            ("phase (handoff (advance-index (allocated, failure)))", "FileLoadReadFailed"),
            ("intervals (advance-index (stopped, node), true)", "None"),
            ("phase (handoff stopped)", "FileLoadCancelled"),
            ("intervals (mapped, true)", "None"),
            ("phase (read-map (mapped, Some (1, verified, 0, 5)))", "FileLoadUnavailable"),
        ], setup, child=external([(0, 1, 30)], owner=12))

    def test_empty(self):
        setup = opened_source(0) + MAP_CALLS + """
ready is map-open (picked, (18, 18, 0))
"""
        self.compare_member([
            ("pending ready", "None"),
            ("intervals (ready, true)", display(Some((1, version(0), [])))),
            ("intervals (ready, false)", "None"),
            ("intervals (map-open (picked, (18, 17, 0)), true)", "None"),
            ("phase (read-map (ready, Some (1, verified, 0, 1)))", "FileLoadUnavailable"),
        ], setup, mapping=leaf(), blocks=(), length=0)


class IndexedSeek(IndexedComparison):
    with_vfs = True
    with_adapter = True

    def test_seek(self):
        # The adapter receives fixed file owner observations. Check
        # its return against the VFS before beginning a sequential read.
        setup = opened_source(4099, 5) + MAP_CALLS + MAP_WALK + f"""
attach-member is vfs immutable-file range-open-member
backing is filesystems ext4 open-backing
acquired is attach-member ((Some 5, {MAX}, 256), backing picked)
installed is vfs immutable-file range-installed (acquired, Some (5, 1))
origins : List (Int, Int) is Empty
profile is origins append (1, 0) append (2, 1) append (3, 1) append (4, 32768)
seek-source is (missing is false, owner is Some (5, 32768), reference is Some (5, 1))
prepare-seek is vfs descriptor-arguments descriptor-seek
seek-arguments is vfs descriptor-arguments descriptor-seek-request
search is vfs immutable-file range-extent-slot
feedback is vfs immutable-file range-extent-report
decide is vfs descriptor-arguments descriptor-extent-return
publish is vfs immutable-file range-extent-publish
returned is vfs immutable-file range-published-value
new-state is vfs immutable-file range-published-state
ranges is intervals (mapped, true)
find-hole is prepare-seek ((profile, seek-source), (100, 4))
find-data is prepare-seek ((profile, seek-source), (2048, 3))
at-end is prepare-seek ((profile, seek-source), (4099, 3))
end-hole is prepare-seek ((profile, seek-source), (4096, 4))
first-hole is search (installed, (seek-arguments find-hole, ranges))
after-hole is publish (first-hole, decide (find-hole, feedback first-hole))
next-data is search (new-state after-hole, (seek-arguments find-data, ranges))
after-data is publish (next-data, decide (find-data, feedback next-data))
missing-data is search (new-state after-data, (seek-arguments at-end, ranges))
after-miss is publish (missing-data, decide (at-end, feedback missing-data))
last-hole is search (new-state after-miss, (seek-arguments end-hole, ranges))
at-eof is publish (last-hole, decide (end-hole, feedback last-hole))
wrong is publish (next-data, decide (find-hole, feedback next-data))
unknown is search (installed, (seek-arguments find-hole, intervals (allocated, true)))
unavailable is feedback unknown
sequential : Optional Int is None
command is (reference is Some (5, 1), offset is sequential, count is 10)
read-call is vfs immutable-file range-call (new-state after-miss, (command, Some 3))
window is vfs immutable-file range-provider-request read-call
reading is read-map (mapped, window)
"""
        self.compare_member([
            ("returned after-hole", "Some 2048"),
            ("returned after-data", "Some 4096"),
            ("returned after-miss", "Some -6"),
            ("returned at-eof", "Some 4099"),
            ("returned wrong", "None"),
            ("unavailable reference", "None"),
            ("window", display(Some((5, version(4099), 4096, 3)))),
            ("ask-block reading", plan(20, 3)),
        ], setup, child=external([(0, 1, 30), (1, 1, 27), (2, 0x8001, 31), (4, 2, 34)]),
                            blocks=(27, 30, 31, 32, 34, 35), length=4099)


if __name__ == "__main__":
    unittest.main()
