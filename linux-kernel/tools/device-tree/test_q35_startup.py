"""TK-DEC-811. One synthetic Q35 session from the PCI walk to a GPT volume."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_q35_storage import (
    ACTIVATION_REPLIES, BINDING, BUDGET, CHECK_CONFIGURATION, COPY_IDENTITY,
    DISK, FOLLOWING, IDENTITY_CALLS, IDENTITY_ORDER, INQUIRY_BUFFERS, NOTICE_SITE, ORDERED_STEPS,
    PUBLISH_QUEUE, SESSION, STORAGE, SURVEY_START,
)
from test_q35_storage_scan import FUNDED, VOLUME, frame
from test_virtio_config import CONFIG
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


def read_sector(i):
    # Submission one was the identity inquiry. All read buffers are fresh.
    first = 34 + 2 * (i - 1)
    return f"""
request{i} is ask-table (scan{i-1}, board q35-storage current-table (discovery, storage))
read{i} is reader (port{i-1}, (current board-state, request{i}))
pool{i} is provide (installation, (allocate (read{i}, 9), {first}, {first+1}))
start{i} is build (read{i}, pool{i})
issued{i} is steps fold start{i} {{ state, n }} confirm (state, (installation, action (state, installation), true))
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
head{i} is step-read (indexed{i}, installation, zero)
count{i} is step-read (head{i}, installation, no-value append 1 append 2 append 0 append 0)
before{i} is returns fold count{i} {{ state, n }} step-read (state, installation, no-value)
done{i} is step-read (before{i}, installation, sector{i} append 0)
response{i} is take-read (done{i}, (current board-state, request{i}))
scan{i} is accept-sector (scan{i-1}, note response{i})
port{i} is channel response{i}
"""


class Q35Startup(GptComparison):
    def test_partition(self):
        entries = table(4, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        primary = header(count=4, checksum=crc32(entries))
        setup = START + READ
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
            setup += self.bind(f"sector{i}", data) + read_sector(i)
            buffers = (0, 32 + 2 * i, 33 + 2 * i, 0)
            cases.extend([
                (f"read-frame read{i}", frame(54 + i, i - 2)),
                (f"signal-key{i}", Some(((7, 3, 42, i), BINDING[3], buffers))),
                (f"notified{i}", True), (f"bits{i}", Some((True, False))),
                (f"phase (channel (take-read (before{i}, (installation, request{i}))))", "Unavailable"),
                (f"phase port{i}", "Idle"),
            ])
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


if __name__ == "__main__":
    unittest.main()
