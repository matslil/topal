"""TK-VFS-OPEN-RESTART-001. Resume an invented open on its original view."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_namespace import TREE


NAMESPACE = f"""
empty : List Int is Empty
disk : List Int is {display(b"disk")}
usr : List Int is {display(b"usr")}
lib : List Int is {display(b"lib")}
ld : List Int is {display(b"ld")}
jump : List Int is {display(b"jump")}
slash is empty append 47
rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
root-row is rows append (1, 1, empty, true, false, 0, 493)
mounts is root-row append (7, 1, disk, true, true, 0, 493) append (8, 1, usr, true, true, 0, 493)
entries is mounts append (9, 1, lib, true, false, 0, 493) append (10, 9, ld, false, false, 5, 420)
tree is vfs namespace namespace-tree (entries, 255)
view is vfs namespace namespace-link-view (tree, Some (8, slash concat usr, jump, 9, slash concat lib))
home is vfs namespace cwd-root tree
absent : Optional Int is None
ignored is (descriptor is absent, object is absent)
"""
VIEW = NAMESPACE + """
base is (current is true, descriptor is absent)
request is vfs namespace namespace-linked-request
begin is vfs namespace namespace-begin-linked
ready is vfs namespace namespace-prepare-linked
resolve is vfs namespace namespace-finish-linked
handoff is vfs namespace namespace-open-delegation
resume is vfs namespace namespace-resume-open
target is vfs namespace namespace-linked-target
access is vfs namespace namespace-access
opening is vfs namespace namespace-opening
metadata is vfs namespace namespace-file-metadata
remaining is vfs namespace namespace-linked-remaining
"""
START = """
q is request ((path append 0, 4096), Some (false, false, false, follow))
started is begin ((home, q), (Some 5, base))
prepared is ready (started, (ignored, view))
pending is resolve (prepared, budget)
"""
UNAVAILABLE = "WalkResult UnavailableTree"


def request_literal(fields):
    owner, suffix, *intent = fields
    path = "empty" + "".join(f" append {byte}" for byte in suffix.value)
    return f"({owner}, Some ({path}), {', '.join(map(display, intent))})"


class OpenRestart(PublishedComparison):
    show_stages = True

    def observe(self, path, follow, budget, setup, observations):
        body = VIEW + f"""
path : List Int is {display(path)}
follow is {display(follow)}
budget is {budget}
""" + START + setup
        calls, expected = zip(*observations)
        body += "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, VFS_LIBRARY, [TREE], "(" + ", ".join(expected) + ")",
                          check_file=True)

    def test_chain(self):
        first = (7, Some(b"alias//ld"), 5, False, False, False, 2)
        second = (7, Some(b"jump//ld"), 5, False, False, False, 1)
        last = (8, Some(b"bin//ld"), 5, False, False, False, 0)
        self.observe(b"/disk/alias//ld", False, 2, f"""
tail is (slash concat slash) concat ld
other : List Int is {display(b"/usr/bin")}
reply is Some ({request_literal(first)}, jump, tail)
local is resume (pending, reply)
crossed is resume (local, Some ({request_literal(second)}, other, tail))
exhausted is resume (crossed, Some ({request_literal(last)}, other, tail))
final is resume (pending, Some ({request_literal(first)}, other, empty))
""", [
            ("handoff pending", display(Some(first))),
            ("handoff local", display(Some(second))),
            ("handoff crossed", display(Some(last))),
            ("remaining crossed", "0"),
            ("access (target (resume (local, reply)), true)", UNAVAILABLE),
            ("access (target exhausted, true)", UNAVAILABLE),
            ("access (target final, true)", UNAVAILABLE),
        ])

    def test_root(self):
        self.observe(b"/disk/alias", True, 1, f"""
prior is {request_literal((7, Some(b"alias"), 5, False, False, True, 1))}
file : List Int is {display(b"/lib/ld")}
missing : List Int is {display(b"//missing")}
again is resume (pending, Some (prior, file, empty))
local is target again
at-root is resume (pending, Some (prior, slash, empty))
other is resume (pending, Some (prior, slash concat usr, empty))
trailing is resume (pending, Some (prior, file concat slash, empty))
unknown is resume (pending, Some (prior, missing, empty))
""", [
            ("opening (access (local, true))", "Some 5"),
            ("metadata (access (local, true))", "Some (10, false, 5, 420, 1)"),
            ("access (local, false)", "InconsistentOpen"),
            ("remaining again", "0"),
            ("opening (access (target at-root, true))", "Some 5"),
            ("handoff other", "Some (8, None, 5, false, false, true, 0)"),
            ("access (target trailing, true)", "WalkResult NotDirectory"),
            ("access (target unknown, true)", "WalkResult MissingName"),
        ])

    def test_shared_budget(self):
        self.observe(b"/disk/sh", True, 2, f"""
name : List Int is {display(b"/usr/jump/ld")}
prior is {request_literal((7, Some(b"sh"), 5, False, False, True, 2))}
short is {request_literal((7, Some(b"sh"), 5, False, False, True, 1))}
ok is resume (pending, Some (prior, name, empty))
limited is resume (resolve (prepared, 1), Some (short, name, empty))
""", [
            ("metadata (access (target ok, true))", "Some (10, false, 5, 420, 1)"),
            ("remaining ok", "0"),
            ("access (target limited, true)", "WalkResult LinkLimit"),
            ("remaining limited", "0"),
        ])

    def test_inconsistent(self):
        prior = (7, Some(b"a//ld"), 5, False, False, True, 1)
        changed = (8, Some(b"b//ld"), 6, True, True, False, 2)
        calls = []
        for i, value in enumerate(changed):
            stale = request_literal((*prior[:i], value, *prior[i + 1:]))
            calls.append(f"resume (pending, Some ({stale}, slash, tail))")
        for text, tail in [("empty", "tail"), ("bad", "tail"), ("high", "tail"),
                           ("slash", "ld"), ("slash", "slash concat ld"),
                           ("slash", "slash concat usr"), ("slash", "long")]:
            calls.append(f"resume (pending, Some (prior, {text}, {tail}))")
        calls.extend(["resume (pending, nothing)", "resume (done, reply)"])
        self.observe(b"/disk/a//ld", True, 1, f"""
prior is {request_literal(prior)}
bad is slash append 0
high is slash append 256
tail is (slash concat slash) concat ld
long is slash concat path
nothing : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), List Int, List Int) is None
reply is Some (prior, slash, tail)
done is resume (pending, reply)
""", [(f"access (target ({call}), true)", UNAVAILABLE) for call in calls])

    def test_intent(self):
        self.observe(b"/disk/sh", True, 2, f"""
key : List Int is {display(b"sh")}
missing : Optional List Int is None
other : List Int is {display(b"/usr/sub")}
q-write is request ((path append 0, 4096), Some (true, false, false, true))
q-dir is request ((path append 0, 4096), Some (false, true, true, true))
q-mount is request (((slash concat disk) append 0, 4096), Some (false, false, false, true))
writing is begin ((home, q-write), (Some 5, base))
reading is begin ((home, q-dir), (Some 5, base))
listing is begin ((home, q-mount), (Some 5, base))
w is resolve (ready (writing, (ignored, view)), 2)
d is resolve (ready (reading, (ignored, view)), 2)
m is resolve (ready (listing, (ignored, view)), 2)
rejected is resume (w, Some ((7, Some key, 5, true, false, true, 2), other, empty))
mounted is resume (m, Some ((7, missing, 5, false, false, true, 2), other, empty))
accepted is resume (d, Some ((7, Some key, 5, false, true, true, 2), other, empty))
""", [
            ("handoff w", display(Some((7, Some(b"sh"), 5, True, False, True, 2)))),
            ("handoff m", "Some (7, None, 5, false, false, true, 2)"),
            ("access (target rejected, true)", UNAVAILABLE),
            ("access (target mounted, true)", UNAVAILABLE),
            ("handoff accepted", display(Some((8, Some(b"sub"), 5, False, True, True, 1)))),
        ])


if __name__ == "__main__":
    unittest.main()
