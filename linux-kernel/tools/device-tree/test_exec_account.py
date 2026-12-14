"""TK-X64-EXEC-ACCOUNT-001. One synthetic task and its process count."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, TREE
from test_process_count import CHILD, COUNT, EMPTY, INITIAL, MAX, PARENT, POLICY, chain
from test_program_attempt import ADMITTED, CLEARED, START, UNKNOWN, failure


def observation():
    bindings = [EMPTY]
    name = chain(bindings, "observation", [CHILD, PARENT, INITIAL])
    return "\n".join(bindings + [f"counts is {name}"])


SETUP = START + observation() + """
owner is startup lookup program-account
begin is startup lookup program-begin
query is startup lookup program-count-request
measure is policy process-count process-measure
settle is startup lookup program-settle
state is startup lookup step-account
answer is startup lookup step-admission
task is owner (caller, (9, 1, 3, 10, true))
ordinary is owner (caller, (9, 1, 3, 10, false))
readable is Some (path append 0)
attempt is begin ((task, caller), readable)
checked is query attempt
high is measure (checked, (3, counts))
fits is measure (checked, (4, counts))
incomplete is measure (checked, (3, empty-counts))
full is settle ((task, caller), (attempt, high))
settled is settle ((task, caller), (attempt, fits))
"""


def label(serial):
    return (CALLER, serial, 1, 3, 10, MAX)


def account(serial, pending):
    return "ActiveAccount " + display((CALLER, serial, 1, 3, 10, pending))


class ExecAccount(PublishedComparison):
    def compare_account(self, cases, setup="", *, libraries=POLICY + LIBRARIES, modules=None):
        controls = [("baseline name", display(Some(LINK))), ("baseline error", "None")]
        calls, expected = zip(*(controls + cases), strict=True)
        body = SETUP + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules or [COUNT, LOOKUP, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_request(self):
        self.compare_account([
            ("checked", display(Some(label(9)))),
            ("high over", "Some true"),
            ("fits over", "Some false"),
            ("incomplete over", "None"),
            ("query skip", "None"),
            ("ignored over", "None"),
            ("answer admitted", ADMITTED),
            ("state admitted", account(10, False)),
        ], """
skip is begin ((ordinary, caller), readable)
ignored is measure (query skip, (3, counts))
admitted is settle ((ordinary, caller), (skip, high))
""")

    def test_threshold(self):
        self.compare_account([
            ("answer full", failure(-11)),
            ("state full", account(10, True)),
            ("query again", display(Some(label(10)))),
            ("answer retried", ADMITTED),
            ("state retried", account(11, False)),
            ("clear (answer retried)", CLEARED),
            ("query next-call", "None"),
            ("answer unknown", UNKNOWN),
            ("state unknown", account(10, True)),
        ], """
again is begin ((state full, caller), readable)
fresh is measure (query again, (4, counts))
retried is settle ((state full, caller), (again, fresh))
next-call is begin ((state retried, caller), readable)
unknown is settle ((task, caller), (attempt, incomplete))
""")

    def test_names(self):
        self.compare_account([
            ("query short", "None"),
            ("query zero", "None"),
            ("query unseen-name", "None"),
            ("answer bad", failure(-14)),
            ("state bad", account(10, True)),
            ("answer empty-name", failure(-2)),
            ("state empty-name", account(10, True)),
            ("answer unknown", UNKNOWN),
            ("state unknown", account(10, True)),
        ], """
blank : List Int is Empty
absent-name : Optional List Int is None
short is begin ((task, caller), Some path)
zero is begin ((task, caller), Some (blank append 0))
unseen-name is begin ((task, caller), absent-name)
bad is settle ((task, caller), (short, high))
empty-name is settle ((task, caller), (zero, fits))
unknown is settle ((task, caller), (unseen-name, high))
""")

    def test_stale(self):
        # Even another observation for the same running image must match
        # the pending attempt, account, namespaces and target width.
        changes = [(*CALLER[:3], 48, *CALLER[4:]), 10, 4, 5, 11, 2**31 - 1]
        cases = []
        for i, value in enumerate(changes):
            key = list(label(9))
            key[i] = value
            receipt = f"fits with (checked is Some {display(tuple(key))})"
            step = f"settle ((task, caller), (attempt, {receipt}))"
            cases.append((f"answer ({step})", UNKNOWN))
        self.compare_account(cases + [
            ("answer delayed", UNKNOWN),
            ("state delayed", account(11, True)),
            ("answer settled", ADMITTED),
        ], """
again is begin ((state full, caller), readable)
delayed is settle ((state full, caller), (again, fits))
""")

    def test_displaced(self):
        self.compare_account([
            ("answer changed", UNKNOWN),
            ("state changed", account(9, False)),
            ("answer moved", UNKNOWN),
            ("state moved", account(9, True)),
            ("answer repeated", UNKNOWN),
            ("state repeated", account(10, False)),
            ("answer replaced", UNKNOWN),
            ("state replaced", account(9, True)),
            ("query (begin ((task, missing), readable))", "None"),
        ], """
changed is settle ((ordinary, caller), (attempt, high))
moved is settle ((task, other), (attempt, fits))
repeated is settle ((state settled, caller), (attempt, high))
wrong is begin ((task, other), readable)
replaced is settle ((task, caller), (wrong, fits))
""")

    def test_invalid(self):
        self.compare_account([
            ("owner (caller, (0, 1, 3, 10, true))", "NoAccount"),
            ("owner (caller, (9, 0, 3, 10, true))", "NoAccount"),
            ("owner (caller, (9, 1, 0, 10, true))", "NoAccount"),
            ("owner (caller, (9, 1, 3, -1, true))", "NoAccount"),
            ("unavailable", "NoAccount"),
            ("query (begin ((unavailable, caller), readable))", "None"),
            ("answer result", UNKNOWN),
            ("state result", "NoAccount"),
        ], """
unavailable is owner (missing, (9, 1, 3, 10, true))
result is settle ((unavailable, caller), (attempt, fits))
""")


if __name__ == "__main__":
    unittest.main()
