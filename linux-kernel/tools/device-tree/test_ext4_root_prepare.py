"""TK-EXT4-ROOT-PREPARE-001. Read-only decisions on invented metadata."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import SMALL
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_load import request


CLEAN = {58: 1, 224: 8}
CHECK = "condition is filesystems ext4 root-condition\n"


class Ext4RootCondition(HeaderComparison):
    show_stages = True

    def conditions(self, samples):
        cases, fields = [], {}
        for label, changes, expected in samples:
            fields[label] = sealed(CLEAN | changes)
            cases.append((f"condition (current, Some (facts, 11, 1024, 1024, {label}))",
                          expected))
        self.compare_headers(cases, CHECK, fields=fields)

    def test_clean(self):
        self.conditions([
            ("internal", {}, "CleanSuperblock"),
            ("plain", {92: 0x38, 224: 0}, "CleanSuperblock"),
            ("tracked", {92: 0x103C, 96: 0x22C2, 100: 0x146B, 640: 256},
             "CleanSuperblock"),
            ("minimal", {92: 0, 96: 0x42, 100: 0x400, 224: 0}, "CleanSuperblock"),
        ])

    def test_recovery(self):
        self.conditions([
            ("dirty", {58: 0}, "UncleanVolume"),
            ("errors", {58: 3}, "UncleanVolume"),
            ("replay", {96: 0xC6}, "UncleanVolume"),
            ("chain", {232: 0x1000000}, "UncleanVolume"),
            ("pending", {92: 0x103C, 100: 0x1046B, 640: 11}, "UncleanVolume"),
        ])

    def test_untrusted(self):
        setup = CHECK + """
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
"""
        self.compare_headers([
            ("condition (current, missing)", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 12, 1024, 1024, good))", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 11, 1024, 1024, bad))", "UnverifiedSuperblock"),
            ("condition (current, Some (facts, 11, 1024, 1024, old))", "UnverifiedSuperblock"),
        ], setup, fields={"good": sealed(CLEAN), "bad": sealed(CLEAN) | {58: 3}, "old": CLEAN})

    def test_features(self):
        self.conditions([
            ("fast", {92: 0x43C}, "UnsupportedVolume"),
            ("device", {96: 0xCA}, "UnsupportedVolume"),
            ("unknown", {100: 0x8000046B}, "UnsupportedVolume"),
            ("untyped", {96: 0xC0}, "UnsupportedVolume"),
            ("indirect", {96: 0x82}, "UnsupportedVolume"),
        ])

    def test_journal(self):
        self.conditions([
            ("missing", {224: 0}, "InconsistentInternals"),
            ("undeclared", {92: 0x38}, "InconsistentInternals"),
            ("elsewhere", {228: 1}, "InconsistentInternals"),
            ("external", {220: 0x80000000}, "InconsistentInternals"),
        ])

    def test_special(self):
        self.conditions([
            ("missing", {92: 0x103C}, "InconsistentInternals"),
            ("reserved", {92: 0x103C, 640: 8}, "InconsistentInternals"),
            ("outside", {92: 0x103C, 640: 257}, "InconsistentInternals"),
            ("undeclared", {640: 11}, "InconsistentInternals"),
            ("quota", {576: 11}, "InconsistentInternals"),
        ])


THREE = SMALL | CLEAN | {0: 192, 4: 186, 96: 0x242}
ROOT_VIEW = display(Some((*REGION[:4], 2, GENERATION, 1024, 0o755, 2)))
START = """
begin is filesystems ext4 prepare-root
phase is filesystems ext4 root-preparation-phase
ask is filesystems ext4 root-preparation-request
accept is filesystems ext4 root-preparation-return
cancel is filesystems ext4 cancel-root-preparation
release is filesystems ext4 prepared-groups
view is filesystems ext4 grouped-root-view
volume is Some facts
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
waiting is (waiting is true, delivered is missing)
failure is (waiting is false, delivered is missing)
initial is begin (volume, (11, {stop}, 1024))
primary is (waiting is false, delivered is Some (facts, 11, 1024, 1024, header))
row is accept (initial, primary)
"""
PREPARE = START.format(stop=17)
INODE = """
bitmap is accept (row, (waiting is false, delivered is Some (facts, 12, 2048, 32, desc)))
slot is accept (bitmap, (waiting is false, delivered is Some (facts, 13, 4096, 8, bits)))
directory is accept (slot, (waiting is false, delivered is Some (facts, 14, 8448, 256, item)))
"""
ROWS = """
first is (waiting is false, delivered is Some (facts, 15, 2080, 32, one))
last is (waiting is false, delivered is Some (facts, 16, 2112, 32, two))
next is accept (directory, first)
done is accept (next, last)
"""


class Ext4RootPreparation(HeaderComparison):
    show_stages = True

    def records(self, *, single=False, block_crc=0):
        desc = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25 if single else 100)), size=1024, sectors=2)
        setup = (self.bind("desc", desc) + self.bind("bits", BITS)
                 + self.bind("item", item) + INODE)
        if single:
            return setup
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32, block_crc=block_crc)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32)
        return setup + self.bind("one", one) + self.bind("two", two) + ROWS

    def test_start(self):
        self.compare_headers([
            ("phase (begin (volume, (11, 14, 1024)))", "PreparationRefused"),
            ("phase (begin (volume, (11, 17, 1023)))", "PreparationRefused"),
            ("ask (accept (initial, waiting))", request(11, 1024, 1024)),
            ("phase short", "PreparationRefused"),
            ("ask short", "None"),
            ("phase row", "ReadingRootInode"),
            ("ask row", request(12, 2048, 32)),
            ("phase (accept (initial, failure))", "PreparationFailed"),
            ("phase (accept (cancel initial, primary))", "PreparationCancelled"),
        ], PREPARE + """
short is accept (begin (volume, (11, 16, 1024)), primary)
""", fields={"header": sealed(THREE)})

    def test_stop(self):
        self.compare_headers([
            ("phase row", "PrimaryRefused"),
            ("ask row", "None"),
            ("phase (accept (row, valid))", "PrimaryRefused"),
            ("view (release (row, volume))", "None"),
            ("phase (accept (initial, damaged))", "PrimaryRefused"),
            ("phase (accept (initial, stale))", "PreparationFailed"),
            ("phase (accept (initial, valid))", "ReadingRootInode"),
        ], PREPARE + """
valid is (waiting is false, delivered is Some (facts, 11, 1024, 1024, good))
damaged is (waiting is false, delivered is Some (facts, 11, 1024, 1024, invalid))
stale is (waiting is false, delivered is Some (facts, 12, 1024, 1024, good))
""", fields={"header": sealed(THREE | {232: 11}), "good": sealed(THREE),
             "invalid": sealed(THREE) | {58: 3}})

    def test_schedule(self):
        self.compare_headers([
            ("ask bitmap", request(13, 4096, 8)),
            ("ask slot", request(14, 8448, 256)),
            ("phase directory", "ReadingGroups"),
            ("ask directory", request(15, 2080, 32)),
            ("ask (accept (next, waiting))", request(16, 2112, 32)),
            ("view (release (next, volume))", "None"),
            ("phase done", "DirectoryPrepared"),
            ("ask done", "None"),
            ("view (release (done, volume))", ROOT_VIEW),
            ("view (release (cancel (accept (done, failure)), volume))", ROOT_VIEW),
        ], PREPARE + self.records(), fields={"header": sealed(THREE)})

    def test_single(self):
        self.compare_headers([
            ("phase directory", "DirectoryPrepared"),
            ("ask directory", "None"),
            ("view (release (directory, volume))", ROOT_VIEW),
        ], START.format(stop=15) + self.records(single=True),
            fields={"header": sealed(SMALL | CLEAN)})

    def test_source(self):
        cases = []
        for i, replacement in enumerate((8, 4, 0, 4194304, 256, 1024)):
            region = list(REGION)
            region[i] = replacement
            cases.append((f"view (release (done, Some {display(tuple(region))}))", "None"))
        self.compare_headers(cases + [
            ("view (release (done, absent))", "None"),
            ("view (release (done, volume))", ROOT_VIEW),
        ], PREPARE + self.records() + """
absent : Optional (Int, Int, Int, Int, Int, Int) is None
""", fields={"header": sealed(THREE)})

    def test_metadata_failures(self):
        self.compare_headers([
            ("phase repeated", "PreparationFailed"),
            ("phase bad-map", "PreparationFailed"),
            ("phase bad-inode", "PreparationFailed"),
            ("ask bad-inode", "None"),
            ("view (release (bad-inode, volume))", "None"),
        ], PREPARE + self.records() + """
repeated is accept (row, primary)
bad-map is accept (bitmap, (waiting is false, delivered is Some (facts, 13, 4096, 8, pad2)))
bad-inode is accept (slot, (waiting is false, delivered is Some (facts, 14, 8448, 256, pad7)))
""", fields={"header": sealed(THREE)})

    def test_group_failures(self):
        overlap = descriptor(2, bitmap=42, allocation=44, start=45, width=32)
        self.compare_headers([
            ("phase (accept (directory, conflict))", "PreparationFailed"),
            ("phase (accept (next, first))", "PreparationFailed"),
            ("phase (accept (next, failure))", "PreparationFailed"),
            ("phase (accept (next, stale))", "PreparationFailed"),
            ("phase (accept (cancel next, last))", "PreparationCancelled"),
            ("phase stopped", "PreparationFailed"),
            ("ask stopped", "None"),
            ("view (release (accept (stopped, last), volume))", "None"),
        ], PREPARE + self.records() + self.bind("overlap", overlap) + """
conflict is (waiting is true, delivered is Some (facts, 15, 2080, 32, one))
old is (7, 2, 1048576, 2097152, 512, 512)
stale is (waiting is false, delivered is Some (old, 16, 2112, 32, two))
stopped is accept (next, (waiting is false, delivered is Some (facts, 16, 2112, 32, overlap)))
""", fields={"header": sealed(THREE)})


if __name__ == "__main__":
    unittest.main()
