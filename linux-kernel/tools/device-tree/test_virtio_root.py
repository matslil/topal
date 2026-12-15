"""TK-DEC-521 and TK-VIRTIO-PORT-001. Identity to ext4 on an invented Q35 disk."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import ABSENT, DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, geometry, header_bytes
from test_gpt import GPT, PAD, SIZE, GptComparison, header, mbr
from test_gpt_read import table
from test_virtio_config import CONFIG
from test_virtio_message import expected, field
from test_virtio_port import INQUIRY
from test_virtio_session import ACTIVATE, READY_SESSION, SETUP


DISK = (7, 3, 0, SIZE, 512, 512)
PARTITION = (7, 3, 6144 * 512, 4096 * 512, 512, 512)
IDENTIFY = field("name", b"topal-root".ljust(20, b"\0")) + """
session is (7, 3, 25165824, 512, 512)
candidate is (7, 3, 55, 0, 3, 0)
identify is transport virtio-block identity-command
reply is transport virtio-block returned-identity
serial is transport virtio-block identity-observation
command is identify (session, (55, 21))
token is Some (7, 3, 55, 0, 0)
observation is serial (reply ((command, token), (21, name append 0)))
bind is board q35-root root-binding
disk is board q35-root bound-disk
choose is board q35-root bound-root
binding is bind ((candidate, session), observation)
whole is disk binding
"""
SETTINGS = SETUP + """
offered is select ((7, 3, 2, 3), (68, 1, false))
accepted is confirm (offered, (7, 3, 68, 1, 11))
values is capacity append (12, 254) append (20, 512)
mapping is 4096
room is 513
deliver is drivers block-read block-delivery
"""
QUEUED = SETTINGS + READY_SESSION + """
layout is transport virtio-config active-layout
open is transport virtio-block open-port
phase is transport virtio-block port-phase
send is transport virtio-block reserve-read
issued is transport virtio-block port-frame
publish is transport virtio-block port-posted
observe is transport virtio-block port-used
copy is transport virtio-block port-reclaimed
returned is transport virtio-block port-read
release is transport virtio-block port-consumed
port0 is open (layout ready, (0, 0))
order1 is transport virtio-block reserve-identity (port0, 55)
tag1 is (7, 3, 42, 1)
posted1 is publish (order1, (tag1, (0, 1, 0), (0, 4096, 20)))
seen1 is observe (posted1, (tag1, 1, Some (0, 0, 21)))
reply1 is copy (seen1, (tag1, name append 0))
observation is serial (transport virtio-block port-identity reply1)
binding is bind ((candidate, session), observation)
whole is disk binding
port1 is release (reply1, tag1)
"""
READER_EVENTS = """
inspect-frame is transport virtio-block reader-frame
advance is transport virtio-block reader-event
post is transport virtio-block reader-posted
used is transport virtio-block reader-used
reclaim is transport virtio-block reader-reclaimed
shape is (0, 4096, 512)
"""
DISCOVERY = """
ask-scan is drivers gpt discovery-request
accept is drivers gpt discovery-return
start-reader is transport virtio-block selected-reader
report is transport virtio-block reader-report
ack is transport virtio-block reader-acknowledged
slot is 1
scan1 is drivers gpt discover (whole, (slot, 128, 61, 64, 512))
"""


def queued_read(ordinal, window, payload):
    # These are fixed synthetic owner observations. Neither the sector
    # nor the reader's ticket is supplied with a returned buffer.
    i = ordinal
    return f"""
order{i} is send (port{i-1}, ask {window})
tag{i} is (7, 3, 42, {i})
posted{i} is publish (order{i}, (tag{i}, ({i-1}, {i}, 0), (0, 4096, 512)))
seen{i} is observe (posted{i}, (tag{i}, {i}, Some ({i-1}, 0, 513)))
reply{i} is copy (seen{i}, (tag{i}, {payload} append 0))
done{i} is finish ({window}, returned reply{i})
port{i} is release (reply{i}, tag{i})
"""


class VirtioRoot(GptComparison):
    def test_binding(self):
        setup = IDENTIFY + field("different", b"topal-root2".ljust(20, b"\0")) + f"""
missing is serial (reply ((command, token), (20, name append 0)))
other is serial (reply ((command, token), (21, different append 0)))
seed is bind (((7, 3, 55, 0, 6, 0), session), observation)
region is {display(DISK)}
partition is Some (region, 1, (7, 3, 4096, 4096))
stale is Some ((7, 3, 0, {SIZE}, 512, 1024), 1, (7, 3, 4096, 4096))
"""
        cases = [
            ("whole", Some(DISK)),
            ("drivers block-read block-request (drivers block-read block-read (whole, (1, 0, 1, 1)))",
             Some((7, 3, 1, 0, 512))),
            ("disk seed", None),
            ("disk (bind ((candidate, session), missing))", None),
            ("disk (bind ((candidate, session), other))", None),
            ("disk (bind ((candidate, (7, 4, 25165824, 512, 512)), observation))", None),
            ("disk (bind ((candidate, (7, 3, 25165823, 512, 512)), observation))", None),
            ("choose (seed, partition)", None),
            ("choose (binding, stale)", None),
            ("choose (binding, partition)", Some((7, 3, 4096 * 512, 4096 * 512, 512, 512))),
        ]
        for i in range(6):
            candidate = [7, 3, 55, 0, 3, 0]
            candidate[i] += 1
            cases.append((f"disk (bind (({display(tuple(candidate))}, session), observation))", None))
        libraries = PROFILE + DRIVERS + TRANSPORT
        calls, answers = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, [BOARD, BLOCK, VIRTIO], display(answers), check_file=True)

    def partition_records(self):
        data = table(4, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        return (PAD + self.bind("protective", mbr())
                + self.bind("primary", header(count=4, checksum=crc32(data)))
                + self.bind("records", data))

    def disk_records(self):
        return self.partition_records() + self.bind("superblock", header_bytes({}))

    def test_partition_to_ext4(self):
        # Five independently labelled replies. The GPT determines the
        # partition base. The superblock spans two separate commands.
        setup = self.disk_records() + SETTINGS + ACTIVATE + """
begin is drivers gpt gpt-start
next-read is drivers gpt gpt-read
accept is drivers gpt gpt-return
partition is drivers gpt gpt-partition
transfer is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (source : Optional (Int, Int, Int, Int, Int), ticket : Int, sector : Int, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  pending is drivers block-read selected-read selected
  issued is submit ((source, 513), ask pending)
  observed is Some (7, 3, ticket, sector, 1)
  reply is received ((issued, observed), (513, bytes append 0))
  deliver (finish (pending, reply), (7, 3, ticket))

initial is begin (whole, (1, 128))
after-mbr is accept ((initial, 1, 512), transfer (next-read (initial, (1, 512)), (session, 1, 0, protective)))
after-header is accept ((after-mbr, 2, 512), transfer (next-read (after-mbr, (2, 512)), (session, 2, 1, primary)))
complete is accept ((after-header, 3, 512), transfer (next-read (after-header, (3, 512)), (session, 3, 2, records)))
volume is choose (binding, partition (complete, (whole, 1)))
decode is filesystems ext4 primary-geometry
request is filesystems ext4 primary-read (11, 1024)
window is drivers block-read block-read (volume, request)
low is (superblock select-index (0 .. 512)) append 0
high is (superblock select-index (512 .. 1024)) append 0
left is submit ((session, 513), ask window)
half is finish (window, received ((left, Some (7, 3, 11, 6146, 1)), (513, low)))
right is submit ((session, 513), ask half)
short is finish (half, received ((right, Some (7, 3, 11, 6147, 1)), (512, high)))
done is finish (half, received ((right, Some (7, 3, 11, 6147, 1)), (513, high)))
owner is (7, 3, 11)
current is (volume, 11)
"""
        self.compare_root(setup, [
            ("frame left", expected(6146)),
            ("decode (current, deliver (half, owner))", ABSENT),
            ("frame right", expected(6147)),
            ("decode (current, deliver (short, owner))", ABSENT),
            ("decode (current, deliver (done, owner))", geometry(PARTITION)),
        ])

    def queue_to_partition(self):
        setup = self.disk_records() + QUEUED + """
next-read is drivers gpt gpt-read
accept is drivers gpt gpt-return
select-read is drivers block-read selected-read
gpt0 is drivers gpt gpt-start (whole, (1, 128))
"""
        for ticket, payload in enumerate(("protective", "primary", "records"), 1):
            index = ticket + 1
            query = f"(gpt{ticket-1}, ({ticket}, 512))"
            setup += f"window{index} is select-read (next-read {query})\n"
            setup += queued_read(index, f"window{index}", payload)
            setup += (f"gpt{ticket} is accept ((gpt{ticket-1}, {ticket}, 512), "
                      f"deliver (done{index}, (7, 3, {ticket})))\n")
        return setup + """
volume is choose (binding, drivers gpt gpt-partition (gpt3, (whole, 1)))
decode is filesystems ext4 primary-geometry
low is superblock select-index (0 .. 512)
high is superblock select-index (512 .. 1024)
owner is (7, 3, 11)
current is (volume, 11)
"""

    def test_queue_to_ext4(self):
        # One queue carries identity, three GPT transfers and two
        # transfers for one ext4 read. Only the expected frames name LBAs.
        setup = self.queue_to_partition() + """
window5 is read (volume, filesystems ext4 primary-read (11, 1024))
"""
        setup += queued_read(5, "window5", "low") + queued_read(6, "done5", "high")
        setup += """
delayed is observe (posted6, (tag5, 6, Some (5, 0, 513)))
short is observe (posted6, (tag6, 6, Some (5, 0, 512)))
failed is drivers block-read block-abort (done5, transport virtio-block port-abort short)
"""
        self.compare_root(setup, [
            ("issued order1", INQUIRY),
            ("issued order2", expected(0, ticket=1)),
            ("issued order3", expected(1, ticket=2)),
            ("issued order4", expected(2, ticket=3)),
            ("issued order5", expected(6146)),
            ("decode (current, deliver (done5, owner))", ABSENT),
            ("issued order6", expected(6147)),
            ("phase delayed", "Posted"),
            ("phase short", "Broken"),
            ("result (failed, owner)", "InvalidReadReply"),
            ("decode (current, deliver (failed, owner))", ABSENT),
            ("decode (current, deliver (done6, owner))", geometry(PARTITION)),
            ("phase port6", "Idle"),
        ])

    def test_discovery(self):
        # TK-DEC-537. The board grants tickets once. Only synthetic queue
        # receipts and returned bytes are supplied for each subsequent read.
        setup = self.partition_records() + QUEUED + DISCOVERY + READER_EVENTS
        for i, payload in enumerate(("protective", "primary", "records"), 2):
            setup += f"""
request{i} is ask-scan scan{i-1}
reader{i} is start-reader (port{i-1}, request{i})
tag{i} is (7, 3, 42, {i})
sent{i} is advance (reader{i}, post (tag{i}, ({i-1}, {i}, 0), shape))
seen{i} is advance (sent{i}, used (tag{i}, {i}, Some ({i-1}, 0, 513)))
done{i} is advance (seen{i}, reclaim (tag{i}, {payload} append 0))
scan{i} is accept (scan{i-1}, report (done{i}, request{i}))
port{i} is ack (done{i}, request{i})
"""
        setup += """
volume is choose (binding, drivers gpt discovery-partition (scan4, (whole, slot)))
window is read (volume, (11, 1024, 1024, 1024))
"""
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("whole", display(Some(DISK))),
            ("issued order1", INQUIRY),
            ("inspect-frame reader2", expected(0, ticket=61)),
            ("inspect-frame reader3", expected(1, ticket=62)),
            ("inspect-frame reader4", expected(2, ticket=63)),
            ("drivers gpt discovery-phase scan4", "PartitionReady"),
            ("ask-scan scan4", "None"),
            ("phase port4", "Idle"),
            ("volume", display(Some(PARTITION))),
            ("ask window", display(Some((7, 3, 11, 6146 * 512, 512)))),
        ]
        calls, answers = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = PROFILE + CHECKSUMS + DRIVERS + TRANSPORT
        modules = [BOARD, CRC32, BLOCK, GPT, VIRTIO, CONFIG]
        self.compare_text(body, libraries, modules, "(" + ", ".join(answers) + ")", check_file=True)

    def test_discovery_to_ext4(self):
        # All six commands share a queue. The provider reports each
        # completed transfer without supplying a disk offset or ticket.
        setup = self.disk_records() + QUEUED + DISCOVERY + """
transfer is transport virtio-block reader-transfer
inspect-frame is transport virtio-block reader-frame
receipts is fn (
  ordinal : Int, data : List Int
) -> (((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)), ((Int, Int, Int, Int), Int, Optional (Int, Int, Int)), ((Int, Int, Int, Int), List Int))
  key is (7, 3, 42, ordinal)
  index is ordinal - 1
  posted is (key, (index, ordinal, 0), (0, 4096, 512))
  seen is (key, ordinal, Some (index, 0, 513))
  (posted, seen, (key, data append 0))
"""
        for i, payload in enumerate(("protective", "primary", "records"), 2):
            setup += f"""
request{i} is ask-scan scan{i-1}
reader{i} is start-reader (port{i-1}, request{i})
done{i} is transfer (reader{i}, receipts ({i}, {payload}))
scan{i} is accept (scan{i-1}, report (done{i}, request{i}))
port{i} is ack (done{i}, request{i})
"""
        setup += """
volume is choose (binding, drivers gpt discovery-partition (scan4, (whole, slot)))
decode is filesystems ext4 primary-geometry
delivery is transport virtio-block reader-delivery
consume is transport virtio-block reader-consumed
start-read is transport virtio-block region-reader
owner is (7, 3, 11)
current is (volume, 11)
reading is start-read (port4, (volume, filesystems ext4 primary-read (11, 1024)))
half is transfer (reading, receipts (5, superblock select-index (0 .. 512)))
done is transfer (half, receipts (6, superblock select-index (512 .. 1024)))
"""
        self.compare_root(setup, [
            ("issued order1", INQUIRY),
            ("inspect-frame reader2", expected(0, ticket=61)),
            ("inspect-frame reader3", expected(1, ticket=62)),
            ("inspect-frame reader4", expected(2, ticket=63)),
            ("drivers gpt discovery-phase scan4", "PartitionReady"),
            ("ask-scan scan4", "None"),
            ("phase port4", "Idle"),
            ("inspect-frame reading", expected(6146)),
            ("decode (current, delivery (half, owner))", ABSENT),
            ("inspect-frame half", expected(6147)),
            ("decode (current, delivery (done, owner))", geometry(PARTITION)),
            ("phase (consume (done, owner))", "Idle"),
        ])

    def test_reader_to_ext4(self):
        # The filesystem requests one record. After admission the
        # synthetic provider supplies observations only.
        setup = self.queue_to_partition() + READER_EVENTS + """
start-read is transport virtio-block region-reader
delivery is transport virtio-block reader-delivery
consume is transport virtio-block reader-consumed
reading is start-read (port4, (volume, filesystems ext4 primary-read (11, 1024)))
tag5 is (7, 3, 42, 5)
tag6 is (7, 3, 42, 6)
sent is advance (reading, post (tag5, (4, 5, 0), shape))
seen is advance (sent, used (tag5, 5, Some (4, 0, 513)))
half is advance (seen, reclaim (tag5, low append 0))
second is advance (half, post (tag6, (5, 6, 0), shape))
returned6 is advance (second, used (tag6, 6, Some (5, 0, 513)))
done is advance (returned6, reclaim (tag6, high append 0))
"""
        self.compare_root(setup, [
            ("inspect-frame reading", expected(6146)),
            ("decode (current, delivery (half, owner))", ABSENT),
            ("inspect-frame half", expected(6147)),
            ("decode (current, delivery (done, owner))", geometry(PARTITION)),
            ("phase (consume (done, owner))", "Idle"),
        ])

    def compare_root(self, setup, checks):
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("session", display(Some((7, 3, 25165824, 512, 512)))),
            ("pieces (ready, 512)", "Some (0, 4096, 512)"),
            ("whole", display(Some(DISK))),
            ("volume", display(Some(PARTITION))),
        ] + checks
        calls, answers = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, CRC32, CRC, BLOCK, GPT, EXT4, DIRECTORY, EXTENTS, VIRTIO, CONFIG]
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        self.compare_text(body, libraries, modules, "(" + ", ".join(answers) + ")", check_file=True)


if __name__ == "__main__":
    unittest.main()
