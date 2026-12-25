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


VECTORS = """
collect-input is policy exec-input copy-input
null : Optional (List (List Int, Optional Boolean), Optional Boolean) is None
empty : List Int is Empty
rows : List (List Int, Optional Boolean) is Empty
name is (empty append 120) append 0
request is (normal, name)
blank is (empty, end)
none is Some (rows, end)
single is Some (rows append blank, end)
"""
INCOMPLETE = "NoInputDecision"
UNREADABLE = "InputReadFailed"
TOO_BIG = "InputTooLarge"


def owned(arguments, environment, filename=b"x"):
    def packed(entries):
        return b"".join(item + bytes(1) for item in entries)

    return "OwnedInput " + display((packed(arguments), packed(environment), filename + bytes(1)))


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

    def test_normalize(self):
        expected = owned([b""], [])
        self.compare_cases([
            ("collect-input (request, (null, null))", expected),
            ("collect-input (request, (none, none))", expected),
            ("collect-input (request, (single, null))", expected),
            ("collect-input (request, (null, single))", owned([b""], [b""])),
            ("collect-input (request, (single, single))", owned([b""], [b""])),
        ], VECTORS)

    def test_octets(self):
        high = bytes([255, 128])
        item = b"K=A"
        self.compare_cases([
            ("collect-input (request, (args, env))", owned([high, b""], [item, high, b"", item])),
            ("collect-input (request, (env, args))", owned([item, high, b"", item], [high, b""])),
        ], VECTORS + f"""
octets : List Int is {display(high)}
variable : List Int is {display(item)}
args is Some ((rows append (octets, end)) append blank, end)
values is (rows append (variable, end)) append (octets, end)
env is Some ((values append blank) append (variable, end), end)
""")

    def test_slots_first(self):
        self.compare_cases([
            ("collect-input (request, (broken, missing))", UNREADABLE),
            ("collect-input (request, (missing, broken))", INCOMPLETE),
            ("collect-input (request, (bad, missing))", INCOMPLETE),
            ("collect-input (request, (unknown, broken))", UNREADABLE),
            ("collect-input (request, (null, bad))", UNREADABLE),
            ("collect-input (request, (bad, null))", UNREADABLE),
            ("collect-input (request, (single, null))", owned([b""], [])),
        ], VECTORS + """
broken is Some (rows append blank, fault)
missing is Some (rows, absent)
bad is Some (rows append (empty, fault), end)
unknown is Some (rows append (empty, absent), end)
""")

    def test_reverse_priority(self):
        self.compare_cases([
            ("collect-input (request, (bad, unknown))", INCOMPLETE),
            ("collect-input (request, (unknown, bad))", UNREADABLE),
            ("collect-input (request, (last-bad, null))", UNREADABLE),
            ("collect-input (request, (last-unknown, null))", INCOMPLETE),
            ("collect-input (request, (null, last-bad))", UNREADABLE),
            ("collect-input (request, (null, last-unknown))", INCOMPLETE),
            ("collect-input (request, (null, single))", owned([b""], [b""])),
        ], VECTORS + """
a is (empty, fault)
b is (empty, absent)
bad is Some (rows append a, end)
unknown is Some (rows append b, end)
last-bad is Some ((rows append b) append a, end)
last-unknown is Some ((rows append a) append b, end)
""")

    def test_reports(self):
        self.compare_cases([
            ("collect-input (request, (negative, null))", INCOMPLETE),
            ("collect-input (request, (null, high))", INCOMPLETE),
            ("collect-input (request, (zero, null))", INCOMPLETE),
            ("collect-input ((normal, empty), (null, null))", INCOMPLETE),
            ("collect-input ((normal, empty append 0), (null, null))", INCOMPLETE),
            ("collect-input ((normal, empty append 120), (null, null))", INCOMPLETE),
            ("collect-input ((normal, name append 0), (null, null))", INCOMPLETE),
            ("collect-input ((normal, invalid), (null, null))", INCOMPLETE),
            ("collect-input (request, (null, null))", owned([b""], [])),
        ], VECTORS + """
negative is Some (rows append (empty append (-1), end), end)
high is Some (rows append (empty append 256, fault), end)
zero is Some (rows append (empty append 0, end), end)
invalid is (empty append 256) append 0
""")

    def test_staging(self):
        self.compare_cases([
            ("collect-input (exact, (null, null))", owned([b""], [])),
            ("collect-input (short, (null, null))", TOO_BIG),
            ("collect-input (short, (unreadable, null))", TOO_BIG),
            ("collect-input (short, (null, faulty-slot))", UNREADABLE),
            ("collect-input (short, (single, single))", owned([b""], [b""])),
        ], VECTORS + """
exact is ((8, 4096, 0, 131064), name)
short is ((8, 4096, 0, 131063), name)
unreadable is Some (rows append (empty, fault), end)
faulty-slot is Some (rows, fault)
""")

    def test_longer_vectors(self):
        # Both dimensions exceed the retained static count profile.
        rows = ["n1 is rows append blank"]
        for n in range(2, 18):
            rows.append(f"n{n} is n{n - 1} append blank")
        self.compare_cases([
            ("collect-input (request, (Some (n9, end), Some (n17, end)))",
             owned([b""] * 9, [b""] * 17)),
            ("collect-input (request, (Some (n9, fault), Some (n17, end)))", UNREADABLE),
        ], VECTORS + "\n".join(rows) + "\n")

    def test_string_order(self):
        # A one-byte model page keeps the ceiling cases small. The scalar
        # tests above use the full x86-64 limit and its exact neighbors.
        self.compare_cases([
            ("collect-input (tiny, (ok, null))", owned([b"a" * 31], [])),
            ("collect-input (tiny, (too-long, null))", TOO_BIG),
            ("collect-input (tiny, (bad, too-long))", TOO_BIG),
            ("collect-input (tiny, (too-long, bad))", UNREADABLE),
            ("collect-input (tiny, (ok, fault-last))", UNREADABLE),
            ("collect-input (tiny, (large-last, ok))", TOO_BIG),
            ("collect-input (tiny, (hidden, null))", TOO_BIG),
        ], VECTORS + f"""
tiny is ((8, 1, 0, 131072), name)
short : List Int is {display(b'a' * 8)}
half is short concat short
full is half concat half
prefix is full select-index (0 .. 31)
okay is (prefix, end)
long is (full, absent)
failed is (prefix, fault)
ok is Some (rows append okay, end)
too-long is Some (rows append long, end)
bad is Some (rows append failed, end)
fault-last is Some ((rows append long) append failed, end)
large-last is Some ((rows append failed) append long, end)
hidden is Some (rows append (full append 0, end), end)
""")


if __name__ == "__main__":
    unittest.main()
