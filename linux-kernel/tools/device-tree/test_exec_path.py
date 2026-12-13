"""TK-LINUX-EXEC-NAME-001. Fixed byte prefixes and immutable boot rows."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_namespace import BOOT, LIBRARIES, PREPARE, TREE


NAME = b"/bin/busybox"
MEMBER = "ExecMember " + display((5, 2024544, NAME))
BINDING = PREPARE + f"""
binding is linux boot-namespace boot-exec-name ()
select-name is vfs namespace namespace-exec-name
member is vfs namespace namespace-exec-member
name-error is vfs namespace namespace-exec-error
path : List Int is {display(NAME)}
terminated is path append 0
key is (initial, binding)
chosen is select-name (key, Some terminated)
unobserved : Optional List Int is None
"""


class ExecPath(PublishedComparison):
    def compare_names(self, bindings, cases):
        calls, replies = zip(*cases, strict=True)
        body = BINDING + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [BOOT, TREE], "(" + ", ".join(replies) + ")", check_file=True)

    def test_exact_name(self):
        self.compare_names(f"""
other : List Int is {display(b"/bin/Busybox")}
alias : List Int is {display(b"/bin//busybox")}
relative : List Int is {display(b"bin/busybox")}
""", [
            ("binding", display((NAME, 256))), ("chosen", MEMBER),
            ("member chosen", display(Some((5, 2024544, NAME)))),
            ("select-name (key, Some (terminated append 999))", MEMBER),
            ("lookup (initial, (absent, alias))", "LocalObject 5"),
            ("select-name (key, Some (alias append 0))", "UnsupportedExecName"),
            ("select-name (key, Some (relative append 0))", "UnsupportedExecName"),
            ("select-name (key, Some (other append 0))", "UnsupportedExecName"),
        ])

    def test_copy_bound(self):
        self.compare_names("""
empty : List Int is Empty
positions is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 255))
short is positions fold empty { result, i } result append 65
full is short append 65
""", [
            ("select-name (key, unobserved)", "UnknownExecName"),
            ("select-name (key, Some empty)", "UnreadableExecName"),
            ("select-name (key, Some (empty append 0))", "UnsupportedExecName"),
            ("select-name (key, Some path)", "UnreadableExecName"),
            ("select-name (key, Some (path append 256))", "UnknownExecName"),
            ("select-name (key, Some short)", "UnreadableExecName"),
            ("select-name (key, Some (short append 0))", "UnsupportedExecName"),
            ("select-name (key, Some (short append (-1)))", "UnknownExecName"),
            ("select-name (key, Some full)", "LongExecName"),
            ("select-name (key, Some (full append 0))", "LongExecName"),
            ("select-name (key, Some (full append 256))", "LongExecName"),
        ])

    def test_namespace(self):
        self.compare_names(f"""
empty : List Int is Empty
relative : List Int is {display(b"bin/busybox")}
bin : List Int is {display(b"bin")}
app : List Int is {display(b"busybox")}
none : List (Int, Int, List Int, Boolean, Boolean, Int, Int) is Empty
base is none append (12, 12, empty, true, false, 0, 493)
parent is base append (13, 12, bin, true, false, 0, 493)
nested is parent append (14, 13, app, true, false, 0, 493)
delegated is parent append (14, 13, app, true, true, 0, 493)
zero is parent append (14, 13, app, false, false, 0, 493)
renumbered is parent append (14, 13, app, false, false, 77, 493)
""", [
            ("select-name ((initial, (path, 12)), Some terminated)", "UnknownExecName"),
            ("select-name ((initial, (relative, 256)), Some terminated)", "UnknownExecName"),
            *[(f"select-name ((make-tree ({rows}, 255), binding), Some terminated)", "UnknownExecName")
              for rows in ("none", "parent", "nested", "delegated", "zero")],
            ("select-name ((make-tree (renumbered, 255), binding), Some terminated)",
             "ExecMember " + display((14, 77, NAME))),
        ])


if __name__ == "__main__":
    unittest.main()
