"""TK-VFS-PROCESS-IMAGE-001. Process observations and descriptor data only."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_descriptors import DROP, LIBRARIES, MARKED, MODULES, ONE, SETUP, TABLE
from test_exec_vectors import ROUTE, VALUES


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


if __name__ == "__main__":
    unittest.main()
