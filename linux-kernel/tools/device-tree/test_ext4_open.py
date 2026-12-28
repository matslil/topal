"""TK-EXT4-OPEN-001. Open a file on an invented read-only mount."""

import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_file import ALLOCATION, CONTENT, READ, plan
from test_ext4_inode import inode
from test_ext4_lookup import LookupComparison
from test_ext4_vfs import version
from test_namespace import TREE
from test_open_flags import FLAGS


VERSION = version(5)
OPEN = """
select-member is filesystems ext4 member-open
backing is filesystems ext4 open-backing
outcome is filesystems ext4 open-outcome
"""
REGULAR = READ + OPEN + f"""
version is {display(VERSION)}
intent is (7, Some shell, 1, false, false, true, 0)
grant is Some (intent, version)
picked is select-member (member, (Some intent, grant))
"""


class Ext4Open(LookupComparison):
    def test_stat(self):
        # TK-DEC-554. A hole and one unwritten block. Only one byte
        # of the other block is visible, but both contribute sectors.
        item = inode(13, mode=0o100644, size=2049, sectors=4,
                     mapping=leaf((1, 0x8001, 27), (2, 1, 30)),
                     uid=0x11223344, gid=0xAABBCCDD,
                     times=((-1, 3999999996), (-2147483648, 169), (7, 3)))
        view = version(2049)
        details = (0x11223344, 0xAABBCCDD, 1024, 4)
        times = (-1, 999999999, 2147483648, 42, 12884901895, 0)
        self.selected([
            ("observe (picked, true)", display(Some((1, view, details, times)))),
            ("observe (second, true)", display(Some((2, view, details, times)))),
            ("observe (picked, false)", "None"),
            ("observe (refused, true)", "None"),
            ("observe (stale, true)", "None"),
        ], self.bind("object", item) + READ + OPEN + f"""
observe is filesystems ext4 open-stat
version is {display(view)}
intent is (7, Some shell, 1, false, false, true, 0)
grant is Some (intent, version)
picked is select-member (member, (Some intent, grant))
another is (7, Some shell, 2, false, false, true, 0)
second is select-member (member, (Some another, Some (another, version)))
refused is select-member (member, (Some another, grant))
stale is select-member (member, (Some intent, Some (intent, {display(version(2050))})))
""", blocks=(27, 30))

    def stat_records(self, samples):
        source = OPEN + f"""
inspect-target is filesystems ext4 member-target
observe is filesystems ext4 open-stat
version is {display(VERSION)}
intent is (7, Some shell, 1, false, false, true, 0)
grant is Some (intent, version)
"""
        cases = []
        for index, (fields, expected) in enumerate(samples):
            name = f"object{index}"
            item = inode(13, mode=0o100644, size=5, mapping=leaf(), **fields)
            source += self.bind(name, item) + f"""
member{index} is inspect-target ((selected, 17, 256), Some (facts, 17, 11264, 256, {name}))
picked{index} is select-member (member{index}, (Some intent, grant))
"""
            cases.append((f"observe (picked{index}, true)", display(expected)))
        self.selected(cases, source)

    def test_stat_extension(self):
        # A partial extension includes ctime and mtime only. A zero
        # extra size in this larger record gets the Linux expansion.
        times = ((-1, 21), (2, 28), (3, 10))
        self.stat_records([
            (dict(extra=12, sectors=0, times=times),
             Some((1, VERSION, (0, 0, 1024, 0), (-1, 0, 2, 7, 8589934595, 2)))),
            (dict(extra=0, flags=0xC0000, sectors=2, times=times),
             Some((1, VERSION, (0, 0, 1024, 4), (4294967295, 5, 2, 7, 8589934595, 2)))),
        ])

    def test_stat_invalid(self):
        self.stat_records([
            (dict(uid=0xFFFFFFFF), None),
            (dict(gid=0xFFFFFFFF), None),
            (dict(times=((1, 0), (2, 4000000000), (3, 0))), None),
        ])

    def test_data_ranges(self):
        # TK-DEC-552. Nonadjacent physical blocks, an unwritten run,
        # a gap and a final initialized run cut short by EOF.
        item = inode(13, mode=0o100644, size=4099, sectors=10,
                     mapping=leaf((0, 1, 30), (1, 1, 27), (2, 0x8001, 32), (4, 2, 34)))
        view = version(4099)
        ranges = [(0, 1024), (1024, 2048), (4096, 4099)]
        self.selected([
            ("intervals (picked, true)", display(Some((1, view, ranges)))),
            ("intervals (second, true)", display(Some((2, view, ranges)))),
            ("intervals (picked, false)", "None"),
            ("intervals (refused, true)", "None"),
            ("intervals (stale, true)", "None"),
        ], self.bind("object", item) + READ + OPEN + f"""
intervals is filesystems ext4 open-data-ranges
version is {display(view)}
intent is (7, Some shell, 1, false, false, true, 0)
grant is Some (intent, version)
picked is select-member (member, (Some intent, grant))
another is (7, Some shell, 2, false, false, true, 0)
second is select-member (member, (Some another, Some (another, version)))
refused is select-member (member, (Some another, grant))
stale is select-member (member, (Some intent, Some (intent, {display(version(4098))})))
""", blocks=(27, 30, 32, 34, 35))

    def regular(self, cases, extra=""):
        item = inode(13, mode=0o100644, size=5, mapping=leaf((0, 1, 30)))
        self.selected(cases, self.bind("object", item) + REGULAR + extra, blocks=(30,))

    def test_open_load(self):
        # TK-DEC-546. Equal inode versions on independent opens are
        # insufficient to associate a provider with a read.
        self.regular([
            ("backing picked", display(Some((1, VERSION, VERSION)))),
            ("backing reopened", display(Some((2, VERSION, VERSION)))),
            ("query valid", plan(18, 3)),
            ("query (load ((reopened, second-window), budget))", plan(18, 3)),
            ("query (load ((reopened, first-window), budget))", "None"),
            ("query (load ((picked, second-window), budget))", "None"),
            ("query (load ((picked, Some (1, older, 0, 5)), budget))", "None"),
            ("query (load ((picked, absent), budget))", "None"),
            ("query (load ((refused, first-window), budget))", "None"),
            ("query (load ((picked, first-window), (17, 20, 1024)))", "None"),
            ("query (load ((picked, first-window), (18, 20, 1023)))", "None"),
            ("query (load ((picked, Some (1, version, 1, 5)), budget))", "None"),
            ("query data-read", plan(19, 30)),
            ("piece ready", display(Some((VERSION, 0, b"abcde")))),
        ], self.bind_block("payload", b"abcdeTAIL" + bytes(1015)) + f"""
load is filesystems ext4 open-file-load
query is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
another is (7, Some shell, 2, false, false, true, 0)
reopened is select-member (member, (Some another, Some (another, version)))
refused is select-member (member, (Some another, grant))
older is {display((*VERSION[:5], VERSION[5] - 1, *VERSION[6:]))}
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
first-window is Some (1, version, 0, 5)
second-window is Some (2, version, 0, 5)
budget is (18, 20, 1024)
valid is load ((picked, first-window), budget)
data-read is deliver (valid, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
ready is deliver (data-read, (waiting is false, delivered is Some (facts, 19, 30720, 1024, payload)))
""")

    def test_decision(self):
        self.regular([
            ("backing picked", display(Some((1, VERSION, VERSION)))),
            ("backing plain", display(Some((1, VERSION, VERSION)))),
            ("failure lookup-error", "Some -20"),
            ("backing wrong-kind", "None"),
            ("backing wrong-name", "None"),
            ("backing stale", "None"),
        ], f"""
direct is (7, Some shell, 1, false, false, false, 0)
plain is select-member (member, (Some direct, Some (direct, version)))
folder is (7, Some shell, 1, false, true, true, 3)
wrong-kind is select-member (member, (Some folder, Some (folder, version)))
failure is outcome (wrong-kind, (-40, -20))
alias is (7, Some alt, 1, false, false, true, 0)
wrong-name is select-member (member, (Some alias, Some (alias, version)))
old is {display((*VERSION[:5], VERSION[5] + 1, *VERSION[6:]))}
stale is select-member (member, (Some intent, Some (intent, old)))
""")

    def test_binding(self):
        self.regular([
            ("refused", display([False] * 7 + [True])),
            ("invalid", display([False] * 5 + [True])),
            ("backing (select-member (member, (absent, grant)))", "None"),
            ("backing (select-member (member, (Some intent, missing)))", "None"),
        ], """
absent : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
missing : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
no-name : Optional List Int is None
inputs : List (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is Empty
first-pair is inputs append (8, Some shell, 1, false, false, true, 0) append (7, Some alt, 1, false, false, true, 0)
another is first-pair append (7, Some shell, 2, false, false, true, 0) append (7, Some shell, 1, true, false, true, 0)
flags is another append (7, Some shell, 1, false, true, true, 0) append (7, Some shell, 1, false, false, false, 0)
requests is flags append (7, Some shell, 1, false, false, true, 1) append intent
bad is inputs append (0, Some shell, 1, false, false, true, 0) append (7, no-name, 1, false, false, true, 0)
bad-id is bad append (7, Some shell, 0, false, false, true, 0) append (7, Some shell, 1, true, false, true, 0)
bad-limit is bad-id append (7, Some shell, 1, false, false, true, -1) append intent
offered? is fn (item : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))) -> Boolean
  item
    None then false
    Some fields then true
initial : List Boolean is Empty
refused is requests fold initial { seen, q } seen append (offered? (backing (select-member (member, (Some q, grant)))))
invalid is bad-limit fold initial { seen, q } seen append (offered? (backing (select-member (member, (Some q, Some (q, version))))))
""")


MOUNT_TREE = """
empty : List Int is Empty
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
root-row is rows append (1, 1, empty, true, false, 0, 493)
entries is root-row append (7, 1, mount, true, true, 0, 493)
tree is vfs namespace namespace-tree (entries, 255)
no-link : Optional (Int, List Int, List Int, Int, List Int) is None
mounted is vfs namespace namespace-link-view (tree, no-link)
home is vfs namespace cwd-root tree
"""
MOUNT_REQUEST = MOUNT_TREE + """flags is vfs open-flags boot-open-flags word
intent is vfs open-flags boot-linked-intent word
status is vfs open-flags boot-open-status flags
q is vfs namespace namespace-linked-request ((path append 0, 4096), intent)
codes is vfs descriptor-arguments descriptor-results ()
"""
MOUNT_PROPOSAL = """
proposal is vfs descriptors slots-open-path ((original, status), vfs namespace namespace-linked-slot q)
opening is vfs descriptors slots-opening proposal
base is vfs open-flags boot-open-base ()
begun is vfs namespace namespace-begin-linked ((home, q), (opening, base))
absent : Optional Int is None
ignored is (descriptor is absent, object is absent)
prepared is vfs namespace namespace-prepare-linked (begun, (ignored, mounted))
resolved is vfs namespace namespace-finish-linked (prepared, budget)
delegated is vfs namespace namespace-open-delegation resolved
"""
MOUNT = MOUNT_REQUEST + "original is vfs descriptors slots-empty (codes limit)" + MOUNT_PROPOSAL
INSTALL = """
errors is vfs descriptor-arguments link-read-errors ()
lookup-result is outcome (picked, (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open opening
acquire is vfs immutable-file range-open-member
opened is acquire (limits, backing picked)
acquired is vfs immutable-file range-acquired
report is vfs descriptors slots-report (acquired opened)
complete-open is vfs descriptors slots-open-return
installed is complete-open ((original, proposal, report), (lookup-result, codes))
number is vfs descriptors slots-return-value
committed is vfs descriptors slots-return-state installed
reference is vfs descriptors slots-reference (committed, 0)
"""

EXCHANGE = """
propose-range is vfs immutable-file range-provider-collect
range-feedback is vfs immutable-file range-provider-report
advance-range is vfs immutable-file range-provider-advance
collect-file is filesystems ext4 file-load-collect
after-collect is filesystems ext4 file-collected-load
file-reply is filesystems ext4 file-collection-reply
next-load is filesystems ext4 file-collection-next
"""


class Ext4Slot(LookupComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *MODULES, TREE, FLAGS],
                             answer, check_file=check_file)

    def mount(self, path, word=0, budget=0):
        return (self.bind("mount", b"disk") + self.bind("path", path)
                + f"word is {word}\nbudget is {budget}\n" + MOUNT)

    def test_sparse_reopen(self):
        # Two descriptions name the same bytes. Neither a hole nor an
        # unwritten extent needs a read, so also check the actual offers.
        item = inode(13, mode=0o100644, size=1027, mapping=leaf((1, 0x8001, 30)))
        view = version(1027)
        source = self.bind("object", item) + READ + OPEN + self.mount(b"/disk/shell")
        self.selected([
            ("number installed", "Some 0"),
            ("number second-slot", "Some 1"),
            ("reference", "Some (1, 1)"),
            ("next-ref", "Some (2, 1)"),
            ("confirm-slot (proposal, installed)", "Some (1, 1)"),
            ("confirm-slot (next-proposal, second-slot)", "Some (2, 1)"),
            ("confirm-slot (proposal, second-slot)", "None"),
            ("provider wrong-open", "None"),
            ("first-window", display(Some((1, view, 1022, 5)))),
            ("second-window", display(Some((2, view, 1022, 5)))),
            ("phase crossed", "FileLoadUnavailable"),
            ("piece crossed", "None"),
            ("piece (load ((picked, second-window), budgetless))", "None"),
            ("piece (load ((picked, first-window), budgetless))",
             display(Some((view, 1022, bytes(2))))),
            ("query head-load", "None"),
            ("piece head-load", display(Some((view, 1022, bytes(2))))),
            ("phase (after-collect wrong-receipt)", "FileLoadUnavailable"),
            ("file-reply wrong-receipt", "(None, None, None)"),
            ("vfs immutable-file range-call-request declined", "None"),
            ("file-reply first-step", display((Some((2, 1022, 5)),
                                               Some((view, 1022, bytes(2))), Some((view, 1024, 3))))),
            ("provider partial", "None"),
            ("transfer partial", "None"),
            ("query tail-load", "None"),
            ("piece tail-load", display(Some((view, 1024, bytes(3))))),
            ("file-reply last-step", display((Some((2, 1022, 5)),
                                              Some((view, 1024, bytes(3))), None))),
            ("transfer (advance-range (suffix-collected, file-reply first-step))", "None"),
            ("phase finished", "FileLoadComplete"),
            ("phase (after-collect repeated)", "FileLoadComplete"),
            ("file-reply repeated", "(None, None, None)"),
            ("transfer (advance-range (suffix-collected, file-reply repeated))", "None"),
            ("transfer ready", display(Some(bytes(5)))),
            ("phase (next-load (first-step, second-window))", "FileLoadUnavailable"),
            ("phase (next-load (repeated, second-window))", "FileLoadUnavailable"),
            ("phase (next-load (last-step, first-window))", "FileLoadUnavailable"),
            ("query again-sparse", "None"),
            ("piece again-sparse", display(Some((view, 1022, bytes(2))))),
        ], source + f"""
version is {display(view)}
grant is Some ((7, Some shell, 1, false, false, true, 0), version)
picked is select-member (member, (delegated, grant))
""" + INSTALL + EXCHANGE + """
next-proposal is vfs descriptors slots-open-path ((committed, status), vfs namespace namespace-linked-slot q)
next-id is vfs descriptors slots-opening next-proposal
next-begin is vfs namespace namespace-begin-linked ((home, q), (next-id, base))
next-ready is vfs namespace namespace-prepare-linked (next-begin, (ignored, mounted))
next-result is vfs namespace namespace-finish-linked (next-ready, budget)
next-request is vfs namespace namespace-open-delegation next-result
next-grant is Some ((7, Some shell, 2, false, false, true, 0), version)
reopened is select-member (member, (next-request, next-grant))
next-outcome is outcome (reopened, (errors exhausted, errors not-directory))
next-limits is vfs descriptor-arguments descriptor-read-open next-id
next-file is acquire (next-limits, backing reopened)
next-report is vfs descriptors slots-report (acquired next-file)
second-slot is complete-open ((committed, next-proposal, next-report), (next-outcome, codes))
both is vfs descriptors slots-return-state second-slot
next-ref is vfs descriptors slots-reference (both, 1)
confirm-slot is vfs descriptors slots-open-reference
hold is vfs immutable-file range-installed
first-state is hold (opened, confirm-slot (proposal, installed))
second-state is hold (next-file, confirm-slot (next-proposal, second-slot))
wrong-state is hold (opened, confirm-slot (next-proposal, second-slot))
invoke is vfs immutable-file range-call
provider is vfs immutable-file range-provider-request
first-request is (reference is reference, offset is Some 1022, count is 5)
next-window is (reference is next-ref, offset is Some 1022, count is 5)
first-read is invoke (first-state, (first-request, Some 5))
second-read is invoke (second-state, (next-window, Some 5))
wrong-open is invoke (wrong-state, (first-request, Some 5))
first-window is provider first-read
second-window is provider second-read
budgetless is (18, 18, 0)
load is filesystems ext4 open-file-load
query is filesystems ext4 file-load-request
phase is filesystems ext4 file-load-phase
piece is filesystems ext4 file-load-piece
transfer is vfs immutable-file range-call-transfer
crossed is load ((reopened, first-window), budgetless)
head-load is load ((reopened, second-window), budgetless)
other-open is propose-range (first-read, piece head-load)
wrong-receipt is collect-file (head-load, range-feedback other-open)
prefix-collected is propose-range (second-read, piece head-load)
declined is advance-range (prefix-collected, file-reply wrong-receipt)
first-step is collect-file (head-load, range-feedback prefix-collected)
partial is advance-range (prefix-collected, file-reply first-step)
tail-load is after-collect first-step
suffix-collected is propose-range (partial, piece tail-load)
last-step is collect-file (tail-load, range-feedback suffix-collected)
ready is advance-range (suffix-collected, file-reply last-step)
finished is after-collect last-step
repeated is collect-file (finished, range-feedback suffix-collected)
again-sparse is next-load (last-step, second-window)
""", blocks=(30,))

    def test_delivery(self):
        item = inode(13, mode=0o100644, size=5, mapping=leaf((0, 1, 30)))
        source = self.bind("object", item) + READ + OPEN + self.mount(b"/disk/shell")
        payload = self.bind_block("payload", b"abcdeTAIL" + bytes(1015))
        self.selected([
            ("delegated", display(Some((7, Some(b"shell"), 1, False, False, True, 0)))),
            ("number installed", "Some 0"),
            ("reference", "Some (1, 1)"),
            ("acquired stale", "None"),
            ("number unconfirmed", "None"),
            ("vfs descriptors slots-reference (retained, 0)", "None"),
            ("confirm-slot (proposal, unconfirmed)", "None"),
            ("vfs immutable-file range-io-reference (discarded, reference)", "None"),
            ("vfs immutable-file range-transfer ready", display(Some(b"abcde"))),
        ], source + f"""
grant is Some ((7, Some shell, 1, false, false, true, 0), {display(VERSION)})
picked is select-member (member, (delegated, grant))
""" + INSTALL + payload + """
stale is acquire ((Some 2, 1000, 32), backing picked)
missing is vfs descriptors slots-report (acquired stale)
unconfirmed is complete-open ((original, proposal, missing), (lookup-result, codes))
retained is vfs descriptors slots-return-state unconfirmed
confirm-slot is vfs descriptors slots-open-reference
hold is vfs immutable-file range-installed
discarded is hold (opened, confirm-slot (proposal, unconfirmed))
owner is hold (opened, confirm-slot (proposal, installed))
planned is vfs immutable-file range-prepare (owner, ((1, 1), absent, 5, Some 5))
reading is filesystems ext4 range-read (member, vfs immutable-file range-request planned)
""" + ALLOCATION + CONTENT + """
ready is vfs immutable-file range-receive (planned, filesystems ext4 range-piece received)
""", blocks=(30,))


if __name__ == "__main__":
    unittest.main()
