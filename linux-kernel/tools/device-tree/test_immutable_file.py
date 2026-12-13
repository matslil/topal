"""TK-VFS-IMMUTABLE-READ-001 and TK-VFS-IMMUTABLE-SEEK-001 on fixed bytes."""

import unittest

from published_directory import VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import display
from test_firmware_namespace import LIBRARIES, MODULES, MOUNT


FILE = KERNEL / "kernel/vfs/immutable-file.t"
MAX = 2**63 - 1
SERVICE = f"""
begin is vfs immutable-file file-open
share is vfs immutable-file file-duplicate
drop is vfs immutable-file file-close
read is vfs immutable-file file-read
state is vfs immutable-file file-state
reply is vfs immutable-file file-reply
none : Optional Int is None
maximum : Int is {MAX}
"""

SEEK = """
start is vfs immutable-file file-seek-start
current is vfs immutable-file file-seek-current
end is vfs immutable-file file-seek-end
unsupported is vfs immutable-file file-unsupported-seek
seek-data is vfs immutable-file file-seek-data
seek-hole is vfs immutable-file file-seek-hole
"""

OPEN = f"""
payload : List Int is {display(b"abcd")}
metadata : Optional (Int, Boolean, Int, Int, Int) is Some (103, false, 4, 292, 1)
opened is begin ((11, maximum, 256), (metadata, Some payload))
shared is share (state opened, (11, 1))
"""


def data(start, part, position):
    return "FileData " + display((start, part, position))


def replies(*items):
    return "(" + ", ".join(items) + ")"


class ImmutableFile(PublishedComparison):
    def test_dense_extent(self):
        # TK-VFS-IMMUTABLE-EXTENT-001. A zero byte is still data.
        self.compare_text(SERVICE + SEEK + f"""
zeros : List Int is {display(bytes(3))}
opened is begin ((11, maximum, 256), (Some (103, false, 3, 292, 1), Some zeros))
shared is share (state opened, (11, 1))
a is start (state shared, ((11, 1), maximum))
b is seek-data (state a, ((11, 2), 1))
c is seek-hole (state b, ((11, 1), 3))
d is seek-data (state c, ((11, 1), -1))
e is read (state d, ((11, 2), none, 1, Some 1))
f is seek-hole (state e, ((11, 1), 0))
g is read (state f, ((11, 2), none, 1, none))
h is seek-data (state g, ((11, 1), 2))
i is drop (state h, (11, 2))
j is seek-hole (state i, ((11, 2), -1))
k is current (state j, ((11, 1), 0))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, reply i, reply j, reply k)
""", VFS_LIBRARY, [FILE], replies(
            f"FilePosition {MAX}", "FilePosition 1", "NoFileExtent", "NoFileExtent",
            data(1, bytes(1), 2), "FilePosition 3", data(3, b"", 3), "FilePosition 2",
            "FileClosed", "NoFileReference", "FilePosition 2",
        ))

    def test_empty_extent(self):
        self.compare_text(SERVICE + SEEK + """
payload : List Int is Empty
opened is begin ((11, maximum, 256), (Some (103, false, 0, 292, 1), Some payload))
a is start (state opened, ((11, 1), 1))
b is seek-data (state a, ((11, 1), 0))
c is seek-hole (state b, ((11, 1), 0))
d is current (state c, ((11, 1), 0))
(reply a, reply b, reply c, reply d)
""", VFS_LIBRARY, [FILE], replies(
            "FilePosition 1", "NoFileExtent", "NoFileExtent", "FilePosition 1",
        ))

    def test_seek(self):
        self.compare_text(SERVICE + SEEK + OPEN + """
a is end (state shared, ((11, 2), -1))
b is read (state a, ((11, 1), none, 2, Some 1))
c is current (state b, ((11, 2), -3))
d is read (state c, ((11, 1), Some 0, 3, Some 3))
e is current (state d, ((11, 2), 0))
f is read (state e, ((11, 1), none, 1, Some 1))
g is start (state f, ((11, 2), 7))
h is read (state g, ((11, 1), none, 2, none))
i is end (state h, ((11, 2), 0))
j is current (state i, ((11, 1), -4))
k is read (state j, ((11, 2), none, 4, Some 4))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, reply i, reply j, reply k)
""", VFS_LIBRARY, [FILE], replies(
            "FilePosition 3", data(3, b"d", 4), "FilePosition 1", data(0, b"abc", 1),
            "FilePosition 1", data(1, b"b", 2), "FilePosition 7", data(7, b"", 7),
            "FilePosition 4", "FilePosition 0", data(0, b"abcd", 4),
        ))

    def test_seek_limits(self):
        # A valid seek to the largest position does not admit a nonzero
        # sequential interval. A positional read still uses its own offset.
        self.compare_text(SERVICE + SEEK + OPEN + """
a is end (state shared, ((11, 1), maximum - 4))
b is read (state a, ((11, 2), none, 1, none))
c is read (state b, ((11, 2), none, 0, none))
d is read (state c, ((11, 2), Some 1, 1, Some 1))
e is current (state d, ((11, 2), 1))
f is current (state e, ((11, 1), 0 - (maximum + 1)))
g is current (state f, ((11, 2), 0))
h is current (state g, ((11, 1), 0 - maximum))
i is current (state h, ((11, 1), -1))
j is end (state i, ((11, 2), maximum - 3))
k is start (state j, ((11, 2), -1))
l is read (state k, ((11, 1), none, 1, Some 1))
(
  reply a, reply b, reply c, reply d, reply e, reply f,
  reply g, reply h, reply i, reply j, reply k, reply l
)
""", VFS_LIBRARY, [FILE], replies(
            f"FilePosition {MAX}", "InvalidFileInterval", data(MAX, b"", MAX),
            data(1, b"b", MAX), "InvalidFileSeek", "InvalidFileSeek",
            f"FilePosition {MAX}", "FilePosition 0", "InvalidFileSeek",
            "InvalidFileSeek", "InvalidFileSeek", data(0, b"a", 1),
        ))

    def test_seek_lifetime(self):
        self.compare_text(SERVICE + SEEK + OPEN + """
other is begin ((12, maximum, 256), (metadata, Some payload))
a is start (state shared, ((11, 2), 2))
b is drop (state a, (11, 2))
c is current (state b, ((11, 2), 1))
d is unsupported (state c, (11, 2))
e is unsupported (state d, (11, 1))
f is end (state e, ((12, 1), -5))
g is read (state f, ((11, 1), none, 1, Some 1))
h is current (state other, ((12, 1), 0))
i is drop (state g, (11, 1))
j is start (state i, ((11, 1), -1))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, reply i, j)
""", VFS_LIBRARY, [FILE], replies(
            "FilePosition 2", "FileClosed", "NoFileReference", "NoFileReference",
            "InvalidFileSeek", "NoFileReference", data(2, b"c", 3), "FilePosition 0",
            "FileReleased", "FileResult (InactiveFile, NoFileReference)",
        ))

    def test_seek_decisions(self):
        # The target can supply unsigned 64-bit magnitudes, and the sum
        # can need an additional bit. Topal itself also admits wider inputs.
        word = 2**64 - 1
        self.compare_application(f"""
advance is vfs immutable-file file-advance-fits?
retreat is vfs immutable-file file-retreat-fits?
limit : Int is {word}
(
  advance (0, 0, 0), advance (-1, 1, 1), advance (1, -1, 1),
  advance (limit, 0, limit), advance (limit, 1, limit),
  advance (limit, 1, limit + 1), advance (limit, limit, limit),
  advance (limit, limit, limit + limit), advance (0, 0, -1),
  retreat (0, 0), retreat (0, 1), retreat (limit, limit),
  retreat (limit, limit + 1), retreat (1, -1), retreat (-1, 0)
)
""", VFS_LIBRARY, [FILE], (
            True, False, False, True, False, True, False, True, False,
            True, False, True, False, False, False,
        ))

    def test_positions(self):
        self.compare_text(SERVICE + OPEN + """
a is read (state shared, ((11, 1), none, 2, Some 2))
b is read (state a, ((11, 2), Some 1, 2, Some 2))
c is read (state b, ((11, 2), none, 3, none))
d is read (state c, ((11, 1), none, 3, Some 2))
e is read (state d, ((11, 2), none, 1, none))
f is read (state e, ((11, 2), Some 0, 1, Some 1))
(reply opened, reply shared, reply a, reply b, reply c, reply d, reply e, reply f)
""", VFS_LIBRARY, [FILE], replies(
            "FileReference (11, 1)", "FileReference (11, 2)",
            data(0, b"ab", 2), data(1, b"bc", 2), "TransferRefused",
            data(2, b"cd", 4), data(4, b"", 4), data(0, b"a", 4),
        ))

    def test_intervals(self):
        # Even EOF and an invalid reference must preserve error ordering.
        self.compare_text(SERVICE + OPEN + """
a is read (state shared, ((11, 1), none, 1, Some 1))
b is read (state a, ((11, 2), none, maximum, Some 3))
c is read (state b, ((11, 2), Some 0, maximum, Some 4))
d is read (state c, ((11, 2), Some maximum, 1, none))
e is read (state d, ((11, 2), Some maximum, 0, none))
f is read (state e, ((11, 1), Some (maximum + 1), 0, none))
g is read (state f, ((11, 1), none, -1, none))
h is read (state g, ((99, 1), Some -1, 0, none))
i is read (state h, ((99, 1), Some 1, -1, none))
j is read (state i, ((11, 2), none, 0, none))
k is read (state j, ((11, 2), none, 1, Some 1))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, reply i, reply j, reply k)
""", VFS_LIBRARY, [FILE], replies(
            data(0, b"a", 1), "InvalidFileInterval", data(0, b"abcd", 1),
            "InvalidFileInterval", data(MAX, b"", 1), "InvalidFileInterval",
            "InvalidFileInterval", "InvalidFileInterval", "NoFileReference",
            data(1, b"", 1), data(1, b"b", 2),
        ))

    def test_quantum(self):
        bindings = []
        sample = self.bind_bytes(0, bytes(range(256)) + b"\0\xff", bindings)
        self.compare_text(SERVICE + "\n".join(bindings) + f"""
metadata : Optional (Int, Boolean, Int, Int, Int) is Some (5, false, 258, 493, 1)
opened is begin ((12, maximum, 256), (metadata, Some {sample}))
a is read (state opened, ((12, 1), none, 258, Some 258))
b is read (state a, ((12, 1), none, 258, Some 256))
c is read (state b, ((12, 1), Some 255, 4, Some 3))
d is read (state c, ((12, 1), none, 258, Some 2))
e is read (state d, ((12, 1), none, 1, none))
(reply a, reply b, reply c, reply d, reply e)
""", VFS_LIBRARY, [FILE], replies(
            "TransferRefused", data(0, bytes(range(256)), 256),
            data(255, b"\xff\0\xff", 256), data(256, b"\0\xff", 258), data(258, b"", 258),
        ))

    def test_small_profile(self):
        # A smaller modeled target distinguishes both supplied limits
        # from hard-coded values in the ordinary x86-64 examples.
        self.compare_text(SERVICE + OPEN + """
small is begin ((19, 5, 2), (metadata, Some payload))
a is read (state small, ((19, 1), none, 5, Some 2))
b is read (state a, ((19, 1), none, 4, Some 2))
c is read (state b, ((19, 1), Some 0, 4, Some 2))
d is read (state c, ((19, 1), none, 3, Some 2))
e is read (state d, ((19, 1), none, 2, none))
f is read (state e, ((19, 1), none, 1, none))
(reply a, reply b, reply c, reply d, reply e, reply f)
""", VFS_LIBRARY, [FILE], replies(
            data(0, b"ab", 2), "InvalidFileInterval", data(0, b"ab", 2),
            data(2, b"cd", 4), "InvalidFileInterval", data(4, b"", 4),
        ))

    def test_lifetime(self):
        self.compare_text(SERVICE + OPEN + """
other is begin ((12, maximum, 256), (metadata, Some payload))
a is read (state shared, ((11, 2), none, 1, Some 1))
b is drop (state a, (11, 2))
c is share (state b, (11, 2))
d is share (state c, (11, 1))
e is read (state d, ((11, 2), none, 1, Some 1))
f is read (state e, ((11, 3), none, 1, Some 1))
g is drop (state f, (11, 1))
h is drop (state g, (11, 1))
i is drop (state h, (11, 3))
j is read (state i, ((11, 3), none, 1, Some 1))
k is drop (state other, (11, 1))
l is read (state k, ((12, 1), none, 1, Some 1))
(reply a, reply b, reply c, reply d, reply e, reply f, reply g, reply h, i, j, reply k, reply l)
""", VFS_LIBRARY, [FILE], replies(
            data(0, b"a", 1), "FileClosed", "NoFileReference", "FileReference (11, 3)",
            "NoFileReference", data(1, b"b", 2), "FileClosed", "NoFileReference",
            "FileResult (InactiveFile, FileReleased)", "FileResult (InactiveFile, NoFileReference)",
            "NoFileReference", data(0, b"a", 1),
        ))

    def test_confirmation(self):
        self.compare_text(SERVICE + OPEN + """
a is read (state shared, ((11, 1), none, 3, Some -1))
b is read (state a, ((11, 2), none, 3, Some 0))
c is read (state b, ((11, 1), none, 3, Some 2))
d is read (state c, ((11, 2), Some 1, 3, Some 4))
e is read (state d, ((11, 2), none, 3, Some 3))
(reply a, reply b, reply c, reply d, reply e)
""", VFS_LIBRARY, [FILE], replies(
            "TransferRefused", "TransferRefused", "TransferRefused", "TransferRefused",
            data(0, b"abc", 3),
        ))

    def test_system_tree(self):
        # Keep lookup, index and backing together through open. Afterwards
        # the two references retain the property's bytes and position.
        modules = sorted([*MODULES, FILE], key=lambda path: (path.parent.name, path.stem))
        self.compare_text(self.snapshot_source() + MOUNT + SERVICE + SEEK + f"""
key : List Int is {display(b"/port@2/../zero")}
flag : List Int is {display(b"flag")}
member : List Int is {display(b"/bin/busybox")}
one is facts (attached, lookup (attached, (absent, base-path concat key)))
empty is facts (attached, lookup (attached, (Some 101, flag)))
other is facts (attached, lookup (attached, (absent, member)))
opened is begin ((11, maximum, 256), (one, contents (index, one)))
also is begin ((12, maximum, 256), (empty, contents (index, empty)))
rejected is begin ((13, maximum, 256), (other, contents (index, other)))
shared is share (state opened, (11, 1))
a is read (state shared, ((11, 2), none, 9, none))
b is read (state a, ((11, 1), none, 9, Some 1))
c is read (state b, ((11, 2), none, 9, none))
d is read (state c, ((11, 2), Some 0, 9, Some 1))
e is read (state d, ((11, 1), none, 9, none))
f is read (state also, ((12, 1), none, 9, none))
g is end (state e, ((11, 1), -1))
h is read (state g, ((11, 2), none, 1, Some 1))
i is current (state f, ((12, 1), 1))
j is end (state i, ((12, 1), 0))
(reply a, reply b, reply c, reply d, reply e, reply f, rejected, reply g, reply h, reply i, reply j)
""", LIBRARIES, modules, replies(
            "TransferRefused", data(0, b"\0", 1), data(1, b"", 1), data(0, b"\0", 1),
            data(1, b"", 1), data(0, b"", 0), "FileResult (InactiveFile, InvalidBacking)",
            "FilePosition 0", data(0, b"\0", 1), "FilePosition 1", "FilePosition 0",
        ))

    def test_open(self):
        self.compare_text(SERVICE + OPEN + """
nothing : Optional List Int is None
missing : Optional (Int, Boolean, Int, Int, Int) is None
empty : List Int is Empty
zero is Some (7, false, 0, 292, 1)
bad is Some (7, false, 1, 292, 1)
flag is begin ((11, maximum, 256), (zero, Some empty))
(
  begin ((0, maximum, 256), (metadata, Some payload)),
  begin ((11, 3, 256), (metadata, Some payload)),
  begin ((11, maximum, 0), (metadata, Some payload)),
  begin ((11, maximum, 256), (metadata, Some empty)),
  begin ((11, maximum, 256), (missing, Some payload)),
  begin ((11, maximum, 256), (zero, nothing)),
  begin ((11, maximum, 256), (Some (0, false, 0, 292, 1), Some empty)),
  begin ((11, maximum, 256), (Some (7, true, 0, 365, 1), Some empty)),
  begin ((11, maximum, 256), (Some (7, false, 0, 292, 2), Some empty)),
  begin ((11, maximum, 256), (bad, Some (empty append 256))),
  begin ((11, maximum, 256), (bad, Some (empty append -1))),
  reply flag, reply (read (state flag, ((11, 1), none, 8, none)))
)
""", VFS_LIBRARY, [FILE], replies(
            *(["FileResult (InactiveFile, InvalidBacking)"] * 11),
            "FileReference (11, 1)", data(0, b"", 0),
        ))


if __name__ == "__main__":
    unittest.main()
