"""LK-X64-READLINK-001. Fixed argument words, names and copy observations."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_device_tree_link import READ, SETUP
from test_firmware_namespace import BASE, BOOT, FIRMWARE, IDENTITIES, LIBRARIES, MOUNT, TREE


WORDS = KERNEL / "kernel/arch/x86_64/vfs/descriptor-arguments.t"
DECODE = "size is vfs descriptor-arguments decode-link-size\n"
BIND = DECODE + """
errors is vfs descriptor-arguments link-read-errors
begin is vfs namespace namespace-link-request
finish is vfs namespace namespace-link-complete
number is vfs namespace namespace-link-number
codes is errors ()
no-access : Optional (Int, List Int, Boolean) is None
no-copy : Optional List Int is None
untouched is (no-access, no-copy, false)
terminated is path append 0
"""


class LinkCall(PublishedComparison):
    def test_capacity(self):
        lows = (0, 1, 29, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF)
        words = [low + high for high in (0, 0xFFFFFFFF00000000) for low in lows]
        calls = [f"size {word}" for word in words] + ["size (-1)", "size 18446744073709551616"]
        expected = [Some(int.from_bytes(word.to_bytes(8, "little")[:4], "little", signed=True))
                    for word in words]
        expected.extend([None, None])
        self.compare_text(DECODE + "(" + ", ".join(calls) + ")\n", VFS_LIBRARY, [WORDS],
                          display(tuple(expected)), check_file=True)

    def compare_call(self, bindings, cases):
        source = self.snapshot_source() + MOUNT + SETUP + READ + BIND + bindings
        calls = [f"number (finish ({request}, {reply}), codes)" for request, reply, _ in cases]
        expected = tuple(None if n is None else Some(n) for _, _, n in cases)
        modules = [FIRMWARE, BOOT, WORDS, IDENTITIES, TREE]
        self.compare_text(source + "(\n  " + ",\n  ".join(calls) + "\n)\n",
                          LIBRARIES, modules, display(expected), check_file=True)

    def test_admission(self):
        self.compare_call("""
empty : List Int is Empty
unterminated is (mounted, absent, path)
""", [
            ("begin (unterminated, (4096, size 4294967296, budget))", "untouched", -22),
            ("begin (unterminated, (4096, size 2147483648, budget))", "untouched", -22),
            ("begin (unterminated, (4096, size 4, budget))", "untouched", -14),
            ("begin (unterminated, (17, size 4, budget))", "untouched", -36),
            ("begin (unterminated, (4096, size (-1), budget))", "untouched", None),
            ("begin ((mounted, absent, empty append 0), (4096, size 4, budget))", "untouched", None),
            ("begin ((mounted, absent, empty append 256), (4096, size 4, budget))", "untouched", None),
        ])

    def test_lookups(self):
        self.compare_call(f"""
missing : List Int is {display(b"/missing")}
other : List Int is {display(b"/proc/other")}
relative is key append 0
ordinary is (4096, size 4, budget)
""", [
            ("begin ((mounted, absent, missing append 0), ordinary)", "untouched", -2),
            ("begin ((mounted, absent, relative), ordinary)", "untouched", -9),
            ("begin ((mounted, Some 5, relative), ordinary)", "untouched", -20),
            ("begin ((mounted, absent, base-path append 0), ordinary)", "untouched", -22),
            ("begin ((mounted, absent, other append 0), ordinary)", "untouched", None),
            ("begin ((mounted, absent, (path append 47) append 0), (4096, size 4, 0))", "untouched", -40),
        ])

    def test_delivery(self):
        self.compare_call(f"""
prefix-bytes : List Int is {display(BASE[:4])}
altered : List Int is {display(b"/sYs")}
copy is Some prefix-bytes
ok is begin ((mounted, Some 5, terminated), (4096, size 4294967300, budget))
relative is begin ((mounted, Some 7, key append 0), (4096, size 2147483647, budget))
""", [
            ("ok", "(allow, copy, false)", 4),
            ("relative", "(allow, Some base-path, false)", 29),
            ("ok", "(allow, no-copy, true)", -14),
            ("ok", "(allow, no-copy, false)", None),
            ("ok", "(allow, Some altered, false)", None),
            ("ok", "(allow, copy, true)", None),
            ("ok", "(no-access, no-copy, true)", None),
            ("ok", "(Some (7, key, false), copy, false)", None),
        ])

    def test_conflicting_reports(self):
        self.compare_call("""
invalid is begin ((mounted, absent, terminated), (4096, size 0, budget))
""", [
            ("invalid", "untouched", -22),
            ("invalid", "(allow, no-copy, false)", None),
            ("invalid", "(no-access, Some slash, false)", None),
            ("invalid", "(no-access, no-copy, true)", None),
        ])


if __name__ == "__main__":
    unittest.main()
