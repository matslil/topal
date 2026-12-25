"""TK-X64-EXEC-ADMISSION-001. Pure startup decisions over invented observations."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, TREE
from test_namespace import BOOT
from test_path_search import BASE, SNAPSHOT
from test_program_open import APPROVED, CHECK, KEY, UNCONFIRMED, failure as open_error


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
DECIDE = """
find is startup lookup program-resolve
confirm is startup lookup program-check
finish is startup lookup program-complete
selection is startup lookup program-key
absent : Optional Int is None
"""
LOCAL = BASE + SNAPSHOT + DECIDE + """
located is find (allowed, (caller, listing))
check is confirm (located, caller)
grant is (checked is check, status is Some 0, description is Some 41)
refuse is (checked is check, status is Some (-13), description is absent)
opening is finish ((located, caller), grant)
"""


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

    def test_local(self):
        self.compare_attempt([
            ("clear allowed", CLEARED),
            ("check", display(Some(CHECK))),
            ("opening", APPROVED),
            ("selection opening", display(Some(KEY))),
            ("finish ((located, caller), refuse)", open_error(-13)),
            ("confirm (relative, caller)", display(Some((CALLER, b"ld", 6, 31, 420)))),
            ("finish ((relative, caller), grant)", UNCONFIRMED),
            ("finish ((direct, caller), grant)", UNCONFIRMED),
            ("finish ((direct, caller), refuse)", UNCONFIRMED),
        ], LOCAL + f"""
direct-name : List Int is {display(b"/usr/lib/ld")}
relative is find (admit ((caller, Some (ld append 0)), normal), (caller, listing))
direct is find (admit ((caller, Some (direct-name append 0)), normal), (caller, listing))
""")

    def test_early(self):
        self.compare_attempt([
            ("confirm (failed, caller)", "None"),
            ("finish ((failed, caller), grant)", open_error(-14)),
            ("finish ((failed, other), refuse)", UNCONFIRMED),
            ("finish ((empty, caller), grant)", open_error(-2)),
            ("finish ((again, caller), refuse)", open_error(-11)),
            ("finish ((again, missing), grant)", UNCONFIRMED),
            ("finish ((again, other), grant)", UNCONFIRMED),
            ("finish ((unknown, caller), refuse)", UNCONFIRMED),
            ("opening", APPROVED),
        ], LOCAL + """
inactive is (missing, listing with (rows is rows))
failed is find (admit ((caller, Some path), blocked), inactive)
empty is find (admit ((caller, Some (blank append 0)), blocked), inactive)
again is find (denied, inactive)
unknown is find (admit (request, pending), (caller, listing))
""")

    def test_lookup(self):
        self.compare_attempt([
            ("clear allowed", CLEARED),
            ("confirm (lost, caller)", "None"),
            ("finish ((lost, caller), grant)", open_error(-2)),
            ("finish ((lost, other), grant)", UNCONFIRMED),
            ("finish ((forbidden, caller), grant)", open_error(-13)),
            ("finish ((long, caller), grant)", open_error(-36)),
            ("finish ((wrong, caller), grant)", open_error(-20)),
            ("finish ((delegated, caller), refuse)", UNCONFIRMED),
            ("opening", APPROVED),
        ], LOCAL + f"""
too-long : List Int is {display(b"123456789")}
under-file : List Int is {display(b"ld/bin")}
outside : List Int is {display(b"/tmp/bin")}
lost is find (allowed, (caller, listing with (links is Some none)))
forbidden is find (allowed, (caller, listing with (allowed is blank, denied is blank append 1)))
long is find (admit ((caller, Some (too-long append 0)), normal), (caller, listing))
wrong is find (admit ((caller, Some (under-file append 0)), normal), (caller, listing))
delegated is find (admit ((caller, Some (outside append 0)), normal), (caller, listing))
""")

    def test_stale(self):
        self.compare_attempt([
            ("finish ((no-update, caller), grant)", UNCONFIRMED),
            ("finish ((moved, caller), refuse)", UNCONFIRMED),
            ("finish ((bad-cwd, caller), grant)", UNCONFIRMED),
            ("finish ((located, missing), grant)", UNCONFIRMED),
            ("finish ((located, other), refuse)", UNCONFIRMED),
            ("finish ((located, other), grant)", UNCONFIRMED),
            ("opening", APPROVED),
        ], LOCAL + """
no-update is find (allowed, (missing, listing))
moved is find (allowed, (other, listing))
bad-cwd is find (allowed, (caller, listing with (cwd is Some 5)))
""")

    def test_boot(self):
        # The boot module supplies names and metadata. No file is loaded.
        member = b"/bin/busybox"
        size = 2024544
        key = (CALLER, member, 5, size, 493, 41)
        self.compare_attempt([
            ("selection opened", display(Some(key))),
            ("clear admitted", CLEARED),
            ("finish ((failure, caller), grant)", open_error(-2)),
            ("clear away", CLEARED),
            ("finish ((left, caller), grant)", UNCONFIRMED),
        ], DECIDE + f"""
objects is linux boot-namespace boot-objects
member : List Int is {display(member)}
other-name : List Int is {display(b"/bin/other")}
delegated : List Int is {display(b"/tmp/other")}
rights : List Int is {display([3, 4, 6])}
none : List (Int, List Int, List Int) is Empty
blank : List Int is Empty
boot is (rows is objects ({size}, true), limit is 255, cwd is Some 3, links is Some none, allowed is rights, denied is blank)
admitted is admit ((caller, Some (member append 0)), normal)
away is admit ((caller, Some (other-name append 0)), recovered)
target is find (admitted, (caller, boot))
failure is find (away, (caller, boot))
left is find (admit ((caller, Some (delegated append 0)), normal), (caller, boot))
grant is (checked is confirm (target, caller), status is Some 0, description is Some 41)
opened is finish ((target, caller), grant)
""", libraries=LINUX_LIBRARY + LIBRARIES, modules=[BOOT, LOOKUP, TREE])


if __name__ == "__main__":
    unittest.main()
