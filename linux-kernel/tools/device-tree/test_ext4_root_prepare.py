"""TK-EXT4-ROOT-PREPARE-001. Read-only decisions on invented metadata."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION, HeaderComparison
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import ONES, SMALL, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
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
ROOT = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
MEMBER = (*REGION[:4], 141, GENERATION, 5, 0o755, 2)
ROOT_VIEW = display(Some(ROOT))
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


def opening_request(description=1):
    return f"""
start-open is filesystems ext4 prepared-root-open
query is filesystems ext4 component-request
advance is filesystems ext4 component-return
status is filesystems ext4 component-phase
retained is filesystems ext4 component-delegation
root-id is {display(ROOT)}
intent is (7, Some name, {description}, false, false, true, 3)
permit is Some (intent, root-id)
authorization is (Some intent, permit)
"""


OPEN = opening_request()


class PreparedFixture(HeaderComparison):
    show_stages = True

    def records(self, *, single=False, block_crc=0, inode_crc=0, file_crc=0):
        desc = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25 if single else 100)), size=1024, sectors=2)
        setup = (self.bind("desc", desc) + self.bind("bits", BITS)
                 + self.bind("item", item) + INODE)
        if single:
            return setup
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32, block_crc=block_crc)
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32,
                         bitmap_crc=inode_crc, block_crc=file_crc)
        return setup + self.bind("one", one) + self.bind("two", two) + ROWS

    def member_records(self, stop, *, file_crc=0, opening=OPEN, unwritten=False, leading_holes=0):
        # The directory data belongs to group 1 and the file to group 2.
        used = marked({65, 66, 100}, first=65)
        occupied = marked({13, 64})
        page = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                           + record(141, b"hello", 1, 988))
        length = 0x8001 if unwritten else 1
        size = 1024 * leading_holes + 5
        member = (*MEMBER[:6], size, *MEMBER[7:])
        target = inode(141, mode=0o100755, size=size, sectors=2,
                       mapping=leaf((leading_holes, length, 150)))
        return (START.format(stop=stop)
                + self.records(block_crc=crc32c(used, SEED), inode_crc=crc32c(occupied, SEED),
                               file_crc=file_crc)
                + self.bind("name", b"hello") + opening + ONES + self.bind("bitmap-prefix", used)
                + self.bind("allocated", occupied) + self.bind("object", target)
                + DirectoryComparison.bind_block(self, "page", page) + f"""
opening is filesystems ext4 component-open
backing is filesystems ext4 open-backing
file-grant is Some (intent, {display(member)})
mask is bitmap-prefix concat (ones9 select-index (8 .. 1024))
""")


class Ext4RootPreparation(PreparedFixture):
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

    def test_assignment(self):
        stale = (*REGION[:-1], 1024)
        crossed = [(REGION, 12, 17, 1024), (REGION, 11, 18, 1024),
                   (REGION, 11, 17, 2048), (stale, 11, 17, 1024)]
        cases = [(f"view (checked (done, {display(Some(change))}))", "None")
                 for change in crossed]
        self.compare_headers(cases + [
            ("view (checked (done, absent))", "None"),
            ("view (checked (next, supplied))", "None"),
            ("view (checked (done, supplied))", ROOT_VIEW),
        ], PREPARE + self.records() + """
checked is filesystems ext4 selected-root-groups
supplied is Some (facts, 11, 17, 1024)
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
""", fields={"header": sealed(THREE)})

    def test_selected_requests(self):
        requests = [
            ("initial", 11, 1024, 1024), ("row", 12, 2048, 32),
            ("bitmap", 13, 4096, 8), ("slot", 14, 8448, 256),
            ("directory", 15, 2080, 32), ("next", 16, 2112, 32),
        ]
        cases = [(f"select-read ({state}, supplied)", request(ticket, offset, length))
                 for state, ticket, offset, length in requests]
        # Check both sides of the transition from inode to group reads,
        # including a scan that has already consumed one additional row.
        stale = (REGION[0], REGION[1] + 1, *REGION[2:])
        crossed = [(REGION, 10, 17, 1024), (REGION, 11, 18, 1024),
                   (REGION, 11, 17, 2048), (stale, 11, 17, 1024)]
        for state in ("slot", "directory", "next"):
            cases.append((f"select-read ({state}, absent)", "None"))
            cases.extend((f"select-read ({state}, {display(Some(change))})", "None")
                         for change in crossed)
        self.compare_headers(cases + [
            ("select-read (accept (next, waiting), supplied)", request(16, 2112, 32)),
            ("select-read (cancel next, supplied)", "None"),
            ("select-read (accept (next, failure), supplied)", "None"),
            ("select-read (done, supplied)", "None"),
        ], PREPARE + self.records() + """
select-read is filesystems ext4 selected-root-request
supplied is Some (facts, 11, 17, 1024)
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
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

    def test_handoff(self):
        setup = (START.format(stop=18) + self.records() + self.bind("name", b"hello") + OPEN)
        self.compare_headers([
            ("query (start-open ((next, volume), authorization))", "None"),
            ("query (start-open ((done, stale), authorization))", "None"),
            ("query (start-open ((done, volume), (Some intent, changed)))", "None"),
            ("query (start-open ((done, volume), (Some intent, prior)))", "None"),
            ("query (start-open ((done, volume), authorization))", request(17, 25600, 1024)),
            ("query (start-open ((resumed, volume), authorization))", request(17, 25600, 1024)),
        ], setup + f"""
stale is Some (7, 3, 1048576, 2097152, 512, 1024)
changed is Some ((7, Some name, 2, false, false, true, 3), root-id)
prior is Some (intent, {display((*ROOT[:5], GENERATION - 1, *ROOT[6:]))})
resumed is accept (accept (next, waiting), last)
""", fields={"header": sealed(THREE)})

    def test_selected_open(self):
        setup = (START.format(stop=21) + self.records() + self.bind("name", b"hello") + OPEN)
        self.compare_headers([
            ("query (lookup ((next, assigned), authorization))", "None"),
            ("query (lookup ((done, changed), authorization))", "None"),
            ("query (lookup ((done, assigned), (Some intent, wrong)))", "None"),
            ("query (lookup ((done, assigned), authorization))", request(17, 25600, 1024)),
        ], setup + """
lookup is filesystems ext4 selected-root-open
assigned is Some (facts, 11, 21, 1024)
changed is Some (facts, 11, 22, 1024)
wrong is Some ((7, Some name, 2, false, false, true, 3), root-id)
""", fields={"header": sealed(THREE)})

    def test_exhausted(self):
        self.compare_headers([
            ("phase done", "DirectoryPrepared"),
            ("status opened", "ComponentUnavailable"),
            ("query opened", "None"),
        ], PREPARE + self.records() + self.bind("name", b"hello") + OPEN + """
opened is start-open ((done, volume), authorization)
""", fields={"header": sealed(THREE)})

    def test_single_handoff(self):
        setup = (START.format(stop=16) + self.records(single=True)
                 + self.bind("name", b"hello") + OPEN)
        self.compare_headers([
            ("query (start-open ((directory, volume), authorization))", request(15, 3072, 1024)),
        ], setup, fields={"header": sealed(SMALL | CLEAN)})

    def test_open(self):
        intent = (7, Some(b"hello"), 1, False, False, True, 3)
        self.compare_headers([
            ("query opened", request(17, 25600, 1024)),
            ("query mapped", request(18, 102400, 1024)),
            ("query found", request(19, 45056, 8)),
            ("query selected", request(20, 49152, 256)),
            ("retained selected", "None"),
            ("status complete", "ComponentReady"),
            ("retained complete", display(Some(intent))),
            ("backing (opening (complete, permit))", "None"),
            ("backing (opening (complete, file-grant))", display(Some((1, MEMBER, MEMBER)))),
        ], self.member_records(21) + """
opened is start-open ((done, volume), authorization)
mapped is advance (opened, (waiting is false, delivered is Some (facts, 17, 25600, 1024, mask)))
found is advance (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, page)))
selected is advance (found, (waiting is false, delivered is Some (facts, 19, 45056, 8, allocated)))
complete is advance (selected, (waiting is false, delivered is Some (facts, 20, 49152, 256, object)))
""", fields={"header": sealed(THREE)})


if __name__ == "__main__":
    unittest.main()
