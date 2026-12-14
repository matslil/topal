"""TK-X64-EXEC-ADMISSION-001. Pure startup decisions over invented observations."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, TREE


START = f"""
admit is startup lookup program-admit
clear is startup lookup program-clear-limit
caller is Some {display(CALLER)}
other is Some (31, 7, 42, 48, 8, 32768)
missing : Optional (Int, Int, Int, Int, Int, Int) is None
unseen : Optional Boolean is None
path : List Int is {display(LINK)}
copy-name is vfs namespace namespace-program-name
baseline is copy-name (Some (path append 0), startup lookup name-settings ())
request is (caller, Some (path append 0))
normal is (source is caller, pending is Some false, over is unseen)
pending is normal with (pending is Some true)
blocked is pending with (over is Some true)
recovered is pending with (over is Some false)
allowed is admit (request, recovered)
denied is admit (request, blocked)
"""
UNKNOWN = "UnknownAdmission"
CLEARED = display(Some(CALLER))
ADMITTED = "AdmittedName " + display((CALLER, LINK))


def failure(code):
    return "AdmissionError " + display((CALLER, code))


class ProgramAttempt(PublishedComparison):
    def compare_attempt(self, cases, setup="", *, libraries=LIBRARIES, modules=None):
        # Select the VFS module explicitly and check the complete original bytes.
        control = [("baseline name", display(Some(LINK))), ("baseline error", "None")]
        calls, expected = zip(*(control + cases), strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules or [LOOKUP, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_limit(self):
        self.compare_attempt([
            ("admit (request, normal)", ADMITTED),
            ("admit (request, normal with (over is Some true))", ADMITTED),
            ("admit (request, pending)", UNKNOWN),
            ("denied", failure(-11)),
            ("clear denied", "None"),
            ("allowed", ADMITTED),
            ("clear allowed", CLEARED),
            ("clear (admit (request, normal))", CLEARED),
            ("clear (admit (request, pending))", "None"),
        ])

    def test_order(self):
        self.compare_attempt([
            ("unreadable", failure(-14)),
            ("empty-name", failure(-2)),
            ("clear unreadable", "None"),
            ("clear empty-name", "None"),
            ("admit ((caller, Some path), normal with (source is missing))", failure(-14)),
            ("admit ((caller, unknown), blocked)", UNKNOWN),
            ("admit ((caller, Some (path append 256)), blocked)", UNKNOWN),
            ("admit ((missing, Some path), blocked)", UNKNOWN),
            ("denied", failure(-11)),
            ("allowed", ADMITTED),
        ], """
blank : List Int is Empty
unknown : Optional List Int is None
unreadable is admit ((caller, Some path), blocked)
empty-name is admit ((caller, Some (blank append 0)), blocked)
""")

    def test_binding(self):
        changed = []
        for i in range(len(CALLER)):
            fields = list(CALLER)
            fields[i] += 1
            changed.append("Some " + display(tuple(fields)))
        self.compare_attempt([
            (f"admit (request, {state} with (source is {value}))", UNKNOWN)
            for value in [*changed, "missing"] for state in ("blocked", "normal")
        ] + [
            ("admit (request, blocked with (pending is unseen))", UNKNOWN),
            ("clear (admit (request, recovered with (source is other)))", "None"),
            ("allowed", ADMITTED),
        ])


if __name__ == "__main__":
    unittest.main()
