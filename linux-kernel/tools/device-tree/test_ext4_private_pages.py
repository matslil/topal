"""Use numbered bytes from synthetic ext4 to check two private page lists."""

import struct
import unittest
from textwrap import indent

from published_directory import VFS_LIBRARY
from test_block_read import DRIVERS
from test_block_tickets import TICKETS
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY
from test_elf_loads import LOADS
from test_elf_placement import source_rows
from test_exec_lookup import CALLER
from test_ext4 import REGION
from test_ext4_interpreter import DATA, VIEW
from test_ext4_program_files import volume_window
from test_ext4_program_ranges import IMAGE_CALLS, NO_REPORTS
from test_ext4_queue_reservation import QUEUE
from test_ext4_storage import IDLE_CALLS, TRANSFER_CALLS
from test_ext4_storage_pair import RootFileComparison


VERSION = (101, 41, 120)
ROW = (0, 5, 0, 0, 120, 132, 128)
PROPOSAL = Some((CALLER, *VERSION, (31, 8, 128, 268, 320, 1, 268, 0)))


def admission():
    # Supply the format and approval decisions. The lookup and storage
    # use one real Topal component search on the synthetic root.
    return IMAGE_CALLS + IDLE_CALLS + TRANSFER_CALLS + NO_REPORTS + QUEUE + f"""
begin-image is policy elf-loads private-image-begin
next-image is policy elf-loads private-image-next
image-spans is policy elf-loads private-image-file-spans
read-image is policy elf-loads private-image-read
begin-write is policy elf-loads image-write-begin
finish-write is policy elf-loads image-write-finish
transfer is policy elf-loads image-write-transfer
inventory is policy elf-loads private-slot-pages
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
views is vfs immutable-file range-program-views
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
member is pin (details, Some (Some (31, 7, submitted), q, 8, file-id, 101))
approved is Some ({display(CALLER)}, submitted, 101, 120, 365, 41)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
readers is single-file (acquire ((member, approved), owner))
provider is filesystems ext4 component-program-file (complete, (Some (q, 41, file-id), true))
spent is as-idle (filesystems ext4 program-storage (provider, (101, 18, 18, 1024)))
window-report is filesystems ext4 program-window-report
no-files : List (Int, Int, Int) is Empty
versions is no-files append {display(VERSION)}
evidence is (views readers, versions)
verified is idle-versions (spent, evidence)
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
unused : List (Int, Int) is Empty
no-offer : Optional (Int, Int, Int) is None
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
position is {source_rows((*VERSION, 3, 12, 64, 1), [ROW])}
layout is (order is unused append (101, 41), main is position, interpreter is no-input, versions is verified)
domain is (main is Some (101, 41, 256), interpreter is no-offer, page is 128, minimum is 128, ceiling is 768, occupied is unused, low is 512, high is 640)
reserved is policy elf-loads reserve-program (layout, domain)
live is (running is Some {display(CALLER)}, successor is Some (31, 8), files is verified)
copy is (selection is Some ({display(CALLER)}, 101, 41, 120), arguments is zero, environment is zero, filename is submitted append 0)
builder is begin-image ((reserved, copy), (live, 7, 15, 64, 2))
spans is image-spans (builder, live)
interval is filesystems ext4 program-allocation-interval
proposal is allocate ((spent, evidence), (spans, 21, 30))
short-grant is allocate ((spent, evidence), (spans, 21, 24))
request-tickets is ask-queue (proposal, evidence)
assignment is reserve-queue ((7, 3, 21, 30), request-tickets)
grants is accept-queue (proposal, ((views readers, versions), assignment receipt))
short-confirmed is accept-queue (short-grant, (evidence, assignment receipt))
stale is reserve-queue (assignment remaining, request-tickets)
unavailable is accept-queue (proposal, (evidence, stale receipt))
denied is next-image (builder, live with (files is idle-versions (unavailable, evidence)))
new-media is reserve-queue ((7, 4, 21, 30), Some (7, 4, 21, 25, 30))
crossed is accept-queue (proposal, (evidence, new-media receipt))
wrong-media is next-image (builder, live with (files is idle-versions (crossed, evidence)))
"""


def slot_headers(case):
    # Independent little-endian records. The zero tail on the first
    # page changes ticket 8 to 9 without changing any payload byte.
    result = []
    for ticket in (7, 8, 9, 10):
        slot, page, base = (0, 7, 256) if ticket < 10 else (1, 10, 384)
        header = struct.pack("<8Q", 31, 8, 7, slot, page, base, ticket, 256)
        result.append(case.bind(f"header{ticket}", header))
    return "".join(result)


def stored_pieces():
    # TK-DEC-629. Both reads revisit block 30. Only the page builder
    # selects the VFS tickets and only the retained map selects blocks.
    delivery = volume_window("body", "held", "storage", "wanted", "number",
                             physical=30, payload="payload", image_limit=64)
    return f"""
key is (31, 8, 7, 256)
blank is pad6
half-page is (expected select-index (0 .. 64)) concat pad5
filled is expected concat pad2
record7 is header7 concat half-page
record8 is header8 concat filled
no-reads : List (Int, List Int, List Int) is Empty
front is no-reads append (21, blank, record7)
steps is front append (23, record7, record8)
no-results : List (Optional (Int, Int, Int, Int, Int), Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional List Int) is Empty
collected is steps fold (readers, grants, builder, no-results) {{ (held, storage, state, results), (number, before, record) }} {{
  available is idle-versions (storage, (views held, versions))
  wanted is read-image (state, live with (files is available))
{indent(delivery.strip(), "  ")}
  retired is stop-read body-next
  now is idle-versions (body-idle, (views retired, versions))
  owners is live with (files is now)
  change is begin-write ((state, owners), (body-answer, key, before))
  advanced is finish-write (change, (owners, record))
  delivered-piece is (wanted ticket, body-request, body-report initial, body-report prior, body-answer bytes)
  (retired, body-idle, advanced, results append delivered-piece)
}}
unpack : Function is {{ (r, s, p, a) }} (files is r, grants is s, progress is p, replies is a)
loaded is unpack collected
"""


TAIL = """
final-files is idle-versions (loaded grants, (views (loaded files), versions))
remaining is filesystems ext4 program-idle-demand ((loaded grants, evidence), ((101, 41), (0, 64)))
owners-now is live with (files is final-files)
zero-front is next-image (loaded progress, owners-now)
no-ticket : Optional (Int, Int, Int, Int, Int) is None
no-content : Optional List Int is None
no-source is (ticket is no-ticket, bytes is no-content)
first-change is begin-write ((loaded progress, owners-now), (no-source, key, record8))
record9 is header9 concat filled
after-front is finish-write (first-change, (owners-now, record9))
changed is (filled select-index (1 .. 128)) prepend 1
refused is finish-write (first-change, (owners-now, header9 concat changed))
old-ticket is finish-write (first-change, (owners-now, record8))
too-early is begin-write ((loaded progress, owners-now), (no-source, key, record9))
zero-end is next-image (after-front, owners-now)
last-key is (31, 8, 10, 384)
second-change is begin-write ((after-front, owners-now), (no-source, last-key, blank))
record10 is header10 concat blank
done-pages is finish-write (second-change, (owners-now, record10))
facts-of : Function is { (fields, words) } fields
empty-set : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
rows is empty-set append (101, 41, 0, 0, 120, 132, 256, 128, 5)
empty-records : List List Int is Empty
slots is inventory (128, empty-records append (header9 concat filled) append (header10 concat blank))
held-pages is (receipt is Some (last-key, 10, 512, 640), rows is rows, pages is slots)
deliver-image is policy elf-loads private-image-delivery
early is deliver-image ((after-front, owners-now), held-pages)
pending is early loaded
finished is deliver-image ((done-pages, owners-now), held-pages)
approved-pages is finished loaded
altered is inventory (128, empty-records append (header9 concat changed) append (header10 concat blank))
inconsistent is deliver-image ((done-pages, owners-now), held-pages with (pages is altered))
damaged is inconsistent loaded
released is close-files (loaded files)
"""


class Ext4PrivatePages(RootFileComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        crc, *filesystem = modules
        super().compare_text(body, libraries + DRIVERS + POLICY + VFS_LIBRARY,
                             [crc, TICKETS, *filesystem, LOADS, FILE],
                             answer, check_file=check_file)

    def test_split(self):
        # Compare the reads independently against the two known portions
        # of the numbered file. Never use a page offer as its own receipt.
        replies = []
        for tag, block, offset, data in [(7, 21, 0, DATA[:64]), (8, 23, 64, DATA[64:])]:
            replies.append((
                Some((tag, 101, 41, offset, len(data))), Some((41, VIEW, offset, len(data))),
                Some((REGION, (block, 3072, 1024, 1024))),
                Some((REGION, (block + 1, 30720, 1024, 1024))), Some(data),
            ))
        source = (self.bind("submitted", b"/disk/shell") + self.bind("expected", DATA)
                  + self.numbered_block() + admission() + slot_headers(self) + stored_pieces() + TAIL)
        self.compare_root_file([
            ("verified", display([VERSION])),
            ("spans main", display(Some((*VERSION, 128, 64, [(0, 120)])))),
            ("spans interpreter", "None"),
            ("interval short-grant", "None"),
            ("idle-versions (short-confirmed, evidence)", "Empty"),
            ("ask-queue (short-grant, evidence)", "None"),
            ("request-tickets", display(Some((7, 3, 21, 25, 30)))),
            ("assignment receipt", display(Some((7, 3, 21, 25, 30)))),
            ("assignment remaining", display((7, 3, 25, 30))),
            ("stale receipt", "None"),
            ("stale remaining", display((7, 3, 25, 30))),
            ("denied read", "None"),
            ("new-media receipt", display(Some((7, 4, 21, 25, 30)))),
            ("wrong-media read", "None"),
            ("loaded replies", display(replies)),
            ("final-files", display([VERSION])),
            ("remaining", display(Some((101, 41, 25, 25, 2)))),
            ("zero-front read", "None"),
            ("zero-end read", "None"),
            ("facts-of (transfer (first-change, owners-now))",
             display(Some(((31, 8, 7, 0, 7, 256, 127, 9), (True, False, True))))),
            ("facts-of (transfer (second-change, owners-now))",
             display(Some(((31, 8, 7, 1, 10, 384, 127, 10), (True, False, True))))),
            ("transfer (too-early, owners-now)", "(None, Empty)"),
            ("old-ticket", "NoPrivateImage"),
            ("zero-front part", display(Some((9, 101, 41, 0, 120, 8, True)))),
            ("zero-end part", display(Some((10, 101, 41, 0, 128, 4, True)))),
            ("refused", "NoPrivateImage"),
            ("pending proposal", "None"),
            ("early supply", "None"),
            ("early storage", "None"),
            ("inconsistent storage", "None"),
            ("inconsistent supply", "None"),
            ("inconsistent files", "Empty"),
            ("inconsistent rows", "Empty"),
            ("damaged proposal", "None"),
            ("damaged filename", "Empty"),
            ("approved-pages proposal", display(PROPOSAL)),
            ("finished supply", display(Some((31, 8, 128, 11, 15, 0)))),
            ("finished storage", display(Some((31, 8, 7, 2)))),
            ("finished files", display([VERSION])),
            ("finished rows", display([(101, 41, 0, 0, 120, 132, 256, 128, 5)])),
            ("policy elf-loads image-access (finished rows, (128, 512, 640))",
             display([(256, 512, True, False, True), (512, 640, True, True, False)])),
            ("approved-pages filename", display(b"/disk/shell\0")),
            ("released", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], source)


if __name__ == "__main__":
    unittest.main()
