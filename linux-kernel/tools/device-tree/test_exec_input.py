"""LK-X64-EXEC-003. Arithmetic and byte lists only, with invented inputs."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import display
from test_exec_vectors import POLICY


INPUT = KERNEL / "kernel/policy/exec-input.t"
LIMITS = """
budget is policy exec-input input-budget
charge is policy exec-input charge-string
normal is (8, 4096, 8388608, 8388608)
small is (8, 4096, 0, 8388608)
huge is (8, 4096, 18446744073709551615, 8388608)
absent : Optional Boolean is None
end is Some true
fault is Some false
"""
UNKNOWN = "UnreportedSpace"
FAULT = "InaccessibleString"
EXCESS = "ExcessStrings"


def space(left, maximum=131072):
    return "StringSpace " + display((left, maximum))


class ExecInput(PublishedComparison):
    def compare_cases(self, cases, setup=""):
        calls, replies = zip(*cases, strict=True)
        body = LIMITS + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, POLICY, [INPUT], "(" + ", ".join(replies) + ")", check_file=True)

    def test_limit(self):
        self.compare_cases([
            ("budget (small, (0, 0))", space(131064)),
            ("budget (small, (1, 0))", space(131064)),
            ("budget (normal, (2, 3))", space(2097112)),
            ("budget (huge, (0, 1))", space(6291440)),
            ("budget ((8, 4096, 524291, 8388608), (1, 0))", space(131064)),
            ("budget ((8, 4096, 524292, 8388608), (1, 0))", space(131065)),
            ("budget ((8, 4096, 25165823, 8388608), (1, 0))", space(6291447)),
            ("budget ((8, 4096, 25165824, 8388608), (1, 0))", space(6291448)),
        ])

    def test_counts(self):
        self.compare_cases([
            ("budget (small, (0, 16382))", space(8)),
            ("budget (small, (0, 16383))", EXCESS),
            ("budget (small, (16384, 0))", EXCESS),
            ("budget (huge, (786431, 0))", space(8)),
            ("budget (huge, (786432, 0))", EXCESS),
            ("budget (huge, (2147483648, 1))", EXCESS),
            ("budget (huge, (1, 2147483648))", EXCESS),
            ("budget (normal, (-1, 0))", UNKNOWN),
            ("budget (normal, (1, -1))", UNKNOWN),
        ])

    def test_dimensions(self):
        self.compare_cases([
            ("budget ((8, 4096, 0, 131064), (0, 0))", space(131064)),
            ("budget ((8, 4096, 0, 131063), (0, 0))", EXCESS),
            ("budget ((4, 16384, 0, 131072), (0, 0))", space(131068, 524288)),
            ("budget ((0, 4096, 0, 131072), (0, 0))", UNKNOWN),
            ("budget ((8, 0, 0, 131072), (0, 0))", UNKNOWN),
            ("budget ((8, 4096, -1, 131072), (0, 0))", UNKNOWN),
            ("budget ((8, 4096, 0, -1), (0, 0))", UNKNOWN),
            ("budget ((8, 4096, 18446744073709551616, 131072), (0, 0))", UNKNOWN),
            ("budget ((8, 4096, 0, 18446744073709551616), (0, 0))", UNKNOWN),
        ])

    def test_string_limit(self):
        self.compare_cases([
            ("charge (room, (131071, end))", space(1966072)),
            ("charge (room, (131071, fault))", FAULT),
            ("charge (room, (131071, absent))", UNKNOWN),
            ("charge (room, (131072, fault))", EXCESS),
            ("charge (room, (131072, absent))", EXCESS),
            ("charge (room, (131072, end))", EXCESS),
            ("charge (room, (-1, end))", UNKNOWN),
        ], "room is budget (normal, (1, 0))\n")

    def test_aggregate(self):
        self.compare_cases([
            ("charge (eight, (7, end))", space(0)),
            ("charge (eight, (8, end))", EXCESS),
            ("charge (eight, (8, fault))", FAULT),
            ("charge (eight, (8, absent))", UNKNOWN),
            ("charge (zero, (0, end))", EXCESS),
            ("charge (zero, (0, fault))", FAULT),
            ("charge (zero, (0, absent))", UNKNOWN),
        ], """
eight is budget (small, (0, 16382))
zero is charge (eight, (7, end))
""")


if __name__ == "__main__":
    unittest.main()
