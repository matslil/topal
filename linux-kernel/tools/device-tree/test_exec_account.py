"""TK-X64-EXEC-ACCOUNT-001. One synthetic task and its process count."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, TREE
from test_namespace import BOOT
from test_path_search import BASE, SNAPSHOT
from test_process_count import CHILD, COUNT, EMPTY, INITIAL, MAX, PARENT, POLICY, chain
from test_program_attempt import ADMITTED, CLEARED, DECIDE, START, UNKNOWN, failure
from test_program_open import APPROVED, UNCONFIRMED, failure as open_error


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
accept is startup lookup program-result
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
            ("accept (admitted, (state admitted, caller))", ADMITTED),
            ("state admitted", account(10, False)),
        ], """
skip is begin ((ordinary, caller), readable)
ignored is measure (query skip, (3, counts))
admitted is settle ((ordinary, caller), (skip, high))
""")

    def test_threshold(self):
        self.compare_account([
            ("accept (full, (state full, caller))", failure(-11)),
            ("state full", account(10, True)),
            ("query again", display(Some(label(10)))),
            ("accept (retried, (state retried, caller))", ADMITTED),
            ("state retried", account(11, False)),
            ("clear (accept (retried, (state retried, caller)))", CLEARED),
            ("query next-call", "None"),
            ("accept (unknown, (state unknown, caller))", UNKNOWN),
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
            ("accept (bad, (state bad, caller))", failure(-14)),
            ("state bad", account(10, True)),
            ("accept (empty-name, (state empty-name, caller))", failure(-2)),
            ("state empty-name", account(10, True)),
            ("accept (unknown, (state unknown, caller))", UNKNOWN),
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
        cases, bindings = [], []
        for i, value in enumerate(changes):
            key = list(label(9))
            key[i] = value
            receipt = f"fits with (checked is Some {display(tuple(key))})"
            step = f"settle ((task, caller), (attempt, {receipt}))"
            bindings.append(f"stale{i} is {step}")
            cases.append((f"accept (stale{i}, (state stale{i}, caller))", UNKNOWN))
            cases.append((f"state stale{i}", account(10, True)))
        self.compare_account(cases + [
            ("accept (delayed, (state delayed, caller))", UNKNOWN),
            ("state delayed", account(11, True)),
            ("accept (settled, (state settled, caller))", ADMITTED),
        ], "\n".join(bindings) + """
again is begin ((state full, caller), readable)
delayed is settle ((state full, caller), (again, fits))
""")

    def test_displaced(self):
        self.compare_account([
            ("accept (changed, (state changed, caller))", UNKNOWN),
            ("state changed", account(9, False)),
            ("accept (moved, (state moved, caller))", UNKNOWN),
            ("state moved", account(9, True)),
            ("accept (repeated, (state repeated, caller))", UNKNOWN),
            ("state repeated", account(10, False)),
            ("accept (replaced, (state replaced, caller))", UNKNOWN),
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
            ("accept (result, (state result, caller))", UNKNOWN),
            ("state result", "NoAccount"),
        ], """
unavailable is owner (missing, (9, 1, 3, 10, true))
result is settle ((unavailable, caller), (attempt, fits))
""")

    def test_adoption(self):
        self.compare_account([
            ("accept (settled, (task, caller))", UNKNOWN),
            ("accept (settled, (state settled, other))", UNKNOWN),
            ("accept (settled, (state settled, missing))", UNKNOWN),
            ("accept (settled, (state full, caller))", UNKNOWN),
            ("accept (full, (state settled, caller))", UNKNOWN),
            ("accept (full, (state full, caller))", failure(-11)),
            ("accept (settled, (state later, caller))", UNKNOWN),
            ("accept (later, (state later, caller))", ADMITTED),
        ], """
again is begin ((state settled, caller), readable)
later is settle ((state settled, caller), (again, high))
""")

    def test_permission(self):
        self.compare_account([
            ("query again", "None"),
            ("finish ((located, caller), refuse)", open_error(-13)),
            ("state later", account(11, False)),
            ("finish ((retry, caller), grant)", APPROVED),
            ("finish ((stale, caller), grant)", UNCONFIRMED),
            ("finish ((blocked-target, caller), grant)", open_error(-11)),
        ], BASE + SNAPSHOT + DECIDE + """
accepted is accept (settled, (state settled, caller))
located is find (accepted, (clear accepted, listing))
failed is accept (full, (state full, caller))
blocked-target is find (failed, (clear failed, listing))
again is begin ((state settled, caller), readable)
later is settle ((state settled, caller), (again, high))
current-result is accept (later, (state later, caller))
retry is find (current-result, (clear current-result, listing))
earlier is accept (settled, (state later, caller))
stale is find (earlier, (clear earlier, listing))
refuse is (checked is confirm (located, caller), status is Some (-13), description is absent)
grant is (checked is confirm (retry, caller), status is Some 0, description is Some 41)
""")

    def test_boot(self):
        # The boot member is only an invented name, size and mode.
        member = b"/bin/busybox"
        size = 2024544
        key = (CALLER, member, 5, size, 493, 41)
        self.compare_account([
            ("running", CLEARED),
            ("query initial-call", display(Some(label(9)))),
            ("state initial-step", account(10, False)),
            ("finish ((not-found, running), grant)", open_error(-2)),
            ("query again", "None"),
            ("state later", account(11, False)),
            ("selection opened", display(Some(key))),
            ("query (begin ((state later, wrong-source), readable))", "None"),
            ("accept (later, (state later, wrong-source))", UNKNOWN),
        ], DECIDE + f"""
objects is linux boot-namespace boot-objects
member : List Int is {display(member)}
other-name : List Int is {display(b"/bin/other")}
rights : List Int is {display([3, 4, 6])}
none : List (Int, List Int, List Int) is Empty
blank : List Int is Empty
boot is (rows is objects ({size}, true), limit is 255, cwd is Some 3, links is Some none, allowed is rights, denied is blank)
image is vfs descriptors slots-running-image
source is vfs descriptors slots-executable
running is source (image (caller, Some (8, false, 32768, 493, 1)))
wrong-source is source (image (caller, Some (8, false, 1, 493, 1)))
current is owner (running, (9, 1, 3, 10, true))
initial-call is begin ((current, running), Some (other-name append 0))
observation is measure (query initial-call, (4, counts))
initial-step is settle ((current, running), (initial-call, observation))
initial-result is accept (initial-step, (state initial-step, running))
not-found is find (initial-result, (clear initial-result, boot))
again is begin ((state initial-step, running), Some (member append 0))
later is settle ((state initial-step, running), (again, high))
result is accept (later, (state later, running))
target is find (result, (clear result, boot))
grant is (checked is confirm (target, running), status is Some 0, description is Some 41)
opened is finish ((target, running), grant)
""", libraries=LINUX_LIBRARY + POLICY + LIBRARIES,
            modules=[BOOT, COUNT, LOOKUP, TREE.with_name("descriptors.t"), TREE])


if __name__ == "__main__":
    unittest.main()
