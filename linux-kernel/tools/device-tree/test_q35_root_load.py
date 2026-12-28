"""TK-DEC-725. Follow one assigned interval from identity into ext4."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC, crc32c
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, header_bytes
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import ONES, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_prepare import THREE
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
PRIMARY = """
receive is filesystems ext4 root-preparation-return
release-groups is filesystems ext4 selected-root-groups
view is filesystems ext4 grouped-root-view
low is transfer (first, receipts (5, superblock select-index (0 .. 512)))
waiting is receive (root-state, report (low, primary-read))
high is transfer (low, receipts (6, superblock select-index (512 .. 1024)))
state6 is receive (waiting, report (high, primary-read))
port6 is ack (high, primary-read)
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

    def primary(self, changes=None):
        data = header_bytes(sealed(THREE | (changes or {})))
        return self.discovery() + self.bind("superblock", data) + PRIMARY

    def test_recovery(self):
        self.compare_root([
            ("inspect-frame low", expected(6147, ticket=59)),
            ("ask waiting", display(Some((PARTITION, (59, 1024, 1024, 1024))))),
            ("stage state6", "PrimaryRefused"),
            ("ask state6", "None"),
            ("phase port6", "Idle"),
            ("view (release-groups (state6, selected))", "None"),
        ], self.primary({96: 0x246}))

    def metadata(self, *, block_crc=0, inode_crc=0):
        # All three descriptor slices refer to one immutable sector.
        rows = (descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
                + descriptor(1, bitmap=25, allocation=26, start=27, width=32, block_crc=block_crc)
                + descriptor(2, bitmap=43, allocation=44, start=45, width=32, bitmap_crc=inode_crc))
        item = inode(mapping=leaf((0, 1, 100)), size=1024, sectors=2)
        text = (self.primary() + self.bind("rows", rows.ljust(512, b"\0"))
                + self.bind("allocated", BITS.ljust(512, b"\0"))
                + self.bind("directory", bytes(256) + item))
        for i, payload in enumerate(("rows", "allocated", "directory", "rows", "rows"), 7):
            text += f"""
request{i} is ask state{i-1}
reader{i} is reader (port{i-1}, request{i})
done{i} is transfer (reader{i}, receipts ({i}, {payload}))
state{i} is receive (state{i-1}, report (done{i}, request{i}))
port{i} is ack (done{i}, request{i})
"""
        return text

    def test_directory(self):
        root = (*PARTITION[:4], 2, GENERATION, 1024, 0o755, 2)
        self.compare_root([
            ("inspect-frame low", expected(6147, ticket=59)),
            ("inspect-frame reader7", expected(6148, ticket=60)),
            ("inspect-frame reader8", expected(6152, ticket=61)),
            ("inspect-frame reader9", expected(6160, ticket=62)),
            ("stage state9", "ReadingGroups"),
            ("inspect-frame reader10", expected(6148, ticket=63)),
            ("inspect-frame reader11", expected(6148, ticket=64)),
            ("view (release-groups (state10, selected))", "None"),
            ("stage state11", "DirectoryPrepared"),
            ("ask state11", "None"),
            ("phase port11", "Idle"),
            ("view (release-groups (state11, changed))", "None"),
            ("view (release-groups (state11, selected))", display(Some(root))),
        ], self.metadata() + """
changed is publish ((bound, Some (7, 4, 25165824, 512, 512)), result)
""")

    def test_file(self):
        prefix = marked({65, 66, 100}, first=65)
        occupied = marked({13, 64})
        page = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(141, b"hello", 1, 988))
        item = inode(141, mode=0o100755, size=5, sectors=2, mapping=leaf((0, 1, 150)))
        root = (*PARTITION[:4], 2, GENERATION, 1024, 0o755, 2)
        version = (*PARTITION[:4], 141, GENERATION, 5, 0o755, 2)
        intent = (7, Some(b"hello"), 1, False, False, True, 3)
        text = self.metadata(block_crc=crc32c(prefix, SEED), inode_crc=crc32c(occupied, SEED))
        text += (ONES + self.bind("prefix", prefix) + self.bind("page", page)
                 + self.bind("members", occupied.ljust(512, b"\0"))
                 + self.bind("target", item.ljust(512, b"\0")))
        text += f"""
lookup is filesystems ext4 selected-root-open
query is filesystems ext4 component-request
accept is filesystems ext4 component-return
retained is filesystems ext4 component-delegation
opening is filesystems ext4 component-open
backing is filesystems ext4 open-backing
mask is prefix concat (ones9 select-index (8 .. 1024))
filename : List Int is {display(b"hello")}
intent is (7, Some filename, 1, false, false, true, 3)
permit is Some (intent, {display(root)})
file-grant is Some (intent, {display(version)})
component11 is lookup ((state11, selected), (Some intent, permit))
"""
        # Two split block reads, then the member bitmap and inode slice.
        for i, payloads in [(12, ["mask select-index (0 .. 512)", "mask select-index (512 .. 1024)"]),
                            (14, ["page select-index (0 .. 512)", "page select-index (512 .. 1024)"]),
                            (16, ["members"]), (17, ["target"])]:
            text += f"""
request{i} is query component{i-1}
reader{i} is reader (port{i-1}, request{i})
"""
            for j, payload in enumerate(payloads, i):
                if j != i:
                    text += f"reader{j} is done{j-1}\n"
                text += f"done{j} is transfer (reader{j}, receipts ({j}, {payload}))\n"
            text += f"""
component{j} is accept (component{i-1}, report (done{j}, request{i}))
port{j} is ack (done{j}, request{i})
"""
        self.compare_root([
            ("inspect-frame reader12", expected(6194, ticket=65)),
            ("inspect-frame reader13", expected(6195, ticket=65)),
            ("inspect-frame reader14", expected(6344, ticket=66)),
            ("inspect-frame reader15", expected(6345, ticket=66)),
            ("inspect-frame reader16", expected(6232, ticket=67)),
            ("inspect-frame reader17", expected(6240, ticket=68)),
            ("retained component16", "None"),
            ("retained component17", display(Some(intent))),
            ("backing (opening (component17, permit))", "None"),
            ("backing (opening (component17, file-grant))", display(Some((1, version, version)))),
            ("phase port17", "Idle"),
        ], text)


if __name__ == "__main__":
    unittest.main()
