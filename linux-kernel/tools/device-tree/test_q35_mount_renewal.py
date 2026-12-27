"""TK-DEC-816/817. A synthetic mount exhausts its grant before lookup."""

import unittest

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, HEADER, HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import SMALL
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_prepare import CLEAN
from test_gpt import GPT
from test_q35_storage import BUDGET, DISK, READY, SESSION, STORAGE
from test_q35_storage_scan import REPLACED, VOLUME
from test_virtio_config import CONFIG
from test_virtio_message import expected as frame
from test_virtio_pci import LAYOUT, PCI, SETUP


class Q35MountRenewal(HeaderComparison):
    show_stages = True

    def test_first_lookup(self):
        # Identity, GPT handoff and completed metadata reads are inputs.
        # No ring operations are needed to compare ownership at renewal.
        root = (*VOLUME[:4], 2, GENERATION, 1024, 0o755, 2)
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        setup = (SETUP + LAYOUT + READY + REPLACED + HEADER
                 + self.header("header", sealed(SMALL | CLEAN))
                 + self.bind("desc", row) + self.bind("bits", BITS) + self.bind("item", item)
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
other is drivers block-tickets reserve-on-device (remaining assigned, Some (7, 3, 63, 65, 90))
need is (65, 90, 4)
prior-owner is (session, (7, current previous))
proposal is filesystems ext4 root-session-reservation (prior-owner, need)
reservation is board q35-storage reserve-volume (previous, (other remaining, proposal))
allocation is board q35-storage volume-reservation reservation
successor is board q35-storage reserved-volume reservation
confirm is filesystems ext4 root-session-renew
receipt is (need, allocation receipt)
renewed is confirm (prior-owner, receipt)
lost is confirm ((session, (7, current (volume, swapped))), receipt)
active-volume is (successor, storage)
replacement is current active-volume
intent is (7, Some name, 1, false, false, true, 3)
authorization is (Some intent, Some (intent, {root}))
issue is filesystems ext4 root-session-open
issued is issue ((renewed, replacement, 65, 69), authorization)
query is filesystems ext4 component-request
request is query (filesystems ext4 root-issue-load issued)
access is board q35-storage volume-access
installation is board q35-storage storage-installation (assigned, storage)
fresh is transport virtio-block open-installed-port (installation, (0, 0))
reader is transport virtio-block installed-reader
message is transport virtio-block reader-frame
"""
        cases = [
            ("checksums crc32 crc32 (0, zero)", "Some 3523407757"),
            ("checksums crc32c crc32c (0, zero)", "Some 0"),
            ("drivers gpt discovery-tickets (512, 4)", "Some 3"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None"),
            ("selected", display(Some((VOLUME, 59, 63, 1024)))),
            ("budget (session, (7, selected))", "Some (63, 63, 1024)"),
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
        ]
        calls, expected = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT, EXT4, DIRECTORY, EXTENTS,
                   VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT,
                          modules, "(" + ", ".join(expected) + ")", check_file=True)


if __name__ == "__main__":
    unittest.main()
