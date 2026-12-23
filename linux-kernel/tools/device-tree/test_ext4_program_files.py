"""TK-EXT4-PROGRAM-ATTACH-001. Inspect two members of one synthetic volume."""

import unittest
from textwrap import indent

from published_directory import LINUX_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE, row
from test_elf_loads import load_data
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_ext4 import REGION
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_interpreter import VIEW
from test_ext4_interpreter_acquire import (
    INSPECTION, PREFIX, RAW_NAME, SELECTION_KEY, WINDOWS, InterpreterComparison,
)
from test_ext4_program_acquire import root_file
from test_ext4_program_ranges import NO_REPORTS, confirm_window, window_inputs
from test_ext4_storage import IDLE_CALLS, TRANSFER_CALLS
from test_program_ranges import CLOSED, READERS


DIRECTORY = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(13, b"app", 1)
                        + record(11, b"shell", 1, 976))
PEER = (*VIEW[:4], 11, GENERATION, 120, 0o555, 2)
START_MAIN = """
requested is vfs namespace namespace-search-request pending
open-search is filesystems ext4 program-search-begin
accept is filesystems ext4 program-search-return
initial is open-search ((entry, requested), (Some (q, root-id), budget))
"""


def search_replies(name, initial, ticket, offset, inode_data):
    # One component traversal per lookup. Feed each report to the
    # previous search state, retaining the original block order.
    return f"""
{name}-pages is no-reports append (facts, {ticket}, 3072, 1024, bitmap) append (facts, {ticket + 1}, 25600, 1024, first)
{name}-lookup is {name}-pages append (facts, {ticket + 2}, {offset}, 256, {inode_data})
{name} is {name}-lookup fold {initial} {{ state, reply }} accept (state, (waiting is false, delivered is Some reply))
"""


MAIN_PROGRESS = """
  part-reply is part-answer
  inspected is inspect-window (inspection, (part-reply, no-error))
  progress is decisions fold inspected { phase, code } linux elf64-programs inspection-decide (phase, (linux elf64-programs inspection-policy phase, Some code, Some (101, 41, 1)))
"""
PEER_PROGRESS = """
  part-reply is peer-answer part-next
  progress is advance-peer (inspection, (part-reply, no-error))
"""


def volume_window(label, readers, stores, ticket, block, *, physical, payload, image_limit=None):
    # TK-DEC-618 through TK-DEC-620. Retain the active transfer until
    # the matching VFS answer returns the files for the next window.
    request, reports = window_inputs(label, readers, ticket, block, physical, payload,
                                     image_limit=image_limit)
    return request + f"""
{reports}
{label}-returned is read-idle ({stores}, (answer-read {label}-read, {label}-request, {label}-reports))
{label}-report is window-report {label}-returned
{label}-offer is active-transfer {label}-returned
{label}-piece is {label}-report piece""" + confirm_window(label, transfer=True)


def file_windows(label, readers, storage, inspection, blocks, *, peer=False):
    # Keep one ordered list of observations and only the latest owners.
    # The next request depends on inspection of the preceding reply.
    ask = "peer-ticket" if peer else "ask-window"
    delivery = volume_window("part", "stop-read held", "available",
                             f"{ask} inspection", "number", physical=30 if peer else 27,
                             payload="payload" if peer else "app-block")
    reply_key = "part-reply selection" if peer else "no-peer"
    # One successful format decision follows the prefix. The table
    # and name replies advance inspection without another decision.
    if peer:
        steps = f"{label}-blocks : List Int is {display(blocks)}"
    else:
        front, table, name = blocks
        steps = f"""
no-codes : List Int is Empty
allow-format is no-codes append 0
no-windows : List (Int, List Int) is Empty
{label}-blocks is no-windows append ({front}, allow-format) append ({table}, no-codes) append ({name}, no-codes)
"""
    pattern = "number" if peer else "(number, decisions)"
    return f"""
{steps}
{label}-start is ({readers}, as-idle {storage}, {inspection}, no-windows-seen)
{label}-reads is {label}-blocks fold {label}-start {{ (held, available, inspection, seen), {pattern} }} {{
{indent(delivery.strip(), "  ")}
{(PEER_PROGRESS if peer else MAIN_PROGRESS).rstrip()}
  observation is (part-request, part-report initial, part-report prior, part-reply ticket, part-reply bytes, {reply_key})
  (part-next, part-idle, progress, seen append observation)
}}
{label}-end is window-result {label}-reads
{label}-next is {label}-end files
{label}-idle is restore-files ({label}-end stores)
{label}-state is {label}-end phase
{label}-answer is answer-read {label}-next
"""


def observations(windows, first, view, physical, *, selection=None):
    for index, (_, ticket, data) in enumerate(windows):
        block = first + 2 * index
        yield (
            Some((ticket[2], view, ticket[3], len(data))),
            Some((REGION, (block, 3072, 1024, 1024))),
            Some((REGION, (block + 1, 1024 * physical, 1024, 1024))),
            Some(ticket), Some(data), selection,
        )


def load_windows():
    table = row(3, 176, len(RAW_NAME)) + load_data(0, 0, 187, 300, 4096)
    return (
        ("front", (6, 101, 41, 0, 256), header(3, count=2) + table + RAW_NAME),
        ("rows", (2, 101, 41, 64, 112), table),
        ("name", (3, 101, 41, 176, 11), RAW_NAME),
        ("head", (4, 102, 42, 0, 64), header(3)),
        ("last", (5, 102, 42, 64, 56), load_data(0, 8192, 120, 120, 4096)),
    )


class ProgramVolumeComparison(InterpreterComparison):
    operations = READERS + NO_REPORTS + IDLE_CALLS + TRANSFER_CALLS + """
absent? is filesystems ext4 program-storage-absent?
window-report is filesystems ext4 program-window-report
"""

    def records(self, windows):
        prefix, table, name, peer_head, peer_table = (data for _, _, data in windows)
        main_head = prefix[:64]
        self.assertEqual(prefix, main_head + table + name)
        self.assertEqual(len(peer_head + peer_table), PEER[6])
        main = inode(13, mode=0o100755, size=len(prefix), sectors=2, mapping=leaf((0, 1, 27)))
        peer = inode(11, mode=0o100555, size=120, sectors=2, mapping=leaf((0, 1, 30)))
        # Share the fixed header bytes. The two cases differ in the
        # object kind or the number of main program headers.
        differences = [i for i, (a, b) in enumerate(zip(main_head, peer_head, strict=True)) if a != b]
        self.assertIn(differences, ([16], [56]))
        index, = differences
        if any(peer_table):
            payload = (self.bind("peer-table", peer_table)
                       + "payload is (peer-head concat peer-table) concat (pad9 select-index (120 .. 1024))")
        else:
            payload = "payload is peer-head concat (pad9 select-index (64 .. 1024))"
        return (self.bind_target(main) + self.bind_target(peer, name="second", chunks="peer")
                + self.bind("main-head", main_head) + self.bind("record", table)
                + self.bind("raw-name", name) + self.bind("shell", b"shell") + f"""
main-prefix is (main-head concat record) concat raw-name
app-block is main-prefix concat (pad9 select-index ({len(prefix)} .. 1024))
peer-head is ((main-head select-index (0 .. {index})) append {peer_head[index]}) concat (main-head select-index ({index + 1} .. 64))
{payload}
other-view is {display(PEER)}
""")


BACKED_INPUTS = """
idle is stop-read last-next
observe-files is vfs immutable-file range-program-observation
idle-files is observe-files idle
live is idle-files keys
fresh is startup lookup program-current (opening, (live main, caller))
files is linux elf64-programs inspection-pair (last-state, (live retained, Some (102, 42, 1)))
versions is linux elf64-programs program-reader-versions
current-files is versions (files, (fresh, live))
pins is idle-files views
confirmed is filesystems ext4 program-storage-versions (last-idle, (pins, current-files))
inputs is linux elf64-programs program-backed-inputs (files, (fresh, live, confirmed))
"""


class InspectedVolumeComparison(ProgramVolumeComparison):
    libraries = LINUX_LIBRARY + POLICY + LIBRARIES
    sources = [TABLE, SELECTION, LOOKUP, FILE, TREE]

    def compare_files(self, windows, finish, checks):
        # Main lookup 15..17, reads 18..23. The interpreter lookup may
        # start only after the actual name reply advances inspection.
        size = len(windows[0][2])
        app = (*VIEW[:4], 13, GENERATION, size, 0o755, 2)
        approval = (CALLER, b"/tmp/app", 101, size, 0o755, 41)
        setup = (self.records(windows) + search_replies("selected", "initial", 15, 11264, "data")
                 + root_file(stop=24) + INSPECTION)
        cases = [
            ("approved", display(Some(approval))),
            ("binding", display(Some((Some((31, 7, b"/tmp/app")), (7, b"app", True, 40), 101, 41, app)))),
        ]
        setup += """
no-peer : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
no-windows-seen : List (Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional (Int, Int, Int, Int, Int), Optional List Int, Optional (Int, Int, List Int, Int, Int, Int, Int)) is Empty
window-result : Function is { (r, s, p, history) } (files is r, stores is s, phase is p, replies is history)
""" + file_windows("name", "readers", "storage", "inspect-file", [18, 20, 22])
        cases.append(("name-end replies", display(list(observations(windows[:3], 18, app, 27)))))
        setup += """
step is linux elf64-programs inspection-main name-state
peer-task is linux elf64-programs interpreter-search step
peer-walk is vfs namespace namespace-begin-search (ready, (peer-task origin, peer-task budget))
peer-request is vfs namespace namespace-search-request peer-walk
other-query is (7, shell, true, 40)
other-start is open-search ((entry, peer-request), (Some (other-query, root-id), (24, 27, 1024)))
""" + search_replies("other", "other-start", 24, 10752, "second") + """
other-details is filesystems ext4 program-search-member ((other, peer-request), (Some other-view, true))
peer is pin (other-details, Some (peer-task origin, other-query, 8, other-view, 102))
other-choice is vfs immutable-file range-member-choice peer
other-selected is vfs namespace namespace-select-search (peer-walk, other-choice)
other-result is vfs namespace namespace-end-search (other-selected, peer-task)
found is linux elf64-programs interpreter-resolve (step, other-result)
check-peer is linux elf64-programs interpreter-check found
approved-peer is linux elf64-programs interpreter-authorize (found, (check-peer, Some 0))
selection is linux elf64-programs interpreter-retention-key (approved-peer, 42)
permit is (confirmed is selection, query is other-query, view is other-view, maximum is 4096, capacity is 256)
both is vfs immutable-file range-program-attach ((name-next, peer, selection), (name-answer, permit))
acquired is keys both
other-binding is provider (both, 42)
other-grant is (confirmed is Some (102, 42, other-view), stable is true, first is 27, stop is 31, capacity is 1024)
stores is filesystems ext4 program-search-attach ((name-idle, acquired retained), (other, peer-request, other-binding, other-grant))
paired is linux elf64-programs inspection-attach (name-state, (approved-peer, 42, acquired retained))
peer-ticket is linux elf64-programs inspection-peer-request
advance-peer is linux elf64-programs inspection-peer-return
"""
        cases.extend([
            ("peer-request", display(Some((Some(SELECTION_KEY[:3]), 40, (7, b"shell", True, 40))))),
            ("acquired retained", display(Some(SELECTION_KEY))),
            ("absent? stores", "false"),
        ])
        setup += file_windows("last", "both", "stores", "paired", [27, 29], peer=True)
        replies = observations(windows[3:], 27, PEER, 30, selection=Some(SELECTION_KEY))
        cases.append(("last-end replies", display(list(replies))))
        self.compare_search(b"app", [
            *cases,
            ("absent? last-idle", "false"),
            *checks,
            ("released", CLOSED),
            ("versions (files, (approved, closed))", "Empty"),
        ], setup + finish, block=DIRECTORY, file_id=app, walk=START_MAIN, resolve="", finish="")


class Ext4ProgramFiles(InspectedVolumeComparison):
    def test_files(self):
        self.compare_files(WINDOWS, """
live is keys last-next
files is linux elf64-programs inspection-pair (last-state, (live retained, Some (102, 42, 1)))
versions is linux elf64-programs program-reader-versions
released is close-files last-next
closed is closed-keys released
""", [
            ("linux elf64-programs program-file-order files", display([(101, 41), (102, 42)])),
            ("versions (files, (approved, live))", display([(101, 41, len(PREFIX)), (102, 42, 120)])),
        ])

    def test_load_inputs(self):
        # TK-X64-ELF-BACKED-INPUTS-001. Both rows describe read-only
        # data. Compare the inputs to placement without mapping them.
        windows = load_windows()
        app = (*VIEW[:4], 13, GENERATION, 187, 0o755, 2)
        confirmed = display([(101, 41, 187), (102, 42, 120)])
        finish = BACKED_INPUTS + "released is close-files idle\nclosed is closed-keys released\n"
        self.compare_files(windows, finish, [
            ("pins", display([(101, 41, app), (102, 42, PEER)])),
            ("confirmed", confirmed),
            ("inputs order", display([(101, 41), (102, 42)])),
            ("inputs versions", confirmed),
            ("inputs main", display(Some((101, 41, 187, 3, 0, 64, 2, [(1, 4, 0, 0, 187, 300, 4096)])))),
            ("inputs interpreter", display(Some((102, 42, 120, 3, 0, 64, 1, [(0, 4, 0, 8192, 120, 120, 4096)])))),
        ])


if __name__ == "__main__":
    unittest.main()
