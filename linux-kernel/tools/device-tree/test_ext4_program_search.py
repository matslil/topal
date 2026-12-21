"""TK-EXT4-PROGRAM-SEARCH-001. Load invented directory and inode records."""

import unittest

from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_ext4_blocks import USED, marked
from test_ext4_component_continue import FILE, FOLDER, ROOT
from test_ext4_component_load import PAGE
from test_ext4_follow import NAMES
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE
from test_ext4_path_stat import StatComparison
from test_ext4_stat_follow import version
from test_path_search import BASE
from test_program_open import failure


ADMIT = f"""
caller is Some {display(CALLER)}
unseen : Optional Boolean is None
normal is (source is caller, pending is Some false, over is unseen)
admitted is startup lookup program-admit ((caller, Some (spelling append 0)), normal)
task is startup lookup program-admitted-search (admitted, caller)
"""
START = """
first-walk is vfs namespace namespace-begin-search (ready, (task origin, task budget))
"""
WALK = """
requested is vfs namespace namespace-search-request pending
open-search is filesystems ext4 program-search-begin
query is filesystems ext4 component-request
phase is filesystems ext4 component-phase
accept is filesystems ext4 program-search-return
descend is filesystems ext4 program-search-descend
observe is filesystems ext4 program-search-failure
no-grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
stable is (no-grant, true)
root-grant is Some (q, root-id)
initial is open-search ((entry, requested), (root-grant, budget))
mask is (waiting is false, delivered is Some (facts, 15, 3072, 1024, bitmap))
""" + PAGE
FINISH = """
resolved is vfs namespace namespace-fail-search (pending, decision)
result is vfs namespace namespace-end-search (resolved, task)
"""
MAIN = """
target is startup lookup program-finish-search ((admitted, caller), result)
permission is startup lookup program-check (target, caller)
absent : Optional Int is None
refuse is (checked is permission, status is Some (-13), description is absent)
opening is startup lookup program-complete ((target, caller), refuse)
"""


class ProgramSearchComparison(StatComparison):
    libraries = LIBRARIES
    sources = [LOOKUP, TREE]
    namespace = BASE
    operations = "load is filesystems ext4 program-search-load\n"

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + self.libraries, [*modules, *self.sources],
                             answer, check_file=check_file)

    def compare_search(self, path, cases, extra, *, block=ONE, stop=18, left=40,
                       start=ADMIT, pending="pending is first-walk\n", resolve=FINISH,
                       finish=MAIN, file_id=FILE, walk=WALK):
        setup = (self.bind("spelling", b"/tmp/" + path) + self.bind("path", path)
                 + self.bind_block("first", block) + self.namespace + start + START + pending + f"""
q is (7, path, true, {left})
budget is (15, {stop}, 1024)
root-id is {display(ROOT)}
folder-id is {display(FOLDER)}
file-id is {display(file_id)}
""" + walk + self.operations + extra + resolve + finish)
        self.root_entry(cases, bits=MEMBERS, prefix=marked(USED | {27, 30}), extra=setup)


def rejected(code):
    return [
        ("result selected", "None"),
        ("result error", display(Some(code))),
        ("permission", "None"),
        ("opening", failure(code)),
    ]


class Ext4ProgramSearch(ProgramSearchComparison):
    def test_request(self):
        requests = [
            "nothing",
            "Some (no-origin, 40, q)",
            "Some (Some (0, 7, spelling), 40, q)",
            "Some (Some (31, 0, spelling), 40, q)",
            "Some (Some (31, 7, blank), 40, q)",
            "Some (Some (31, 7, spelling append 0), 40, q)",
            "Some (Some (31, 7, spelling append 256), 40, q)",
            "Some (task origin, 39, q)",
        ]
        self.compare_search(b"lost", [
            ("query (load initial)", plan(15, 3)),
            *[(f"query (load (open-search ((entry, {key}), (root-grant, budget))))", "None")
              for key in requests],
            ("query (load wrong-root)", "None"),
            ("query (load changed)", "None"),
            ("query (load unfollowed)", "None"),
            ("result error", "None"),
        ], """
nothing : Optional (Optional (Int, Int, List Int), Int, (Int, List Int, Boolean, Int)) is None
no-origin : Optional (Int, Int, List Int) is None
other is (7, path, false, 40)
wrong-root is open-search ((entry, requested), (Some (q, folder-id), budget))
changed is open-search ((entry, requested), (Some (other, root-id), budget))
unfollowed is open-search ((entry, Some (task origin, 40, other)), (Some (other, root-id), budget))
decision is observe (wrong-root, stable)
""")

    def test_missing(self):
        path = b"lost/child"
        request = (Some((31, 7, b"/tmp/" + path)), 40, (7, path, True, 40))
        self.compare_search(path, [
            ("query (load initial)", plan(15, 3)),
            ("query (load mapped)", plan(16, 25)),
            ("decision request", display(Some(request))),
            ("decision missing", "true"),
            *rejected(-2),
            ("phase (load cancelled)", "ComponentCancelled"),
            ("phase (load stale)", "ComponentUnavailable"),
            *[(f"unreported{i} request", "None") for i in range(5)],
        ], """
decision is observe (searched, stable)
cancelled is accept (filesystems ext4 program-search-cancel mapped, page)
stale is accept (mapped, mask)
unreported0 is observe (mapped, stable)
unreported1 is observe (cancelled, stable)
unreported2 is observe (stale, stable)
unreported3 is observe (searched, (no-grant, false))
unreported4 is observe (searched, (Some root-id, true))
""")

    def test_obstruction(self):
        self.compare_search(b"bin//shell/", [
            ("query (load child)", plan(18, 3)),
            ("query (load wrong)", "None"),
            ("decision not-directory", "true"),
            *rejected(-20),
        ], self.child() + """
wrong is descend (done, Some (q, root-id))
decision is observe (complete, stable)
""", stop=21)

    def test_exhaustion(self):
        # Forty conventional replies consume the initial allowance. The last
        # decision must come from the directory and checked short link.
        replies = """
turns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 40))
resume is vfs namespace namespace-resume-search
pending is turns fold first-walk { state, i } resume (state, Some ((7, path, true, 40 - i), path, blank))
"""
        self.compare_search(b"sh", [
            ("decision request", display(Some((Some((31, 7, b"/tmp/sh")), 40, (7, b"sh", True, 0))))),
            ("decision exhausted", "true"),
            ("unknown request", "None"),
            ("stale request", "None"),
            ("unstable request", "None"),
            *rejected(-40),
        ], self.bind("link-data", link_inode(b"sh")) + f"""
link-id is {display(version(b"sh"))}
linked is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
decision is observe (linked, (Some link-id, true))
unknown is observe (linked, stable)
stale is observe (linked, (Some file-id, true))
unstable is observe (linked, (Some link-id, false))
""", left=0, pending=replies, block=NAMES)


if __name__ == "__main__":
    unittest.main()
