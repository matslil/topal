"""TK-DEC-725. Follow one assigned interval from identity into ext4."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS
from test_gpt import GPT, PAD, GptComparison, changed, header, mbr
from test_gpt_read import table
from test_q35_root_plan import PROBE, PROBE_TEMPLATE, PUBLISH, REPLY, SESSION
from test_virtio_message import SECTOR_RECEIPTS, expected
from test_virtio_root import PARTITION


TABLE = """
ask-table is drivers gpt discovery-request
accept-table is drivers gpt discovery-return
release-table is drivers gpt discovery-handoff
reader is transport virtio-block selected-reader
report is transport virtio-block reader-report
ack is transport virtio-block reader-acknowledged
source-table is select-source active
scan1 is drivers gpt selected-discovery (scan bound, 128)
"""
START_ROOT = """
prepare is filesystems ext4 prepare-selected-root
stage is filesystems ext4 root-preparation-phase
ask is filesystems ext4 root-preparation-request
root-state is prepare selected
primary-read is ask root-state
first is reader (available, primary-read)
"""


class Q35RootLoad(GptComparison):
    def compare_root(self, cases, setup):
        controls = [
            ("drivers block-read block-range? (0, 25165824, 25165824)", "true"),
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
        ]
        calls, answers = zip(*controls, *cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        modules = [BOARD, CRC32, CRC, BLOCK, TICKETS, GPT, EXT4, DIRECTORY, EXTENTS, VIRTIO]
        self.compare_text(body, libraries, modules, "(" + ", ".join(answers) + ")", check_file=True)

    def discovery(self, *, count=4, damaged=False, setup=PROBE):
        entries = table(count, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        primary = header(count=count, checksum=crc32(entries))
        if damaged:
            entries = changed(entries, len(entries) - 1)
        pages = [entries[i:i+512].ljust(512, b"\0") for i in range(0, len(entries), 512)]
        text = PAD + setup + REPLY + PUBLISH + SECTOR_RECEIPTS + TABLE
        # Supply only ordinal, publication, completion and reclaimed data.
        # The scan owns all logical requests, including the last short page.
        for i, data in enumerate([mbr(), primary, *pages], 2):
            text += self.bind(f"sector{i}", data) + f"""
request{i} is ask-table scan{i-1}
reader{i} is reader (port{i-1}, request{i})
done{i} is transfer (reader{i}, receipts ({i}, sector{i}))
scan{i} is accept-table (scan{i-1}, report (done{i}, request{i}))
port{i} is ack (done{i}, request{i})
"""
        return text + f"""
completed is scan{i}
available is port{i}
result is release-table (completed, source-table)
selected is publish (active, result)
""" + START_ROOT

    def test_primary(self):
        self.compare_root([
            ("inspect-frame reader2", expected(0, ticket=56)),
            ("inspect-frame reader3", expected(1, ticket=57)),
            ("inspect-frame reader4", expected(2, ticket=58)),
            ("phase available", "Idle"),
            ("selected", display(Some((PARTITION, 59, 74, 1024)))),
            ("stage root-state", "ReadingRootInode"),
            ("primary-read", display(Some((PARTITION, (59, 1024, 1024, 1024))))),
            ("inspect-frame first", expected(6146, ticket=59)),
        ], self.discovery())

    def test_short_page(self):
        self.compare_root([
            ("release-table (scan4, source-table)", "None"),
            ("inspect-frame reader5", expected(3, ticket=59)),
            ("selected", display(Some((PARTITION, 60, 74, 1024)))),
            ("inspect-frame first", expected(6146, ticket=60)),
        ], self.discovery(count=5))

    def test_bad_table(self):
        self.compare_root([
            ("drivers gpt discovery-phase completed", "InvalidTable"),
            ("phase available", "Idle"),
            ("selected", "None"),
            ("stage root-state", "PreparationRefused"),
            ("primary-read", "None"),
            ("inspect-frame first", "None"),
            ("phase (transport virtio-block refused-port first)", "Idle"),
        ], self.discovery(count=5, damaged=True))

    def test_short_budget(self):
        setup = PROBE_TEMPLATE.format(session=display(SESSION), request=display((7, 3, 55, 63, 90)))
        self.compare_root([
            ("assignment remaining", display((7, 3, 63, 90))),
            ("drivers gpt discovery-phase completed", "PartitionReady"),
            ("selected", display(Some((PARTITION, 60, 63, 1024)))),
            ("stage root-state", "PreparationRefused"),
            ("inspect-frame first", "None"),
        ], self.discovery(count=5, setup=setup))


if __name__ == "__main__":
    unittest.main()
