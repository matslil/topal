"""TK-DEC-816 to 822, 833 and 834. A synthetic mount exhausts its grant before lookup."""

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
from test_ext4_tree import TREE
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

    def prepared(self):
        # Identity, GPT handoff and completed metadata reads are inputs.
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=crc32c(INODES, SEED),
                         block_crc=crc32c(BLOCKS, SEED), width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        setup = (SETUP + LAYOUT + READY + REPLACED + HEADER
                 + self.header("header", sealed(SMALL | CLEAN))
                 + self.bind("desc", row) + self.bind("bits", INODES) + self.bind("item", item)
                 + self.bind("serial", b"topal-root") + self.bind("name", b"hello"))
        setup += f"""
assigned is board q35-storage reserve-startup (storage, (supply, 4, 4, 1024))
answer is Some ({SESSION}, {BUDGET}, (7, 3, 55, serial))
scan is board q35-storage begin-scan ((assigned, storage), answer)
handed is Some (({DISK}, 1, (7, 3, 6144, 4096)), (56, 59, 63, 1024))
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

    def compare_mount(self, setup, checks, *, tree=False, startup=False):
        controls = [
            ("checksums crc32 crc32 (0, zero)", "Some 3523407757"),
            ("checksums crc32c crc32c (0, zero)", "Some 0"),
            ("drivers gpt discovery-tickets (512, 4)", "Some 3"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None"),
            ("selected", display(Some((VOLUME, 59, 63, 1024)))),
            ("budget (session, (7, selected))", "Some (63, 63, 1024)"),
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
