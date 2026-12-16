"""TK-VFS-PROCESS-IMAGE-001 and TK-LINUX-PROC-IMAGE-001 on fixed observations."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_descriptors import DROP, LIBRARIES, MARKED, MODULES, ONE, SETUP, TABLE
from test_exec_vectors import ROUTE, VALUES
from test_namespace import BOOT, TREE
from test_proc_links import CALLER, EXE, TASK
from test_process_observations import POLICY, PROJECTION
from test_readlink import WORDS


OWNER = """
admit is vfs descriptors slots-running-image
visible is vfs descriptors slots-executable
propose is vfs descriptors slots-prepare-replacement
expected is vfs descriptors slots-replacement-releases
resolve is vfs descriptors slots-finish-replacement
after is vfs descriptors slots-result-image
filter-plan is vfs descriptors slots-result-plan
startup is vfs descriptors slots-confirm-startup
"""
MEMBER = """
active is Some (31, 7, 42, 42, 5, 2024544)
member is Some (5, false, 2024544, 493, 1)
initial is admit (active, member)
"""
REPLACE = """
proposal is propose (initial, (saved, decision good))
authority is Some (31, 7, 5, 2024544, 8)
absent : Optional (Int, Int, Int, Int, Int) is None
applied is resolve ((initial, saved), (proposal, closed, authority))
"""
ORIGINAL = display(Some((31, 7, 42, 42, 5, 2024544)))
LOOKUP = TASK + f"""
admit is vfs descriptors slots-running-image
running is vfs descriptors slots-executable
lookup is vfs namespace namespace-lookup
facts is vfs namespace namespace-metadata
image-link is linux boot-namespace boot-proc-image-link
member-name : List Int is {display(EXE)}
file is facts (system, lookup (system, (absent, member-name)))
original is admit (Some (31, 7, 42, 42, 5, 2024544), file)
read is begin (open-name, (4096, size 4096, 40))
request is (selected, handoff read)
approved is Some (31, 7, 7, 9, 42, 42, true)
"""


class ProcessImage(PublishedComparison):
    def test_selection(self):
        self.compare_text(OWNER + MEMBER + """
missing : Optional (Int, Int, Int, Int, Int, Int) is None
absent : Optional (Int, Boolean, Int, Int, Int) is None
(
  visible initial, visible (admit (missing, member)), visible (admit (active, absent)),
  visible (admit (active, Some (5, true, 2024544, 493, 1))),
  visible (admit (active, Some (6, false, 2024544, 493, 1))),
  visible (admit (active, Some (5, false, 2024543, 493, 1))),
  visible (admit (Some (31, 7, 0, 42, 5, 2024544), member)),
  visible (admit (Some (31, 7, 42, 0, 5, 2024544), member)),
  visible (admit (Some (31, 7, 42, 42, 5, 0), Some (5, false, 0, 493, 1)))
)
""", VFS_LIBRARY, [TABLE], "(" + ORIGINAL + ", None" * 8 + ")", check_file=True)

    def compare_replacement(self, bindings, cases):
        calls, replies = zip(*cases, strict=True)
        setup = VALUES + ROUTE + SETUP + ONE + OWNER + MEMBER + REPLACE
        body = setup + bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, MODULES, "(" + ", ".join(replies) + ")", check_file=True)

    def test_copy_and_retry(self):
        self.compare_replacement("""
failed is propose (initial, (saved, decision bad))
kept is resolve ((initial, saved), (failed, none-seen, absent))
still is after kept
original is table (filter-plan kept)
retry is propose (still, (original, decision good))
updated is resolve ((still, original), (retry, closed, authority))
""", [
            ("expected failed", "Empty"), ("answer (filter-plan kept)", "ImageRetained"),
            ("visible still", ORIGINAL), ("drops (filter-plan kept)", "Empty"),
            ("entry (original, 0)", MARKED), ("expected retry", DROP),
            ("answer (filter-plan updated)", "ImageReplaced"),
            ("entry (table (filter-plan updated), 0)", "None"),
            ("drops (filter-plan updated)", DROP), ("visible (after updated)", "None"),
            ("visible (startup (after updated, (31, 8, true)))",
             display(Some((31, 8, 42, 42, 5, 2024544)))),
        ])

    def test_owner_decision(self):
        decisions = [
            "absent", "Some (32, 7, 5, 2024544, 8)", "Some (31, 8, 5, 2024544, 9)",
            "Some (31, 7, 6, 2024544, 8)", "Some (31, 7, 5, 2024545, 8)",
            "Some (31, 7, 5, 2024544, 7)",
        ]
        cases = [
            (f"answer (filter-plan (resolve ((initial, saved), (proposal, closed, {receipt}))))",
             "OwnerMismatch")
            for receipt in decisions
        ]
        self.compare_replacement("""
declined is resolve ((initial, saved), (proposal, closed, absent))
wrong-release is resolve ((initial, saved), (proposal, none-seen, authority))
changed is resolve ((initial, base), (proposal, closed, authority))
unconfirmed is propose (initial, (saved, decision unknown))
incomplete is resolve ((initial, saved), (unconfirmed, closed, authority))
""", cases + [
            ("visible (after declined)", ORIGINAL),
            ("entry (table (filter-plan declined), 0)", MARKED),
            ("drops (filter-plan declined)", "Empty"),
            ("answer (filter-plan wrong-release)", "OwnerMismatch"),
            ("answer (filter-plan changed)", "OwnerMismatch"),
            ("entry (table (filter-plan changed), 0)", "None"),
            ("answer (filter-plan incomplete)", "OwnerMismatch"),
            ("answer (filter-plan applied)", "ImageReplaced"),
        ])

    def test_startup(self):
        self.compare_replacement("""
consumed is after applied
current is table (filter-plan applied)
early is propose (consumed, (current, decision good))
another is resolve ((consumed, current), (early, none-seen, Some (31, 8, 5, 2024544, 9)))
late is startup (consumed, (31, 7, true))
foreign is startup (late, (32, 8, true))
failed is startup (foreign, (31, 8, false))
again is startup (failed, (31, 8, true))
replay is resolve ((again, saved), (proposal, closed, authority))
""", [
            ("visible consumed", "None"), ("expected early", "Empty"),
            ("answer (filter-plan another)", "OwnerMismatch"),
            ("visible late", "None"), ("visible foreign", "None"),
            ("visible (startup (foreign, (31, 8, true)))",
             display(Some((31, 8, 42, 42, 5, 2024544)))),
            ("visible failed", "None"), ("visible again", "None"),
            ("answer (filter-plan replay)", "OwnerMismatch"),
            ("visible (after replay)", "None"),
            ("visible (startup (initial, (31, 7, false)))", ORIGINAL),
        ])

    def test_three_generations(self):
        # The same empty table and executable recur. A former proposal
        # must fail even with a valid decision for the latest generation.
        self.compare_replacement("""
second is startup (after applied, (31, 8, true))
clean is table (filter-plan applied)
next is propose (second, (clean, decision good))
third-plan is resolve ((second, clean), (next, none-seen, Some (31, 8, 5, 2024544, 9)))
third is startup (after third-plan, (31, 9, true))
same is table (filter-plan third-plan)
last is Some (31, 9, 5, 2024544, 10)
expired is resolve ((third, same), (next, none-seen, last))
fresh is propose (third, (same, decision good))
reused is admit (Some (32, 9, 42, 42, 5, 2024544), member)
lost is resolve ((reused, same), (fresh, none-seen, Some (32, 9, 5, 2024544, 10)))
fourth-plan is resolve ((third, same), (fresh, none-seen, last))
fourth is startup (after fourth-plan, (31, 10, true))
""", [
            ("visible second", display(Some((31, 8, 42, 42, 5, 2024544)))),
            ("visible third", display(Some((31, 9, 42, 42, 5, 2024544)))),
            ("answer (filter-plan expired)", "OwnerMismatch"),
            ("visible (after expired)", display(Some((31, 9, 42, 42, 5, 2024544)))),
            ("answer (filter-plan lost)", "OwnerMismatch"),
            ("visible (after lost)", display(Some((32, 9, 42, 42, 5, 2024544)))),
            ("answer (filter-plan fourth-plan)", "ImageReplaced"),
            ("drops (filter-plan fourth-plan)", "Empty"),
            ("visible fourth", display(Some((31, 10, 42, 42, 5, 2024544)))),
        ])

    def compare_link(self, bindings, expected):
        self.compare_text(LOOKUP + bindings, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [BOOT, PROJECTION, WORDS, TABLE, TREE], display(expected), check_file=True)

    def test_image_read(self):
        # The access receipt identifies the task but cannot name a file.
        self.compare_link("""
image is running original
report is image-link (request, (image, approved))
result is resume (read, report)
done is finish (result, (permit, Some member-name, false))
other is admit (Some (31, 7, 42, 42, 55, 2024544), file)
(
  file, payload (result, permit), number (done, codes),
  image-link (request, (running other, approved)),
  image-link ((first-task, handoff read), (image, approved))
)
""", (Some((5, False, 2024544, 493, 1)), Some(EXE), Some(12), None, None))

    def test_access_identity(self):
        self.compare_link("""
image is running original
(
  image-link (request, (image, no-image)),
  image-link (request, (image, Some (32, 7, 7, 9, 42, 42, true))),
  image-link (request, (image, Some (31, 6, 7, 9, 42, 42, true))),
  image-link (request, (image, Some (31, 7, 6, 9, 42, 42, true))),
  image-link (request, (image, Some (31, 7, 7, 8, 42, 42, true))),
  image-link (request, (image, Some (31, 7, 7, 9, 1, 42, true))),
  image-link (request, (image, Some (31, 7, 7, 9, 42, 1, true))),
  image-link (request, (image, Some (31, 7, 7, 9, 42, 42, false))),
  image-link (request, (image, approved))
)
""", (None,) * 8 + (Some(((7, b"self/exe", 40, 4096), 1, None, Some((5, 2024544, 4096)))),))

    def test_no_identity_fallback(self):
        # A missing image or access decision must not turn an executable
        # request into an ordinary identity read or a traversal error.
        self.compare_text(CALLER + """
resolve is linux boot-namespace boot-proc-image-link
image is Some (31, 7, 42, 42, 5, 2024544)
absent : Optional (Int, Int, Int, Int, Int, Int) is None
allow is Some (31, 7, 7, 9, 42, 42, true)
deny is Some (31, 7, 7, 9, 42, 42, false)
self is Some (7, self-key, 40, 4)
spent is Some (7, exe-key, 0, 4)
(
  resolve ((selected, self), (absent, allow)),
  resolve ((selected, self), (image, deny)),
  resolve ((selected, spent), (image, no-image)),
  resolve ((selected, spent), (image, allow)),
  answer (selected, (self, no-image))
)
""", LINUX_LIBRARY + POLICY, [BOOT, PROJECTION],
                          display((None, None, None, None, Some(((7, b"self", 40, 4), 0, Some(b"42"), None)))),
                          check_file=True)

    def test_replacement_read(self):
        # Keep the mount, PID and immutable file fixed across replacement.
        self.compare_link("""
propose is vfs descriptors slots-prepare-replacement
resolve is vfs descriptors slots-finish-replacement
after is vfs descriptors slots-result-image
startup is vfs descriptors slots-confirm-startup
table is vfs descriptors slots-empty 16
no-ref : Optional (Int, Int) is None
seen is vfs descriptors slots-report no-ref
plan is propose (original, (table, Some true))
applied is resolve ((original, table), (plan, seen, Some (31, 7, 5, 2024544, 8)))
waiting is after applied
updated is startup (waiting, (31, 8, true))
failed is startup (waiting, (31, 8, false))
next is Some (31, 8, 7, 9, 42, 42, true)
prior is image-link (request, (running original, approved))
current is image-link (request, (running updated, next))
(
  payload (resume (read, prior), permit),
  image-link (request, (running waiting, approved)),
  image-link (request, (running waiting, next)),
  image-link (request, (running failed, next)),
  image-link (request, (running updated, approved)),
  payload (resume (read, current), permit)
)
""", (Some(EXE), None, None, None, None, Some(EXE)))


if __name__ == "__main__":
    unittest.main()
