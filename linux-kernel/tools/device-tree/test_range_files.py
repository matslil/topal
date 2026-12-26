"""TK-VFS-RANGE-FILES-001. Multiple descriptions in one synthetic process."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_handoff import MODULES
from test_descriptor_seek import TABLE_ONLY
from test_device_tree import Some, display
from test_range_file import VIEW


FILES = """
empty-files is vfs immutable-file empty-ranges
install is vfs immutable-file ranges-install
changed? is vfs immutable-file ranges-changed?
updated is vfs immutable-file ranges-result
lookup is vfs immutable-file ranges-file
describe is vfs immutable-file range-slot-metadata
observed is vfs immutable-file range-io-reference
configure is vfs descriptor-arguments descriptor-read-open
acquire is vfs immutable-file range-open-member
acquired is vfs immutable-file range-acquired
finish-open is vfs descriptors slots-open-return
confirmed-open is vfs descriptors slots-open-reference
number is vfs descriptors slots-return-value
returned is vfs descriptors slots-return-state
files is empty-files ()
"""


def opening(label, table, collection, descriptor, flag="false"):
    return f"""
{label}-plan is allocate ({table}, ({flag}, 32768))
{label}-id is opening {label}-plan
{label}-file is acquire (configure {label}-id, Some ({descriptor}, view, view))
{label}-report is report (acquired {label}-file)
{label}-answer is (copy-error is nothing, no-slot is false, lookup-error is nothing, selected is {label}-id)
{label}-slot is finish-open (({table}, {label}-plan, {label}-report), ({label}-answer, codes))
{label}-ref is confirmed-open ({label}-plan, {label}-slot)
{label}-table is returned {label}-slot
{label}-update is install ({collection}, ({label}-file, {label}-ref))
{label}-files is updated {label}-update
"""


FIRST = opening("one", "live", "files", 5)
SECOND = opening("two", "one-table", "one-files", 6, "true")
METADATA = display(Some((13, False, 5, 0o644, 2)))
EDIT = """
prepare-edit is vfs immutable-file ranges-prepare
edit-report is vfs immutable-file ranges-report
owners-report is vfs descriptors slots-range-report
finish is vfs descriptors slots-return
verify is vfs descriptors slots-range-confirm
publish is vfs immutable-file ranges-finish
"""


def edit(label, table, files, plan, source="no-ref"):
    return f"""
{label}-plan is {plan}
{label}-edit is prepare-edit ({files}, ({source}, drops {label}-plan))
{label}-report is owners-report (edit-report {label}-edit)
{label}-slot is finish (({table}, {label}-plan, {label}-report), codes)
{label}-table is returned {label}-slot
{label}-receipt is verify ({label}-plan, {label}-slot)
{label}-update is publish ({label}-edit, {label}-receipt)
{label}-files is updated {label}-update
"""


SHARE = edit("share", "two-table", "two-files", "copy (two-table, (4, 0, true))", "one-ref")
DROP = edit("drop", "share-table", "share-files", "release (share-table, 4)")


class RangeFiles(PublishedComparison):
    show_stages = True

    def compare_files(self, cases, extra="", opens=FIRST + SECOND):
        source = TABLE_ONLY + FILES + f"view is {display(VIEW)}\n" + opens + extra
        calls, expected = zip(*cases, strict=True)
        body = source + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, VFS_LIBRARY, MODULES, "(" + ", ".join(expected) + ")",
                          check_file=True)

    def test_install(self):
        self.compare_files([
            ("number one-slot", "Some 4"),
            ("number two-slot", "Some 5"),
            ("changed? one-update", "true"),
            ("changed? two-update", "true"),
            ("one-ref", "Some (5, 1)"),
            ("two-ref", "Some (6, 1)"),
            ("observed (first, one-ref)", "Some (5, 1)"),
            ("observed (second, two-ref)", "Some (6, 1)"),
            ("observed (first, two-ref)", "None"),
            ("describe (first, one-ref)", METADATA),
            ("describe (second, two-ref)", METADATA),
            ("describe (lookup (one-files, two-ref), two-ref)", "None"),
            ("describe (lookup (two-files, Some (5, 2)), one-ref)", "None"),
            ("describe (lookup (two-files, no-ref), one-ref)", "None"),
        ], """
first is lookup (two-files, ref (two-table, 4))
second is lookup (two-files, ref (two-table, 5))
""")

    def test_refused(self):
        self.compare_files([
            ("changed? (install (files, (one-file, no-ref)))", "false"),
            ("changed? (install (files, (one-file, two-ref)))", "false"),
            ("changed? (install (files, (one-file, Some (5, 2))))", "false"),
            ("changed? (install (files, (missing, one-ref)))", "false"),
            ("changed? (install (files, (one-file, crossed)))", "false"),
            ("changed? repeated", "false"),
            ("changed? older", "false"),
            ("describe (lookup (kept, one-ref), one-ref)", METADATA),
            ("describe (lookup (kept, two-ref), two-ref)", METADATA),
        ], """
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
missing is acquire (configure one-id, absent)
other is allocate (live, (true, 32768))
crossed is confirmed-open (other, one-slot)
repeated is install (two-files, (two-file, two-ref))
older is install (updated repeated, (one-file, one-ref))
kept is updated older
""")

    def test_copy_close(self):
        self.compare_files([
            ("number share-slot", "Some 6"),
            ("changed? share-update", "true"),
            ("alias", "Some (5, 2)"),
            ("describe (lookup (share-files, one-ref), alias)", METADATA),
            ("number drop-slot", "Some 0"),
            ("changed? drop-update", "true"),
            ("ref (drop-table, 4)", "None"),
            ("describe (lookup (drop-files, one-ref), alias)", "None"),
            ("describe (lookup (drop-files, alias), alias)", METADATA),
            ("changed? last-update", "true"),
            ("ref (last-table, 6)", "None"),
            ("describe (lookup (last-files, alias), alias)", "None"),
            ("describe (lookup (last-files, two-ref), two-ref)", METADATA),
        ], EDIT + SHARE + DROP + edit("last", "drop-table", "drop-files",
                                     "release (drop-table, 6)") + """
alias is ref (share-table, 6)
""")

    def test_replacement(self):
        swap = edit("swap", "two-table", "two-files", "replace (two-table, (4, 5))", "one-ref")
        again = edit("again", "swap-table", "swap-files", "replace (swap-table, (4, 5))", "one-ref")
        self.compare_files([
            ("number swap-slot", "Some 5"),
            ("changed? swap-update", "true"),
            ("first-alias", "Some (5, 2)"),
            ("describe (lookup (swap-files, two-ref), two-ref)", "None"),
            ("describe (lookup (swap-files, one-ref), first-alias)", METADATA),
            ("changed? again-update", "true"),
            ("new-alias", "Some (5, 3)"),
            ("describe (lookup (again-files, first-alias), one-ref)", "None"),
            ("describe (lookup (again-files, new-alias), one-ref)", METADATA),
            ("changed? (install (again-files, (two-file, two-ref)))", "false"),
            ("number fresh-slot", "Some 6"),
            ("fresh-ref", "Some (7, 1)"),
            ("describe (lookup (fresh-files, fresh-ref), fresh-ref)", METADATA),
        ], EDIT + swap + again + opening("fresh", "again-table", "again-files", 7) + """
first-alias is ref (swap-table, 5)
new-alias is ref (again-table, 5)
""")

    def test_edit_refusal(self):
        wrong = edit("wrong", "two-table", "two-files", "copy (two-table, (4, 0, true))", "two-ref")
        self.compare_files([
            ("number wrong-slot", "None"),
            ("changed? wrong-update", "false"),
            ("ref (wrong-table, 6)", "None"),
            ("changed? (publish (share-edit, verify (other, share-slot)))", "false"),
            ("changed? (publish (share-edit, drop-receipt))", "false"),
            ("changed? (publish (drop-edit, share-receipt))", "false"),
            ("changed? (publish (stale, share-receipt))", "false"),
            ("changed? (publish (missing, drop-receipt))", "false"),
            ("prefix-report valid", "false"),
            ("final-report valid", "false"),
            ("empty-report valid", "false"),
            ("stale-report valid", "false"),
            ("number withheld", "None"),
            ("changed? (publish (close-edit, drop-receipt))", "false"),
            ("changed? (publish (close-edit, verify (close-plan, withheld)))", "false"),
            ("describe (lookup (kept, one-ref), one-ref)", METADATA),
            ("describe (lookup (kept, two-ref), two-ref)", METADATA),
        ], EDIT + SHARE + DROP + wrong + """
other is copy (two-table, (4, 0, false))
rows : List (Int, Int, Int, Boolean) is Empty
partial is prepare-edit (two-files, (no-ref, rows append (4, 5, 1, true) append (5, 6, 9, true)))
bad-final is prepare-edit (two-files, (no-ref, rows append (4, 5, 1, false)))
missing is prepare-edit (two-files, (no-ref, rows))
stale is prepare-edit (drop-files, (one-ref, rows))
prefix-report is edit-report partial
final-report is edit-report bad-final
empty-report is edit-report missing
stale-report is edit-report stale
close-plan is release (two-table, 4)
close-edit is prepare-edit (two-files, (no-ref, drops close-plan))
withheld is finish ((two-table, close-plan, owners-report final-report), codes)
kept is updated (publish (partial, drop-receipt))
""")


if __name__ == "__main__":
    unittest.main()
