"""TK-X64-EXEC-LOOKUP-001. All paths, files and caller identities are invented."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_device_tree import Some, display
from test_path_search import BASE, TREE


LOOKUP = KERNEL / "kernel/arch/x86_64/startup/lookup.t"
LIBRARIES = "use library startup (version is v0.1)\n" + VFS_LIBRARY
CALLER = (31, 7, 42, 47, 8, 32768)
LINK = b"/lib64/alias"
START = f"""
settings is startup lookup name-settings ()
read-name is vfs namespace namespace-program-name
identify is startup lookup program-name
caller is Some {display(CALLER)}
prefix : List Int is {display(LINK)}
complete is prefix append 0
accepted is read-name (Some complete, settings)
spelled is identify (caller, accepted)
"""
UNKNOWN = "NoProgramName"


def name(path):
    return "CopiedProgramName " + display((CALLER, path))


def failure(code):
    return "ProgramNameError " + display((CALLER, code))


class ExecLookup(PublishedComparison):
    def compare_names(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [LOOKUP, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_readable(self):
        self.compare_names([
            ("spelled", name(LINK)),
            ("identify (caller, read-name (Some (complete append 256), settings))", name(LINK)),
            ("identify (caller, read-name (Some raw, settings))", name(bytes([255, 128]))),
            ("identify (caller, read-name (Some (empty append 0), settings))", failure(-2)),
            ("identify (caller, read-name (Some empty, settings))", failure(-14)),
            ("identify (caller, read-name (Some prefix, settings))", failure(-14)),
            ("identify (caller, read-name (Some (prefix append 256), settings))", UNKNOWN),
            ("identify (caller, read-name (absent, settings))", UNKNOWN),
        ], """
empty : List Int is Empty
absent : Optional List Int is None
raw is ((empty append 255) append 128) append 0
""")

    def limit_input(self):
        # Build repeated bytes in Topal. Give each full-length observation
        # its own comparison under the usual interpreter deadline.
        lines = ["unit : List Int is Empty", "n0 is unit append 97"]
        for n in range(12):
            lines.append(f"n{n+1} is n{n} concat n{n}")
        return "\n".join(lines) + "\nshort is n12 select-index (0 .. 4095)\n"

    def test_boundary(self):
        self.compare_names([
            ("settings limit", "4096"),
            ("amount last", "4095"),
            ("last error", "None"),
        ], """
amount is fn (report : Record (name : Optional List Int, error : Optional Int)) -> Int
  report name
    None then -1
    Some bytes then entry-count bytes
""" + self.limit_input() + "last is read-name (Some (short append 0), settings)\n")

    def test_short(self):
        self.compare_names([
            ("settings limit", "4096"),
            ("identify (caller, read-name (Some short, settings))", failure(-14)),
        ], self.limit_input())

    def test_missing(self):
        self.compare_names([
            ("settings limit", "4096"),
            ("identify (caller, read-name (Some n12, settings))", failure(-36)),
        ], self.limit_input())

    def test_beyond(self):
        self.compare_names([
            ("settings limit", "4096"),
            ("identify (caller, read-name (Some (n12 append 0), settings))", failure(-36)),
        ], self.limit_input())

    def test_identity(self):
        calls = []
        for i in range(len(CALLER)):
            changed = list(CALLER)
            changed[i] = 0
            calls.append((f"identify (Some {display(tuple(changed))}, accepted)", UNKNOWN))
        self.compare_names(calls + [
            ("identify (gone, accepted)", UNKNOWN),
            ("identify (gone, read-name (Some prefix, settings))", UNKNOWN),
            ("spelled", name(LINK)),
        ], "gone : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_inconsistent(self):
        self.compare_names([
            ("identify (caller, accepted with (error is Some (-2)))", UNKNOWN),
            ("identify (caller, accepted with (name is Some empty))", UNKNOWN),
            ("identify (caller, accepted with (name is Some complete))", UNKNOWN),
            ("identify (caller, accepted with (name is Some (prefix append (-1))))", UNKNOWN),
            ("identify (caller, failed with (error is Some (-13)))", UNKNOWN),
            ("identify (caller, failed with (error is Some 0))", UNKNOWN),
            ("identify (caller, failed)", failure(-14)),
        ], """
empty : List Int is Empty
failed is read-name (Some empty, settings)
""")


if __name__ == "__main__":
    unittest.main()
