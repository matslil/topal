"""TK-X64-DESCRIPTOR-SEEK-001 on synthetic register images and owners."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_handoff import FILE_OWNER, INITIAL, MODULES
from test_descriptors import TABLE, answers
from test_immutable_file import MAX, data


LOOKUP = """
decode is vfs descriptor-arguments decode-descriptor
origins is vfs descriptors slots-inherited-descriptions
observe is vfs descriptors slots-seek-source
prepare is vfs descriptor-arguments descriptor-seek
request is vfs descriptor-arguments descriptor-seek-request
result is vfs descriptor-arguments descriptor-seek-result
live is after done
initial-owners is origins (done, limit)
nothing : Optional Int is None
ignored is (position is nothing, invalid is false, no-extent is false)
"""
TABLE_ONLY = INITIAL + """
done is inherit ((original, limit), (statuses, receipts))
""" + LOOKUP
MEMBER = INITIAL + FILE_OWNER + """
pending is offer ((previous, (77, 1)), (profile file-owner, facts))
reports is owners (streams, receipt pending)
done is inherit ((original, limit), (statuses, reports))
moved is finish (pending, confirmed (done, profile file-slot))
acquired is vfs immutable-file file-acquired
seek is vfs immutable-file file-seek-slot
outcome is vfs immutable-file file-seek-outcome
""" + LOOKUP


class DescriptorSeek(PublishedComparison):
    def test_precedence(self):
        self.compare_text(TABLE_ONLY + f"""
stream is observe ((live, limit), (decode {HIGH + 1}, ref (live, 1)))
gone is observe ((live, limit), (decode 5, no-ref))
bad is prepare ((initial-owners, gone), (0, 5))
mode is prepare ((initial-owners, stream), (0, {WORD}))
a is prepare ((initial-owners, stream), (0, 0))
b is prepare ((initial-owners, stream), ({MAX + 1}, 1))
c is prepare ((initial-owners, stream), (0, 2))
d is prepare ((initial-owners, stream), (0, 3))
e is prepare ((initial-owners, stream), ({WORD}, {HIGH + 4}))
command is request e
(
  result (bad, ignored), result (mode, ignored), result (a, ignored),
  result (b, ignored), result (c, ignored), result (d, ignored),
  result (e, ignored), command reference
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            "Some -9", "Some -22", *(["Some -29"] * 5), "None",
        ))

    def test_alias(self):
        self.compare_text(MEMBER + f"""
plan is copy (live, (3, 0, false))
shared is share-file (moved, ref (live, 3))
both is table (commit (live, (plan, report (acquired shared))))
alias is observe ((both, limit), (decode {HIGH + 4}, ref (both, 4)))
primary is observe ((both, limit), (decode 3, ref (both, 3)))
a is prepare ((initial-owners, alias), (1, {HIGH + 3}))
b is prepare ((initial-owners, primary), (0, 1))
c is prepare ((initial-owners, primary), (0, 4))
d is prepare ((initial-owners, alias), ({WORD}, 2))
x is seek (owner shared, request a)
y is seek (owner x, request b)
z is seek (owner y, request c)
w is seek (owner z, request d)
last is read-file (owner w, (ref (both, 3), 1, Some 1))
(
  result (a, outcome x), result (b, outcome y), result (c, outcome z),
  result (d, outcome w), reply last, describe (owner last, ref (both, 4))
)
""", VFS_LIBRARY, MODULES, answers(
            "Some 1", "Some 1", "Some 4", "Some 3", data(3, b"d", 4),
            "Some (5, false, 4, 493, 1)",
        ))

    def test_errors(self):
        # The signed minimum, -1, EOF and beyond. No rejection moves offset 2.
        self.compare_text(MEMBER + f"""
source is observe ((live, limit), (decode 3, ref (live, 3)))
target is (initial-owners, source)
a is prepare (target, ({MAX + 1}, 3))
b is prepare (target, ({WORD}, 4))
c is prepare (target, (4, 3))
d is prepare (target, ({MAX}, 4))
e is prepare (target, ({WORD}, 0))
f is prepare (target, ({MAX}, 1))
g is prepare (target, (0, 5))
h is prepare (target, (0, 1))
r is seek (moved, request a)
s is seek (owner r, request b)
t is seek (owner s, request c)
u is seek (owner t, request d)
v is seek (owner u, request e)
w is seek (owner v, request f)
x is seek (owner w, request g)
y is seek (owner x, request h)
(
  result (a, outcome r), result (b, outcome s), result (c, outcome t),
  result (d, outcome u), result (e, outcome v), result (f, outcome w),
  result (g, outcome x), result (h, outcome y)
)
""", VFS_LIBRARY, MODULES, answers(
            *(["Some -6"] * 4), *(["Some -22"] * 3), "Some 2",
        ))

    def test_unavailable(self):
        self.compare_text(TABLE_ONLY + f"""
file is observe ((live, limit), (decode 3, ref (live, 3)))
wrong is observe ((live, limit), (decode 3, Some (4, 2)))
small is observe ((live, 15), (decode 3, ref (live, 3)))
invalid is observe ((live, limit), (decode {WORD + 1}, no-ref))
a is prepare ((empty, file), (0, 0))
b is prepare ((initial-owners, wrong), (0, 5))
c is prepare ((initial-owners, small), (0, 5))
d is prepare ((initial-owners, invalid), (0, 5))
e is prepare ((initial-owners, file), (-1, 0))
f is prepare ((initial-owners, file), (0, {WORD + 1}))
g is prepare ((initial-owners, file), ({WORD}, 1))
h is prepare ((initial-owners, file), ({MAX + 1}, 0))
negative is request g
minimum is request h
(
  a, b, c, d, e, f, negative offset, minimum offset
)
""", VFS_LIBRARY, [ADAPTER, TABLE], answers(
            *(["SeekUnavailable"] * 6), "-1", str(-2**63),
        ))

    def test_reuse(self):
        # Replace input with the file, then use an old observation.
        self.compare_text(MEMBER + """
old-input is ref (live, 0)
shared is share-file (moved, ref (live, 3))
displace is note (report (acquired shared), (0, old-input, Some true))
both is table (commit (live, (replace (live, (3, 0)), displace)))
alias is observe ((both, limit), (decode 0, ref (both, 0)))
stale is observe ((both, limit), (decode 0, old-input))
a is prepare ((initial-owners, alias), (1, 0))
b is prepare ((initial-owners, stale), (0, 0))
x is seek (owner shared, request a)
y is seek (owner x, request b)
wrong is seek (previous, request a)
next-byte is read-file (owner y, (ref (both, 3), 1, Some 1))
(
  ref (both, 0), result (a, outcome x), result (b, outcome y),
  result (a, outcome wrong), reply wrong, reply next-byte
)
""", VFS_LIBRARY, MODULES, answers(
            "Some (4, 2)", "Some 1", "None", "None", "NoFileReference", data(1, b"b", 2),
        ))

    def test_inconsistent(self):
        self.compare_text(MEMBER + """
pair is ref (live, 3)
source is observe ((live, limit), (decode 3, pair))
a is prepare ((initial-owners, source), (1, 3))
b is prepare ((initial-owners, source), (1, 4))
c is prepare ((initial-owners, source), (0, 1))
d is prepare ((initial-owners, source), (0, 5))
none is (reference is pair, offset is 0, start is false, current is false, end is false, data is false, hole is false)
many is (reference is pair, offset is 0, start is true, current is false, end is false, data is false, hole is true)
x is seek (moved, none)
y is seek (owner x, many)
z is seek (owner y, request c)
same is (position is Some 1, invalid is false, no-extent is false)
wrong is (position is Some 2, invalid is false, no-extent is false)
missing is (position is nothing, invalid is false, no-extent is true)
invalid is (position is nothing, invalid is true, no-extent is false)
both is (position is Some 1, invalid is false, no-extent is true)
(
  reply x, reply y, result (c, outcome z), result (a, wrong),
  result (b, same), result (a, invalid), result (c, missing), result (d, same),
  result (a, both), result (a, ignored), result (a, same)
)
""", VFS_LIBRARY, MODULES, answers(
            "NoFileReference", "NoFileReference", "Some 2", *(["None"] * 7), "Some 1",
        ))


if __name__ == "__main__":
    unittest.main()
