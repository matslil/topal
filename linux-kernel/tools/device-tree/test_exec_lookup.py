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


SEARCH = BASE + """
query is startup lookup program-search
report is vfs namespace namespace-search-report
choose is startup lookup program-target
current is (spelled, caller)
task is query current
answer is report (ready, task)
missing : Optional (Int, Int, Int, Int, Int, Int) is None
unconfirmed : Optional (Int, Int, List Int) is None
no-file : Optional (Int, Int, Int) is None
"""
NO_TARGET = "UnconfirmedTarget"


def check(path, facts):
    return "CheckProgram " + display((CALLER, path, *facts))


def error(code):
    return "ProgramSearchError " + display((CALLER, code))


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

    def test_follow(self):
        self.compare_names([
            ("task budget", "40"),
            ("task origin", display(Some((31, 7, LINK)))),
            ("choose (current, answer)", check(LINK, (5, 64, 365))),
            ("choose (other, report (ready, query other))", check(b"ld", (6, 31, 420))),
            ("choose (direct, report (ready, query direct))", check(b"/usr/lib/ld", (5, 64, 365))),
            ("choose (direct, answer)", NO_TARGET),
        ], SEARCH + f"""
relative is identify (caller, read-name (Some (ld append 0), settings))
other is (relative, caller)
absolute : List Int is {display(b"/usr/lib/ld")}
direct is (identify (caller, read-name (Some (absolute append 0), settings)), caller)
""")

    def test_admission(self):
        rejected = ["(spelled, missing)", "(too-short, caller)"]
        for i in range(len(CALLER)):
            changed = list(CALLER)
            changed[i] += 1
            rejected.append(f"(spelled, Some {display(tuple(changed))})")
        cases = []
        requests = []
        for i, pair in enumerate(rejected):
            requests.append(f"request{i} is query {pair}")
            cases.append((f"request{i} origin", "None"))
            cases.append((f"choose ({pair}, answer)", NO_TARGET))
        cases.append(("choose (current, answer)", check(LINK, (5, 64, 365))))
        self.compare_names(cases, SEARCH + """
too-short is identify (caller, read-name (Some prefix, settings))
""" + "\n".join(requests))

    def test_report(self):
        cases = []
        for origin in ["unconfirmed", "Some (32, 7, prefix)", "Some (31, 8, prefix)", "Some (31, 7, ld)"]:
            for result in ["answer", "failed"]:
                cases.append((f"choose (current, {result} with (origin is {origin}))", NO_TARGET))
        self.compare_names(cases + [
            ("choose (current, failed)", error(-13)),
            ("choose (current, answer)", check(LINK, (5, 64, 365))),
        ], SEARCH + """
failed is answer with (selected is no-file, error is Some (-13))
""")

    def test_selection(self):
        reports = [
            "error is Some (-2)", "selected is no-file",
            "selected is no-file, error is Some (-14)", "selected is no-file, error is Some 0",
            "selected is Some (0, 64, 365)", "selected is Some (5, -1, 365)",
            "selected is Some (5, 64, -1)", "selected is Some (5, 64, 4096)",
        ]
        self.compare_names([(f"choose (current, answer with ({r}))", NO_TARGET) for r in reports] + [
            ("choose (current, answer with (selected is Some (5, 0, 0)))", check(LINK, (5, 0, 0))),
            ("choose (current, answer)", check(LINK, (5, 64, 365))),
        ], SEARCH)

    def test_failures(self):
        bindings, cases = [], []
        for i, (path, expected) in enumerate([
            (b"/lib", error(-13)), (b"absent", error(-2)), (b"ld/child", error(-20)),
            (b"ld/", error(-20)), (b"very-long", error(-36)), (b"/tmp/more", NO_TARGET),
        ]):
            raw = self.bind_bytes(i, path + bytes(1), bindings)
            bindings.append(f"p{i} is (identify (caller, read-name (Some {raw}, settings)), caller)")
            cases.append((f"choose (p{i}, report (ready, query p{i}))", expected))
        self.compare_names(cases + [
            ("choose (current, report (refused, task))", error(-13)),
            ("choose (current, report (absent, task))", NO_TARGET),
            ("choose (current, answer)", check(LINK, (5, 64, 365))),
        ], SEARCH + "\n".join(bindings) + """
refused is view ((here, Some names), (blank, rights))
absent is view ((here, Some names), (blank, blank))
""")

    def test_loop(self):
        self.compare_names([
            ("choose (current, report (cyclic, task))", error(-40)),
            ("choose (current, answer)", check(LINK, (5, 64, 365))),
        ], SEARCH + """
cycle is directories append (4, alias, alias)
cyclic is view ((here, Some cycle), (rights, blank))
""")


if __name__ == "__main__":
    unittest.main()
