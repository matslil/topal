"""TK-LINUX-PROCESS-COUNT-001. Arithmetic over invented account rows."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_exec_vectors import POLICY


COUNT = KERNEL / "kernel/policy/process-count.t"
MAX = 2**63 - 1
INFINITY = 2**64 - 1
EMPTY = "empty-counts : List (Int, Int, Int, Int, Int, Int) is Empty"
CHILD = (3, 10, 4, 2, 20, 6)
PARENT = (2, 20, 6, 1, 0, 2)
INITIAL = (1, 0, 2, 0, 0, 0)


def chain(bindings, label, rows):
    previous = "empty-counts"
    for index, row in enumerate(rows):
        name = f"{label}-row{index}"
        bindings.append(f"{name} is {previous} append {display(row)}")
        previous = name
    return previous


class ProcessCount(PublishedComparison):
    def compare_counts(self, cases, account=(1, 3, 10), maximum=MAX):
        bindings = [EMPTY, "excess is policy process-count process-excess"]
        calls, answers = [], []
        for i, (limit, rows, expected) in enumerate(cases):
            key = chain(bindings, f"sample{i}", rows)
            calls.append(f"excess ({display(account)}, ({maximum}, {limit}, {key}))")
            answers.append("None" if expected is None else display(Some(expected)))
        body = "\n".join(bindings) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [COUNT], "(" + ", ".join(answers) + ")",
                          check_file=True)

    def test_single(self):
        self.compare_counts([
            (3, [INITIAL], False),
            (2, [INITIAL], False),
            (1, [INITIAL], True),
            (0, [(1, 0, 0, 0, 0, 0)], False),
            (INFINITY, [(1, 0, MAX, 0, 0, 0)], False),
            (INFINITY, [(1, 0, -1, 0, 0, 0)], True),
            (MAX, [(1, 0, -MAX - 1, 0, 0, 0)], True),
        ], account=(1, 1, 0))

    def test_parents(self):
        self.compare_counts([
            (4, [CHILD, PARENT, INITIAL], False),
            (3, [CHILD, PARENT, INITIAL], True),
            (4, [CHILD, (2, 20, 7, 1, 0, 2), INITIAL], True),
            (INFINITY, [CHILD, PARENT, (1, 0, 3, 0, 0, 0)], True),
            (5, [CHILD, (2, 20, -1, 1, 0, 2), INITIAL], True),
        ])

    def test_incomplete(self):
        self.compare_counts([
            (3, [], None),
            (3, [CHILD, PARENT], None),
            (3, [CHILD, PARENT, INITIAL, INITIAL], None),
            (4, [CHILD, INITIAL, PARENT], None),
            (4, [CHILD, (2, 20, 6, 3, 10, 4), (3, 10, 4, 1, 0, 2), INITIAL], None),
            (4, [CHILD, PARENT, (1, 0, 2, 0, 1, 0)], None),
            (4, [CHILD, (2, 20, 6, 0, 0, 0)], None),
        ])

    def test_labels(self):
        self.compare_counts([
            (4, [(3, 11, 4, 2, 20, 6), PARENT, INITIAL], None),
            (4, [(4, 10, 4, 2, 20, 6), PARENT, INITIAL], None),
            (4, [CHILD, (2, 10, 6, 1, 0, 2), INITIAL], None),
            (4, [CHILD, PARENT, (1, 10, 2, 0, 0, 0)], None),
            (4, [(3, 10, 4, 2, -1, 6), (2, -1, 6, 1, 0, 2), INITIAL], None),
        ])

    def test_widths(self):
        maximum = 2**31 - 1
        self.compare_counts([
            (2**32 - 1, [CHILD, PARENT, INITIAL], False),
            (2**32, [CHILD, PARENT, INITIAL], None),
            (-1, [CHILD, PARENT, INITIAL], None),
            (4, [(3, 10, maximum + 1, 2, 20, 6), PARENT, INITIAL], None),
            (4, [(3, 10, -maximum - 2, 2, 20, 6), PARENT, INITIAL], None),
            (4, [(3, 10, 4, 2, 20, maximum + 1), PARENT, INITIAL], None),
            (4, [(3, 10, 4, 2, 20, -1), PARENT, INITIAL], None),
        ], maximum=maximum)


if __name__ == "__main__":
    unittest.main()
