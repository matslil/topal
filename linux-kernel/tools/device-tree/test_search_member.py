"""TK-VFS-SEARCH-MEMBER-001. Bind a stored member to a VFS object number."""

import unittest

from test_device_tree import Some, display
from test_immutable_file import FILE
from test_mounted_search import MountComparison, TREE, UNKNOWN


BACKING = (5, 3, 1048576, 2097152, 13, 27, 5, 0o755, 2)
MEMBER = f"""
inspect is vfs immutable-file range-search-member
complete is vfs namespace namespace-select-search
key is task origin
backing is {display(BACKING)}
storage is (10, 11, 1024, 2)
times is (0, 0, 0, 0, 0, 0)
seen is Some (prior, 8, backing, storage, times)
permission is Some (key, prior, 8, backing, 101)
selection is inspect (seen, permission)
chosen is complete (pending, selection)
"""


class SearchMember(MountComparison):
    modules = (FILE, TREE)

    def test_member(self):
        expected = (Some((31, 7, b"/tmp/ld")), (7, b"ld", True, 0), 101, False, 5, 0o755)
        self.observe(b"ld", 0, MEMBER + f"""
small is {display((*BACKING[:6], 0, 0, 1))}
empty is Some (prior, 8, small, (10, 11, 1024, 0), times)
another is inspect (empty, Some (key, prior, 8, small, 102))
final is finish (chosen, task)
""", [
            ("selection", display(Some(expected))),
            ("result final", "(Some (101, 5, 493), None)"),
            ("handoff chosen", "None"),
            ("result (finish (complete (pending, another), task))", "(Some (102, 0, 0), None)"),
            ("result (finish (complete (chosen, selection), task))", UNKNOWN),
        ])

    def test_backing(self):
        stale = []
        for i, field in enumerate(BACKING):
            changed = (*BACKING[:i], field + 1, *BACKING[i + 1:])
            stale.append((f"inspect (seen, Some (key, prior, 8, {display(changed)}, 101))", "None"))
        self.observe(b"ld", 0, MEMBER + """
no-grant : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int) is None
no-key : Optional (Int, Int, List Int) is None
no-observation : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
""", [
            *stale,
            ("inspect (no-observation, permission)", "None"),
            ("inspect (seen, no-grant)", "None"),
            ("inspect (seen, Some (no-key, prior, 8, backing, 101))", "None"),
            ("inspect (seen, Some (key, prior, 4, backing, 101))", "None"),
            ("inspect (seen, Some (key, prior, 8, backing, 0))", "None"),
            ("inspect (seen, Some (key, (7, suffix, true, 1), 8, backing, 101))", "None"),
        ])

    def test_kind(self):
        self.observe(b"ld", 0, MEMBER + f"""
folder is {display((*BACKING[:6], 1024, 0o755, 3))}
approved is Some (key, prior, 4, folder, 102)
directory is inspect (Some (prior, 4, folder, storage, times), approved)
empty is (10, 11, 1024, 0)
link is Some (prior, 10, backing, empty, times)
refused is (7, suffix, false, 0)
trailing is (7, suffix concat slash, true, 0)
""", [
            ("result (finish (complete (pending, directory), task))", "(None, Some -13)"),
            ("inspect (Some (prior, 4, folder, empty, times), approved)", "None"),
            ("inspect (link, Some (key, prior, 10, backing, 101))", "None"),
            ("inspect (Some (refused, 8, backing, storage, times), Some (key, refused, 8, backing, 101))", "None"),
            ("inspect (Some (trailing, 8, backing, storage, times), Some (key, trailing, 8, backing, 101))", "None"),
        ])

    def test_binding(self):
        self.observe(b"ld", 1, MEMBER + """
replacement is Some (prior, alias, blank)
next-lookup is resume (pending, replacement)
missing : Optional (Optional (Int, Int, List Int), (Int, List Int, Boolean, Int), Int, Boolean, Int, Int) is None
local is inspect (seen, Some (key, prior, 8, backing, 5))
mount is inspect (seen, Some (key, prior, 8, backing, 7))
expired is inspect (seen, Some (Some (31, 8, spelling), prior, 8, backing, 101))
different is inspect (seen, Some (Some (31, 7, alias), prior, 8, backing, 101))
""", [
            *[(f"result (finish (complete (pending, {r}), task))", UNKNOWN)
              for r in ("local", "mount", "expired", "different", "missing")],
            ("handoff next-lookup", display(Some((7, b"alias", True, 0)))),
            ("result (finish (complete (next-lookup, selection), task))", UNKNOWN),
        ])


if __name__ == "__main__":
    unittest.main()
