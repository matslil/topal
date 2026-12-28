"""TK-VFS-IMAGE-LAUNCH-001. Process observations with synthetic receipts."""

import unittest

from auxiliary_records import CALLER, GROUP
from published_directory import LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import BOOT, FULL
from test_elf_stack import auxiliary
from test_exec_commit import DESCRIPTORS, DROP, KEY, MARKED, NEW, ORIGINAL
from test_installation import OWNER, SETUP


REQUEST = (OWNER, 28674, 56848)
VECTOR = auxiliary(FULL, random=57289, platform=57305)
SAVED = Some((31, 8, VECTOR))
LAUNCH = SETUP + f"""
finish-launch is vfs descriptors slots-finish-launch
request is vfs descriptors slots-launch-request
complete is vfs descriptors slots-confirm-launch
vector is vfs descriptors slots-launch-auxv
program is {display(KEY)}
bytes : List Int is {display(VECTOR)}
approved is Some (program, owner, 28674, 56848, bytes)
receipt is (owner, 28674, 56848)
accepted is finish-launch (before, (held, closed, approved))
entering is after accepted
running is complete (entering, (receipt, true))
failed is complete (entering, (receipt, false))
"""


class Launch(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, extra="", *, namespace=False):
        calls, answers = zip(*cases, strict=True)
        body = LAUNCH + extra + "\n(" + ",\n".join(calls) + ")\n"
        libraries = (LINUX_LIBRARY if namespace else "") + VFS_LIBRARY
        modules = [BOOT, DESCRIPTORS] if namespace else [DESCRIPTORS]
        self.compare_text(body, libraries, modules, display(answers), check_file=True)

    def test_commit(self):
        refused = ["missing", "no-data", "negative", "too-large", "bad-code", "bad-stack",
                   "prior", "other"]
        self.compare_rows([
            *((f"drops (plan (finish-launch (before, (held, closed, {name}))))", [])
              for name in refused),
            ("visible (after refused)", ORIGINAL),
            ("entry (table (plan refused), 0)", MARKED),
            ("request (after refused)", None),
            ("drops (plan refused)", []),
            ("drops (plan accepted)", DROP),
            ("entry (table (plan accepted), 0)", None),
            ("request entering", Some(REQUEST)),
            ("visible entering", None),
            ("vector entering", None),
        ], """
missing : Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int) is None
empty : List Int is Empty
no-data is Some (program, owner, 28674, 56848, empty)
negative is Some (program, owner, 28674, 56848, bytes append (0 - 1))
too-large is Some (program, owner, 28674, 56848, bytes append 256)
bad-code is Some (program, owner, 0 - 1, 56848, bytes)
bad-stack is Some (program, owner, 28674, 0 - 1, bytes)
prior is Some (program, (31, 8, 11, 73, 90), 28674, 56848, bytes)
other is Some (((31, 7, 42, 42, 5, 2024544), 8, 42, 32768, 8), owner, 28674, 56848, bytes)
refused is finish-launch (before, (held, unchanged, approved))
""")

    def test_receipt(self):
        self.compare_rows([
            ("request (confirm (entering, (31, 8, true)))", Some(REQUEST)),
            ("request (start (entering, (owner, true)))", Some(REQUEST)),
            ("request stale", Some(REQUEST)),
            ("request moved", Some(REQUEST)),
            ("request main", Some(REQUEST)),
            ("visible main", None),
            ("vector moved", None),
            ("visible (complete (main, (receipt, true)))", NEW),
            ("request failed", None),
            ("visible (complete (failed, (receipt, true)))", None),
            ("vector failed", None),
            ("request running", None),
            ("visible running", NEW),
            ("vector (complete (running, (receipt, false)))", SAVED),
            ("vector (complete (waiting, (receipt, true)))", None),
        ], """
stale is complete (entering, (((31, 8, 11, 73, 90), 28674, 56848), true))
moved is complete (entering, ((owner, 28674, 56832), false))
main is complete (entering, ((owner, 20481, 56848), true))
""")

    def test_next(self):
        self.compare_rows([
            ("visible (after crossed)", NEW),
            ("vector (after crossed)", SAVED),
            ("drops (plan crossed)", []),
            ("request entering-next", Some(((31, 9, 21, 73, 92), 32768, 65040))),
            ("vector entering-next", None),
            ("visible started", Some((31, 9, 42, 42, 10, 1024))),
            ("vector started", Some((31, 9, auxiliary(FULL)))),
        ], f"""
current is (running, table (plan accepted))
next is ({display(NEW.value)}, 10, 43, 1024, 9)
space is (31, 9, 21, 73, 92)
change is prepare-install (current, (Some next, space))
crossed is finish-launch (current, (change, unchanged, approved))
new-bytes : List Int is {display(auxiliary(FULL))}
another is Some (next, space, 32768, 65040, new-bytes)
entering-next is after (finish-launch (current, (change, unchanged, another)))
started is complete (entering-next, ((space, 32768, 65040), true))
""")

    def test_procfs(self):
        self.compare_rows([
            ("backing (authorize (selected, (active, allowed, vector running)))", Some((5, 72, VECTOR))),
            ("backing (authorize (selected, (active, denied, vector running)))", None),
            ("backing (authorize (selected, (active, stale, vector running)))", None),
            ("backing (authorize (selected, (visible entering, allowed, vector entering)))", None),
            ("backing (authorize (selected, (visible failed, allowed, vector failed)))", None),
        ], CALLER + f"""
active is visible running
allowed is Some ({display(GROUP)}, (31, 8, 72, true))
denied is Some ({display(GROUP)}, (31, 8, 72, false))
stale is Some ({display(GROUP)}, (31, 7, 72, true))
""", namespace=True)


if __name__ == "__main__":
    unittest.main()
