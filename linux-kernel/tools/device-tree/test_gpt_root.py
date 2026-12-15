"""TK-DEC-517. Discover the root of an invented Q35 disk through block reads."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, SIZE, GptComparison, header, mbr
from test_gpt_read import table


OWNER = f"""
serial : List Int is {display(b"topal-root")}
device is (7, 3, 0, 3, 0, serial)
seed is (7, 3, 0, 6, 0, serial)
session is (7, 3, 25165824, unit, unit)
identify is board q35-root root-disk
choose is board q35-root root-from-table
whole is identify (device, session)
begin is drivers gpt gpt-start
plan is drivers gpt gpt-read
accept is drivers gpt gpt-return
partition is drivers gpt gpt-partition
read is drivers block-read block-read
ask is drivers block-read block-request
project is transport virtio-block virtio-read
"""
REPLIES = """
# The fixture supplies the sectors independently of each requested key.
transfer is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (ticket : Int, sector : Int, count : Int, data : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  pending is drivers block-read selected-read selected
  observed is Some (7, 3, ticket, sector, count)
  reply is transport virtio-block virtio-return ((ask pending, observed), (Some 0, data))
  completed is drivers block-read block-complete (pending, reply)
  drivers block-read block-delivery (completed, (7, 3, ticket))

select-page is fn (
  (wanted : Int, previous : List Int), (index : Int, bytes : List Int)
) -> List Int
  wanted = index
    true then bytes
    false then previous

contents is fn (index : Int, (pages : List (Int, List Int), blank : List Int)) -> List Int
  pages fold blank { previous, row } select-page ((index, previous), row)

initial is begin (whole, (1, 128))
complete is indices fold initial { state, i } accept ((state, i + 1, unit), transfer (plan (state, (i + 1, unit)), (i + 1, i * scale, scale, contents (i, (pages, blank)))))
result is partition (complete, (whole, 1))
volume is choose ((device, session), result)
"""


class GptRoot(GptComparison):
    def board(self, cases, setup):
        self.compare(cases, setup, libraries=PROFILE + CHECKSUMS + DRIVERS + TRANSPORT,
                     modules=(BOARD, CRC32, BLOCK, GPT, VIRTIO))

    def test_owner(self):
        region = (7, 3, 0, SIZE, 512, 512)
        self.board([
            ("whole", Some(region)),
            ("identify (seed, session)", None),
            ("identify (device, (7, 3, 25165823, 512, 512))", None),
            ("identify (device, (7, 4, 25165824, 512, 512))", None),
            ("choose ((device, session), missing)", None),
            ("choose ((device, session), Some (disk, 2, extent))", None),
            ("choose ((device, session), Some (disk, 1, stale))", None),
            ("choose ((device, changed), valid)", None),
            ("choose ((seed, session), valid)", None),
            ("choose ((device, session), valid)", Some((7, 3, 1048576, 2097152, 512, 512))),
        ], "unit is 512\n" + OWNER + f"""
disk is {display(region)}
extent is (7, 3, 2048, 4096)
stale is (7, 4, 2048, 4096)
changed is (7, 3, 25165824, 512, 1024)
valid is Some (disk, 1, extent)
missing : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)) is None
""")

    def discover(self, unit):
        # The two logical layouts give the same physical root extent.
        scale = unit // 512
        first = 2 + 16384 // unit
        data = table(128, (1, 30, 2048 // scale, 6144 // scale - 1),
                     (14, 31, first, first + 1), (15, 32, first + 2, 2048 // scale - 1),
                     (128, 33, 6144 // scale, 6144 // scale))
        blocks = [mbr(length=SIZE // unit - 1).ljust(unit, b"\0"),
                  header(unit=unit, first=first, checksum=crc32(data))]
        blocks.extend(data[i:i+unit] for i in range(0, len(data), unit))
        setup = f"unit is {unit}\nscale is {scale}\nblank is z{unit.bit_length() - 1}\n" + OWNER
        setup += "empty : List (Int, List Int) is Empty\n"
        pages = []
        for i, block in enumerate(blocks):
            if any(block):
                setup += self.bind(f"record{i}", block)
                pages.append(f"({i}, record{i})")
        setup += "pages is empty append " + " append ".join(pages) + "\n"
        setup += f"indices is collect (0 iterate ({{ i }} i + 1) take-while ({{ i }} i < {len(blocks)}))\n"
        region = (7, 3, 0, SIZE, unit, unit)
        self.board([
            ("result", Some((region, 1, (7, 3, 2048, 4096)))),
            ("partition (complete, (whole, 14))", None),
            ("volume", Some((7, 3, 1048576, 2097152, unit, unit))),
            ("project (ask (read (volume, (101, 1024, 1024, 1024))))",
             Some((7, 3, 101, 2050 if unit == 512 else 2048, scale))),
        ], setup + REPLIES)

    def test_sectors(self):
        self.discover(512)

    def test_logical_blocks(self):
        self.discover(4096)


if __name__ == "__main__":
    unittest.main()
