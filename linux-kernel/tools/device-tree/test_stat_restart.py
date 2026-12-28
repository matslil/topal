"""TK-VFS-STAT-RESTART-001. Resume a metadata lookup in a fixed namespace."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_namespace import TREE
from test_open_restart import NAMESPACE


START = """
no-file : Optional (Int, Boolean, Int, Int, Int) is None
begin is vfs namespace namespace-begin-linked-stat
prepare is vfs namespace namespace-prepare-linked-stat
resolve is vfs namespace namespace-finish-linked-stat
resume is vfs namespace namespace-resume-stat
handoff is vfs namespace namespace-stat-delegation
see is vfs namespace namespace-stat-observation
options is Some (absent, false, true, true, follow)
started is begin ((home, Some (path append 0), 4096), options)
prepared is prepare (started, (ignored, no-file, view))
pending is resolve (prepared, budget)
prior is (7, suffix, follow, budget)
"""


class StatRestart(PublishedComparison):
    show_stages = True

    def observe(self, suffix, follow, budget, setup, observations):
        body = NAMESPACE + f"""
suffix : List Int is {display(suffix)}
path is ((slash concat disk) concat slash) concat suffix
follow is {display(follow)}
budget is {budget}
""" + START + setup
        calls, expected = zip(*observations)
        body += "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, VFS_LIBRARY, [TREE], "(" + ", ".join(expected) + ")",
                          check_file=True)

    def test_chain(self):
        self.observe(b"a//ld", False, 2, f"""
tail is (slash concat slash) concat ld
other : List Int is {display(b"//usr/bin")}
reply is Some (prior, jump, tail)
local is resume (pending, reply)
second is (7, jump concat tail, false, 1)
crossed is resume (local, Some (second, other, tail))
""", [
            ("handoff pending", display(Some((7, b"a//ld", False, 2)))),
            ("handoff local", display(Some((7, b"jump//ld", False, 1)))),
            ("handoff crossed", display(Some((8, b"bin//ld", False, 0)))),
            ("see (resume (local, reply))", "StatUnavailable"),
            ("see (resume (pending, Some (prior, other, empty)))", "StatUnavailable"),
        ])

    def test_root(self):
        self.observe(b"a", True, 1, f"""
file : List Int is {display(b"/lib/ld")}
missing : List Int is {display(b"//missing")}
found is resume (pending, Some (prior, file, empty))
mounted is resume (pending, Some (prior, slash concat usr, empty))
""", [
            ("found", "ObservedStat (StatValues (10, false, 5, 420, 1), 0)"),
            ("see (resume (pending, Some (prior, slash, empty)))", "StatValues (1, true, 0, 493, 5)"),
            ("see mounted", "StatLookup ExternalDirectory 8"),
            ("handoff mounted", "None"),
            ("see (resume (pending, Some (prior, file concat slash, empty)))", "StatLookup NotDirectory"),
            ("see (resume (pending, Some (prior, missing, empty)))", "StatLookup MissingName"),
            ("see (resume (found, Some (prior, slash, empty)))", "StatUnavailable"),
        ])

    def test_shared_budget(self):
        self.observe(b"sh", True, 2, f"""
name : List Int is {display(b"/usr/jump/ld")}
one is resolve (prepared, 1)
zero is resolve (prepared, 0)
""", [
            ("resume (pending, Some (prior, name, empty))", "ObservedStat (StatValues (10, false, 5, 420, 1), 0)"),
            ("resume (one, Some ((7, suffix, true, 1), name, empty))", "ObservedStat (StatLookup LinkLimit, 0)"),
            ("see (resume (zero, Some ((7, suffix, true, 0), name, empty)))", "StatUnavailable"),
        ])

    def test_inconsistent(self):
        replies = ["nothing"]
        for stale in ("8, suffix, true, 1", "7, jump, true, 1",
                      "7, suffix, false, 1", "7, suffix, true, 2"):
            replies.append(f"Some (({stale}), slash, tail)")
        for text, tail in [("empty", "tail"), ("bad", "tail"), ("high", "tail"),
                           ("slash", "ld"), ("slash", "slash concat ld"),
                           ("slash", "slash concat usr"), ("slash", "suffix")]:
            replies.append(f"Some (prior, {text}, {tail})")
        self.observe(b"a//ld", True, 1, """
tail is (slash concat slash) concat ld
bad is slash append 0
high is slash append 256
nothing : Optional ((Int, List Int, Boolean, Int), List Int, List Int) is None
""", [(f"see (resume (pending, {r}))", "StatUnavailable") for r in replies])


if __name__ == "__main__":
    unittest.main()
