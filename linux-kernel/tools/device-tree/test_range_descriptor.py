"""TK-VFS-RANGE-DESCRIPTOR-001. Descriptor and byte observations only."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import HIGH
from test_descriptor_handoff import MODULES
from test_descriptor_read import ARGUMENTS, END
from test_descriptor_seek import TABLE_ONLY
from test_device_tree import Some, display
from test_immutable_file import MAX, replies
from test_range_file import VIEW


RANGE = f"""
open-file is vfs immutable-file range-open-slot
duplicate is vfs immutable-file range-copy-slot
close-file is vfs immutable-file range-close-slot
owner is vfs immutable-file range-state
acquired is vfs immutable-file range-acquired
released is vfs immutable-file range-released
describe is vfs immutable-file range-slot-metadata
observed is vfs immutable-file range-io-reference
maximum is {MAX}
view is {display(VIEW)}
grant is Some view
fresh is allocate (live, (false, 32768))
opened is open-file ((opening fresh, maximum, 256), (grant, grant))
installed is table (commit (live, (fresh, report (acquired opened))))
pair is ref (installed, 4)
source is owner opened
"""

ALIASES = """
share is copy (installed, (4, 0, true))
shared is duplicate (source, pair)
both is table (commit (installed, (share, report (acquired shared))))
file is owner shared
alias is ref (both, 5)
"""

CLOSE = """
closed is close-file (file, pair)
seen is note (report no-ref, (4, pair, released closed))
kept is table (commit (both, (release (both, 4), seen)))
remaining is owner closed
"""

CALL = ARGUMENTS + f"""
begin-read is vfs immutable-file range-call
window is vfs immutable-file range-call-request
accept is vfs immutable-file range-call-receive
transfer is vfs immutable-file range-call-transfer
confirm is vfs immutable-file range-confirm
outcome is vfs immutable-file range-outcome
missing : Optional List Int is None
first-bytes : List Int is {display(b"ab")}
more-bytes : List Int is {display(b"cde")}
selected is check ((both, limit), (decode 4, observed (file, pair)))
second is check ((both, limit), (decode 5, observed (file, alias)))
read is route (words ({HIGH + 4}, 0, 7, nothing), (initial-owners, selected))
positional is route (words (5, 0, 7, Some 2), (initial-owners, second))
"""

OFFER = """
initial is begin-read (file, (command read, Some 5))
partial is accept (initial, Some (view, 0, first-bytes))
ready is accept (partial, Some (view, 2, more-bytes))
complete is confirm (ready, Some (first-bytes concat more-bytes))
"""


class RangeDescriptor(PublishedComparison):
    def compare_ranges(self, body, *expected):
        self.show_stages = True
        self.compare_text(TABLE_ONLY + RANGE + body, VFS_LIBRARY, MODULES,
                          replies(*expected), check_file=True)

    def test_slots(self):
        facts = display(Some((13, False, 5, 0o644, 2)))
        self.compare_ranges(ALIASES + CLOSE + """
final is close-file (remaining, alias)
last is note (report no-ref, (5, alias, released final))
gone is table (commit (kept, (release (kept, 5), last)))
(pair, alias, describe (file, pair), describe (file, alias),
 released closed, ref (kept, 4), observed (remaining, pair), observed (remaining, alias),
 describe (remaining, pair), released final, ref (gone, 5), describe (owner final, alias))
""", "Some (5, 1)", "Some (5, 2)", facts, facts, "Some false", "None",
                            "None", "Some (5, 2)", "None", "Some true", "None", "None")

    def test_reuse(self):
        self.compare_ranges(ALIASES + CLOSE + """
reuse is allocate (kept, (false, 32768))
again is open-file ((opening reuse, maximum, 256), (grant, grant))
now is table (commit (kept, (reuse, report (acquired again))))
current is ref (now, 4)
(current, observed (remaining, current), observed (owner again, pair),
 observed (owner again, current), observed (remaining, alias),
 acquired (duplicate (remaining, pair)), released (close-file (remaining, current)))
""", "Some (6, 1)", "None", "None", "Some (6, 1)", "Some (5, 2)", "None", "None")

    def test_refused(self):
        self.compare_ranges("""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
missing is open-file ((opening fresh, maximum, 256), (grant, absent))
unassigned is open-file ((nothing, maximum, 256), (grant, grant))
kept is table (commit (live, (fresh, report (acquired missing))))
(acquired missing, acquired unassigned, ref (kept, 4), acquired (duplicate (source, no-ref)),
 released (close-file (source, no-ref)), describe (source, no-ref), observed (source, pair))
""", "None", "None", "None", "None", "None", "None", "Some (5, 1)")

    def test_request(self):
        self.compare_ranges(ALIASES + CALL + OFFER + """
returned is outcome complete
other is begin-read (file, (command positional, Some 3))
result-at is confirm (accept (other, Some (view, 2, more-bytes)), Some more-bytes)
at-report is outcome result-at
(window initial, window partial, transfer partial, transfer ready,
 returned reference, returned offset, returned count, number (read, returned),
 at-report reference, at-report offset, at-report count, number (positional, at-report),
 number (read, at-report), number (positional, returned))
""", display(Some((VIEW, 0, 5))), display(Some((VIEW, 2, 3))), "None",
                            display(Some(b"abcde")), "Some (5, 1)", "None", "7", "Some 5",
                            "Some (5, 2)", "Some 2", "7", "Some 3", "None", "None")

    def test_no_data(self):
        self.compare_ranges(ALIASES + CALL + f"""
bad is route (words (4, {END}, 1, Some maximum), (initial-owners, selected))
overflow is route (words (4, 0, 1, Some maximum), (initial-owners, selected))
end is route (words (4, 0, 1, Some 5), (initial-owners, selected))
immediate is begin-read (file, (command bad, nothing))
signed is begin-read (file, (command overflow, nothing))
empty-read is begin-read (file, (command end, nothing))
short is begin-read (file, (command read, Some 4))
unknown is begin-read (file, (command read, nothing))
(window immediate, window signed, window empty-read, window short, window unknown,
 number (bad, outcome (confirm (immediate, missing))),
 number (overflow, outcome (confirm (signed, missing))),
 number (end, outcome (confirm (empty-read, missing))),
 number (read, outcome (confirm (short, missing))),
 number (read, outcome (confirm (unknown, missing))))
""", *(["None"] * 5), "Some -14", "Some -22", "Some 0", "Some -14", "None")

    def test_incomplete(self):
        self.compare_ranges(ALIASES + CALL + OFFER + """
absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
failed is accept (partial, absent)
wrong is confirm (ready, Some (more-bytes concat first-bytes))
(number (read, outcome (confirm (partial, Some first-bytes))),
 number (read, outcome (confirm (failed, missing))),
 number (read, outcome (confirm (ready, missing))),
 number (read, outcome wrong), number (read, outcome complete))
""", "None", "None", "None", "None", "Some 5")


if __name__ == "__main__":
    unittest.main()
