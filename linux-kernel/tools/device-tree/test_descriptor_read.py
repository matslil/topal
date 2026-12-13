"""TK-VFS-IMMUTABLE-DELIVERY-001 and TK-X64-DESCRIPTOR-READ-001."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptors import answers
from test_device_tree import display
from test_immutable_file import FILE, MAX, OPEN, SERVICE, data


DELIVERY = """
stage-read is vfs immutable-file file-prepare-read
transfer is vfs immutable-file file-read-transfer
complete-read is vfs immutable-file file-finish-read
observed is vfs immutable-file file-read-outcome
no-receipt : Optional List Int is None
"""
LOCAL = SERVICE + OPEN + DELIVERY + """
pair is Some (11, 2)
sequential is (reference is pair, offset is none, count is 10)
positional is (reference is pair, offset is Some 2, count is 10)
"""


class DescriptorRead(PublishedComparison):
    def test_delivery(self):
        self.compare_text(LOCAL + """
a is stage-read (state shared, (positional, Some 2))
offered is transfer a
b is complete-read (a, offered)
c is stage-read (state b, (sequential, Some 3))
d is complete-read (c, no-receipt)
e is stage-read (state d, (sequential, Some 5))
f is complete-read (e, Some payload)
g is stage-read (state f, (sequential, none))
h is complete-read (g, no-receipt)
i is stage-read (state h, (positional, Some 2))
j is complete-read (i, transfer i)
(
  offered, reply b, transfer c, reply d, reply f,
  transfer g, reply h, reply j
)
""", VFS_LIBRARY, [FILE], answers(
            "Some " + display(b"cd"), data(2, b"cd", 0), "None",
            "TransferRefused", data(0, b"abcd", 4), "None",
            data(4, b"", 4), data(2, b"cd", 4),
        ))

    def test_receipts(self):
        self.compare_text(LOCAL + f"""
short : List Int is {display(b"abc")}
wrong : List Int is {display(b"abce")}
long : List Int is {display(b"abcde")}
extra : List Int is {display(b"a")}
a is stage-read (state shared, (sequential, Some 4))
b is complete-read (a, no-receipt)
c is stage-read (state b, (sequential, Some 4))
d is complete-read (c, Some short)
e is stage-read (state d, (sequential, Some 4))
f is complete-read (e, Some wrong)
g is stage-read (state f, (sequential, Some 4))
h is complete-read (g, Some long)
i is stage-read (state h, (sequential, Some 4))
j is complete-read (i, transfer i)
k is stage-read (state j, (sequential, Some 4))
l is complete-read (k, Some extra)
m is read (state l, ((11, 1), none, 1, none))
(reply b, reply d, reply f, reply h, reply j, reply l, reply m)
""", VFS_LIBRARY, [FILE], answers(
            *(["UnconfirmedFileRead"] * 4), data(0, b"abcd", 4),
            "UnconfirmedFileRead", data(4, b"", 4),
        ))

    def test_quantum(self):
        bindings = []
        sample = self.bind_bytes(0, bytes(range(256)) + b"ab", bindings)
        self.compare_text(SERVICE + DELIVERY + "\n".join(bindings) + f"""
facts is Some (5, false, 258, 493, 1)
member is begin ((12, maximum, 256), (facts, Some {sample}))
pair is Some (12, 1)
all is (reference is pair, offset is none, count is 258)
part is (reference is pair, offset is Some 255, count is 99)
a is stage-read (state member, (all, Some 255))
b is complete-read (a, no-receipt)
c is stage-read (state b, (all, Some 256))
d is complete-read (c, transfer c)
e is stage-read (state d, (part, Some 3))
f is complete-read (e, transfer e)
g is stage-read (state f, (all, Some 2))
h is complete-read (g, transfer g)
(transfer a, reply b, reply d, reply f, reply h)
""", VFS_LIBRARY, [FILE], answers(
            "None", "TransferRefused", data(0, bytes(range(256)), 256),
            data(255, b"\xffab", 256), data(256, b"ab", 258),
        ))
