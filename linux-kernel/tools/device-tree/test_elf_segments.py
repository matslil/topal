"""TK-LINUX-ELF-SEGMENTS-001. Logical contents of two read-only layouts."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_placement import pages, source_rows


MAIN = (8, 41, 256, 3, 0, 64, 3)
PEER = (5, 42, 120, 3, 0, 64, 1)
ROWS = [(0, 4, 3, 4099, 5, 8, 4096), (2, 4, 120, 8312, 0, 2, 4096)]
OTHER = [(0, 4, 1, 1, 1, 1, 4096)]
MISSING = "NoSegmentPlan"
UNCONFIRMED = "UnconfirmedSegments"
FIRST = (7, 8, 41, 0, 0, 3, False)
READ = (7, 8, 41, 3, 3)
BASE = f"""
place is policy elf-loads place-program
begin is policy elf-loads segment-start
ask is policy elf-loads segment-next
accept is policy elf-loads segment-confirm
finished? is policy elf-loads segments-complete?
result is policy elf-loads segment-result
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
unused : List (Int, Int) is Empty
initial : List (Int, Int, Int) is Empty
one is unused append (8, 41)
both is one append (5, 42)
first is initial append (8, 41, 256)
files is first append (5, 42, 120)
main is {source_rows(MAIN, ROWS)}
peer is {source_rows(PEER, OTHER)}
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
no-offer : Optional (Int, Int, Int) is None
direct is place ((one, main, no-input), (Some (8, 41, 4096), no-offer, 4096, 4096, 16384, unused))
offers is (Some (8, 41, 4096), Some (5, 42, 12288), 4096, 4096, 16384, unused)
layout is place ((both, main, peer), offers)
plan is begin (layout, (files, 7, 12, 3))
a is ask (plan, files)
abc : List Int is {display(b"abc")}
de : List Int is {display(b"de")}
z : List Int is {display(b"z")}
zeros : List Int is {display(bytes(3))}
two : List Int is {display(bytes(2))}
absent : Optional List Int is None
no-ticket : Optional (Int, Int, Int, Int, Int) is None
reply is (part is a part, ticket is a read, bytes is Some abc, observed is Some abc)
"""
PIECES = """
after-a is accept ((plan, files), reply)
b is ask (after-a, files)
after-b is accept ((after-a, files), (part is b part, ticket is b read, bytes is Some de, observed is Some de))
c is ask (after-b, files)
tail is (part is c part, ticket is no-ticket, bytes is absent, observed is Some zeros)
after-c is accept ((after-b, files), tail)
d is ask (after-c, files)
after-d is accept ((after-c, files), tail with (part is d part, observed is Some two))
e is ask (after-d, files)
last is (part is e part, ticket is e read, bytes is Some z, observed is Some z)
end is accept ((after-d, files), last)
remaining is ask (end, files)
"""


class ElfSegments(PublishedComparison):
    show_stages = True

    def compare_segments(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = BASE + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_file_spans(self):
        # TK-DEC-627. After c, the second row has displacement zero
        # again. After d, only the interpreter remains.
        primary = (8, 41, 256, 4096, 3, [(3, 5), (120, 0)])
        peer = (5, 42, 120, 4096, 3, [(1, 1)])
        repeated = [ROWS[0], (2, 4, 3, 8195, 2, 6, 4096)]
        self.compare_segments([
            ("pair (spans (plan, files))", display((Some(primary), Some(peer)))),
            ("pair (spans (single, first))", display((Some(primary), None))),
            ("pair (spans (again, first))", display((Some((8, 41, 256, 4096, 1, [(3, 5), (3, 2)])), None))),
            *((f"pair (spans ({state}, {versions}))", "(None, None)") for state, versions in (
                ("plan", "first"), ("plan", "reversed"), ("plan", "stale"),
                ("after-a", "files"), ("after-c", "files"), ("after-d", "files"),
                ("end", "files"), ("invalid", "files"),
            )),
            ("a read", display(Some(READ))),
        ], PIECES + f"""
spans is policy elf-loads segment-file-spans
pair : Function is {{ report }} (report main, report interpreter)
single is begin (direct, (first, 7, 12, 3))
reversed is initial append (5, 42, 120) append (8, 41, 256)
stale is first append (5, 42, 119)
invalid is begin (layout, (files, 7, 12, 0))
repeated is {source_rows(MAIN, repeated)}
twice is place ((one, repeated, no-input), (Some (8, 41, 4096), no-offer, 4096, 4096, 16384, unused))
again is begin (twice, (first, 7, 16, 1))
""")

    def test_pair(self):
        main = pages(MAIN, 0, None, None, [
            (0, 4, 3, 8, 4099, 4104, 4107, 4096, 8192, 4096),
            (2, 4, 120, 120, 8312, 8312, 8314, 8192, 12288, 4096),
        ])
        peer = pages(PEER, 12288, None, None, [
            (0, 4, 1, 2, 12289, 12290, 12290, 12288, 16384, 4096),
        ])
        self.compare_segments([
            ("a part", display(Some(FIRST))),
            ("a read", display(Some(READ))),
            ("a destination", display(Some((4096, 4096, 3, 4)))),
            ("b destination", display(Some((4096, 4096, 6, 4)))),
            ("c destination", display(Some((4096, 4096, 8, 4)))),
            ("d destination", display(Some((8192, 4096, 120, 4)))),
            ("e destination", display(Some((12288, 4096, 1, 4)))),
            ("b part", display(Some((8, 8, 41, 0, 3, 2, False)))),
            ("b read", display(Some((8, 8, 41, 6, 2)))),
            ("c part", display(Some((9, 8, 41, 0, 5, 3, True)))),
            ("c read", "None"),
            ("d part", display(Some((10, 8, 41, 2, 0, 2, True)))),
            ("d read", "None"),
            ("e part", display(Some((11, 5, 42, 0, 0, 1, False)))),
            ("e read", display(Some((11, 5, 42, 1, 1)))),
            ("finished? (after-d, files)", "false"),
            ("finished? (end, files)", "true"),
            ("finished? (end, first)", "false"),
            ("result (after-d, files)", UNCONFIRMED),
            ("result (end, first)", UNCONFIRMED),
            ("result (end, files)", f"PairedPages ({main}, {peer})"),
            ("remaining part", "None"),
            ("remaining read", "None"),
            ("remaining destination", "None"),
            ("accept ((end, files), last)", MISSING),
        ], PIECES)

    def test_file_boundary(self):
        # Five stored bytes starting two bytes before a 16 KiB boundary.
        info = (8, 41, 16387, 3, 0, 64, 1)
        rows = [(0, 6, 16382, 32766, 5, 5, 16384)]
        self.compare_segments([
            ("sources main",
             display(Some((8, 41, 16387, 16384, 64, [(16382, 5)])))),
            ("p part", display(Some((11, 8, 41, 0, 0, 2, False)))),
            ("p read", display(Some((11, 8, 41, 16382, 2)))),
            ("p destination", display(Some((49152, 16384, 16382, 6)))),
            ("q part", display(Some((12, 8, 41, 0, 2, 3, False)))),
            ("q read", display(Some((12, 8, 41, 16384, 3)))),
            ("q destination", display(Some((65536, 16384, 0, 6)))),
            ("finished? (both-pages, only)", "true"),
            ("changed destination", "None"),
            ("accept ((limited, only), left)", MISSING),
            ("accept ((start, only), joined)", MISSING),
        ], f"""
only is initial append (8, 41, 16387)
input is {source_rows(info, rows)}
chosen is place ((one, input, no-input), (Some (8, 41, 49152), no-offer, 16384, 0, 81920, unused))
start is begin (chosen, (only, 11, 13, 64))
sources is policy elf-loads segment-file-spans (start, only)
limited is begin (chosen, (only, 11, 12, 64))
p is ask (start, only)
left is (part is p part, ticket is p read, bytes is Some de, observed is Some de)
joined is (part is Some (11, 8, 41, 0, 0, 5, false), ticket is Some (11, 8, 41, 16382, 5), bytes is Some (de concat abc), observed is Some (de concat abc))
one-page is accept ((start, only), left)
q is ask (one-page, only)
changed is ask (one-page, first)
both-pages is accept ((one-page, only), reply with (part is q part, ticket is q read))
""")

    def test_zero_boundary(self):
        # A downward displacement. The first page ends inside the zero tail.
        info = (8, 41, 4094, 3, 0, 64, 1)
        rows = [(0, 4, 4092, 12284, 2, 7, 4096)]
        self.compare_segments([
            ("p read", display(Some((1, 8, 41, 4092, 2)))),
            ("p destination", display(Some((4096, 4096, 4092, 4)))),
            ("q part", display(Some((2, 8, 41, 0, 2, 2, True)))),
            ("q destination", display(Some((4096, 4096, 4094, 4)))),
            ("r part", display(Some((3, 8, 41, 0, 4, 3, True)))),
            ("r destination", display(Some((8192, 4096, 0, 4)))),
            ("q read", "None"),
            ("r read", "None"),
            ("finished? (complete, only)", "true"),
        ], f"""
only is initial append (8, 41, 4094)
input is {source_rows(info, rows)}
chosen is place ((one, input, no-input), (Some (8, 41, 4096), no-offer, 4096, 4096, 16384, unused))
start is begin (chosen, (only, 1, 4, 8))
p is ask (start, only)
left is (part is p part, ticket is p read, bytes is Some de, observed is Some de)
loaded is accept ((start, only), left)
q is ask (loaded, only)
fill is (part is q part, ticket is no-ticket, bytes is absent, observed is Some two)
after is accept ((loaded, only), fill)
r is ask (after, only)
complete is accept ((after, only), fill with (part is r part, observed is Some zeros))
""")

    def test_positions(self):
        # Same file, row and byte values. Only the positions and tickets differ.
        info = (8, 41, 256, 3, 0, 64, 1)
        rows = [(0, 4, 3, 3, 3, 3, 4096)]

        def direct(position):
            row = (0, 4, 3, 6, position + 3, position + 6, position + 6,
                   position, position + 4096, 4096)
            return "DirectPages " + pages(info, position, None, None, [row])

        self.compare_segments([
            ("low-part read", display(Some((20, 8, 41, 3, 3)))),
            ("high-part read", display(Some((21, 8, 41, 3, 3)))),
            ("result (low-plan, first)", UNCONFIRMED),
            ("result (wrong, first)", UNCONFIRMED),
            ("result (lower, first)", direct(4096)),
            ("result (higher, first)", direct(8192)),
            ("result (higher, files)", UNCONFIRMED),
            ("result (lower, initial)", UNCONFIRMED),
            ("begin (result (wrong, first), (first, 22, 23, 3))", MISSING),
            ("policy elf-loads program-startup (result (wrong, first))", "None"),
        ], f"""
input is {source_rows(info, rows)}
low is place ((one, input, no-input), (Some (8, 41, 4096), no-offer, 4096, 4096, 12288, unused))
high is place ((one, input, no-input), (Some (8, 41, 8192), no-offer, 4096, 4096, 12288, unused))
low-plan is begin (low, (first, 20, 21, 3))
high-plan is begin (high, (first, 21, 22, 3))
low-part is ask (low-plan, first)
high-part is ask (high-plan, first)
left is reply with (part is low-part part, ticket is low-part read)
right is reply with (part is high-part part, ticket is high-part read)
lower is accept ((low-plan, first), left)
higher is accept ((high-plan, first), right)
wrong is accept ((high-plan, first), left)
""")

    def test_bounds(self):
        invalid = ["(files, 0, 12, 3)", "(files, 7, 7, 3)", "(files, 7, 6, 3)",
                   "(files, 7, 12, 0)", "(files, 7, 12, -1)", "(first, 7, 12, 3)",
                   "(reversed, 7, 12, 3)", "(short, 7, 12, 3)", "(different, 7, 12, 3)"]
        self.compare_segments([
            *((f"begin (layout, {settings})", MISSING) for settings in invalid),
            ("begin (direct, (files, 7, 12, 3))", MISSING),
            ("begin (refused, (initial, 7, 12, 3))", MISSING),
            ("begin (collision, (files, 7, 12, 3))", MISSING),
            ("lost part", "None"),
            ("lost read", "None"),
            ("accept ((plan, short), reply)", MISSING),
            ("accept ((limited, files), reply)", MISSING),
            ("direct-read read", display(Some((7, 8, 41, 3, 5)))),
            ("tiny read", display(Some((7, 8, 41, 3, 1)))),
        ], """
reversed is initial append (5, 42, 120) append (8, 41, 256)
short is first append (5, 42, 119)
different is first append (5, 43, 120)
refused is place ((one, main, peer), offers)
collision is place ((both, main, peer), (Some (8, 41, 4096), Some (5, 42, 8192), 4096, 4096, 16384, unused))
lost is ask (plan, different)
limited is begin (layout, (files, 7, 8, 3))
direct-read is ask (begin (direct, (first, 7, 12, 256)), first)
tiny is ask (begin (layout, (files, 7, 12, 1)), files)
""")

    def test_receipt(self):
        changes = ["part is no-part", "ticket is no-ticket", "bytes is absent", "observed is absent",
                   "observed is Some zeros", "observed is Some de, bytes is Some de",
                   "observed is Some extra, bytes is Some extra", "observed is Some bad, bytes is Some bad",
                   "observed is Some negative, bytes is Some negative"]
        for field, values in [("part", FIRST), ("ticket", READ)]:
            for i, value in enumerate(values):
                changed = (*values[:i], True if type(value) is bool else value + 1, *values[i + 1:])
                changes.append(f"{field} is {display(Some(changed))}")
        self.compare_segments([
            *((f"accept ((plan, files), reply with ({edit}))", MISSING) for edit in changes),
            ("accept ((failed, files), reply)", MISSING),
            ("recovered part", "None"),
            ("a part", display(Some(FIRST))),
        ], """
no-part : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
extra is abc append 100
bad is de append 256
negative is de append (-1)
failed is accept ((plan, files), reply with (bytes is absent))
recovered is ask (failed, files)
""")

    def test_zeros(self):
        self.compare_segments([
            ("accept ((after-b, files), tail with (ticket is a read))", MISSING),
            ("accept ((after-b, files), tail with (bytes is Some zeros))", MISSING),
            ("accept ((after-b, files), tail with (observed is absent))", MISSING),
            ("accept ((after-b, files), tail with (observed is Some two))", MISSING),
            ("accept ((after-b, files), tail with (observed is Some abc))", MISSING),
            ("accept ((after-c, files), tail)", MISSING),
            ("accept ((after-d, first), last)", MISSING),
            ("finished? (end, files)", "true"),
        ], PIECES)

    def test_zero_only(self):
        # A nonempty interval at EOF without a single byte to read.
        info = (8, 41, 120, 3, 0, 64, 1)
        rows = [(0, 4, 120, 4216, 0, 9, 4096)]
        self.compare_segments([
            ("sources main",
             display(Some((8, 41, 120, 4096, 4, [(120, 0)])))),
            ("p part", display(Some((1, 8, 41, 0, 0, 4, True)))),
            ("q part", display(Some((2, 8, 41, 0, 4, 4, True)))),
            ("r part", display(Some((3, 8, 41, 0, 8, 1, True)))),
            ("p read", "None"),
            ("q read", "None"),
            ("r read", "None"),
            ("finished? (after-q, only)", "false"),
            ("finished? (all-done, only)", "true"),
            ("finished? (all-done, first)", "false"),
        ], f"""
only is initial append (8, 41, 120)
input is {source_rows(info, rows)}
chosen is place ((one, input, no-input), (Some (8, 41, 4096), no-offer, 4096, 4096, 8192, unused))
start is begin (chosen, (only, 1, 4, 4))
sources is policy elf-loads segment-file-spans (start, only)
p is ask (start, only)
blank is (part is p part, ticket is no-ticket, bytes is absent, observed is Some (two concat two))
after-p is accept ((start, only), blank)
q is ask (after-p, only)
after-q is accept ((after-p, only), blank with (part is q part))
r is ask (after-q, only)
single : List Int is {display(bytes(1))}
all-done is accept ((after-q, only), blank with (part is r part, observed is Some single))
""")

    def test_large_interval(self):
        # A 16 KiB page example. The input contains one row and no file data.
        offset = 2**32 + 9
        info = (8, 41, offset + 8, 3, 0, 64, 1)
        rows = [(0, 4, offset, 9, 8, 2**34 - 9, 16384)]
        self.compare_segments([
            ("sources main",
             display(Some((8, 41, offset + 8, 16384, 4, [(offset, 8)])))),
            ("front part", display(Some((7, 8, 41, 0, 0, 4, False)))),
            ("front read", display(Some((7, 8, 41, offset, 4)))),
            ("finished? (start, only)", "false"),
        ], f"""
only is initial append (8, 41, {offset + 8})
input is {source_rows(info, rows)}
chosen is place ((one, input, no-input), (Some (8, 41, 16384), no-offer, 16384, 16384, {2**35}, unused))
start is begin (chosen, (only, 7, 12, 4))
sources is policy elf-loads segment-file-spans (start, only)
front is ask (start, only)
""")


if __name__ == "__main__":
    unittest.main()
