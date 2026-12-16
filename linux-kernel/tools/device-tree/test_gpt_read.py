"""TK-DEC-516. Carry the disk and read history through a primary GPT."""

from struct import pack_into
import unittest
from zlib import crc32

from test_device_tree import Some, display
from test_gpt import GptComparison, SIZE, changed, header, mbr


DISK = (7, 3, 0, SIZE, 512, 512)
START = f"""
begin is drivers gpt gpt-start
ask is drivers gpt gpt-read
receive is drivers gpt gpt-return
extent is drivers gpt gpt-extent
region is {display(DISK)}
disk is Some region
first is begin (disk, (wanted, 128))
second is receive ((first, 1, 512), Some (region, 1, 0, 512, protective))
pending is receive ((second, 2, 512), Some (region, 2, 512, 512, primary))
"""
FIRST = """
next is receive ((pending, 3, 512), Some (region, 3, 2048, 512, page))
"""
LAST = """
done is receive ((next, 4, 128), Some (region, 4, 2560, 128, tail))
"""


def table(count, *entries):
    """Supply (one-based slot, identity, inclusive first and last block)."""
    data = bytearray(count * 128)
    for slot, identity, first, last in entries:
        pack_into("<16s16sQQ", data, (slot - 1) * 128,
                  bytes(range(1, 17)), identity.to_bytes(16, "little"), first, last)
    return bytes(data)


def plan(ticket, offset, count, space=None):
    return Some((DISK, (ticket, offset, count, count if space is None else space)))


TWO_PAGES = table(5, (1, 10, 1024, 8191), (3, 11, 256, 511), (5, 12, 8192, 8192))


class GptRead(GptComparison):
    def records(self, data=TWO_PAGES, wanted=1, *, checksum=None):
        primary = header(start=4, count=len(data) // 128,
                         checksum=crc32(data) if checksum is None else checksum)
        source = self.bind("protective", mbr()) + self.bind("primary", primary)
        source += self.bind("page", data[:512])
        if len(data) > 512:
            source += self.bind("tail", data[512:])
        return source + f"wanted is {wanted}\n" + START

    def test_requests(self):
        self.compare([
            ("ask (first, (1, 512))", plan(1, 0, 512)),
            ("ask (first, (0, 512))", None),
            ("ask (first, (1, 511))", None),
            ("ask (second, (1, 512))", None),
            ("ask (second, (2, 512))", plan(2, 512, 512)),
            ("ask (pending, (3, 512))", plan(3, 2048, 512)),
            ("extent (pending, (disk, wanted))", None),
            ("extent (next, (disk, wanted))", None),
            ("ask (next, (1, 512))", None),
            ("ask (next, (2, 512))", None),
            ("ask (next, (3, 512))", None),
            ("ask (next, (4, 127))", None),
            ("ask (next, (4, 512))", plan(4, 2560, 128, 512)),
            ("extent (done, (disk, wanted))", Some((1024, 8191))),
            ("ask (done, (5, 512))", None),
            ("extent (done, (disk, 3))", None),
            ("extent (done, (replaced, wanted))", None),
        ], self.records() + FIRST + LAST + f"replaced is Some (7, 4, 0, {SIZE}, 512, 512)\n")

    def test_source(self):
        setup = "ask is drivers gpt gpt-read\nbegin is drivers gpt gpt-start\n"
        checks = []
        for i, bad in enumerate([0, -1, 512, SIZE - 1, 768, 511]):
            wrong = list(DISK)
            wrong[i] = bad
            checks.append((f"ask (begin (Some {display(tuple(wrong))}, (1, 128)), (1, 512))", None))
        checks.extend([
            ("ask (begin (absent, (1, 128)), (1, 512))", None),
            ("ask (begin (source, (0, 128)), (1, 512))", None),
            ("ask (begin (source, (2, 1)), (1, 512))", None),
            ("ask (begin (source, (1, 1)), (1, 512))", plan(1, 0, 512)),
        ])
        self.compare(checks, setup + f"""
absent : Optional (Int, Int, Int, Int, Int, Int) is None
source is Some {display(DISK)}
""")

    def test_delivery(self):
        replies = ["absent", "Some (other, 4, 2560, 128, tail)",
                   "Some (region, 3, 2560, 128, tail)", "Some (region, 4, 2048, 128, tail)",
                   "Some (region, 4, 2560, 129, tail)", "Some (region, 4, 2560, 128, short)",
                   "Some (region, 4, 2560, 128, short append 256)"]
        calls = [(f"extent (receive ((next, 4, 128), {reply}), (disk, wanted))", None)
                 for reply in replies]
        self.compare(calls + [
            ("extent (receive ((next, 3, 128), stale), (disk, wanted))", None),
            ("extent (receive ((next, 4, 127), right), (disk, wanted))", None),
            ("extent (receive ((next, 4, 128), right), (disk, wanted))", Some((8192, 8192))),
        ], self.records(wanted=5) + FIRST + f"""
other is (7, 4, 0, {SIZE}, 512, 512)
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
short is tail select-index (0 .. 127)
stale is Some (region, 3, 2560, 128, tail)
right is Some (region, 4, 2560, 128, tail)
""")

    def test_unused(self):
        self.compare([
            ("extent (done, (disk, wanted))", None),
            ("ask (done, (5, 512))", None),
        ], self.records(wanted=2) + FIRST + LAST)

    def test_checksum(self):
        # A change in the last byte of a later name leaves all extents
        # and GUIDs intact but invalidates the first slot as well.
        data = changed(TWO_PAGES, 639)
        self.compare([
            ("ask (next, (4, 128))", plan(4, 2560, 128)),
            ("extent (done, (disk, wanted))", None),
        ], self.records(data, checksum=crc32(TWO_PAGES)) + FIRST + LAST)

    def test_intervals(self):
        # Recompute the array and header CRCs. The requested slot is
        # sound even in the case where two different later slots overlap.
        for i, (other, expected) in enumerate([
            ((5, 12, 8192, 8192), Some((1024, 8191))),
            ((5, 12, 8191, 8192), None),
            ((5, 12, 511, 512), None),
            ((5, 12, 255, 255), None),
            ((5, 12, SIZE // 512 - 257, SIZE // 512 - 257), None),
            ((5, 12, 8200, 8192), None),
            ((5, 0, 8192, 8192), None),
            ((5, 10, 8192, 8192), None),
        ]):
            if i:
                self.new_workspace()
            data = table(5, (1, 10, 1024, 8191), (3, 11, 256, 511), other)
            self.compare([
                ("ask (next, (4, 128))", plan(4, 2560, 128)),
                ("extent (done, (disk, wanted))", expected),
            ], self.records(data) + FIRST + LAST)


if __name__ == "__main__":
    unittest.main()
