"""TK-EXT4-PROGRAM-ACQUIRE-001. A retained name and two ext4 metadata windows."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE, row
from test_exec_lookup import CALLER, TREE
from test_ext4 import HeaderComparison
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_interpreter import VIEW
from test_ext4_iteration import plan
from test_ext4_program_ranges import BLOCK_REPORTS, read_window
from test_ext4_program_search import ProgramSearchComparison
from test_ext4_storage import STORAGE_CALLS
from test_program_ranges import CLOSED, READERS
from test_search_member import BACKING


NAME = b"/tmp/shell"
SELECTION_KEY = (101, 41, NAME, 102, 120, 0o555, 42)
RAW_NAME = NAME + b"\0"
RECORD = row(3, 120, len(RAW_NAME))
PREFIX = header() + RECORD + RAW_NAME
APPROVAL = (CALLER, b"/disk/app", 101, len(PREFIX), 0o755, 41)
# The oracle and the mounted reader must agree on every ticket and byte.
# The prefix keeps its original count even when the file is shorter.
WINDOWS = (
    ("front", (6, 101, 41, 0, 256), PREFIX),
    ("rows", (2, 101, 41, 64, 56), RECORD),
    ("name", (3, 101, 41, 120, len(RAW_NAME)), RAW_NAME),
    ("head", (4, 102, 42, 0, 64), header(3)),
    ("last", (5, 102, 42, 64, 56), bytes(56)),
)
INSPECTION = """
select-name is policy elf-interpreter select-interpreter
no-error : Optional Int is None
ask-window is linux elf64-programs inspection-request
inspect-window is linux elf64-programs inspection-return
inspect-file is linux elf64-programs inspection-begin (Some (101, 41))
"""
DECIDE = """
review is linux elf64-programs inspection-policy front-state
permitted is linux elf64-programs inspection-decide (front-state, (review, Some 0, Some (101, 41, 1)))
"""
SEARCH = """
step is linux elf64-programs inspection-main name-state
task is linux elf64-programs interpreter-search step
"""
RESOLVE = """
found is linux elf64-programs interpreter-resolve (step, result)
permission is linux elf64-programs interpreter-check found
approved-peer is linux elf64-programs interpreter-authorize (found, (permission, Some 0))
selection is linux elf64-programs interpreter-retention-key (approved-peer, 42)
peer-ticket is linux elf64-programs inspection-peer-request
advance-peer is linux elf64-programs inspection-peer-return
"""


class InterpreterRequests(HeaderComparison):
    show_stages = True

    def test_requests(self):
        # Feed fixed VFS reports to the x86-64 reader. Check each issued
        # ticket independently before accepting the resulting file order.
        setup = self.bind("spelling", NAME) + self.bind("submitted", APPROVAL[1]) + INSPECTION + f"""
approved is Some ({display(CALLER)}, submitted, 101, {len(PREFIX)}, 493, 41)
"""
        for label, ticket, data in WINDOWS:
            setup += self.bind(label, data)
            setup += f"{label}-answer is (ticket is {display(Some(ticket))}, bytes is Some {label})\n"
        setup += """
front-state is inspect-window (inspect-file, (front-answer, no-error))
""" + DECIDE + """
rows-state is inspect-window (permitted, (rows-answer, no-error))
name-state is inspect-window (rows-state, (name-answer, no-error))
""" + SEARCH + """
result is (origin is Some (101, 41, spelling), selected is Some (102, 120, 365), error is no-error)
""" + RESOLVE + """
retained is Some (101, 41, spelling, 102, 120, 365, 42)
paired is linux elf64-programs inspection-attach (name-state, (approved-peer, 42, retained))
next is advance-peer (paired, ((selection is retained, ticket is head-answer ticket, bytes is head-answer bytes), no-error))
complete is advance-peer (next, ((selection is retained, ticket is last-answer ticket, bytes is last-answer bytes), no-error))
files is linux elf64-programs inspection-pair (complete, (retained, Some (102, 42, 1)))
versions is linux elf64-programs program-reader-versions
live is (main is approved, retained is retained)
gone : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
dropped : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
closed is (main is gone, retained is dropped)
(
  ask-window inspect-file, ask-window permitted, ask-window rows-state, peer-ticket paired, peer-ticket next,
  task origin, task budget, selection, linux elf64-programs program-file-order files,
  versions (files, (approved, live)), versions (files, (approved, closed))
)
"""
        expected = (*(Some(ticket) for _, ticket, _ in WINDOWS),
                    Some(SELECTION_KEY[:3]), 40, Some(SELECTION_KEY), [(101, 41), (102, 42)],
                    [(101, 41, len(PREFIX)), (102, 42, 120)], [])
        self.compare_text(setup, LINUX_LIBRARY + POLICY, [TABLE, SELECTION],
                          display(expected), check_file=True)


def main_window(window, readers, contents, inspection):
    # The main file is on a different mount. Supply its three VFS
    # observations directly. The second file must use the ext4 owner.
    label, ticket, data = window
    offset = ticket[3]
    return f"""
{label}-call is begin-read ({readers}, (256, ask-window {inspection}))
{label}-piece is Some (backing, {offset}, {contents})
{label}-done is confirm-read (({label}-call, {label}-piece), (Some (41, {offset}, {len(data)}), {label}-piece, end-of-read))
{label}-answer is answer-read {label}-done
{label}-state is inspect-window ({inspection}, ({label}-answer, no-error))
"""


class InterpreterComparison(ProgramSearchComparison):
    libraries = LINUX_LIBRARY + POLICY + VFS_LIBRARY
    sources = [TABLE, SELECTION, FILE, TREE]
    operations = ""
    # The caller searches only the two mounts. Keep both in the same
    # frozen view and avoid constructing unrelated local aliases.
    namespace = f"""
blank : List Int is Empty
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
tmp : List Int is {display(b"tmp")}
disk : List Int is {display(b"disk")}
base is rows append (1, 1, blank, true, false, 0, 493)
mounts is base append (7, 1, tmp, true, true, 0, 493) append (8, 1, disk, true, true, 0, 493)
tree is vfs namespace namespace-tree (mounts, 8)
home is vfs namespace cwd-root tree
rights : List Int is {display([1, 7, 8])}
no-links : List (Int, List Int, List Int) is Empty
ready is vfs namespace namespace-search-view ((home, Some no-links), (rights, blank))
"""

    def bind_target(self, data, *, name="data", chunks="file"):
        # Both supplied inodes have one initialized extent. Verify all
        # bytes before sharing any of the root record in the caller.
        root = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        self.assertEqual(len(root), len(data))
        parts, bindings = [], []
        at = 0
        for start, stop in ((0, 8), (60, 64), (124, 132), (255, 256)):
            if at < start:
                self.assertEqual(data[at:start], root[at:start])
                parts.append(f"(item select-index ({at} .. {start}))")
            parts.append(self.bind_bytes(f"{chunks}{start}", data[start:stop], bindings))
            at = stop
        self.assertEqual(at, len(data))
        bindings.append(f"{name} is " + " concat ".join(parts))
        return "\n".join(bindings) + "\n"


class Ext4InterpreterAcquire(InterpreterComparison):
    def main_read(self):
        view = (*BACKING[:6], len(PREFIX), *BACKING[7:])
        setup = (READERS + STORAGE_CALLS + self.bind("submitted", APPROVAL[1])
                 + self.bind("app", b"app") + self.bind("main-head", header())
                 + self.bind("record", RECORD) + f"""
pin is vfs immutable-file range-pin-member
source is Some (31, 7, submitted)
main-query is (8, app, true, 40)
backing is {display(view)}
main-stat is Some (main-query, 8, backing, (10, 11, 1024, 2), (0, 0, 0, 0, 0, 0))
main-member is pin (main-stat, Some (source, main-query, 8, backing, 101))
approved is Some ({display(CALLER)}, submitted, 101, {len(PREFIX)}, 493, 41)
owner is (confirmed is approved, query is main-query, view is backing, maximum is 4096, capacity is 256)
direct is single-file (vfs immutable-file range-open-main ((main-member, approved), owner))
end-of-read : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
raw-name is spelling append 0
main-prefix is (main-head concat record) concat raw-name
""")
        setup += INSPECTION + main_window(WINDOWS[0], "direct", "main-prefix", "inspect-file")
        setup += DECIDE + main_window(WINDOWS[1], "stop-read front-done", "record", "permitted")
        setup += main_window(WINDOWS[2], "stop-read rows-done", "raw-name", "rows-state")
        return setup + SEARCH

    def test_pair(self):
        # Header and a zero table row only. Neither fixture has load segments.
        head = WINDOWS[3][2]
        target = inode(13, mode=0o100555, size=120, sectors=2, mapping=leaf((0, 1, 30)))
        # Only the object kind differs between the two supplied headers.
        self.assertEqual(head, header()[:16] + bytes([3]) + header()[17:])
        setup = self.bind_target(target) + BLOCK_REPORTS + """
peer-head is ((main-head select-index (0 .. 16)) append 3) concat (main-head select-index (17 .. 64))
payload is peer-head concat (pad9 select-index (64 .. 1024))
selected is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
details is filesystems ext4 program-search-member ((selected, requested), (Some file-id, true))
member is pin (details, Some (task origin, q, 8, file-id, 102))
choice is vfs immutable-file range-member-choice member
chosen is vfs namespace namespace-select-search (pending, choice)
result is vfs namespace namespace-end-search (chosen, task)
""" + RESOLVE + """
permit is (confirmed is selection, query is q, view is file-id, maximum is 4096, capacity is 256)
attach is vfs immutable-file range-program-attach
readers is attach ((name-done, member, selection), (name-answer, permit))
acquired is keys readers
provider is vfs immutable-file range-program-provider
binding is provider (readers, 42)
reserve is filesystems ext4 program-search-storage
grant is (confirmed is Some (102, 42, file-id), stable is true, first is 18, stop is 22, capacity is 1024)
storage is reserve ((selected, requested), (binding, grant))
wrong is reserve ((selected, requested), (provider (readers, 41), grant))
paired is linux elf64-programs inspection-attach (name-state, (approved-peer, 42, acquired retained))
"""
        setup += read_window("head", "readers", "storage", "peer-ticket paired", 18)
        setup += "head-state is advance-peer (paired, (peer-answer head-next, no-error))\n"
        setup += read_window("last", "stop-read head-next", "head-idle", "peer-ticket head-state", 20)
        setup += """
live is keys last-next
head-peer is peer-answer head-next
last-peer is peer-answer last-next
complete is advance-peer (head-state, (last-peer, no-error))
files is linux elf64-programs inspection-pair (complete, (live retained, Some (102, 42, 1)))
versions is linux elf64-programs program-reader-versions
released is close-files last-next
closed is closed-keys released
"""
        self.compare_search(b"shell", [
            *[(f"{label}-answer ticket", display(Some(ticket))) for label, ticket, _ in WINDOWS[:3]],
            *[(f"{label}-answer bytes", display(Some(data))) for label, _, data in WINDOWS[:3]],
            *[(f"{label}-peer ticket", display(Some(ticket))) for label, ticket, _ in WINDOWS[3:]],
            *[(f"{label}-peer bytes", display(Some(data))) for label, _, data in WINDOWS[3:]],
            ("result origin", display(Some(SELECTION_KEY[:3]))),
            ("result selected", display(Some(SELECTION_KEY[3:6]))),
            ("result error", "None"),
            ("acquired retained", display(Some(SELECTION_KEY))),
            ("absent? wrong", "true"),
            ("head-request", display(Some((42, VIEW, 0, 64)))),
            ("head-allocation", plan(18, 3)),
            ("before-last head-returned", plan(19, 30)),
            ("head-peer selection", display(Some(SELECTION_KEY))),
            ("last-request", display(Some((42, VIEW, 64, 56)))),
            ("last-allocation", plan(20, 3)),
            ("before-last last-returned", plan(21, 30)),
            ("last-peer selection", display(Some(SELECTION_KEY))),
            ("absent? last-idle", "false"),
            ("live main", display(Some(APPROVAL))),
            ("live retained", display(Some(SELECTION_KEY))),
            ("linux elf64-programs program-file-order files", display([(101, 41), (102, 42)])),
            ("versions (files, (approved, live))", display([(101, 41, len(PREFIX)), (102, 42, 120)])),
            ("released", CLOSED),
            ("closed main", "None"),
            ("closed retained", "None"),
            ("versions (files, (approved, closed))", "Empty"),
        ], setup, start=self.main_read(), file_id=VIEW, resolve="", finish="")


if __name__ == "__main__":
    unittest.main()
