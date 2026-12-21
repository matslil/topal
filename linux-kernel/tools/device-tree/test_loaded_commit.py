"""TK-X64-EXEC-LOADED-001. Check descriptor and procfs decisions on invented values."""

import unittest

from auxiliary_records import CALLER, GROUP
from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL, START
from test_elf_stack import RANDOM, auxiliary
from test_exec_commit import DROP, MARKED, NEW, OPERATIONS, ORIGINAL
from test_exec_image import DESCRIPTORS, LIBRARIES, PLANS, SOURCE, TARGET
from test_exec_loaded import KEY, PROGRAM


PREPARE = OPERATIONS + f"""
retain is startup exec confirmed-auxv
received is {display(KEY)}
key is key-of ready
before is (initial, saved)
change is offer (before, key)
current is stage ((program, latest), machine-report)
"""
PUBLISH = """
outcome is finish (before, (change, closed, approved))
waiting is after outcome
filtered is plan outcome
running is confirm (waiting, (31, 8, true))
"""
COMMIT = PROGRAM + "latest is finish-load (after-d, live)\n" + PREPARE + """
approval is startup exec entry-approval
approved is approval ((ready, current), received)
""" + PUBLISH

CHANGES = f"""
changed : List Int is {display(RANDOM[:-1] + bytes(1))}
new-payload is stage ((program, latest), machine-report with (entropy is changed))
new-task is Some (101, 102, 103, 105, true, true, Some 0)
new-vector is stage ((program, latest), machine-report with (task is new-task))
no-peer is finish-load (after-d, live with (files is main-key))
released is stage ((program, no-peer), machine-report)
"""


class LoadedCommit(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup="", *, procfs=False):
        calls, expected = zip(*cases, strict=True)
        body = COMMIT + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [*PLANS, DESCRIPTORS]
        if procfs:
            modules.insert(0, BOOT)
        self.compare_text(body, LIBRARIES + VFS_LIBRARY, modules,
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_confirm(self):
        self.compare_rows([
            ("key", display(KEY)),
            ("approved", display(KEY)),
            ("releases change", display(DROP)),
            ("entry (saved, 0)", display(MARKED)),
            ("answer filtered", "ImageReplaced"),
            ("entry (table filtered, 0)", "None"),
            ("drops filtered", display(DROP)),
            ("visible waiting", "None"),
            ("retain (ready, visible waiting)", "None"),
            ("visible running", display(NEW)),
            ("retain (ready, visible running)", display(Some((31, 8, auxiliary(FULL))))),
        ])

    def test_compare(self):
        self.compare_rows([
            ("key-of new-payload", display(KEY)),
            ("key-of new-vector", display(KEY)),
            ("approval ((ready, new-payload), received)", "None"),
            ("approval ((ready, new-vector), received)", "None"),
            ("approval ((ready, released), received)", "None"),
            ("approval ((released, ready), received)", "None"),
            ("approval ((ready, current), unknown)", "None"),
            ("approval ((ready, current), different)", "None"),
            ("approved", display(KEY)),
        ], CHANGES + f"different is {display(Some((SOURCE, 8, 41, 32768, 9)))}\n")

    def test_refusal(self):
        setup = [CHANGES]
        cases = []
        for i, proposal in enumerate(["new-payload", "new-vector", "released"]):
            setup.extend([
                f"check{i} is approval ((ready, {proposal}), received)",
                f"refused{i} is finish (before, (change, closed, check{i}))",
                f"kept{i} is plan refused{i}",
            ])
            cases.extend([
                (f"answer kept{i}", "OwnerMismatch"),
                (f"visible (after refused{i})", display(ORIGINAL)),
                (f"entry (table kept{i}, 0)", display(MARKED)),
                (f"drops kept{i}", "Empty"),
            ])
        self.compare_rows(cases + [("visible running", display(NEW))], "\n".join(setup))

    def test_initial_position(self):
        # Compare with an independent planning result that differs only
        # in the interpreter entry. The main entry and vector stay equal.
        page, main, table, count, initial, bias = START
        facts = (31, 8, page, main, table, count, initial + 1, bias)
        other = Some((SOURCE, *TARGET, facts))
        self.compare_rows([
            ("key-of alternative", display(KEY)),
            ("retain (alternative, visible running)", display(Some((31, 8, auxiliary(FULL))))),
            ("approval ((ready, alternative), received)", "None"),
            ("approved", display(KEY)),
        ], f"""
window is (owner is (31, 8), low is 65040, high is 65536, adjustment is 0, machine is cpu, task is ids, entropy is random)
alternative is startup exec plan-entry ((program, {display(other)}), window)
""")

    def test_visible_bytes(self):
        self.compare_rows([
            ("backing (authorize (selected, (active, access, published)))",
             display(Some((5, 72, auxiliary(FULL))))),
            ("backing (authorize (selected, (active, denied, published)))", "None"),
            ("backing (authorize (selected, (visible waiting, access, published)))", "None"),
            ("backing (authorize (selected, (visible initial, access, published)))", "None"),
        ], CALLER + f"""
access is Some ({display(GROUP)}, (31, 8, 72, true))
denied is Some ({display(GROUP)}, (31, 8, 72, false))
active is visible running
published is retain (ready, active)
""", procfs=True)


if __name__ == "__main__":
    unittest.main()
