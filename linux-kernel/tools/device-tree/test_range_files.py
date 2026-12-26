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


if __name__ == "__main__":
    unittest.main()
