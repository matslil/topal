"""TK-EXT4-FILE-001. Compare ordinary reads from invented byte lists."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_lookup import LookupComparison


READ = """
inspect-target is filesystems ext4 member-target
member is inspect-target ((selected, 17, 256), Some (facts, 17, 11264, 256, object))
read-file is filesystems ext4 file-read
request is filesystems ext4 file-request
reply is filesystems ext4 file-return
result is filesystems ext4 file-bytes
unavailable? is filesystems ext4 file-failed?
"""
ALLOCATION = """
allocated is reply ((reading, 18, 1024), Some (facts, 18, 3072, 1024, bitmap))
"""
CONTENT = """
received is reply ((allocated, 19, 1024), Some (facts, 19, 30720, 1024, payload))
"""


PAIRS = """
items : List Int is Empty
serials is items append 18 append 20
mask is fn (n : Int, data : List Int) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  Some ((7, 3, 1048576, 2097152, 512, 512), n, 3072, 1024, data)
body is fn (n : Int, (left : List Int, right : List Int)) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  n = 18
    true then Some ((7, 3, 1048576, 2097152, 512, 512), 19, 30720, 1024, left)
    false then Some ((7, 3, 1048576, 2097152, 512, 512), 21, 27648, 1024, right)
"""


def plan(ticket, block):
    return display(Some((REGION, (ticket, 1024 * block, 1024, 1024))))


def result(at, data):
    return display(Some((at, data)))


class Ext4File(LookupComparison):
    def compare_read(self, cases, extra="", *, position=1, count=10, length=5,
                     mapping=None, mode=0o100644, blocks=(30,), data=None):
        if mapping is None:
            mapping = leaf((0, 1, 30))
        body = inode(13, mode=mode, size=length, mapping=mapping)
        source = self.bind("object", body) + READ
        source += f"reading is read-file (member, ({position}, {count}))\n"
        if data is not None:
            source += self.bind_block("payload", data)
        self.selected(cases, source + extra, blocks=blocks)

    def test_partial(self):
        payload = b"abcdeAFTER" + bytes(1014)
        self.compare_read([
            ("request (reading, (18, 1024))", plan(18, 3)),
            ("result reading", "None"),
            ("request (allocated, (19, 1024))", plan(19, 30)),
            ("result allocated", "None"),
            ("result received", result(1, b"bcde")),
            ("request (received, (20, 1024))", "None"),
            ("unavailable? unexpected", "true"),
            ("result unexpected", "None"),
        ], ALLOCATION + CONTENT + """
unexpected is reply ((received, 20, 1024), Some (facts, 20, 30720, 1024, payload))
""", data=payload)

    def test_free(self):
        # The file slot is allocated and the bitmap checksum is valid,
        # but the file's physical block has a clear bit.
        self.compare_read([
            ("request (reading, (18, 1024))", plan(18, 3)),
            ("unavailable? allocated", "true"),
            ("request (allocated, (19, 1024))", "None"),
            ("result allocated", "None"),
        ], ALLOCATION, blocks=())

    def test_directory(self):
        # The hint says regular. A directory cannot supply file data.
        self.compare_read([
            ("unavailable? reading", "true"),
            ("request (reading, (18, 1024))", "None"),
            ("result reading", "None"),
        ], mode=0o40755, length=1024)

    def test_metadata(self):
        # Block 10 is allocated to the inode table, not a file.
        self.compare_read([
            ("unavailable? reading", "true"),
            ("request (reading, (18, 1024))", "None"),
        ], mapping=leaf((0, 1, 10)))

    def test_receipt(self):
        self.compare_read([
            ("unavailable? allocated", "false"),
            ("unavailable? (reply ((allocated, 19, 1024), absent))", "true"),
            ("outcomes", display([True] * 6 + [False])),
        ], ALLOCATION + """
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
rows : List (Int, Int, Int, Int, Int) is Empty
stale is rows append (19, 4, 19, 30720, 1024)
wrong is stale append (19, 3, 19, 31744, 1024)
short is wrong append (19, 3, 19, 30720, 1023)
ticket is short append (19, 3, 20, 30720, 1024)
earlier is ticket append (16, 3, 16, 30720, 1024)
reused is earlier append (18, 3, 18, 30720, 1024)
control is reused append (19, 3, 19, 30720, 1024)
answers : List Boolean is Empty
delivery is fn (
  (generation : Int, serial : Int, offset : Int, count : Int), data : List Int
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  Some ((7, generation, 1048576, 2097152, 512, 512), serial, offset, count, data)
outcomes is control fold answers { results, (n, g, t, p, k) } results append (unavailable? (reply ((allocated, n, 1024), delivery ((g, t, p, k), payload))))
""", data=b"abcde" + bytes(1019))

    def test_sparse(self):
        # A hole ends at 1024. The next extent is unwritten. The file
        # ends five bytes later, even though its allocation continues.
        self.compare_read([
            ("request (reading, (18, 1024))", "None"),
            ("result reading", result(1022, bytes(2))),
            ("request (second, (18, 1024))", "None"),
            ("result second", result(1024, bytes(5))),
        ], """
advance is filesystems ext4 file-next
second is advance reading
""", position=1022, count=12, length=1029, mapping=leaf((1, 0x8001, 30)))

    def test_sparse_eof(self):
        self.compare_read([
            ("result done", result(1029, b"")),
            ("unavailable? (advance done)", "true"),
        ], """
advance is filesystems ext4 file-next
items : List Int is Empty
steps is items append 1 append 2
done is steps fold reading { state, n } advance state
""", position=1022, count=12, length=1029, mapping=leaf((1, 0x8001, 30)))

    def follow(self, cases, extra):
        source = self.bind_block("tail-data", b"HELLO" + bytes(1019))
        self.compare_read(cases, source + extra, position=1021, count=7, length=1029,
                          mapping=leaf((0, 1, 30), (1, 1, 27)), blocks=(27, 30),
                          data=bytes(1021) + b"XYZ")

    def after_first(self, cases, extra):
        self.follow(cases, """
advance is filesystems ext4 file-next
transfers : List Int is Empty
block-pair is transfers append 0 append 1
transfer is fn (
  (ticket : Int, offset : Int, step : Int), (bits : List Int, data : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  step = 0
    true then Some ((7, 3, 1048576, 2097152, 512, 512), ticket, 3072, 1024, bits)
    false then Some ((7, 3, 1048576, 2097152, 512, 512), ticket + 1, offset, 1024, data)
received is block-pair fold reading { state, n } reply ((state, 18 + n, 1024), transfer ((18, 30720, n), (bitmap, payload)))
second is advance received
""" + extra)

    def test_follow(self):
        # Each step requires the independent offset and exact bytes
        # before consuming the piece, including the final short one.
        self.follow([
            ("result done", result(1028, b"")),
        ], self.bind("left-bytes", b"XYZ") + self.bind("right-bytes", b"HELL")
            + PAIRS + """
accept is filesystems ext4 file-accept
expected is fn (n : Int, (left : List Int, right : List Int)) -> (Int, List Int)
  n = 18
    true then (1021, left)
    false then (1024, right)
done is serials fold reading { state, n } accept (reply ((reply ((state, n, 1024), mask (n, bitmap)), n + 1, 1024), body (n, (payload, tail-data))), expected (n, (left-bytes, right-bytes)))
""")

    def test_mismatch(self):
        # The same bytes at a different offset and a different byte at
        # the same offset must both prevent the next piece.
        self.compare_read([
            ("result reading", result(1023, b"\0")),
            ("decisions", display([True, True, False])),
        ], """
accept is filesystems ext4 file-accept
rows : List (Int, Int) is Empty
cases is rows append (1022, 0) append (1023, 1) append (1023, 0)
answers : List Boolean is Empty
empty : List Int is Empty
decisions is cases fold answers { results, (p, value) } results append (unavailable? (accept (reading, (p, empty append value))))
""", position=1023, count=4, length=1027, mapping=leaf())

    def test_tickets(self):
        self.after_first([
            ("refusals", display([True] * 9 + [False])),
            ("request (second, (20, 1024))", plan(20, 3)),
        ], """
tickets is collect (11 iterate ({ n } n + 1) take-while ({ n } n <= 20))
refused? is fn (item : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  item
    None then true
    Some item-plan then false
answers : List Boolean is Empty
refusals is tickets fold answers { results, n } results append (refused? (request (second, (n, 1024))))
""")

    def test_second_block(self):
        self.after_first([
            ("request (verified, (19, 1024))", "None"),
            ("request (verified, (21, 1024))", plan(21, 27)),
        ], """
verified is reply ((second, 20, 1024), Some (facts, 20, 3072, 1024, bitmap))
""")

    def missing_block(self, cases):
        self.compare_read(cases, """
advance is filesystems ext4 file-next
second is advance reading
failed is reply ((second, 18, 1024), Some (facts, 18, 3072, 1024, bitmap))
""", position=1023, count=4, length=1027, mapping=leaf((1, 1, 30)), blocks=())

    def test_pending(self):
        self.missing_block([
            ("result reading", result(1023, b"\0")),
            ("request (second, (18, 1024))", plan(18, 3)),
            ("result second", "None"),
            ("unavailable? (advance second)", "true"),
        ])

    def test_late(self):
        # A hole followed by an unallocated data block cannot produce
        # an empty answer or another zero range after the first piece.
        self.missing_block([
            ("result reading", result(1023, b"\0")),
            ("unavailable? failed", "true"),
            ("result failed", "None"),
            ("unavailable? (advance failed)", "true"),
        ])

    def test_completion(self):
        # Consume both blocks with the same reader and verify exhaustion
        # of the requested count one byte before the file ends.
        self.follow([
            ("result done", result(1028, b"")),
            ("unavailable? done", "false"),
            ("request (done, (22, 1024))", "None"),
        ], PAIRS + """
advance is filesystems ext4 file-next
done is serials fold reading { state, n } advance (reply ((reply ((state, n, 1024), mask (n, bitmap)), n + 1, 1024), body (n, (payload, tail-data))))
""")


if __name__ == "__main__":
    unittest.main()
