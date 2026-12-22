"""TK-EXT4-BLOCK-001. Inode extent records with invented block numbers."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_ext4 import EXTENTS, FILESYSTEMS


BAD = "InvalidExtent"
HOLE = "ExtentHole"
UNWRITTEN = "UnwrittenExtent"


def leaf(*rows, magic=0xF30A, capacity=4, depth=0, entries=None):
    raw = bytearray(60)
    count = len(rows) if entries is None else entries
    struct.pack_into("<HHHHI", raw, 0, magic, count, capacity, depth, 0)
    for i, (logical, encoded, start) in enumerate(rows):
        struct.pack_into("<IHHI", raw, 12 + i * 12, logical, encoded,
                         start >> 32, start % 2**32)
    return bytes(raw)


def mapped(block, start, end):
    return "InitializedBlock " + display((block, start, end))


def walk_pieces(stored, width, page, limit, spans):
    # Independent oracle for small fixtures. Walk every piece and count
    # each data block again if it appears in the next piece.
    tickets = 0
    for offset, length in spans:
        end = offset + length
        while offset < end:
            stop = min(end, offset + limit, offset + page - offset % page)
            for block in range(offset // width, (stop - 1) // width + 1):
                if block in stored:
                    tickets += 2
            offset = stop
    return tickets


class Ext4Extents(PublishedComparison):
    def compare_rows(self, rows, *, first=2, blocks=512):
        bindings = ["resolve is filesystems ext4-extents resolve",
                    "address is filesystems ext4-extents initialized"]
        calls, expected, seen = [], [], {}
        for data, logical, result in rows:
            if isinstance(data, bytes):
                if data not in seen:
                    seen[data] = self.bind_bytes(len(seen), data, bindings)
                data = seen[data]
            arguments = f"(({first}, {blocks}, {logical}), {data})"
            calls.append(f"resolve {arguments}")
            expected.append(result)
            if result.startswith("InitializedBlock "):
                expected.append("Some " + result.removeprefix("InitializedBlock "))
            else:
                expected.append("None")
            calls.append(f"address {arguments}")
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_runs(self):
        data = leaf((0, 3, 80), (3, 1, 41), (4, 1, 42), (7, 2, 510))
        self.compare_rows([
            (data, 0, mapped(80, 80, 83)),
            (data, 2, mapped(82, 80, 83)),
            (data, 3, mapped(41, 41, 42)),
            (data, 4, mapped(42, 42, 43)),
            (data, 5, HOLE),
            (data, 8, mapped(511, 510, 512)),
            (data, 9, HOLE),
        ])

    def test_sparse(self):
        data = leaf((3, 0x8002, 21), (6, 1, 51))
        self.compare_rows([
            (leaf(), 0, HOLE),
            (data, 0, HOLE),
            (data, 3, UNWRITTEN),
            (data, 4, UNWRITTEN),
            (data, 5, HOLE),
            (data, 6, mapped(51, 51, 52)),
        ])

    def test_boundary(self):
        start = 2**32 + 128
        data = leaf((0, 32768, start), (32768, 32769, 32))
        self.compare_rows([
            (data, 32767, mapped(start + 32767, start, start + 32768)),
            (data, 32768, UNWRITTEN),
            (data, 32769, HOLE),
            (leaf((0, 1, 2**48 - 1)), 0, mapped(2**48 - 1, 2**48 - 1, 2**48)),
            (leaf((0, 2, 2**48 - 1)), 0, BAD),
        ], blocks=2**48 + 1)

    def test_header(self):
        row = (0, 1, 42)
        self.compare_rows([
            (leaf(row, magic=0x0AF3), 0, BAD),
            (leaf(row, capacity=0), 0, BAD),
            (leaf(row, capacity=5), 0, BAD),
            (leaf(row, entries=5), 0, BAD),
            (leaf(row, depth=1), 0, "ExternalTree"),
            (leaf(depth=1), 0, BAD),
            (leaf(row, depth=6), 0, BAD),
            (leaf(row, capacity=1), 0, mapped(42, 42, 43)),
        ])

    def test_order(self):
        row = (1, 2, 42)
        self.compare_rows([
            (leaf(row, (0, 1, 20)), 1, BAD),
            (leaf(row, (2, 1, 20)), 1, BAD),
            (leaf(row, (3, 0, 20)), 1, BAD),
            (leaf(row, (3, 1, 20)), 1, mapped(42, 42, 44)),
        ])

    def test_physical(self):
        row = (0, 3, 20)
        self.compare_rows([
            (leaf(row, (3, 2, 511)), 0, BAD),
            (leaf(row, (3, 1, 1)), 0, BAD),
            (leaf(row, (3, 2, 19)), 0, BAD),
            (leaf(row, (3, 0x8001, 22)), 0, BAD),
            (leaf(row, (3, 2, 23)), 0, mapped(20, 20, 23)),
        ])

    def test_length(self):
        data = leaf((2**32 - 2, 1, 20))
        self.compare_rows([
            (data, 2**32 - 2, mapped(20, 20, 21)),
            (data, 2**32 - 1, BAD),
            (data, -1, BAD),
            (leaf((2**32 - 2, 2, 20)), 0, BAD),
        ])

    def test_shape(self):
        self.compare_rows([
            (leaf()[:-1], 0, BAD),
            (leaf() + bytes(1), 0, BAD),
            ("sample0 append (-1)", 0, BAD),
            ("sample0 append 256", 0, BAD),
            (leaf(), 0, HOLE),
        ])

    def windows(self, rows, *, data=None, root=None, size=1024, length=3077):
        bindings = ["select-file is filesystems ext4-extents file-window",
                    "scan is filesystems ext4-extents file-runs"]
        if root is None:
            root = leaf((0, 1, 25), (1, 1, 29))
        if data is None:
            data = leaf((0, 1, 30), (2, 0x8001, 37), (3, 1, 28))
        self.bind_bytes("root", root, bindings)
        self.bind_bytes("data", data, bindings)
        calls, expected = [], []
        for i, (fields, result) in enumerate(rows):
            source = self.bind_bytes(i, fields["map"], bindings) if "map" in fields else "sampledata"
            bounds = (fields.get("size", size),)
            meta = (fields.get("kind", 8), fields.get("length", length), fields.get("flags", 0x80000))
            request = (fields.get("at", 0), fields.get("count", 8))
            bindings.append(f"runs{i} is scan ((3, 58), ({source}, sampleroot))")
            calls.append(f"select-file ({display(bounds + meta)}, "
                         f"({request[0]}, {request[1]}, runs{i}))")
            if result is None:
                expected.append("None")
            else:
                logical, skip, count, run = result
                answer = (logical, skip, count, run is not None, *(run or (0, 0, 0)))
                expected.append("Some " + display(answer))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_data_ranges(self):
        # TK-EXT4-DATA-RANGES-001. A valid empty map differs from an
        # unavailable one. Check the whole leaf, even past the last byte.
        self.show_stages = True
        bindings = ["intervals is filesystems ext4-extents member-data",
                    "reserved : List (Int, Int) is Empty",
                    "chain is reserved append (29, 30)"]
        rows = [
            (leaf(), 0, []),
            (leaf((0, 1, 30)), 0, []),
            (leaf((1, 0x8001, 30)), 2050, []),
            (leaf((1, 1, 33), (2, 1, 31)), 2050, [(1024, 2048), (2048, 2050)]),
            (leaf((0, 1, 30), (3, 1, 33)), 3072, [(0, 1024)]),
            (leaf((0, 1, 30), (4, 0, 32)), 1024, None),
            (leaf((0, 1, 30), (4, 1, 25)), 1024, None),
            (leaf((0, 1, 29)), 1024, None),
            (leaf((0, 1, 30), depth=1), 1024, None),
        ]
        root = self.bind_bytes("root", leaf((0, 1, 25)), bindings)
        calls, expected = [], []
        for i, (mapping, length, ranges) in enumerate(rows):
            data = self.bind_bytes(i, mapping, bindings)
            calls.append(f"intervals (((1, 512), (1024, 8, {length}, 524288)), ({data}, {root}, chain))")
            expected.append("None" if ranges is None else display(Some(ranges)))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def ticket_cases(self, rows):
        self.show_stages = True
        bindings = ["demand is filesystems ext4-extents member-read-tickets",
                    "reserved : List (Int, Int) is Empty",
                    "chain is reserved append (29, 30)"]
        root = self.bind_bytes("root", leaf((0, 1, 25)), bindings)
        calls, expected, sources = [], [], {}
        for mapping, width, length, offset, count, tickets in rows:
            if mapping not in sources:
                sources[mapping] = self.bind_bytes(len(sources), mapping, bindings)
            bounds = (width, 8, length, 0x80000)
            calls.append(f"demand (((1, 65536), {display(bounds)}), "
                         f"(({sources[mapping]}, {root}, chain), {offset}, {count}))")
            expected.append("None" if tickets is None else display(Some(tickets)))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_read_tickets(self):
        # TK-DEC-623. Logical blocks 0, 1, 2 and 5 hold data. Block 3
        # is a hole and 4 is unwritten. Only five bytes of 5 are in file.
        mixed = leaf((0, 2, 34), (2, 1, 32), (4, 0x8001, 31), (5, 1, 30))
        width, length = 1024, 5125
        self.ticket_cases([
            (mixed, width, length, 0, 1, 2),
            (mixed, width, length, 1, 1023, 2),
            (mixed, width, length, 1023, 2, 4),
            (mixed, width, length, 2047, 2, 4),
            (mixed, width, length, 1024, 2048, 4),
            (mixed, width, length, 3072, 2048, 0),
            (mixed, width, length, 3071, 2050, 4),
            (mixed, width, length, 0, length, 8),
            (mixed, width, length, 5124, 1, 2),
            (leaf(), 4096, 4096, 0, 4096, 0),
            # Maximum logical span, maximum initialized run and last
            # logical block. Counting must not walk billions of holes.
            (leaf((0, 32768, 32), (2**32 - 2, 1, 30)), 4096,
             4096 * (2**32 - 1), 0, 4096 * (2**32 - 1), 65538),
        ])

    def test_read_ticket_refusals(self):
        good = leaf((0, 1, 30))
        self.ticket_cases([
            (good, 1024, 4, -1, 2, None),
            (good, 1024, 4, 0, 0, None),
            (good, 1024, 4, 0, -1, None),
            (good, 1024, 4, 3, 2, None),
            (good, 1024, 4, 4, 1, None),
            (good, 0, 4, 0, 1, None),
            (good, 3072, 4, 0, 1, None),
            (leaf((0, 1, 30), (4, 0, 31)), 1024, 4, 0, 1, None),
            (leaf((0, 1, 30), (4, 1, 25)), 1024, 4, 0, 1, None),
            (leaf((0, 1, 29)), 1024, 4, 0, 1, None),
            (leaf((0, 1, 30), depth=1), 1024, 4, 0, 1, None),
            (good, 1024, 4, 0, 4, 2),
        ])

    def piece_cases(self, rows):
        self.show_stages = True
        bindings = ["demand is filesystems ext4-extents member-piece-tickets",
                    "empty-spans : List (Int, Int) is Empty",
                    "chain is empty-spans append (29, 30)"]
        root = self.bind_bytes("root", leaf((0, 1, 25)), bindings)
        calls, expected, sources = [], [], {}
        for mapping, width, length, page, limit, spans, tickets in rows:
            if mapping not in sources:
                sources[mapping] = self.bind_bytes(len(sources), mapping, bindings)
            bounds = (width, 8, length, 0x80000)
            parts = "empty-spans" + "".join(" append " + display(span) for span in spans)
            calls.append(f"demand (((1, 65536), {display(bounds)}), "
                         f"(({sources[mapping]}, {root}, chain), {page}, {limit}, {parts}))")
            expected.append("None" if tickets is None else display(Some(tickets)))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_piece_tickets(self):
        # TK-DEC-626. Check mixed page/block ratios, coincident cuts,
        # a transfer that starts in a hole and a repeated file range.
        mixed = leaf((0, 3, 37), (4, 0x8001, 36), (5, 6, 30), (11, 3, 40))
        stored = {0, 1, 2, *range(5, 14)}
        rows = []
        for width, page, limit in (
            (1024, 4096, 256), (1024, 4096, 1024), (1024, 4096, 768),
            (1024, 4096, 600), (1024, 4096, 7000), (1024, 8192, 1023),
            (1024, 16384, 2048), (2048, 4096, 777), (4096, 4096, 1500),
            (4096, 1024, 256), (4096, 1024, 3000), (65536, 131072, 16384),
        ):
            length = 13 * width + 7
            spans = [(0, length), (1, 3 * width - 1), (width // 4, 8 * width),
                     (4 * width + 37, 5 * width), (length, 0)]
            rows.append((mixed, width, length, page, limit, spans,
                         walk_pieces(stored, width, page, limit, spans)))
        self.piece_cases(rows)

    def test_piece_bounds(self):
        data = leaf((0, 1, 30))
        huge = leaf((0, 32768, 32), (2**32 - 2, 1, 30))
        size = 65536 * (2**32 - 1)
        # One byte per page or per request. No block or piece enumeration.
        tickets = 2 * 65536 * 32769
        self.piece_cases([
            (huge, 65536, size, 1, 4096, [(0, size)], tickets),
            (huge, 65536, size, 2**63, 1, [(0, size)], tickets),
            (data, 1024, 120, 4096, 64, [(0, 120)], 4),
            (data, 1024, 120, 4096, 120, [(0, 120), (0, 120)], 4),
            (data, 1024, 120, 4096, 64, [(120, 0)], 0),
            (leaf(), 1024, 120, 4096, 64, [(0, 120)], 0),
            (data, 1024, 120, 4096, 64, [], None),
            (data, 1024, 120, 4096, 64, [(0, 64), (64, 57)], None),
            (data, 1024, 120, 4096, 64, [(121, 0)], None),
            (data, 1024, 120, 4096, 64, [(-1, 1)], None),
            (data, 1024, 120, 4096, 64, [(0, -1)], None),
            (data, 1024, 120, 4096, 0, [(0, 120)], None),
            (data, 1024, 120, 0, 64, [(0, 120)], None),
            (data, 1024, 120, 3072, 64, [(0, 120)], None),
            (data, 1024, 120, 2**64, 64, [(0, 120)], None),
            (leaf((0, 1, 30), (2, 1, 25)), 1024, 120, 4096, 64, [(0, 120)], None),
        ])

    def test_windows(self):
        self.windows([
            (dict(at=1021), (0, 1021, 3, (30, 30, 31))),
            (dict(at=1024), (1, 0, 8, None)),
            (dict(at=2047), (1, 1023, 1, None)),
            (dict(at=2048), (2, 0, 8, None)),
            (dict(at=3072), (3, 0, 5, (28, 28, 29))),
            (dict(at=3073, count=2), (3, 1, 2, (28, 28, 29))),
            (dict(at=3077), (0, 0, 0, None)),
            (dict(at=4096), (0, 0, 0, None)),
            (dict(count=0), (0, 0, 0, None)),
            (dict(length=0, map=leaf()), (0, 0, 0, None)),
        ])

    def test_exclusions(self):
        self.windows([
            (dict(map=leaf((0, 1, 25))), None),
            (dict(map=leaf((0, 2, 28))), None),
            (dict(map=leaf((0, 1, 29))), None),
            (dict(map=leaf((0, 1, 28), (1, 1, 29))), None),
            (dict(map=leaf((0, 1, 32), depth=1)), None),
            (dict(map=leaf((0, 1, 32), (1, 0, 35))), None),
            (dict(map=leaf((0, 1, 32), depth=1), count=0), None),
            (dict(map=leaf((0, 3, 26))), (0, 0, 8, (26, 26, 29))),
        ])

    def test_format(self):
        self.windows([
            *[(dict(flags=0x80000 | mask), None)
              for mask in (4, 512, 2048, 0x100000, 0x200000, 0x10000000)],
            (dict(flags=0), None),
            (dict(kind=4), None),
            (dict(kind=10), None),
            (dict(), (0, 0, 8, (30, 30, 31))),
        ])

    def test_intervals(self):
        limit = 4096 * (2**32 - 1)
        self.windows([
            (dict(at=-1), None), (dict(count=-1), None),
            (dict(size=0), None), (dict(size=3072), None),
            (dict(size=131072), None), (dict(length=-1), None),
            (dict(at=2**63), None), (dict(length=limit + 1), None),
            (dict(at=limit - 1, count=2**63), (2**32 - 2, 4095, 1, None)),
            (dict(at=2**63 - 1), (0, 0, 0, None)),
        ], size=4096, length=limit)


if __name__ == "__main__":
    unittest.main()
