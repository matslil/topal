"""TK-EXT4-OPEN-001. Follow one synthetic Q35 queue through a descriptor."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_crc32c import crc32c
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import ONES, SMALL, USED, marked
from test_ext4_descriptor import SEED
from test_ext4_descent import directory
from test_ext4_directory import entries, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_file import plan
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_lookup import MEMBERS
from test_ext4_open import EXCHANGE, MOUNT_PROPOSAL, MOUNT_REQUEST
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
DELEGATED = "codes is vfs descriptor-arguments descriptor-results ()\n" + INHERIT + f"""
absent : Optional Int is None
proposal is vfs descriptors slots-open-path ((original, Some 32768), (true, false))
opening is vfs descriptors slots-opening proposal
suffix : List Int is {display(NAME)}
delegated is Some (7, Some suffix, 5, false, false, true, 0)
"""
START_OPEN = """
expected is (7, Some wanted, 5, false, false, true, 0)
slot-port is ack (slot-done, slot)
walk is filesystems ext4 open-root (entry, (delegated, Some (expected, root-id)))
"""
INSTALL = """
picked is filesystems ext4 component-open (loaded, Some (expected, file-id))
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

READ_COMMAND = """
fd is vfs descriptor-arguments read-descriptor arguments
current is vfs descriptors slots-base-reference (committed, fd)
observed is vfs immutable-file range-io-reference (file, current)
io-source is vfs descriptors slots-io-source ((committed, limit), (fd, observed))
operation is vfs descriptor-arguments descriptor-read (arguments, (origins, io-source))
command is vfs descriptor-arguments descriptor-read-request operation
invoke is vfs immutable-file range-call
needed is vfs immutable-file range-call-request
"""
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
SMALL_COMPONENT = "\nlookup is filesystems ext4 component-load (walk, (15, 18, 1024))" + ROOT_PAGE + """
child is ask-component searched
child-start is begin (ack (page-done, page), child)
child-done is transfer (child-start, receipts (10, record-bytes concat ones7))
loaded is resume (searched, report (child-done, child))
backing is filesystems ext4 open-backing
"""

# TK-DEC-544. Only the access decision is new at the boundary. The
# loader carries the original request, ticket interval and capacity.
CHILD_COMPONENT = "\nlookup is filesystems ext4 component-load (walk, (15, 21, 1024))" + ROOT_PAGE + """
folder is ask-component searched
folder-start is begin (ack (page-done, page), folder)
folder-done is transfer (folder-start, receipts (10, folder-bytes concat ones7))
parent is resume (searched, report (folder-done, folder))
in-folder is filesystems ext4 component-descend (parent, Some (expected, folder-id))
child-mask is ask-component in-folder
map-start is begin (ack (folder-done, folder), child-mask)
map-half is transfer (map-start, receipts (11, first-mask))
map-first is report (map-half, child-mask)
map-full is transfer (map-half, receipts (12, ones8))
map-last is report (map-full, child-mask)
map-reports is empty-reports append (map-first waiting, map-first delivered) append (map-last waiting, map-last delivered)
map-pair is map-reports fold (in-folder, child-mask) { (state, selection), (busy, reply) } (resume (state, (waiting is busy, delivered is reply)), ask-component state)
in-page is after-pair map-pair
child-page is ask-component in-page
list-start is begin (ack (map-full, child-mask), child-page)
list-first is folder-head concat (pad8 select-index (64 .. 512))
list-last is (pad8 select-index (0 .. 500)) concat folder-tail
list-half is transfer (list-start, receipts (13, list-first))
page-first is report (list-half, child-page)
list-done is transfer (list-half, receipts (14, list-last))
page-last is report (list-done, child-page)
page-reports is empty-reports append (page-first waiting, page-first delivered) append (page-last waiting, page-last delivered)
page-pair is page-reports fold (in-page, child-page) { (state, selection), (busy, reply) } (resume (state, (waiting is busy, delivered is reply)), ask-component state)
in-slot is after-pair page-pair
child is ask-component in-slot
child-start is begin (ack (list-done, child-page), child)
child-done is transfer (child-start, receipts (15, record-bytes concat ones7))
loaded is resume (in-slot, report (child-done, child))
verified is filesystems ext4 component-target loaded
retained is filesystems ext4 component-delegation
backing is filesystems ext4 open-backing
"""

FILE_LOADER = """
provider is vfs immutable-file range-provider-request
initial-window is provider planned
read-window is filesystems ext4 open-file-load
file-request is filesystems ext4 file-load-request
file-return is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
"""


def first_block(submission):
    return f"""
allocation is file-request requested
check-start is begin (ack (child-done, child), allocation)
check-half is transfer (check-start, receipts ({submission}, first-mask))
part-map is report (check-half, allocation)
check-done is transfer (check-half, receipts ({submission + 1}, ones8))
checked-map is report (check-done, allocation)
file-maps is empty-reports append (part-map waiting, part-map delivered) append (checked-map waiting, checked-map delivered)
file-map-pair is file-maps fold (requested, allocation) {{ (state, selection), (busy, reply) }} (file-return (state, (waiting is busy, delivered is reply)), file-request state)
allocated is after-pair file-map-pair
content is file-request allocated
data-start is begin (ack (check-done, allocation), content)
first-sector is lead concat (pad8 select-index (9 .. 512))
data-half is transfer (data-start, receipts ({submission + 2}, first-sector))
pending is report (data-half, content)
waiting-content is file-return (allocated, pending)
"""


FIRST_DELIVERY = """
data-report is report (data-done, content)
received is file-return (waiting-content, data-report)
final-port is ack (data-done, content)
"""

FILE_BLOCK = (
    FILE_LOADER
    + "requested is read-window ((picked, initial-window), (18, 20, 1024))"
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

PUBLISH_READ = COLLECT + f"""copied : List Int is {display(b"abcde")}
different : List Int is {display(b"abcdX")}
wrong is confirm (ready, Some different)
rejected is publish (wrong, decide (operation, outcome wrong))
retry is invoke (current-file rejected, (command, Some 5))
correct is confirm (ready, Some copied)
published is publish (correct, decide (operation, outcome correct))
end is invoke (current-file published, (command, absent))
no-copy : Optional List Int is None
empty-read is confirm (end, no-copy)
eof is publish (empty-read, decide (operation, outcome empty-read))
"""

# The first block ends in XYZ. Its successor starts with HELLO, but
# the request ends before O. Use the actual VFS acknowledgement to
# select the next allocation. Keep the port returned after submission 14.
SECOND_BLOCK = """
another-map is file-request assembled
map-start is begin (final-port, another-map)
map-prefix is transfer (map-start, receipts (15, first-mask))
map-wait is file-return (assembled, report (map-prefix, another-map))
map-full is transfer (map-prefix, receipts (16, ones8))
second-run is file-return (map-wait, report (map-full, another-map))
another-block is file-request second-run
next-start is begin (ack (map-full, another-map), another-block)
next-sector is greeting concat (pad8 select-index (5 .. 512))
next-half is transfer (next-start, receipts (17, next-sector))
next-wait is file-return (second-run, report (next-half, another-block))
next-done is transfer (next-half, receipts (18, pad8))
last-part is file-return (next-wait, report (next-done, another-block))
returned-port is ack (next-done, another-block)
joined is propose-range (ready, piece last-part)
answer is range-feedback joined
last-step is collect-file (last-part, answer)
finished-load is after-collect last-step
entire is advance-range (joined, file-reply last-step)
combined is vfs immutable-file range-call-transfer entire
correct is confirm (entire, Some copied)
published is publish (correct, decide (operation, outcome correct))
sequential is vfs descriptor-arguments decode-read (4, 0, 7, absent)
ordinary is vfs descriptor-arguments descriptor-read (sequential, (origins, io-source))
following is vfs descriptor-arguments descriptor-read-request ordinary
again is invoke (current-file published, (following, Some 7))
"""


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
    vfs_modules = (ADAPTER, TABLE, FILE)

    def request(self):
        return DELEGATED

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *self.vfs_modules],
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

    def bind_inode(self, name, data):
        # Keep the independent 256-byte record, including both checksum
        # halves and the final sentinel. Reuse the caller's zero padding
        # only for verified empty intervals between the populated fields.
        self.assertEqual(len(data), 256)
        bindings, parts = [], []
        previous = 0
        for start, end in ((0, 8), (26, 36), (40, 76), (100, 104), (124, 132), (255, 256)):
            if previous < start:
                count = start - previous
                self.assertEqual(data[previous:start], bytes(count))
                parts.append(f"(pad7 select-index (0 .. {count}))")
            parts.append(self.bind_bytes(f"{name}p{start}", data[start:end], bindings))
            previous = end
        bindings.append(f"{name} is " + " concat ".join(parts))
        return "\n".join(bindings) + "\n"

    def small_records(self, *, two_blocks=False, suffix=NAME, directory_blocks=()):
        file_blocks = {27, 30} if two_blocks else {30}
        self.assertTrue(file_blocks.isdisjoint(directory_blocks))
        used = marked(USED.union(file_blocks, directory_blocks))
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=crc32c(MEMBERS, SEED),
                         block_crc=crc32c(used, SEED), width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        length = 1029 if two_blocks else 5
        mapping = leaf((0, 1, 30), (1, 1, 27)) if two_blocks else leaf((0, 1, 30))
        data = inode(13, mode=0o100644, size=length, mapping=mapping, sectors=4 if two_blocks else 2)
        page = sealed_leaf(entries())
        self.assertEqual(page[64:-12], bytes(1024 - 76))
        root = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, length, 0o644, 2)
        # SCHEDULED takes 64 bytes for the front of the sector. The
        # 32-byte descriptor ends before the contrasting padding.
        setup = (QUEUE + self.bind("desc", row + bytes([255]) * 32)
                 + self.bind("bits", MEMBERS) + self.bind_inode("item", item)
                 + SCHEDULED + SCHEDULED_SLOT + ONES
                 + self.bind("wanted", suffix) + self.bind("prefix", used)
                 + self.bind("head-bytes", page[:64]) + self.bind("tail-bytes", page[-12:])
                 + self.bind_inode("record-bytes", data) + self.bind("lead", b"abcdeTAIL")
                 + f"root-id is {display(root)}\nfile-id is {display(version)}\n")
        return setup, version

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
            ("value published", "Some 5"),
            ("needed end", "None"),
            ("provider end", "None"),
            ("value eof", "Some 0"),
        ], setup + FILE_BLOCK + PUBLISH_READ, fields={"header": sealed(SMALL)}, board=True)


class Ext4QueuePath(Ext4QueueFile):
    """Run both geometries with the delegation produced by the namespace."""

    vfs_modules = (*Ext4QueueFile.vfs_modules, TREE, FLAGS)

    def request(self, path=b"/disk/shell"):
        return self.bind("mount", b"disk") + self.bind("path", path) + MOUNT

    def test_child_read(self):
        suffix = b"bin//shell"
        delegation = display(Some((7, Some(suffix), 5, False, False, True, 0)))
        setup, version = self.small_records(suffix=suffix, directory_blocks=(27,))
        folder = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        view = (*REGION[:4], 11, GENERATION, 1024, 0o755, 2)
        page = directory()
        self.assertEqual(page[64:-12], bytes(1024 - 76))
        setup += (self.bind_inode("folder-bytes", folder) + self.bind("folder-head", page[:64])
                  + self.bind("folder-tail", page[-12:]) + f"folder-id is {display(view)}\n")
        setup += self.request(b"/disk/bin//shell") + START_OPEN + CHILD_COMPONENT + INSTALL
        setup += READ + FILE_LOADER + """
requested is read-window ((picked, initial-window), (21, 23, 1024))
""" + first_block(16) + """
data-done is transfer (data-half, receipts (19, pad8))
""" + FIRST_DELIVERY + PUBLISH_READ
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
            ("piece waiting-content", "None"),
            ("transport virtio-block port-phase final-port", "Idle"),
            ("filesystems ext4 file-load-phase assembled", "FileLoadComplete"),
            ("offered", display(Some(b"abcde"))),
            ("value rejected", "None"),
            ("needed retry", display(Some((version, 0, 5)))),
            ("provider retry", display(Some((5, version, 0, 5)))),
            ("value published", "Some 5"),
            ("provider end", "None"),
            ("value eof", "Some 0"),
        ], setup, fields={"header": sealed(SMALL)}, board=True)

    def test_positional(self):
        setup, version = self.small_records(two_blocks=True)
        setup += self.request() + START_OPEN + SMALL_COMPONENT + INSTALL
        setup += self.bind("edge", b"XYZ") + self.bind("greeting", b"HELLO")
        setup += self.bind("copied", b"XYZHELL") + """
arguments is vfs descriptor-arguments decode-read (4, 0, 7, Some 1021)
""" + READ_COMMAND + """
planned is invoke (file, (command, Some 7))
""" + FILE_LOADER + """
requested is read-window ((picked, initial-window), (18, 22, 1024))
""" + first_block(11) + """
edge-sector is (pad8 select-index (0 .. 509)) concat edge
data-done is transfer (data-half, receipts (14, edge-sector))
""" + FIRST_DELIVERY + COLLECT + SECOND_BLOCK
        self.compare_headers([
            ("delegated", display(DELEGATION)),
            ("number installed", "Some 4"),
            ("installed-reference", "Some (5, 1)"),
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
            ("inspect-frame map-start", frame(2054, ticket=20)),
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
            ("needed again", display(Some((version, 0, 7)))),
            ("provider again", display(Some((5, version, 0, 7)))),
        ], setup, fields={"header": sealed(SMALL)}, board=True)


if __name__ == "__main__":
    unittest.main()
