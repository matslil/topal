"""TK-X64-EXEC-OPEN-001. Invented search, file and permission decisions."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, SEARCH, START, TREE


CHECK = (CALLER, LINK, 5, 64, 365)
KEY = (*CHECK, 41)
UNCONFIRMED = "UnknownProgramOpen"
APPROVED = "ApprovedProgram " + display(KEY)
QUERIES = """
check is startup lookup program-check
authorize is startup lookup program-open
selection is startup lookup program-key
request is (choose (current, answer), caller)
key is check request
absent : Optional Int is None
no-check : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int) is None
allow is (checked is key, status is Some 0, description is Some 41)
refuse is (checked is key, status is Some (-13), description is absent)
opening is authorize (request, allow)
"""
RESOLVED = """
choose is startup lookup program-target
current is (spelled, caller)
origin is Some (31, 7, prefix)
no-file : Optional (Int, Int, Int) is None
no-error : Optional Int is None
answer is (origin is origin, selected is Some (5, 64, 365), error is no-error)
"""
PENDING = START + RESOLVED + QUERIES


def failure(code):
    return "ProgramOpenError " + display((CALLER, code))


class ProgramOpen(PublishedComparison):
    def compare_open(self, cases, setup="", *, source=PENDING):
        calls, expected = zip(*cases, strict=True)
        body = source + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [LOOKUP, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_search(self):
        self.compare_open([
            ("key", display(Some(CHECK))),
            ("opening", APPROVED),
            ("selection opening", display(Some(KEY))),
            ("authorize (request, refuse)", failure(-13)),
            ("selection (authorize (request, refuse))", "None"),
        ], source=START + SEARCH + QUERIES)

    def test_outcome(self):
        edits = ["checked is no-check", "status is absent", "description is absent",
                 "description is Some 0", "description is Some (-1)", "status is Some (-13)"]
        errors = [f"status is Some ({i})" for i in [1, 0, -4096]]
        self.compare_open([
            (f"authorize (request, allow with ({edit}))", UNCONFIRMED) for edit in edits
        ] + [
            (f"authorize (request, refuse with ({edit}))", UNCONFIRMED) for edit in errors
        ] + [
            ("authorize (request, refuse with (status is Some (-26)))", failure(-26)),
            ("authorize (request, refuse with (status is Some (-4095)))", failure(-4095)),
            ("opening", APPROVED),
        ])

    def test_caller(self):
        cases = []
        for i in range(len(CALLER)):
            changed = list(CALLER)
            changed[i] += 1
            cases.append((f"check (target, Some {display(tuple(changed))})", "None"))
        self.compare_open(cases + [
            ("check (target, missing)", "None"),
            ("authorize ((target, missing), allow)", UNCONFIRMED),
            ("authorize ((target, other), refuse)", UNCONFIRMED),
            ("authorize ((target, other), allow)", UNCONFIRMED),
            ("opening", APPROVED),
        ], """
target is choose (current, answer)
missing : Optional (Int, Int, Int, Int, Int, Int) is None
other is Some (31, 7, 42, 48, 8, 32768)
""")

    def test_binding(self):
        other = (31, 7, 42, 48, 8, 32768)
        changed = [(other, LINK, 5, 64, 365), (CALLER, b"/usr/lib/ld", 5, 64, 365),
                   (CALLER, LINK, 6, 64, 365), (CALLER, LINK, 5, 63, 365),
                   (CALLER, LINK, 5, 64, 420)]
        cases = []
        for source, path, obj, size, mode in changed:
            spelling = "prefix" if path == LINK else "direct"
            for reply in ["allow", "refuse"]:
                edit = f"checked is Some ({display(source)}, {spelling}, {obj}, {size}, {mode})"
                cases.append((f"authorize (request, {reply} with ({edit}))", UNCONFIRMED))
        self.compare_open(cases + [("opening", APPROVED)],
                          f"direct : List Int is {display(b'/usr/lib/ld')}\n")

    def test_unavailable(self):
        self.compare_open([
            ("check failed", "None"),
            ("check unknown", "None"),
            ("authorize (failed, allow)", UNCONFIRMED),
            ("authorize (unknown, allow)", UNCONFIRMED),
            ("authorize (failed, refuse)", UNCONFIRMED),
            ("selection (authorize (unknown, refuse))", "None"),
            ("opening", APPROVED),
        ], """
failed is (choose (current, answer with (selected is no-file, error is Some (-2))), caller)
unknown is (choose (current, answer with (selected is no-file)), caller)
""")


if __name__ == "__main__":
    unittest.main()
