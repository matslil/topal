"""TK-DEC-758/759. One synthetic Q35 queue through GPT and ext4 inode 2."""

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
from test_q35_storage import DISK, IDENTITY, READY, STORAGE
from test_q35_storage_scan import BEGIN, CHANGED, VOLUME, frame
from test_virtio_config import CONFIG
from test_virtio_message import expected as frame_bytes
from test_virtio_pci import LAYOUT, PCI, SETUP


MODULES = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
RESERVE = """
fund is board q35-storage reserve-startup
assigned is fund (storage, ((7, 3, 55, 100), 128, 4, 1024))
following is drivers block-tickets reserve-on-device (remaining assigned, Some (7, 3, 94, 100, 100))
"""
# The fixture supplies only the submission number and invented bytes.
# Request keys, port progress, slot checks and tickets belong to Topal.
PAGES = """
sector-reply is fn (
  ordinal : Int, bytes : List Int
) -> (((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)), ((Int, Int, Int, Int), Int, Optional (Int, Int, Int)), ((Int, Int, Int, Int), List Int))
  key is (7, 3, 42, ordinal)
  slot is ordinal - 1
  posted is (key, (slot, ordinal, 0), (0, 512, 512))
  seen is (key, ordinal, Some (slot, 0, 513))
  (posted, seen, (key, bytes append 0))

take-page : Function is { attempt, collected } (drivers gpt discovery-return (attempt, transport virtio-block handoff-report collected), transport virtio-block handoff-port collected)
perform : Function is { open, request, replies } transport virtio-block reader-handoff (transport virtio-block reader-transfer (transport virtio-block selected-reader (open, request), replies), request)
table-of : Function is { (attempt, open) } attempt
port-of : Function is { (attempt, open) } open
request-on : Function is { attempt, owner, present } drivers gpt selected-discovery-request (attempt, board q35-storage current-table (owner, present))
none : List (Int, List Int) is Empty
prefix is none append (2, protective) append (3, primary) append (4, initial-page)
after-first is prefix fold (scan1, port1) { (attempt, open), (i, data) } take-page (attempt, perform (open, request-on (attempt, plan, storage), sector-reply (i, data)))
middle is collect (5 iterate ({ i } i + 1) take-while ({ i } i < 35))
before-last is middle fold after-first { (attempt, open), i } take-page (attempt, perform (open, request-on (attempt, plan, storage), sector-reply (i, z9)))
last-key is request-on (table-of before-last, plan, storage)
last-read is reader (port-of before-last, last-key)
collect-read is transport virtio-block reader-handoff
last-return is collect-read (transfer (last-read, sector-reply (35, last-page)), last-key)
finished is take-page (table-of before-last, last-return)
handed is finish (table-of finished, origin (plan, storage))
partition is publish ((plan, storage), handed)
"""
ROOT = """
prepare is filesystems ext4 prepare-selected-root
ask-root is filesystems ext4 selected-root-request
receive-root is filesystems ext4 root-preparation-return
release-groups is filesystems ext4 selected-root-groups
root-view is filesystems ext4 grouped-root-view
phase-root is filesystems ext4 root-preparation-phase
port-state is transport virtio-block port-phase
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
state35 is prepare partition
port35 is port-of finished
primary-token is (7, 3, 42, 36)
primary-post is (primary-token, (35, 36, 0), (1, 512, 512))
primary-used is (primary-token, 36, Some (35, 0, 1025))
primary-reply is (primary-post, primary-used, (primary-token, superblock append 0))
"""


class Q35StorageVolume(GptComparison):
    def records(self):
        data = table(128, (1, 21, 6144, 10239), (2, 22, 256, 6143), (128, 23, 10240, 10240))
        primary = header(count=128, checksum=crc32(data))
        return (PAD + SETUP + LAYOUT + READY + RESERVE + IDENTITY + BEGIN + CHANGED
                + self.bind("protective", mbr()) + self.bind("primary", primary)
                + self.bind("initial-page", data[:512]) + self.bind("last-page", data[-512:])
                + PAGES)

    def test_table(self):
        cases = [
            ("checksums crc32 crc32 (0, z0)", Some(crc32(bytes(1)))),
            ("choice", Some((7, 3, 68, 1))), ("frame stale-read", None),
            ("remaining assigned", (7, 3, 94, 100)),
            ("following remaining", (7, 3, 100, 100)),
            ("table-request plan", (Some((DISK, 1, 56, 94, 1024)), 128)),
            ("ask-table (table-of after-first)", Some((DISK, (59, 1536, 512, 1024)))),
            ("request-on (table-of after-first, plan, changed)", None),
            ("request-on (table-of before-last, plan, lost)", None),
            ("read-frame (reader (port-of before-last, request-on (table-of before-last, plan, lost)))", None),
            ("finish (table-of before-last, origin (plan, storage))", None),
            ("read-frame last-read", frame(89, 33)),
            ("handed", Some(((DISK, 1, (7, 3, 6144, 4096)), (56, 90, 94, 1024)))),
            ("partition", Some((VOLUME, 90, 94, 1024))),
            ("ask-table (table-of damaged)", None),
            ("finish (table-of damaged, origin (plan, storage))", None),
            ("publish ((plan, storage), rejected)", None),
        ]
        calls, expected = zip(*cases, strict=True)
        # A second immutable case with an empty last page. The root
        # entry is unchanged, but slot 128 no longer matches the CRC.
        bad = """
zero-return is collect-read (transfer (last-read, sector-reply (35, z9)), last-key)
damaged is take-page (table-of before-last, zero-return)
rejected is finish (table-of damaged, origin (plan, storage))
"""
        body = self.records() + bad + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, MODULES,
                          display(expected), check_file=True)

    def test_root(self):
        # A single group fits exactly in the reserved four tickets. Inode
        # two occupies the second half of the first inode table sector.
        primary = header_bytes(sealed(SMALL | CLEAN))
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        setup = (self.records() + self.bind("superblock", primary)
                 + self.bind("row-block", row.ljust(512, b"\0"))
                 + self.bind("bitmap-block", BITS.ljust(512, b"\0"))
                 + self.bind("inode-block", bytes(256) + item) + ROOT)
        replies = ("primary-reply", "sector-reply (37, row-block)",
                   "sector-reply (38, bitmap-block)", "sector-reply (39, inode-block)")
        for i, reply in enumerate(replies, 36):
            setup += f"""
query{i} is ask-root (state{i-1}, publish ((plan, storage), handed))
read{i} is reader (port{i-1}, query{i})
return{i} is collect-read (transfer (read{i}, {reply}), query{i})
state{i} is receive-root (state{i-1}, note return{i})
port{i} is channel return{i}
"""
        root = (*VOLUME[:4], 2, GENERATION, 1024, 0o755, 2)
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("choice", display(Some((7, 3, 68, 1)))), ("frame stale-read", "None"),
            ("following remaining", display((7, 3, 100, 100))),
            ("query36", display(Some((VOLUME, (90, 1024, 1024, 1024))))),
            ("read-frame read36", frame_bytes(6146, 2, ticket=90)),
            ("read-frame read37", frame_bytes(6148, ticket=91)),
            ("read-frame read38", frame_bytes(6152, ticket=92)),
            ("read-frame read39", frame_bytes(6160, ticket=93)),
            ("ask-root (state36, publish ((plan, lost), handed))", "None"),
            ("ask-root (state38, publish ((plan, changed), handed))", "None"),
            ("phase-root state39", "DirectoryPrepared"), ("ask-root (state39, partition)", "None"),
            ("port-state port39", "Idle"),
            ("root-view (release-groups (state39, partition))", display(Some(root))),
            ("root-view (release-groups (state39, publish ((plan, lost), handed)))", "None"),
            (f"root-view (release-groups (state39, Some ({display(VOLUME)}, 90, 95, 1024)))", "None"),
        ]
        calls, expected = zip(*cases, strict=True)
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        modules = [BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT,
                   EXT4, DIRECTORY, EXTENTS, VIRTIO, CONFIG, PCI]
        self.compare_text(body, libraries, modules, "(" + ", ".join(expected) + ")",
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
