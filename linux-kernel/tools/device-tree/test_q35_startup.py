"""TK-DEC-811/813/815. One synthetic Q35 session from the PCI walk to ext4."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, header_bytes
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import SMALL
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_prepare import CLEAN
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_q35_storage import (
    ACTIVATION_REPLIES, BINDING, BUDGET, CHECK_CONFIGURATION, COPY_IDENTITY,
    DISK, FOLLOWING, IDENTITY_CALLS, IDENTITY_ORDER, INQUIRY_BUFFERS, NOTICE_SITE, ORDERED_STEPS,
    PUBLISH_QUEUE, SESSION, STORAGE, SURVEY_START,
)
from test_q35_storage_scan import FUNDED, VOLUME, frame
from test_virtio_config import CONFIG
from test_virtio_message import expected as frame_bytes
from test_virtio_pci import CONTROLLER, LAYOUT, PCI, SETUP


START = (PAD + SETUP + LAYOUT + SURVEY_START + PUBLISH_QUEUE + ACTIVATION_REPLIES + """
location is transport virtio-pci block-controller (layout, owner)
remaining is board q35-storage storage-remaining
inquiry is board q35-storage storage-inquiry
supply is (7, 3, 55, 90)
""" + FUNDED + FOLLOWING + NOTICE_SITE + IDENTITY_CALLS + """
current is board q35-storage storage-installation
fresh is transport virtio-block open-installed-port (current board-state, (0, 0))
""" + IDENTITY_ORDER + INQUIRY_BUFFERS + ORDERED_STEPS + CHECK_CONFIGURATION + COPY_IDENTITY + """
take-identity is transport virtio-block installed-inquiry-return
result is take-identity (copied, (current board-state, selected, tag))
answer is observe-id result
""")

READ = """
discovery is board q35-storage begin-scan (board-state, answer)
origin is board q35-storage scan-source
funding is board q35-storage current-table (discovery, storage)
scan1 is drivers gpt selected-discovery funding
port1 is successor result
ask-table is drivers gpt selected-discovery-request
accept-sector is drivers gpt discovery-return
finish is drivers gpt discovery-handoff
partition is board q35-storage scan-partition
"""

READER = """
reader is transport virtio-block installed-reader
read-frame is transport virtio-block reader-frame
allocate is transport virtio-block reader-buffers
provide is transport virtio-block buffer-supply
build is transport virtio-block reader-begin
action is transport virtio-block reader-work
confirm is transport virtio-block reader-confirm
notice-for is transport virtio-block reader-notice
resolve-read is transport virtio-block reader-resolve
collection is transport virtio-block reader-collection
signalled-read is transport virtio-block reader-signalled
step-read : Function is { state, current, data } transport virtio-block reader-collected (state, (current, transport virtio-block reader-collection (state, current), data, true))
take-read is transport virtio-block installed-handoff
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
"""


def transfer(i, access, sectors=1, *, head="zero"):
    # Each submission, including a preceding inquiry, takes two fresh labels.
    # Each extra 512-byte data descriptor has one binding and three stores.
    first = 34 + 2 * (i - 1)
    operations = {1: "steps", 2: "wide-steps"}[sectors]
    return f"""
read{i} is reader (port{i-1}, {access})
pool{i} is provide (installation, (allocate (read{i}, 9), {first}, {first+1}))
start{i} is build (read{i}, pool{i})
issued{i} is {operations} fold start{i} {{ state, n }} confirm (state, (installation, action (state, installation), true))
flags{i} is notice-for (issued{i}, installation)
sending{i} is resolve-read (issued{i}, (installation, flags{i}, no-value append 0 append 0, true))
send{i} is notice-for (sending{i}, installation)
wanted{i} is request send{i}
tag{i} is (7, 3, 42, {i})
receipt{i} is Some (tag{i}, 9, {CONTROLLER}, (132, 4, 12288, 4096, 4092, 2), 0)
notified{i} is confirmed (board-state, (wanted{i}, receipt{i}))
posted{i} is resolve-read (sending{i}, (installation, send{i}, no-value, notified{i}))
call{i} is collection (posted{i}, installation)
signal-key{i} is signal call{i}
interrupt{i} is (tag{i}, controls, (0, {first}, {first+1}, 0), {CONTROLLER}, (132, 4, 4096, 4096, 0, 1))
bits{i} is indications (board-state, (signal-key{i}, line, interrupt{i}, queue-byte))
collect{i} is signalled-read (posted{i}, (installation, call{i}, bits{i}))
visible{i} is step-read (collect{i}, installation, no-value)
indexed{i} is step-read (visible{i}, installation, no-value append {i} append 0)
head{i} is step-read (indexed{i}, installation, {head})
count{i} is step-read (head{i}, installation, no-value append 1 append {sectors*2} append 0 append 0)
before{i} is returns fold count{i} {{ state, n }} step-read (state, installation, no-value)
done{i} is step-read (before{i}, installation, sector{i} append 0)
response{i} is take-read (done{i}, {access})
port{i} is channel response{i}
"""


PREPARE = """
handed is finish (scan4, origin (discovery, storage))
volume is board q35-storage scan-volume ((discovery, storage), handed)
current-volume is board q35-storage current-volume
active-volume is (volume, storage)
access is board q35-storage volume-access
grant is current-volume active-volume
root4 is filesystems ext4 prepare-selected-root grant
ask-root is filesystems ext4 selected-root-request
accept-root is filesystems ext4 root-preparation-return
release-root is filesystems ext4 selected-root-groups
view is filesystems ext4 grouped-root-view
retain is filesystems ext4 root-session
remaining-tickets is filesystems ext4 root-session-grant
wide-steps is collect (0 iterate ({ n } n + 1) take-while ({ n } n < 28))
"""


class Q35Startup(GptComparison):
    def through_table(self):
        entries = table(4, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        primary = header(count=4, checksum=crc32(entries))
        setup = START + READ + READER
        cases = [
            ("board q35-root root-controller location", Some((7, 3, 4096))),
            ("transport virtio-config transfer-limit (512, 512, 254, 1025)", 1024),
            ("drivers block-read block-range? (512, 512, 12884901888)", True),
            ("checksums crc32 crc32 (0, z0)", Some(crc32(bytes(1)))),
            ("next remaining", (7, 3, 82, 90)),
            ("installation", Some((SESSION, BUDGET, BINDING[3]))),
            ("answer", Some((SESSION, BUDGET, (7, 3, 55, b"topal-root")))),
            ("funding", (Some((DISK, 1, 56, 74, 1024)), 4)),
        ]
        for i, data in enumerate((mbr(), primary, entries), 2):
            setup += self.bind(f"sector{i}", data) + f"""
request{i} is ask-table (scan{i-1}, board q35-storage current-table (discovery, storage))
""" + transfer(i, f"(current board-state, request{i})") + f"""
scan{i} is accept-sector (scan{i-1}, note response{i})
"""
            buffers = (0, 32 + 2 * i, 33 + 2 * i, 0)
            cases.extend([
                (f"read-frame read{i}", frame(54 + i, i - 2)),
                (f"signal-key{i}", Some(((7, 3, 42, i), BINDING[3], buffers))),
                (f"notified{i}", True), (f"bits{i}", Some((True, False))),
                (f"phase (channel (take-read (before{i}, (installation, request{i}))))", "Unavailable"),
                (f"phase port{i}", "Idle"),
            ])
        return setup, cases

    def test_partition(self):
        setup, cases = self.through_table()
        # A different second entry leaves partition one unchanged but
        # invalidates the table checksum in the accepted primary header.
        other = table(4, (1, 21, 6144, 10239), (2, 23, 256, 6143))
        setup += self.bind("other", other) + f"""
replaced is Some ({SESSION}, {BUDGET}, (9, 31, 32, 99))
crossed is take-identity (copied, (replaced, selected, tag))
lost is take-read (done4, (replaced, request4))
lost-report is note lost
altered is step-read (before4, installation, other append 0)
corrupted is take-read (altered, (installation, request4))
rejected is accept-sector (scan3, note corrupted)
handed is finish (scan4, origin (discovery, storage))
"""
        cases.extend([
            ("observe-id crossed", None),
            ("phase (successor crossed)", "Replied"),
            ("read-frame (reader (port1, (replaced, request2)))", None),
            ("read-frame (reader (port2, (replaced, request3)))", None),
            ("lost-report waiting", False), ("lost-report delivered", None),
            ("phase (channel lost)", "Unavailable"),
            ("finish (scan3, origin (discovery, storage))", None),
            ("phase (channel (take-read (done4, (installation, request3))))", "Unavailable"),
            ("phase (channel corrupted)", "Idle"),
            ("finish (rejected, origin (discovery, storage))", None),
            ("partition ((discovery, storage), handed)", Some((VOLUME, 59, 74, 1024))),
        ])
        calls = [call for call, _ in cases]
        # Port phases render as bare enum alternatives.
        expected = [value if call.startswith("phase ") else display(value) for call, value in cases]
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, modules,
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_root_session(self):
        setup, controls = self.through_table()
        setup += PREPARE
        cases = [(call, value if call.startswith("phase ") else display(value))
                 for call, value in controls]
        cases.extend([
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("grant", display(Some((VOLUME, 59, 74, 1024)))),
        ])
        header_record = header_bytes(sealed(SMALL | CLEAN))
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        # Each tuple specifies the requested byte range, first absolute
        # sector and complete on-device payload, including alignment padding.
        records = [(1024, 1024, 6146, header_record), (2048, 32, 6148, row.ljust(512, b"\0")),
                   (4096, 8, 6152, BITS.ljust(512, b"\0")), (8448, 256, 6160, bytes(256) + item)]
        for i, (offset, length, sector, data) in enumerate(records, 5):
            sectors = len(data) // 512
            setup += self.bind(f"sector{i}", data) + f"""
request{i} is ask-root (root{i-1}, current-volume active-volume)
""" + transfer(i, f"access (active-volume, request{i})", sectors) + f"""
root{i} is accept-root (root{i-1}, note response{i})
"""
            cases.extend([
                (f"request{i}", display(Some((VOLUME, (54+i, offset, length, 1024))))),
                (f"read-frame read{i}", frame_bytes(sector, sectors, ticket=54+i)),
                (f"signal-key{i}", display(Some(((7, 3, 42, i), BINDING[3], (0, 32+2*i, 33+2*i, 0))))),
                (f"notified{i}", "true"), (f"phase port{i}", "Idle"),
            ])
        # Change the generation without changing the saved inode checksum.
        corrupt = bytearray(records[-1][-1])
        corrupt[256 + 100] ^= 1
        setup += self.bind("damaged", bytes(corrupt)) + """
bad-copy is step-read (before8, installation, damaged append 0)
bad-pair is take-read (bad-copy, access (active-volume, request8))
bad-root is accept-root (root7, note bad-pair)
lost is (volume, result-of step17)
stale-pair is take-read (done8, access (lost, request8))
session is retain ((root8, current-volume active-volume), 7)
owner-view is (7, current-volume active-volume)
"""
        root = (*VOLUME[:4], 2, GENERATION, 1024, 0o755, 2)
        cases.extend([
            ("phase (channel stale-pair)", "Unavailable"),
            ("phase (channel bad-pair)", "Idle"),
            ("view (release-root (bad-root, grant))", "None"),
            ("remaining-tickets (retain ((bad-root, grant), 7), owner-view)", "None"),
            ("remaining-tickets (retain ((root8, current-volume lost), 7), owner-view)", "None"),
            ("view (release-root (root8, grant))", display(Some(root))),
            ("remaining-tickets (session, owner-view)", "Some (63, 74, 1024)"),
        ])
        calls, expected = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT, EXT4, DIRECTORY, EXTENTS,
                   VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT,
                          modules, "(" + ", ".join(expected) + ")", check_file=True)


if __name__ == "__main__":
    unittest.main()
