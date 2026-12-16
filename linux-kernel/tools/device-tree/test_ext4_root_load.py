"""TK-EXT4-ROOT-LOAD-001. Load synthetic root metadata from a pinned volume."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS
from test_ext4_blocks import FULL_CRC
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
QUEUE_MAP = """
# Select each subsequent read with the decoder of the previous record.
primary is decode ((volume, 11), complete delivered)
row is filesystems ext4 descriptor-read (primary, (0, 12, 1024))
reading-row is begin (ack (done, first-request), row)
row-sector is desc concat (pad8 select-index (64 .. 512))
row-done is transfer (reading-row, receipts (3, row-sector))
row-report is report (row-done, row)
group is filesystems ext4 group-descriptor ((primary, 0, 12, 1024), row-report delivered)
bitmap is filesystems ext4 inode-bitmap-read (group, (13, 1024))
reading-map is begin (ack (row-done, row), bitmap)
map-sector is bits concat (pad8 select-index (8 .. 512))
map-done is transfer (reading-map, receipts (4, map-sector))
map-report is report (map-done, bitmap)
observed is filesystems ext4 inode-bitmap ((group, 13, 1024), map-report delivered)
slot is filesystems ext4 root-read (observed, (14, 1024))
map-port is ack (map-done, bitmap)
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

    def queue_map(self, bits):
        row = descriptor(bitmap_crc=crc32c(bits, SEED), block_crc=FULL_CRC)
        # Use the individual decoders once for this end-to-end comparison.
        return QUEUE + self.bind("desc", row) + self.bind("bits", bits) + QUEUE_MAP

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
        ], self.queue_map(BITS) + self.bind("item", data) + """
reading-slot is begin (map-port, slot)
slot-done is transfer (reading-slot, receipts (5, pad7 concat item))
slot-report is report (slot-done, slot)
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
        ], self.queue_map(free), fields={"header": sealed()}, board=True)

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
