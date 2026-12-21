"""TK-EXT4-PROGRAM-PAIR-001. Serve both VFS readers from the same ext4 member."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_lookup import CALLER
from test_ext4_interpreter import DATA, PATH, VIEW
from test_ext4_iteration import plan
from test_ext4_storage import StorageComparison
from test_ext4_storage_pair import PAIR
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import CLOSED, READERS


SUBMITTED = b"/disk/bin/shell"
MAIN = (CALLER, SUBMITTED, 101, 120, 0o555, 41)
OTHER = (101, 41, PATH, 101, 120, 0o555, 42)
ACQUIRE = PAIR + READERS + f"""
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
member is pin (details, Some (Some (31, 7, submitted), q, 8, file-id, 101))
other is pin (details, Some (Some (101, 41, spelling), q, 8, file-id, 101))
approved is Some ({display(CALLER)}, submitted, 101, 120, 365, 41)
key is Some (101, 41, spelling, 101, 120, 365, 42)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
grant is (confirmed is key, query is q, view is file-id, maximum is 4096, capacity is 256)
main is acquire ((member, approved), owner)
readers is both-files ((main, other, key), grant)
stores is join-files (storage, second-store)
""" + """
no-reports : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is Empty
after-pair : Function is { (state, selection) } state
before-last : Function is { (state, selection) } selection
"""


class Ext4ProgramRanges(StorageComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, IMMUTABLE],
                             answer, check_file=check_file)

    def test_interleave(self):
        # The second window repeats the same prefix through a different
        # description. Both readers must agree with the provider at each step.
        setup = self.bind("submitted", SUBMITTED) + self.bind("spelling", PATH) + ACQUIRE
        cases = []
        readers, stores = "readers", "stores"
        for label, tag, description, offset, count, block in (
            ("front", 4, 41, 0, 64, 21),
            ("alias", 4, 42, 0, 64, 25),
            ("end", 5, 41, 64, 128, 23),
        ):
            ticket = (tag, 101, description, offset, count)
            data = DATA[offset:offset + count]
            setup += f"""
{label}-read is begin-read ({readers}, (256, Some {display(ticket)}))
{label}-request is ask-read {label}-read
{label}-load is start-read ({stores}, (answer-read {label}-read, {label}-request))
{label}-allocation is select-block (load {label}-load)
{label}-reports is no-reports append (facts, {block}, 3072, 1024, bitmap) append (facts, {block + 1}, 30720, 1024, payload)
{label}-returned is {label}-reports fold ({label}-load, {label}-allocation) {{ (state, prior), report }} (deliver (state, (waiting is false, delivered is Some report)), select-block (load state))
{label}-offer is after-pair {label}-returned
{label}-piece is piece (load {label}-offer)
{label}-collection is collect-piece ({label}-offer, offer-read ({label}-read, {label}-piece))
{label}-next is confirm-read (({label}-read, {label}-piece), confirm {label}-collection)
{label}-answer is answer-read {label}-next
{label}-idle is finish ({label}-collection, {label}-answer)
"""
            cases.extend([
                (f"{label}-request", display(Some((description, VIEW, offset, len(data))))),
                (f"{label}-allocation", plan(block, 3)),
                (f"before-last {label}-returned", plan(block + 1, 30)),
                (f"{label}-answer ticket", display(Some(ticket))),
                (f"{label}-answer bytes", display(Some(data))),
                (f"absent? {label}-idle", "false"),
            ])
            readers, stores = f"stop-read {label}-next", f"{label}-idle"
        self.compare_storage([
            *cases,
            ("crossed bytes", "None"),
            ("interpreter selection", display(Some(OTHER))),
            ("interpreter bytes", display(Some(DATA[:64]))),
            ("last-keys main", display(Some(MAIN))),
            ("last-keys retained", display(Some(OTHER))),
            ("closed", CLOSED),
            ("released main", "None"),
            ("released retained", "None"),
        ], setup + """
crossed is answer-read (confirm-read ((alias-read, alias-piece), confirm front-collection))
interpreter is peer-answer alias-next
last-keys is keys end-next
closed is close-files end-next
released is closed-keys closed
""")


if __name__ == "__main__":
    unittest.main()
