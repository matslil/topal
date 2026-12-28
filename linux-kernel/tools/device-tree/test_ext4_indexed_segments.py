"""Indexed private reads driven by a read-only ELF placement on synthetic data."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY
from test_elf_loads import LOADS
from test_elf_placement import pages, source_rows
from test_exec_lookup import CALLER
from test_ext4_indexed_program import IndexedProgramComparison
from test_ext4_interpreter import DATA, VIEW
from test_ext4_iteration import plan
from test_ext4_program_files import volume_window
from test_ext4_program_ranges import NO_REPORTS
from test_ext4_storage import TRANSFER_CALLS
from test_program_ranges import READERS


INFO = (101, 41, 120, 3, 0, 64, 1)
ROW = (0, 4, 0, 0, 120, 120, 4096)

# Supply one already decoded row and an approval. The VFS takes a
# private reference on the same lookup result that supplies storage.
OPEN = READERS + NO_REPORTS + TRANSFER_CALLS + f"""
window-report is filesystems ext4 program-window-report
inspect-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
fields is filesystems ext4 path-stat-fields inspect-stat
pin is vfs immutable-file range-pin-member (fields, Some (Some (31, 7, submitted), q, 8, file-id, 101))
approved is Some ({display(CALLER)}, submitted, 101, 120, 365, 41)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
main is vfs immutable-file range-open-main ((pin, approved), owner)
readers is single-file main
views is vfs immutable-file range-program-views
no-files : List (Int, Int, Int) is Empty
one-file is no-files append (101, 41, 120)
single is (views readers, one-file)
"""

# TK-EXT4-PROGRAM-ALLOCATION-001. A split read revisits the same
# initialized block. The policy supplies both the spans and the reads.
SCHEDULE = f"""
evidence is (views readers, one-file)
available is idle-versions (ready, evidence)
unused : List (Int, Int) is Empty
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
no-offer : Optional (Int, Int, Int) is None
sources is (unused append primary-id, {source_rows(INFO, [ROW])}, no-input)
offers is (Some (101, 41, 4096), no-offer, 4096, 4096, 8192, unused)
layout is policy elf-loads place-program (sources, offers)
schedule is policy elf-loads segment-start (layout, (available, 7, 9, 64))
spans is policy elf-loads segment-file-spans (schedule, available)
allocate is filesystems ext4 program-idle-allocate-spans
interval is filesystems ext4 program-allocation-interval
proposal is allocate ((ready, evidence), (spans, 22, 28))
granted is filesystems ext4 program-allocation-confirm (proposal, (evidence, Some (22, 26, 28)))
ask is policy elf-loads segment-next
advance is policy elf-loads segment-confirm
"""


def segment(label, prior, readers, storage, offset, stop, block):
    # Confirm the delivered bytes against a separate observation of the
    # expected range. Recheck both the held view and storage after retirement.
    delivery = volume_window(label, readers, storage, f"{label}-part read", block,
                             physical=30, payload="payload")
    return f"""
{label}-live is idle-versions ({storage}, (views {readers}, one-file))
{label}-part is ask ({prior}, {label}-live)
{delivery}
{label}-retired is stop-read {label}-next
{label}-versions is idle-versions ({label}-idle, (views {label}-retired, one-file))
{label}-expected is Some (numbered select-index ({offset} .. {stop}))
{label}-receipt is (part is {label}-part part, ticket is {label}-answer ticket, bytes is {label}-answer bytes, observed is {label}-expected)
{label}-plan is advance (({prior}, {label}-versions), {label}-receipt)
"""


class IndexedSegments(IndexedProgramComparison):
    libraries = POLICY + VFS_LIBRARY
    sources = (LOADS, FILE)

    def test_split(self):
        observation = self.bind("submitted", b"/disk/shell") + OPEN
        setup = (self.numbered_block() + SCHEDULE
                 + segment("front", "schedule", "readers", "granted", 0, 64, 22)
                 + segment("last", "front-plan", "front-retired", "front-idle", 64, 120, 24))
        placed = pages(INFO, 4096, None, (4160, True),
                       [(0, 4, 0, 120, 4096, 4216, 4216, 4096, 8192, 4096)])
        self.compare_indexed([
            ("views readers", display([(101, 41, VIEW)])),
            ("ask-index started", plan(18, 3)),
            ("need ((ready, evidence), job)", display(Some((101, 41, 20, 22, 2)))),
            ("spans main", display(Some((101, 41, 120, 4096, 64, [(0, 120)])))),
            ("interval (allocate ((ready, evidence), (spans, 19, 23)))", "None"),
            ("interval (allocate ((ready, evidence), (spans, 22, 25)))", "None"),
            ("interval proposal", display(Some((22, 26, 28)))),
            ("front-request", display(Some((41, VIEW, 0, 64)))),
            ("front-report initial", plan(22, 3)),
            ("front-report prior", plan(23, 30)),
            ("front-answer ticket", display(Some((7, 101, 41, 0, 64)))),
            ("front-answer bytes", display(Some(DATA[:64]))),
            ("idle-versions (front-idle, (views front-next, one-file))", "Empty"),
            ("last-request", display(Some((41, VIEW, 64, 56)))),
            ("last-report initial", plan(24, 3)),
            ("last-report prior", plan(25, 30)),
            ("last-answer ticket", display(Some((8, 101, 41, 64, 56)))),
            ("last-answer bytes", display(Some(DATA[64:]))),
            ("need ((last-idle, (views last-retired, one-file)), job)",
             display(Some((101, 41, 26, 26, 2)))),
            ("policy elf-loads segment-result (last-plan, last-versions)", "DirectPages " + placed),
            ("close-files last-retired", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], setup, observation=observation)


if __name__ == "__main__":
    unittest.main()
