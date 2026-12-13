"""TK-VFS-DIRECTORY-TRANSFER-001. Ordinary calls on fixed snapshots."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import SOURCE as FIRMWARE, Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER, record
from test_firmware_directory import SOURCE as BINDING
from test_firmware_identities import SOURCE as IDENTITIES
from test_firmware_namespace import BASE_ROWS, MOUNT
from test_namespace import BIN_ROWS, BOOT, EXTENDED_ROWS, OBSERVE, PREPARE, ROOT_ROWS, TREE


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

WINDOW = """
request-window is vfs directory directory-request
window-input is vfs directory directory-window-input
scan is vfs directory directory-window
accept-window is vfs directory directory-accept-window

# Supply the ordinary Topal result for the exact bounded input.
evaluate is fn (input : Optional (List Int, Int, Int, Int)) -> Optional (Int, Int, Boolean, Boolean, Boolean)
  no-result : Optional (Int, Int, Boolean, Boolean, Boolean) is None
  input
    None then no-result
    Some fields then Some (scan fields)
"""

LISTING = """
retain is vfs dirent64 dirent64-listing
open-listing is vfs directory directory-open-listing
staging is vfs directory directory-staging
pack-listing is vfs dirent64 stage-listing64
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

    def test_window_owner(self):
        # TK-VFS-DIRECTORY-WINDOW-OWNER-001. A short request wins if both
        # limits are short. A page ending at the last record is not EOF.
        self.compare_text(SERVICE + WINDOW + OPEN + """
short is request-window (state shared, (11, 1, 23, 23))
small is request-window (state shared, (11, 1, 24, 23))
full is request-window (state shared, (11, 2, 80, 80))
a is accept-window (state shared, (short, evaluate (window-input short)))
b is accept-window (state shared, (small, evaluate (window-input small)))
c is accept-window (state shared, (full, evaluate (window-input full)))
done is finish (state shared, (c, Some 80))
end is request-window (state done, (11, 1, 0, 0))
d is accept-window (state done, (end, evaluate (window-input end)))
(
  span a, span b, span c, span d,
  reply (finish (state shared, (a, Some 24))),
  reply (finish (state shared, (b, Some 24))),
  reply done, reply (finish (state done, (d, Some 0)))
)
""", VFS_LIBRARY, [CURSOR], (
            "(None, None, Some (0, 3, 80), None, DirectoryRead Retained (ShortRequest, 0), "
            "DirectoryRead Retained (ShortStaging, 0), DirectoryRead Advanced "
            "(RecordSpan (0, 3, 80), 3), DirectoryRead Retained (DirectoryEnd, 3))"
        ))

    def test_window_rejections(self):
        # Each fixed reply must fail before encoding and leave both aliases
        # at the same index even if handed a matching byte confirmation.
        cases = [
            (48, 80, None),
            (48, 80, (2, 48, False, False, False)),
            (48, 80, (2, 48, True, True, False)),
            (48, 80, (2, 48, True, False, True)),
            (48, 80, (2, 47, True, False, False)),
            (48, 80, (1, 24, True, False, False)),
            (48, 80, (3, 80, True, False, False)),
            (80, 48, (3, 80, True, False, False)),
            (48, 80, (-1, 0, True, False, False)),
            (48, 80, (2**64 - 1, 48, True, False, False)),
            (48, 80, (0, 0, True, False, False)),
            (23, 23, (0, 0, True, False, False)),
            (24, 23, (0, 0, True, False, True)),
        ]
        lines, checks = [], []
        for i, (limit, space, fields) in enumerate(cases):
            candidate = "missing-window" if fields is None else display(Some(fields))
            count = 48 if fields is None else fields[1]
            lines.extend([
                f"q{i} is request-window (state shared, (11, 1, {limit}, {space}))",
                f"p{i} is accept-window (state shared, (q{i}, {candidate}))",
                f"r{i} is finish (state shared, (p{i}, Some {count}))",
            ])
            checks.append(f"(span p{i}, reply r{i}, state r{i})")
        missing = "missing-window : Optional (Int, Int, Boolean, Boolean, Boolean) is None"
        body = "\n".join([missing, *lines, "(" + ",\n ".join(checks) + ")", ""])
        unchanged = f"LiveDirectory (11, WidthsOnly {display([24, 24, 32])}, 0, 3, {display([1, 2])})"
        expected = [f"(None, InvalidDirectoryWindow, {unchanged})"] * len(cases)
        self.compare_text(SERVICE + WINDOW + OPEN + body, VFS_LIBRARY, [CURSOR],
                          "(" + ", ".join(expected) + ")")

    def test_window_stale(self):
        # Changing the record order preserves the span and aggregate size.
        self.compare_text(SERVICE + WINDOW + """
original : List Int is Entry (24, Entry (40, Entry (24, Empty)))
reordered : List Int is Entry (40, Entry (24, Entry (24, Empty)))
opened is begin (11, original)
shared is duplicate (state opened, (11, 1))
different is begin (11, reordered)
q is request-window (state shared, (11, 1, 64, 80))
answer is evaluate (window-input q)
ready is accept-window (state shared, (q, answer))
changed is accept-window (state different, (q, answer))
old is finish (state different, (ready, Some 64))
plain is prepare (state shared, (11, 1, 64, 80))
also-old is finish (state different, (plain, Some 64))
first is prepare (state shared, (11, 2, 24, 80))
advanced is finish (state shared, (first, Some 24))
late is accept-window (state advanced, (q, answer))
closed is close (state advanced, (11, 1))
gone is accept-window (state closed, (q, answer))
lost is request-window (state closed, (11, 1, 64, 80))
released is close (state closed, (11, 2))
expired is accept-window (state released, (q, answer))
(
  span ready, span changed, reply (finish (state different, (changed, Some 64))),
  reply old, reply also-old, state old,
  span late, reply (finish (state advanced, (late, Some 64))),
  span gone, reply (finish (state closed, (gone, Some 64))), window-input lost,
  reply (finish (state released, (expired, Some 64)))
)
""", VFS_LIBRARY, [CURSOR], (
            "(Some (0, 2, 64), None, StaleDirectoryPlan, StaleDirectoryPlan, StaleDirectoryPlan, "
            f"LiveDirectory (11, WidthsOnly {display([40, 24, 24])}, 0, 2, {display([1])}), "
            "None, StaleDirectoryPlan, None, NoDirectoryReference, None, NoDirectoryReference)"
        ))

    def test_window_transport(self):
        # Capacity belongs to this transport. Reject even an apparently
        # correct bounded prefix when the complete listing would not fit.
        self.compare_text(SERVICE + WINDOW + f"""
limit : Int is 18446744073709551615
rows : List Int is {display([65535] * 64)}
extra is rows append 24
wide : List Int is Entry (24, Entry (65536, Empty))
opened is begin (11, rows)
longer is begin (12, extra)
wider is begin (13, wide)
fit is request-window (state opened, (11, 1, limit, limit))
large is request-window (state longer, (12, 1, 4194240, limit))
over is request-window (state wider, (13, 1, 24, 24))
negative is request-window (state opened, (11, 1, -1, 24))
excess is request-window (state opened, (11, 1, 24, limit + 1))
unknown is request-window (state opened, (12, 1, limit, limit))
good is accept-window (state opened, (fit, evaluate (window-input fit)))
bad is accept-window (state longer, (large, Some (64, 4194240, true, false, false)))
tail is accept-window (state wider, (over, Some (1, 24, true, false, false)))
absent is accept-window (state opened, (unknown, Some (64, 4194240, true, false, false)))
plain is prepare (state longer, (12, 1, limit, limit))
(
  span good, window-input large, window-input over, window-input negative,
  window-input excess, window-input unknown, span bad, span tail,
  reply (finish (state longer, (bad, Some 4194240))),
  reply (finish (state wider, (tail, Some 24))),
  reply (finish (state opened, (absent, Some 4194240))), span plain
)
""", VFS_LIBRARY, [CURSOR], (
            f"(Some (0, 64, {64 * 65535}), None, None, None, None, None, None, None, "
            "InvalidDirectoryWindow, InvalidDirectoryWindow, NoDirectoryReference, "
            f"Some (0, 65, {64 * 65535 + 24}))"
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

    def test_retained_rows(self):
        # TK-VFS-DIRECTORY-LISTING-001. Only the unselected last record
        # differs. All five listings measure [24, 24, 24].
        base = [(3, 1, 4, b"."), (3, 2, 4, b"..")]
        rows = [*base, (4, 3, 4, b"bin")]
        lines = [
            self.bind_rows("rows", rows),
            "original is open-listing (11, retain rows)",
            "q is request-window (state original, (11, 1, 48, 80))",
            "answer is evaluate (window-input q)",
            "ready is accept-window (state original, (q, answer))",
            "copied is duplicate (state original, (11, 1))",
            "closed is close (state copied, (11, 1))",
            "released is close (state closed, (11, 2))",
        ]
        checks = [
            "pack-listing (staging (state copied, ready))",
            "staging (state closed, ready)", "staging (state released, ready)", "released",
        ]
        expected = [
            display(Some(b"".join(record(*row) for row in base))),
            "None", "None", "DirectoryResult (InactiveDirectory, DirectoryReleased)",
        ]
        for i, changed in enumerate([
            (9, 3, 4, b"bin"), (4, 5, 4, b"bin"), (4, 3, 8, b"bin"), (4, 3, 4, b"lib"),
        ]):
            lines.extend([
                self.bind_rows(f"rows{i}", [*base, changed]),
                f"current{i} is state (open-listing (11, retain rows{i}))",
                f"late{i} is accept-window (current{i}, (q, answer))",
                f"after{i} is finish (current{i}, (ready, Some 48))",
                f"fresh{i} is prepare (state after{i}, (11, 1, 72, 72))",
            ])
            checks.extend([
                f"reply (finish (current{i}, (late{i}, Some 48)))",
                f"staging (current{i}, ready)", f"reply after{i}",
                f"pack-listing (staging (state after{i}, fresh{i}))",
            ])
            expected.extend([
                "StaleDirectoryPlan", "None", "StaleDirectoryPlan",
                display(Some(b"".join(record(*row) for row in [*base, changed]))),
            ])
        body = "\n".join([*lines, "(" + ",\n ".join(checks) + ")", ""])
        self.compare_text(SERVICE + WINDOW + LISTING + body, VFS_LIBRARY, [CURSOR, ENCODER],
                          "(" + ", ".join(expected) + ")")

    def test_listing_validation(self):
        # Widths [32, 24] have the same total as the actual [24, 32].
        # A wrong width outside the requested span must also fail.
        rows = [(3, 1, 4, b"."), (5, 2, 8, b"busybox")]
        self.compare_text(SERVICE + LISTING + f"""
{self.bind_rows("rows", rows)}
empty : List (Int, Int, Int, List Int) is Empty
{self.bind_rows("invalid", [(3, 1, 4, b"/")])}
one : List Int is {display([24])}
wrong : List Int is {display([32, 24])}
changed is one append 24
sizes is one append 32
plain is begin (11, sizes)
unbound is prepare (state plain, (11, 1, 56, 56))
blank is open-listing (12, retain empty)
end is prepare (state blank, (12, 1, 24, 24))
(
  reply (open-listing (9, retain invalid)),
  reply (open-listing (0, retain rows)),
  reply (open-listing (11, Some (rows, one))),
  reply (open-listing (11, Some (rows, one append 0))),
  staging (state plain, unbound), staging (state blank, end),
  reply (finish (state blank, (end, missing))),
  pack-listing (Some (rows, wrong, 0, 2, 56)),
  pack-listing (Some (rows, changed, 0, 1, 24)),
  pack-listing (Some (rows, sizes, 0, 1, 24))
)
""", VFS_LIBRARY, [CURSOR, ENCODER], (
            "(" + "InvalidSnapshot, " * 4 + "None, None, DirectoryRead Retained (DirectoryEnd, 0), "
            + f"None, None, {display(Some(record(*rows[0])))})"
        ))

    def bind_rows(self, label, rows):
        # Only the fixed examples in this test become caller literals.
        previous = f"{label}-empty"
        bindings = [f"{previous} : List (Int, Int, Int, List Int) is Empty"]
        for i, (inode, cookie, kind, name) in enumerate(rows):
            key = self.bind_bytes(f"{label}x{i}", name, bindings)
            current = f"{label}-row{i}"
            bindings.append(f"{current} is {previous} append ({inode}, {cookie}, {kind}, {key})")
            previous = current
        bindings.append(f"{label} is {previous}")
        return "\n".join(bindings)

    def check_pages(self, tree, path, rows):
        # TOPAL-SYSTEMS-STATIC-PROCESS-DIRECTORY-READ-001.
        body = PREPARE + OBSERVE + f"""
path : List Int is {display(path)}
found is lookup ({tree}, (absent, path))
bound is entries (children ({tree}, found))
"""
        self.transfer_pages(body, LINUX_LIBRARY + VFS_LIBRARY, [BOOT, CURSOR, ENCODER, TREE], rows)

    def transfer_pages(self, caller, libraries, modules, rows):
        encoded = [record(*row) for row in rows]
        prefix, suffix = b"".join(encoded[:2]), b"".join(encoded[2:])
        self.assertEqual(len(prefix), 48)
        expected = (
            Some(list(map(len, encoded))), Some(prefix), Some(suffix), Some(suffix),
            None, None, None,
        )
        self.compare_application(SERVICE + WINDOW + LISTING + caller + """
measure is vfs dirent64 measure-listing64
stage is vfs dirent64 stage-dirents64

saved-widths is fn ((items : List (Int, Int, Int, List Int), sizes : List Int)) -> Optional List Int
  Some sizes

measured-widths is fn (listing : Optional (List (Int, Int, Int, List Int), List Int)) -> Optional List Int
  missing : Optional List Int is None
  listing
    None then missing
    Some pair then saved-widths pair

wrong-count is fn (result : Optional List (Int, Int, Int, List Int)) -> Optional List Int
  missing : Optional List Int is None
  result
    None then missing
    Some items then stage (items, Some (0, 2, 47))

# The synthetic receiver confirms only an accepted page.
count-bytes is fn (bytes : List Int) -> Int
  size : Int is entry-count bytes
  size

accepted is fn (page : Optional List Int) -> Optional Int
  absent : Optional Int is None
  page
    Some bytes then Some (count-bytes bytes)
    None then absent

retained is measure bound
sizes is measured-widths retained
opened is open-listing (11, retained)
shared is duplicate (state opened, (11, 1))
pending is request-window (state shared, (11, 1, 71, 80))
first is accept-window (state shared, (pending, evaluate (window-input pending)))
prefix is pack-listing (staging (state shared, first))
done is finish (state shared, (first, accepted prefix))
later is request-window (state done, (11, 2, 80, 80))
second is accept-window (state done, (later, evaluate (window-input later)))
rejected is pack-listing (staging (state done, second))
failed is finish (state done, (second, missing))
closed is close (state failed, (11, 2))
late is accept-window (state closed, (later, evaluate (window-input later)))
retry is request-window (state closed, (11, 1, 80, 80))
again is accept-window (state closed, (retry, evaluate (window-input retry)))
suffix is pack-listing (staging (state closed, again))
last is finish (state closed, (again, accepted suffix))
end is request-window (state last, (11, 1, 80, 80))
eof is accept-window (state last, (end, evaluate (window-input end)))
(
  sizes, prefix, rejected, suffix,
  pack-listing (staging (state closed, late)), pack-listing (staging (state last, eof)),
  wrong-count bound
)
""", libraries, modules, expected)

    def test_root(self):
        self.check_pages("initial", b"/", ROOT_ROWS)

    def test_root_with_tmp(self):
        self.check_pages("mounted", b"/tmp/..", EXTENDED_ROWS)

    def test_absent_listing(self):
        # A regular object, delegated directory or missing path cannot
        # supply a local listing. Only a genuine empty table can open.
        self.compare_text(SERVICE + LISTING + PREPARE + OBSERVE + f"""
measure is vfs dirent64 measure-listing64
none : List (Int, Int, Int, List Int) is Empty
name : List Int is {display(b"/missing")}
file is entries (children (mounted, observe (mounted, Some 5)))
other is entries (children (mounted, observe (mounted, Some 6)))
unknown is entries (children (mounted, lookup (mounted, (absent, name))))
(
  reply (open-listing (11, measure file)),
  reply (open-listing (11, measure other)),
  reply (open-listing (11, measure unknown)),
  reply (open-listing (11, measure (Some none)))
)
""", LINUX_LIBRARY + VFS_LIBRARY, [BOOT, CURSOR, ENCODER, TREE],
                          "(InvalidSnapshot, InvalidSnapshot, InvalidSnapshot, DirectoryReference (11, 1))")

    def test_bin(self):
        self.check_pages("mounted", b"/bin/../bin//.", BIN_ROWS)

    def test_device_tree(self):
        body = self.bound_snapshot()
        modules = [FIRMWARE, BINDING, CURSOR, ENCODER, IDENTITIES]
        self.transfer_pages(body, FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY, modules, BASE_ROWS)

    def test_mounted_device_tree(self):
        body = self.snapshot_source() + MOUNT + """
bound is entries (children (attached, base-object))
"""
        modules = [FIRMWARE, BOOT, CURSOR, ENCODER, IDENTITIES, TREE]
        self.transfer_pages(body, FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY, modules, BASE_ROWS)


if __name__ == "__main__":
    unittest.main()
