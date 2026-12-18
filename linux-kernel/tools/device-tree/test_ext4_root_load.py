"""TK-EXT4-ROOT-LOAD-001. Load synthetic root metadata from a pinned volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS
from test_ext4_blocks import FULL_CRC, marked
from test_ext4_descriptor import SEED
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, changed, descriptor, inode
from test_ext4_integrity import sealed
from test_virtio_message import SECTOR_RECEIPTS, expected as frame


START = """
begin is filesystems ext4 root-load
phase is filesystems ext4 root-load-phase
ask is filesystems ext4 root-load-request
accept is filesystems ext4 root-load-return
cancel is filesystems ext4 cancel-root-load
loaded is filesystems ext4 loaded-root
view is filesystems ext4 root-view
volume is Some facts
initial is begin (volume, (11, 15, 1024))
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
"""
RECORDS = """
# Each fixed record is available only at its expected selection.
matches? is fn (
  (source : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int)
) -> Boolean
  (source = region) and (request = (ticket, offset, count, 1024))

provide is fn (
  selection : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, offset : Int, count : Int, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  selection
    None then absent
    Some fields then supply (matches? (fields, (region, ticket, offset, count)), (region, ticket, offset, count, bytes))

supply is fn (
  available : Boolean, fields : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  available
    true then Some fields
    false then absent

empty : List (Int, Int, Int, List Int) is Empty
first is empty append (11, 1024, 1024, header)
pair is first append (12, 4096, 64, desc)
rows is pair append (13, 12288, 8, bits)
all is rows append (14, 33024, 256, item)
"""
LOAD = """
done is records fold initial { state, (ticket, offset, count, bytes) } accept (state, (waiting is false, delivered is provide (ask state, (facts, ticket, offset, count, bytes))))
"""
VIEW = display(Some((*REGION[:4], 2, GENERATION, 4096, 0o755, 2)))

ROOT_VIEW = (*REGION[:4], 2, GENERATION, 4096, 0o755, 3)
ROOT_STAT = f"""
observe is filesystems ext4 mounted-root-stat
entry is loaded (done, volume)
root-id is {display(ROOT_VIEW)}
root-grant is Some (9, root-id)
answer is observe ((entry, Some 9), (root-grant, true))
"""

QUEUE = SECTOR_RECEIPTS + """
open is transport virtio-block open-port
begin is transport virtio-block selected-reader
report is transport virtio-block reader-report
ack is transport virtio-block reader-acknowledged
port is open (Some (disk, (42, 256, 4096, 254, 513)), (0, 0))
start-load is filesystems ext4 root-load
query is filesystems ext4 root-load-request
initial is start-load (volume, (11, 15, 1024))
first-request is query initial
reading is begin (port, first-request)
half is transfer (reading, receipts (1, header select-index (0 .. 512)))
partial is report (half, first-request)
done is transfer (half, receipts (2, header select-index (512 .. 1024)))
complete is report (done, first-request)
"""
READ_ROW = """
reading-row is begin (ack (done, first-request), row)
row-sector is desc concat (pad8 select-index (64 .. 512))
row-done is transfer (reading-row, receipts (3, row-sector))
row-report is report (row-done, row)
"""
READ_MAP = """
reading-map is begin (ack (row-done, row), bitmap)
map-sector is bits concat (pad8 select-index (8 .. 512))
map-done is transfer (reading-map, receipts (4, map-sector))
map-report is report (map-done, bitmap)
map-port is ack (map-done, bitmap)
"""
READ_SLOT = """
reading-slot is begin (map-port, slot)
slot-done is transfer (reading-slot, receipts (5, pad7 concat item))
slot-report is report (slot-done, slot)
"""
QUEUE_MAP = """
# Select each subsequent read with the decoder of the previous record.
primary is decode ((volume, 11), complete delivered)
row is filesystems ext4 descriptor-read (primary, (0, 12, 1024))
""" + READ_ROW + """
group is filesystems ext4 group-descriptor ((primary, 0, 12, 1024), row-report delivered)
bitmap is filesystems ext4 inode-bitmap-read (group, (13, 1024))
""" + READ_MAP + """
observed is filesystems ext4 inode-bitmap ((group, 13, 1024), map-report delivered)
slot is filesystems ext4 root-read (observed, (14, 1024))
"""
SCHEDULED = """
# The owner uses only the loader's selection for both admission and
# consumption. The provider has observations for each submission.
accept is filesystems ext4 root-load-return
after-header is accept (initial, complete)
row is query after-header
""" + READ_ROW + """
after-row is accept (after-header, row-report)
bitmap is query after-row
""" + READ_MAP + """
after-map is accept (after-row, map-report)
slot is query after-map
"""
SCHEDULED_SLOT = READ_SLOT + """
finished is accept (after-map, slot-report)
entry is filesystems ext4 loaded-root (finished, volume)
"""
QUEUE_REPORTS = f"""
# Use the selections checked in test_queue, varying only the last
# ticket. Pass the reader reports to the loader in order.
facts is {display(REGION)}
row is Some (facts, (12, 4096, 64, 1024))
bitmap is Some (facts, (13, 12288, 8, 1024))
slot is Some (facts, (slot-ticket, 33024, 256, 1024))
""" + READ_ROW + READ_MAP + READ_SLOT + """
empty : List (Boolean, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)) is Empty
prefix is empty append (partial waiting, partial delivered)
primary is prefix append (complete waiting, complete delivered)
pair is primary append (row-report waiting, row-report delivered)
rows is pair append (map-report waiting, map-report delivered)
reports is rows append (slot-report waiting, slot-report delivered)
accept is filesystems ext4 root-load-return
finished is reports fold initial { state, (busy, reply) } accept (state, (waiting is busy, delivered is reply))
entry is filesystems ext4 loaded-root (finished, volume)
"""


def request(ticket, offset, length):
    return display(Some((REGION, (ticket, offset, length, 1024))))


class Ext4RootLoad(HeaderComparison):
    show_stages = True

    def test_admission(self):
        wrong = [(0, 15, 1024), (11, 14, 1024), (11, 15, 1023), (11, 10, 1024)]
        cases = [(f"phase (begin (volume, {display(grant)}))", "LoadRefused") for grant in wrong]
        for i, bad in enumerate((0, -1, 1, 1536, 0, 511)):
            region = list(REGION)
            region[i] = bad
            cases.append((f"phase (begin (Some {display(tuple(region))}, grant))", "LoadRefused"))
        self.compare_headers(cases + [
            ("phase (begin (absent, grant))", "LoadRefused"),
            ("phase initial", "LoadingMetadata"),
            ("ask initial", request(11, 1024, 1024)),
            ("view (loaded (initial, volume))", "None"),
        ], START + """
grant is (11, 15, 1024)
absent : Optional (Int, Int, Int, Int, Int, Int) is None
""")

    def records(self, bits=BITS, *, row=None, item=None, source="all"):
        if row is None:
            row = descriptor(bitmap_crc=crc32c(bits, SEED))
        return (START + self.bind("desc", row) + self.bind("bits", bits)
                + self.bind("item", inode() if item is None else item) + RECORDS
                + f"records is {source}\n" + LOAD)

    def test_root(self):
        self.compare_headers([
            ("ask initial", request(11, 1024, 1024)),
            ("phase done", "RootReady"),
            ("ask done", "None"),
            ("view (loaded (done, volume))", VIEW),
            ("view (loaded (done, changed))", "None"),
            ("view (loaded (done, newer))", "None"),
            ("phase (cancel done)", "RootReady"),
        ], self.records() + """
changed is Some (7, 3, 1048576, 2097152, 512, 1024)
newer is Some (7, 4, 1048576, 2097152, 512, 512)
""", fields={"header": sealed()})

    def test_root_stat(self):
        # TK-DEC-561. Mount 9 is independent of the volume's storage ID.
        item = inode(links=3, mapping=leaf((0, 1, 20)), uid=0x11223344, gid=0xAABBCCDD,
                     times=((-1, 3999999996), (13, 16), (5, 24)))
        storage = (0x11223344, 0xAABBCCDD, 4096, 8)
        stamps = (-1, 999999999, 13, 4, 5, 6)
        self.compare_headers([
            ("phase done", "RootReady"),
            ("ask done", "None"),
            ("answer", display(Some(((9, ROOT_VIEW), storage, stamps)))),
            ("observe ((entry, absent), (root-grant, true))", "None"),
            ("observe ((entry, Some 7), (root-grant, true))", "None"),
            ("observe ((entry, Some 0), (Some (0, root-id), true))", "None"),
            ("observe ((entry, Some 9), (no-grant, true))", "None"),
            ("observe ((entry, Some 9), (root-grant, false))", "None"),
            ("observe ((entry, Some 9), (Some (9, prior), true))", "None"),
            ("observe ((entry, Some 9), (Some (9, other), true))", "None"),
            ("observe ((loaded (initial, volume), Some 9), (root-grant, true))", "None"),
            ("observe ((loaded (done, newer), Some 9), (root-grant, true))", "None"),
        ], self.records(item=item) + ROOT_STAT + f"""
absent : Optional Int is None
no-grant : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
prior is {display((*ROOT_VIEW[:5], GENERATION - 1, *ROOT_VIEW[6:]))}
other is {display((*ROOT_VIEW[:4], 11, *ROOT_VIEW[5:]))}
newer is Some (7, 4, 1048576, 2097152, 512, 512)
""", fields={"header": sealed()})

    def test_root_stat_flags(self):
        self.compare_headers([
            ("phase done", "RootReady"),
            ("view entry", display(Some(ROOT_VIEW))),
            ("answer", "None"),
        ], self.records(item=inode(links=3, flags=0x81000)) + ROOT_STAT,
           fields={"header": sealed()})

    def test_root_stat_time(self):
        item = inode(links=3, times=((1, 4000000000), (0, 0), (0, 0)))
        self.compare_headers([
            ("phase done", "RootReady"),
            ("view entry", display(Some(ROOT_VIEW))),
            ("answer", "None"),
        ], self.records(item=item) + ROOT_STAT, fields={"header": sealed()})

    def test_board(self):
        # A checksummed primary crosses two queue submissions. Only
        # after both can the loader request the group descriptor.
        self.compare_headers([
            ("first-request", request(11, 1024, 1024)),
            ("inspect-frame reading", frame(2050)),
            ("partial waiting", "true"),
            ("partial delivered", "None"),
            ("inspect-frame half", frame(2051)),
            ("next-request", request(12, 4096, 64)),
            ("inspect-frame following", frame(2056, ticket=12)),
            ("filesystems ext4 root-view (filesystems ext4 loaded-root (second, volume))", "None"),
        ], QUEUE + """
accept is filesystems ext4 root-load-return
second is accept (initial, complete)
next-request is query second
following is begin (ack (done, first-request), next-request)
""", fields={"header": sealed()}, board=True)

    def queue_data(self, bits):
        row = descriptor(bitmap_crc=crc32c(bits, SEED), block_crc=FULL_CRC)
        return QUEUE + self.bind("desc", row) + self.bind("bits", bits)

    def test_queue(self):
        data = inode(mapping=leaf((0, 1, 20)))
        self.compare_headers([
            ("first-request", request(11, 1024, 1024)),
            ("inspect-frame reading", frame(2050)),
            ("partial waiting", "true"),
            ("partial delivered", "None"),
            ("inspect-frame half", frame(2051)),
            ("row", request(12, 4096, 64)),
            ("inspect-frame reading-row", frame(2056, ticket=12)),
            ("bitmap", request(13, 12288, 8)),
            ("inspect-frame reading-map", frame(2072, ticket=13)),
            ("slot", request(14, 33024, 256)),
            ("inspect-frame reading-slot", frame(2112, ticket=14)),
            ("transport virtio-block port-phase (ack (slot-done, slot))", "Idle"),
            ("filesystems ext4 root-view entry", VIEW),
            ("filesystems ext4 root-walk-failed? listing", "true"),
            ("next-read (walk, (14, 4096))", "None"),
            ("next-read (walk, (15, 4096))", display(Some((REGION, (15, 8192, 4096, 4096))))),
        ], self.queue_data(BITS) + QUEUE_MAP + self.bind("item", data) + READ_SLOT + """
entry is filesystems ext4 allocated-root ((observed, 14, 1024), slot-report delivered)
# TK-DEC-477 and TK-DEC-495 distinguish listing from looking up bin.
listing is filesystems ext4 root-walk entry
name : List Int is Entry (98, Entry (105, Entry (110, Empty)))
walk is filesystems ext4 root-search (entry, name)
next-read is filesystems ext4 root-walk-read
""", fields={"header": sealed()}, board=True)

    def test_queue_free(self):
        # Clear only inode 2 and recalculate both checksums. No fifth receipt.
        free = bytes([BITS[0] & ~2]) + BITS[1:]
        self.compare_headers([
            ("inspect-frame reading-map", frame(2072, ticket=13)),
            ("filesystems ext4 inode-allocated? (observed, 2)", "Some false"),
            ("slot", "None"),
            ("transport virtio-block port-phase map-port", "Idle"),
            ("inspect-frame (begin (map-port, slot))", "None"),
        ], self.queue_data(free) + QUEUE_MAP, fields={"header": sealed()}, board=True)

    def check_queue_reports(self, ticket, phase, view):
        data = inode(mapping=leaf((0, 1, 20)))
        setup = self.queue_data(BITS) + self.bind("item", data) + f"slot-ticket is {ticket}\n"
        self.compare_headers([
            ("first-request", request(11, 1024, 1024)),
            ("partial waiting", "true"),
            ("partial delivered", "None"),
            ("inspect-frame reading-slot", frame(2112, ticket=ticket)),
            ("slot-report delivered", display(Some((REGION, ticket, 33024, 256, data)))),
            ("transport virtio-block port-phase (ack (slot-done, slot))", "Idle"),
            ("filesystems ext4 root-load-phase finished", phase),
            ("query finished", "None"),
            ("filesystems ext4 root-view entry", view),
        ], setup + QUEUE_REPORTS, fields={"header": sealed()}, board=True)

    def test_queue_reports(self):
        self.check_queue_reports(14, "RootReady", VIEW)

    def test_queue_wrong_ticket(self):
        # A complete read under another ticket cannot finish this load.
        self.check_queue_reports(15, "MetadataUnavailable", "None")

    def check_schedule(self, setup, bitmap_offset, map_sector, slot_offset, slot_sector):
        data = inode(mapping=leaf((0, 1, 20)))
        self.compare_headers([
            ("first-request", request(11, 1024, 1024)),
            ("inspect-frame reading", frame(2050)),
            ("partial waiting", "true"),
            ("partial delivered", "None"),
            ("inspect-frame half", frame(2051)),
            ("row", request(12, 4096, 64)),
            ("inspect-frame reading-row", frame(2056, ticket=12)),
            ("bitmap", request(13, bitmap_offset, 8)),
            ("inspect-frame reading-map", frame(map_sector, ticket=13)),
            ("slot", request(14, slot_offset, 256)),
            ("inspect-frame reading-slot", frame(slot_sector, ticket=14)),
            ("transport virtio-block port-phase (ack (slot-done, slot))", "Idle"),
            ("filesystems ext4 root-load-phase finished", "RootReady"),
            ("query finished", "None"),
            ("filesystems ext4 root-view entry", VIEW),
        ], setup + self.bind("item", data) + SCHEDULED + SCHEDULED_SLOT,
            fields={"header": sealed()}, board=True)

    def test_scheduled(self):
        self.check_schedule(self.queue_data(BITS), 12288, 2072, 33024, 2112)

    def test_scheduled_relocated(self):
        # Move the inode bitmap from block 3 to 5 and the table from
        # blocks 8..11 to 16..19. Only the descriptor tells the loader.
        used = marked({0, 1, 2, 5, 16, 17, 18, 19, 20}, first=0, span=128)
        row = descriptor(allocation=5, start=16, bitmap_crc=crc32c(BITS, SEED),
                         block_crc=crc32c(used, SEED))
        setup = QUEUE + self.bind("desc", row) + self.bind("bits", BITS)
        self.check_schedule(setup, 20480, 2088, 65792, 2176)

    def test_scheduled_free(self):
        free = bytes([BITS[0] & ~2]) + BITS[1:]
        self.compare_headers([
            ("bitmap", request(13, 12288, 8)),
            ("inspect-frame reading-map", frame(2072, ticket=13)),
            ("filesystems ext4 root-load-phase after-map", "MetadataUnavailable"),
            ("slot", "None"),
            ("transport virtio-block port-phase map-port", "Idle"),
            ("inspect-frame (begin (map-port, slot))", "None"),
            ("filesystems ext4 root-view (filesystems ext4 loaded-root (after-map, volume))", "None"),
        ], self.queue_data(free) + SCHEDULED, fields={"header": sealed()}, board=True)

    def test_prefixes(self):
        for i, (prefix, expected) in enumerate([
            ("first", request(12, 4096, 64)),
            ("pair", request(13, 12288, 8)),
            ("rows", request(14, 33024, 256)),
        ]):
            if i:
                self.new_workspace()
            self.compare_headers([
                ("phase done", "LoadingMetadata"),
                ("ask done", expected),
                ("ask (accept (done, waiting))", expected),
                ("view (loaded (done, volume))", "None"),
                ("phase (cancel done)", "LoadCancelled"),
                ("ask (cancel done)", "None"),
            ], self.records(source=prefix), fields={"header": sealed()})

    def test_invalid_records(self):
        # A bad record must stop that very step. A clear allocation bit
        # uses a matching descriptor checksum and a valid inode image.
        bad_desc = changed(descriptor(bitmap_crc=crc32c(BITS, SEED)), 30)
        bad_bits = descriptor(bitmap_crc=crc32c(BITS, SEED) ^ 1)
        for i, (fields, options) in enumerate([
            ({}, {"source": "first"}),
            (sealed() | {1019: 0}, {"source": "first"}),
            (sealed(), {"source": "pair", "row": bad_desc}),
            (sealed(), {"source": "rows", "row": bad_bits}),
            (sealed(), {"source": "rows", "bits": bytes(8)}),
            (sealed(), {"item": changed(inode(), 124)}),
            (sealed(), {"item": inode(mode=0o100755)}),
        ]):
            if i:
                self.new_workspace()
            self.compare_headers([
                ("phase done", "MetadataUnavailable"),
                ("ask done", "None"),
                ("view (loaded (done, volume))", "None"),
            ], self.records(**options), fields={"header": fields})

    def test_reports(self):
        # The input stream supplies a contradiction, a read failure or
        # a well-formed record for the wrong ticket. The final row is valid.
        for i, (stopped, expected) in enumerate([
            ("accept (initial, both)", "LoadReadFailure"),
            ("accept (initial, failure)", "LoadReadFailure"),
            ("accept (initial, stale)", "MetadataUnavailable"),
            ("cancel initial", "LoadCancelled"),
        ]):
            if i:
                self.new_workspace()
            self.compare_headers([
                ("phase done", expected),
                ("ask done", "None"),
                ("view (loaded (done, volume))", "None"),
            ], START + f"""
good is Some (facts, 11, 1024, 1024, header)
both is (waiting is true, delivered is good)
stale is (waiting is false, delivered is Some (facts, 12, 1024, 1024, header))
stopped is {stopped}
done is accept (stopped, (waiting is false, delivered is good))
""", fields={"header": sealed()})


if __name__ == "__main__":
    unittest.main()
