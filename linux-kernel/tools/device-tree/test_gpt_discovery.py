"""TK-GPT-DISCOVERY-001. Schedule primary reads over invented records."""

import unittest
from zlib import crc32

from test_block_read import DRIVERS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, PAD, SIZE, GptComparison, changed, header, mbr
from test_gpt_read import DISK, TWO_PAGES, plan, table


START = f"""
begin is drivers gpt discover
ask is drivers gpt discovery-request
phase is drivers gpt discovery-phase
handoff is drivers gpt discovery-handoff
region is {display(DISK)}
disk is Some region
"""
SCAN = """
receive is drivers gpt discovery-return
select is drivers gpt discovery-partition
cancel is drivers gpt cancel-discovery
empty : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is empty)
failure is (waiting is false, delivered is empty)
record is (waiting is false, delivered is Some (region, 61, 0, 512, protective))
second is receive (first, record)
pending is receive (second, (waiting is false, delivered is Some (region, 62, 512, 512, primary)))
"""
PAGES = """
next is receive (pending, (waiting is false, delivered is Some (region, 63, 2048, 512, page)))
last is (waiting is false, delivered is Some (region, 64, 2560, 128, tail))
done is receive (next, last)
"""


class GptDiscovery(GptComparison):
    def compare_scan(self, cases, setup):
        control = ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1)))))
        calls, answers = zip(control, *cases, strict=True)
        body = PAD + START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS + DRIVERS, [CRC32, GPT],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_budget(self):
        cases = []
        for unit in (512, 1024, 2048, 4096):
            per_page = unit // 128
            for entries in (1, per_page, per_page + 1, 128, 129, 2**32 - 1):
                whole, tail = divmod(entries, per_page)
                cases.append((f"cost ({unit}, {entries})", display(Some(2 + whole + bool(tail)))))
        for unit, entries in [(0, 128), (256, 1), (768, 2), (8192, 1), (512, 0), (512, 2**32)]:
            cases.append((f"cost ({unit}, {entries})", "None"))
        self.compare_scan(cases, "cost is drivers gpt discovery-tickets\n")

    def test_start(self):
        large = (7, 3, 0, SIZE, 4096, 4096)
        self.compare_scan([
            ("phase first", "ReadingTable"),
            ("ask first", display(plan(61, 0, 512))),
            ("phase short", "NoTickets"),
            ("ask short", "None"),
            ("ask wide", display(Some((large, (1, 0, 512, 4096))))),
            ("phase narrow", "RefusedScan"),
        ], f"""
first is begin (disk, (1, 128, 61, 64, 512))
short is begin (disk, (1, 128, 61, 63, 512))
large is Some {display(large)}
wide is begin (large, (1, 128, 1, 4, 4096))
narrow is begin (large, (1, 128, 1, 4, 512))
""")

    def test_admission(self):
        cases = [(0, 128, 61, 65, 512), (2, 1, 61, 65, 512), (1, 128, 0, 65, 512),
                 (1, 128, 61, 61, 512), (1, 128, 61, 60, 512), (1, 128, 61, 65, 511)]
        checks = [(f"phase (begin (disk, {display(row)}))", "RefusedScan") for row in cases]
        self.compare_scan(checks + [
            ("phase (begin (missing, grant))", "RefusedScan"),
            ("phase (begin (slice, grant))", "RefusedScan"),
            ("phase (begin (disk, grant))", "ReadingTable"),
        ], f"""
missing : Optional (Int, Int, Int, Int, Int, Int) is None
slice is Some (7, 3, 512, {SIZE}, 512, 512)
grant is (1, 128, 61, 65, 512)
""")

    def scan(self, stop=65, *, slot=1, checksum=crc32(TWO_PAGES)):
        primary = header(start=4, count=5, checksum=checksum)
        return (self.bind("protective", mbr()) + self.bind("primary", primary)
                + f"first is begin (disk, ({slot}, 128, 61, {stop}, 512))\n" + SCAN)

    def test_pages(self):
        setup = self.scan() + self.bind("page", TWO_PAGES[:512]) + self.bind("tail", TWO_PAGES[512:])
        self.compare_scan([
            ("ask (receive (first, waiting))", display(plan(61, 0, 512))),
            ("ask second", display(plan(62, 512, 512))),
            ("ask pending", display(plan(63, 2048, 512))),
            ("ask next", display(plan(64, 2560, 128, 512))),
            ("select (next, (disk, 1))", "None"),
            ("phase done", "PartitionReady"),
            ("handoff (done, (disk, 1))",
             display(Some(((DISK, 1, (7, 3, 1024, 7168)), (61, 65, 65, 512))))),
            ("ask done", "None"),
            ("select (done, (disk, 1))", display(Some((DISK, 1, (7, 3, 1024, 7168))))),
            ("select (done, (disk, 3))", "None"),
            ("select (done, (replaced, 1))", "None"),
            ("phase (receive (done, failure))", "PartitionReady"),
            ("phase (cancel done)", "PartitionReady"),
        ], setup + PAGES + f"replaced is Some (7, 4, 0, {SIZE}, 512, 512)\n")

    def test_selected_requests(self):
        setup = (self.scan() + self.bind("page", TWO_PAGES[:512])
                 + self.bind("tail", TWO_PAGES[512:]) + PAGES)
        changed_disk = (DISK[0], DISK[1] + 1, *DISK[2:])
        variants = [
            (changed_disk, 1, 61, 65, 512), (DISK, 2, 61, 65, 512),
            (DISK, 1, 60, 65, 512), (DISK, 1, 61, 66, 512), (DISK, 1, 61, 65, 1024),
        ]
        self.compare_scan([
            ("checked (first, original)", display(plan(61, 0, 512))),
            ("checked (second, original)", display(plan(62, 512, 512))),
            ("checked (pending, original)", display(plan(63, 2048, 512))),
            ("checked (next, original)", display(plan(64, 2560, 128, 512))),
            ("checked (receive (next, waiting), original)", display(plan(64, 2560, 128, 512))),
            ("checked (next, (absent, 128))", "None"),
            ("checked (next, (selected, 129))", "None"),
            ("checked (receive (next, failure), original)", "None"),
            ("checked (cancel next, original)", "None"),
            ("checked (done, original)", "None"),
        ] + [(f"checked (next, ({display(Some(value))}, 128))", "None")
             for value in variants], setup + """
checked is drivers gpt selected-discovery-request
selected is Some (region, 1, 61, 65, 512)
original is (selected, 128)
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
""")

    def test_handoff(self):
        primary = header(start=4, count=5, checksum=crc32(TWO_PAGES))
        setup = (self.bind("protective", mbr()) + self.bind("primary", primary)
                 + self.bind("page", TWO_PAGES[:512]) + self.bind("tail", TWO_PAGES[512:]))
        partition = (DISK, 1, (7, 3, 1024, 7168))
        expected = display(Some((partition, (61, 65, 77, 2048))))
        self.compare_scan([
            ("phase (start (absent, 128))", "RefusedScan"),
            ("ask first", display(plan(61, 0, 512, 2048))),
            ("ask next", display(plan(64, 2560, 128, 2048))),
            ("handoff (next, (disk, 1))", "None"),
            ("handoff (cancel next, (disk, 1))", "None"),
            ("handoff (receive (next, failure), (disk, 1))", "None"),
            ("handoff (done, (disk, 1))", expected),
            ("handoff (resumed, (disk, 1))", expected),
            ("handoff (receive (done, last), (disk, 1))", expected),
            ("handoff (done, (disk, 3))", "None"),
            ("handoff (done, (other, 1))", "None"),
        ], setup + f"""
start is drivers gpt selected-discovery
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
first is start (Some (region, 1, 61, 77, 2048), 128)
other is Some (7, 3, 0, {SIZE}, 512, 1024)
""" + SCAN + PAGES + "resumed is receive (receive (next, waiting), last)\n")

    def test_grant(self):
        self.compare_scan([
            ("ask second", display(plan(62, 512, 512))),
            ("phase pending", "NoTickets"),
            ("ask pending", "None"),
            ("phase (receive (pending, record))", "NoTickets"),
            ("select (pending, (disk, 1))", "None"),
        ], self.scan(stop=64))

    def test_empty_page(self):
        data = table(5, (5, 12, 8192, 8192))
        for i, checksum in enumerate((crc32(data), crc32(data[512:]))):
            if i:
                self.new_workspace()
            setup = self.scan(slot=5, checksum=checksum)
            setup += self.bind("page", data[:512]) + self.bind("tail", data[512:])
            extent = Some((DISK, 5, (7, 3, 8192, 1)))
            self.compare_scan([
                ("ask next", display(plan(64, 2560, 128, 512))),
                ("phase done", "InvalidTable" if i else "PartitionReady"),
                ("select (done, (disk, 5))", "None" if i else display(extent)),
            ], setup + PAGES)

    def test_logical_block(self):
        # Five slots fit in one 4096-byte logical read with the same
        # three tickets that were insufficient on the smaller disk unit.
        large = (7, 3, 0, SIZE, 4096, 4096)
        primary = header(unit=4096, start=4, count=5, checksum=crc32(TWO_PAGES))
        setup = self.bind("protective", mbr(length=SIZE // 4096 - 1))
        setup += self.bind("primary", primary) + self.bind("page", TWO_PAGES)
        self.compare_scan([
            ("ask second", display(Some((large, (62, 4096, 4096, 4096))))),
            ("ask pending", display(Some((large, (63, 16384, 640, 4096))))),
            ("phase done", "PartitionReady"),
            ("handoff (done, (source, 1))",
             display(Some(((large, 1, (7, 3, 8192, 57344)), (61, 64, 64, 4096))))),
            ("select (done, (source, 1))", display(Some((large, 1, (7, 3, 8192, 57344))))),
            ("select (done, (disk, 1))", "None"),
        ], setup + f"""
select is drivers gpt discovery-partition
receive is drivers gpt discovery-return
large is {display(large)}
source is Some large
first is begin (source, (1, 128, 61, 64, 4096))
second is receive (first, (waiting is false, delivered is Some (large, 61, 0, 512, protective)))
pending is receive (second, (waiting is false, delivered is Some (large, 62, 4096, 4096, primary)))
done is receive (pending, (waiting is false, delivered is Some (large, 63, 16384, 640, page)))
""")

    def test_invalid(self):
        setup = self.scan() + self.bind("page", TWO_PAGES[:512])
        setup += self.bind("tail", changed(TWO_PAGES[512:], 127)) + PAGES
        self.compare_scan([
            ("phase next", "ReadingTable"),
            ("phase done", "InvalidTable"),
            ("handoff (done, (disk, 1))", "None"),
            ("select (done, (disk, 1))", "None"),
            ("phase (receive (second, record))", "InvalidTable"),
            ("phase (receive (first, wrong))", "InvalidTable"),
            ("phase (receive (first, short))", "InvalidTable"),
        ], setup + """
wrong is (waiting is false, delivered is Some (region, 61, 512, 512, protective))
short is (waiting is false, delivered is Some (region, 61, 0, 512, z8))
""")

    def test_cancel(self):
        self.compare_scan([
            ("phase pending", "ReadingTable"),
            ("phase (receive (first, both))", "ReadFailure"),
            ("phase failed", "ReadFailure"),
            ("ask failed", "None"),
            ("phase (receive (failed, record))", "ReadFailure"),
            ("phase (receive (stopped, record))", "ScanCancelled"),
            ("ask stopped", "None"),
            ("select (stopped, (disk, 1))", "None"),
        ], self.scan() + """
both is (waiting is true, delivered is Some (region, 61, 0, 512, protective))
failed is receive (pending, failure)
stopped is cancel first
""")


if __name__ == "__main__":
    unittest.main()
