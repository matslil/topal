"""TK-VFS-RANGE-DESCRIPTOR-001. Descriptor and byte observations only."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import HIGH, MAX as WORD
from test_descriptor_handoff import MODULES
from test_descriptor_read import ARGUMENTS, END
from test_descriptor_seek import TABLE_ONLY
from test_device_tree import Some, display
from test_immutable_file import MAX, replies
from test_range_file import VIEW


RANGE = f"""
configure is vfs descriptor-arguments descriptor-read-open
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
opened is open-file (configure (opening fresh), (grant, grant))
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

SEEK = ALIASES + """
move is vfs immutable-file range-seek-slot
position is vfs immutable-file range-seek-outcome
primary is observe ((both, limit), (decode 4, observed (file, pair)))
other is observe ((both, limit), (decode 5, observed (file, alias)))
origin is (initial-owners, primary)
peer is (initial-owners, other)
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

PUBLISH = """
decide is vfs descriptor-arguments descriptor-read-return
publish is vfs immutable-file range-publish
current-file is vfs immutable-file range-published-state
value is vfs immutable-file range-published-value
"""

COLLECTION = ALIASES + CALL + """
gather is vfs immutable-file range-call-collect
collected is vfs immutable-file range-collected-call
feedback is vfs immutable-file range-collection-report
initial is begin-read (file, (command read, Some 5))
head-piece is Some (view, 0, first-bytes)
tail-piece is Some (view, 2, more-bytes)
prefix is gather (initial, head-piece)
partial is collected prefix
suffix is gather (partial, tail-piece)
ready is collected suffix
"""

PROVIDER = ALIASES + CALL + PUBLISH + """
propose is vfs immutable-file range-provider-collect
feedback is vfs immutable-file range-provider-report
advance is vfs immutable-file range-provider-advance
initial is begin-read (file, (command read, Some 5))
prefix is propose (initial, Some (view, 0, first-bytes))
rest is Some (view, 2, 3)
start is Some (5, 0, 5)
head-reply is (start, Some (view, 0, first-bytes), rest)
partial is advance (prefix, head-reply)
suffix is propose (partial, Some (view, 2, more-bytes))
end-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
last-reply is (start, Some (view, 2, more-bytes), end-window)
copied is first-bytes concat more-bytes
"""


class RangeDescriptor(PublishedComparison):
    def compare_ranges(self, body, *expected):
        self.show_stages = True
        self.compare_text(TABLE_ONLY + RANGE + body, VFS_LIBRARY, MODULES,
                          replies(*expected), check_file=True)

    def test_seek_alias(self):
        # TK-VFS-RANGE-SEEK-001. Seek through 5, read through 4, then
        # use the shared position reached by confirming that delivery.
        self.compare_ranges(SEEK + CALL + PUBLISH + f"""
back is prepare (peer, ({WORD - 1}, {HIGH + 2}))
at-tail is move (file, request back)
tail : List Int is {display(b"de")}
pending is begin-read (owner at-tail, (command read, Some 2))
delivered is confirm (accept (pending, Some (view, 3, tail)), Some tail)
returned is publish (delivered, decide (read, outcome delivered))
retreat is prepare (peer, ({WORD - 3}, 1))
near is move (current-file returned, request retreat)
first is begin-read (owner near, (command read, Some 4))
cancelled is confirm (first, missing)
kept is publish (cancelled, decide (read, outcome cancelled))
absolute is prepare (origin, (2, 0))
reset is move (current-file kept, request absolute)
second-read is begin-read (owner reset, (command read, Some 3))
(result (back, position at-tail), window pending, value returned,
 result (retreat, position near), window first, value kept, result (absolute, position reset),
 window second-read, describe (owner reset, alias))
""", "Some 3", display(Some((VIEW, 3, 2))), "Some 2", "Some 1",
                            display(Some((VIEW, 1, 4))), "None", "Some 2", display(Some((VIEW, 2, 3))),
                            "Some (13, false, 5, 420, 2)")

    def test_seek_limits(self):
        # The maximum is a valid position. A nonempty read there
        # overflows, while a read just beyond the end returns zero.
        self.compare_ranges(SEEK + CALL + PUBLISH + f"""
high is prepare (origin, (maximum, 0))
past is prepare (peer, (1, 1))
low is prepare (peer, ({MAX + 1}, 1))
tell is prepare (origin, (0, 1))
beyond is prepare (origin, (2, 2))
zero is prepare (peer, ({WORD - 6}, 1))
a is move (file, request high)
b is move (owner a, request past)
c is move (owner b, request low)
d is move (owner c, request tell)
overflow is begin-read (owner d, (command read, Some 5))
failed is confirm (overflow, missing)
rejected is publish (failed, decide (read, outcome failed))
e is move (current-file rejected, request beyond)
eof is begin-read (owner e, (command read, Some 5))
ok is confirm (eof, missing)
done-read is publish (ok, decide (read, outcome ok))
f is move (current-file done-read, request zero)
(result (high, position a), result (past, position b), result (low, position c),
 result (tell, position d), window overflow, value rejected,
 result (beyond, position e), window eof, value done-read,
 result (zero, position f))
""", f"Some {MAX}", "Some -22", "Some -22", f"Some {MAX}", "None", "Some -22",
                            "Some 7", "None", "Some 0", "Some 0")

    def test_seek_reference(self):
        # Keep the second alias after closing 4. A stale plan cannot
        # move it. Sparse extent discovery has no dense fallback.
        self.compare_ranges(SEEK + CLOSE + """
stale is prepare (origin, (4, 0))
live-target is (initial-owners, observe ((kept, limit), (decode 5, observed (remaining, alias))))
start is prepare (live-target, (2, 0))
data is prepare (live-target, (1, 3))
hole is prepare (live-target, (1, 4))
tell is prepare (live-target, (0, 1))
unknown is prepare (live-target, (1, 5))
valid is request start
a is move (remaining, valid)
b is move (owner a, request stale)
c is move (owner b, valid with (reference is Some (6, 2), offset is 4))
d is move (owner c, valid with (current is true, offset is 1))
e is move (owner d, request data)
f is move (owner e, request hole)
g is move (owner f, request unknown)
h is move (owner g, request tell)
(result (start, position a), result (stale, position b),
 result (start, position c), result (start, position d),
 result (data, position e), result (hole, position f),
 result (unknown, position g), result (tell, position h))
""", "Some 2", *(["None"] * 5), "Some -22", "Some 2")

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
again is open-file (configure (opening reuse), (grant, grant))
now is table (commit (kept, (reuse, report (acquired again))))
current is ref (now, 4)
(current, observed (remaining, current), observed (owner again, pair),
 observed (owner again, current), observed (remaining, alias),
 acquired (duplicate (remaining, pair)), released (close-file (remaining, current)))
""", "Some (6, 1)", "None", "None", "Some (6, 1)", "Some (5, 2)", "None", "None")

    def test_refused(self):
        self.compare_ranges("""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
missing is open-file (configure (opening fresh), (grant, absent))
unassigned is open-file (configure nothing, (grant, grant))
kept is table (commit (live, (fresh, report (acquired missing))))
(configure (opening fresh), configure nothing,
 acquired missing, acquired unassigned, ref (kept, 4), acquired (duplicate (source, no-ref)),
 released (close-file (source, no-ref)), describe (source, no-ref), observed (source, pair))
""", f"(Some 5, {MAX}, 256)", f"(None, {MAX}, 256)", *(["None"] * 6), "Some (5, 1)")

    def test_installed_reference(self):
        # TK-DEC-547. The alternate tables have the same descriptor,
        # description and serial. Only the flag or file status differs.
        self.compare_ranges(ALIASES + """
finish is vfs descriptors slots-open-return
number is vfs descriptors slots-return-value
confirmed-open is vfs descriptors slots-open-reference
reply is report (acquired opened)
success is (copy-error is nothing, no-slot is false, lookup-error is nothing, selected is opening fresh)
failure is success with (lookup-error is Some (-2), selected is nothing)
returned is finish ((live, fresh, reply), (success, codes))
withheld is finish ((live, fresh, report no-ref), (success, codes))
failed is finish ((live, fresh, report no-ref), (failure, codes))
flagged is allocate (live, (true, 32768))
changed is allocate (live, (false, 32769))
only-check is vfs descriptors slots-open-path ((live, nothing), (true, false))
alias-result is vfs descriptors slots-return ((installed, share, report (acquired shared)), codes)
(number returned, number withheld, number failed, number alias-result,
 confirmed-open (fresh, returned), confirmed-open (fresh, withheld), confirmed-open (fresh, failed),
 ref (table flagged, 4), ref (table changed, 4),
 confirmed-open (flagged, returned), confirmed-open (changed, returned),
 confirmed-open (only-check, returned), confirmed-open (share, alias-result))
""", "Some 4", "None", "Some -2", "Some 5", "Some (5, 1)", "None", "None",
                            "Some (5, 1)", "Some (5, 1)", *(["None"] * 4))

    def test_installed_owner(self):
        self.compare_ranges(ALIASES + """
retain is vfs immutable-file range-installed
unassigned is open-file (configure nothing, (grant, grant))
held is retain (opened, pair)
(observed (held, pair), observed (held, alias),
 observed (retain (opened, no-ref), pair),
 observed (retain (opened, Some (6, 1)), pair),
 observed (retain (opened, alias), pair),
 observed (retain (shared, alias), alias),
 observed (retain (unassigned, no-ref), pair),
 observed (file, pair), observed (file, alias))
""", "Some (5, 1)", *(["None"] * 6), "Some (5, 1)", "Some (5, 2)")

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

    def test_provider_identity(self):
        # TK-DEC-545. Reopen the very same view on the vacated slot.
        # Only the surviving alias still belongs to the first provider.
        self.compare_ranges(ALIASES + CALL + CLOSE + """
provider is vfs immutable-file range-provider-request
reuse is allocate (kept, (false, 32768))
again is open-file (configure (opening reuse), (grant, grant))
now is table (commit (kept, (reuse, report (acquired again))))
current is ref (now, 4)
reopened is owner again
latest is check ((now, limit), (decode 4, observed (reopened, current)))
new-read is route (words (4, 0, 7, nothing), (initial-owners, latest))
old-call is begin-read (file, (command read, Some 5))
alias-call is begin-read (remaining, (command positional, Some 3))
new-call is begin-read (reopened, (command new-read, Some 5))
(pair, alias, current, window old-call, window new-call,
 provider old-call, provider alias-call, provider new-call,
 provider (begin-read (remaining, (command read, Some 5))),
 provider (begin-read (reopened, (command positional, Some 3))))
""", "Some (5, 1)", "Some (5, 2)", "Some (6, 1)",
                            display(Some((VIEW, 0, 5))), display(Some((VIEW, 0, 5))),
                            display(Some((5, VIEW, 0, 5))), display(Some((5, VIEW, 2, 3))),
                            display(Some((6, VIEW, 0, 5))), "None", "None")

    def test_provider_start(self):
        # A continuation is still a valid collection window. It must
        # never restart a provider after its first accepted piece.
        self.compare_ranges(COLLECTION + """
provider is vfs immutable-file range-provider-request
zero is route (words (4, 0, 0, nothing), (initial-owners, selected))
end is route (words (4, 0, 1, Some 5), (initial-owners, selected))
failed is collected (gather (initial, tail-piece))
(provider initial, window partial, provider partial, provider ready, provider failed,
 provider (begin-read (file, (command read, Some 4))),
 provider (begin-read (file, (command zero, nothing))),
 provider (begin-read (file, (command end, nothing))))
""", display(Some((5, VIEW, 0, 5))), display(Some((VIEW, 2, 3))), *(["None"] * 6))

    def test_provider_advance(self):
        # TK-DEC-548. The final piece is identical to a separate read
        # at offset two, but only the original window can finish it.
        self.compare_ranges(PROVIDER + """
ready is advance (suffix, last-reply)
other is begin-read (file, (command positional, Some 3))
single is propose (other, Some (view, 2, more-bytes))
wrong is advance (suffix, feedback single)
refused is confirm (wrong, Some copied)
rejected is publish (refused, decide (read, outcome refused))
again is begin-read (current-file rejected, (command read, Some 5))
complete is confirm (ready, Some copied)
published is publish (complete, decide (read, outcome complete))
end is begin-read (current-file published, (command read, nothing))
(feedback prefix, window partial, transfer partial, feedback suffix,
 feedback single, transfer wrong, value rejected, window again,
 transfer ready, value published, window end, number (read, outcome (confirm (end, missing))))
""", display((Some((5, 0, 5)), Some((VIEW, 0, b"ab")), Some((VIEW, 2, 3)))),
                            display(Some((VIEW, 2, 3))), "None",
                            display((Some((5, 0, 5)), Some((VIEW, 2, b"cde")), None)),
                            display((Some((5, 2, 3)), Some((VIEW, 2, b"cde")), None)),
                            "None", "None", display(Some((VIEW, 0, 5))),
                            display(Some(b"abcde")), "Some 5", "None", "Some 0")

    def test_provider_refusal(self):
        self.compare_ranges(PROVIDER + f"""
failed is propose (initial, Some (view, 2, more-bytes))
absent is feedback failed
changed : List Int is {display(b"cdX")}
older is {display((*VIEW[:5], VIEW[5] + 1, *VIEW[6:]))}
bad-next is advance (prefix, (start, Some (view, 0, first-bytes), Some (view, 2, 2)))
late is propose (bad-next, Some (view, 2, more-bytes))
final is Some (view, 2, more-bytes)
(absent, window (advance (failed, absent)), window (advance (prefix, absent)),
 window bad-next, feedback late, transfer (advance (late, last-reply)),
 transfer (advance (suffix, absent)), transfer (advance (suffix, head-reply)),
 transfer (advance (suffix, (Some (6, 0, 5), final, end-window))),
 transfer (advance (suffix, (Some (5, 0, 4), final, end-window))),
 transfer (advance (suffix, (start, Some (older, 2, more-bytes), end-window))),
 transfer (advance (suffix, (start, Some (view, 1, more-bytes), end-window))),
 transfer (advance (suffix, (start, Some (view, 2, changed), end-window))),
 transfer (advance (suffix, (start, final, rest))),
 transfer (advance (suffix, last-reply)))
""", "(None, None, None)", "None", "None", "None", "(None, None, None)",
                            *(["None"] * 9), display(Some(b"abcde")))

    def test_collection(self):
        # TK-DEC-543. The last accepted piece and a failed assembly
        # both lack another window. Only one has a storage receipt.
        self.compare_ranges(COLLECTION + """
copied is first-bytes concat more-bytes
other is gather (ready, tail-piece)
(feedback prefix, window partial, transfer partial, feedback suffix,
 window ready, transfer ready, feedback other, transfer (collected other),
 number (read, outcome (confirm (ready, missing))),
 number (read, outcome (confirm (ready, Some copied))))
""", display((Some((VIEW, 0, b"ab")), Some((VIEW, 2, 3)))),
                            display(Some((VIEW, 2, 3))), "None",
                            display((Some((VIEW, 2, b"cde")), None)), "None",
                            display(Some(b"abcde")), "(None, None)", "None", "None", "Some 5")

    def test_collection_failure(self):
        stale = (*VIEW[:5], VIEW[5] + 1, *VIEW[6:])
        self.compare_ranges(COLLECTION + f"""
absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
old is {display(stale)}
empty-bytes : List Int is Empty
refused is gather (partial, Some (old, 2, more-bytes))
late is gather (collected refused, tail-piece)
(feedback refused, feedback late, transfer (collected late),
 feedback (gather (partial, absent)), feedback (gather (partial, head-piece)),
 feedback (gather (partial, Some (view, 2, empty-bytes))),
 feedback (gather (partial, Some (view, 2, first-bytes append 256))),
 feedback (gather (partial, Some (view, 2, more-bytes append 0))),
 number (read, outcome (confirm (collected late, Some (first-bytes concat more-bytes)))))
""", "(None, None)", "(None, None)", "None", *(["(None, None)"] * 5), "None")

    def test_publication(self):
        self.compare_ranges(ALIASES + CALL + PUBLISH + """
other is begin-read (file, (command positional, Some 3))
result-at is confirm (accept (other, Some (view, 2, more-bytes)), Some more-bytes)
first is publish (result-at, decide (positional, outcome result-at))
small is route (words (4, 0, 2, nothing), (initial-owners, selected))
initial is begin-read (current-file first, (command small, Some 2))
two is confirm (accept (initial, Some (view, 0, first-bytes)), Some first-bytes)
taken is publish (two, decide (small, outcome two))
rest is route (words (5, 0, 7, nothing), (initial-owners, second))
again is begin-read (current-file taken, (command rest, Some 3))
three is confirm (accept (again, Some (view, 2, more-bytes)), Some more-bytes)
last is publish (three, decide (rest, outcome three))
end is begin-read (current-file last, (command read, nothing))
empty-read is confirm (end, missing)
zero is publish (empty-read, decide (read, outcome empty-read))
(value first, window initial, value taken, window again, value last, window end, value zero)
""", "Some 3", display(Some((VIEW, 0, 2))), "Some 2", display(Some((VIEW, 2, 3))),
                            "Some 3", "None", "Some 0")

    def test_decision(self):
        # A correct copy cannot move the alias on a rejected decision.
        self.compare_ranges(ALIASES + CALL + OFFER + PUBLISH + """
checked is decide (read, outcome complete)
stale is publish (complete, decide (positional, outcome complete))
altered is checked with (bytes is Some (more-bytes concat first-bytes))
wrong is publish (complete, altered)
short is publish (complete, checked with (value is Some 4))
a is begin-read (current-file stale, (command read, Some 5))
b is begin-read (current-file wrong, (command read, Some 5))
c is begin-read (current-file short, (command read, Some 5))
(value stale, value wrong, value short, window a, window b, window c,
 value (publish (complete, checked)))
""", "None", "None", "None", *([display(Some((VIEW, 0, 5)))] * 3), "Some 5")

    def test_report(self):
        changes = [
            "reference is alias", "offset is Some 0", "count is 5", "bytes is missing",
            "invalid is true", "refused is true", "untouched is true", "value is nothing",
        ]
        comparisons = [f"value (publish (complete, checked with ({change})))" for change in changes]
        self.compare_ranges(ALIASES + CALL + OFFER + PUBLISH + """
checked is decide (read, outcome complete)
(value (publish (complete, checked)),
 """ + ",\n ".join(comparisons) + ")", "Some 5", *(["None"] * len(changes)))

    def test_errors(self):
        self.compare_ranges(ALIASES + CALL + PUBLISH + f"""
bad is route (words (4, {END}, 1, Some maximum), (initial-owners, selected))
overflow is route (words (4, 0, 1, Some maximum), (initial-owners, selected))
immediate is confirm (begin-read (file, (command bad, nothing)), missing)
signed is confirm (begin-read (file, (command overflow, nothing)), missing)
short is confirm (begin-read (file, (command read, Some 4)), missing)
early is decide (bad, outcome immediate)
error is decide (overflow, outcome signed)
failed is decide (read, outcome short)
last is publish (short, failed)
again is begin-read (current-file last, (command read, Some 5))
(value (publish (immediate, early)), value (publish (signed, error)), value last, window again,
 value (publish (immediate, early with (value is Some 1))),
 value (publish (signed, error with (value is Some 0))),
 value (publish (short, failed with (value is Some 5))))
""", "Some -14", "Some -22", "Some -14", display(Some((VIEW, 0, 5))),
                            "None", "None", "None")

    def test_failed_receipt(self):
        self.compare_ranges(ALIASES + CALL + OFFER + PUBLISH + """
absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
failed is confirm (accept (partial, absent), missing)
short is confirm (ready, Some first-bytes)
failure is decide (read, outcome failed)
refused is decide (read, outcome short)
lost is publish (failed, failure)
bad is publish (short, refused)
next-call is begin-read (current-file bad, (command read, Some 5))
(value lost, value bad, window next-call,
 value (publish (failed, failure with (value is Some -14))),
 value (publish (short, refused with (value is Some 0))))
""", "None", "None", display(Some((VIEW, 0, 5))), "None", "None")


if __name__ == "__main__":
    unittest.main()
