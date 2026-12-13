"""TK-VFS-SNAPSHOT-FILE-001. Ordinary and zero-size files on fixed data."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_read import DELIVERY
from test_device_tree import Some, display
from test_immutable_file import FILE, MAX, SEEK, SERVICE, data, replies


BASE = SERVICE + f"""
snapshot is vfs immutable-file file-open-snapshot
facts is vfs immutable-file file-metadata
content : List Int is {display(b"abcdef")}
selection is Some (11, 72, content)
limits is (maximum, 256)
opened is snapshot (limits, selection)
shared is share (state opened, (11, 1))
"""
READ = BASE + DELIVERY + """
call is (reference is Some (11, 1), offset is none, count is 8)
alias is (reference is Some (11, 2), offset is none, count is 8)
"""


class SnapshotFile(PublishedComparison):
    def compare_file(self, body, *results):
        self.compare_text(body, VFS_LIBRARY, [FILE], replies(*results), check_file=True)

    def test_acquisition(self):
        self.compare_file(BASE + """
empty : List Int is Empty
unknown : Optional (Int, Int, List Int) is None
zero is Some (72, false, 0, 256, 1)
(
  reply opened, facts (state opened, (11, 1)), facts (state opened, (11, 2)),
  reply (begin ((11, maximum, 256), (zero, Some content))),
  reply (snapshot (limits, Some (11, 72, empty))),
  reply (snapshot (limits, Some (11, 72, content append 256))),
  reply (snapshot (limits, Some (11, 72, empty append (-1)))),
  reply (snapshot (limits, Some (0, 72, content))),
  reply (snapshot (limits, Some (11, 0, content))),
  reply (snapshot ((5, 256), selection)), reply (snapshot ((maximum, 0), selection)),
  reply (snapshot (limits, unknown))
)
""", "FileReference (11, 1)", display(Some((72, False, 0, 256, 1))), "None",
                          *(["InvalidBacking"] * 8), "NoFileReference")

    def test_seek(self):
        self.compare_file(BASE + SEEK + """
a is start (state shared, ((11, 1), 2))
b is read (state a, ((11, 2), none, 2, Some 2))
c is seek-data (state b, ((11, 1), 0))
d is seek-hole (state c, ((11, 2), 0))
e is current (state d, ((11, 2), 0))
f is end (state e, ((11, 1), (-1)))
g is end (state f, ((11, 2), 0))
h is read (state g, ((11, 1), none, 10, Some 6))
i is read (state h, ((11, 2), none, 1, none))
j is drop (state i, (11, 1))
k is drop (state j, (11, 2))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, reply i, reply j, k)
""", "FilePosition 2", data(2, b"cd", 4), "NoFileExtent", "NoFileExtent", "FilePosition 4",
                          "InvalidFileSeek", "FilePosition 0", data(0, b"abcdef", 6), data(6, b"", 6),
                          "FileClosed", "FileResult (InactiveFile, FileReleased)")

    def test_partial(self):
        self.compare_file(READ + """
a is stage-read (state shared, (call, Some 3))
x is complete-read (a, transfer a)
b is stage-read (state (completed x), (alias, Some 0))
y is complete-read (b, no-receipt)
positional is alias with (offset is Some 1)
c is stage-read (state (completed y), (positional, Some 2))
z is complete-read (c, transfer c)
d is stage-read (state (completed z), (alias, Some 4))
last is complete-read (d, transfer d)
e is stage-read (state (completed last), (call, none))
eof is complete-read (e, no-receipt)
(transfer a, reply (completed x), transfer b, reply (completed y),
 reply (completed z), reply (completed last), reply (completed eof))
""", display(Some(b"abc")), data(0, b"abc", 3), "None", "TransferRefused",
                          data(1, b"bc", 3), data(3, b"def", 6), data(6, b"", 6))

    def test_receipts(self):
        self.compare_file(READ + f"""
wrong : List Int is {display(b"ac")}
short : List Int is {display(b"a")}
a is stage-read (state shared, (call, Some 2))
x is complete-read (a, Some wrong)
b is stage-read (state (completed x), (alias, Some 2))
y is complete-read (b, Some short)
c is stage-read (state (completed y), (call, none))
z is complete-read (c, no-receipt)
d is stage-read (state (completed z), (alias, Some (-1)))
r is complete-read (d, no-receipt)
overflow is call with (offset is Some {MAX})
e is stage-read (state (completed r), (overflow, Some 1))
s is complete-read (e, no-receipt)
f is stage-read (state (completed s), (alias, Some 2))
t is complete-read (f, transfer f)
(reply (completed x), reply (completed y), reply (completed z), reply (completed r),
 reply (completed s), reply (completed t))
""", *(["UnconfirmedFileRead"] * 4), "InvalidFileInterval", data(0, b"ab", 2))


if __name__ == "__main__":
    unittest.main()
