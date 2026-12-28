"""TK-DEC-816 to 822, 833 to 837 and 841 to 844. Check synthetic mount and file grants."""

import unittest

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC, crc32c
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, HEADER, HeaderComparison
from test_ext4_blocks import ONES, SMALL, USED, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_prepare import CLEAN
from test_ext4_tree import TREE, index
from test_gpt import GPT
from test_q35_startup import READER, transfer
from test_q35_storage import BUDGET, DISK, INTERRUPT, NOTICE_SITE, READY, SESSION, STORAGE
from test_q35_storage_scan import ORDERS, REPLACED, VOLUME
from test_virtio_config import CONFIG
from test_virtio_message import expected as frame
from test_virtio_pci import LAYOUT, PCI, SETUP


ROOT = (*VOLUME[:4], 2, GENERATION, 1024, 0o755, 2)
MEMBER = (*VOLUME[:4], 13, GENERATION, 5, 0o755, 2)
BLOCKS = marked(USED | {26})
INODES = marked({2, 8, 9, 13, 64})
MODULES = [BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT, EXT4, DIRECTORY, EXTENTS]
STARTUP_ROOT = BOARD.parents[1] / "startup/root.t"
STARTUP = "use library startup (version is v0.1)\n"
# One installed 1024-byte request. Confirm construction, observe
# suppressed notification and confirm the queue signal. Supply the final
# status separately so success and I/O error have the same prefix.
INSTALLED_BLOCK = """
empty-data : List Int is Empty
steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 28))
returns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 5))
needs is transport virtio-block reader-buffers (reader, 9)
buffers is transport virtio-block buffer-supply (installation, (needs, 34, 35))
started is transport virtio-block reader-begin (reader, buffers)
action is transport virtio-block reader-work
confirm is transport virtio-block reader-confirm
posted is steps fold started { state, n } confirm (state, (installation, action (state, installation), true))
flags is transport virtio-block reader-notice (posted, installation)
sent is transport virtio-block reader-resolve (posted, (installation, flags, empty-data append 1 append 0, true))
signal-step is transport virtio-block reader-collection (sent, installation)
signalled is transport virtio-block reader-signalled (sent, (installation, signal-step, Some (true, false)))
step-read : Function is { state, observed, data } transport virtio-block reader-collected (state, (observed, transport virtio-block reader-collection (state, observed), data, true))
visible is step-read (signalled, installation, empty-data)
indexed is step-read (visible, installation, empty-data append 1 append 0)
head is step-read (indexed, installation, pad1)
length is step-read (head, installation, empty-data append 1 append 4 append 0 append 0)
before-copy is returns fold length { state, n } step-read (state, installation, empty-data)
take is transport virtio-block installed-handoff
pending is take (before-copy, access)
held is take (step-read (before-copy, installation, payload append 0), access)
failed is take (step-read (before-copy, installation, payload append 1), access)
after : Function is { (state, reply) } state
channel : Function is { (state, reply) } transport virtio-block handoff-port reply
phase is transport virtio-block port-phase
"""
ORDERED = NOTICE_SITE + """
tag is (7, 3, 42, 1)
""" + INTERRUPT + READER + """
request is transport virtio-block notice-request
signal is transport virtio-block signal-request
phase is transport virtio-block port-phase
steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
wide-steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 28))
returns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 5))
no-value : List Int is Empty
port0 is fresh
lookup0 is issued
accept-lookup is filesystems ext4 root-issue-return
release is filesystems ext4 root-issue-result
"""


class Q35MountRenewal(HeaderComparison):
    show_stages = True

    def prepared(self, *, stop=63, blocks=BLOCKS):
        # Identity, GPT handoff and completed metadata reads are inputs.
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=crc32c(INODES, SEED),
                         block_crc=crc32c(blocks, SEED), width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        setup = (SETUP + LAYOUT + READY + REPLACED + HEADER
                 + self.header("header", sealed(SMALL | CLEAN))
                 + self.bind("desc", row) + self.bind("bits", INODES) + self.bind("item", item)
                 + self.bind("serial", b"topal-root") + self.bind("name", b"hello"))
        setup += f"""
assigned is board q35-storage reserve-startup (storage, (supply, 4, {stop - 59}, 1024))
answer is Some ({SESSION}, {BUDGET}, (7, 3, 55, serial))
scan is board q35-storage begin-scan ((assigned, storage), answer)
handed is Some (({DISK}, 1, (7, 3, 6144, 4096)), (56, 59, {stop}, 1024))
volume is board q35-storage scan-volume ((scan, storage), handed)
current is board q35-storage current-volume
previous is (volume, storage)
selected is current previous
facts is {VOLUME}
begin-root is filesystems ext4 prepare-selected-root selected
accept is filesystems ext4 root-preparation-return
row is accept (begin-root, (waiting is false, delivered is Some (facts, 59, 1024, 1024, header)))
bitmap is accept (row, (waiting is false, delivered is Some (facts, 60, 2048, 32, desc)))
slot is accept (bitmap, (waiting is false, delivered is Some (facts, 61, 4096, 8, bits)))
done is accept (slot, (waiting is false, delivered is Some (facts, 62, 8448, 256, item)))
session is filesystems ext4 root-session ((done, selected), 7)
budget is filesystems ext4 root-session-grant
"""
        return setup

    def mount(self, count):
        return self.prepared() + f"""other is drivers block-tickets reserve-on-device (remaining assigned, Some (7, 3, 63, 65, 90))

need is (65, 90, {count})
prior-owner is (session, (7, current previous))
proposal is filesystems ext4 root-session-reservation (prior-owner, need)
reservation is board q35-storage reserve-volume (previous, (other remaining, proposal))
allocation is board q35-storage volume-reservation reservation
successor is board q35-storage reserved-volume reservation
renew is filesystems ext4 root-session-renew
receipt is (need, allocation receipt)
renewed is renew (prior-owner, receipt)
lost is renew ((session, (7, current (volume, swapped))), receipt)
active-volume is (successor, storage)
replacement is current active-volume
intent is (7, Some name, 1, false, false, true, 3)
permit is Some (intent, {ROOT})
authorization is (Some intent, permit)
issue is filesystems ext4 root-session-open
issued is issue ((renewed, replacement, 65, {65+count}), authorization)
query is filesystems ext4 root-issue-request
access is board q35-storage volume-access
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
"""

    def compare_mount(self, setup, checks, *, tree=False, startup=False, stop=63):
        controls = [
            ("checksums crc32 crc32 (0, zero)", "Some 3523407757"),
            ("checksums crc32c crc32c (0, zero)", "Some 0"),
            ("drivers gpt discovery-tickets (512, 4)", "Some 3"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None"),
            ("selected", display(Some((VOLUME, 59, stop, 1024)))),
            ("budget (session, (7, selected))", f"Some (63, {stop}, 1024)"),
        ]
        modules = MODULES.copy()
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS
        if tree:
            modules.append(TREE)
            controls.append(("filesystems ext4-tree tree-request empty-tree", "None"))
        if startup:
            modules.append(STARTUP_ROOT)
            libraries += STARTUP
        calls, expected = zip(*controls, *checks, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(
            body, libraries + TRANSPORT, [*modules, VIRTIO, CONFIG, PCI],
            "(" + ", ".join(expected) + ")", check_file=True, separate_libraries=startup,
        )

    def test_confirmed_lookup(self):
        # TK-DEC-832 and TK-DEC-833. Keep the latest cursor and
        # renew only the volume retained by the filesystem plan.
        setup = self.prepared() + ORDERS + f"""
shared is consume-prefix ((begin-orders assigned, storage), Some (7, 3, 63, 65, 90))
other is outcome shared
plan-more is filesystems ext4 root-renewal
order-for is filesystems ext4 root-renewal-order
renewal is plan-more ((session, (7, selected), 4), other remaining)
order is order-for renewal
reference is drivers block-tickets reserve-on-device (order request)
reserve-plan is startup root submit-renewal
chosen is reserve-plan ((shared, volume, storage), renewal)
reservation is allocation-of chosen
refusal is allocation-of (reserve-plan ((shared, volume, swapped), renewal))
competing is consume-prefix ((shared, storage), Some (7, 3, 65, 67, 90))
delayed is allocation-of (reserve-plan ((competing, volume, storage), renewal))
following is consume-prefix ((chosen, storage), Some (7, 3, 69, 71, 90))
confirm is board q35-storage volume-renewal-report
allocation is confirm (reservation, storage)
unavailable is confirm (reservation, swapped)
stale-order is (previous is selected, request is (allocation remaining, Some (7, 3, 69, 71, 90)))
latest is submit ((following, volume, storage), stale-order)
after-confirmation is outcome latest
unused is confirm (refusal, storage)
delayed-reply is confirm (delayed, storage)
finish is filesystems ext4 root-renewal-session
renewed is finish ((renewal, 7), allocation)
withdrawn is finish ((renewal, 7), unavailable)
declined is finish ((renewal, 7), unused)
successor is replacement reservation
active-volume is (successor, storage)
renewed-selection is current active-volume
intent is (7, Some name, 1, false, false, true, 3)
authorization is (Some intent, Some (intent, {ROOT}))
issue is filesystems ext4 root-renewal-open
issued is issue ((renewal, 7, allocation), authorization)
lost is issue ((renewal, 7, unavailable), authorization)
outdated is issue ((renewal, 7, delayed-reply), authorization)
query is filesystems ext4 root-issue-request
request is query (issued, (7, renewed-selection))
admit is startup root lookup-access
access is admit (active-volume, (issued, 7))
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader (fresh, access)
review is startup root recheck-lookup
pending is (reader, access)
check-now is (successor, storage, issued, 7)
changed is (successor, swapped, issued, 7)
absent is admit (previous, (issued, 7))
unrelated is review ((reader, absent), changed)
kept is review ((unrelated, access), check-now)
cancelled is review ((kept, access), changed)
restored is review ((cancelled, access), check-now)
answer-of is transport virtio-block reader-result
who is (7, 3, 65)
exhausted is filesystems ext4 root-issue-session issued
next-plan is plan-more ((exhausted, (7, renewed-selection), 4), after-confirmation remaining)
next-order is order-for next-plan
wrong-volume is reserve-plan ((latest, volume, storage), next-plan)
wrong-result is confirm (allocation-of wrong-volume, storage)
correct-volume is reserve-plan ((wrong-volume, successor, storage), next-plan)
correct-result is confirm (allocation-of correct-volume, storage)
next-session is finish ((next-plan, 7), correct-result)
"""
        expected = "((7, 3, 69, 90), Some (7, 3, 65, 69, 90))"
        selected = Some((VOLUME, (65, 3072, 1024, 1024)))
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        self.compare_mount(setup, [
            ("order previous", display(Some((VOLUME, 59, 63, 1024)))),
            ("order request", "((7, 3, 65, 90), Some (7, 3, 65, 69, 90))"),
            ("(reference remaining, reference receipt)", expected),
            ("(allocation remaining, allocation receipt)", expected),
            ("unused remaining", "(7, 3, 65, 90)"),
            ("delayed-reply remaining", "(7, 3, 67, 90)"),
            ("delayed-reply receipt", "None"),
            ("query (outdated, (7, renewed-selection))", "None"),
            ("budget (filesystems ext4 root-issue-session outdated, (7, selected))", "Some (63, 63, 1024)"),
            ("unavailable remaining", "(7, 3, 69, 90)"),
            ("after-confirmation remaining", "(7, 3, 71, 90)"),
            ("after-confirmation receipt", "None"),
            ("budget (declined, (7, selected))", "Some (63, 63, 1024)"),
            ("budget (withdrawn, (7, selected))", "Some (63, 63, 1024)"),
            ("budget (withdrawn, (7, renewed-selection))", "None"),
            ("query (lost, (7, renewed-selection))", "None"),
            ("budget (filesystems ext4 root-issue-session lost, (7, selected))", "Some (63, 63, 1024)"),
            ("budget (renewed, (7, selected))", "None"),
            ("budget (renewed, (7, renewed-selection))", "Some (65, 69, 1024)"),
            ("budget (filesystems ext4 root-issue-session issued, (7, renewed-selection))", "Some (69, 69, 1024)"),
            ("request", display(selected)),
            ("access", display((installed, selected))),
            ("admit (previous, (issued, 7))", "(None, None)"),
            ("admit (active-volume, (issued, 8))", "(None, None)"),
            ("admit ((successor, swapped), (issued, 7))", "(None, None)"),
            ("admit (active-volume, (outdated, 7))", "(None, None)"),
            ("transport virtio-block reader-frame reader", frame(6150, 2, ticket=65)),
            ("transport virtio-block reader-frame kept", frame(6150, 2, ticket=65)),
            ("answer-of (review (pending, (successor, storage, issued, 8)), who)", "CancelledRead"),
            ("answer-of (review (pending, (volume, storage, issued, 7)), who)", "CancelledRead"),
            ("answer-of (review (pending, (successor, storage, outdated, 7)), who)", "CancelledRead"),
            ("answer-of (cancelled, who)", "CancelledRead"),
            ("answer-of (restored, who)", "CancelledRead"),
            ("transport virtio-block reader-frame restored", "None"),
            ("next-order previous", display(Some((VOLUME, 65, 69, 1024)))),
            ("next-order request", "((7, 3, 71, 90), Some (7, 3, 71, 75, 90))"),
            ("wrong-result remaining", "(7, 3, 71, 90)"),
            ("wrong-result receipt", "None"),
            ("wrong-result replacement", "None"),
            ("correct-result remaining", "(7, 3, 75, 90)"),
            ("correct-result receipt", "Some (7, 3, 71, 75, 90)"),
            ("budget (next-session, (7, correct-result replacement))", "Some (71, 75, 1024)"),
            ("budget (next-session, (7, renewed-selection))", "None"),
        ], startup=True)

    def test_file_order(self):
        # TK-DEC-835. File and mount start together. The directory renews
        # before the file asks for a range crossing two initialized blocks.
        blocks = marked(USED | {26, 27})
        page = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(13, b"hello", 1, 988))
        target = inode(13, mode=0o100755, size=2048, sectors=4, mapping=leaf((0, 2, 26)))
        version = (*MEMBER[:6], 2048, *MEMBER[7:])
        setup = (self.prepared(stop=71, blocks=blocks) + ORDERS + ONES
                 + self.bind("used", blocks) + DirectoryComparison.bind_block(self, "page", page)
                 + self.bind("member", target) + self.bind("prefix", b"first") + f"""
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
mask is used concat (ones9 select-index (8 .. 1024))
data is prefix concat (pad9 select-index (5 .. 1024))
intent is (7, Some name, 1, false, false, true, 3)
authorization is (Some intent, Some (intent, {ROOT}))
live is (7, selected)
opening is filesystems ext4 root-session-open ((session, selected, 63, 69), authorization)
reported is filesystems ext4 root-issue-return
directory is reported ((opening, live), (waiting is false, delivered is Some (facts, 63, 3072, 1024, mask)))
entry is reported ((directory, live), (waiting is false, delivered is Some (facts, 64, 25600, 1024, page)))
allocated is reported ((entry, live), (waiting is false, delivered is Some (facts, 65, 4096, 8, bits)))
opened is reported ((allocated, live), (waiting is false, delivered is Some (facts, 66, 11264, 256, member)))
view is {version}
file is filesystems ext4 root-issue-file ((opened, 7, selected), Some (intent, view))
start is filesystems ext4 root-file-read ((file, live), Some (1, view, 0, 5))
file-return is filesystems ext4 root-read-return
located is file-return ((start, live), (waiting is false, delivered is Some (facts, 67, 3072, 1024, mask)))
offered is file-return ((located, live), (waiting is false, delivered is Some (facts, 68, 26624, 1024, data)))
piece is filesystems ext4 root-read-piece (offered, live)
no-tail : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
collected is filesystems ext4 root-read-collect ((offered, live), (Some (1, 0, 5), piece, no-tail))
window is Some (1, view, 1020, 10)
orders is begin-orders assigned
original is outcome orders
directory-owner is filesystems ext4 root-issue-session opened
renewal is filesystems ext4 root-renewal ((directory-owner, live, 4), original remaining)
advanced is startup root submit-renewal ((orders, volume, storage), renewal)
confirm is board q35-storage volume-renewal-report
root-allocation is allocation-of advanced
root-report is confirm (root-allocation, storage)
root-volume is replacement root-allocation
renewed is filesystems ext4 root-renewal-session ((renewal, 7), root-report)
available-now is outcome advanced
plan-file is filesystems ext4 root-file-renewal ((collected, live), (window, available-now remaining))
order is filesystems ext4 root-file-renewal-order plan-file
reference is drivers block-tickets reserve-on-device (order request)
submit-file is startup root submit-file-renewal
wrong is submit-file ((advanced, root-volume, storage), plan-file)
declined is outcome wrong
accepted is submit-file ((wrong, volume, storage), plan-file)
reservation is allocation-of accepted
allocation is confirm (reservation, storage)
destination is replacement reservation
reading is filesystems ext4 root-renewal-read ((plan-file, 7), allocation)
admit is startup root file-access
access is admit ((destination, storage), (reading, 7))
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader (fresh, access)
""")
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        request = Some((VOLUME, (75, 3072, 1024, 1024)))
        self.compare_mount(setup, [
            ("piece", display(Some((version, 0, b"first")))),
            ("filesystems ext4 root-collection-budget ((collected, live), window)", "Some (1, 69, 69, 1024, 4)"),
            ("budget (directory-owner, live)", "Some (69, 71, 1024)"),
            ("root-report replacement", display(Some((VOLUME, 71, 75, 1024)))),
            ("order previous", display(Some((VOLUME, 59, 71, 1024)))),
            ("order request", "((7, 3, 75, 90), Some (7, 3, 75, 79, 90))"),
            ("declined remaining", "(7, 3, 75, 90)"),
            ("declined receipt", "None"),
            ("(reference remaining, reference receipt)", "((7, 3, 79, 90), Some (7, 3, 75, 79, 90))"),
            ("allocation receipt", "Some (7, 3, 75, 79, 90)"),
            ("allocation remaining", "(7, 3, 79, 90)"),
            ("allocation replacement", display(Some((VOLUME, 75, 79, 1024)))),
            ("budget (renewed, (7, root-report replacement))", "Some (71, 75, 1024)"),
            ("budget (renewed, (7, allocation replacement))", "None"),
            ("access", display((installed, request))),
            ("admit (previous, (reading, 7))", "(None, None)"),
            ("admit ((root-volume, storage), (reading, 7))", "(None, None)"),
            ("admit ((destination, storage), (reading, 8))", "(None, None)"),
            ("admit ((destination, swapped), (reading, 7))", "(None, None)"),
            ("transport virtio-block reader-frame reader", frame(6150, 2, ticket=75)),
        ], startup=True, tree=True, stop=71)

    def open_member(self, blocks, target):
        # Supply the four completed directory records and file permission.
        page = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(13, b"hello", 1, 988))
        return (self.prepared(stop=73, blocks=blocks) + ONES
                + self.bind("used", blocks) + self.bind("member", target)
                + DirectoryComparison.bind_block(self, "page", page) + f"""
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
funding is drivers block-tickets reserve-on-device (supply, Some (7, 3, 55, 73, 90))
mask is used concat (ones9 select-index (8 .. 1024))
intent is (7, Some name, 1, false, false, true, 3)
authorization is (Some intent, Some (intent, {ROOT}))
live is (7, selected)
opening is filesystems ext4 root-session-open ((session, selected, 63, 71), authorization)
reported is filesystems ext4 root-issue-return
directory is reported ((opening, live), (waiting is false, delivered is Some (facts, 63, 3072, 1024, mask)))
entry is reported ((directory, live), (waiting is false, delivered is Some (facts, 64, 25600, 1024, page)))
allocated is reported ((entry, live), (waiting is false, delivered is Some (facts, 65, 4096, 8, bits)))
opened is reported ((allocated, live), (waiting is false, delivered is Some (facts, 66, 11264, 256, member)))
file is filesystems ext4 root-issue-file ((opened, 7, selected), Some (intent, {MEMBER}))
""")

    def index_reader(self):
        # Feed the external extent node's allocation map.
        blocks = marked(USED | {30, 32})
        target = inode(13, mode=0o100755, size=5, sectors=4, mapping=index((0, 32)))
        return self.open_member(blocks, target) + f"""\
mapping is filesystems ext4 root-file-read ((file, live), Some (1, {MEMBER}, 0, 5))
node is filesystems ext4 root-read-return ((mapping, live), (waiting is false, delivered is Some (facts, 67, 3072, 1024, mask)))
access is startup root file-access
bitmap-access is access (previous, (mapping, 7))
node-access is access (previous, (node, 7))
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader (fresh, node-access)
"""

    def test_file_completion(self):
        # TK-DEC-844. A one-block file has no external nodes. Give
        # ext4 the allocation map and return the data via the reader.
        target = inode(13, mode=0o100755, size=5, sectors=2, mapping=leaf((0, 1, 30)))
        setup = (self.open_member(marked(USED | {30}), target)
                 + self.bind("contents", b"helloEXTRA") + f"""
payload is contents concat (pad9 select-index (10 .. 1024))
mapping is filesystems ext4 root-file-read ((file, live), Some (1, {MEMBER}, 1, 3))
data is filesystems ext4 root-read-return ((mapping, live), (waiting is false, delivered is Some (facts, 67, 3072, 1024, mask)))
access is startup root file-access (previous, (data, 7))
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader (fresh, access)
""" + INSTALLED_BLOCK + """
present is (volume, storage, data, 7)
finish is startup root complete-file
query is filesystems ext4 root-read-request
piece is filesystems ext4 root-read-piece
status is filesystems ext4 root-read-phase
waiting is finish (pending, present)
accepted is finish (held, present)
offering is after accepted
residual : Function is { (state, reply) } transport virtio-block handoff-report reply
remainder is residual accepted
replay is finish (held, (volume, storage, offering, 7))
early is finish (held, (volume, storage, mapping, 7))
error is finish (failed, present)
lost is finish (held, (volume, swapped, data, 7))
removed is finish (held, (volume, storage, offering, 8))
""")
        offered = display(Some((MEMBER, 1, b"ell")))
        self.compare_mount(setup, [
            ("funding remaining", "(7, 3, 73, 90)"),
            ("query (after waiting, live)", display(Some((VOLUME, (68, 30720, 1024, 1024))))),
            ("phase (channel waiting)", "Unavailable"),
            ("piece (offering, live)", offered),
            ("phase (channel accepted)", "Idle"),
            ("remainder delivered", "None"),
            ("piece (after replay, live)", offered),
            ("phase (channel replay)", "Unavailable"),
            ("query (after early, live)", display(Some((VOLUME, (67, 3072, 1024, 1024))))),
            ("phase (channel early)", "Unavailable"),
            ("status (after error, live)", "FileLoadReadFailed"),
            ("phase (channel error)", "Idle"),
            ("status (after lost, live)", "FileLoadCancelled"),
            ("phase (channel lost)", "Unavailable"),
            ("status (after removed, live)", "FileLoadCancelled"),
            ("piece (after removed, live)", "None"),
        ], startup=True, tree=True, stop=73)

    def test_index_access(self):
        # TK-DEC-837. Recheck the pending reader before submission.
        setup = self.index_reader() + """review is startup root recheck-file
observation is (volume, storage, node, 7)
changed is (volume, swapped, node, 7)
other is review ((reader, bitmap-access), changed)
kept is review ((other, node-access), observation)
pending is (kept, node-access)
cancelled is review (pending, changed)
restored is review ((cancelled, node-access), observation)
answer-of is transport virtio-block reader-result
who is (7, 3, 68)
"""
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        self.compare_mount(setup, [
            ("funding remaining", "(7, 3, 73, 90)"),
            ("remaining assigned", "(7, 3, 73, 90)"),
            ("budget (filesystems ext4 root-issue-session opened, live)", "Some (71, 73, 1024)"),
            ("filesystems ext4 root-file-backing (file, live)", display(Some((1, MEMBER, MEMBER)))),
            ("bitmap-access", display((installed, Some((VOLUME, (67, 3072, 1024, 1024)))))),
            ("node-access", display((installed, Some((VOLUME, (68, 32768, 1024, 1024)))))),
            ("transport virtio-block reader-frame kept", frame(6208, 2, ticket=68)),
            ("answer-of (review (pending, (volume, storage, node, 8)), who)", "CancelledRead"),
            ("answer-of (review (pending, (volume, storage, mapping, 7)), who)", "CancelledRead"),
            ("answer-of (cancelled, who)", "CancelledRead"),
            ("answer-of (restored, who)", "CancelledRead"),
            ("transport virtio-block reader-frame restored", "None"),
        ], startup=True, tree=True, stop=73)

    def test_index_release(self):
        # TK-DEC-841. A cancelled node has no delivery, but its exact
        # request and the original installation still own the drain.
        setup = self.index_reader() + """
withdrawn is transport virtio-block installed-withdraw (reader, node-access)
held is transport virtio-block installed-handoff (withdrawn, node-access)
release is startup root release-file
terminal? is transport virtio-block handoff-terminal?
channel is transport virtio-block handoff-port
drain is transport virtio-block port-drain
present is (volume, storage, node, 7)
checked is release (held, present)
released-note is transport virtio-block handoff-report checked
wrong is release (held, (volume, storage, mapping, 7))
lost is release (held, (volume, swapped, node, 7))
"""
        self.compare_mount(setup, [
            ("terminal? checked", "true"),
            ("released-note waiting", "false"),
            ("released-note delivered", "None"),
            ("drain (channel checked)", "Some ((7, 3, 42, 1), (7, 3, 68, 6208, 2))"),
            ("terminal? wrong", "false"),
            ("drain (channel wrong)", "None"),
            ("terminal? lost", "false"),
            ("terminal? (release (lost, present))", "false"),
            ("terminal? (release (held, (volume, storage, node, 8)))", "false"),
        ], startup=True, tree=True, stop=73)

    def lookup_reader(self):
        # Start from the first grant, without a renewal.
        return self.prepared(stop=67) + f"""
funding is drivers block-tickets reserve-on-device (supply, Some (7, 3, 55, 67, 90))
intent is (7, Some name, 1, false, false, true, 3)
authorization is (Some intent, Some (intent, {ROOT}))
issued is filesystems ext4 root-session-open ((session, selected, 63, 67), authorization)
access is startup root lookup-access (previous, (issued, 7))
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader (fresh, access)
"""

    def test_lookup_release(self):
        # TK-DEC-841. Withdraw before submission.
        setup = self.lookup_reader() + """\
withdrawn is transport virtio-block installed-withdraw (reader, access)
take is transport virtio-block installed-handoff
pending is take (reader, access)
held is take (withdrawn, access)
release is startup root release-lookup
terminal? is transport virtio-block handoff-terminal?
channel is transport virtio-block handoff-port
drain is transport virtio-block port-drain
present is (volume, storage, issued, 7)
checked is release (held, present)
released-note is transport virtio-block handoff-report checked
lost is release (held, (volume, swapped, issued, 7))
"""
        self.compare_mount(setup, [
            ("funding remaining", "(7, 3, 67, 90)"),
            ("remaining assigned", "(7, 3, 67, 90)"),
            ("terminal? (release (pending, present))", "false"),
            ("terminal? checked", "true"),
            ("released-note waiting", "false"),
            ("released-note delivered", "None"),
            ("drain (channel checked)", "Some ((7, 3, 42, 1), (7, 3, 63, 6150, 2))"),
            ("terminal? lost", "false"),
            ("drain (channel lost)", "None"),
            ("terminal? (release (lost, present))", "false"),
            ("terminal? (release (held, (volume, storage, issued, 8)))", "false"),
        ], startup=True, stop=67)

    def test_lookup_completion(self):
        # TK-DEC-842. Accept one bitmap, then try it again while
        # the same lookup needs the directory on the next ticket.
        setup = (self.lookup_reader() + ONES + self.bind("used", BLOCKS)
                 + "payload is used concat (ones9 select-index (8 .. 1024))\n"
                 + INSTALLED_BLOCK + """
live is (7, selected)
present is (volume, storage, issued, 7)
finish is startup root complete-lookup
query is filesystems ext4 root-issue-request
status is filesystems ext4 root-issue-phase
waiting is finish (pending, present)
accepted is finish (held, present)
replay is finish (held, (volume, storage, after accepted, 7))
error is finish (failed, present)
skipped is step-read (sent, installation, empty-data)
broken is finish (take (step-read (skipped, installation, empty-data append 1 append 0), access), present)
lost is finish (held, (volume, swapped, issued, 7))
late is finish (held, (volume, storage, after lost, 7))
removed is finish (pending, (volume, storage, issued, 8))
""")
        bitmap = display(Some((VOLUME, (63, 3072, 1024, 1024))))
        directory = display(Some((VOLUME, (64, 25600, 1024, 1024))))
        self.compare_mount(setup, [
            ("funding remaining", "(7, 3, 67, 90)"),
            ("query (after waiting, live)", bitmap),
            ("phase (channel waiting)", "Unavailable"),
            ("query (after accepted, live)", directory),
            ("phase (channel accepted)", "Idle"),
            ("query (after replay, live)", directory),
            ("phase (channel replay)", "Unavailable"),
            ("status (after error, live)", "ComponentReadFailed"),
            ("phase (channel error)", "Idle"),
            ("status (after broken, live)", "ComponentReadFailed"),
            ("phase (channel broken)", "Broken"),
            ("transport virtio-block port-drain (channel broken)", "Some ((7, 3, 42, 1), (7, 3, 63, 6150, 2))"),
            ("status (after lost, live)", "ComponentCancelled"),
            ("phase (channel lost)", "Unavailable"),
            ("status (after late, live)", "ComponentCancelled"),
            ("phase (channel late)", "Unavailable"),
            ("status (after removed, live)", "ComponentCancelled"),
            ("budget (filesystems ext4 root-issue-session (after lost), live)", "Some (67, 67, 1024)"),
        ], startup=True, stop=67)

    def test_unopened_file(self):
        # A proposed grant during lookup cannot authorize a file reader
        # or withdraw the pending directory read on the same volume.
        setup = self.mount(4) + f"""
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
held is startup root lookup-access (active-volume, (issued, 7))
reader is transport virtio-block installed-reader (fresh, held)
proposed is filesystems ext4 root-issue-file ((issued, 7, replacement), Some (intent, {MEMBER}))
attempt is filesystems ext4 root-file-read ((proposed, (7, replacement)), Some (1, {MEMBER}, 0, 5))
absent is startup root file-access (active-volume, (attempt, 7))
declined is transport virtio-block installed-reader (fresh, absent)
check-file is startup root recheck-file
same is check-file ((reader, absent), (successor, storage, attempt, 7))
changed is check-file ((same, absent), (successor, swapped, attempt, 7))
message is transport virtio-block reader-frame
"""
        self.compare_mount(setup, [
            ("filesystems ext4 root-file-backing (proposed, (7, replacement))", "None"),
            ("absent", "(None, None)"),
            ("message declined", "None"),
            ("message reader", frame(6150, 2, ticket=65)),
            ("message same", frame(6150, 2, ticket=65)),
            ("message changed", frame(6150, 2, ticket=65)),
        ], tree=True, startup=True)

    def test_first_lookup(self):
        setup = self.mount(4) + """
reader is transport virtio-block installed-reader
message is transport virtio-block reader-frame
request is query (issued, (7, current active-volume))
"""
        self.compare_mount(setup, [
            ("proposal", "Some (7, 3, 65, 69, 90)"),
            ("allocation receipt", "Some (7, 3, 65, 69, 90)"),
            ("allocation remaining", "(7, 3, 69, 90)"),
            ("replacement", display(Some((VOLUME, 65, 69, 1024)))),
            ("budget (lost, (7, replacement))", "None"),
            ("budget (lost, (7, selected))", "Some (63, 63, 1024)"),
            ("budget (renewed, (7, selected))", "None"),
            ("budget (renewed, (7, replacement))", "Some (65, 69, 1024)"),
            ("request", display(Some((VOLUME, (65, 3072, 1024, 1024))))),
            ("budget (filesystems ext4 root-issue-session issued, (7, replacement))", "Some (69, 69, 1024)"),
            ("message (reader (fresh, access (previous, request)))", "None"),
            ("message (reader (fresh, access ((successor, swapped), request)))", "None"),
            ("message (reader (fresh, access (active-volume, request)))", frame(6150, 2, ticket=65)),
        ])

    def test_ordered_window(self):
        # Two complete blocks followed by the two sector-aligned reads
        # containing the inode bitmap and inode 13. Only the exact slices
        # go to ext4. The last two tickets belong to the opened file.
        page = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(13, b"hello", 1, 988))
        target = inode(13, mode=0o100755, size=5, sectors=2, mapping=leaf((0, 1, 26)))
        setup = (self.mount(6) + ORDERED + ONES + self.bind("used-blocks", BLOCKS)
                 + DirectoryComparison.bind_block(self, "sector2", page)
                 + self.bind("member", target) + self.bind("contents", b"abcdeTAIL") + """
sector1 is used-blocks concat (ones9 select-index (8 .. 1024))
sector3 is bits concat (pad8 select-index (8 .. 512))
sector4 is member concat pad7
sector5 is sector1
sector6 is contents concat (pad9 select-index (9 .. 1024))
""")
        cases = [
            ("replacement", display(Some((VOLUME, 65, 71, 1024)))),
            ("allocation remaining", "(7, 3, 71, 90)"),
        ]
        reads = [(3072, 1024, 6150), (25600, 1024, 6194), (4096, 8, 6152),
                 (11264, 256, 6166), (3072, 1024, 6150), (26624, 1024, 6196)]
        for i, (offset, length, sector) in enumerate(reads, 1):
            sectors = 2 if length == 1024 else 1
            select = (f"query (lookup{i-1}, (7, current active-volume))" if i <= 4
                      else f"ask-file file{i-1}")
            setup += f"request{i} is {select}\n"
            setup += transfer(i, f"access (active-volume, request{i})", sectors, head="pad1")
            if i <= 4:
                setup += (f"lookup{i} is accept-lookup ((lookup{i-1}, (7, current active-volume)), "
                          f"note response{i})\n")
            else:
                setup += f"file{i} is accept-file (file{i-1}, note response{i})\n"
            if i == 4:
                setup += f"""
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
completed is release (lookup4, (7, current active-volume))
file-view is {MEMBER}
select-file is filesystems ext4 component-file
opening is filesystems ext4 component-file-open
backing is filesystems ext4 open-backing
granted is select-file (completed, Some (intent, file-view))
schedule is filesystems ext4 component-file-load
file4 is filesystems ext4 index-load-file (schedule (granted, Some (1, file-view, 1, 3)))
ask-file is filesystems ext4 file-load-request
accept-file is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
"""
            cases.extend([
                (f"request{i}", display(Some((VOLUME, (64+i, offset, length, 1024))))),
                (f"read-frame read{i}", frame(sector, sectors, ticket=64+i)),
                (f"notified{i}", "true"),
                (f"bits{i}", "Some (true, false)"),
                (f"phase port{i}", "Idle"),
            ])
        setup += """
withdrawn is (successor, swapped)
stale-copy is take-read (done1, access (withdrawn, request1))
cancelled is accept-lookup ((lookup0, (7, current withdrawn)), note stale-copy)
late is accept-lookup ((cancelled, (7, current active-volume)), note response1)
invalid is release (lookup4, (7, current withdrawn))
"""
        cases.extend([
            ("phase (channel stale-copy)", "Unavailable"),
            ("filesystems ext4 root-issue-phase (late, (7, replacement))", "ComponentCancelled"),
            ("query (late, (7, replacement))", "None"),
            ("budget (filesystems ext4 root-issue-session late, (7, replacement))", "Some (71, 71, 1024)"),
            ("filesystems ext4 component-delegation invalid", "None"),
            ("backing (opening (select-file (completed, permit)))", "None"),
            ("backing (opening granted)", display(Some((1, MEMBER, MEMBER)))),
            ("piece file5", "None"),
            ("piece file6", display(Some((MEMBER, 1, b"bcd")))),
        ])
        self.compare_mount(setup, cases, tree=True)


if __name__ == "__main__":
    unittest.main()
