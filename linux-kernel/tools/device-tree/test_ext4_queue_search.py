"""TK-EXT4-SEARCH-001. Follow one synthetic Q35 queue from the primary to a name."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_blocks import FULL, ONES, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import entries, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, ROOT_TABLE, changed, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_load import QUEUE, SCHEDULED, SCHEDULED_SLOT, VIEW, request
from test_virtio_message import expected as frame


# The previous five submissions supplied root inode 2. Subsequent
# receipts identify queue submissions only. All positions, tickets and
# byte counts in the frame assertions are independent expectations.
READ_MASK = """mask-start is begin (slot-port, mask)
first-mask is prefix concat (ones8 select-index (16 .. 512))
mask-first is transfer (mask-start, receipts (6, first-mask))
middle is collect (1 iterate ({ i } i + 1) take-while ({ i } i < 7))
mask-last is middle fold mask-first { state, i } transfer (state, receipts (6 + i, ones8))
mask-part is report (mask-last, mask)
mask-done is transfer (mask-last, receipts (13, ones8))
mask-report is report (mask-done, mask)"""
READ_PAGE = """page-start is begin (ack (mask-done, mask), page)
first-page is head-bytes concat (pad8 select-index (64 .. 512))
last-page is (pad8 select-index (0 .. 500)) concat tail-bytes
page-first is transfer (page-start, receipts (14, first-page))
page-last is middle fold page-first { state, i } transfer (state, receipts (14 + i, pad8))
page-part is report (page-last, page)
page-done is transfer (page-last, receipts (21, last-page))
page-report is report (page-done, page)"""
START_CHILD = """page-port is ack (page-done, page)
child-start is begin (page-port, child)
"""
READ_CHILD = """
# The requested inode fills the first half of the sector. The second
# half has different bytes and must stay outside the delivery.
child-done is transfer (child-start, receipts (22, record-bytes concat ones7))
child-report is report (child-done, child)"""
SEARCH = """
slot-port is ack (slot-done, slot)
walk is filesystems ext4 root-search (entry, wanted)
next-read is filesystems ext4 root-walk-read
advance is filesystems ext4 root-walk-return
answer is filesystems ext4 search-result
found? is filesystems ext4 member-found?
member is filesystems ext4 member-read
mask is next-read (walk, (15, 4096))
""" + READ_MASK + """
mapped is advance ((walk, 15, 4096), mask-report delivered)
page is next-read (mapped, (16, 4096))
""" + READ_PAGE + """
searched is advance ((mapped, 16, 4096), page-report delivered)
selected is answer searched
child is member (selected, (17, 256))
""" + START_CHILD
TARGET = READ_CHILD + """
verified is filesystems ext4 member-target ((selected, 17, 256), child-report delivered)
"""

# TK-DEC-541. Only the loader supplies the three selections. Pass
# both partial reports through it before completing the same reads.
LOAD_COMPONENT = """
lookup is filesystems ext4 component-load (walk, (15, 18, 4096))
ask-component is filesystems ext4 component-request
resume is filesystems ext4 component-return
mask is ask-component lookup
""" + READ_MASK + """
waiting-mask is resume (lookup, mask-part)
mapped is resume (waiting-mask, mask-report)
page is ask-component mapped
""" + READ_PAGE + """
waiting-page is resume (mapped, page-part)
searched is resume (waiting-page, page-report)
child is ask-component searched
""" + START_CHILD + READ_CHILD + """
loaded is resume (searched, child-report)
verified is filesystems ext4 component-target loaded
pick is filesystems ext4 member-open
backing is filesystems ext4 open-backing
"""
COMPONENT = """
slot-port is ack (slot-done, slot)
intent is (7, Some wanted, 9, false, false, false, 0)
walk is filesystems ext4 open-root (entry, (Some intent, Some (intent, root-id)))
""" + LOAD_COMPONENT + """
opened is pick (verified, (Some intent, Some (intent, file-id)))
wrong is pick (verified, (Some intent, Some (intent, root-id)))
"""


def selection(ticket, offset, length=4096):
    return display(Some((REGION, (ticket, offset, length, length))))


class QueueComparison(HeaderComparison):
    show_stages = True

    def queue_records(self, name, *, bad_tail=False, allocation=FULL, table=ROOT_TABLE):
        bits = marked({2, 11, 13})
        row = descriptor(start=table, bitmap_crc=crc32c(bits, SEED),
                         block_crc=crc32c(allocation, SEED))
        page = sealed_leaf(entries(4096))
        if bad_tail:
            page = changed(page, 4095)
        self.assertEqual(page[64:-12], bytes(4096 - 76))
        # Share the fixed zero-filled middle with the sector provider.
        return (QUEUE + self.bind("desc", row) + self.bind("bits", bits)
                + self.bind("item", inode(mapping=leaf((0, 1, 20))))
                + SCHEDULED + SCHEDULED_SLOT + ONES
                + self.bind("wanted", name) + self.bind("prefix", allocation)
                + self.bind("head-bytes", page[:64]) + self.bind("tail-bytes", page[-12:]))

    def regular_records(self):
        used = marked({0, 1, 2, 3, 8, 9, 10, 11, 20, 21}, first=0, span=128)
        data = inode(13, mode=0o100644, size=5, mapping=leaf((0, 1, 21)))
        root = (*REGION[:4], 2, GENERATION, 4096, 0o755, 2)
        version = (*REGION[:4], 13, GENERATION, 5, 0o644, 2)
        setup = self.queue_records(b"shell", allocation=used) + self.bind("record-bytes", data)
        setup += f"root-id is {display(root)}\nfile-id is {display(version)}\n"
        return setup, data, version


class Ext4QueueSearch(QueueComparison):
    def queue_source(self, name, **options):
        return self.queue_records(name, **options) + SEARCH

    def test_component(self):
        setup, data, version = self.regular_records()
        self.compare_headers([
            ("filesystems ext4 root-load-phase finished", "RootReady"),
            ("mask", selection(15, 8192)),
            ("mask-part waiting", "true"),
            ("ask-component waiting-mask", selection(15, 8192)),
            ("page", selection(16, 81920)),
            ("page-part waiting", "true"),
            ("ask-component waiting-page", selection(16, 81920)),
            ("child", display(Some((REGION, (17, 35840, 256, 4096))))),
            ("inspect-frame child-start", frame(2118, ticket=17)),
            ("child-report delivered", display(Some((REGION, 17, 35840, 256, data)))),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 component-phase loaded", "ComponentReady"),
            ("ask-component loaded", "None"),
            ("backing wrong", "None"),
            ("backing opened", display(Some((9, version, version)))),
        ], setup + COMPONENT, fields={"header": sealed()}, board=True)

    def search(self, name, found, *, bad_tail=False):
        setup = self.queue_source(name, bad_tail=bad_tail)
        self.compare_headers([
            ("first-request", request(11, 1024, 1024)),
            ("partial waiting", "true"),
            ("partial delivered", "None"),
            ("row", request(12, 4096, 64)),
            ("bitmap", request(13, 12288, 8)),
            ("slot", request(14, 33024, 256)),
            ("filesystems ext4 root-load-phase finished", "RootReady"),
            ("query finished", "None"),
            ("filesystems ext4 root-view entry", VIEW),
            ("next-read (walk, (14, 4096))", "None"),
            ("mask", selection(15, 8192)),
            ("inspect-frame mask-start", frame(2064, ticket=15)),
            ("inspect-frame mask-last", frame(2071, ticket=15)),
            ("mask-part waiting", "true"),
            ("mask-part delivered", "None"),
            ("found? (answer mapped)", "None"),
            ("page", selection(16, 81920)),
            ("inspect-frame page-start", frame(2208, ticket=16)),
            ("inspect-frame page-last", frame(2215, ticket=16)),
            ("page-part waiting", "true"),
            ("page-part delivered", "None"),
            ("page-report waiting", "false"),
            ("transport virtio-block port-phase page-port", "Idle"),
            ("filesystems ext4 root-walk-failed? searched", display(bad_tail)),
            ("filesystems ext4 root-walk-rows searched", "None"),
            ("found? selected", display(found)),
            ("member (selected, (16, 256))", "None"),
            ("child", selection(17, 35328, 256) if found == Some(True) else "None"),
            ("inspect-frame child-start", frame(2117, ticket=17) if found == Some(True) else "None"),
        ], setup, fields={"header": sealed()}, board=True)

    def test_found(self):
        self.search(b"bin", Some(True))

    def test_missing(self):
        self.search(b"Bin", Some(False))

    def test_invalid_tail(self):
        self.search(b"bin", None, bad_tail=True)

    def check_member(self, number, expected):
        # Both slots are allocated. Only the identity covered by the
        # checksum differs. Ticket 17 and the sector remain unchanged.
        used = marked({0, 1, 2, 3, 8, 9, 10, 11, 20, 21}, first=0, span=128)
        data = inode(number, generation=GENERATION + 1, mapping=leaf((0, 1, 21)))
        setup = self.queue_source(b"bin", allocation=used) + self.bind("record-bytes", data)
        self.compare_headers([
            ("found? selected", "Some true"),
            ("child", selection(17, 35328, 256)),
            ("inspect-frame child-start", frame(2117, ticket=17)),
            ("child-report waiting", "false"),
            ("child-report delivered", display(Some((REGION, 17, 35328, 256, data)))),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 target-info verified", display(expected)),
        ], setup + TARGET, fields={"header": sealed()}, board=True)

    def test_member(self):
        facts = (4, 0o40755, 2, 4096, 0x80000, GENERATION + 1)
        self.check_member(11, Some((b"bin", 11, 4, facts)))

    def test_other_inode(self):
        self.check_member(13, None)

    def test_relocated(self):
        # Move only the four table blocks. The descriptor carries the
        # location and the revised checksum of the allocation bitmap.
        used = marked({0, 1, 2, 3, 16, 17, 18, 19, 20, 21}, first=0, span=128)
        data = inode(11, generation=GENERATION + 1, mapping=leaf((0, 1, 21)))
        facts = (4, 0o40755, 2, 4096, 0x80000, GENERATION + 1)
        setup = self.queue_source(b"bin", allocation=used, table=16)
        setup += self.bind("record-bytes", data) + TARGET
        # Compare the same record at its old offset without a second transfer.
        setup += f"""
old-slot is Some ({display(REGION)}, 17, 35328, 256, record-bytes)
old-target is filesystems ext4 member-target ((selected, 17, 256), old-slot)
"""
        self.compare_headers([
            ("bitmap", request(13, 12288, 8)),
            ("slot", request(14, 65792, 256)),
            ("inspect-frame reading-slot", frame(2176, ticket=14)),
            ("filesystems ext4 root-view entry", VIEW),
            ("mask", selection(15, 8192)),
            ("page", selection(16, 81920)),
            ("child", selection(17, 68096, 256)),
            ("inspect-frame child-start", frame(2181, ticket=17)),
            ("child-report delivered", display(Some((REGION, 17, 68096, 256, data)))),
            ("transport virtio-block port-phase (ack (child-done, child))", "Idle"),
            ("filesystems ext4 target-info verified", display(Some((b"bin", 11, 4, facts)))),
            ("filesystems ext4 target-info old-target", "None"),
        ], setup, fields={"header": sealed()}, board=True)


if __name__ == "__main__":
    unittest.main()
