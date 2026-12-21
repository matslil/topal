"""TK-EXT4-PROGRAM-ATTACH-001. Inspect two members of one synthetic volume."""

import unittest
from textwrap import indent

from published_directory import LINUX_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_interpreter import VIEW
from test_ext4_interpreter_acquire import (
    INSPECTION, PREFIX, RAW_NAME, RECORD, SELECTION_KEY, WINDOWS, InterpreterComparison,
)
from test_ext4_iteration import plan
from test_ext4_program_acquire import root_file
from test_ext4_program_ranges import BLOCK_REPORTS, read_window
from test_ext4_storage import STORAGE_CALLS
from test_program_ranges import CLOSED, READERS


DIRECTORY = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(13, b"app", 1)
                        + record(11, b"shell", 1, 976))
APP = (*VIEW[:4], 13, GENERATION, len(PREFIX), 0o755, 2)
PEER = (*VIEW[:4], 11, GENERATION, 120, 0o555, 2)
APPROVAL = (CALLER, b"/tmp/app", 101, len(PREFIX), 0o755, 41)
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


def file_windows(label, readers, storage, inspection, blocks, *, peer=False):
    # Keep the last three observations but only the latest owners.
    # The next request depends on inspection of the preceding reply.
    ask, answer = ("peer-ticket", "peer-answer") if peer else ("ask-window", "answer-read")
    delivery = read_window("part", "stop-read held", "available",
                           f"{ask} inspection", "number", physical=30 if peer else 27,
                           payload="payload" if peer else "app-block")
    blank_key = f", {label}-initial selection" if peer else ""
    reply_key = ", part-reply selection" if peer else ""
    fields = ", selected-key" if peer else ""
    selection = ", selection is selected-key" if peer else ""
    prefix = "" if peer else f"{label}-front is {label}-report ({label}-end oldest)"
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
{label}-initial is {answer} {readers}
{label}-blank is (ask-read {readers}, no-block, no-block, {label}-initial ticket, {label}-initial bytes{blank_key})
{label}-start is ({readers}, {storage}, {inspection}, {label}-blank, {label}-blank, {label}-blank)
{label}-reads is {label}-blocks fold {label}-start {{ (held, available, inspection, oldest, earlier, latest), {pattern} }} {{
{indent(delivery.strip(), "  ")}
{(PEER_PROGRESS if peer else MAIN_PROGRESS).rstrip()}
  observation is (part-request, part-allocation, before-last part-returned, part-reply ticket, part-reply bytes{reply_key})
  (part-next, part-idle, progress, earlier, latest, observation)
}}
{label}-result : Function is {{ (r, s, p, f, a, b) }} (files is r, stores is s, phase is p, oldest is f, earlier is a, latest is b)
{label}-report : Function is {{ (q, m, d, t, b{fields}) }} (query is q, allocation is m, transfer is d, ticket is t, bytes is b{selection})
{label}-end is {label}-result {label}-reads
{prefix}
{label}-one is {label}-report ({label}-end earlier)
{label}-two is {label}-report ({label}-end latest)
{label}-next is {label}-end files
{label}-idle is {label}-end stores
{label}-state is {label}-end phase
{label}-answer is answer-read {label}-next
"""


def observations(label, windows, first, view, physical):
    labels = ("one", "two") if label == "last" else ("front", "one", "two")
    for index, (suffix, (_, ticket, data)) in enumerate(zip(labels, windows, strict=True)):
        block = first + 2 * index
        state = f"{label}-{suffix}"
        yield f"{state} query", display(Some((ticket[2], view, ticket[3], len(data))))
        yield f"{state} allocation", plan(block, 3)
        yield f"{state} transfer", plan(block + 1, physical)
        yield f"{state} ticket", display(Some(ticket))
        yield f"{state} bytes", display(Some(data))
        if label == "last":
            yield f"{state} selection", display(Some(SELECTION_KEY))


class Ext4ProgramFiles(InterpreterComparison):
    libraries = LINUX_LIBRARY + POLICY + LIBRARIES
    sources = [TABLE, SELECTION, LOOKUP, FILE, TREE]
    operations = STORAGE_CALLS + READERS + BLOCK_REPORTS

    def records(self):
        # Neither file contains a loadable segment. Only the object
        # type differs between the two 64-byte headers.
        self.assertEqual(header(3), header()[:16] + bytes([3]) + header()[17:])
        main = inode(13, mode=0o100755, size=len(PREFIX), sectors=2, mapping=leaf((0, 1, 27)))
        peer = inode(11, mode=0o100555, size=120, sectors=2, mapping=leaf((0, 1, 30)))
        return (self.bind_target(main) + self.bind_target(peer, name="second", chunks="peer")
                + self.bind("main-head", header()) + self.bind("record", RECORD)
                + self.bind("raw-name", RAW_NAME) + self.bind("shell", b"shell") + f"""
main-prefix is (main-head concat record) concat raw-name
app-block is main-prefix concat (pad9 select-index ({len(PREFIX)} .. 1024))
peer-head is ((main-head select-index (0 .. 16)) append 3) concat (main-head select-index (17 .. 64))
payload is peer-head concat (pad9 select-index (64 .. 1024))
other-view is {display(PEER)}
""")

    def test_files(self):
        # Main lookup 15..17, reads 18..23. The interpreter lookup may
        # start only after the actual name reply advances inspection.
        setup = (self.records() + search_replies("selected", "initial", 15, 11264, "data")
                 + root_file(stop=24) + INSPECTION)
        cases = [
            ("approved", display(Some(APPROVAL))),
            ("binding", display(Some((Some((31, 7, b"/tmp/app")), (7, b"app", True, 40), 101, 41, APP)))),
        ]
        setup += """
no-block : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
""" + file_windows("name", "readers", "storage", "inspect-file", [18, 20, 22])
        cases.extend(observations("name", WINDOWS[:3], 18, APP, 27))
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
        cases.extend(observations("last", WINDOWS[3:], 27, PEER, 30))
        setup += """
live is keys last-next
files is linux elf64-programs inspection-pair (last-state, (live retained, Some (102, 42, 1)))
versions is linux elf64-programs program-reader-versions
released is close-files last-next
closed is closed-keys released
"""
        self.compare_search(b"app", [
            *cases,
            ("absent? last-idle", "false"),
            ("linux elf64-programs program-file-order files", display([(101, 41), (102, 42)])),
            ("versions (files, (approved, live))", display([(101, 41, len(PREFIX)), (102, 42, 120)])),
            ("released", CLOSED),
            ("versions (files, (approved, closed))", "Empty"),
        ], setup, block=DIRECTORY, file_id=APP, walk=START_MAIN, resolve="", finish="")


if __name__ == "__main__":
    unittest.main()
