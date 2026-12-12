"""TK-VFS-DIRECTORY-TRANSFER-001. Ordinary calls on fixed snapshots."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import SOURCE as FIRMWARE, Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER, record
from test_firmware_directory import SOURCE as BINDING
from test_firmware_identities import SOURCE as IDENTITIES


SERVICE = """
begin is vfs directory directory-open
duplicate is vfs directory directory-duplicate
close is vfs directory directory-close
state is vfs directory directory-state
reply is vfs directory directory-reply
prepare is vfs directory directory-prepare
span is vfs directory directory-span
finish is vfs directory directory-finish
missing : Optional Int is None
"""

OPEN = """
sizes : List Int is Entry (24, Entry (24, Entry (32, Empty)))
opened is begin (11, sizes)
shared is duplicate (state opened, (11, 1))
"""


class DirectoryTransfer(PublishedComparison):
    def test_window(self):
        # TK-VFS-DIRECTORY-WINDOW-001. A later 24-byte entry cannot fill
        # the gap left when 40 bytes fail to fit. Check every result field.
        self.compare_application("""
select-page is vfs directory directory-window
empty : List Int is Empty
rows : List Int is Entry (24, Entry (40, Entry (24, Empty)))
bad-tail is rows append 0
bad-head : List Int is Entry (-1, Entry (24, Empty))
(
  select-page (rows, 0, 48, 96), select-page (rows, 0, 96, 48),
  select-page (rows, 1, 39, 39), select-page (rows, 1, 40, 39),
  select-page (rows, 1, 64, 64), select-page (rows, 3, 0, 0),
  select-page (rows, 4, 0, 0), select-page (empty, 0, 0, 0),
  select-page (bad-tail, 0, 48, 96), select-page (bad-tail, 4, 0, 0),
  select-page (bad-head, 1, 96, 96), select-page (rows, 0, -1, 96),
  select-page (rows, 0, 96, -1), select-page (rows, -1, 96, 96)
)
""", VFS_LIBRARY, [CURSOR], (
            (1, 24, True, False, False), (1, 24, True, False, False),
            (1, 0, True, False, True), (1, 0, True, False, False),
            (3, 64, True, False, False), (3, 0, True, True, False),
            (4, 0, False, False, False), (0, 0, True, True, False),
            (0, 0, False, False, False), (4, 0, False, False, False),
            (1, 0, False, False, False), (0, 0, False, False, False),
            (0, 0, False, False, False), (-1, 0, False, False, False),
        ))

    def test_window_extent(self):
        # The adapter's input capacity must never truncate the VFS source.
        self.compare_application(f"""
rows64 : List Int is {display([65535] * 64)}
rows65 is rows64 append 65535
select-page is vfs directory directory-window
limit : Int is 18446744073709551615
(
  select-page (rows64, 0, limit, limit),
  select-page (rows64, 0, 4194239, limit),
  select-page (rows64, limit, limit, limit),
  select-page (rows65, 64, limit, limit)
)
""", VFS_LIBRARY, [CURSOR], (
            (64, 64 * 65535, True, False, False),
            (63, 63 * 65535, True, False, False),
            (2**64 - 1, 0, False, False, False),
            (65, 65535, True, False, False),
        ))

    def test_numeric_decisions(self):
        # TK-VFS-DIRECTORY-PREDICATES-001. The exact sum can need 65 bits.
        self.compare_application("""
fits is vfs directory directory-fits?
complete is vfs directory directory-complete?
limit : Int is 18446744073709551615
(
  fits (24, 24, 48, 48), fits (24, 24, 47, 48), fits (24, 24, 48, 47),
  fits (0, 0, 48, 48), fits (-1, 24, 48, 48), fits (24, -1, 48, 48),
  fits (0, limit, limit, limit), fits (limit, 1, limit, limit),
  fits (limit, limit, limit, limit), fits (limit, 1, limit + 1, limit + 1),
  complete (0, 0), complete (-1, -1), complete (48, 47),
  complete (48, 49), complete (limit, limit)
)
""", VFS_LIBRARY, [CURSOR], (
            True, False, False, False, False, False,
            True, False, False, True, False, False, False, False, True,
        ))

    def test_completion(self):
        self.compare_text(SERVICE + OPEN + """
planned is prepare (state shared, (11, 1, 79, 80))
failed is finish (state shared, (planned, missing))
retry is prepare (state failed, (11, 2, 79, 80))
done is finish (state failed, (retry, Some 48))
later is prepare (state done, (11, 1, 80, 80))
(span planned, reply failed, span retry, reply done, span later)
""", VFS_LIBRARY, [CURSOR], (
            "(Some (0, 2, 48), DirectoryRead Retained (RecordSpan (0, 2, 48), 0), "
            "Some (0, 2, 48), DirectoryRead Advanced (RecordSpan (0, 2, 48), 2), "
            "Some (2, 3, 32))"
        ))

    def test_wrong_counts(self):
        # A partial confirmation can be exactly one record and still fall
        # short of the selected two. Never advance on an inconsistent count.
        self.compare_text(SERVICE + OPEN + """
planned is prepare (state shared, (11, 1, 80, 48))
negative is finish (state shared, (planned, Some -1))
zero is finish (state negative, (planned, Some 0))
one is finish (state zero, (planned, Some 24))
less is finish (state one, (planned, Some 47))
more is finish (state less, (planned, Some 49))
fresh is prepare (state more, (11, 2, 80, 48))
done is finish (state more, (fresh, Some 48))
(reply negative, reply zero, reply one, reply less, reply more, reply done)
""", VFS_LIBRARY, [CURSOR], (
            "(" + "DirectoryRead Retained (RecordSpan (0, 2, 48), 0), " * 5
            + "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2))"
        ))

    def test_changed_description(self):
        # Supply stale observations directly to the pure transition.
        # A changed plan at the same index must also be rejected.
        self.compare_text(SERVICE + OPEN + """
old is prepare (state shared, (11, 1, 48, 80))
second is prepare (state shared, (11, 2, 24, 80))
first is finish (state shared, (second, Some 24))
stale is finish (state first, (old, Some 48))
next is prepare (state stale, (11, 1, 80, 80))
closed is close (state stale, (11, 1))
late is finish (state closed, (next, Some 56))
survivor is prepare (state late, (11, 2, 80, 80))
other is begin (12, sizes)
foreign is finish (state other, (old, Some 48))
different : List Int is Entry (48, Entry (32, Empty))
inconsistent is begin (11, different)
changed is finish (state inconsistent, (old, Some 48))
current is prepare (state changed, (11, 1, 48, 80))
(
  reply stale, span next, reply late, span survivor,
  reply foreign, reply changed, span current
)
""", VFS_LIBRARY, [CURSOR], (
            "(StaleDirectoryPlan, Some (1, 3, 56), NoDirectoryReference, "
            "Some (1, 3, 56), NoDirectoryReference, StaleDirectoryPlan, Some (0, 1, 48))"
        ))

    def test_no_span(self):
        self.compare_text(SERVICE + OPEN + """
unknown is prepare (state shared, (12, 1, -1, -1))
bad is prepare (state shared, (11, 1, -1, 48))
short is prepare (state shared, (11, 2, 23, 80))
small is prepare (state shared, (11, 2, 80, 23))
page is prepare (state shared, (11, 1, 80, 80))
done is finish (state shared, (page, Some 80))
eof is prepare (state done, (11, 2, 0, 0))
(
  span unknown, span bad, span short, span small, span eof,
  reply (finish (state shared, (unknown, Some 24))),
  reply (finish (state shared, (bad, Some 24))),
  reply (finish (state shared, (short, Some 24))),
  reply (finish (state shared, (small, Some 24))),
  reply (finish (state done, (eof, Some 0)))
)
""", VFS_LIBRARY, [CURSOR], (
            "(None, None, None, None, None, NoDirectoryReference, "
            "DirectoryRead Retained (InvalidDirectoryInput, 0), "
            "DirectoryRead Retained (ShortRequest, 0), DirectoryRead Retained (ShortStaging, 0), "
            "DirectoryRead Retained (DirectoryEnd, 3))"
        ))

    def check_pages(self, rows):
        # TOPAL-SYSTEMS-STATIC-PROCESS-DIRECTORY-READ-001. The only caller
        # literals here are the fixed root and bin rows below.
        bindings = ["empty : List (Int, Int, Int, List Int) is Empty"]
        previous = "empty"
        for i, (inode, cookie, kind, name) in enumerate(rows):
            key = self.bind_bytes(i, name, bindings)
            bindings.append(f"row{i} is {previous} append ({inode}, {cookie}, {kind}, {key})")
            previous = f"row{i}"
        bindings.append(f"items is {previous}")
        self.transfer_pages("\n".join(bindings), VFS_LIBRARY, [CURSOR, ENCODER], rows)

    def transfer_pages(self, caller, libraries, modules, rows):
        encoded = [record(*row) for row in rows]
        prefix, suffix = b"".join(encoded[:2]), b"".join(encoded[2:])
        self.assertEqual(len(prefix), 48)
        expected = (
            Some(list(map(len, encoded))), Some(prefix), Some(suffix), Some(suffix),
            None, None, None,
        )
        self.compare_application(SERVICE + caller + """
measure is vfs dirent64 dirent64-widths
stage is vfs dirent64 stage-dirents64

for-open is fn (result : Optional List Int) -> List Int
  invalid : List Int is Empty
  result
    None then invalid append 0
    Some sizes then sizes

# The synthetic receiver confirms only an accepted page.
count-bytes is fn (bytes : List Int) -> Int
  size : Int is entry-count bytes
  size

accepted is fn (page : Optional List Int) -> Optional Int
  absent : Optional Int is None
  page
    Some bytes then Some (count-bytes bytes)
    None then absent

sizes is measure items
opened is begin (11, for-open sizes)
shared is duplicate (state opened, (11, 1))
first is prepare (state shared, (11, 1, 71, 80))
prefix is stage (items, span first)
done is finish (state shared, (first, accepted prefix))
second is prepare (state done, (11, 2, 80, 80))
rejected is stage (items, span second)
failed is finish (state done, (second, missing))
closed is close (state failed, (11, 2))
late is prepare (state closed, (11, 2, 80, 80))
again is prepare (state closed, (11, 1, 80, 80))
suffix is stage (items, span again)
last is finish (state closed, (again, accepted suffix))
eof is prepare (state last, (11, 1, 80, 80))
(
  sizes, prefix, rejected, suffix,
  stage (items, span late), stage (items, span eof), stage (items, Some (0, 2, 47))
)
""", libraries, modules, expected)

    def test_root(self):
        self.check_pages([(3, 1, 4, b"."), (3, 2, 4, b".."), (4, 3, 4, b"bin")])

    def test_bin(self):
        self.check_pages([(4, 1, 4, b"."), (3, 2, 4, b".."), (5, 3, 8, b"busybox")])

    def test_device_tree(self):
        body = self.bound_snapshot() + """
require-rows is fn (result : Optional List (Int, Int, Int, List Int)) -> List (Int, Int, Int, List Int)
  empty : List (Int, Int, Int, List Int) is Empty
  result
    None then empty
    Some rows then rows

items is require-rows bound
"""
        modules = [FIRMWARE, BINDING, CURSOR, ENCODER, IDENTITIES]
        self.transfer_pages(body, FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY, modules, [
            (101, 1, 4, b"."), (20, 2, 4, b".."), (103, 3, 8, b"flag"),
            (104, 4, 8, b"zero"), (102, 5, 4, b"port@2"),
        ])


if __name__ == "__main__":
    unittest.main()
