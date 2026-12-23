"""TK-LINUX-ELF-PAGE-DEMAND-001. Numeric layouts without reading or allocating pages."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_placement import source_rows
from test_elf_session import COPY, FILE_INPUTS, TARGET


START = FILE_INPUTS + """
need is policy elf-loads page-load-demand
reserved is joint (inputs, space)
direct is joint (solo, gap)
"""
ADMIT = COPY + """
begin is policy elf-loads page-load-begin
ask is policy elf-loads page-load-next
current is (running is original, successor is Some (31, 8), files is main-key)
paired is current with (files is files)
"""


def walk_pieces(start, stored, total, page, limit):
    """Enumerate the small examples independently of the closed formula."""
    touched = set()
    files = zeros = position = 0
    while position < total:
        address = start + position
        touched.add(address // page)
        if position < stored:
            files += 1
            end = stored
        else:
            zeros += 1
            end = total
        position += min(end - position, limit, page - address % page)
    return len(touched), files, zeros


def example(label, offset, stored, total, width, ceiling=65536):
    info = (*TARGET, 3, 0, 64, 1)
    rows = [(0, 4, offset, offset, stored, total, width)]
    return f"""
position{label} is {source_rows(info, rows)}
layout{label} is solo with (main is position{label})
area{label} is gap with (main is Some (8, 41, {width}), page is {width}, minimum is {width}, ceiling is {ceiling}, low is {ceiling - width}, high is {ceiling})
reserved{label} is joint (layout{label}, area{label})
"""


class ElfDemand(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        values = [value if isinstance(value, str) else display(value) for value in expected]
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(values) + ")", check_file=True)

    def test_sets(self):
        self.compare_rows([
            ("need (direct, (main-key, 256))", Some((2, 1, 1))),
            ("need (reserved, (files, 256))", Some((3, 2, 2))),
            ("need (reserved, (files, 1))", Some((3, 234, 4))),
            ("need (reserved, (files, 0))", None),
            ("need (reserved, (files, -1))", None),
            ("need (reserved, (main-key, 256))", None),
            ("need (direct, (files, 256))", None),
            ("need (reserved, (backwards, 256))", None),
            ("need (reserved, (changed, 256))", None),
            ("need (refused, (files, 256))", None),
        ], """
backwards is no-files append (5, 42, 4096) append (8, 41, 32768)
changed is main-key append (5, 42, 4097)
refused is joint (inputs, space with (low is 28672))
""")

    def test_boundaries(self):
        cases, bindings = [], []
        width = 128
        for i, (start, stored, total) in enumerate([
            (0, 0, 1), (0, 128, 128), (0, 0, 384), (0, 1, 128),
            (4, 122, 129), (127, 1, 129), (127, 2, 130), (43, 638, 1337),
        ]):
            bindings.append(example(i, start, stored, total, width))
            for limit in (1, 37, 64, 128, 257):
                counts = walk_pieces(start, stored, total, width, limit)
                cases.append((f"need (reserved{i}, (main-key, {limit}))", Some(counts)))
        self.compare_rows(cases, "".join(bindings))

    def test_large(self):
        # A 16 KiB page example ending at a page boundary. Neither side
        # expands the interval. All internal pages divide evenly by four.
        width = 16384
        end = 2**48
        self.compare_rows([
            ("need (reserved0, (main-key, 4))", Some((end // width, 2, 2**46 - 4))),
            ("need (reserved0, (main-key, 16384))", Some((end // width, 1, end // width))),
        ], example(0, 9, 8, end - 9, width, 2 * end))

    def test_ticket_range(self):
        # TK-DEC-637. Check available capacity by subtraction, without
        # wrapping either sum or enumerating the declared pieces.
        high = 2**64 - 1
        cases = []
        for first, reads, zeros, stop in [
            (11, 2, 2, 15), (11, 2, 2, 14), (11, 2, 2, 16),
            (11, 0, 0, 15), (11, -1, 2, 15), (11, 2, -1, 15),
            (0, 2, 2, 15), (-1, 2, 2, 15), (11, 1, 0, -1),
            (1, 0, high - 1, high), (1, high - 1, 0, high),
            (high - 4, 2, 2, high), (high - 3, 2, 2, high),
            (1, high, 1, high), (high, high, high, high),
            (high, high, high, 3 * high), (high, high, high, 3 * high - 1),
        ]:
            fits = (first > 0 and reads >= 0 and zeros >= 0 and (reads > 0 or zeros > 0)
                    and reads <= stop - first - zeros)
            cases.append((f"fits ({first}, {reads}, {zeros}, {stop})", fits))
        self.compare_rows(cases, "\nfits is policy elf-loads page-tickets-fit?\n")

    def test_grants(self):
        # A pair needs four tickets across three pages. A direct load
        # needs both its file piece and its zero-only second segment.
        first = Some((11, 8, 41, 0, 232))
        high = 2**64 - 1
        cases = [
            ("pair-start read", first), ("larger read", first), ("one-start read", first),
            ("last-start read", Some((high - 4, 8, 41, 0, 232))),
            ("short-direct", "NoPageLoad"), ("small read", None), ("small part", None),
            ("small destination", None),
        ]
        bindings = [ADMIT, f"""
last-start is ask (begin ((reserved, copied), (paired, {high - 4}, {high}, 256)), paired)
pair-start is ask (begin ((reserved, copied), (paired, 11, 15, 256)), paired)
larger is ask (begin ((reserved, copied), (paired, 11, 99, 256)), paired)
one-start is ask (begin ((direct, copied), (current, 11, 13, 256)), current)
short-direct is begin ((direct, copied), (current, 11, 12, 256))
small is ask (short-direct, current)
lost is paired with (files is main-key)
old is paired with (successor is Some (31, 7))
"""]
        for i, args in enumerate([
            f"paired, {high - 3}, {high}, 256",
            "paired, 11, 14, 256", "paired, 11, 15, 231", "paired, 11, 11, 256",
            "paired, 0, 15, 256", "paired, -1, 15, 256", "paired, 11, 10, 256",
            "paired, 11, 15, 0", "paired, 11, 15, -1", "lost, 11, 15, 256", "old, 11, 15, 256",
        ]):
            bindings.append(f"start{i} is begin ((reserved, copied), ({args}))")
            bindings.append(f"denied{i} is ask (start{i}, paired)")
            cases.extend([(f"start{i}", "NoPageLoad"), (f"denied{i} read", None), (f"denied{i} part", None)])
        self.compare_rows(cases, "\n".join(bindings))

    def test_page_crossing(self):
        # Four pieces for 129 bytes. Rounding just the two source
        # lengths would give three because the tail crosses a page.
        row = source_rows((*TARGET, 3, 12, 64, 1), [(0, 5, 4, 4, 122, 129, 128)])
        self.compare_rows([
            ("need (crossing, (main-key, 64))", Some((2, 2, 2))),
            ("exact read", Some((21, 8, 41, 4, 64))),
            ("rejected", "NoPageLoad"),
            ("short read", None),
            ("short part", None),
            ("short destination", None),
        ], ADMIT + f"""
position is {row}
area is gap with (main is Some (8, 41, 256), page is 128, minimum is 128, ceiling is 768, low is 512, high is 640)
crossing is joint (solo with (main is position), area)
exact is ask (begin ((crossing, copied), (current, 21, 25, 64)), current)
rejected is begin ((crossing, copied), (current, 21, 24, 64))
short is ask (rejected, current)
""")


if __name__ == "__main__":
    unittest.main()
