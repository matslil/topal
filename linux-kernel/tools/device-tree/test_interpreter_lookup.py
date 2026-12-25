"""TK-X64-ELF-SEARCH-001. Resolve invented names in a fixed process view."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE, WINDOW, fields, row
from test_path_search import BASE, TREE


BINDINGS = """
select-name is policy elf-interpreter select-interpreter
begin is linux elf64-programs program-table
answer is linux elf64-programs program-read
query is linux elf64-programs interpreter-search
observe is vfs namespace namespace-search-report
choose is linux elf64-programs interpreter-resolve
check is linux elf64-programs interpreter-check
allow is linux elf64-programs interpreter-authorize
image is (8, 41)
no-error : Optional Int is None
"""
UNKNOWN = "UnknownResolution"


def pending(path, facts):
    return "CheckInterpreter " + display((8, 41, path, *facts))


def failed(code):
    return f"InterpreterFailure {code}"


class InterpreterLookup(PublishedComparison):
    def compare_lookup(self, body, expected, *, reader=False):
        modules = [TABLE, SELECTION, FILE, TREE] if reader else [TABLE, SELECTION, TREE]
        self.compare_text(BASE + BINDINGS + body, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          modules, "(" + ", ".join(expected) + ")", check_file=True)

    def test_reader(self):
        # Three requests over a retained, non-executable metadata sample.
        # The answer must carry the original path through both links.
        path = b"/lib64/alias"
        sample = fields(64, 56, 1) + row(3, 120, len(path) + 1) + path + b"\0"
        bindings = []
        data = self.bind_bytes(0, sample, bindings)
        key = (8, 41, path, 5, 64, 365)
        self.compare_lookup(WINDOW + "\n".join(bindings) + f"""
live is state (retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {data})))
a is start image
b is accept (a, window (live, (ref, limit, request a)))
c is accept (b, window (live, (ref, limit, request b)))
d is accept (c, window (live, (ref, limit, request c)))
task is query d
found is choose (d, observe (ready, task))
spelling : List Int is {display(path)}
key is Some (8, 41, spelling, 5, 64, 365)
admitted is allow (found, (key, Some 0))
(task budget, found, check found, admitted, check admitted, allow (found, (key, Some (-13))))
""", ["40", pending(path, key[3:]), display(Some(key)), "ResolvedInterpreter " + display(key),
             "None", failed(-13)], reader=True)

    def named(self, path):
        # One decoded table entry followed by a separate name report.
        bindings = []
        raw = path + b"\0" if path else b"\0\0"
        entry = self.bind_bytes("row", row(3, 120, len(raw)), bindings)
        name = self.bind_bytes("path", raw, bindings)
        return "\n".join(bindings) + f"""
a is begin (image, (64, 56, 1))
b is answer (a, (false, image, 64, 56, Some {entry}, no-error))
d is answer (b, (true, image, 120, {len(raw)}, Some {name}, no-error))
task is query d
report is observe (ready, task)
found is choose (d, report)
"""

    def test_decision(self):
        # A caller cannot reuse a permission decision across main file,
        # version, name, selected file, length or mode changes.
        path = b"/usr/lib/ld"
        self.compare_lookup(self.named(path) + f"""
chosen : List Int is {display(path)}
key is check found
empty-key : Optional (Int, Int, List Int, Int, Int, Int) is None
passed is allow (found, (key, Some 0))
(
  found, passed, allow (passed, (key, Some 0)),
  allow (found, (key, Some (-26))), allow (found, (key, Some (-4095))),
  allow (found, (key, Some (-4096))), allow (found, (key, Some 1)),
  allow (found, (key, no-error)), allow (found, (empty-key, Some 0)),
  allow (found, (Some (9, 41, chosen, 5, 64, 365), Some 0)),
  allow (found, (Some (8, 42, chosen, 5, 64, 365), Some 0)),
  allow (found, (Some (8, 41, lib, 5, 64, 365), Some 0)),
  allow (found, (Some (8, 41, chosen, 6, 64, 365), Some 0)),
  allow (found, (Some (8, 41, chosen, 5, 65, 365), Some 0)),
  allow (found, (Some (8, 41, chosen, 5, 64, 420), Some (-13)))
)
""", [pending(path, (5, 64, 365)), "ResolvedInterpreter " + display((8, 41, path, 5, 64, 365)),
             UNKNOWN, failed(-26), failed(-4095), *([UNKNOWN] * 10)])

    def test_binding(self):
        self.compare_lookup(self.named(b"ld") + """
no-key : Optional (Int, Int, List Int) is None
unselected : Optional (Int, Int, Int) is None
miss is report with (selected is unselected, error is Some (-2))
(
  choose (d, miss), choose (a, report),
  choose (d, report with (origin is no-key)),
  choose (d, report with (origin is Some (7, 41, ld))),
  choose (d, report with (origin is Some (8, 42, ld))),
  choose (d, miss with (origin is Some (8, 41, lib))),
  choose (d, report with (selected is unselected)),
  choose (d, report with (error is Some (-13))),
  choose (d, miss with (error is Some (-5))),
  choose (d, report with (selected is Some (0, 31, 420))),
  choose (d, report with (selected is Some (6, -1, 420))),
  choose (d, report with (selected is Some (6, 31, 4096)))
)
""", [failed(-2), *([UNKNOWN] * 11)])

    def test_terminal(self):
        bindings = []
        entry = self.bind_bytes(0, row(1, 0, 0), bindings)
        self.compare_lookup("\n".join(bindings) + f"""
a is begin (image, (64, 56, 1))
direct is answer (a, (false, image, 64, 56, Some {entry}, no-error))
bad is begin (image, (64, 56, 0))
absent is begin ((8, 0), (64, 56, 1))
empty-report is observe (ready, query direct)
(
  choose (direct, empty-report), choose (bad, observe (ready, query bad)),
  choose (absent, observe (ready, query absent)), choose (a, observe (ready, query a)),
  choose (direct, empty-report with (origin is Some (8, 41, ld))),
  choose (direct, empty-report with (selected is Some (6, 31, 420))),
  choose (bad, empty-report with (error is Some (-2)))
)
""", ["DirectImage (8, 41)", failed(-8), *([UNKNOWN] * 5)])

    def test_empty(self):
        self.compare_lookup(self.named(b"") + """
(
  found, check found,
  choose (d, report with (error is Some (-36))),
  choose (d, report with (selected is Some (5, 64, 365), error is no-error))
)
""", [failed(-13), "None", UNKNOWN, UNKNOWN])

    def test_errors(self):
        # No per-name table changes. Bytes after the first NUL stay inert.
        paths = [b"ld", b"/lib", b"missing", b"ld/", b"/123456789", b"/tmp/file"]
        bindings = []
        entry = self.bind_bytes("row", row(3, 120, 11), bindings)
        bindings += [
            "a is begin (image, (64, 56, 1))",
            f"b is answer (a, (false, image, 64, 56, Some {entry}, no-error))",
            "refused is view ((here, Some names), (blank, rights))",
            "unknown is view ((here, Some names), (blank, blank))",
        ]
        calls = []
        for i, path in enumerate(paths):
            raw = (path + b"\0").ljust(11, b"\0")
            self.assertEqual(len(raw), 11)
            name = self.bind_bytes(i, raw, bindings)
            bindings.append(f"d{i} is answer (b, (true, image, 120, 11, Some {name}, no-error))")
            calls.append(f"choose (d{i}, observe (ready, query d{i}))")
        calls += ["choose (d2, observe (refused, query d2))", "choose (d0, observe (unknown, query d0))"]
        self.compare_lookup("\n".join(bindings) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n",
                            [pending(b"ld", (6, 31, 420)), failed(-13), failed(-2), failed(-20),
                             failed(-36), UNKNOWN, failed(-13), UNKNOWN])

    def test_link_limit(self):
        # Each successive link doubles the previous count plus one.
        # All expansions return to the same directory. Check 40 and 41.
        bindings = []
        previous = "names"
        for name, target in [(b"a", b"."), (b"b", b"a/a"), (b"c", b"b/b"),
                             (b"d", b"c/c"), (b"e", b"d/d")]:
            label = name.decode("ascii")
            bindings += [
                f"letter-{label} : List Int is {display(name)}",
                f"text-{label} : List Int is {display(target)}",
                f"list-{label} is {previous} append (2, letter-{label}, text-{label})",
            ]
            previous = "list-" + label
        bindings.append(f"counted is view ((here, Some {previous}), (rights, blank))")
        exact = b"e/c/a/a/ld"  # 31 + 7 + 1 + 1
        beyond = b"e/c/b///ld"  # 31 + 7 + 3
        self.compare_lookup("\n".join(bindings) + "\n" + self.named(exact) + f"""
longer : List Int is {display(beyond)}
second is answer (b, (true, image, 120, 11, Some (longer append 0), no-error))
(choose (d, observe (counted, task)), choose (second, observe (counted, query second)))
""", [pending(exact, (6, 31, 420)), failed(-40)])


if __name__ == "__main__":
    unittest.main()
