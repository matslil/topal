"""TK-VFS-SNAPSHOT-TRANSFER-001. One synthetic read with bounded pieces."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptor_read import ARGUMENTS
from test_descriptor_seek import TABLE_ONLY
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_exec_descriptors import LIBRARIES
from test_immutable_file import FILE, MAX, data, replies
from test_proc_auxv import OPEN, OPEN_MODULES, READ as READ_WORDS, VECTOR
from test_snapshot_file import READ


TRANSFER = """
propose-read is vfs immutable-file file-prepare-snapshot
pieces is vfs immutable-file file-snapshot-transfer
finish-read is vfs immutable-file file-finish-snapshot
publish-read is vfs immutable-file file-publish-snapshot
transition-read is vfs immutable-file file-completed-snapshot
value-for is vfs immutable-file file-snapshot-value
report-read is vfs immutable-file file-snapshot-outcome
no-pieces : List (Int, List Int) is Empty
"""
SMALL = READ + TRANSFER + """
approval is fn (result : Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean), value : Optional Int) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int, amount : Optional Int, pieces : List (Int, Int), invalid : Boolean, refused : Boolean, untouched : Boolean, value : Optional Int)
  (reference is result reference, offset is result offset, count is result count, amount is result amount, pieces is result pieces, invalid is result invalid, refused is result refused, untouched is result untouched, value is value)

unit is snapshot ((maximum, 2), selection)
aliases is share (state unit, (11, 1))
live is state aliases
"""


RESULT = """
result-for is vfs descriptor-arguments descriptor-snapshot-result
decide is vfs descriptor-arguments descriptor-snapshot-return
"""
VECTOR_READ = OPEN + READ_WORDS + TRANSFER + RESULT + """
args is words (4, 0, 304, absent)
source is check-slot ((live, limit), (select-slot args, pair))
plan-read is read-plan (args, (origins, source))
"""

REPORT = TABLE_ONLY + ARGUMENTS + RESULT + """
fresh is allocate (live, (false, 0))
installed is table (commit (live, (fresh, report (Some (5, 1)))))
handle is ref (installed, 4)
selected is check ((installed, limit), (decode 4, handle))
plan is route (words (4, 0, 304, nothing), (initial-owners, selected))
parts is empty append (0, 256) append (256, 48)
complete is (reference is handle, offset is nothing, count is 304, amount is Some 304, pieces is parts, invalid is false, refused is false, untouched is false)
"""


def receipt(name, rows):
    lines, value = [], "no-pieces"
    for i, (offset, payload) in enumerate(rows):
        part = f"{name}-bytes{i}"
        lines.append(f"{part} : List Int is {display(payload)}")
        value += f" append ({offset}, {part})"
    return "\n".join([*lines, f"{name} is {value}"])


class SnapshotRead(PublishedComparison):
    def compare_read(self, body, *results):
        self.compare_text(SMALL + body, VFS_LIBRARY, [FILE], replies(*results), check_file=True)

    def test_read_size(self):
        # TK-VFS-READ-COUNT-001. Intersect the three independent end
        # positions in Python. Never allocate a file of the modeled size.
        word = 2**64 - 1
        cases = [
            (0, word, word, word), (word, word, word, word),
            (word, 0, word, word), (word, word - 1, word, word),
            (word, 0, 0, word), (word, 0, word, 0),
            (304, 0, 304, 256), (304, 0, 304, 304), (304, 1, 304, 304),
            (304, 256, 304, 256), (304, 256, 47, 256), (304, 305, 1, 256),
            (word, MAX, MAX + 1, word), (word, 2**32, 2**32 + 1, 2**32),
        ]
        calls = ",\n  ".join("size-for " + display(case) for case in cases)
        expected = tuple(
            max(0, min(size, offset + count, offset + limit) - offset)
            for size, offset, count, limit in cases
        )
        self.compare_text(
            f"size-for is vfs immutable-file file-read-size\n(\n  {calls}\n)\n",
            VFS_LIBRARY, [FILE], display(expected), check_file=True,
        )

    def test_pieces(self):
        self.compare_read("""
a is propose-read (live, (call, Some 9))
x is finish-read (a, pieces a)
report is report-read x
first-read is publish-read (x, approval (report, Some 6))
b is propose-read (state (transition-read first-read), (alias, none))
y is finish-read (b, no-pieces)
last-read is publish-read (y, approval (report-read y, Some 0))
(
  pieces a, report reference, report offset, report count, report amount, report pieces,
  reply (transition-read first-read), pieces b, reply (transition-read last-read)
)
""", display([(0, b"ab"), (2, b"cd"), (4, b"ef")]), "Some (11, 1)", "None", "8",
                          "Some 6", display([(0, 2), (2, 2), (4, 2)]),
                          data(0, b"abcdef", 6), "Empty", data(6, b"", 6))

    def test_prefix(self):
        self.compare_read("""
a is propose-read (live, (call, Some 3))
x is finish-read (a, pieces a)
first-read is publish-read (x, approval (report-read x, Some 3))
positional is alias with (offset is Some 1)
b is propose-read (state (transition-read first-read), (positional, Some 4))
y is finish-read (b, pieces b)
second-read is publish-read (y, approval (report-read y, Some 4))
c is propose-read (state (transition-read second-read), (alias, Some 3))
z is finish-read (c, pieces c)
last-read is publish-read (z, approval (report-read z, Some 3))
(
  pieces a, reply (transition-read first-read), pieces b, reply (transition-read second-read),
  pieces c, reply (transition-read last-read)
)
""", display([(0, b"ab"), (2, b"c")]), data(0, b"abc", 3),
                          display([(0, b"bc"), (2, b"de")]), data(1, b"bcde", 3),
                          display([(0, b"de"), (2, b"f")]), data(3, b"def", 6))

    def test_commit(self):
        # Even a correct byte receipt cannot publish a different call.
        mismatches = [
            ("out", "none"), ("out", "Some 5"),
            ("out with (reference is Some (11, 2))", "Some 6"),
            ("out with (offset is Some 0)", "Some 6"),
            ("out with (count is 7)", "Some 6"),
            ("out with (amount is Some 5)", "Some 6"),
            ("out with (pieces is short)", "Some 6"),
            ("out with (invalid is true)", "Some 6"),
            ("out with (refused is true)", "Some 6"),
            ("out with (untouched is true)", "Some 6"),
        ]
        lines, observed = [], []
        for i, (report, number) in enumerate(mismatches):
            lines.append(f"p{i} is publish-read (x, approval ({report}, {number}))")
            observed.extend([f"value-for p{i}", f"reply (transition-read p{i})"])
        self.compare_read(f"""
a is propose-read (live, (call, Some 6))
x is finish-read (a, pieces a)
out is report-read x
short : List (Int, Int) is Empty
{chr(10).join(lines)}
accepted is publish-read (x, approval (out, Some 6))
(
  {", ".join(observed)}, value-for accepted, reply (transition-read accepted)
)
""", *(["None", "UnconfirmedFileRead"] * len(mismatches)), "Some 6", data(0, b"abcdef", 6))

    def test_receipts(self):
        full = [(0, b"ab"), (2, b"cd"), (4, b"ef")]
        rejected = [
            full[:-1], full[1:], full[::-1], full + [(6, b"")],
            full[:1] + [(3, b"cd"), full[-1]],
            [(0, b"abcd"), full[-1]], full[:-1] + [(4, b"eg")],
        ]
        lines = ["a is propose-read (live, (call, Some 6))"]
        outcomes = []
        for i, rows in enumerate(rejected):
            lines.append(receipt(f"rows{i}", rows))
            lines.append(f"r{i} is finish-read (a, rows{i})")
            lines.append(f"p{i} is publish-read (r{i}, approval (report-read r{i}, Some 6))")
            outcomes.append(f"reply (transition-read p{i})")
        # Use the state after the last mismatch. Only the exact receipt
        # can move either alias, including after several correct pieces.
        last = len(rejected) - 1
        self.compare_read("\n".join(lines) + f"""
failed is report-read r{last}
b is propose-read (state (transition-read p{last}), (alias, Some 6))
{receipt("all-rows", full)}
x is finish-read (b, all-rows)
(
  {", ".join(outcomes)}, failed amount, failed pieces, value-for p{last},
  reply (transition-read (publish-read (x, approval (report-read x, Some 6))))
)
""", *(["UnconfirmedFileRead"] * len(rejected)), "None", "Empty", "None", data(0, b"abcdef", 6))

    def test_bounds(self):
        self.compare_read(f"""
a is propose-read (live, (call, none))
b is propose-read (live, (call, Some (-1)))
c is propose-read (live, (call, Some 0))
d is propose-read (live, (call with (count is 0), none))
e is propose-read (live, (call with (offset is Some {MAX}), Some 6))
f is propose-read (live, (call with (offset is Some 6), none))
g is propose-read (live, (call with (count is {MAX}), Some {MAX}))
{receipt("extra", [(0, b"x")])}
unexpected is finish-read (f, extra)
ra is finish-read (a, no-pieces)
rb is finish-read (b, no-pieces)
rc is finish-read (c, no-pieces)
rd is finish-read (d, no-pieces)
re is finish-read (e, no-pieces)
rf is finish-read (f, no-pieces)
(
  pieces a, reply (transition-read (publish-read (ra, approval (report-read ra, none)))),
  pieces b, reply (transition-read (publish-read (rb, approval (report-read rb, none)))),
  pieces c, reply (transition-read (publish-read (rc, approval (report-read rc, Some -14)))),
  reply (transition-read (publish-read (rd, approval (report-read rd, Some 0)))),
  reply (transition-read (publish-read (re, approval (report-read re, Some -22)))),
  reply (transition-read (publish-read (rf, approval (report-read rf, Some 0)))),
  reply (transition-read (publish-read (unexpected, approval (report-read unexpected, Some 0)))), pieces g
)
""", "Empty", "UnconfirmedFileRead", "Empty", "UnconfirmedFileRead", "Empty",
                          "TransferRefused", data(0, b"", 0), "InvalidFileInterval",
                          data(6, b"", 0), "UnconfirmedFileRead",
                          display([(0, b"ab"), (2, b"cd"), (4, b"ef")]))

    def test_status(self):
        self.compare_read("""
missing : Optional (Int, Int) is None
a is propose-read (live, (call, Some 0))
b is propose-read (live, (call with (offset is Some 6), none))
c is propose-read (live, (call with (reference is missing), none))
x is finish-read (a, no-pieces)
y is finish-read (b, no-pieces)
z is finish-read (c, no-pieces)
bad is publish-read (x, approval (report-read x, Some 0))
wrong is publish-read (x, approval (report-read x, Some 1))
failed is publish-read (x, approval (report-read x, Some -14))
unknown is publish-read (y, approval (report-read y, none))
eof is publish-read (y, approval (report-read y, Some 0))
idle is publish-read (z, approval (report-read z, Some 0))
stale is publish-read (z, approval (report-read x, Some -14))
(
  value-for bad, value-for wrong, value-for failed, reply (transition-read failed),
  value-for unknown, reply (transition-read unknown),
  value-for eof, reply (transition-read eof), value-for idle, value-for stale
)
""", "None", "None", "Some -14", "TransferRefused", "None", "UnconfirmedFileRead",
                          "Some 0", data(6, b"", 0), "Some 0", "None")

    def test_selection(self):
        self.compare_read("""
closed is drop (live, (11, 1))
last is drop (state closed, (11, 2))
ordinary is begin ((11, maximum, 2), (Some (72, false, 6, 256, 1), Some content))
a is propose-read (state closed, (call, Some 6))
b is propose-read (state last, (alias, Some 6))
c is propose-read (state ordinary, (call, Some 6))
d is stage-read (state ordinary, (call, Some 1))
e is stage-read (state ordinary, (call, Some 6))
ra is finish-read (a, no-pieces)
rb is finish-read (b, no-pieces)
rc is finish-read (c, no-pieces)
(
  reply (transition-read (publish-read (ra, approval (report-read ra, none)))),
  reply (transition-read (publish-read (rb, approval (report-read rb, none)))),
  reply (transition-read (publish-read (rc, approval (report-read rc, none)))),
  reply (completed (complete-read (d, no-receipt))),
  reply (completed (complete-read (e, transfer e)))
)
""", "NoFileReference", "NoFileReference", "NoFileReference",
                          "TransferRefused", data(0, b"ab", 2))

    def compare_result(self, body, *results):
        self.compare_text(REPORT + body, VFS_LIBRARY, [ADAPTER, TABLE],
                          display(results), check_file=True)

    def test_sizes(self):
        self.compare_result("""
short is empty append (0, 255) append (255, 49)
large is empty append (0, 304)
gap is empty append (0, 256) append (257, 48)
over is empty append (0, 256) append (256, 49)
extra is parts append (304, 0)
wrong-order is empty append (256, 48) append (0, 256)
(
  handle, result-for (plan, complete),
  result-for (plan, complete with (amount is Some 0, pieces is empty)),
  result-for (plan, complete with (amount is Some 256, pieces is empty append (0, 256))),
  result-for (plan, complete with (pieces is short)),
  result-for (plan, complete with (pieces is large)),
  result-for (plan, complete with (pieces is gap)),
  result-for (plan, complete with (pieces is over, amount is Some 305)),
  result-for (plan, complete with (pieces is extra)),
  result-for (plan, complete with (pieces is wrong-order)),
  result-for (plan, complete with (amount is Some 303)),
  result-for (plan, complete with (pieces is empty))
)
""", Some((5, 1)), Some(304), Some(0), Some(256), *([None] * 8))

    def test_binding(self):
        self.compare_result("""
fault is complete with (amount is nothing, pieces is empty, refused is true)
invalid is fault with (refused is false, invalid is true)
early is route (words (6, 0, 304, nothing), (initial-owners, check ((installed, limit), (decode 6, no-ref))))
idle is (reference is no-ref, offset is nothing, count is 0, amount is nothing, pieces is empty, invalid is false, refused is false, untouched is true)
(
  result-for (plan, fault), result-for (plan, invalid), result-for (early, idle),
  result-for (early, idle with (amount is Some 0, untouched is false)),
  result-for (plan, fault with (pieces is parts)),
  result-for (plan, fault with (invalid is true)),
  result-for (plan, fault with (refused is false)),
  result-for (plan, invalid with (untouched is true)),
  result-for (plan, complete with (invalid is true)),
  result-for (plan, complete with (untouched is true)),
  result-for (plan, complete with (refused is true)),
  result-for (plan, complete with (reference is Some (5, 2))),
  result-for (plan, complete with (count is 305)),
  result-for (plan, complete with (offset is Some 0)),
  result-for (plan, fault with (count is 305))
)
""", Some(-14), Some(-22), Some(-9), *([None] * 12))

    def test_target(self):
        # Portable delivery accepts two-byte pieces. The x86-64 result
        # requires 256 bytes for any piece before the last.
        self.compare_text(REPORT + TRANSFER + f"""
owner is vfs immutable-file file-state
snapshot is vfs immutable-file file-open-snapshot
payload : List Int is {display(b"abcdef")}
opened is snapshot (({MAX}, 2), Some (5, 72, payload))
a is propose-read (owner opened, (command plan, Some 6))
x is finish-read (a, pieces a)
out is report-read x
rejected is publish-read (x, decide (plan, out))
b is propose-read (owner (transition-read rejected), (command plan, Some 0))
y is finish-read (b, no-pieces)
refused is publish-read (y, decide (plan, report-read y))
c is propose-read (owner (transition-read refused), (command plan, Some 2))
z is finish-read (c, pieces c)
accepted is publish-read (z, decide (plan, report-read z))
d is propose-read (owner (transition-read accepted), (command plan, Some 2))
(
  out amount, out pieces, value-for rejected, value-for refused,
  pieces c, value-for accepted, pieces d
)
""", VFS_LIBRARY, [ADAPTER, TABLE, FILE], display((
            Some(6), [(0, 2), (2, 2), (4, 2)], None, Some(-14),
            [(0, b"ab")], Some(2), [(0, b"cd")],
        )), check_file=True)

    def compare_vector(self, body, *results):
        self.compare_text(VECTOR_READ + body, LIBRARIES, OPEN_MODULES,
                          display(results), check_file=True)

    def test_one_call(self):
        # The installed descriptor names the authorized file from startup.
        self.compare_vector("""
a is propose-read (description, (command plan-read, Some 304))
x is finish-read (a, pieces a)
out is report-read x
first-read is publish-read (x, decide (plan-read, out))
b is propose-read (owner (transition-read first-read), (command plan-read, absent))
y is finish-read (b, no-pieces)
last-read is publish-read (y, decide (plan-read, report-read y))
(
  returned installed, pair, pieces a, out pieces,
  value-for first-read, pieces b, value-for last-read
)
""", Some(4), Some((5, 1)), [(0, VECTOR[:256]), (256, VECTOR[256:])],
                            [(0, 256), (256, 48)], Some(304), [], Some(0))

    def test_positional(self):
        self.compare_vector("""
at-one is words (4, 0, 304, Some 1)
positional is read-plan (at-one, (origins, source))
a is propose-read (description, (command positional, Some 304))
x is finish-read (a, pieces a)
first-read is publish-read (x, decide (positional, report-read x))
b is propose-read (owner (transition-read first-read), (command plan-read, Some 257))
y is finish-read (b, pieces b)
second-read is publish-read (y, decide (plan-read, report-read y))
c is propose-read (owner (transition-read second-read), (command plan-read, Some 304))
z is finish-read (c, pieces c)
last-read is publish-read (z, decide (plan-read, report-read z))
(
  value-for first-read, pieces a, value-for second-read, pieces b, value-for last-read, pieces c
)
""", Some(303), [(0, VECTOR[1:257]), (256, VECTOR[257:])],
                            Some(257), [(0, VECTOR[:256]), (256, VECTOR[256:257])],
                            Some(47), [(0, VECTOR[257:])])

    def test_missing_piece(self):
        self.compare_vector("""
a is propose-read (description, (command plan-read, Some 304))
first-only is (pieces a) select-index (0 .. 1)
x is finish-read (a, first-only)
first-read is publish-read (x, decide (plan-read, report-read x))
b is propose-read (owner (transition-read first-read), (command plan-read, Some 304))
y is finish-read (b, pieces b)
last-read is publish-read (y, decide (plan-read, report-read y))
(
  first-only, value-for first-read, value-for last-read, pieces b
)
""", [(0, VECTOR[:256])], None, Some(304), [(0, VECTOR[:256]), (256, VECTOR[256:])])


if __name__ == "__main__":
    unittest.main()
