"""TK-X64-DIRECTORY-IO-001 and TK-VFS-DIRECTORY-DELIVERY-001 on synthetic rows."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_read import ARGUMENTS, END
from test_descriptor_seek import TABLE_ONLY
from test_descriptors import DIRECTORIES, TABLE, answers
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import MAX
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
