"""Fetch the header and table of a read-only ELF file through an indexed inode."""

import unittest
from textwrap import indent

from published_directory import LINUX_LIBRARY
from test_device_tree import Some, display
from test_elf_files import header
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE
from test_elf_loads import load_data
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_ext4 import REGION
from test_ext4_indexed_file import external
from test_ext4_inode import inode
from test_ext4_interpreter import VIEW
from test_ext4_interpreter_acquire import INSPECTION
from test_ext4_iteration import plan
from test_ext4_program_acquire import NAME, SELECTED, root_file
from test_ext4_program_files import ProgramVolumeComparison, volume_window
from test_ext4_tree import TREE as EXTENT_TREE, index


# The same mounted search produces both the VFS reference and the
# storage grant. Check the caller and idle observations at both ends
# of the map walk, before either program-table window can be issued.
MAP = """
empty-ranges : List (Int, Int) is Empty
invalid-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, empty-ranges))
observe-files is vfs immutable-file range-program-observation
authorize-file is startup lookup program-current
map-versions is linux elf64-programs inspection-main-versions
map-request is filesystems ext4 program-index-request
map-return is filesystems ext4 program-index-return
map-finish is filesystems ext4 program-index-finish
map-files is observe-files readers
map-keys is map-files keys
map-approval is authorize-file (opening, (map-keys main, caller))
map-order is map-versions (inspect-file, (map-approval, map-keys))
map-start is filesystems ext4 program-idle-index ((as-idle storage, (map-files views, map-order)), (101, 41))
map-checked is map-return (map-start, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
map-done is map-return (map-checked, (waiting is false, delivered is Some (facts, 19, 27648, 1024, index-page)))
fresh is observe-files readers
fresh-keys is fresh keys
fresh-approval is authorize-file (opening, (fresh-keys main, caller))
fresh-order is map-versions (inspect-file, (fresh-approval, fresh-keys))
mapped-files is map-finish (map-done, (fresh views, fresh-order))
other-caller is Some (31, 7, 42, 48, 8, 32768)
lost is authorize-file (opening, (fresh-keys main, other-caller))
lost-order is map-versions (inspect-file, (lost, fresh-keys))
lost-files is map-finish (map-done, (fresh views, lost-order))
inspect-read is linux elf64-programs inspection-main-read
reserve-read is filesystems ext4 program-idle-allocate-read
reservation is filesystems ext4 program-read-reservation
confirmed-read is filesystems ext4 program-read-accept
"""


def metadata_windows():
    # Keep one transfer body for both reads. The policy decision follows
    # only the prefix. The second request comes from that decision.
    delivery = volume_window("part", "held", "granted", "live ticket",
                             "block", physical=30, payload="payload")
    return f"""
no-decisions : List Int is Empty
no-reads : List (Int, Int, List Int) is Empty
reads is no-reads append (20, 22, no-decisions append 0) append (22, 24, no-decisions)
no-observations : List (Optional (Int, Int, Int, Int, Int), Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional (Int, Int, Int, Int, Int), Optional List Int, Optional (Int, Int, List Int)) is Empty
read-start is (readers, mapped-files, inspect-file, no-observations)
metadata-result is reads fold read-start {{ (held, idle, inspection, seen), (block, end, decisions) }} {{
  files is observe-files held
  initial-keys is files keys
  checked is authorize-file (opening, (initial-keys main, caller))
  wanted is inspect-read (inspection, (checked, initial-keys))
  proposal is reserve-read ((idle, files views), (wanted, 22, 26))
  bounds is reservation (proposal, (files views, wanted))
  now is observe-files held
  now-keys is now keys
  auth is authorize-file (opening, (now-keys main, caller))
  live is inspect-read (inspection, (auth, now-keys))
  granted is confirmed-read (proposal, (now views, live, Some (7, 3, 22, end, 26)))
{indent(delivery.strip(), "  ")}
  retired is stop-read part-next
  reply is inspect-window (inspection, (part-answer, no-error))
  review is linux elf64-programs inspection-policy reply
  progress is decisions fold reply {{ state, code }} linux elf64-programs inspection-decide (state, (review, Some code, Some (101, 41, 1)))
  observed-read is (bounds, part-request, part-report initial, part-report prior, part-answer ticket, part-answer bytes, review)
  (retired, part-idle, progress, seen append observed-read)
}}
read-result : Function is {{ (r, s, p, a) }} (files is r, store is s, state is p, receipts is a)
outcome is read-result metadata-result
rows-retired is outcome files
rows-idle is outcome store
rows-state is outcome state
"""


FINISH = """
accepted-files is linux elf64-programs inspection-direct rows-state
final-files is observe-files rows-retired
final-keys is final-files keys
final-approval is authorize-file (opening, (final-keys main, caller))
final-order is linux elf64-programs program-reader-versions (accepted-files, (final-approval, final-keys))
confirmed-order is idle-versions (rows-idle, (final-files views, final-order))
inputs is linux elf64-programs program-backed-inputs (accepted-files, (final-approval, final-keys, confirmed-order))
"""


class IndexedInspection(ProgramVolumeComparison):
    libraries = LINUX_LIBRARY + POLICY + LIBRARIES
    sources = [EXTENT_TREE, TABLE, SELECTION, LOOKUP, FILE, TREE]

    def test_direct(self):
        # No executable row. The load input must come from the returned
        # table bytes, including their original file and memory sizes.
        record = load_data(0, 4096, 120, 180, 4096)
        metadata = header() + record
        self.assertEqual(len(metadata), VIEW[6])
        item = inode(13, mode=0o100555, size=len(metadata), sectors=4, mapping=index((0, 27)))
        setup = (self.bind("data", item) + self.bind("index-page", external([(0, 1, 30)]))
                 + self.bind("payload", metadata + b"TAIL" + bytes(900))
                 + SELECTED + root_file(stop=22) + INSPECTION + MAP
                 + metadata_windows() + FINISH)
        receipts = [
            (Some((7, 3, 22, 22, 26)), Some((41, VIEW, 0, 120)),
             Some((REGION, (20, 3072, 1024, 1024))), Some((REGION, (21, 30720, 1024, 1024))),
             Some((6, 101, 41, 0, 256)), Some(metadata), Some((101, 41, metadata))),
            (Some((7, 3, 22, 24, 26)), Some((41, VIEW, 64, 56)),
             Some((REGION, (22, 3072, 1024, 1024))), Some((REGION, (23, 30720, 1024, 1024))),
             Some((2, 101, 41, 64, 56)), Some(record), None),
        ]
        expected = (101, 41, 120, 2, 0, 64, 1, [(0, 4, 0, 4096, 120, 180, 4096)])
        self.compare_search(b"shell", [
            ("filesystems ext4-tree tree-request invalid-tree", "None"),
            ("permission", display(Some((CALLER, NAME, 101, 120, 0o555)))),
            ("map-order", display([(101, 41, 120)])),
            ("map-request map-start", plan(18, 3)),
            ("map-request map-checked", plan(19, 27)),
            ("absent? (restore-files lost-files)", "true"),
            ("outcome receipts", display(receipts)),
            ("inputs order", display([(101, 41)])),
            ("inputs main", display(Some(expected))),
            ("inputs interpreter", "None"),
            ("inputs versions", display([(101, 41, 120)])),
            ("close-files rows-retired", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], setup, file_id=VIEW, resolve="", finish="")


if __name__ == "__main__":
    unittest.main()
