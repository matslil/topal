"""TK-VFS-DIRECTORY-001. Plan complete records on synthetic snapshots."""

from itertools import accumulate
import unittest

from test_compiled_policy import HostedComparison, KERNEL
from test_device_tree import board_fields, display
from test_dirent64 import record


SOURCE = KERNEL / "kernel/vfs/directory.t"


def expected(widths, start, request, space, complete):
    # Enumerate feasible prefixes independently of the Topal fold.
    prefix = list(accumulate(widths[start:], initial=0))
    count = max(i for i, size in enumerate(prefix) if size <= min(request, space))
    if count:
        end = start + count
        span = "RecordSpan " + display((start, end, prefix[count]))
        if complete:
            return f"Advanced ({span}, {end})"
        return f"Retained ({span}, {start})"
    if start == len(widths):
        return f"Retained (DirectoryEnd, {start})"
    reason = "ShortRequest" if request < widths[start] else "ShortStaging"
    return f"Retained ({reason}, {start})"


class DirectoryCursor(HostedComparison):
    def compare_cases(self, widths, cases):
        for first in range(0, len(cases), 16):
            batch = cases[first:first + 16]
            calls = [
                f"directory-step (widths, {start}, {request}, {space}, {display(done)})"
                for start, request, space, done in batch
            ]
            answers = [expected(widths, *case) for case in batch]
            rows = f"widths : List Int is {display(widths)}\n"
            with self.subTest(widths=widths, first=first):
                self.compare(SOURCE, rows + "(" + ",\n ".join(calls) + ")",
                             "(" + ", ".join(answers) + ")")

    def test_board_boundaries(self):
        # Synthetic widths count the name and a terminator. The adapter,
        # not this test, supplies native record widths and dot entries.
        self.board_boundaries(lambda name: len(name) + 1)

    def test_aligned_boundaries(self):
        # TK-VFS-DIRECTORY-WINDOW-001. Derive sizes independently from the
        # x86-64 record layout, including its header, terminator and padding.
        self.board_boundaries(lambda name: len(record(1, 1, 4, name)))

    def board_boundaries(self, width):
        fields = board_fields()
        tested = 0
        for owner, _, _ in fields["nodes"]:
            names = [b".", b".."]
            names.extend(key for node, key, _ in fields["properties"] if node == owner)
            names.extend(key for _, parent, key in fields["nodes"] if parent == owner)
            widths = [width(name) for name in names]
            full = sum(widths)
            cases = []
            for limit in accumulate(widths):
                for size in (limit - 1, limit, limit + 1):
                    cases.extend([(0, size, full, True), (0, full, size, True)])
            for cursor in range(len(widths) + 1):
                cases.extend([(cursor, full, full, True), (cursor, full, full, False)])
            self.compare_cases(widths, cases)
            tested += len(cases)
        self.assertEqual(tested, 208)

    def test_exact_widths(self):
        large = 2**64
        self.compare_cases([large, 1, 2], [
            (0, large - 1, large, True), (0, large, large, True),
            (0, large + 1, large + 3, True), (0, large + 3, large + 3, True),
            (1, 3, 3, True), (1, 3, 3, False),
        ])

    def test_invalid_input_and_eof(self):
        self.compare(SOURCE, """
empty : List Int is Empty
widths is empty append 24
zero is widths append 0
negative is widths append -1
(
  directory-step (empty, 0, 0, 0, true),
  directory-step (widths, -1, 24, 24, true),
  directory-step (widths, 2, 24, 24, true),
  directory-step (widths, 1, -1, 24, true),
  directory-step (widths, 0, 24, -1, true),
  directory-step (zero, 0, 24, 24, true),
  directory-step (negative, 1, 24, 24, true),
  directory-step (zero, 2, 0, 0, true)
)
""", "(Retained (DirectoryEnd, 0), " + ", ".join(
            f"Retained (InvalidDirectoryInput, {index})" for index in (-1, 2, 1, 0, 0, 1, 2)
        ) + ")")

    def test_resume_after_rejection(self):
        # Feed the returned cursor to the next attempt. An independent
        # traversal still starts at the beginning of the same snapshot.
        self.compare(SOURCE, """
position is fn ((plan : DirectoryPlan, index : Int)) -> Int
  index

cursor is fn (attempt : DirectoryAttempt) -> Int
  attempt
    Advanced result then position result
    Retained result then position result

widths : List Int is Entry (24, Entry (40, Entry (24, Empty)))
first is directory-step (widths, 0, 48, 96, true)
failed is directory-step (widths, cursor first, 40, 96, false)
again is directory-step (widths, cursor failed, 40, 96, true)
last is directory-step (widths, cursor again, 96, 96, true)
eof is directory-step (widths, cursor last, 96, 96, true)
fresh is directory-step (widths, 0, 96, 96, true)
(first, failed, again, last, eof, fresh)
""", "(Advanced (RecordSpan (0, 1, 24), 1), Retained (RecordSpan (1, 2, 40), 1), "
             "Advanced (RecordSpan (1, 2, 40), 2), Advanced (RecordSpan (2, 3, 24), 3), "
             "Retained (DirectoryEnd, 3), Advanced (RecordSpan (0, 3, 88), 3))")

    def test_complete_records(self):
        self.compare(SOURCE, """
widths : List Int is Entry (24, Entry (40, Entry (24, Empty)))
(
  directory-step (widths, 0, 48, 96, true),
  directory-step (widths, 0, 64, 96, true),
  directory-step (widths, 0, 96, 63, true),
  directory-step (widths, 1, 39, 39, true),
  directory-step (widths, 1, 40, 39, true),
  directory-step (widths, 1, 40, 40, false),
  directory-step (widths, 2, 24, 24, true),
  directory-step (widths, 3, 0, 0, true)
)
""", "(Advanced (RecordSpan (0, 1, 24), 1), Advanced (RecordSpan (0, 2, 64), 2), "
             "Advanced (RecordSpan (0, 1, 24), 1), Retained (ShortRequest, 1), Retained (ShortStaging, 1), "
             "Retained (RecordSpan (1, 2, 40), 1), Advanced (RecordSpan (2, 3, 24), 3), "
             "Retained (DirectoryEnd, 3))")


if __name__ == "__main__":
    unittest.main()
