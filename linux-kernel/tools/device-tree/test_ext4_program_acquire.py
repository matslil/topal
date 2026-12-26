"""TK-EXT4-PROGRAM-ACQUIRE-001. Follow one search to a read of fixed text."""

import unittest

from test_device_tree import Some, display
from test_exec_lookup import CALLER, LOOKUP, TREE
from test_ext4_component_continue import FILE
from test_ext4_extents import leaf
from test_ext4_inode import inode
from test_ext4_iteration import plan
from test_ext4_program_ranges import BLOCK_REPORTS, read_window
from test_ext4_program_search import ProgramSearchComparison
from test_ext4_storage import STORAGE_CALLS
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import READERS


VIEW = (*FILE[:7], 0o555, 2)
NAME = b"/tmp/shell"
SELECTED = """
selected is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
"""


def root_file(*, first=18, stop=20):
    return f"""details is filesystems ext4 program-search-member ((selected, requested), (Some file-id, true))
pin is vfs immutable-file range-pin-member
member is pin (details, Some (task origin, q, 8, file-id, 101))
choice is vfs immutable-file range-member-choice member
chosen is vfs namespace namespace-select-search (pending, choice)
result is vfs namespace namespace-end-search (chosen, task)
target is startup lookup program-finish-search ((admitted, caller), result)
permission is startup lookup program-check (target, caller)
allow is (checked is permission, status is Some 0, description is Some 41)
opening is startup lookup program-complete ((target, caller), allow)
approved is startup lookup program-key opening
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
acquire is vfs immutable-file range-open-main
readers is single-file (acquire ((member, approved), owner))
provider is vfs immutable-file range-program-provider
binding is provider (readers, 41)
reserve is filesystems ext4 program-search-storage
grant is (confirmed is Some (101, 41, file-id), stable is true, first is {first}, stop is {stop}, capacity is 1024)
storage is reserve ((selected, requested), (binding, grant))
"""


class Ext4ProgramAcquire(ProgramSearchComparison):
    sources = [LOOKUP, IMMUTABLE, TREE]
    operations = STORAGE_CALLS + READERS

    def compare_file(self, cases, extra):
        target = inode(13, mode=0o100555, size=5, sectors=2, mapping=leaf((0, 1, 30)))
        self.compare_search(b"shell", cases, self.bind("data", target) + SELECTED + root_file() + extra,
                            file_id=VIEW, resolve="", finish="")

    def test_read(self):
        ticket = (6, 101, 41, 0, 256)
        expected = (Some((31, 7, NAME)), (7, b"shell", True, 40), 101, 41, VIEW)
        setup = self.bind("text", b"helloTAIL") + BLOCK_REPORTS + """
payload is text concat (pad9 select-index (9 .. 1024))
"""
        setup += read_window("front", "readers", "storage", display(Some(ticket)), 18)
        self.compare_file([
            ("permission", display(Some((CALLER, NAME, 101, 5, 0o555)))),
            ("binding", display(Some(expected))),
            ("absent? storage", "false"),
            ("front-request", display(Some((41, VIEW, 0, 5)))),
            ("front-allocation", plan(18, 3)),
            ("before-last front-returned", plan(19, 30)),
            ("front-answer ticket", display(Some(ticket))),
            ("front-answer bytes", display(Some(b"hello"))),
            ("absent? front-idle", "false"),
            ("provider (front-next, 41)", "None"),
            ("provider (stop-read front-next, 41)", display(Some(expected))),
            ("close-files front-next", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], setup)

    def test_binding(self):
        # A stale search can have the same object, description and view.
        bad = [
            "((searched, requested), (binding, grant))",
            "((selected, old), (binding, grant))",
            "((selected, revised), (binding, grant))",
            "((selected, requested), (provider (readers, 42), grant))",
            "((selected, requested), (changed, grant))",
            "((selected, requested), (redirected, grant))",
            "((selected, requested), (substituted, wrong))",
        ]
        changes = ["stable is false", "confirmed is absent", "confirmed is Some (102, 41, file-id)",
                   "confirmed is Some (101, 42, file-id)", "confirmed is Some (101, 41, root-id)",
                   "first is 0", "stop is 17", "capacity is -1"]
        bad.extend(f"((selected, requested), (binding, grant with ({change})))" for change in changes)
        self.compare_file([
            ("absent? storage", "false"),
            *[(f"absent? (reserve {call})", "true") for call in bad],
        ], """
absent : Optional (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
old is Some (Some (31, 8, spelling), 40, q)
revised is Some (task origin, 41, q)
changed is Some (Some (31, 8, spelling), q, 101, 41, file-id)
redirected is Some (task origin, (7, path, true, 39), 101, 41, file-id)
substituted is Some (task origin, q, 101, 41, root-id)
wrong is grant with (confirmed is Some (101, 41, root-id))
""")


if __name__ == "__main__":
    unittest.main()
