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
        ], ALLOCATION + CONTENT, data=payload)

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


if __name__ == "__main__":
    unittest.main()
