"""TK-VFS-SNAPSHOT-TRANSFER-001. One synthetic read with bounded pieces."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_immutable_file import FILE, MAX, data, replies
from test_snapshot_file import READ


TRANSFER = """
propose-read is vfs immutable-file file-prepare-snapshot
pieces is vfs immutable-file file-snapshot-transfer
finish-read is vfs immutable-file file-finish-snapshot
transition-read is vfs immutable-file file-completed-snapshot
report-read is vfs immutable-file file-snapshot-outcome
no-pieces : List (Int, List Int) is Empty
"""
SMALL = READ + TRANSFER + """
unit is snapshot ((maximum, 2), selection)
aliases is share (state unit, (11, 1))
live is state aliases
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

    def test_pieces(self):
        self.compare_read("""
a is propose-read (live, (call, Some 9))
x is finish-read (a, pieces a)
report is report-read x
b is propose-read (state (transition-read x), (alias, none))
y is finish-read (b, no-pieces)
(
  pieces a, report reference, report offset, report count, report amount, report pieces,
  reply (transition-read x), pieces b, reply (transition-read y)
)
""", display([(0, b"ab"), (2, b"cd"), (4, b"ef")]), "Some (11, 1)", "None", "8",
                          "Some 6", display([(0, 2), (2, 2), (4, 2)]),
                          data(0, b"abcdef", 6), "Empty", data(6, b"", 6))

    def test_prefix(self):
        self.compare_read("""
a is propose-read (live, (call, Some 3))
x is finish-read (a, pieces a)
positional is alias with (offset is Some 1)
b is propose-read (state (transition-read x), (positional, Some 4))
y is finish-read (b, pieces b)
c is propose-read (state (transition-read y), (alias, Some 3))
z is finish-read (c, pieces c)
(
  pieces a, reply (transition-read x), pieces b, reply (transition-read y),
  pieces c, reply (transition-read z)
)
""", display([(0, b"ab"), (2, b"c")]), data(0, b"abc", 3),
                          display([(0, b"bc"), (2, b"de")]), data(1, b"bcde", 3),
                          display([(0, b"de"), (2, b"f")]), data(3, b"def", 6))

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
            outcomes.append(f"reply (transition-read r{i})")
        # Use the state after the last mismatch. Only the exact receipt
        # can move either alias, including after several correct pieces.
        last = len(rejected) - 1
        self.compare_read("\n".join(lines) + f"""
failed is report-read r{last}
b is propose-read (state (transition-read r{last}), (alias, Some 6))
{receipt("all-rows", full)}
x is finish-read (b, all-rows)
(
  {", ".join(outcomes)}, failed amount, failed pieces, reply (transition-read x)
)
""", *(["UnconfirmedFileRead"] * len(rejected)), "None", "Empty", data(0, b"abcdef", 6))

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
(
  pieces a, reply (transition-read (finish-read (a, no-pieces))),
  pieces b, reply (transition-read (finish-read (b, no-pieces))),
  pieces c, reply (transition-read (finish-read (c, no-pieces))),
  reply (transition-read (finish-read (d, no-pieces))),
  reply (transition-read (finish-read (e, no-pieces))),
  reply (transition-read (finish-read (f, no-pieces))),
  reply (transition-read unexpected), pieces g
)
""", "Empty", "UnconfirmedFileRead", "Empty", "UnconfirmedFileRead", "Empty",
                          "TransferRefused", data(0, b"", 0), "InvalidFileInterval",
                          data(6, b"", 0), "UnconfirmedFileRead",
                          display([(0, b"ab"), (2, b"cd"), (4, b"ef")]))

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
(
  reply (transition-read (finish-read (a, no-pieces))),
  reply (transition-read (finish-read (b, no-pieces))),
  reply (transition-read (finish-read (c, no-pieces))),
  reply (completed (complete-read (d, no-receipt))),
  reply (completed (complete-read (e, transfer e)))
)
""", "NoFileReference", "NoFileReference", "NoFileReference",
                          "TransferRefused", data(0, b"ab", 2))


if __name__ == "__main__":
    unittest.main()
