"""TK-X64-DIRECTORY-IO-001 and TK-VFS-DIRECTORY-DELIVERY-001 on synthetic rows."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_read import ARGUMENTS, END
from test_descriptor_seek import TABLE_ONLY
from test_descriptors import DIRECTORIES, TABLE, answers
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import FILE, MAX
from test_namespace import BIN_ROWS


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
