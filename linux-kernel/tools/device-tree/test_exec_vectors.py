"""TK-LINUX-EXEC-VECTORS-001. Fixed observations of slots and byte lists."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import display


ROOT = KERNEL / "kernel"
COPY = ROOT / "policy/exec-vectors.t"
AUXILIARY = ROOT / "arch/x86_64/policy/exec-auxiliary.t"
LAYOUT = ROOT / "arch/x86_64/linux/exec-layout.t"
SELECTOR = ROOT / "arch/x86_64/policy/static-linux-dispatch-v6.t"
PREDICATE = ROOT / "support/syscall.t"
POLICY = "use library policy (version is v0.1)\n"
SUPPORT = "use library support (version is v0.1)\n"
# TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001 selects paths in the caller.
ROUTE = """
route is linux exec-layout plan-vectors
aux-size is policy exec-auxiliary auxiliary-size
choose is policy static-linux-dispatch-v6 select-operation
matches is support syscall matches-selector?
"""
VALUES = """
copy is policy exec-vectors copy-vectors
null : Optional (List (List Int, Optional Boolean), Optional Boolean) is None
missing : Optional Boolean is None
end is Some true
fault is Some false
empty : List Int is Empty
rows : List (List Int, Optional Boolean) is Empty
blank is (empty, end)
one is rows append blank
zero is Some (rows, end)
single is Some (one, end)
"""
LIMITS = """
repeat-byte is fn (count : Int, value : Int) -> List Int
  start : List Int is Empty
  indexes is collect (0 iterate ({ i } i + 1) take-while ({ i } i < count))
  indexes fold start { result, i } result append value

arg is repeat-byte (255, 65)
variable is repeat-byte (1023, 255)
full-args is rows append (arg, end)
full-env is rows append (variable, end)
"""


def slots():
    # Keep the caller shallow even for sixteen structured observations.
    result = ["slot1 is rows append blank"]
    for i in range(2, 17):
        result.append(f"slot{i} is slot{i - 1} append blank")
    return "\n".join(result) + "\n"


def packed(entries):
    payload = bytearray()
    spans = []
    for entry in entries:
        spans.append((len(payload), len(entry) + 1))
        payload.extend(entry)
        payload.append(0)
    return spans, bytes(payload)


def owned(arguments, environment):
    return "OwnedVectors " + display((packed(arguments), packed(environment)))


def layout(arguments, environment):
    # Derive the entire expected layout from the TK-DEC-245 reservations
    # independently of the portable copy's spans.
    words = [len(arguments)]
    payloads = []
    for entries, base in [(arguments, 0x7FFA20), (environment, 0x7FFB20)]:
        buf = bytearray()
        for value in entries:
            words.append(base - 0x7FF800 + len(buf))
            buf.extend(value + b"\0")
        words.append(0)
        payloads.append(bytes(buf))
    start = (3 + len(arguments) + len(environment)) * 8
    return "VectorLayout " + display((words, *payloads, (start, start + 304)))


class ExecVectors(PublishedComparison):
    def compare_copy(self, bindings, cases):
        self.assertGreaterEqual(len(cases), 2)
        body = VALUES + bindings + "(\n  " + ",\n  ".join(call for call, _ in cases) + "\n)\n"
        expected = "(" + ", ".join(reply for _, reply in cases) + ")"
        self.compare_text(body, POLICY, [COPY], expected, check_file=True)

    def test_null_and_empty(self):
        self.compare_copy("", [
            ("copy (null, null)", "InaccessibleInput"),
            ("copy (zero, null)", "EmptyArguments"),
            ("copy (single, null)", owned([b""], [])),
            ("copy (single, zero)", owned([b""], [])),
            ("copy (single, single)", owned([b""], [b""])),
        ])

    def test_order_and_octets(self):
        self.compare_copy("""
name is ((empty append 255) append 128, end)
key is (((empty append 75) append 61) append 1, end)
other is (((empty append 75) append 61) append 2, end)
args is Some ((rows append name) append blank, end)
entries is (((rows append key) append blank) append other) append key
""", [
            ("copy (args, Some (entries, end))",
             owned([bytes([255, 128]), b""], [b"K=\x01", b"", b"K=\x02", b"K=\x01"])),
            ("copy (single, Some (rows append name, end))", owned([b""], [bytes([255, 128])])),
        ])

    def test_incomplete_and_failed_prefixes(self):
        self.compare_copy("""
partial is empty append 97
bad is Some (one append (partial, fault), end)
incomplete is Some (one append (partial, missing), end)
retry is Some (one append (partial, end), end)
""", [
            ("copy (Some (rows, fault), null)", "InaccessibleInput"),
            ("copy (Some (one, missing), null)", "UnobservedInput"),
            ("copy (bad, incomplete)", "InaccessibleInput"),
            ("copy (incomplete, bad)", "UnobservedInput"),
            ("copy (zero, bad)", "EmptyArguments"),
            ("copy (single, Some (one, fault))", "InaccessibleInput"),
            ("copy (single, Some (rows, missing))", "UnobservedInput"),
            ("copy (single, bad)", "InaccessibleInput"),
            ("copy (single, incomplete)", "UnobservedInput"),
            ("copy (single, retry)", owned([b""], [b"", b"a"])),
        ])

    def test_slot_limits(self):
        self.compare_copy(slots() + """
extra is (empty, missing)
unreadable is (empty, fault)
""", [
            ("copy (Some (slot8, end), Some (slot16, end))", owned([b""] * 8, [b""] * 16)),
            ("copy (Some (slot8, fault), null)", "InaccessibleInput"),
            ("copy (Some (slot8 append extra, missing), null)", "ExcessInput"),
            ("copy (Some (slot8 append unreadable, end), null)", "ExcessInput"),
            ("copy (single, Some (slot16, fault))", "InaccessibleInput"),
            ("copy (single, Some (slot16, missing))", "UnobservedInput"),
            ("copy (single, Some (slot16 append extra, missing))", "ExcessInput"),
            ("copy (single, Some (slot16 append unreadable, end))", "ExcessInput"),
            ("copy (single, Some ((slot15 append unreadable) append extra, end))", "InaccessibleInput"),
        ])

    def test_total_limits(self):
        self.compare_copy(LIMITS + """
args is Some (full-args, end)
env is Some (full-env, end)
late is (empty, fault)
""", [
            ("copy (args, env)", owned([b"A" * 255], [bytes([255]) * 1023])),
            ("copy (Some (full-args append blank, end), env)", "ExcessInput"),
            ("copy (Some (full-args, fault), env)", "InaccessibleInput"),
            ("copy (args, Some (full-env append late, end))", "ExcessInput"),
            ("copy (args, Some (full-env, fault))", "InaccessibleInput"),
        ])

    def test_terminator_order(self):
        self.compare_copy(LIMITS + """
late-arg is arg append 65
late-env is variable append 255
""", [
            ("copy (Some (rows append (arg, fault), end), null)", "InaccessibleInput"),
            ("copy (Some (rows append (late-arg, fault), end), null)", "ExcessInput"),
            ("copy (Some (rows append (late-arg, end), end), null)", "ExcessInput"),
            ("copy (single, Some (rows append (variable, missing), end))", "UnobservedInput"),
            ("copy (single, Some (rows append (late-env, missing), end))", "ExcessInput"),
            ("copy (single, Some (rows append (late-env, end), end))", "ExcessInput"),
        ])

    def test_count_and_byte_maxima_together(self):
        fixed = LIMITS + """
head-arg is (repeat-byte (248, 1), end)
tail-env is (repeat-byte (1008, 254), end)
"""
        self.compare_copy(fixed + slots() + """
args is Some (slot7 append head-arg, end)
env is Some (slot15 append tail-env, end)
""", [
            ("copy (args, env)", owned([b""] * 7 + [bytes([1]) * 248],
                                       [b""] * 15 + [bytes([254]) * 1008])),
            ("copy (Some (slot7 append (repeat-byte (249, 1), end), end), env)", "ExcessInput"),
            ("copy (args, Some (slot15 append (repeat-byte (1009, 254), end), end))", "ExcessInput"),
        ])

    def test_malformed_observations(self):
        self.compare_copy("""
with-zero is ((empty append 65) append 0, end)
negative is (empty append (-1), end)
wide is (empty append 256, fault)
""", [
            ("copy (Some (rows append with-zero, end), null)", "UnobservedInput"),
            ("copy (single, Some (one append negative, end))", "UnobservedInput"),
            ("copy (single, Some (one append wide, end))", "UnobservedInput"),
            ("copy (single, single)", owned([b""], [b""])),
        ])

    def compare_layout(self, bindings, cases):
        controls = [
            ("aux-size ()", "304"),
            ("matches (59, 59)", "true"), ("choose 59", "Execute"),
            ("copy (zero, null)", "EmptyArguments"),
        ]
        calls, replies = zip(*(controls + cases), strict=True)
        body = VALUES + ROUTE + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LINUX_LIBRARY + POLICY + SUPPORT,
                          [LAYOUT, AUXILIARY, COPY, SELECTOR, PREDICATE],
                          "(" + ", ".join(replies) + ")", check_file=True)

    def test_native_selection_and_errors(self):
        self.compare_layout(slots(), [
            ("route (59, (null, null))", "ExecError -14"),
            ("route (59, (zero, null))", "ExecError -22"),
            ("route (59, (Some (slot9, missing), null))", "ExecError -7"),
            ("route (59, (single, Some (slot16 append blank, fault)))", "ExecError -7"),
            ("route (59, (single, Some (one, missing)))", "MissingCopyEvidence"),
            ("route (59, (single, Some (one, fault)))", "ExecError -14"),
            ("route (60, (null, null))", "OtherOperation"),
            (f"route ({(1 << 30) + 59}, (zero, null))", "OtherOperation"),
            ("route ((-1), (zero, null))", "MissingCopyEvidence"),
            (f"route ({(1 << 64) + 59}, (zero, null))", "MissingCopyEvidence"),
            (f"route ({(1 << 32) + 59}, (single, null))", layout([b""], [])),
        ])

    def test_replacement_vectors(self):
        self.compare_layout("""
arg is (empty append 120, end)
arglist is Some (one append arg, end)
opaque is ((empty append 255) append 1, end)
env is Some (((rows append opaque) append blank) append opaque, end)
""", [
            ("route (59, (arglist, env))", layout([b"", b"x"], [b"\xff\x01", b"", b"\xff\x01"])),
            ("route (59, (arglist, Some (one, fault)))", "ExecError -14"),
            ("route (59, (single, zero))", layout([b""], [])),
            ("route (59, (arglist, single))", layout([b"", b"x"], [b""])),
        ])

    def test_maximum_layout(self):
        self.compare_layout(LIMITS + slots() + """
args is Some (slot7 append (repeat-byte (248, 1), end), end)
env is Some (slot15 append (repeat-byte (1008, 254), end), end)
""", [
            ("route (59, (args, env))", layout([b""] * 7 + [b"\x01" * 248],
                                              [b""] * 15 + [b"\xfe" * 1008])),
            ("route (59, (args, Some (slot16, fault)))", "ExecError -14"),
        ])


if __name__ == "__main__":
    unittest.main()
