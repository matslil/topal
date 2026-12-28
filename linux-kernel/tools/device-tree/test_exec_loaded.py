"""TK-X64-EXEC-LOADED-001. Copied vectors through numeric placement and stack layout."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_session import FILES, PIECES
from test_elf_stack import ARGUMENTS, ENVIRONMENT, FILENAME
from test_exec_image import (
    FAILURES, LIBRARIES, NO_ENTRY, PLANS, PREPARED, PROGRAM_INPUT, PROPOSAL,
    SAMPLE, SOURCE, TARGET, TARGET_FACTS,
)


COPY = SAMPLE + PROGRAM_INPUT + TARGET_FACTS + """
for-load is startup exec request-load
copied is for-load program
stage is startup exec plan-loaded-entry
machine-report is (owner is (31, 8), adjustment is 0, machine is cpu, task is ids, entropy is random)
key-of is startup exec entry-key
"""
RESERVED = """
busy is unused append (32768, 36864)
reserved is joint (inputs, space with (occupied is busy))
"""
READY = """
ready is stage ((program, loaded), machine-report)
"""
PROGRAM = COPY + FILES + RESERVED + PIECES + READY
KEY = Some((SOURCE, *TARGET, 8))


class ExecLoaded(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup="", *, source=PROGRAM):
        calls, expected = zip(*cases, strict=True)
        body = source + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, PLANS, "(" + ", ".join(expected) + ")", check_file=True)

    def test_entry(self):
        self.compare_rows([
            ("copied selection", display(Some((SOURCE, *TARGET)))),
            ("loaded arguments", display(ARGUMENTS)),
            ("loaded environment", display(ENVIRONMENT)),
            ("loaded filename", display(FILENAME)),
            ("loaded proposal", display(PROPOSAL)),
            ("ready", PREPARED),
            ("key-of ready", display(KEY)),
        ])

    def test_copy(self):
        self.compare_rows([
            ("stage ((renamed, loaded), machine-report)", NO_ENTRY),
            ("stage ((args-only, loaded), machine-report)", NO_ENTRY),
            ("stage ((env-only, loaded), machine-report)", NO_ENTRY),
            ("stage ((other, loaded), machine-report)", NO_ENTRY),
            ("stage ((earlier, loaded), machine-report)", NO_ENTRY),
            ("stage ((bad, loaded), machine-report)", NO_ENTRY),
            ("stage ((lost, loaded), machine-report)", NO_ENTRY),
            ("denied selection", "None"),
            ("denied arguments", "Empty"),
            ("denied environment", "Empty"),
            ("denied filename", "Empty"),
            ("unknown selection", "None"),
            ("key-of ready", display(KEY)),
        ], FAILURES + """
denied is for-load bad
unknown is for-load lost
named is accepted with (filename is path)
renamed is submit (accepted, (argv, envp))
args-only is submit (named, (single, envp))
env-only is submit (named, (argv, null))
other is submit (named with (target is Some (8, 43, 32768)), (argv, envp))
earlier is submit (named with (source is Some (31, 6, 42, 42, 5, 2024544)), (argv, envp))
""")

    def test_owners(self):
        self.compare_rows([
            ("stage ((program, pending), machine-report)", NO_ENTRY),
            ("stage ((program, stale), machine-report)", NO_ENTRY),
            ("stage ((program, loaded), machine-report with (owner is (31, 9)))", NO_ENTRY),
            ("stage ((program, loaded), machine-report with (adjustment is 16))", NO_ENTRY),
            ("stage ((program, loaded), machine-report with (machine is missing))", NO_ENTRY),
            ("stage ((program, loaded), machine-report with (entropy is empty))", NO_ENTRY),
            ("key-of ready", display(KEY)),
        ], """
pending is finish-load (after-c, live)
stale is finish-load (after-d, live with (files is main-key))
missing : Optional (Int, Int, Int, Optional Int, Boolean) is None
""")

    def test_last_byte(self):
        # Same reserved page, one less usable byte. The stack cannot fit.
        source = COPY + FILES + """
busy is unused append (32768, 36864)
reserved is joint (inputs, space with (low is 65041, occupied is busy))
""" + PIECES + READY
        self.compare_rows([
            ("loaded proposal", display(PROPOSAL)),
            ("loaded low", "65041"),
            ("ready", NO_ENTRY),
            ("key-of ready", "None"),
        ], source=source)


if __name__ == "__main__":
    unittest.main()
