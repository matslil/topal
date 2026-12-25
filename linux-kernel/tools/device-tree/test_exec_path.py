"""TK-LINUX-EXEC-NAME-001 and TK-X64-EXEC-REQUEST-001 on fixed observations."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_descriptors import DROP, LIBRARIES as EXEC_LIBRARIES, MARKED, MODULES, ONE, SETUP
from test_exec_vectors import ROUTE, VALUES, layout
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
IDENTITY = (31, 7, 42, 42, 5, 2024544)
FILENAME = display(Some((0x7FFF40 - 0x7FF800, NAME.ljust(16, b"\0"))))
REQUEST = BINDING + VALUES + ROUTE + """
admit is vfs descriptors slots-running-image
visible is vfs descriptors slots-executable
facts is vfs namespace namespace-metadata
file is facts (initial, lookup (initial, (absent, path)))
process is admit (Some (31, 7, 42, 42, 5, 2024544), file)
active is visible process
codes is linux exec-layout exec-name-errors ()
submit is linux exec-layout plan-exec
plan is linux exec-layout exec-plan
field is linux exec-layout exec-filename
offer is linux exec-layout exec-decision
target is (59, active, name-error (chosen, codes), member chosen, binding)
"""


class ExecPath(PublishedComparison):
    def compare_request(self, bindings, cases):
        calls, replies = zip(*cases, strict=True)
        body = REQUEST + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, EXEC_LIBRARIES, [BOOT, *MODULES, TREE],
                          "(" + ", ".join(replies) + ")", check_file=True)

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

    def test_execution_filename(self):
        # The canonical name stays separate from argv[0] and envp.
        self.compare_request(f"""
first-name : List Int is {display(b"sh")}
command is rows append (first-name, end)
argv is Some (command append blank, end)
variable : List Int is {display(b"A=1")}
envp is Some (rows append (variable, end), end)
request is submit (target, (argv, envp))
blank-name is submit (target, (single, null))
""", [
            ("active", display(Some(IDENTITY))),
            ("plan request", layout([b"sh", b""], [b"A=1"])),
            ("field request", FILENAME), ("offer request", display(Some((IDENTITY, True)))),
            ("plan blank-name", layout([b""], [])), ("field blank-name", FILENAME),
            ("offer blank-name", display(Some((IDENTITY, True)))),
        ])

    def test_error_order(self):
        # A known name error precedes the unusable vector pair. Missing
        # observations never become program errors or descriptor proposals.
        self.compare_request("""
positions is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 256))
full is positions fold empty { result, i } result append 65
excess is select-name (key, Some full)
short is select-name (key, Some path)
wrong is select-name (key, Some (empty append 0))
unknown is select-name (key, unobserved)
too-long is submit ((59, active, name-error (excess, codes), member excess, binding), (null, null))
faulted is submit ((59, active, name-error (short, codes), member short, binding), (zero, null))
missing-name is submit ((59, active, name-error (wrong, codes), member wrong, binding), (null, null))
no-copy is submit ((59, active, name-error (unknown, codes), member unknown, binding), (null, null))
bad-vector is submit (target, (zero, null))
incomplete is submit (target, (single, Some (one, missing)))
""", [
            ("plan too-long", "ExecError -36"), ("plan faulted", "ExecError -14"),
            ("plan missing-name", "ExecError -2"), ("field missing-name", "None"),
            ("offer missing-name", display(Some((IDENTITY, False)))),
            ("plan no-copy", "MissingCopyEvidence"), ("offer no-copy", "None"),
            ("plan bad-vector", "ExecError -22"), ("field bad-vector", "None"),
            ("offer bad-vector", display(Some((IDENTITY, False)))),
            ("plan incomplete", "MissingCopyEvidence"), ("offer incomplete", "None"),
        ])

    def test_inconsistent_target(self):
        # The file number and size, name and active observation must all agree.
        bad = [
            "lost, absent, present", "active, Some (-2), present",
            "active, Some (-1), no-member", "active, absent, no-member",
            "active, absent, Some (6, 2024544, path)", "active, absent, Some (5, 2024543, path)",
            "active, absent, Some (5, 2024544, alias)", "active, absent, Some (5, 2024544, empty)",
            "active, absent, Some (5, 2024544, terminated)", "active, absent, Some (5, 2024544, long)",
            "Some (31, 7, 42, 0, 5, 2024544), absent, present",
        ]
        self.compare_request(f"""
lost : Optional (Int, Int, Int, Int, Int, Int) is None
no-member : Optional (Int, Int, List Int) is None
present is member chosen
alias : List Int is {display(b"/bin//busybox")}
long : List Int is {display(b"/bin/busyboxxxxx")}
args is (single, null)
""", [
            (f"plan (submit ((59, {case}, binding), args))", "MissingCopyEvidence")
            for case in bad
        ] + [
            ("plan (submit ((59, active, absent, present, (path, 12)), args))", "MissingCopyEvidence"),
            ("plan (submit (target, args))", layout([b""], [])),
        ])

    def test_selector(self):
        self.compare_request("""
present is member chosen
args is (single, null)
other is submit ((60, active, Some (-2), present, binding), args)
alias is submit ((4294967355, active, absent, present, binding), args)
""", [
            ("plan other", "OtherOperation"), ("field other", "None"), ("offer other", "None"),
            ("plan alias", layout([b""], [])), ("field alias", FILENAME),
            ("plan (submit ((1073741883, active, absent, present, binding), args))", "OtherOperation"),
            ("plan (submit (((-1), active, absent, present, binding), args))", "MissingCopyEvidence"),
            (f"plan (submit (({1 << 64}, active, absent, present, binding), args))", "MissingCopyEvidence"),
        ])

    def test_copy_and_commit(self):
        self.compare_request(SETUP + ONE + """
stage is vfs descriptors slots-prepare-exec
resolve is vfs descriptors slots-finish-replacement
expected is vfs descriptors slots-replacement-releases
after is vfs descriptors slots-result-image
filter-plan is vfs descriptors slots-result-plan
startup is vfs descriptors slots-confirm-startup
current is (process, saved)
refusal is select-name (key, Some path)
failed is submit ((59, active, name-error (refusal, codes), member refusal, binding), (single, null))
retaining is stage (current, offer failed)
no-authority : Optional (Int, Int, Int, Int, Int) is None
retained is resolve (current, (retaining, none-seen, no-authority))
still is after retained
prior is table (filter-plan retained)
request is submit (target, (single, null))
retry is stage ((still, prior), offer request)
authority is Some (31, 7, 5, 2024544, 8)
applied is resolve ((still, prior), (retry, closed, authority))
running is startup (after applied, (31, 8, true))
stale is stage ((running, saved), offer request)
different is admit (Some (32, 7, 42, 42, 5, 2024544), file)
reused is stage ((different, saved), offer request)
unconfirmed is submit (target, (single, Some (one, missing)))
unverified is stage (current, offer unconfirmed)
""", [
            ("plan failed", "ExecError -14"), ("expected retaining", "Empty"),
            ("answer (filter-plan retained)", "ImageRetained"), ("visible still", display(Some(IDENTITY))),
            ("entry (prior, 0)", MARKED), ("expected retry", DROP),
            ("answer (filter-plan applied)", "ImageReplaced"),
            ("entry (table (filter-plan applied), 0)", "None"),
            ("visible running", display(Some((31, 8, 42, 42, 5, 2024544)))),
            ("expected stale", "Empty"), ("expected reused", "Empty"),
            ("expected unverified", "Empty"),
            ("answer (filter-plan (resolve (current, (unverified, none-seen, no-authority))))", "OwnerMismatch"),
        ])


if __name__ == "__main__":
    unittest.main()
