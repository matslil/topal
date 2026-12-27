"""TK-DEC-855/856. Keep a clipped positional read across storage waits."""

import unittest

from test_crc32c import CHECKSUMS, crc32c
from test_device_tree import Some, display
from test_ext4 import DATA, HEADER, REGION
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_integrity import sealed
from test_ext4_root_prepare import MEMBER, THREE, PreparedFixture, opening_request
from test_mounted_delivery import LIBRARIES
from test_root_delivery import SOURCES


# Offer the first available description after the inherited entries.
PROPOSAL = """
codes is vfs descriptor-arguments descriptor-results ()
profile is vfs descriptor-arguments descriptor-inheritance ()
vacant is vfs descriptors slots-empty (codes limit)
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((vacant, codes limit), (profile statuses, receipts))
original is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, codes limit)
proposal is vfs descriptors slots-open-path ((original, Some 32768), (true, false))
proposed is vfs descriptors slots-opening proposal
description is fn (id : Optional Int) -> Int
  id
    None then 0
    Some number then number
""" + opening_request("description proposed")

# Six tickets cover lookup, file allocation and the last data block.
# The remaining ticket belongs to the mount, never to the file.
OPEN_FILE = """
assigned is Some (facts, 11, 24, 1024)
mount is (7, assigned)
session is filesystems ext4 root-session ((done, assigned), 7)
issued is filesystems ext4 root-session-open ((session, assigned, 17, 23), authorization)
step is filesystems ext4 root-issue-return
mapped is step ((issued, mount), (waiting is false, delivered is Some (facts, 17, 25600, 1024, mask)))
found is step ((mapped, mount), (waiting is false, delivered is Some (facts, 18, 102400, 1024, page)))
selected is step ((found, mount), (waiting is false, delivered is Some (facts, 19, 45056, 8, allocated)))
lookup is step ((selected, mount), (waiting is false, delivered is Some (facts, 20, 49152, 256, object)))
tail is filesystems ext4 root-issue-session lookup
file is filesystems ext4 root-issue-file ((lookup, 7, assigned), file-grant)
errors is vfs descriptor-arguments link-read-errors ()
outcome is filesystems ext4 root-file-outcome ((file, mount), (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open proposed
opened is vfs immutable-file range-open-member (limits, filesystems ext4 root-file-backing (file, mount))
report is vfs descriptors slots-report (vfs immutable-file range-acquired opened)
installed is vfs descriptors slots-open-return ((original, proposal, report), (outcome, codes))
table is vfs descriptors slots-return-state installed
confirmed is vfs descriptors slots-open-reference (proposal, installed)
empty-files is vfs immutable-file empty-ranges ()
files is vfs immutable-file ranges-result (vfs immutable-file ranges-install (empty-files, (opened, confirmed)))
"""

POSITIONAL = """
capture is vfs range-read capture
start-read is vfs immutable-file ranges-start
choice is capture ((table, files), (origins, (4, 8192, 8, Some 4)))
call is start-read ((files, Some 1), choice)
delivery is vfs immutable-file ranges-await call
source is filesystems ext4-vfs delivery-source (delivery, mount)
start is filesystems ext4-vfs delivery-start ((file, source, delivery), mount)
reader is filesystems ext4 root-retain-read (filesystems ext4 root-file-read start)
read-request is filesystems ext4 root-collection-request
read-report is filesystems ext4 root-collection-return
reply is filesystems ext4 root-collection-reply
delayed is read-report ((reader, mount), waiting)
file-map is used concat (ones9 select-index (8 .. 1024))
located is read-report ((delayed, mount), (waiting is false, delivered is Some (facts, 21, 44032, 1024, file-map)))
block is contents concat (pad9 select-index (9 .. 1024))
data-report is (waiting is false, delivered is Some (facts, 22, 153600, 1024, block))
loaded is read-report ((located, mount), data-report)
offer is read-report ((loaded, mount), data-report)
collected is filesystems ext4-vfs collect-delivery ((source, delivery, offer), mount)
root-value : Function is { (issuing, held, collection) } collection
late is read-report ((root-value collected, mount), data-report)
lost is read-report ((root-value collected, (8, assigned)), data-report)
copy is startup mounted-read offer ((table, files, mount), collected)
completed is startup mounted-read finish ((table, files, copy, mount), collected)
value : Function is { (owners, result) } result
after : Function is { (owners, result) } owners
updated is after completed
sequential : Optional Int is None
next-choice is capture ((table, updated), (origins, (4, 8192, 5, sequential)))
following is start-read ((updated, Some 5), next-choice)
"""


class PositionalDelivery(PreparedFixture):
    def test_clipped(self):
        used = marked({150, *range(186, 193)}, first=129)
        # Only the first five bytes belong to the file. The next four
        # must never appear in the copy offer, even with a larger count.
        source = (HEADER + DATA + self.header("header", sealed(THREE))
                  + self.member_records(24, file_crc=crc32c(used, SEED), opening=PROPOSAL)
                  + OPEN_FILE + self.bind("used", used) + self.bind("contents", b"TopalTAIL")
                  + POSITIONAL + """
no-ranges : List (Int, Int) is Empty
short-index is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
""")
        cases = [
            ("checksums crc32c crc32c (0, zero)", "Some 0"),
            ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)", "InvalidBlock"),
            ("filesystems ext4-tree tree-request short-index", "None"),
            ("filesystems ext4 root-session-grant (tail, mount)", "Some (23, 24, 1024)"),
            ("vfs descriptors slots-return-value installed", "Some 4"),
            ("confirmed", "Some (5, 1)"),
            ("vfs immutable-file ranges-window call", display(Some((5, MEMBER, 4, 1)))),
            ("read-request (reader, mount)", display(Some((REGION, (21, 44032, 1024, 1024))))),
            ("read-request (delayed, mount)", display(Some((REGION, (21, 44032, 1024, 1024))))),
            ("reply (delayed, mount)", "(None, None, None)"),
            ("read-request (located, mount)", display(Some((REGION, (22, 153600, 1024, 1024))))),
            ("read-request (loaded, mount)", "None"),
            ("reply (offer, mount)", "(None, None, None)"),
            ("reply (late, mount)", display((Some((5, 4, 1)), Some((MEMBER, 4, b"l")), None))),
            ("reply (lost, mount)", "(None, None, None)"),
            ("copy", display(Some((8192, b"l")))),
            ("value completed", "Some 1"),
            ("vfs immutable-file ranges-window following", display(Some((5, MEMBER, 0, 5)))),
        ]
        calls, expected = zip(*cases, strict=True)
        body = source + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS + LIBRARIES, SOURCES, "(" + ", ".join(expected) + ")",
                          check_file=True, separate_libraries=True)


if __name__ == "__main__":
    unittest.main()
