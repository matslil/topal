"""TK-VFS-PROGRAM-IMAGE-001. All process and file references are fixture data."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_image import DESCRIPTORS, SLOTS, SOURCE, TARGET


ORIGINAL = Some(SOURCE)
NEW = Some((31, 8, 42, 42, 8, 32768))
KEY = (SOURCE, *TARGET, 8)
DROP = [(0, 1, 1, True)]
MARKED = Some((0, 1, 1, True))
BASE = f"original is {display(ORIGINAL)}\n" + SLOTS + """
offer is vfs descriptors slots-prepare-program
releases is vfs descriptors slots-program-releases
finish is vfs descriptors slots-finish-program
confirm is vfs descriptors slots-confirm-startup
transition is vfs descriptors slots-startup-transition
notes is vfs descriptors slots-note
ref is vfs descriptors slots-reference
drops is vfs descriptors slots-releases
closed is notes (unchanged, (0, ref (saved, 0), Some true))
unknown : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
"""
COMMIT = f"""
key is {display(Some(KEY))}
change is offer ((initial, saved), key)
current is (initial, saved)
applied is finish (current, (change, closed, key))
waiting is after applied
filtered is plan applied
running is confirm (waiting, (31, 8, true))
"""


class ExecCommit(PublishedComparison):
    def compare_cases(self, calls, expected, setup="", *, source=BASE + COMMIT):
        body = source + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, VFS_LIBRARY, [DESCRIPTORS], expected, check_file=True)

    def test_replace(self):
        expected = ("(" + display(ORIGINAL) + ", " + display(DROP)
                    + ", ImageReplaced, " + display(DROP)
                    + ", None, None, None, " + display(NEW) + ")")
        self.compare_cases([
            "visible initial", "releases change", "answer filtered", "drops filtered",
            "entry (table filtered, 0)", "visible waiting", "transition waiting", "visible running",
        ], expected)

    def test_prepare(self):
        changed = (31, 7, 42, 43, 5, 2024544)
        bad = [(changed, *TARGET, 8), (SOURCE, 0, 41, 32768, 8),
               (SOURCE, 8, 0, 32768, 8), (SOURCE, 8, 41, 0, 8),
               (SOURCE, *TARGET, 7), (SOURCE, *TARGET, 0)]
        calls = [f"releases (offer (current, {display(Some(item))}))" for item in bad]
        self.compare_cases(calls + ["releases (offer (current, unknown))", "releases change"],
                           "(" + "Empty, " * (len(calls) + 1) + display(DROP) + ")")

    def test_approval(self):
        changed = (31, 7, 42, 43, 5, 2024544)
        bad = [(changed, *TARGET, 8), (SOURCE, 9, 41, 32768, 8),
               (SOURCE, 8, 44, 32768, 8), (SOURCE, 8, 41, 32767, 8),
               (SOURCE, *TARGET, 9)]
        calls = [f"answer (plan (finish (current, (change, closed, {display(Some(item))}))))"
                 for item in bad]
        self.compare_cases(calls + ["answer (plan (finish (current, (change, closed, unknown))))",
                                    "answer filtered"],
                           "(" + "OwnerMismatch, " * (len(calls) + 1) + "ImageReplaced)")

    def test_preserve(self):
        self.compare_cases([
            "visible (after refused)", "entry (table kept, 0)", "drops kept",
            "visible (after lost)", "entry (table (plan lost), 0)", "drops (plan lost)",
            "visible running",
        ], display((ORIGINAL, MARKED, [], ORIGINAL, MARKED, [], NEW)), """
refused is finish (current, (change, closed, unknown))
kept is plan refused
lost is finish (current, (change, unchanged, key))
""")

    def test_changed(self):
        self.compare_cases([
            "answer (plan stale)", "drops (plan stale)", "visible (after stale)",
            "answer (plan replaced)", "drops (plan replaced)", "entry (table (plan replaced), 0)",
            "answer filtered",
        ], "(OwnerMismatch, Empty, " + display(Some((31, 7, 42, 43, 5, 2024544)))
           + ", OwnerMismatch, Empty, Some (0, 1, 1, false), ImageReplaced)", """
other is admit (Some (31, 7, 42, 43, 5, 2024544), Some (5, false, 2024544, 493, 1))
stale is finish ((other, saved), (change, closed, key))
unmark is vfs descriptors slots-set-flag
modified is table (unmark (saved, (0, false)))
replaced is finish ((initial, modified), (change, closed, key))
""")

    def test_terminal(self):
        self.compare_cases([
            "visible early", "visible late", "visible (confirm (late, (31, 8, true)))",
            "failed", "confirm (failed, (31, 8, true))", "answer (plan replay)",
            "visible (after replay)", "releases (offer ((waiting, table filtered), key))",
        ], "(None, None, " + display(NEW) + ", EndedImage, EndedImage, OwnerMismatch, None, Empty)", """
early is confirm (waiting, (31, 7, true))
late is confirm (early, (32, 8, false))
failed is confirm (late, (31, 8, false))
replay is finish ((failed, saved), (change, closed, key))
""")

    def test_thread(self):
        nonleader = (31, 7, 42, 47, 5, 2024544)
        self.compare_cases([
            "visible caller", "visible (after result)", "visible leader",
            "visible (after repeat)", "drops (plan repeat)",
        ], display((Some(nonleader), None, NEW, NEW, [])), f"""
other is {display(Some(nonleader))}
caller is admit (other, Some (5, false, 2024544, 493, 1))
chosen is {display(Some((nonleader, *TARGET, 8)))}
prepared is offer ((caller, saved), chosen)
result is finish ((caller, saved), (prepared, closed, chosen))
leader is confirm (after result, (31, 8, true))
repeat is finish ((leader, saved), (prepared, closed, chosen))
""")

    def test_next(self):
        self.compare_cases([
            "visible running", "visible (after next)", "visible third",
            "entry (table (plan next), 0)", "drops (plan next)", "visible (after expired)",
        ], display((NEW, None, Some((31, 9, 42, 42, 5, 2024544)), None, [],
                    Some((31, 9, 42, 42, 5, 2024544)))), """
again is Some ((31, 8, 42, 42, 8, 32768), 5, 51, 2024544, 9)
clean is table filtered
prepared is offer ((running, clean), again)
next is finish ((running, clean), (prepared, unchanged, again))
third is confirm (after next, (31, 9, true))
expired is finish ((third, clean), (prepared, unchanged, again))
""")


if __name__ == "__main__":
    unittest.main()
