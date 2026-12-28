"""TK-X64-EXEC-MOUNT-001. Compare startup choices over invented file facts."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_immutable_file import FILE
from test_path_search import BASE
from test_program_attempt import DECIDE, START
from test_program_open import UNCONFIRMED, failure as open_error
from test_search_member import BACKING


SUBMITTED = b"/tmp/sh"
CHECK = (CALLER, SUBMITTED, 101, 5, 0o755)


def mounted_source(backing, destination):
    return START + BASE + DECIDE + f"""
submitted : List Int is {display(SUBMITTED)}
sh : List Int is {display(b"sh")}
linked-name : List Int is {display(destination)}
admitted is admit ((caller, Some (submitted append 0)), normal)
start-search is startup lookup program-admitted-search
end-search is startup lookup program-finish-search
task is start-search (admitted, caller)
first-walk is vfs namespace namespace-begin-search (ready, (task origin, task budget))
next-walk is vfs namespace namespace-resume-search (first-walk, Some ((7, sh, true, 40), linked-name, blank))
prior is (7, linked-name, true, 39)
backing is {display(backing)}
seen is Some (prior, 8, backing, (10, 11, 1024, 2), (0, 0, 0, 0, 0, 0))
member is vfs immutable-file range-pin-member (seen, Some (task origin, prior, 8, backing, 101))
choice is vfs immutable-file range-member-choice member
chosen is vfs namespace namespace-select-search (next-walk, choice)
answer is vfs namespace namespace-end-search (chosen, task)
target is end-search ((admitted, caller), answer)
check is confirm (target, caller)
grant is (checked is check, status is Some 0, description is Some 41)
refuse is (checked is check, status is Some (-13), description is absent)
opening is finish ((target, caller), grant)
"""


MOUNTED = mounted_source(BACKING, b"ld")


class ProgramMount(PublishedComparison):
    show_stages = True

    def compare_mount(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = MOUNTED + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [LOOKUP, FILE, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_choice(self):
        self.compare_mount([
            ("clear admitted", display(Some(CALLER))),
            ("vfs namespace namespace-search-delegation first-walk", display(Some((7, b"sh", True, 40)))),
            ("vfs namespace namespace-search-delegation next-walk", display(Some((7, b"ld", True, 39)))),
            ("check", display(Some(CHECK))),
            ("selection opening", display(Some((*CHECK, 41)))),
            ("finish ((target, caller), refuse)", open_error(-13)),
        ])

    def test_identity(self):
        bindings, cases = [], []
        for i in range(len(CALLER)):
            changed = (*CALLER[:i], CALLER[i] + 1, *CALLER[i + 1:])
            stale = display(Some(changed))
            bindings.append(f"changed{i} is start-search (admitted, {stale})")
            cases.extend([
                (f"changed{i} origin", "None"),
                (f"confirm (end-search ((admitted, {stale}), answer), caller)", "None"),
            ])
        self.compare_mount(cases + [
            ("confirm (end-search ((admitted, missing), answer), caller)", "None"),
            ("confirm (end-search ((allowed, caller), answer), caller)", "None"),
            ("finish ((target, other), grant)", UNCONFIRMED),
            ("finish ((target, caller), renamed)", UNCONFIRMED),
            ("finish ((target, caller), inode)", UNCONFIRMED),
        ], "\n".join(bindings) + f"""
renamed is grant with (checked is Some ({display(CALLER)}, ld, 101, 5, 493))
inode is grant with (checked is Some ({display(CALLER)}, submitted, 13, 5, 493))
""")

    def test_order(self):
        self.compare_mount([
            ("denied-request origin", "None"),
            ("confirm (again, caller)", "None"),
            ("finish ((again, caller), grant)", open_error(-11)),
            ("finish ((again, other), grant)", UNCONFIRMED),
            ("finish ((failed, caller), refuse)", open_error(-14)),
            ("finish ((unresolved, caller), grant)", UNCONFIRMED),
        ], """
denied-request is start-search (denied, caller)
again is end-search ((denied, caller), answer)
unreadable is admit ((caller, Some submitted), blocked)
failed is end-search ((unreadable, caller), answer)
partial is vfs namespace namespace-end-search (next-walk, task)
unresolved is end-search ((admitted, caller), partial)
""")


if __name__ == "__main__":
    unittest.main()
