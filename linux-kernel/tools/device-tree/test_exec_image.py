"""TK-X64-EXEC-INPUT-001. Ordinary startup from synthetic owner observations."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import AUXILIARY, NATIVE, START
from test_elf_placement import INTERVALS, LOADS, PAIR
from test_elf_stack import FILENAME, LARGE, RANDOM
from test_exec_input import INPUT, LIMITS, POLICY, VECTORS


ADAPTER = INPUT.parents[1] / "arch/x86_64/startup/exec.t"
STARTUP_LIBRARY = "use library startup (version is v0.1)\n"
LIBRARIES = LINUX_LIBRARY + POLICY + STARTUP_LIBRARY
MODULES = [NATIVE, AUXILIARY, INPUT, ADAPTER]
DESCRIPTORS = INPUT.parents[1] / "vfs/descriptors.t"
PLANS = [NATIVE, LOADS, AUXILIARY, INPUT, ADAPTER]
SOURCE = (31, 7, 42, 42, 5, 2024544)
TARGET = (8, 41, 32768)
SAMPLE = LIMITS + VECTORS + f"""
entry-stack is linux elf64-auxiliary image-stack
codec is policy exec-auxiliary encode-auxv
submit is startup exec request-input
decision is startup exec request-decision
selection is startup exec request-selection
original is Some {display(SOURCE)}
target is Some {display(TARGET)}
accepted is (source is original, target is target, soft is 8388608, staging is 8388608, filename is name)
minimal is (null, null)
good is submit (accepted, minimal)
"""
POSITION = SAMPLE + INTERVALS + """
layout is policy elf-loads place-program
unused : List (Int, Int) is Empty
no-offer : Optional (Int, Int, Int) is None
""" + PAIR + """
bind is policy elf-loads proposed-startup
reserved is unused append (61440, 65536)
region is (first, Some (5, 42, 28672), 4096, 4096, 65536, reserved)
placed is layout ((both, main, peer), region)
no-files : List (Int, Int, Int) is Empty
main-key is no-files append (8, 41, 32768)
files is main-key append (5, 42, 4096)
receipt is (selection is selection good, running is original, successor is Some (31, 8), files is files)
matched is bind (placed, receipt)
"""
PROPOSAL = Some((SOURCE, *TARGET, (31, 8, *START)))
PROGRAM_INPUT = f"""
path : List Int is {display(FILENAME)}
random : List Int is {display(RANDOM)}
variable : List Int is {display(b'K=A')}
octets is (empty append 255) append 128
argv is Some ((rows append blank) append (octets, end), end)
envp is Some ((rows append (variable, end)) append blank, end)
program is submit (accepted with (filename is path), (argv, envp))
"""
TARGET_FACTS = """
cpu is Some (2147483649, 2, 4096, Some 32768, true)
ids is Some (101, 102, 103, 104, true, true, Some 0)
"""
PROGRAM = POSITION + PROGRAM_INPUT + TARGET_FACTS + """
stage is startup exec plan-entry
proposal is bind (placed, receipt with (selection is selection program))
observed is (owner is (31, 8), low is 61440, high is 65536, adjustment is 0, machine is cpu, task is ids, entropy is random)
ready is stage ((program, proposal), observed)
"""
PREPARED = ("PreparedEntry (" + display(SOURCE) + ", " + display(TARGET)
            + ", 28674, " + LARGE.removeprefix("StackImage ") + ")")
NO_ENTRY = "NoEntryProposal"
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
            ("submit (accepted with (target is Some (8, 41, -1)), minimal)", UNKNOWN),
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

    def compare_proposals(self, cases, setup=""):
        calls, replies = zip(*cases, strict=True)
        body = POSITION + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, PLANS, display(replies), check_file=True)

    def test_proposal(self):
        self.compare_proposals([
            ("matched", PROPOSAL),
            ("bind (placed, receipt with (successor is missing))", None),
            ("bind (placed, receipt with (successor is Some (31, 7)))", None),
            ("bind (placed, receipt with (successor is Some (31, 0)))", None),
            ("bind (placed, receipt with (successor is Some (32, 8)))", None),
            ("bind (placed, receipt with (selection is selection bad))", None),
        ], FAILURES + "missing : Optional (Int, Int) is None\n")

    def test_running(self):
        cases = []
        for i in range(len(SOURCE)):
            changed = list(SOURCE)
            changed[i] += 1
            cases.append((f"bind (placed, receipt with (running is Some {display(tuple(changed))}))", None))
        self.compare_proposals(cases + [
            ("bind (placed, receipt with (running is missing))", None),
            ("matched", PROPOSAL),
        ], "missing : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_files(self):
        self.compare_proposals([
            ("bind (placed, receipt with (files is main-key))", None),
            ("bind (placed, receipt with (files is different))", None),
            ("bind (placed, receipt with (files is swapped))", None),
            ("bind (placed, receipt with (selection is selection other))", None),
            ("bind (placed, receipt with (selection is selection changed))", None),
            ("bind (placed, receipt with (selection is selection resized))", None),
            ("matched", PROPOSAL),
        ], """
different is main-key append (5, 43, 4096)
swapped is (no-files append (5, 42, 4096)) append (8, 41, 32768)
other is submit (accepted with (target is Some (9, 41, 32768)), minimal)
changed is submit (accepted with (target is Some (8, 43, 32768)), minimal)
resized is submit (accepted with (target is Some (8, 41, 32767)), minimal)
""")

    def test_direct(self):
        self.compare_proposals([
            ("bind (solo, receipt)", None),
            ("bind (solo, receipt with (files is main-key))",
             Some((SOURCE, *TARGET, (31, 8, 4096, 20481, 12352, 3, 20481, 0)))),
            ("bind (failed, receipt)", None),
            ("matched", PROPOSAL),
        ], """
missing : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
solo is layout ((one, main, missing), direct)
failed is layout ((both, main, missing), region)
""")

    def compare_entries(self, cases, setup=""):
        calls, replies = zip(*cases, strict=True)
        body = PROGRAM + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, PLANS, "(" + ", ".join(replies) + ")", check_file=True)

    def test_entry(self):
        self.compare_entries([
            ("ready", PREPARED),
            ("stage ((program, proposal), observed with (low is 65041))", NO_ENTRY),
        ])

    def test_empty_file(self):
        # A copy can fail before the handler gets to see the empty file.
        empty_target = (8, 41, 0)
        candidate = Some((SOURCE, *empty_target, (31, 8, *START)))
        self.compare_entries([
            ("selection copied", display(Some((SOURCE, *empty_target)))),
            ("submit (zero-length, (single, slot))", "RequestError " + display((SOURCE, -14))),
            ("submit (zero-length with (staging is 1000), minimal)",
             "RequestError " + display((SOURCE, -7))),
            ("stage ((copied, synthetic), observed)", NO_ENTRY),
            ("ready", PREPARED),
        ], FAILURES + f"""
zero-length is accepted with (target is Some {display(empty_target)})
copied is submit (zero-length, minimal)
synthetic is {display(candidate)}
""")

    def test_rebinding(self):
        self.compare_entries([
            ("stage ((bad, proposal), observed)", NO_ENTRY),
            ("stage ((lost, proposal), observed)", NO_ENTRY),
            ("stage ((changed, proposal), observed)", NO_ENTRY),
            ("stage ((old, proposal), observed)", NO_ENTRY),
            ("stage ((program, refused), observed)", NO_ENTRY),
            ("ready", PREPARED),
        ], FAILURES + """
changed is submit (accepted with (target is Some (8, 43, 32768)), minimal)
old is submit (accepted with (source is Some (31, 6, 42, 42, 5, 2024544)), minimal)
refused is bind (placed, receipt with (files is main-key))
""")

    def test_observation(self):
        self.compare_entries([
            ("stage ((program, proposal), observed with (owner is (31, 7)))", NO_ENTRY),
            ("stage ((program, proposal), observed with (owner is (31, 9)))", NO_ENTRY),
            ("stage ((program, proposal), observed with (owner is (30, 8)))", NO_ENTRY),
            ("stage ((program, proposal), observed with (entropy is empty))", NO_ENTRY),
            ("ready", PREPARED),
        ])


if __name__ == "__main__":
    unittest.main()
