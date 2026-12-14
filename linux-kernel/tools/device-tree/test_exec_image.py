"""TK-X64-EXEC-INPUT-001. Ordinary startup from synthetic owner observations."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_input import INPUT, LIMITS, POLICY, VECTORS


ADAPTER = INPUT.parents[1] / "arch/x86_64/startup/exec.t"
STARTUP_LIBRARY = "use library startup (version is v0.1)\n"
LIBRARIES = POLICY + STARTUP_LIBRARY
MODULES = [INPUT, ADAPTER]
DESCRIPTORS = INPUT.parents[1] / "vfs/descriptors.t"
SOURCE = (31, 7, 42, 42, 5, 2024544)
TARGET = (8, 41, 32768)
SAMPLE = LIMITS + VECTORS + f"""
submit is startup exec request-input
decision is startup exec request-decision
selection is startup exec request-selection
original is Some {display(SOURCE)}
target is Some {display(TARGET)}
accepted is (source is original, target is target, soft is 8388608, staging is 8388608, filename is name)
minimal is (null, null)
good is submit (accepted, minimal)
"""
COPIED = "CopiedRequest " + display((SOURCE, TARGET, bytes(1), b"", b"x\0"))
UNKNOWN = "UnconfirmedRequest"
FAILURES = """
slot is Some (rows, fault)
bad is submit (accepted, (single, slot))
lost is submit (accepted, (single, Some (rows, absent)))
short is submit (accepted with (staging is 1000), minimal)
"""
SLOTS = """
admit is vfs descriptors slots-running-image
visible is vfs descriptors slots-executable
prepare is vfs descriptors slots-prepare-exec
pending is vfs descriptors slots-replacement-releases
resolve is vfs descriptors slots-finish-replacement
after is vfs descriptors slots-result-image
plan is vfs descriptors slots-result-plan
answer is vfs descriptors slots-reply
table is vfs descriptors slots-state
entry is vfs descriptors slots-entry
report is vfs descriptors slots-report
allocate is vfs descriptors slots-open
commit is vfs descriptors slots-finish
initial is admit (original, Some (5, false, 2024544, 493, 1))
base is vfs descriptors slots-empty 16
opened is allocate (base, (true, 0))
saved is table (commit (base, (opened, report (Some (1, 1)))))
absent-reference : Optional (Int, Int) is None
unchanged is report absent-reference
missing-decision : Optional (Int, Int, Int, Int, Int) is None
"""


class ExecImage(PublishedComparison):
    def compare_cases(self, cases, setup=""):
        calls, replies = zip(*cases, strict=True)
        body = SAMPLE + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, MODULES, "(" + ", ".join(replies) + ")", check_file=True)

    def test_request(self):
        self.compare_cases([
            ("good", COPIED),
            ("selection good", display(Some((SOURCE, *TARGET)))),
            ("decision good", display(Some((SOURCE, True)))),
        ])

    def test_failures(self):
        self.compare_cases([
            ("bad", "RequestError " + display((SOURCE, -14))),
            ("short", "RequestError " + display((SOURCE, -7))),
            ("lost", UNKNOWN),
            ("selection bad", "None"),
            ("selection short", "None"),
            ("selection lost", "None"),
            ("decision bad", display(Some((SOURCE, False)))),
            ("decision short", display(Some((SOURCE, False)))),
            ("decision lost", "None"),
        ], FAILURES)

    def test_source(self):
        cases = []
        for i in range(len(SOURCE)):
            fields = list(SOURCE)
            fields[i] = 0
            cases.append((f"submit (accepted with (source is Some {display(tuple(fields))}), minimal)", UNKNOWN))
        self.compare_cases(cases + [
            ("submit (accepted with (source is missing), minimal)", UNKNOWN),
            ("good", COPIED),
        ], "missing : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_target(self):
        self.compare_cases([
            ("submit (accepted with (target is missing), minimal)", UNKNOWN),
            ("submit (accepted with (target is Some (0, 41, 32768)), minimal)", UNKNOWN),
            ("submit (accepted with (target is Some (8, 0, 32768)), minimal)", UNKNOWN),
            ("submit (accepted with (target is Some (8, 41, 0)), minimal)", UNKNOWN),
            ("submit (accepted with (filename is name append 0), minimal)", UNKNOWN),
            ("good", COPIED),
        ], "missing : Optional (Int, Int, Int) is None\n")

    def test_descriptors(self):
        body = SAMPLE + FAILURES + SLOTS + """
failed is prepare ((initial, saved), decision bad)
kept is resolve ((initial, saved), (failed, unchanged, missing-decision))
previous is after kept
preserved is table (plan kept)
different is admit (Some (31, 8, 42, 42, 5, 2024544), Some (5, false, 2024544, 493, 1))
ready is prepare ((previous, preserved), decision good)
stale is prepare ((different, preserved), decision good)
uncertain is prepare ((initial, saved), decision lost)
(
  pending failed, answer (plan kept), visible previous, entry (preserved, 0),
  pending ready, pending stale, pending uncertain
)
"""
        expected = ("(Empty, ImageRetained, " + display(Some(SOURCE))
                    + ", Some (0, 1, 1, true), " + display([(0, 1, 1, True)])
                    + ", Empty, Empty)")
        self.compare_text(body, LIBRARIES + VFS_LIBRARY, [*MODULES, DESCRIPTORS],
                          expected, check_file=True)


if __name__ == "__main__":
    unittest.main()
