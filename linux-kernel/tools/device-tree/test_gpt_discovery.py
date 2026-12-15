"""TK-GPT-DISCOVERY-001. Schedule primary reads over invented records."""

import unittest
from zlib import crc32

from test_block_read import DRIVERS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, PAD, SIZE, GptComparison
from test_gpt_read import DISK, plan


START = f"""
begin is drivers gpt discover
ask is drivers gpt discovery-request
phase is drivers gpt discovery-phase
region is {display(DISK)}
disk is Some region
"""


class GptDiscovery(GptComparison):
    def compare_scan(self, cases, setup):
        control = ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1)))))
        calls, answers = zip(control, *cases, strict=True)
        body = PAD + START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS + DRIVERS, [CRC32, GPT],
                          "(" + ", ".join(answers) + ")", check_file=True)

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


if __name__ == "__main__":
    unittest.main()
