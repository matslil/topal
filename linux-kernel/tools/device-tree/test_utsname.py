"""LK-X64-UNAME-001, TK-X64-UTSNAME-001. Only fixed values and byte lists."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


MODULE = KERNEL / "kernel/arch/x86_64/linux/utsname.t"
LABELS = ("sysname", "nodename", "release", "version", "machine", "domainname")
GUEST = (b"Linux", b"topal", b"7.2.9-topal", b"#1 Topal", b"x86_64", b"(none)")
LAYOUT = struct.Struct("=65s65s65s65s65s65s")
RECORD = LAYOUT.pack(*GUEST)


class UtsName(PublishedComparison):
    def view(self, lines, label, values):
        fields = []
        for name, value in zip(LABELS, values, strict=True):
            if isinstance(value, bytes):
                part = self.bind_bytes(f"{label}x{name}", value, lines)
            else:
                part = f"{label}x{name}"
                lines.append(f"{part} : List Int is {display(value)}")
            fields.append(f"{name} is {part}")
        lines.append(f"{label} is (" + ", ".join(fields) + ")")

    def check_fields(self, lines, expressions, expected):
        self.assertEqual(len(expressions), len(expected))
        lines.append("(" + ", ".join(expressions) + ")")
        self.compare_application("\n".join(lines) + "\n", LINUX_LIBRARY, [MODULE], tuple(expected))

    def test_six_fields(self):
        lines = ["encode is linux utsname encode-utsname"]
        self.view(lines, "guest", GUEST)
        # Different lengths and non-ASCII octets are encoder inputs only.
        edge = (b"", bytes(range(1, 65)), b"\xff", b"v", b"m", b"d" * 64)
        self.view(lines, "edge", edge)
        self.check_fields(lines, ["encode guest", "encode edge", "encode guest"],
                          [Some(RECORD), Some(LAYOUT.pack(*edge)), Some(RECORD)])

    def test_compiled_operation(self):
        # The directory interpreter cannot resolve a declared support library.
        # Check both hosted compiler profiles against independent values.
        policy = KERNEL / "kernel/arch/x86_64/policy/static-linux-dispatch-v6.t"
        support = KERNEL / "kernel/support/syscall.t"
        lines = []
        self.view(lines, "guest", GUEST)
        lines.append("""
choose is policy static-linux-dispatch-v6 select-operation
encode is linux utsname encode-utsname

record-for is fn (number : Nat, data : Optional List Int) -> Optional List Int
  absent : Optional List Int is None
  choose number
    KernelIdentity then data
    otherwise absent

data is encode guest
same is support syscall matches-selector?
(
  same (39, 63), same (63, 63), record-for (63, data), record-for (39, data),
  record-for (110, data), record-for (186, data), record-for (62, data), record-for (63, data)
)
""")
        libraries = (LINUX_LIBRARY + "use library policy (version is v0.1)\n"
                     "use library support (version is v0.1)\n")
        expected = (False, True, Some(RECORD), None, None, None, None, Some(RECORD))
        dependencies = self.stage_modules([MODULE, policy, support])
        self.compare_profiles("\n".join(lines), libraries, dependencies,
                              (display(expected) + "\n").encode())

    def test_malformed_field(self):
        lines = ["encode is linux utsname encode-utsname"]
        invalid = (b"x" * 65, b"\0", b"a\0b", [-1], [256], bytes(range(1, 66)))
        expressions = []
        for i, value in enumerate(invalid):
            fields = list(GUEST)
            fields[i] = value
            self.view(lines, f"bad{i}", fields)
            expressions.append(f"encode bad{i}")
        self.check_fields(lines, expressions, [None] * 6)

    def prepared(self):
        lines = [
            "observe is linux utsname observe-utsname",
            "unknown : Optional Int is None",
            "pending : Optional List Int is None",
        ]
        self.view(lines, "guest", GUEST)
        return lines

    def test_capacity(self):
        lines = self.prepared()
        expressions, expected = [], []
        for i, size in enumerate((None, -1, 0, 389, 390, 391, (1 << 64) - 1, 1 << 64)):
            capacity = "unknown" if size is None else f"Some ({size})"
            lines.append(f"r{i} is observe (guest, ({capacity}, pending))")
            expressions += [f"r{i} candidate", f"r{i} number"]
            if size is None or size < 0 or size >= (1 << 64):
                expected += [None, None]
            elif size < 390:
                expected += [None, Some(-14)]
            else:
                expected += [Some(RECORD), None]
        self.check_fields(lines, expressions, expected)

    def test_receipt(self):
        lines = self.prepared()
        sample = self.bind_bytes("exact", RECORD, lines)
        lines += [
            f"actual is {sample}",
            "short is actual select-index (0 .. 389)",
            "long is actual append 0",
            "prefix is actual select-index (0 .. 64)",
            "suffix is actual select-index (65 .. 390)",
            "altered is (prefix append 1) concat suffix",
            "last is short append 1",
        ]
        # Check that both mismatches preserve length and the visible names.
        # An incorrect slice could otherwise reject an entirely different input.
        expressions = ["altered", "last"]
        expected = [RECORD[:64] + b"\x01" + RECORD[65:], RECORD[:-1] + b"\x01"]
        for i, (capacity, receipt, number) in enumerate((
            ("Some 390", "short", None), ("Some 391", "long", None),
            ("Some 390", "altered", None), ("Some 390", "last", None),
            ("unknown", "actual", None), ("Some 389", "actual", None),
            ("Some 390", "actual", Some(0)), ("Some 391", "actual", Some(0)),
        )):
            lines.append(f"r{i} is observe (guest, ({capacity}, Some {receipt}))")
            expressions += [f"r{i} candidate", f"r{i} number"]
            expected += [None, number]
        self.check_fields(lines, expressions, expected)

    def test_invalid_view_has_no_result(self):
        lines = self.prepared()
        self.view(lines, "invalid", (*GUEST[:-1], b"a\0b"))
        lines += [
            "ready is observe (guest, (Some 390, pending))",
            "short is observe (invalid, (Some 389, pending))",
            "wrong is observe (invalid, (Some 390, ready candidate))",
            "retry is observe (guest, (Some 390, ready candidate))",
        ]
        self.check_fields(lines, [
            "short candidate", "short number", "wrong candidate", "wrong number",
            "retry candidate", "retry number",
        ], [None, None, None, None, None, Some(0)])


if __name__ == "__main__":
    unittest.main()
