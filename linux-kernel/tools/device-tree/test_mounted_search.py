"""TK-VFS-FILE-SEARCH-001. Name selection on fixed directory and link data."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_path_search import BASE, TREE


LOOKUP = """
begin is vfs namespace namespace-begin-search
handoff is vfs namespace namespace-search-delegation
resume is vfs namespace namespace-resume-search
finish is vfs namespace namespace-end-search
origin is Some (31, 7, spelling)
task is (origin is origin, budget is limit, denied is -13, missing is -2, not-directory is -20, too-long is -36, loop-code is -40, directory is -13)
pending is begin (ready, (origin, limit))
prior is (7, suffix, true, limit)
slash is blank append 47
tail is (slash concat slash) concat ld
result is fn (report : Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)) -> (Optional (Int, Int, Int), Optional Int)
  (report selected, report error)
"""
UNKNOWN = "(None, None)"
FOUND = "(Some (5, 64, 365), None)"
FAILURE = """
request is vfs namespace namespace-search-request
failed is vfs namespace namespace-fail-search
missing is (request is request pending, missing is true, not-directory is false, exhausted is false)
required is missing with (missing is false, not-directory is true)
exhausted is missing with (missing is false, exhausted is true)
"""


class MountComparison(PublishedComparison):
    show_stages = True
    modules = (TREE,)

    def observe(self, path, budget, setup, cases):
        body = BASE + f"""
suffix : List Int is {display(path)}
spelling : List Int is {display(b"/tmp/" + path)}
limit is {budget}
""" + LOOKUP + setup
        calls, expected = zip(*cases, strict=True)
        body += "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, VFS_LIBRARY, self.modules, "(" + ", ".join(expected) + ")",
                          check_file=True)


class MountedSearch(MountComparison):
    def test_failure(self):
        # A zero allowance still admits a non-link lookup.
        self.observe(b"a//ld", 0, FAILURE + """
absent is failed (pending, missing)
obstructed is failed (pending, required)
looped is failed (pending, exhausted)
answer is finish (absent, task)
no-key : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
""", [
            ("request pending", display(Some((Some((31, 7, b"/tmp/a//ld")), 0, (7, b"a//ld", True, 0))))),
            ("answer origin", display(Some((31, 7, b"/tmp/a//ld")))),
            ("result answer", "(None, Some -2)"),
            ("result (finish (obstructed, task))", "(None, Some -20)"),
            ("result (finish (looped, task))", "(None, Some -40)"),
            ("result (finish (obstructed, task with (not-directory is -99)))", "(None, Some -99)"),
            ("request absent", "None"),
            ("handoff looped", "None"),
            ("result (finish (failed (absent, missing), task))", UNKNOWN),
            ("result (finish (absent, task with (budget is 1)))", UNKNOWN),
            *[(f"result (finish (failed (pending, missing with ({change})), task))", UNKNOWN)
              for change in ("request is no-key", "missing is false", "exhausted is true",
                             "not-directory is true", "not-directory is true, exhausted is true",
                             "missing is false, not-directory is true, exhausted is true")],
        ])

    def test_failure_binding(self):
        # A mounted link consumes the first expansion. The original
        # name and budget still distinguish lookups of the same suffix.
        changed = [
            "(Some (32, 7, spelling), 2, next)", "(Some (31, 8, spelling), 2, next)",
            "(Some (31, 7, ld), 2, next)", "(origin, 1, next)", "(absent, 2, next)",
            "(origin, 2, (8, ld, true, 1))", "(origin, 2, (7, suffix, true, 1))",
            "(origin, 2, (7, ld, false, 1))", "(origin, 2, (7, ld, true, 2))",
        ]
        self.observe(b"alias", 2, FAILURE + """
absent : Optional (Int, Int, List Int) is None
next is (7, ld, true, 1)
linked is resume (pending, Some (prior, ld, blank))
updated is missing with (request is request linked)
answer is finish (failed (linked, updated), task)
local is begin (ready, (Some (31, 7, ld), limit))
""", [
            ("request linked", display(Some((Some((31, 7, b"/tmp/alias")), 2, (7, b"ld", True, 1))))),
            ("answer origin", display(Some((31, 7, b"/tmp/alias")))),
            ("result answer", "(None, Some -2)"),
            ("result (finish (failed (linked, missing), task))", UNKNOWN),
            ("result (finish (failed (pending, exhausted), task))", UNKNOWN),
            ("request local", "None"),
            *[(f"result (finish (failed (linked, missing with (request is Some {key})), task))", UNKNOWN)
              for key in changed],
        ])

    def test_return(self):
        # A local link consumes the last expansion after two mounted links.
        self.observe(b"a//ld", 3, """
first-reply is Some (prior, alias, tail)
local is resume (pending, first-reply)
second is (7, alias concat tail, true, 2)
absolute is slash concat lib64
chosen is resume (local, Some (second, absolute, tail))
final is finish (chosen, task)
""", [
            ("handoff pending", display(Some((7, b"a//ld", True, 3)))),
            ("handoff local", display(Some((7, b"alias//ld", True, 2)))),
            ("handoff chosen", "None"),
            ("final origin", display(Some((31, 7, b"/tmp/a//ld")))),
            ("result final", FOUND),
            ("result (finish (pending, task))", UNKNOWN),
            ("result (finish (resume (local, first-reply), task))", UNKNOWN),
            ("handoff (resume (local, first-reply))", "None"),
            ("handoff (resume (chosen, first-reply))", "None"),
        ])

    def test_rights(self):
        # The mount is searchable. The next local directory is not.
        self.observe(b"ld", 1, f"""
path : List Int is {display(b"/usr/lib/ld")}
allow : List Int is {display([1, 7])}
deny is blank append 3
restricted is view ((here, Some names), (allow, deny))
unknown is view ((here, Some names), (allow, blank))
conflict is view ((here, Some names), (rights, deny))
reply is Some (prior, path, blank)
blocked is begin (restricted, (origin, limit))
missing is begin (unknown, (origin, limit))
both is begin (conflict, (origin, limit))
""", [
            ("handoff blocked", display(Some((7, b"ld", True, 1)))),
            ("result (finish (resume (blocked, reply), task))", "(None, Some -13)"),
            ("result (finish (resume (missing, reply), task))", UNKNOWN),
            ("result (finish (resume (both, reply), task))", UNKNOWN),
            ("result (finish (resume (pending, reply), task))", FOUND),
        ])

    def test_budget(self):
        self.observe(b"ld", 2, f"""
path : List Int is {display(b"/lib64/alias")}
reply is Some (prior, path, blank)
none-left is begin (ready, (origin, 0))
bad is resume (none-left, Some ((7, suffix, true, 0), ld, blank))
unresolved is resume (pending, Some (prior, slash concat tmp, blank))
""", [
            ("result (finish (resume (pending, reply), task))", "(None, Some -40)"),
            ("result (finish (unresolved, task))", "(None, Some -13)"),
            ("handoff bad", "None"),
            ("result (finish (bad, task with (budget is 0)))", UNKNOWN),
        ])

    def test_binding(self):
        self.observe(b"a//ld", 2, """
absolute is slash concat lib64
chosen is resume (pending, Some (prior, absolute, tail))
stale is Some ((7, suffix, false, 2), absolute, tail)
short is Some (prior, absolute, slash concat ld)
other is Some ((8, suffix, true, 2), absolute, tail)
invalid is Some (prior, absolute append 0, tail)
absent : Optional ((Int, List Int, Boolean, Int), List Int, List Int) is None
""", [
            ("result (finish (chosen, task))", FOUND),
            *[(f"result (finish (resume (pending, {r}), task))", UNKNOWN)
              for r in ("stale", "short", "other", "invalid", "absent")],
            *[(f"result (finish (chosen, task with ({change})))", UNKNOWN)
              for change in ("budget is 1", "origin is Some (32, 7, spelling)",
                             "origin is Some (31, 8, spelling)", "origin is Some (31, 7, ld)")],
        ])


if __name__ == "__main__":
    unittest.main()
