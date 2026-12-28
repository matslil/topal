"""TK-EXT4-OPEN-001. Follow one synthetic Q35 queue through a descriptor."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY, module_identity
from test_crc32c import crc32c
from test_descriptor_arguments import ADAPTER, MAX as WORD
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import ONES, SMALL, USED, marked
from test_ext4_descriptor import SEED
from test_ext4_descent import directory
from test_ext4_directory import entries, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_file import plan
from test_ext4_follow import DESTINATION, NAMES
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS
from test_ext4_open import EXCHANGE, MOUNT_PROPOSAL, MOUNT_REQUEST, MOUNT_TREE
from test_ext4_queue_search import LOAD_COMPONENT, QueueComparison
from test_ext4_root_load import QUEUE, SCHEDULED, SCHEDULED_SLOT
from test_immutable_file import FILE
from test_namespace import TREE
from test_open_flags import FLAGS
from test_range_descriptor import PUBLISH
from test_virtio_message import expected as frame


NAME = b"shell"
DELEGATION = Some((7, Some(NAME), 5, False, False, True, 0))
INHERIT = """
profile is vfs descriptor-arguments descriptor-inheritance ()
limit is codes limit
vacant is vfs descriptors slots-empty limit
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
stream-refs is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((vacant, limit), (profile statuses, stream-refs))
original is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, limit)
"""

MOUNT = "word is 0\nbudget is 0\n" + MOUNT_REQUEST + INHERIT + MOUNT_PROPOSAL

# Test the two sides of the mount contract against the same fixed
# observation. Derive a fresh proposal from the actual inherited slots.
def delegated_request(name):
    return "codes is vfs descriptor-arguments descriptor-results ()\n" + INHERIT + f"""
absent : Optional Int is None
proposal is vfs descriptors slots-open-path ((original, Some 32768), (true, false))
opening is vfs descriptors slots-opening proposal
suffix : List Int is {display(name)}
delegated is Some (7, Some suffix, 5, false, false, true, 0)
"""


DELEGATED = delegated_request(NAME)


def start_open(allowance):
    return f"""
expected is (7, Some wanted, 5, false, false, true, {allowance})
slot-port is ack (slot-done, slot)
walk is filesystems ext4 open-root (entry, (delegated, Some (expected, root-id)))
"""


START_OPEN = start_open(0)
INSTALL_PICKED = """
errors is vfs descriptor-arguments link-read-errors ()
lookup-result is filesystems ext4 open-outcome (picked, (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open opening
acquire is vfs immutable-file range-open-member
opened is acquire (limits, backing picked)
acquired is vfs immutable-file range-acquired
confirmation is vfs descriptors slots-report (acquired opened)
commit-open is vfs descriptors slots-open-return
installed is commit-open ((original, proposal, confirmation), (lookup-result, codes))
number is vfs descriptors slots-return-value
committed is vfs descriptors slots-return-state installed
reference is vfs descriptors slots-reference
confirm-slot is vfs descriptors slots-open-reference
retain-file is vfs immutable-file range-installed
installed-reference is confirm-slot (proposal, installed)
file is retain-file (opened, installed-reference)
"""
INSTALL = "\npicked is filesystems ext4 component-open (loaded, Some (expected, file-id))" + INSTALL_PICKED

READ_DISPATCH = """
io-source is vfs descriptors slots-io-source ((committed, limit), (fd, observed))
operation is vfs descriptor-arguments descriptor-read (arguments, (origins, io-source))
command is vfs descriptor-arguments descriptor-read-request operation
invoke is vfs immutable-file range-call
needed is vfs immutable-file range-call-request
"""
READ_COMMAND = """
fd is vfs descriptor-arguments read-descriptor arguments
current is vfs descriptors slots-base-reference (committed, fd)
observed is vfs immutable-file range-io-reference (file, current)""" + READ_DISPATCH
READ = (
    "\narguments is vfs descriptor-arguments decode-read (4, 0, 7, absent)"
    + READ_COMMAND
    + "planned is invoke (file, (command, Some 5))\n"
)

# With 1 KiB blocks every allocation or data block takes two submissions.
# Only the queue supplies deliveries. Keep the port through both owners.
ROOT_PAGE = """
empty-reports : List (Boolean, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)) is Empty
after-pair : Function is { (state, selection) } state
before-last : Function is { (state, selection) } selection
ask-component is filesystems ext4 component-request
resume is filesystems ext4 component-return
mask is ask-component lookup
first-mask is prefix concat (ones8 select-index (8 .. 512))
mask-half is transfer (begin (slot-port, mask), receipts (6, first-mask))
mask-done is transfer (mask-half, receipts (7, ones8))
mapped is resume (lookup, report (mask-done, mask))
page is ask-component mapped
page-start is begin (ack (mask-done, mask), page)
first-page is head-bytes concat (pad8 select-index (64 .. 512))
last-page is (pad8 select-index (0 .. 500)) concat tail-bytes
page-half is transfer (page-start, receipts (8, first-page))
page-done is transfer (page-half, receipts (9, last-page))
searched is resume (mapped, report (page-done, page))
"""
SMALL_LOOKUP = "\nlookup is filesystems ext4 component-load (walk, (15, 18, 1024))" + ROOT_PAGE + """
child is ask-component searched
child-start is begin (ack (page-done, page), child)
child-done is transfer (child-start, receipts (10, record-bytes concat ones7))
loaded is resume (searched, report (child-done, child))
"""
SMALL_COMPONENT = SMALL_LOOKUP + "backing is filesystems ext4 open-backing\n"

# TK-DEC-544. Only the access decision is new at the boundary. The
# loader carries the original request, ticket interval and capacity.
FIRST_COMPONENT = "\nlookup is filesystems ext4 component-load (walk, (15, 21, 1024))" + ROOT_PAGE
CHILD_OPEN = FIRST_COMPONENT + """
folder is ask-component searched
folder-start is begin (ack (page-done, page), folder)
folder-done is transfer (folder-start, receipts (10, folder-bytes concat ones7))
parent is resume (searched, report (folder-done, folder))
in-folder is filesystems ext4 component-descend (parent, Some (expected, folder-id))
child-mask is ask-component in-folder
map-start is begin (ack (folder-done, folder), child-mask)
map-half is transfer (map-start, receipts (11, first-mask))
map-full is transfer (map-half, receipts (12, ones8))
map-last is report (map-full, child-mask)
"""
MAP_PROGRESS = """
map-first is report (map-half, child-mask)
map-reports is empty-reports append (map-first waiting, map-first delivered) append (map-last waiting, map-last delivered)
map-pair is map-reports fold (in-folder, child-mask) { (state, selection), (busy, reply) } (resume (state, (waiting is busy, delivered is reply)), ask-component state)
in-page is after-pair map-pair
"""
CHILD_PAGE = """
child-page is ask-component in-page
list-start is begin (ack (map-full, child-mask), child-page)
list-first is folder-head concat (pad8 select-index (40 .. 512))
list-last is (pad8 select-index (0 .. 500)) concat folder-tail
list-half is transfer (list-start, receipts (13, list-first))
list-done is transfer (list-half, receipts (14, list-last))
page-last is report (list-done, child-page)
"""
PAGE_PROGRESS = """
page-first is report (list-half, child-page)
page-reports is empty-reports append (page-first waiting, page-first delivered) append (page-last waiting, page-last delivered)
page-pair is page-reports fold (in-page, child-page) { (state, selection), (busy, reply) } (resume (state, (waiting is busy, delivered is reply)), ask-component state)
in-slot is after-pair page-pair
"""
CHILD_SLOT = """
child is ask-component in-slot
child-start is begin (ack (list-done, child-page), child)
child-done is transfer (child-start, receipts (15, record-bytes concat ones7))
loaded is resume (in-slot, report (child-done, child))
backing is filesystems ext4 open-backing
"""

# TK-DEC-544. The relative link reuses the containing directory.
# Only the queue supplies the second bitmap, page and inode.
LINK_INODE = FIRST_COMPONENT + """
link-slot is ask-component searched
link-start is begin (ack (page-done, page), link-slot)
link-done is transfer (link-start, receipts (10, link-bytes concat ones7))
linked is resume (searched, report (link-done, link-slot))
permit is Some (expected, link-id)
"""
LINK_TARGET = """
second-mask is ask-component redirected
map-start is begin (ack (link-done, link-slot), second-mask)
map-half is transfer (map-start, receipts (11, first-mask))
map-full is transfer (map-half, receipts (12, ones8))
in-page is resume (redirected, report (map-full, second-mask))
child-page is ask-component in-page
list-start is begin (ack (map-full, second-mask), child-page)
list-half is transfer (list-start, receipts (13, first-page))
list-done is transfer (list-half, receipts (14, last-page))
in-slot is resume (in-page, report (list-done, child-page))
""" + CHILD_SLOT
FOLLOW_LINK = LINK_INODE + "redirected is filesystems ext4 component-follow (linked, permit)" + LINK_TARGET

FILE_LOADER = """
provider is vfs immutable-file range-provider-request
initial-window is provider planned
read-window is filesystems ext4 open-file-load
file-request is filesystems ext4 file-load-request
file-return is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
"""


def first_block(submission, *, progress=True):
    partial = "part-map is report (check-half, allocation)\n" if progress else ""
    source = f"""
allocation is file-request requested
check-start is begin (ack (child-done, child), allocation)
check-half is transfer (check-start, receipts ({submission}, first-mask))
{partial}check-done is transfer (check-half, receipts ({submission + 1}, ones8))
checked-map is report (check-done, allocation)
"""
    if progress:
        source += """file-maps is empty-reports append (part-map waiting, part-map delivered) append (checked-map waiting, checked-map delivered)
file-map-pair is file-maps fold (requested, allocation) { (state, selection), (busy, reply) } (file-return (state, (waiting is busy, delivered is reply)), file-request state)
allocated is after-pair file-map-pair
"""
    else:
        source += "allocated is file-return (requested, checked-map)\n"
    source += f"""content is file-request allocated
data-start is begin (ack (check-done, allocation), content)
first-sector is lead concat (pad8 select-index (9 .. 512))
data-half is transfer (data-start, receipts ({submission + 2}, first-sector))
"""
    return source + ("pending is report (data-half, content)\n" if progress else "")


FIRST_DELIVERY = """
waiting-content is file-return (allocated, pending)
data-report is report (data-done, content)
received is file-return (waiting-content, data-report)
final-port is ack (data-done, content)
"""

# Keep the observation just before the second sector in the longer
# child walk, without retaining an extra copy of the active file.
CHILD_DELIVERY = """
data-report is report (data-done, content)
file-data is empty-reports append (pending waiting, pending delivered) append (data-report waiting, data-report delivered)
data-pair is file-data fold (allocated, piece allocated) { (state, previous), (busy, reply) } (file-return (state, (waiting is busy, delivered is reply)), piece state)
received is after-pair data-pair
final-port is ack (data-done, content)
"""

FILE_BLOCK = (
    FILE_LOADER
    + "requested is read-window ((picked, initial-window), (18, 22, 1024))"
    + first_block(11)
    + "data-done is transfer (data-half, receipts (14, pad8))"
    + FIRST_DELIVERY
)

COLLECT = PUBLISH + EXCHANGE + """
collection is propose-range (planned, piece received)
feedback is range-feedback collection
first-step is collect-file (received, feedback)
assembled is after-collect first-step
ready is advance-range (collection, file-reply first-step)
offered is vfs immutable-file range-call-transfer ready
confirm is vfs immutable-file range-confirm
outcome is vfs immutable-file range-outcome
"""

REJECTED_COPY = COLLECT + f"""copied : List Int is {display(b"abcde")}
different : List Int is {display(b"abcdX")}
wrong is confirm (ready, Some different)
rejected is publish (wrong, decide (operation, outcome wrong))
retry is invoke (current-file rejected, (command, Some 5))
retry-load is next-load (first-step, provider retry)
"""

ACCEPT_COPY = """correct is confirm (ready, Some copied)
published is publish (correct, decide (operation, outcome correct))
end is invoke (current-file published, (command, absent))
eof-load is next-load (first-step, provider end)
no-copy : Optional List Int is None
empty-read is confirm (end, no-copy)
eof is publish (empty-read, decide (operation, outcome empty-read))
"""
PUBLISH_READ = REJECTED_COPY + ACCEPT_COPY


def following_block(first, *, retry=False):
    # Continue on the port returned after submission 14 or 19.
    # Only the loader selects the next allocation and data blocks.
    if retry:
        # As in the child walk, fold each pair of reports in order.
        # Retain just the observations needed before the second sector.
        load, call, sector = "retry-load", "retry", "first-sector"
        map_half = "mask-early is report (map-prefix, another-map)"
        map_done = """mask-late is report (another-full, another-map)
retry-maps is empty-reports append (mask-early waiting, mask-early delivered) append (mask-late waiting, mask-late delivered)
retry-map-pair is retry-maps fold (retry-load, another-map) { (state, selection), (busy, reply) } (file-return (state, (waiting is busy, delivered is reply)), file-request state)
second-run is after-pair retry-map-pair"""
        data_half = "bytes-early is report (next-half, another-block)"
        data_done = """bytes-late is report (next-done, another-block)
retry-blocks is empty-reports append (bytes-early waiting, bytes-early delivered) append (bytes-late waiting, bytes-late delivered)
retry-data-pair is retry-blocks fold (second-run, (another-block, piece second-run)) { (state, previous), (busy, reply) } (file-return (state, (waiting is busy, delivered is reply)), (file-request state, piece state))
last-part is after-pair retry-data-pair"""
    else:
        load, call, sector = "following-load", "following-call", "next-sector"
        map_half = "map-wait is file-return (following-load, report (map-prefix, another-map))"
        map_done = "second-run is file-return (map-wait, report (another-full, another-map))"
        data_half = "next-wait is file-return (second-run, report (next-half, another-block))"
        data_done = "last-part is file-return (next-wait, report (next-done, another-block))"
    return f"""
another-map is file-request {load}
another-start is begin (final-port, another-map)
map-prefix is transfer (another-start, receipts ({first}, first-mask))
{map_half}
another-full is transfer (map-prefix, receipts ({first + 1}, ones8))
{map_done}
another-block is file-request second-run
next-start is begin (ack (another-full, another-map), another-block)
next-half is transfer (next-start, receipts ({first + 2}, {sector}))
{data_half}
next-done is transfer (next-half, receipts ({first + 3}, pad8))
{data_done}
returned-port is ack (next-done, another-block)
joined is propose-range ({call}, piece last-part)
answer is range-feedback joined
last-step is collect-file (last-part, answer)
finished-load is after-collect last-step
entire is advance-range (joined, file-reply last-step)
combined is vfs immutable-file range-call-transfer entire
correct is confirm (entire, Some copied)
published is publish (correct, decide (operation, outcome correct))
"""

# The first block ends in XYZ. Its successor starts with HELLO, but
# the request ends before O. Continue the same VFS assembly.
SECOND_BLOCK = """
following-load is assembled
following-call is ready
next-sector is greeting concat (pad8 select-index (5 .. 512))
""" + following_block(15) + """
sequential is vfs descriptor-arguments decode-read (4, 0, 7, absent)
ordinary is vfs descriptor-arguments descriptor-read (sequential, (origins, io-source))
following is vfs descriptor-arguments descriptor-read-request ordinary
again is invoke (current-file published, (following, Some 7))
"""

# TK-DEC-551. The file size comes from the inode. Admit a new read
# only after the adapter confirms the proposed position. The read
# itself supplies no offset and observes the owner again.
SEEK_READ = f"""
seek-fd is vfs descriptor-arguments decode-descriptor 4
seek-slot is vfs descriptors slots-base-reference (committed, seek-fd)
seek-pair is vfs immutable-file range-io-reference (file, seek-slot)
seek-source is vfs descriptors slots-seek-source ((committed, limit), (seek-fd, seek-pair))
seek is vfs descriptor-arguments descriptor-seek ((origins, seek-source), ({WORD - 7}, 2))
seek-command is vfs descriptor-arguments descriptor-seek-request seek
proposal-seek is vfs immutable-file range-seek-slot (file, seek-command)
seek-report is vfs immutable-file range-seek-outcome proposal-seek
seek-value is vfs descriptor-arguments descriptor-seek-result (seek, seek-report)
moved is vfs immutable-file range-state proposal-seek
same-position? is fn (expected-offset : Int, actual : Optional Int) -> Boolean
  actual
    None then false
    Some offset then expected-offset = offset

confirmed-seek? is fn (proposed : Optional Int, actual : Optional Int) -> Boolean
  proposed
    None then false
    Some offset then same-position? (offset, actual)

confirmed-fd is fn (ok : Boolean, descriptor : Optional Int) -> Optional Int
  absent-fd : Optional Int is None
  ok
    false then absent-fd
    true then descriptor

confirmed is confirmed-seek? (seek-report position, seek-value)
arguments is vfs descriptor-arguments decode-read (4, 0, 7, absent)
fd is confirmed-fd (confirmed, vfs descriptor-arguments read-descriptor arguments)
current is vfs descriptors slots-base-reference (committed, fd)
observed is vfs immutable-file range-io-reference (moved, current)""" + READ_DISPATCH + """
planned is invoke (moved, (command, Some 7))
"""

POSITIONAL_READ = """
arguments is vfs descriptor-arguments decode-read (4, 0, 7, Some 1021)
""" + READ_COMMAND + """
planned is invoke (file, (command, Some 7))
"""

# TK-DEC-552 and TK-DEC-553. Use the inode from the queue for both
# searches. Observe the live description again after each publication.
SPARSE_READ = """
seek-fd is vfs descriptor-arguments decode-descriptor 4
seek-slot is vfs descriptors slots-base-reference (committed, seek-fd)
live-pair is vfs immutable-file range-io-reference
seek-source is vfs descriptors slots-seek-source
choose is vfs descriptor-arguments descriptor-seek
seek-command is vfs descriptor-arguments descriptor-seek-request
intervals is filesystems ext4 open-data-ranges (picked, true)
search is vfs immutable-file range-extent-slot
search-report is vfs immutable-file range-extent-report
decision is vfs descriptor-arguments descriptor-extent-return
release-search is vfs immutable-file range-extent-publish
after-search is vfs immutable-file range-published-state
first-source is seek-source ((committed, limit), (seek-fd, live-pair (file, seek-slot)))
find-hole is choose ((origins, first-source), (1, 4))
hole-search is search (file, (seek-command find-hole, intervals))
hole-answer is release-search (hole-search, decision (find-hole, search-report hole-search))
in-hole is after-search hole-answer
second-source is seek-source ((committed, limit), (seek-fd, live-pair (in-hole, seek-slot)))
find-data is choose ((origins, second-source), (1, 3))
data-search is search (in-hole, (seek-command find-data, intervals))
data-answer is release-search (data-search, decision (find-data, search-report data-search))
in-data is after-search data-answer
arguments is vfs descriptor-arguments decode-read (4, 0, 7, absent)
fd is vfs descriptor-arguments read-descriptor arguments
current is vfs descriptors slots-base-reference (committed, fd)
observed is live-pair (in-data, current)""" + READ_DISPATCH + """
planned is invoke (in-data, (command, Some 5))
"""

# TK-DEC-550. Publish the first three bytes, then repeat the same
# descriptor request. Only two bytes remain in the file.
SECOND_READ = """
first-copy is confirm (ready, Some first-bytes)
first-result is publish (first-copy, decide (operation, outcome first-copy))
following-call is invoke (current-file first-result, (command, Some 3))
following-load is next-load (first-step, provider following-call)
next-sector is first-sector
""" + following_block(15) + """
end is invoke (current-file published, (command, absent))
no-copy : Optional List Int is None
empty-read is confirm (end, no-copy)
eof is publish (empty-read, decide (operation, outcome empty-read))
"""


def retry_read(first):
    # TK-EXT4-FILE-SERIES-001. Resolve the first copy as a failure. The
    # retry must collect a fresh offer before a matching receipt can succeed.
    return REJECTED_COPY + following_block(first, retry=True) + """
end is invoke (current-file published, (command, absent))
eof-load is next-load (last-step, provider end)
no-copy : Optional List Int is None
empty-read is confirm (end, no-copy)
eof is publish (empty-read, decide (operation, outcome empty-read))
"""


class SectorSelection(PublishedComparison):
    """TOPAL-COMPILER-RANGE-SELECTION-001. A sector and its trailing status."""

    show_stages = True

    def test_ranges(self):
        # Compare actual entries and their order even at exact block ends.
        # The value filter skips a gap before accepting the second run.
        wide = 1 << 100
        data = bytes(range(256)) * 2
        source = data + b"\x00"
        body = f"""octets is collect (0 iterate ({{ i }} i + 1) take-while ({{ i }} i < 256))
payload is octets concat octets
reply is payload append 0
frame is reply select-index (0 .. 512)
large is {wide}
prefixed is frame prepend (-1)
extended is prefixed append large
vacant : List Int is Empty
(
  frame select-index (0 .. 63),
  frame select-index (0 .. 64),
  frame select-index (0 .. 65),
  frame select-index (62 <..= 191),
  frame select (3 ..= 66),
  frame select-index (511 ..= large),
  extended select (large ..= large),
  extended select-index ((-1) ..= 0),
  reply select-index (512 ..= 512),
  frame select-index (512 ..= large),
  frame select-index (66 .. 3),
  vacant select-index (0 .. 512),
  frame,
  reply
)
"""
        expected = (data[:63], data[:64], data[:65], data[63:192],
                    bytes(v for v in data if 3 <= v <= 66), data[511:],
                    [wide], [-1], source[512:], [], [], [], data, source)
        self.compare_text(body, "", [], display(expected), check_file=True)


class MountDelegation(PublishedComparison):
    show_stages = True

    def test_request(self):
        body = f"""mount : List Int is {display(b"disk")}
path : List Int is {display(b"/disk/shell")}
""" + MOUNT + """
(status, vfs namespace namespace-linked-slot q, opening, delegated)
"""
        self.compare_text(body, VFS_LIBRARY, [ADAPTER, TABLE, TREE, FLAGS],
                          display((Some(32768), (True, False), Some(5), DELEGATION)),
                          check_file=True)


class Ext4QueueFile(QueueComparison):
    vfs_libraries = VFS_LIBRARY
    vfs_modules = (ADAPTER, TABLE, FILE)

    def request(self):
        return DELEGATED

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        # A startup caller sorts before transport in the published manifest.
        inputs = sorted([*modules, *self.vfs_modules], key=module_identity)
        super().compare_text(body, libraries + self.vfs_libraries, inputs,
                             answer, check_file=check_file)

    def test_open(self):
        setup, _, version = self.regular_records()
        setup += self.request() + START_OPEN + LOAD_COMPONENT + INSTALL + READ
        self.compare_headers([
            ("opening", "Some 5"),
            ("delegated", display(DELEGATION)),
            ("backing picked", display(Some((5, version, version)))),
            ("acquired refused", "None"),
            ("number unconfirmed", "None"),
            ("reference (retained, 3)", "Some (4, 1)"),
            ("reference (retained, 4)", "None"),
            ("confirm-slot (proposal, unconfirmed)", "None"),
            ("vfs immutable-file range-io-reference (discarded, current)", "None"),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("reference (committed, 3)", "Some (4, 1)"),
            ("current", "Some (5, 1)"),
            ("needed planned", display(Some((version, 0, 5)))),
        ], setup + """
# Even a successful lookup cannot install the slot with a receipt
# from a mismatched grant.
wrong is filesystems ext4 component-open (loaded, Some (expected, root-id))
refused is acquire (limits, backing wrong)
missing is vfs descriptors slots-report (acquired refused)
unconfirmed is commit-open ((original, proposal, missing), (lookup-result, codes))
retained is vfs descriptors slots-return-state unconfirmed
discarded is retain-file (opened, confirm-slot (proposal, unconfirmed))
""", fields={"header": sealed()}, board=True)

    def bind_inode(self, name, data, *, root=None, inline=False):
        # Compare every shared slice against the independent record.
        # For a child walk, all three inodes have one initialized extent.
        # Keep mode, size, physical block and checksum fields distinct.
        self.assertEqual(len(data), 256)
        if root is None:
            # A short link fills the entire 60-byte inode field. Include
            # even the contrasting suffix after the first terminator.
            spans = ((0, 8), (26, 36), (40, 100 if inline else 76),
                     (100, 104), (124, 132), (255, 256))
        else:
            self.assertEqual(len(root), 256)
            spans = ((0, 8), (60, 64), (124, 132), (255, 256))
        bindings, parts = [], []
        previous = 0
        for start, end in spans:
            if previous < start:
                if root is None:
                    count = start - previous
                    self.assertEqual(data[previous:start], bytes(count))
                    parts.append(f"(pad7 select-index (0 .. {count}))")
                else:
                    self.assertEqual(data[previous:start], root[previous:start])
                    parts.append(f"(item select-index ({previous} .. {start}))")
            parts.append(self.bind_bytes(f"{name}p{start}", data[start:end], bindings))
            previous = end
        bindings.append(f"{name} is " + " concat ".join(parts))
        return "\n".join(bindings) + "\n"

    def root_records(self, page, suffix, blocks):
        used = marked(USED.union(blocks))
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=crc32c(MEMBERS, SEED),
                         block_crc=crc32c(used, SEED), width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        self.assertEqual(page[64:-12], bytes(1024 - 76))
        # SCHEDULED takes 64 bytes for the front of the sector. The
        # 32-byte descriptor ends before the contrasting padding.
        setup = (QUEUE + self.bind("desc", row + bytes([255]) * 32)
                 + self.bind("bits", MEMBERS) + self.bind_inode("item", item)
                 + SCHEDULED + SCHEDULED_SLOT + ONES
                 + self.bind("wanted", suffix) + self.bind("prefix", used)
                 + self.bind("head-bytes", page[:64]) + self.bind("tail-bytes", page[-12:]))
        return setup, item

    def small_records(self, *, two_blocks=False, suffix=NAME, child_block=None):
        file_blocks = {27, 30} if two_blocks else {30}
        length = 1029 if two_blocks else 5
        mapping = leaf((0, 1, 30), (1, 1, 27)) if two_blocks else leaf((0, 1, 30))
        return self.file_records(length, mapping, file_blocks, suffix, child_block)

    def file_records(self, length, mapping, file_blocks, suffix, child_block):
        directory_blocks = () if child_block is None else (child_block,)
        self.assertTrue(file_blocks.isdisjoint(directory_blocks))
        setup, item = self.root_records(sealed_leaf(entries()), suffix,
                                        file_blocks.union(directory_blocks))
        data = inode(13, mode=0o100644, size=length, mapping=mapping, sectors=2 * len(file_blocks))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, length, 0o644, 2)
        if child_block is not None:
            folder = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, child_block)))
            records = (self.bind_inode("folder-bytes", folder, root=item)
                       + self.bind_inode("record-bytes", data, root=item))
        else:
            records = self.bind_inode("record-bytes", data)
        setup += records + self.bind("lead", b"abcdeTAIL")
        setup += f"root-id is {display(root)}\nfile-id is {display(version)}\n"
        return setup, version

    def child_setup(self, request, *, progress):
        suffix = b"bin//shell"
        setup, version = self.small_records(suffix=suffix, child_block=27)
        view = (*REGION[:4], 11, GENERATION, 1024, 0o755, 2)
        page = directory()
        self.assertEqual(page[40:-12], bytes(1024 - 52))
        setup += (self.bind("folder-head", page[:40]) + self.bind("folder-tail", page[-12:])
                  + f"folder-id is {display(view)}\n")
        setup += request + START_OPEN + CHILD_OPEN
        setup += MAP_PROGRESS if progress else "in-page is resume (in-folder, map-last)\n"
        setup += CHILD_PAGE
        setup += PAGE_PROGRESS if progress else "in-slot is resume (in-page, page-last)\n"
        setup += CHILD_SLOT + INSTALL + READ + FILE_LOADER + """
requested is read-window ((picked, initial-window), (21, 25, 1024))
""" + first_block(16, progress=progress) + """
data-done is transfer (data-half, receipts (19, pad8))
"""
        setup += CHILD_DELIVERY if progress else """
received is file-return (allocated, report (data-done, content))
final-port is ack (data-done, content)
"""
        return setup, version

    def test_child_read(self):
        # The pathname case below checks this handoff and all six new
        # tickets. Report complete blocks here as for the root directory.
        setup, version = self.child_setup(delegated_request(b"bin//shell"), progress=False)
        self.compare_headers([
            ("delegated", display(Some((7, Some(b"bin//shell"), 5, False, False, True, 0)))),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("offered", display(Some(b"abcde"))),
            *self.child_publication(version),
        ], setup + PUBLISH_READ, fields={"header": sealed(SMALL)}, board=True)

    def test_child_retry(self):
        # Match the first delivery in test_child_read. Only the retry
        # needs both intermediate reports in this delegated comparison.
        self.compare_child_retry(delegated_request(b"bin//shell"), progress=False)

    def compare_child_retry(self, request, *, progress):
        setup, version = self.child_setup(request, progress=progress)
        delegation = Some((7, Some(b"bin//shell"), 5, False, False, True, 0))
        observation = ("before-last data-pair", "None") if progress else (
            "piece received", display(Some((version, 0, b"abcde"))))
        self.compare_retry(setup + retry_read(20), version, delegation, observation, ticket=21)

    def compare_retry(self, setup, version, delegation, observation, *, ticket):
        # Both files use the same physical blocks. The extra child
        # lookup consumes three more tickets before the first read.
        bitmap, data = ticket + 2, ticket + 3
        self.compare_headers([
            ("delegated", display(delegation)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("initial-window", display(Some((5, version, 0, 5)))),
            ("allocation", plan(ticket, 3)),
            ("content", plan(ticket + 1, 30)),
            observation,
            ("offered", display(Some(b"abcde"))),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("value rejected", "None"),
            ("provider retry", display(Some((5, version, 0, 5)))),
            ("another-map", plan(bitmap, 3)),
            ("inspect-frame another-start", frame(2054, ticket=bitmap)),
            ("inspect-frame map-prefix", frame(2055, ticket=bitmap)),
            ("before-last retry-map-pair", plan(bitmap, 3)),
            ("another-block", plan(data, 30)),
            ("inspect-frame next-start", frame(2108, ticket=data)),
            ("inspect-frame next-half", frame(2109, ticket=data)),
            ("before-last retry-data-pair", f"({plan(data, 30)}, None)"),
            ("answer", display((Some((5, 0, 5)), Some((version, 0, b"abcde")), None))),
            ("filesystems ext4 file-load-phase finished-load", "FileLoadComplete"),
            ("transport virtio-block port-phase returned-port", "Idle"),
            ("combined", display(Some(b"abcde"))),
            ("value published", "Some 5"),
            ("provider end", "None"),
            ("filesystems ext4 file-load-phase eof-load", "FileLoadUnavailable"),
            ("value eof", "Some 0"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    @staticmethod
    def child_publication(version):
        return [
            ("value rejected", "None"),
            ("needed retry", display(Some((version, 0, 5)))),
            ("provider retry", display(Some((5, version, 0, 5)))),
            ("file-request retry-load", plan(23, 3)),
            ("value published", "Some 5"),
            ("provider end", "None"),
            ("filesystems ext4 file-load-phase eof-load", "FileLoadUnavailable"),
            ("value eof", "Some 0"),
        ]

    def test_read(self):
        setup, version = self.small_records()
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL + READ
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("row", display(Some((REGION, (12, 2048, 32, 1024))))),
            ("inspect-frame child-start", frame(2070, ticket=17)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("current", "Some (5, 1)"),
            ("needed planned", display(Some((version, 0, 5)))),
            ("initial-window", display(Some((5, version, 0, 5)))),
            ("file-request (read-window ((picked, initial-window), (17, 20, 1024)))", "None"),
            ("allocation", plan(18, 3)),
            ("inspect-frame check-start", frame(2054, ticket=18)),
            ("part-map waiting", "true"),
            ("part-map delivered", "None"),
            ("before-last file-map-pair", plan(18, 3)),
            ("piece allocated", "None"),
            ("content", plan(19, 30)),
            ("inspect-frame data-start", frame(2108, ticket=19)),
            ("inspect-frame data-half", frame(2109, ticket=19)),
            ("pending waiting", "true"),
            ("pending delivered", "None"),
            ("file-request waiting-content", plan(19, 30)),
            ("piece waiting-content", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("piece received", display(Some((version, 0, b"abcde")))),
            ("feedback", display((Some((5, 0, 5)), Some((version, 0, b"abcde")), None))),
            ("filesystems ext4 file-load-phase assembled", "FileLoadComplete"),
            ("file-request assembled", "None"),
            ("piece assembled", "None"),
            ("offered", display(Some(b"abcde"))),
            ("value rejected", "None"),
            ("needed retry", display(Some((version, 0, 5)))),
            ("provider retry", display(Some((5, version, 0, 5)))),
            ("file-request retry-load", plan(20, 3)),
            ("value published", "Some 5"),
            ("needed end", "None"),
            ("provider end", "None"),
            ("filesystems ext4 file-load-phase eof-load", "FileLoadUnavailable"),
            ("value eof", "Some 0"),
        ], setup + FILE_BLOCK + PUBLISH_READ, fields={"header": sealed(SMALL)}, board=True)


class Ext4QueuePath(Ext4QueueFile):
    """Run both geometries with the delegation produced by the namespace."""

    vfs_modules = (*Ext4QueueFile.vfs_modules, TREE, FLAGS)

    def request(self, path=b"/disk/shell"):
        return self.bind("mount", b"disk") + self.bind("path", path) + MOUNT

    def link_records(self, text=b"busybox"):
        # All paths and contents are fixed data. The mount is /bin.
        setup, _ = self.root_records(NAMES, b"sh", {30})
        link = link_inode(text)
        target = inode(11, mode=0o100755, size=5, links=1, sectors=2, mapping=leaf((0, 1, 30)))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        setup += self.bind_inode("link-bytes", link, inline=True)
        setup += self.bind_inode("record-bytes", target)
        setup += self.bind("mount", b"bin") + self.bind("path", b"/bin/sh")
        setup += self.bind("destination", b"busybox")
        setup += f"""root-id is {display(root)}
link-id is {display(version)}
file-id is {display(DESTINATION)}
"""
        return setup

    def link_setup(self):
        setup = self.link_records() + """word is 0
budget is 1
""" + MOUNT_REQUEST + INHERIT + MOUNT_PROPOSAL
        setup += start_open(1) + FOLLOW_LINK + """
retained is filesystems ext4 component-delegation
updated is (7, Some destination, 5, false, false, true, 0)
picked is filesystems ext4 component-open (loaded, Some (updated, file-id))
""" + INSTALL_PICKED
        return setup

    def test_link_open(self):
        setup = self.link_setup() + """
old is filesystems ext4 component-open (loaded, permit)
unspent is (7, Some destination, 5, false, false, true, 1)
wrong is filesystems ext4 component-open (loaded, Some (unspent, file-id))
"""
        initial = display(Some((7, Some(b"sh"), 5, False, False, True, 1)))
        self.compare_headers([
            ("delegated", initial),
            ("retained linked", initial),
            ("inspect-frame link-start", frame(2070, ticket=17)),
            ("second-mask", plan(18, 3)),
            ("inspect-frame map-start", frame(2054, ticket=18)),
            ("child-page", plan(19, 25)),
            ("inspect-frame list-start", frame(2098, ticket=19)),
            ("inspect-frame child-start", frame(2069, ticket=20)),
            ("retained loaded", display(Some((7, Some(b"busybox"), 5, False, False, True, 0)))),
            ("backing old", "None"),
            ("backing wrong", "None"),
            ("backing picked", display(Some((5, DESTINATION, DESTINATION)))),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_link_read(self):
        setup = self.link_setup() + self.bind("lead", b"helloTAIL") + self.bind("copied", b"hello")
        setup += READ + FILE_LOADER + """
requested is read-window ((picked, initial-window), (21, 23, 1024))
""" + first_block(16) + """
data-done is transfer (data-half, receipts (19, pad8))
""" + CHILD_DELIVERY + COLLECT + ACCEPT_COPY
        self.compare_headers([
            ("delegated", display(Some((7, Some(b"sh"), 5, False, False, True, 1)))),
            ("retained loaded", display(Some((7, Some(b"busybox"), 5, False, False, True, 0)))),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("initial-window", display(Some((5, DESTINATION, 0, 5)))),
            ("allocation", plan(21, 3)),
            ("inspect-frame check-start", frame(2054, ticket=21)),
            ("before-last file-map-pair", plan(21, 3)),
            ("content", plan(22, 30)),
            ("inspect-frame data-start", frame(2108, ticket=22)),
            ("before-last data-pair", "None"),
            ("piece received", display(Some((DESTINATION, 0, b"hello")))),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("offered", display(Some(b"hello"))),
            ("value published", "Some 5"),
            ("provider end", "None"),
            ("value eof", "Some 0"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_series(self):
        setup, version = self.small_records()
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL
        setup += self.bind("first-bytes", b"abc") + self.bind("copied", b"de")
        setup += """
arguments is vfs descriptor-arguments decode-read (4, 0, 3, absent)
""" + READ_COMMAND + """
planned is invoke (file, (command, Some 3))
""" + FILE_BLOCK + COLLECT + SECOND_READ
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("initial-window", display(Some((5, version, 0, 3)))),
            ("allocation", plan(18, 3)),
            ("content", plan(19, 30)),
            ("piece waiting-content", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("feedback", display((Some((5, 0, 3)), Some((version, 0, b"abc")), None))),
            ("filesystems ext4 file-load-phase assembled", "FileLoadComplete"),
            ("offered", display(Some(b"abc"))),
            ("value first-result", "Some 3"),
            ("provider following-call", display(Some((5, version, 3, 2)))),
            ("another-map", plan(20, 3)),
            ("inspect-frame another-start", frame(2054, ticket=20)),
            ("file-request map-wait", plan(20, 3)),
            ("another-block", plan(21, 30)),
            ("inspect-frame next-start", frame(2108, ticket=21)),
            ("inspect-frame next-half", frame(2109, ticket=21)),
            ("piece next-wait", "None"),
            ("answer", display((Some((5, 3, 2)), Some((version, 3, b"de")), None))),
            ("vfs immutable-file range-call-transfer (advance-range (joined, file-reply first-step))", "None"),
            ("filesystems ext4 file-load-phase finished-load", "FileLoadComplete"),
            ("transport virtio-block port-phase returned-port", "Idle"),
            ("combined", display(Some(b"de"))),
            ("value published", "Some 2"),
            ("provider end", "None"),
            ("value eof", "Some 0"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_child_read(self):
        self.compare_child(publish=False)

    def test_child_publication(self):
        self.compare_child(publish=True)

    def compare_child(self, *, publish):
        setup, version = self.child_setup(self.request(b"/disk/bin//shell"), progress=True)
        delegation = display(Some((7, Some(b"bin//shell"), 5, False, False, True, 0)))
        setup += """
verified is filesystems ext4 component-target loaded
retained is filesystems ext4 component-delegation
""" + (PUBLISH_READ if publish else COLLECT)
        self.compare_headers([
            ("delegated", delegation),
            ("inspect-frame folder-start", frame(2069, ticket=17)),
            ("retained parent", delegation),
            ("inspect-frame map-start", frame(2054, ticket=18)),
            ("map-first waiting", "true"),
            ("map-first delivered", "None"),
            ("before-last map-pair", plan(18, 3)),
            ("inspect-frame list-start", frame(2102, ticket=19)),
            ("page-first waiting", "true"),
            ("page-first delivered", "None"),
            ("before-last page-pair", plan(19, 27)),
            ("inspect-frame child-start", frame(2070, ticket=20)),
            ("retained loaded", delegation),
            ("filesystems ext4 target-path verified", display(Some(b"bin/shell"))),
            ("backing picked", display(Some((5, version, version)))),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("needed planned", display(Some((version, 0, 5)))),
            ("initial-window", display(Some((5, version, 0, 5)))),
            ("inspect-frame check-start", frame(2054, ticket=21)),
            ("part-map waiting", "true"),
            ("part-map delivered", "None"),
            ("before-last file-map-pair", plan(21, 3)),
            ("inspect-frame data-start", frame(2108, ticket=22)),
            ("pending waiting", "true"),
            ("pending delivered", "None"),
            ("before-last data-pair", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("filesystems ext4 file-load-phase assembled", "FileLoadComplete"),
            ("offered", display(Some(b"abcde"))),
            *(self.child_publication(version) if publish else []),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_child_retry(self):
        self.compare_child_retry(self.request(b"/disk/bin//shell"), progress=True)

    def test_retry(self):
        setup, version = self.small_records()
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL + READ + FILE_BLOCK
        self.compare_retry(setup + retry_read(15), version, DELEGATION,
                           ("piece waiting-content", "None"), ticket=18)

    def stat_records(self):
        from test_mounted_stat import packed

        setup, _ = self.root_records(sealed_leaf(entries()), NAME, {27, 30})
        item = inode(13, mode=0o100644, size=2049, sectors=4,
                     mapping=leaf((1, 0x8001, 27), (2, 1, 30)),
                     uid=0x11223344, gid=0xAABBCCDD,
                     times=((-1, 3999999996), (-2147483648, 169), (7, 3)))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, 2049, 0o644, 2)
        fields = (0x12345678, 13, 0o100644, 2, 0x11223344, 0xAABBCCDD, 2049, 1024, 4)
        times = (-1, 999999999, 2147483648, 42, 12884901895, 0)
        expected = packed(fields, times)
        self.assertEqual(len(expected), 144)
        setup += self.bind("record-bytes", item) + self.bind("expected-stat", expected)
        setup += f"root-id is {display(root)}\nfile-id is {display(version)}\n"
        return setup, version, fields, times, expected

    def test_named_stat(self):
        # TK-DEC-559. No descriptor table or opening request in this caller.
        setup, _, fields, times, expected = self.stat_records()
        self.compare_named_stat(setup, NAME, 2070, 8, fields, times, expected)

    def test_directory_stat(self):
        # TK-DEC-560. The tenth submission is the directory inode itself.
        from test_mounted_stat import packed

        suffix = b"bin///"
        setup, _ = self.root_records(sealed_leaf(entries()), suffix, {27})
        item = inode(11, mode=0o42755, size=1024, sectors=2, links=3,
                     mapping=leaf((0, 1, 27)), uid=1000, gid=1001,
                     times=((-1, 3999999996), (13, 16), (5, 24)))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 11, GENERATION, 1024, 0o2755, 3)
        fields = (0x12345678, 11, 0o42755, 3, 1000, 1001, 1024, 1024, 2)
        times = (-1, 999999999, 13, 4, 5, 6)
        expected = packed(fields, times)
        self.assertEqual(len(expected), 144)
        setup += self.bind("record-bytes", item) + self.bind("expected-stat", expected)
        setup += f"root-id is {display(root)}\nfile-id is {display(version)}\n"
        self.compare_named_stat(setup, suffix, 2069, 4, fields, times, expected)

    def test_follow_stat(self):
        self.compare_follow_stat(absolute=False)

    def test_absolute_stat(self):
        self.compare_follow_stat(absolute=True)

    def program_records(self, caller):
        # TK-DEC-570. Use the same queue for both names. Retain the
        # verified member while startup checks the original name.
        return self.link_records() + MOUNT_TREE + f"""
no-symbols : List (Int, List Int, List Int) is Empty
rights is empty append 1 append 7
active-view is vfs namespace namespace-search-view ((home, Some no-symbols), (rights, empty))
caller is Some {display(caller)}
no-excess : Optional Boolean is None
account is (source is caller, pending is Some false, over is no-excess)
admitted is startup lookup program-admit ((caller, Some (path append 0)), account)
task is startup lookup program-admitted-search (admitted, caller)
initial-search is vfs namespace namespace-begin-search (active-view, (task origin, task budget))
delegated is vfs namespace namespace-search-delegation initial-search
expected is (7, wanted, true, 40)
slot-port is ack (slot-done, slot)
walk is filesystems ext4 stat-root (entry, (delegated, Some (expected, root-id)))
""" + LINK_INODE + """
step is filesystems ext4 component-stat-follow (linked, (permit, true))
redirected is filesystems ext4 stat-follow-load step
reply is filesystems ext4 stat-continuation step
resumed is vfs namespace namespace-resume-search (initial-search, reply)
updated is vfs namespace namespace-search-delegation resumed
""" + LINK_TARGET + """
target-stat is filesystems ext4 component-stat ((loaded, updated), (Some file-id, true))
details is filesystems ext4 path-stat-fields target-stat
target-query is (7, destination, true, 39)
pin-member is vfs immutable-file range-pin-member
member is pin-member (details, Some (task origin, target-query, 8, file-id, 101))
mapped-member is vfs immutable-file range-member-choice member
picked is vfs namespace namespace-select-search (resumed, mapped-member)
lookup-report is vfs namespace namespace-end-search (picked, task)
target is startup lookup program-finish-search ((admitted, caller), lookup-report)
decision is startup lookup program-check (target, caller)
"""

    def test_program_search(self):
        from test_exec_lookup import CALLER, LIBRARIES, LOOKUP

        self.vfs_libraries = LIBRARIES
        self.vfs_modules = (LOOKUP, FILE, TREE)
        prior = (7, b"sh", True, 40)
        revised = (7, b"busybox", True, 39)
        check = (CALLER, b"/bin/sh", 101, 5, 0o755)
        setup = self.program_records(CALLER) + """
old-member is pin-member (details, Some (task origin, expected, 8, file-id, 101))
stale-member is vfs immutable-file range-member-choice old-member
"""
        self.compare_headers([
            ("delegated", display(Some(prior))),
            ("inspect-frame link-start", frame(2070, ticket=17)),
            ("reply", display(Some((prior, b"busybox", b"")))),
            ("updated", display(Some(revised))),
            ("second-mask", plan(18, 3)),
            ("inspect-frame map-start", frame(2054, ticket=18)),
            ("inspect-frame list-start", frame(2098, ticket=19)),
            ("inspect-frame child-start", frame(2069, ticket=20)),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 component-stat-request loaded", display(Some(revised))),
            ("filesystems ext4 component-delegation loaded", "None"),
            ("stale-member", "None"),
            ("decision", display(Some(check))),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_program_read(self):
        # TK-DEC-573. Ordinary text in fixed sectors. A separate owner
        # confirms the private reference, copy and inspection decisions.
        from test_program_input import CALLER, COPY, LIBRARIES, LOOKUP, READ_MODULES

        self.vfs_libraries = LIBRARIES + VFS_LIBRARY
        self.vfs_modules = (*READ_MODULES, LOOKUP, FILE, TREE)
        setup = self.program_records(CALLER) + self.bind("lead", b"helloTAIL") + f"""
approval is (checked is decision, status is Some 0, description is Some 41)
opening is startup lookup program-complete ((target, caller), approval)
key is startup lookup program-key opening
confirmed is Some ({display(CALLER)}, path, 101, 5, 493, 41)
private-grant is (confirmed is confirmed, query is target-query, view is file-id, maximum is 4096, capacity is 256)
main is vfs immutable-file range-open-main ((member, key), private-grant)
identity is vfs immutable-file range-main-key
""" + COPY + """
post-copy is (checked is confirmed, status is Some 0)
inspection is startup exec request-inspect ((copied, bound), post-copy)
approved is startup exec inspection-file inspection
select-name is policy elf-interpreter select-interpreter
issued is linux elf64-programs program-prefix-for approved
private-read is vfs immutable-file range-main-window (main, (256, issued))
initial-window is vfs immutable-file range-main-request private-read
program is filesystems ext4 component-program-file (loaded, (Some (target-query, 41, file-id), true))
requested is filesystems ext4 program-file-load ((program, initial-window), (21, 23, 1024))
file-request is filesystems ext4 file-load-request
file-return is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
""" + first_block(16) + """
data-done is transfer (data-half, receipts (19, pad8))
""" + CHILD_DELIVERY + """
part is piece received
feedback is vfs immutable-file range-main-report (private-read, part)
collection is filesystems ext4 file-load-collect (received, feedback)
receipt is filesystems ext4 file-collection-reply collection
assembled is filesystems ext4 file-collected-load collection
retained is vfs immutable-file range-main-advance ((private-read, part), receipt)
front is vfs immutable-file range-main-answer retained
no-error : Optional Int is None
observation is linux elf64-programs program-observe-for (approved, (front, no-error))
reviewed is linux elf64-programs program-prefix-check observation
format-result is linux elf64-programs program-format (observation, (reviewed, Some 0, Some (101, 41, 1)))
"""
        target = (101, 41, 5)
        self.compare_headers([
            ("updated", display(Some((7, b"busybox", True, 39)))),
            ("filesystems ext4 component-delegation loaded", "None"),
            ("owned", display(Some((CALLER, b"/bin/sh", 101, 5, 0o755, 41)))),
            ("copied", "CopiedRequest " + display((CALLER, target, bytes(1), b"", b"/bin/sh\0"))),
            ("issued", display(Some((6, 101, 41, 0, 256)))),
            ("initial-window", display(Some((41, DESTINATION, 0, 5)))),
            ("allocation", plan(21, 3)),
            ("inspect-frame check-start", frame(2054, ticket=21)),
            ("before-last file-map-pair", plan(21, 3)),
            ("content", plan(22, 30)),
            ("inspect-frame data-start", frame(2108, ticket=22)),
            ("before-last data-pair", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("filesystems ext4 file-load-phase assembled", "FileLoadComplete"),
            ("receipt", display((Some((41, 0, 5)), Some((DESTINATION, 0, b"hello")), None))),
            ("reviewed", display(Some((101, 41, b"hello")))),
            ("format-result", "DeclinedMainFormat"),
            ("vfs immutable-file range-release-main retained", "RangeMainReleased"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def compare_follow_stat(self, *, absolute):
        # TK-DEC-565 and TK-DEC-567. Only the original namespace can
        # select the mount for the next metadata query.
        from test_boot_stat import STAT
        from test_mounted_stat import packed

        self.vfs_modules = (FILE, TREE, FLAGS, STAT)
        fields = (0x12345678, 11, 0o100755, 1, 0, 0, 5, 1024, 2)
        times = (0,) * 6
        expected = packed(fields, times)
        self.assertEqual(len(expected), 144)
        text = b"/bin/busybox" if absolute else b"busybox"
        prior = (7, b"sh", True, 1)
        next_request = display(Some((7, b"busybox", True, 0)))
        if absolute:
            restart = """
continued is filesystems ext4 stat-restart-root ((step, entry), (updated, Some (target-query, root-id)))
redirected is filesystems ext4 component-load (continued, (18, 21, 1024))
"""
        else:
            restart = """
redirected is filesystems ext4 stat-follow-load step
"""
        setup = self.link_records(text) + self.bind("expected-stat", expected) + MOUNT_TREE + """
named is (home, Some (path append 0), 4096)
stat-begin is vfs namespace namespace-begin-linked-stat (named, vfs stat boot-stat-name ())
absent : Optional Int is None
ignored is (descriptor is absent, object is absent)
no-file : Optional (Int, Boolean, Int, Int, Int) is None
prepared is vfs namespace namespace-prepare-linked-stat (stat-begin, (ignored, no-file, mounted))
resolved is vfs namespace namespace-finish-linked-stat (prepared, 1)
delegated is vfs namespace namespace-stat-delegation resolved
expected is (7, wanted, true, 1)
slot-port is ack (slot-done, slot)
walk is filesystems ext4 stat-root (entry, (delegated, Some (expected, root-id)))
""" + LINK_INODE + """
step is filesystems ext4 component-stat-follow (linked, (permit, true))
reply is filesystems ext4 stat-continuation step
resumed is vfs namespace namespace-resume-stat (resolved, reply)
updated is vfs namespace namespace-stat-delegation resumed
target-query is (7, destination, true, 0)
""" + restart + LINK_TARGET
        self.compare_headers([
            ("delegated", display(Some(prior))),
            ("inspect-frame link-start", frame(2070, ticket=17)),
            ("reply", display(Some((prior, text, b"")))),
            ("filesystems ext4 stat-follow-request step", "None" if absolute else next_request),
            ("updated", next_request),
            ("second-mask", plan(18, 3)),
            ("inspect-frame map-start", frame(2054, ticket=18)),
            ("inspect-frame list-start", frame(2098, ticket=19)),
            ("inspect-frame child-start", frame(2069, ticket=20)),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 component-stat-request loaded", next_request),
            ("filesystems ext4 component-delegation loaded", "None"),
            ("stat-fields", display(Some((fields, times)))),
            ("old-fields", "None"),
            ("stat-error", "None"),
            ("vfs stat boot-stat-transfer staged", display(Some(expected))),
            ("target-delivery number", "Some 0"),
            ("target-delivery bytes", display(Some(expected))),
            ("short-delivery number", "Some -14"),
            ("short-delivery bytes", "None"),
        ], setup + """
target-stat is filesystems ext4 component-stat ((loaded, updated), (Some file-id, true))
details is filesystems ext4 path-stat-fields target-stat
grant is Some (target-query, 8, file-id, 305419896, 0, 0)
confirm is vfs immutable-file range-path-stat
stat-fields is confirm (details, grant)
old-fields is confirm (details, Some (expected, 8, file-id, 305419896, 0, 0))
errors is vfs open-flags boot-open-errors (-9)
stat-error is filesystems ext4 path-stat-error (target-stat, (errors missing, errors not-directory))
stage-stat is vfs stat boot-prepare-mounted-stat
finish-stat is vfs stat boot-finish-stat
staged is stage-stat ((stat-error, stat-fields), Some 144)
target-delivery is finish-stat (staged, Some expected-stat)
no-copy : Optional List Int is None
short-delivery is finish-stat (stage-stat ((stat-error, stat-fields), Some 143), no-copy)
""", fields={"header": sealed(SMALL)}, board=True)

    def test_link_stat(self):
        # TK-DEC-564. /bin/sh and its target have different inode numbers.
        # Only the link slot is delivered. No target inode is supplied.
        from test_mounted_stat import packed

        setup, _ = self.root_records(NAMES, b"sh", {30})
        item = inode(13, mode=0o120777, size=7, sectors=0, flags=0, links=1,
                     mapping=b"busybox\0".ljust(60, b"!"), uid=1000, gid=1001,
                     times=((-1, 3999999996), (13, 16), (5, 24)))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, 7, 0o777, 1)
        fields = (0x12345678, 13, 0o120777, 1, 1000, 1001, 7, 1024, 0)
        times = (-1, 999999999, 13, 4, 5, 6)
        expected = packed(fields, times)
        self.assertEqual(len(expected), 144)
        setup += self.bind("record-bytes", item) + self.bind("expected-stat", expected)
        setup += f"root-id is {display(root)}\nfile-id is {display(version)}\n"
        self.compare_named_stat(setup, b"sh", 2070, 10, fields, times, expected, mount=b"bin",
                                checks=[
            ("link-query", display(Some((7, b"sh", False, 3)))),
            ("follow-query", display(Some((7, b"sh", True, 3)))),
            ("filesystems ext4 component-request loaded", "None"),
            ("link-delivery number", "Some 0"),
            ("link-delivery bytes", display(Some(expected))),
            ("filesystems ext4 path-stat-fields wrong-query", "None"),
            ("lost number", "None"),
            ("lost bytes", "None"),
        ], extra="""
named is (home, Some (path append 0), 4096)
start-stat is vfs namespace namespace-begin-linked-stat
prepare-stat is vfs namespace namespace-prepare-linked-stat
resolve is vfs namespace namespace-finish-linked-stat
delegate is vfs namespace namespace-stat-delegation
local is (ignored, no-file, mounted)
link-call is start-stat (named, vfs stat boot-lstat-name ())
follow-call is start-stat (named, vfs stat boot-stat-name ())
link-query is delegate (resolve (prepare-stat (link-call, local), 3))
follow-query is delegate (resolve (prepare-stat (follow-call, local), 3))
inspect-stat is filesystems ext4 component-stat
by-link is inspect-stat ((loaded, link-query), (Some file-id, true))
wrong-query is inspect-stat ((loaded, follow-query), (Some file-id, true))
link-data is vfs immutable-file range-path-stat (filesystems ext4 path-stat-fields by-link, stat-access)
link-error is filesystems ext4 path-stat-error (by-link, (errors missing, errors not-directory))
link-record is stage-stat ((link-error, link-data), Some 144)
link-delivery is finish-stat (link-record, vfs stat boot-stat-transfer link-record)
lost is finish-stat (link-record, no-copy)
""")

    def compare_named_stat(self, setup, suffix, sector, kind, fields, times, expected, *,
                           mount=b"disk", checks=(), extra=""):
        from test_boot_stat import STAT

        self.vfs_modules = (FILE, TREE, FLAGS, STAT)
        setup += self.bind("mount", mount) + self.bind("path", b"/" + mount + b"/" + suffix) + MOUNT_TREE
        setup += """
stat-base is vfs open-flags boot-openat-base 4294967295
stat-options is vfs stat boot-linked-stat-at (stat-base, 2304)
stat-begin is vfs namespace namespace-begin-linked-stat ((home, Some (path append 0), 4096), stat-options)
stat-choice is vfs namespace namespace-linked-stat-selection stat-begin
absent : Optional Int is None
ignored is (descriptor is absent, object is absent)
no-file : Optional (Int, Boolean, Int, Int, Int) is None
stat-plan is vfs namespace namespace-prepare-linked-stat (stat-begin, (ignored, no-file, mounted))
resolved is vfs namespace namespace-finish-linked-stat (stat-plan, 3)
delegated is vfs namespace namespace-stat-delegation resolved
expected is (7, wanted, false, 3)
slot-port is ack (slot-done, slot)
walk is filesystems ext4 stat-root (entry, (delegated, Some (expected, root-id)))
""" + SMALL_LOOKUP
        self.compare_headers([
            ("stat-choice descriptor", "None"),
            ("delegated", display(Some((7, suffix, False, 3)))),
            ("inspect-frame child-start", frame(sector, ticket=17)),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 component-delegation loaded", "None"),
            ("stat-error", "None"),
            ("stat-fields", display(Some((fields, times)))),
            ("vfs stat boot-stat-transfer exact-stat", display(Some(expected))),
            ("accepted-stat number", "Some 0"),
            ("accepted-stat bytes", display(Some(expected))),
            ("short-result number", "Some -14"),
            ("short-result bytes", "None"),
            *checks,
        ], setup + f"""
result-stat is filesystems ext4 component-stat ((loaded, delegated), (Some file-id, true))
stat-details is filesystems ext4 path-stat-fields result-stat
stat-access is Some (expected, {kind}, file-id, {fields[0]}, {fields[4]}, {fields[5]})
stat-fields is vfs immutable-file range-path-stat (stat-details, stat-access)
errors is vfs open-flags boot-open-errors (-9)
stat-error is filesystems ext4 path-stat-error (result-stat, (errors missing, errors not-directory))
stage-stat is vfs stat boot-prepare-mounted-stat
finish-stat is vfs stat boot-finish-stat
no-copy : Optional List Int is None
exact-stat is stage-stat ((stat-error, stat-fields), Some 144)
accepted-stat is finish-stat (exact-stat, Some expected-stat)
short-result is finish-stat (stage-stat ((stat-error, stat-fields), Some 143), no-copy)
""" + extra, fields={"header": sealed(SMALL)}, board=True)

    def test_mount_stat(self):
        # TK-DEC-561. The mount itself needs only the root load.
        from test_boot_stat import STAT
        from test_ext4_blocks import FULL_CRC
        from test_ext4_root_load import ROOT_VIEW, request
        from test_mounted_stat import packed

        self.vfs_modules = (ADAPTER, FILE, TREE, FLAGS, STAT)
        row = descriptor(bitmap_crc=crc32c(MEMBERS, SEED), block_crc=FULL_CRC)
        item = inode(links=3, mapping=leaf((0, 1, 20)), uid=1000, gid=1001,
                     times=((-1, 3999999996), (13, 16), (5, 24)))
        fields = (0x12345678, 2, 0o40755, 3, 1000, 1001, 4096, 4096, 8)
        times = (-1, 999999999, 13, 4, 5, 6)
        expected = packed(fields, times)
        self.assertEqual(len(expected), 144)
        setup = (QUEUE + self.bind("desc", row) + self.bind("bits", MEMBERS)
                 + self.bind("item", item) + SCHEDULED + SCHEDULED_SLOT
                 + self.bind("mount", b"disk") + MOUNT_TREE
                 + self.bind("path", b"/disk") + self.bind("child-path", b"/disk/bin")
                 + self.bind("expected-stat", expected))
        self.compare_headers([
            ("slot", request(14, 33024, 256)),
            ("inspect-frame reading-slot", frame(2112, ticket=14)),
            ("transport virtio-block port-phase (ack (slot-done, slot))", "Idle"),
            ("query finished", "None"),
            ("selected", "Some 7"),
            ("mount-of (observation plain)", "Some 7"),
            ("mount-of (observation no-follow)", "Some 7"),
            ("mount-of (observation cwd-stat)", "Some 7"),
            ("vfs namespace namespace-stat-delegation terminal", "None"),
            ("vfs namespace namespace-stat-delegation child", display(Some((7, b"bin", True, 3)))),
            ("mount-of (observation child)", "None"),
            ("attributes", display(Some((fields, times)))),
            ("vfs stat boot-stat-transfer staged", display(Some(expected))),
            ("accepted-stat number", "Some 0"),
            ("accepted-stat bytes", display(Some(expected))),
            ("short-result number", "Some -14"),
            ("short-result bytes", "None"),
            ("stale", "None"),
            ("lost number", "None"),
            ("lost bytes", "None"),
        ], setup + f"""
start-stat is vfs namespace namespace-begin-linked-stat
prepare-stat is vfs namespace namespace-prepare-linked-stat
resolve is vfs namespace namespace-finish-linked-stat
observation is vfs namespace namespace-stat-observation
mount-of is vfs namespace namespace-stat-mount
at is vfs open-flags boot-openat-base
stat-at is vfs stat boot-linked-stat-at
normal is vfs stat boot-stat-name ()
link-options is vfs stat boot-lstat-name ()
absent : Optional Int is None
ignored is (descriptor is absent, object is absent)
no-file : Optional (Int, Boolean, Int, Int, Int) is None
local is (ignored, no-file, mounted)
named is (home, Some (path append 0), 4096)
with-slash is (home, Some (path append 47 append 0), 4096)
below is (home, Some (child-path append 0), 4096)
here is vfs namespace cwd-state (vfs namespace cwd-change (home, path))
plain is resolve (prepare-stat (start-stat (named, normal), local), 3)
no-follow is resolve (prepare-stat (start-stat (named, link-options), local), 3)
child is resolve (prepare-stat (start-stat (below, normal), local), 3)
cwd-start is start-stat ((here, Some zero, 4096), stat-at (at 4294967196, 4096))
cwd-stat is resolve (prepare-stat (cwd-start, local), 3)
mount-start is start-stat (with-slash, stat-at (at 4294967295, 2304))
terminal is resolve (prepare-stat (mount-start, local), 3)
selected is mount-of (observation terminal)
root-id is {display(ROOT_VIEW)}
details is filesystems ext4 mounted-root-stat ((entry, selected), (Some (7, root-id), true))
permission is Some (7, root-id, {fields[0]}, 1000, 1001)
confirm is vfs immutable-file range-root-stat
attributes is confirm (selected, (details, permission))
stale is confirm (mount-of (observation child), (details, permission))
codes is vfs descriptor-arguments descriptor-results ()
errors is vfs open-flags boot-open-errors (codes bad-descriptor)
failure is vfs namespace namespace-linked-stat-error (observation terminal, (errors, codes bad-argument, vfs descriptor-arguments link-loop-error ()))
stage is vfs stat boot-prepare-mounted-stat
finish-stat is vfs stat boot-finish-stat
no-copy : Optional List Int is None
staged is stage ((failure, attributes), Some 144)
accepted-stat is finish-stat (staged, Some expected-stat)
short-result is finish-stat (stage ((failure, attributes), Some 143), no-copy)
lost is finish-stat (staged, no-copy)
""", fields={"header": sealed()}, board=True)

    def test_stat(self):
        # TK-DEC-555. The tenth submission delivers the retained inode.
        # A stat needs neither the file data nor a second inode read.
        from test_boot_stat import STAT

        self.vfs_modules = (*self.vfs_modules, STAT)
        setup, version, fields, times, expected = self.stat_records()
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("inspect-frame child-start", frame(2070, ticket=17)),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("number installed", "Some 4"),
            ("stat-ref", "Some (5, 1)"),
            ("stat-fields", display(Some((fields, times)))),
            ("vfs stat boot-stat-transfer exact-stat", display(Some(expected))),
            ("accepted-stat number", "Some 0"),
            ("accepted-stat bytes", display(Some(expected))),
            ("empty-result number", "Some 0"),
            ("empty-result bytes", display(Some(expected))),
            ("lost-stat number", "None"),
            ("lost-stat bytes", "None"),
            ("short-result number", "Some -14"),
            ("short-result bytes", "None"),
            ("vfs immutable-file range-call-request after-stat", display(Some((version, 0, 7)))),
        ], setup + f"""
stat-fd is vfs descriptor-arguments decode-descriptor 4
stat-slot is vfs descriptors slots-base-reference (committed, stat-fd)
stat-live is vfs immutable-file range-io-reference (file, stat-slot)
stat-source is vfs descriptors slots-seek-source ((committed, limit), (stat-fd, stat-live))
stat-ref is stat-source reference
stat-details is filesystems ext4 open-stat (picked, true)
stat-access is Some (5, file-id, {fields[0]}, {fields[4]}, {fields[5]})
stat-fields is vfs immutable-file range-slot-stat ((file, stat-ref), (stat-details, stat-access))
stage-stat is vfs stat boot-prepare-range-stat
finish-stat is vfs stat boot-finish-stat
no-copy : Optional List Int is None
exact-stat is stage-stat ((stat-source, stat-fields), Some 144)
accepted-stat is finish-stat (exact-stat, Some expected-stat)
lost-stat is finish-stat (exact-stat, no-copy)
short-result is finish-stat (stage-stat ((stat-source, stat-fields), Some 143), no-copy)
stat-base is vfs open-flags boot-openat-base 4
stat-options is vfs stat boot-linked-stat-at (stat-base, 4096)
empty-start is vfs namespace namespace-begin-linked-stat ((home, Some zero, 4096), stat-options)
empty-choice is vfs namespace namespace-linked-stat-selection empty-start
empty-source is vfs descriptors slots-io-source ((committed, limit), (empty-choice descriptor, stat-live))
empty-fields is vfs immutable-file range-slot-stat ((file, empty-source reference), (stat-details, stat-access))
empty-stat is vfs stat boot-prepare-range-stat-at ((empty-choice, empty-source), (empty-fields, Some 144))
empty-result is finish-stat (empty-stat, Some expected-stat)
read-after-stat is (reference is stat-ref, offset is absent, count is 7)
after-stat is vfs immutable-file range-call (file, (read-after-stat, Some 7))
""", fields={"header": sealed(SMALL)}, board=True)

    def test_sparse_seek(self):
        # With no extra cached data the unwritten first block and
        # unmapped second block precede five bytes of initialized data.
        mapping = leaf((0, 0x8001, 27), (2, 1, 30))
        setup, version = self.file_records(2053, mapping, {27, 30}, NAME, None)
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL + SPARSE_READ
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("inspect-frame child-start", frame(2070, ticket=17)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            ("intervals", display(Some((5, version, [(2048, 2053)])))),
            ("value hole-answer", "Some 1"),
            ("value data-answer", "Some 2048"),
            ("observed", "Some (5, 1)"),
            ("initial-window", display(Some((5, version, 2048, 5)))),
            ("allocation", plan(18, 3)),
            ("inspect-frame check-start", frame(2054, ticket=18)),
            ("before-last file-map-pair", plan(18, 3)),
            ("content", plan(19, 30)),
            ("inspect-frame data-start", frame(2108, ticket=19)),
            ("inspect-frame data-half", frame(2109, ticket=19)),
            ("piece waiting-content", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("feedback", display((Some((5, 2048, 5)), Some((version, 2048, b"abcde")), None))),
            ("offered", display(Some(b"abcde"))),
            ("value rejected", "None"),
            ("provider retry", display(Some((5, version, 2048, 5)))),
            ("file-request retry-load", plan(20, 3)),
            ("value published", "Some 5"),
            ("provider end", "None"),
            ("value eof", "Some 0"),
        ], setup + FILE_BLOCK + PUBLISH_READ, fields={"header": sealed(SMALL)}, board=True)

    def test_positional(self):
        self.compare_two_blocks(seek=False)

    def test_seek(self):
        self.compare_two_blocks(seek=True)

    def compare_two_blocks(self, *, seek):
        setup, version = self.small_records(two_blocks=True)
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL
        setup += self.bind("edge", b"XYZ") + self.bind("greeting", b"HELLO")
        setup += self.bind("copied", b"XYZHELL")
        setup += SEEK_READ if seek else POSITIONAL_READ
        setup += FILE_LOADER + """
requested is read-window ((picked, initial-window), (18, 24, 1024))
""" + first_block(11) + """
edge-sector is (pad8 select-index (0 .. 509)) concat edge
data-done is transfer (data-half, receipts (14, edge-sector))
""" + FIRST_DELIVERY + COLLECT + SECOND_BLOCK
        # A sequential transfer leaves just the final O. A positional
        # transfer leaves the whole file available from the beginning.
        start, length = (1028, 1) if seek else (0, 7)
        position = [("seek-value", "Some 1021"), ("observed", "Some (5, 1)")] if seek else []
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
            *position,
            ("needed planned", display(Some((version, 1021, 7)))),
            ("initial-window", display(Some((5, version, 1021, 7)))),
            ("allocation", plan(18, 3)),
            ("content", plan(19, 30)),
            ("before-last file-map-pair", plan(18, 3)),
            ("piece received", display(Some((version, 1021, b"XYZ")))),
            ("feedback", display((Some((5, 1021, 7)), Some((version, 1021, b"XYZ")),
                                  Some((version, 1024, 4))))),
            ("provider ready", "None"),
            ("offered", "None"),
            ("another-map", plan(20, 3)),
            ("inspect-frame another-start", frame(2054, ticket=20)),
            ("file-request map-wait", plan(20, 3)),
            ("another-block", plan(21, 27)),
            ("inspect-frame next-start", frame(2102, ticket=21)),
            ("inspect-frame next-half", frame(2103, ticket=21)),
            ("piece next-wait", "None"),
            ("answer", display((Some((5, 1021, 7)), Some((version, 1024, b"HELL")), None))),
            ("vfs immutable-file range-call-transfer (advance-range (joined, file-reply first-step))", "None"),
            ("filesystems ext4 file-load-phase finished-load", "FileLoadComplete"),
            ("transport virtio-block port-phase returned-port", "Idle"),
            ("combined", display(Some(b"XYZHELL"))),
            ("value published", "Some 7"),
            ("needed again", display(Some((version, start, length)))),
            ("provider again", display(Some((5, version, start, length)))),
            ("file-request (next-load (first-step, provider again))", "None"),
            ("file-request (next-load (last-step, provider again))", plan(22, 3)),
        ], setup, fields={"header": sealed(SMALL)}, board=True)


if __name__ == "__main__":
    unittest.main()
