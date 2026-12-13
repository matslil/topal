"""TK-LINUX-CHILD-WAIT-001. Synthetic relationships and receipts only."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL


ROOT = KERNEL / "kernel"
PLAN = ROOT / "policy/child-wait.t"
POLICY = "use library policy (version is v0.1)\n"
STATES = """
plan is policy child-wait plan-child-wait
absent : Optional Int is None
vacant : Optional (Int, Int, Optional Int) is None
running is Some (42, 7, absent)
exited is Some (42, 7, Some 37)
parent is (active is Some 1, child is running)
child is (active is Some 42, child is running)
done is (active is Some 1, child is exited)
alone is (active is Some 1, child is vacant)
"""


class ChildWait(PublishedComparison):
    def plans(self, calls, expected):
        self.assertEqual(len(calls), len(expected))
        body = STATES + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [PLAN],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_owner_and_selection(self):
        self.plans([
            "plan (alone, (absent, true))", "plan (child, (Some 42, false))",
            "plan (child, (absent, true))", "plan (parent, (Some 1, false))",
            "plan (parent, (Some 42, true))", "plan (parent, (absent, false))",
            "plan (done, (Some 43, false))", "plan (done, (Some 42, false))",
            "plan (done, (absent, true))",
        ], ["NoMatchingChild"] * 4 + [
            "ChildRunning", "ParkForChild (42, 7)", "NoMatchingChild",
            "CollectChild (42, 7, 37)", "CollectChild (42, 7, 37)",
        ])

    def test_relationship_limits(self):
        cases = [
            ("absent", "vacant"), ("absent", "running"), ("Some 42", "vacant"),
            ("Some 42", "exited"), ("Some 43", "running"),
            ("Some 1", "Some (1, 7, absent)"), ("Some 1", "Some (2147483648, 7, absent)"),
            ("Some 1", "Some (42, 0, absent)"), ("Some 1", "Some (42, (-1), Some 37)"),
            ("Some 1", "Some (42, 7, Some (-1))"), ("Some 1", "Some (42, 7, Some 256)"),
            ("Some 1", "Some (2, 1, Some 0)"), ("Some 1", "Some (2147483647, 8, Some 255)"),
        ]
        self.plans([
            f"plan ((active is {active}, child is {relationship}), (absent, false))"
            for active, relationship in cases
        ], ["InvalidWaitState"] * 11 + [
            "CollectChild (2, 1, 0)", "CollectChild (2147483647, 8, 255)",
        ])


if __name__ == "__main__":
    unittest.main()
