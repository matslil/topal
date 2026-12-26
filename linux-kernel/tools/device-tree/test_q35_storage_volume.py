"""TK-DEC-758. One synthetic Q35 queue through a full primary GPT."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_q35_storage import DISK, IDENTITY, READY, STORAGE
from test_q35_storage_scan import BEGIN, VOLUME, frame
from test_virtio_config import CONFIG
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
none : List (Int, List Int) is Empty
prefix is none append (2, protective) append (3, primary) append (4, initial-page)
after-first is prefix fold (scan1, port1) { (attempt, open), (i, data) } take-page (attempt, perform (open, ask-table attempt, sector-reply (i, data)))
middle is collect (5 iterate ({ i } i + 1) take-while ({ i } i < 35))
before-last is middle fold after-first { (attempt, open), i } take-page (attempt, perform (open, ask-table attempt, sector-reply (i, z9)))
last-key is ask-table (table-of before-last)
last-read is reader (port-of before-last, last-key)
collect-read is transport virtio-block reader-handoff
last-return is collect-read (transfer (last-read, sector-reply (35, last-page)), last-key)
finished is take-page (table-of before-last, last-return)
handed is finish (table-of finished, origin (plan, storage))
partition is publish ((plan, storage), handed)
"""


class Q35StorageVolume(GptComparison):
    def records(self):
        data = table(128, (1, 21, 6144, 10239), (2, 22, 256, 6143), (128, 23, 10240, 10240))
        primary = header(count=128, checksum=crc32(data))
        return (PAD + SETUP + LAYOUT + READY + RESERVE + IDENTITY + BEGIN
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


if __name__ == "__main__":
    unittest.main()
