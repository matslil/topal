"""TK-X64-DIRECTORY-IO-001 and TK-VFS-DIRECTORY-DELIVERY-001 on synthetic rows."""

import unittest

from published_directory import FIRMWARE_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_handoff import INITIAL
from test_descriptor_read import ARGUMENTS, END
from test_descriptor_seek import TABLE_ONLY
from test_descriptors import DIRECTORIES, TABLE, answers
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER, record
from test_firmware_namespace import BASE_ROWS, FIRMWARE, IDENTITIES, MOUNT
from test_immutable_file import FILE, MAX
from test_namespace import BIN_ROWS, BOOT, TREE
from test_open_path import COPY, DECIDE, LIBRARIES, POLICY


MODULES = [ADAPTER, TABLE, CURSOR, ENCODER]
OPEN = """
verified is vfs directory directory-io-reference
byte-result is vfs descriptor-arguments descriptor-directory-read-result
open-plan is allocate (live, (false, 0))
opened is open-dir (opening open-plan, measure rows)
installed is table (commit (live, (open-plan, report (dir-acquired opened))))
current is ref (installed, 4)
source is check ((installed, limit), (decode 4, current))
selected is (initial-owners, source)
directory is dir-state opened
"""
LISTING = """
listing is vfs descriptor-arguments decode-listing
slot is vfs descriptor-arguments listing-descriptor
choose is vfs descriptor-arguments descriptor-listing
identify is vfs descriptor-arguments listing-reference
resolve is vfs descriptor-arguments confirm-listing
iteration is vfs descriptor-arguments listing-request
error is vfs descriptor-arguments descriptor-listing-error
unknown is (no-ref, no-ref)
"""
SERVICE = LISTING + """
prepare-page is vfs directory directory-prepare-slot
stage is vfs directory directory-staging
offer is vfs dirent64 prepare-dirents64
transfer is vfs dirent64 dirent64-transfer
deliver is vfs dirent64 dirent64-delivery
amount is vfs dirent64 dirent64-confirmation
finish is vfs directory directory-finish
completed is vfs directory directory-completion
returned is vfs dirent64 dirent64-result
none : Optional List Int is None
"""
DELIVERY = SERVICE + """
first is choose (listing (4, 48), selected)
query is iteration (resolve (first, (no-ref, verified (directory, identify first))))
prepared is prepare-page (directory, (query, 48))
page is stage (directory, prepared)
"""
PREFIX = b"".join(record(*row) for row in BIN_ROWS[:2])
LAST = record(*BIN_ROWS[2])


class DescriptorDirectory(PublishedComparison):
    def setUp(self):
        super().setUp()
        self.base = TABLE_ONLY + ARGUMENTS + DIRECTORIES + self.bind_rows("rows", BIN_ROWS) + OPEN

    def test_bytes(self):
        self.compare_text(self.base + f"""
a is route (words (4, 0, 0, nothing), selected)
b is route (words ({HIGH + 4}, 0, 1, nothing), selected)
c is route (words (4, 0, 0, Some {MAX}), selected)
d is route (words (4, 0, 1, Some {MAX}), selected)
e is route (words (4, {END}, 1, Some {MAX}), selected)
f is route (words (4, 0, 1, Some {WORD}), selected)
prefix is read-dir (directory, (current, (48, 48, true)))
later is dir-state prefix
query is command b
pair is verified (later, query reference)
last is read-dir (later, (current, (32, 32, true)))
(
  pair, byte-result (a, pair), byte-result (b, pair), byte-result (c, pair),
  byte-result (d, pair), byte-result (e, no-ref), byte-result (f, no-ref),
  byte-result (e, pair), dir-reply prefix, dir-reply last
)
""", VFS_LIBRARY, MODULES, answers(
            "Some (5, 1)", "Some -21", "Some -21", "Some -21", "Some -22",
            "Some -14", "Some -22", "None",
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
            "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)",
        ))

    def test_owner(self):
        self.compare_text(self.base + """
a is route (words (4, 0, 1, nothing), selected)
b is route (words (3, 0, 1, nothing), (initial-owners, check ((installed, limit), (decode 3, ref (installed, 3)))))
closed is close-dir (directory, current)
widths : List Int is Entry (24, Empty)
by-width is vfs directory directory-open
plain is by-width (5, widths)
(
  verified (dir-state closed, current), verified (dir-state plain, current),
  verified (directory, Some (5, 2)), byte-result (a, no-ref),
  byte-result (a, Some (6, 1)), byte-result (b, ref (installed, 3))
)
""", VFS_LIBRARY, MODULES, answers(*(["None"] * 6)))

    def test_select(self):
        self.compare_text(self.base + LISTING + f"""
args is listing ({HIGH + 4}, {HIGH + 48})
plan is choose (args, selected)
pair is verified (directory, identify plan)
call is resolve (plan, (no-ref, pair))
query is iteration call
stale is check ((installed, limit), (decode 4, Some (5, 2)))
bad is choose (args, (initial-owners, stale))
(
  slot args, query reference, query count, error call,
  resolve (plan, (pair, pair)), resolve (plan, (no-ref, Some (5, 2))),
  resolve (plan, unknown), resolve (bad, unknown),
  choose (listing (5, 24), selected), choose (listing (4, {WORD + 1}), selected),
  choose (listing (-1, 0), selected), choose (args, (empty, source))
)
""", VFS_LIBRARY, MODULES, answers(
            "Some 4", "Some (5, 1)", "48", "None", *(["ListingUnavailable"] * 4),
            *(["UnknownListing"] * 4),
        ))

    def test_types(self):
        self.compare_text(TABLE_ONLY + ARGUMENTS + LISTING + f"""
file-type is vfs immutable-file file-io-reference
begin is vfs immutable-file file-open-slot
state is vfs immutable-file file-state
acquired is vfs immutable-file file-acquired
first is allocate (live, (false, 0))
bytes : List Int is Empty
file is begin ((opening first, {MAX}, 256), (Some (5, false, 0, 292, 1), Some bytes))
installed is table (commit (live, (first, report (acquired file))))
stream is check ((installed, limit), (decode 0, ref (installed, 0)))
original-file is check ((installed, limit), (decode 3, ref (installed, 3)))
regular is check ((installed, limit), (decode 4, ref (installed, 4)))
missing is check ((installed, limit), (decode 5, no-ref))
a is choose (listing (0, 0), (initial-owners, stream))
b is choose (listing (3, 0), (initial-owners, original-file))
c is choose (listing (4, 0), (initial-owners, regular))
d is choose (listing (5, 0), (initial-owners, missing))
pair is file-type (state file, identify c)
(
  error (resolve (a, unknown)), error (resolve (b, unknown)),
  error (resolve (c, (pair, no-ref))), error (resolve (d, unknown)),
  error (resolve (d, (pair, no-ref))), file-type (state file, Some (5, 2))
)
""", VFS_LIBRARY, [ADAPTER, TABLE, FILE], answers(
            "Some -20", "Some -20", "Some -20", "Some -9", "None", "None",
        ))

    def test_delivery(self):
        bindings = []
        changed = self.bind_bytes("wrong", PREFIX[24:] + PREFIX[:24], bindings)
        self.compare_text(self.base + DELIVERY + "\n".join(bindings) + f"""
out is transfer (offer (page, Some 48))
ok is deliver ((page, Some 48), out)
bad is deliver ((page, Some 48), Some {changed})
miss is deliver ((page, Some 48), none)
retained is finish (directory, (prepared, amount bad))
again is dir-state retained
advanced is finish (again, (prepared, amount ok))
later is dir-state advanced
stale is finish (later, (prepared, amount ok))
(
  out, amount ok, amount bad, amount miss, dir-reply retained,
  returned (bad, completed retained), returned (ok, completed retained),
  returned (ok, completed advanced), returned (ok, completed stale),
  stage (later, prepared), dir-reply stale
)
""", VFS_LIBRARY, MODULES, answers(
            display(Some(PREFIX)), "Some 48", "None", "None",
            "DirectoryRead Retained (RecordSpan (0, 2, 48), 0)",
            "None", "None", "Some 48", "None", "None", "StaleDirectoryPlan",
        ))

    def test_capacity(self):
        self.compare_text(self.base + DELIVERY + f"""
partial is offer (page, Some 47)
shortage is deliver ((page, Some 47), none)
absent is deliver ((page, nothing), none)
invalid is deliver ((page, Some -1), none)
too-large is deliver ((page, Some {WORD + 1}), none)
out is transfer (offer (page, Some 48))
unsolicited is deliver ((page, Some 47), out)
held is finish (directory, (prepared, amount shortage))
observed is completed held
ok is deliver ((page, Some 48), out)
advanced is finish (dir-state held, (prepared, amount ok))
(
  transfer partial, amount shortage, returned (shortage, observed),
  returned (absent, observed), returned (invalid, observed),
  returned (too-large, observed), returned (unsolicited, observed),
  returned (shortage, completed advanced), returned (ok, completed advanced)
)
""", VFS_LIBRARY, MODULES, answers(
            "None", "None", "Some -14", *(["None"] * 5), "Some 48",
        ))

    def test_limits(self):
        self.compare_text(self.base + DELIVERY + """
small is choose (listing (4, 23), selected)
narrow is iteration (resolve (small, (no-ref, verified (directory, identify small))))
short is prepare-page (directory, (narrow, 48))
limited is prepare-page (directory, (query, 23))
closed is dir-state (close-dir (directory, current))
expired is prepare-page (closed, (query, 48))
first-page is stage (directory, short)
missing is deliver ((first-page, nothing), none)
out is transfer (offer (page, Some 48))
unsolicited is deliver ((first-page, Some 48), out)
small-result is finish (directory, (short, amount missing))
unavailable is finish (directory, (limited, nothing))
gone is finish (closed, (prepared, Some 48))
(
  first-page, dir-reply small-result, returned (missing, completed small-result),
  returned (unsolicited, completed small-result), stage (directory, limited),
  dir-reply unavailable, returned (missing, completed unavailable),
  expired, stage (closed, prepared), returned (missing, completed gone)
)
""", VFS_LIBRARY, MODULES, answers(
            "None", "DirectoryRead Retained (ShortRequest, 0)", "Some -22",
            "None", "None", "DirectoryRead Retained (ShortStaging, 0)", "None",
            "MissingDirectoryReference", "None", "None",
        ))

    def test_alias(self):
        self.compare_text(self.base + DELIVERY + f"""
copy-plan is copy (installed, (4, 0, false))
shared is share-dir (directory, current)
both is table (commit (installed, (copy-plan, report (dir-acquired shared))))
alias is ref (both, 5)
start is dir-state shared
out is transfer (offer (page, Some 48))
sent is deliver ((stage (start, prepared), Some 48), out)
prefix is finish (start, (prepared, amount sent))
next is dir-state prefix
args is listing ({HIGH + 5}, {HIGH + 32})
observed is check ((both, limit), (slot args, alias))
last is choose (args, (initial-owners, observed))
tail-query is iteration (resolve (last, (no-ref, verified (next, identify last))))
tail-plan is prepare-page (next, (tail-query, 32))
tail-page is stage (next, tail-plan)
tail-out is transfer (offer (tail-page, Some 32))
copied is deliver ((tail-page, Some 32), tail-out)
tail is finish (next, (tail-plan, amount copied))
end is dir-state tail
final is prepare-page (end, (query, 48))
eof is deliver ((stage (end, final), nothing), none)
empty-result is finish (end, (final, amount eof))
(
  alias, out, returned (sent, completed prefix), tail-out,
  returned (copied, completed tail), dir-reply empty-result,
  returned (eof, completed empty-result)
)
""", VFS_LIBRARY, MODULES, answers(
            "Some (5, 2)", display(Some(PREFIX)), "Some 48", display(Some(LAST)),
            "Some 32", "DirectoryRead Retained (DirectoryEnd, 3)", "Some 0",
        ))

    def test_independent(self):
        # A second open of the same rows starts at zero. Its first
        # serial has the same number but belongs to a different owner.
        self.compare_text(self.base + DELIVERY + """
out is transfer (offer (page, Some 48))
sent is deliver ((page, Some 48), out)
prefix is finish (directory, (prepared, amount sent))
again is allocate (installed, (false, 0))
second is open-dir (opening again, measure rows)
other is dir-state second
both is table (commit (installed, (again, report (dir-acquired second))))
args is listing (5, 48)
pair is ref (both, 5)
seen is check ((both, limit), (slot args, pair))
chosen is choose (args, (initial-owners, seen))
selected-pair is identify chosen
later is dir-state prefix
wrong is verified (later, selected-pair)
right is verified (other, selected-pair)
new-query is iteration (resolve (chosen, (no-ref, right)))
new-plan is prepare-page (other, (new-query, 48))
new-page is stage (other, new-plan)
next-plan is prepare-page (later, (query, 48))
next-page is stage (later, next-plan)
(
  current, pair, wrong, stage (other, prepared), stage (later, new-plan),
  transfer (offer (new-page, Some 48)), transfer (offer (next-page, Some 48))
)
""", VFS_LIBRARY, MODULES, answers(
            "Some (5, 1)", "Some (6, 1)", "None", "None", "None",
            display(Some(PREFIX)), display(Some(LAST)),
        ))

    def test_device_tree(self):
        source = self.snapshot_source() + MOUNT + COPY + DECIDE + INITIAL
        modules = [FIRMWARE, BOOT, POLICY, *MODULES, IDENTITIES, TREE]
        self.compare_text(source + ARGUMENTS + DIRECTORIES + SERVICE + f"""
origins is vfs descriptors slots-inherited-descriptions
propose is vfs descriptors slots-open-path
lookup-open is vfs namespace namespace-open
inputs is vfs namespace namespace-open-facts
access is vfs namespace namespace-access
selected-id is vfs namespace namespace-opening
visible is vfs namespace namespace-listing
sized is vfs dirent64 measure-listing64
verified is vfs directory directory-io-reference
done is inherit ((original, limit), (statuses, receipts))
live is after done
initial-owners is origins (done, limit)
path is copy-name (base-path append 0, 4096)
proposed is propose ((live, Some 32768), (ready? path, false))
target is lookup-open ((attached, absent, path), (opening proposed, false, false))
allowed is access (target, offered? (inputs target))
opened is open-dir (selected-id allowed, sized (entries (visible allowed)))
installed is commit (live, (proposed, report (dir-acquired opened)))
current is table installed
directory is dir-state opened
args is listing ({HIGH + 4}, {HIGH + 128})
seen is check ((current, limit), (slot args, ref (current, 4)))
first is choose (args, (initial-owners, seen))
query is iteration (resolve (first, (no-ref, verified (directory, identify first))))
prepared is prepare-page (directory, (query, 128))
page is stage (directory, prepared)
out is transfer (offer (page, Some 128))
receipt is deliver ((page, Some 128), out)
result is finish (directory, (prepared, amount receipt))
(
  answer installed, out, dir-reply result, returned (receipt, completed result)
)
""", FIRMWARE_LIBRARY + LIBRARIES, modules, answers(
            "Assigned (4, 5, 1)", display(Some(b"".join(record(*row) for row in BASE_ROWS))),
            "DirectoryRead Advanced (RecordSpan (0, 5, 128), 5)", "Some 128",
        ))


if __name__ == "__main__":
    unittest.main()
