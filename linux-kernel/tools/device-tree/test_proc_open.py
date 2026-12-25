"""TK-LINUX-PROC-OPEN-001. The mount and all owners are immutable test data."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_cwd_calls import (
    ADAPTER, CALLS, CURSOR, DIRECTORIES, ENCODER, FLAGS, PREPARE, SLOTS, TABLE, answers, path,
)
from test_device_tree import Some, display
from test_dirent64 import record
from test_firmware_namespace import (
    BOOT, FIRMWARE, IDENTITIES, LIBRARIES, MODULES as TREE_MODULES, MOUNT, TREE,
)
from test_mounted_stat import ENCODE, PROC, TIMES, attrs, packed
from test_open_flags import CLOEXEC, DIRECTORY, NOFOLLOW
from test_proc_directory import INVENTORY, KEY, LIMIT, ROWS
from test_stat_link import MODULES as STAT_MODULES, QUERY


OWNER = INVENTORY + """
authorize is linux boot-namespace boot-proc-open
chosen is linux boot-namespace boot-proc-selection
listing is linux boot-namespace boot-proc-listing
outcome is linux boot-namespace boot-proc-outcome
verify is linux boot-namespace boot-proc-identity
no-suffix : Optional List Int is None
no-request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
no-report : Optional (Int, Int, Int, Boolean, Boolean) is None
read is Some (7, no-suffix, 5, false, true, true, 40)
permit is Some (7, 9, 5, false, true)
"""
PUBLICATION = """
mount is linux boot-namespace boot-proc-attach
publish is linux boot-namespace boot-proc-binding
bind is vfs namespace namespace-link-view
with-proc is mount (proc-view, (9, candidate))
system is validate (with-proc, 255)
publication is publish proc-view
mounted is bind (system, publication)
"""
MOUNTED = MOUNT + OWNER + PUBLICATION + SLOTS + DIRECTORIES + f"""
home is start system
intent is vfs open-flags boot-linked-intent
status is vfs open-flags boot-open-status
flags is vfs open-flags boot-open-flags
ordinary is vfs open-flags boot-open-base
errors is vfs open-flags boot-open-errors
path-errors is errors (codes bad-descriptor)
request is vfs namespace namespace-linked-request
slot-for is vfs namespace namespace-linked-slot
propose is vfs descriptors slots-open-path
begin is vfs namespace namespace-begin-linked
ready is vfs namespace namespace-prepare-linked
finish is vfs namespace namespace-finish-linked
handoff is vfs namespace namespace-open-delegation
allowance is linux boot-namespace boot-link-budget
complete is vfs descriptors slots-open-return
next-table is vfs descriptors slots-return-state
returned is vfs descriptors slots-return-value
measure-rows is vfs dirent64 measure-listing64
ignored is (descriptor is absent, object is absent)
name : List Int is {display(b"/proc")}
"""
MODULES = [FIRMWARE, BOOT, ADAPTER, TABLE, CURSOR, ENCODER, IDENTITIES, TREE, FLAGS]


def opening(word, decision="permit"):
    return f"""
word is {word}
q is request ((name append 0, 4096), intent word)
slot is propose ((live, status (flags word)), slot-for q)
a is begin ((home, q), (opening slot, ordinary ()))
prepared is ready (a, (ignored, mounted))
delegated is handoff (finish (prepared, allowance ()))
approved is authorize (proc-view, (delegated, {decision}))
measured is measure-rows (listing approved)
acquired is open-dir (chosen approved, measured)
receipt is report (dir-acquired acquired)
result-code is outcome (approved, path-errors directory-write)
installed is complete ((live, slot, receipt), (result-code, codes))
current is next-table installed
pair is ref (current, 4)
cursor is dir-state acquired
"""


class ProcOpen(PublishedComparison):
    def compare_open(self, body, *expected):
        self.compare_text(self.snapshot_source() + MOUNTED + body,
                          FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY, MODULES,
                          answers(*expected), check_file=True)

    def test_select(self):
        # The receipt binds the request even when the number matches.
        self.compare_text(OWNER + """
request is authorize (proc-view, (read, permit))
bad is authorize (proc-view, (read, Some (7, 9, 5, true, true)))
unknown is authorize (proc-view, (read, no-report))
(
  chosen request, listing request, chosen bad, listing bad, chosen unknown, listing unknown
)
""", LINUX_LIBRARY, [BOOT], display((Some(5), Some(ROWS), None, None, None, None)),
                          check_file=True)

    def test_directory(self):
        self.compare_open(opening(DIRECTORY | NOFOLLOW | CLOEXEC) + """
without is complete ((live, slot, report no-ref), (result-code, codes))
wrong is complete ((live, slot, report (Some (5, 2))), (result-code, codes))
(
  delegated, chosen approved, dir-acquired acquired,
  returned without, ref (next-table without, 4), returned wrong, ref (next-table wrong, 4),
  returned installed, entry (current, 4), pair, status-of (current, 4)
)
""", "Some (7, None, 5, false, true, false, 40)", "Some 5", "Some (5, 1)",
            "None", "None", "None", "None", "Some 4", "Some (4, 5, 1, true)",
            "Some (5, 1)", f"Some {32768 | NOFOLLOW | DIRECTORY}")

    def test_write(self):
        self.compare_open(opening(1, "Some (7, 9, 5, true, true)") + """
(
  delegated, chosen approved, listing approved, dir-acquired acquired,
  returned installed, pair, answer (allocate (current, (false, 0)))
)
""", "Some (7, None, 5, true, false, true, 40)", "None", "None", "None",
            "Some -21", "None", "Assigned (4, 5, 1)")

    def test_refusals(self):
        # A child belongs to a different resolver. A budget of zero
        # can still select the root. A negative budget is invalid.
        cases = [
            ("proc-view", "no-request", "permit"),
            ("invalid", "read", "permit"),
            ("proc-view", "read", "Some (7, 9, 5, false, false)"),
            ("proc-view", "read", "Some (6, 9, 5, false, true)"),
            ("proc-view", "read", "Some (7, 10, 5, false, true)"),
            ("proc-view", "read", "Some (7, 9, 6, false, true)"),
            ("proc-view", "Some (6, no-suffix, 5, false, true, true, 40)", "permit"),
            ("proc-view", "Some (7, Some sys, 5, false, true, true, 40)", "permit"),
            ("proc-view", "Some (7, no-suffix, 5, false, true, true, -1)", "permit"),
            ("proc-view", "Some (7, no-suffix, 5, false, true, true, 41)", "permit"),
        ]
        lines = [
            OWNER,
            "invalid is make-proc (mounted-proc, (registered, 40, 40, visible))",
            "final is Some (7, no-suffix, 5, false, false, false, 0)",
        ]
        fields = ["chosen (authorize (proc-view, (final, permit)))"]
        for i, (view, request, report) in enumerate(cases):
            lines.append(f"r{i} is authorize ({view}, ({request}, {report}))")
            fields.append(f"r{i}")
        self.compare_text("\n".join(lines + [answers(*fields), ""]), LINUX_LIBRARY, [BOOT],
                          answers("Some 5", *(["UnconfirmedProc"] * len(cases))), check_file=True)

    def test_observations(self):
        self.compare_text(OWNER + """
result is authorize (proc-view, (read, permit))
rows is listing result
copy is fn (source : Optional List (Int, Int, Int, List Int)) -> List (Int, Int, Int, List Int)
  empty : List (Int, Int, Int, List Int) is Empty
  source
    Some data then data
    None then empty

items is copy rows
wrong is items append (54, 100, 4, sys)
fewer is items select { (inode, cookie, kind, key) } not (inode = 53)
changed is make-proc (mounted-proc, (registered, 40, 42, visible))
different is copy (proc-rows changed)
missing : Optional (Int, Int, List (Int, Int, Int, List Int)) is None
(
  verify (result, (9, Some (5, 1, items))),
  verify (result, (9, Some (5, 2, items))),
  verify (result, (10, Some (5, 1, items))),
  verify (result, (9, Some (4, 1, items))),
  verify (result, (9, Some (5, 0, items))),
  verify (result, (9, Some (5, 1, wrong))),
  verify (result, (9, Some (5, 1, fewer))),
  verify (result, (9, Some (5, 1, different))),
  verify (result, (9, missing))
)
""", LINUX_LIBRARY, [BOOT], display((Some((5, 1, 7)), Some((5, 2, 7)), *([None] * 7))),
                          check_file=True)

    def test_cwd(self):
        # The retained dot row says inode 1. The namespace must receive
        # object 7, or the relative system tree lookup cannot succeed.
        self.compare_open(opening(0) + f"""
observed is vfs directory directory-cwd-observation
by-mount is vfs namespace cwd-by-mounted-descriptor
proc-path is linux boot-namespace boot-proc-path
copy-name is vfs namespace namespace-copy
lookup-link is vfs namespace cwd-lookup-linked
prepare-cwd is vfs namespace cwd-linked-plan
loop-error is vfs descriptor-arguments link-loop-error
first-page is read-dir (cursor, (pair, (48, 48, true)))
later is dir-state first-page
seen is check-fd ((current, limit), (decode-fd 4, pair))
measured-rows is observed (later, (pair, measured))
identity is verify (approved, (9, measured-rows))
bound is select-cwd ((4, initial-owners, seen), (no-ref, identity))
local is by-fd (home, bound)
wrong-name : List Int is {display(b"/tmp")}
wrong is by-mount (home, (bound, wrong-name))
enter is by-mount (home, (bound, proc-path ()))
refused is finish-cwd (enter, (Some (7, false), denied))
entered is finish-cwd (enter, (Some (7, true), denied))
parent : List Int is {display(b"..")}
prefix is copy-name (dt-key append 0, 4096)
relative is lookup-link ((updated entered, prefix), (mounted, allowance ()))
next-plan is prepare-cwd (relative, (path-errors, loop-error ()))
next is finish-cwd (next-plan, (Some (101, true), denied))
following is read-dir (later, (pair, (24, 24, true)))
(
  returned installed, dir-reply first-page, identity, target local, target wrong,
  number refused, here (updated refused), target enter, number entered,
  here (updated entered), find (updated entered, parent),
  target next-plan, number next, here (updated next), dir-reply following
)
""", "Some 4", "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)", "Some (5, 1, 7)",
            "None", "None", "Some -13", path(b"/"), "Some 7", "Some 0", path(b"/proc"),
            "LocalObject 3", "Some 101", "Some 0",
            path(b"/sys/firmware/devicetree/base"), "DirectoryRead Advanced (RecordSpan (2, 3, 24), 3)")

    def test_pages(self):
        # The first page ends at the Device Tree link. The last process
        # on the second page carries the iterator's final position.
        head = b"".join(record(*row) for row in ROWS[:5])
        tail = b"".join(record(*row) for row in ROWS[5:])
        self.assertEqual((len(head), len(tail)), (128, 128))
        self.compare_open(opening(DIRECTORY) + """
decode-list is vfs descriptor-arguments decode-listing
choose is vfs descriptor-arguments descriptor-listing
identify is vfs descriptor-arguments listing-reference
confirm is vfs descriptor-arguments confirm-listing
iteration is vfs descriptor-arguments listing-request
verified is vfs directory directory-io-reference
prepare-page is vfs directory directory-prepare-slot
stage is vfs directory directory-staging
offer is vfs dirent64 prepare-dirents64
transfer is vfs dirent64 dirent64-transfer
deliver is vfs dirent64 dirent64-delivery
amount is vfs dirent64 dirent64-confirmation
advance is vfs directory directory-finish
completed is vfs directory directory-completion
count-result is vfs dirent64 dirent64-result
source is check-fd ((current, limit), (decode-fd 4, pair))
selected is choose (decode-list (4, 128), (initial-owners, source))
confirmed-ref is verified (cursor, identify selected)
query is iteration (confirm (selected, (no-ref, confirmed-ref)))
before is prepare-page (cursor, (query, 128))
first-page is stage (cursor, before)
first-bytes is transfer (offer (first-page, Some 128))
first-reply is deliver ((first-page, Some 128), first-bytes)
first-read is advance (cursor, (before, amount first-reply))
middle is dir-state first-read
second is prepare-page (middle, (query, 128))
second-page is stage (middle, second)
second-bytes is transfer (offer (second-page, Some 128))
wrong is deliver ((second-page, Some 128), first-bytes)
unchanged is advance (middle, (second, amount wrong))
retained is dir-state unchanged
retry is prepare-page (retained, (query, 128))
again is stage (retained, retry)
second-reply is deliver ((again, Some 128), second-bytes)
second-read is advance (retained, (retry, amount second-reply))
last is dir-state second-read
at-end is prepare-page (last, (query, 128))
no-page is stage (last, at-end)
no-size : Optional Int is None
no-copy : Optional List Int is None
no-data is deliver ((no-page, no-size), no-copy)
final is advance (last, (at-end, amount no-data))
(
  returned installed, first-bytes, count-result (first-reply, completed first-read),
  second-bytes, count-result (wrong, completed unchanged), dir-reply unchanged,
  count-result (second-reply, completed second-read), count-result (no-data, completed final)
)
""", "Some 4", display(Some(head)), "Some 128", display(Some(tail)), "None",
            "DirectoryRead Retained (RecordSpan (5, 10, 128), 5)", "Some 128", "Some 0")

    def test_attachment(self):
        source = self.snapshot_source() + MOUNT + INVENTORY + PUBLICATION
        self.compare_text(source + f"""
walk is vfs namespace namespace-lookup-linked
found is vfs namespace namespace-link-result
options is linux boot-namespace boot-link-options
path : List Int is {display(b"/proc/device-tree")}
start is ((absent, path), options true)
stale is validate (mount (proc-view, (10, candidate)), 255)
invalid is make-proc (mounted-proc, (registered, 40, 40, visible))
missing is validate (mount (invalid, (9, candidate)), 255)
bare is make-proc ((7, 9, {LIMIT}, no-publication), (static, 40, 41, visible))
plain is validate (mount (bare, (9, candidate)), 255)
wrong is make-proc ((7, 9, {LIMIT}, Some (65001, 102)), inventory)
bad is validate (mount (wrong, (9, candidate)), 255)
unpublished is bind (plain, publish bare)
mismatch is bind (bad, publish wrong)
ok is walk (mounted, start)
delegated is walk (unpublished, start)
refused is walk (mismatch, start)
(
  found ok, lookup (stale, (absent, base-path)),
  lookup (missing, (absent, base-path)), found delegated, found refused
)
""", LIBRARIES, TREE_MODULES, answers(
            "LocalObject 101", "UnavailableTree", "UnavailableTree",
            f"ExternalPath (7, {display(KEY)})", "UnavailableTree",
        ), check_file=True)

    def test_stat(self):
        # The supplied inode agrees with the directory record. An
        # otherwise correct report with the target's inode is stale.
        self.assertEqual(PROC[1], ROWS[4][0])
        alternate = (PROC[0], 101, *PROC[2:])
        expected = packed(attrs(PROC, 0o120777, 1, 29), TIMES)
        setup = f"path : List Int is {display(b'/proc/device-tree')}\n"
        source = self.snapshot_source() + MOUNT + INVENTORY + PUBLICATION + setup + QUERY + ENCODE
        self.compare_text(source + f"""
check-link is linux boot-namespace boot-proc-link-stat
q is begin ((home, Some terminated, 4096), lstat-name ())
plan is prepare (q, local)
observed is observation (complete (plan, budget))
chosen is link observed
claim is (7, dt-key, base-path)
no-link : Optional (Int, List Int, List Int) is None
times is {display(TIMES)}
reply is Some (claim, true, {display(PROC)}, times)
wrong is Some (claim, true, {display(alternate)}, times)
refused is Some (claim, false, {display(PROC)}, times)
bare is make-proc ((7, 9, {LIMIT}, no-publication), (static, 40, 41, visible))
current is check-link (proc-view, (9, chosen, reply))
record is stage ((no-error, current), Some 144)
(
  offer record, check-link (proc-view, (9, chosen, wrong)),
  check-link (proc-view, (9, chosen, refused)), check-link (proc-view, (10, chosen, reply)),
  check-link (bare, (9, chosen, reply)),
  check-link (proc-view, (9, no-link, reply)),
  check-link (proc-view, (9, Some (6, dt-key, base-path), reply))
)
""", LIBRARIES, STAT_MODULES, display((Some(expected), *([None] * 6))), check_file=True)

    def test_mount_path(self):
        # The mount path is supplied by the owner. Even matching
        # numbers cannot turn a local directory into a mount.
        self.compare_text(PREPARE + CALLS + f"""
select-mount is vfs namespace cwd-by-mounted-descriptor
tmp : List Int is {display(b"/tmp")}
bin : List Int is {display(b"/bin")}
relative : List Int is {display(b"tmp")}
child : List Int is {display(b"/tmp/file")}
owner is (object is Some 6, error is absent)
local is (object is Some 4, error is absent)
conflict is (object is Some 6, error is Some -9)
missing is (object is absent, error is Some -9)
home is start mounted
valid is select-mount (home, (owner, tmp))
failed is select-mount (home, (missing, tmp))
stopped is finish-cwd (failed, (unknown, denied))
(
  target valid, target (select-mount (home, (owner, relative))),
  target (select-mount (home, (owner, child))), target (select-mount (home, (local, bin))),
  target (select-mount (start initial, (owner, tmp))),
  target (select-mount (home, (conflict, tmp))), number stopped, here (updated stopped)
)
""", LINUX_LIBRARY + VFS_LIBRARY, [BOOT, TREE], answers(
            "Some 6", *(["None"] * 5), "Some -9", path(b"/"),
        ), check_file=True)


if __name__ == "__main__":
    unittest.main()
