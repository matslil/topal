"""TK-EXT4-ITERATION-001. Linear positions on fixed directory data."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER, record as dirent
from test_ext4 import REGION
from test_ext4_blocks import SMALL_PLAN, USED, marked
from test_ext4_directory import DirectoryComparison, INITIAL, change, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import inode


HEAD = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(0, b"", 0, 12)
                   + record(11, b"bin", 2) + record(0, b"", 0, 964))
TAIL = sealed_leaf(record(0, b"", 0, 12) + record(13, b"shell", 1)
                   + record(13, b"alt", 0) + record(0, b"", 0, 972))
FIRST = [(2, 0, 2, b"."), (2, 12, 2, b".."), (11, 36, 2, b"bin")]
STARTS = FIRST + [(13, 1036, 1, b"shell"), (13, 1052, 0, b"alt")]
LINUX = [(2, 12, 4, b"."), (2, 36, 4, b".."), (11, 1036, 4, b"bin"),
         (13, 1052, 8, b"shell"), (13, 2048, 0, b"alt")]
COLLECT = f"""
context is (1024, 66, 524288, {INITIAL})
extend is filesystems ext4-directory append-linear
cookies is filesystems ext4-directory with-cookies
empty : List (Int, Int, Int, List Int) is Empty
"""


WALK = """
begin is filesystems ext4 root-walk
ask is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
visible is filesystems ext4 root-walk-rows
failed? is filesystems ext4 root-walk-failed?
start is begin entry
"""
MAP_ONE = "mapped-one is receive ((start, 15, 1024), Some (facts, 15, 3072, 1024, bitmap))\n"
DATA_ONE = "read-one is receive ((mapped-one, 16, 1024), Some (facts, 16, 25600, 1024, first))\n"
MAP_TWO = "mapped-two is receive ((read-one, 17, 1024), Some (facts, 17, 3072, 1024, bitmap))\n"
DATA_TWO = "read-two is receive ((mapped-two, 18, 1024), Some (facts, 18, 29696, 1024, second))\n"


def plan(ticket, block):
    return display(Some((REGION, (ticket, 1024 * block, 1024, 1024))))


class Ext4Iteration(DirectoryComparison):
    include_vfs = False

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        if self.include_vfs:
            libraries += VFS_LIBRARY
            modules = [*modules, CURSOR, ENCODER]
        super().compare_text(body, libraries, modules, answer, check_file=check_file)

    def starts(self, cases, data, prior=FIRST):
        setup = (COLLECT + self.bind_block("item", data)
                 + self.bind_rows("previous", prior) + "\n")
        self.compare_directory(cases, setup)

    def test_positions(self):
        self.starts([
            ("extend ((context, 64, 0, item), empty)", display(Some(FIRST))),
            ("extend ((context, 64, 0, item), previous)", "None"),
            ("extend ((context, 64, 1, item), empty)", "None"),
            ("extend ((context, 64, -1, item), previous)", "None"),
        ], HEAD)

    def test_gap(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", display(Some(STARTS))),
        ], TAIL)

    def test_unused(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", display(Some(FIRST))),
        ], sealed_leaf(record(0, b"old", 2, 1012)))

    def test_duplicate(self):
        for i, name in enumerate((b"bin", b".", b"..")):
            if i:
                self.new_workspace()
            self.starts([
                ("extend ((context, 64, 1, item), previous)", "None"),
            ], sealed_leaf(record(19, name, 2, 1012)))

    def test_late(self):
        self.starts([
            ("extend ((context, 64, 1, item), previous)", "None"),
        ], change(TAIL, -13))

    def test_cookies(self):
        self.compare_directory([
            ("cookies (prior, 2048)", display(LINUX)),
            ("cookies (prior, 3072)", display(LINUX[:-1] + [(13, 3072, 0, b"alt")])),
        ], COLLECT + self.bind_rows("prior", STARTS))

    def test_types(self):
        kinds = [(i + 11, i * 12, i, bytes([65 + i])) for i in range(8)]
        expected = [(i + 11, 12 * (i + 1), code, bytes([65 + i]))
                    for i, code in enumerate((0, 8, 4, 2, 6, 1, 12, 10))]
        self.compare_directory([
            ("cookies (prior, 96)", display(expected)),
        ], COLLECT + self.bind_rows("prior", kinds))

    def walk(self, cases, steps="", *, blocks=2, allocated=True, second=TAIL,
             **options):
        self.show_stages = True
        source = WALK
        if DATA_ONE in steps:
            source += self.bind_block("first", HEAD)
        if DATA_TWO in steps:
            source += self.bind_block("second", second)
        mapping = leaf((0, 1, 25), (1, 1, 29)) if blocks == 2 else leaf((0, 1, 25))
        root = inode(mapping=mapping, size=1024 * blocks, sectors=2 * blocks)
        prefix = marked(USED | ({29} if allocated and blocks == 2 else set()))
        self.small(cases, extra=source + steps, prefix=prefix, root=root, **options)

    def test_select(self):
        self.walk([
            ("visible start", "None"),
            ("ask (start, (14, 1024))", "None"),
            ("ask (start, (15, 1023))", "None"),
            ("ask (start, (15, 1024))", plan(15, 3)),
            ("ask (mapped-one, (15, 1024))", "None"),
            ("ask (mapped-one, (16, 1024))", plan(16, 25)),
        ], MAP_ONE)

    def test_hash(self):
        self.walk([
            ("candidate", SMALL_PLAN),
            ("ask (start, (15, 1024))", "None"),
            ("visible start", "None"),
        ], blocks=1)

    def test_single(self):
        self.walk([
            ("ask (start, (15, 1024))", plan(15, 3)),
            ("visible read-one", display(Some(LINUX[:2] + [(11, 1024, 4, b"bin")]))),
            ("ask (read-one, (17, 1024))", "None"),
        ], MAP_ONE + DATA_ONE, blocks=1, compatible=0x1C)

    def test_walk(self):
        self.walk([
            ("visible read-one", "None"),
            ("ask (read-one, (15, 1024))", "None"),
            ("ask (read-one, (16, 1024))", "None"),
            ("ask (read-one, (17, 1024))", plan(17, 3)),
            ("visible mapped-two", "None"),
            ("ask (mapped-two, (16, 1024))", "None"),
            ("ask (mapped-two, (18, 1024))", plan(18, 29)),
            ("visible read-two", display(Some(LINUX))),
            ("ask (read-two, (19, 1024))", "None"),
        ], MAP_ONE + DATA_ONE + MAP_TWO + DATA_TWO)

    def test_receipt(self):
        # Use the same receiver for each reply. Keep every failure
        # individually observable, including the absent receipt.
        self.walk([
            ("ask (mapped-one, (16, 1024))", plan(16, 25)),
            ("failed? mapped-one", "false"),
            ("failed? (receive ((mapped-one, 16, 1024), absent))", "true"),
            ("outcomes", display([1, 1, 1, 1, 0])),
        ], MAP_ONE + self.bind_block("item-data", HEAD) + """
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
flag is fn (failed : Boolean) -> Int
  failed
    true then 1
    false then 0
empty : List Int is Empty
checks : List (Int, Int, Int, Int) is Empty
stale is checks append (4, 16, 25600, 1024)
wrong is stale append (3, 16, 29696, 1024)
short is wrong append (3, 16, 25600, 1023)
reused is short append (3, 15, 25600, 1024)
control is reused append (3, 16, 25600, 1024)
delivery is fn (
  (generation : Int, serial : Int, offset : Int, count : Int), data : List Int
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  Some ((7, generation, 1048576, 2097152, 512, 512), serial, offset, count, data)
outcomes is control fold empty { results, (g, n, p, k) } results append (flag (failed? (receive ((mapped-one, n, 1024), delivery ((g, n, p, k), item-data)))))
""")

    def test_replay(self):
        self.walk([
            ("ask (read-one, (17, 1024))", plan(17, 3)),
            ("failed? read-one", "false"),
            ("failed? (receive ((read-one, 15, 1024), replay))", "true"),
            ("failed? (receive ((read-one, 17, 1024), replay))", "true"),
        ], MAP_ONE + DATA_ONE + "replay is Some (facts, 15, 3072, 1024, bitmap)\n")

    def test_free(self):
        self.walk([
            ("ask (read-one, (17, 1024))", plan(17, 3)),
            ("failed? mapped-two", "true"),
            ("visible mapped-two", "None"),
            ("ask (mapped-two, (18, 1024))", "None"),
        ], MAP_ONE + DATA_ONE + MAP_TWO, allocated=False)

    def test_invalid_last(self):
        # The second block is checksummed, but reuses an active name.
        duplicate = sealed_leaf(record(19, b"bin", 1, 1012))
        self.walk([
            ("ask (mapped-two, (18, 1024))", plan(18, 29)),
            ("visible read-one", "None"),
            ("failed? read-two", "true"),
            ("visible read-two", "None"),
        ], MAP_ONE + DATA_ONE + MAP_TWO + DATA_TWO, second=duplicate)

    def test_pages(self):
        # The second page ends in the next physical extent. Its cookie
        # refers to the start of alt, not the packed byte count.
        self.include_vfs = True
        pages = [b"".join(dirent(*row) for row in rows)
                 for rows in (LINUX[:2], LINUX[2:4], LINUX[4:])]
        self.assertEqual(list(map(len, pages)), [48, 56, 24])
        self.walk([
            ("measure (visible read-one)", "None"),
            ("reply refused", "DirectoryRead Retained (RecordSpan (0, 2, 48), 0)"),
            ("pack (staging (retry, repeated))", display(Some(pages[0]))),
            ("reply leading", "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)"),
            ("pack (staging (middle, across))", display(Some(pages[1]))),
            ("reply moved", "DirectoryRead Advanced (RecordSpan (2, 4, 56), 4)"),
            ("pack (staging (final, tail))", display(Some(pages[2]))),
            ("reply ended", "DirectoryRead Retained (DirectoryEnd, 5)"),
        ], MAP_ONE + DATA_ONE + MAP_TWO + DATA_TWO + """
measure is vfs dirent64 measure-listing64
open is vfs directory directory-open-listing
state is vfs directory directory-state
reply is vfs directory directory-reply
prepare is vfs directory directory-prepare
finish is vfs directory directory-finish
staging is vfs directory directory-staging
pack is vfs dirent64 stage-listing64
opened is state (open (51, measure (visible read-two)))
initial is prepare (opened, (51, 1, 48, 80))
refused is finish (opened, (initial, Some 47))
retry is state refused
repeated is prepare (retry, (51, 1, 48, 80))
leading is finish (retry, (repeated, Some 48))
middle is state leading
across is prepare (middle, (51, 1, 56, 80))
moved is finish (middle, (across, Some 56))
final is state moved
tail is prepare (final, (51, 1, 24, 80))
end is state (finish (final, (tail, Some 24)))
last is prepare (end, (51, 1, 48, 80))
ended is finish (end, (last, Some 0))
""")


if __name__ == "__main__":
    unittest.main()
