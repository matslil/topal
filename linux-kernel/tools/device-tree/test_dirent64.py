"""LK-X64-DIRENT-LAYOUT-001, TK-X64-DIRENT-001. Pure records on fixed data."""

import struct
import unittest

from test_compiled_policy import BytesComparison, KERNEL
from test_device_tree import Some, board_fields, display


SOURCE = KERNEL / "kernel/arch/x86_64/vfs/dirent64.t"
HEADER = struct.Struct("<QqHB")
CURSOR = KERNEL / "kernel/vfs/directory.t"


def record(inode, cookie, kind, name):
    payload = name + b"\0"
    size = HEADER.size + len(payload)
    pad = bytes(-size % 8)
    return HEADER.pack(inode, cookie, size + len(pad), kind) + payload + pad


class Dirent64(BytesComparison):
    def rows(self, entries):
        # Only the fixed metadata in this module and board_fields becomes
        # source. Keep every component a typed list of integer literals.
        bindings = ["rows0 : List (Int, Int, Int, List Int) is Empty"]
        for index, (inode, cookie, kind, name) in enumerate(entries):
            key = self.bind_bytes(index, name, bindings)
            bindings.append(f"rows{index + 1} is rows{index} append ({inode}, {cookie}, {kind}, {key})")
        bindings.append(f"rows is rows{len(entries)}")
        return "\n".join(bindings)

    def test_alignment_and_limits(self):
        # Include all possible padding widths and a record whose length
        # needs both bytes of the size field.
        entries = [(n, 1000 - n, 8, b"p" * n) for n in range(1, 9)]
        entries.extend([
            (0, -(2**63), 0, b"."),
            (2**64 - 1, 2**63 - 1, 4, b".."),
            (42, -1, 8, b"\x80\xff" + b"x" * 253),
        ])
        packed = [record(*entry) for entry in entries]
        widths = list(map(len, packed))
        self.assertEqual(widths, [24] * 4 + [32] * 4 + [24, 24, 280])
        data = b"".join(packed)
        self.compare(SOURCE, self.rows(entries) + f"""
(dirent64-widths rows, encode-dirents64 (rows, 0, {len(entries)}, {len(data)}))
""", display((Some(widths), Some(data))))

    def test_bad_rows(self):
        # A bad suffix invalidates the table even for a request that
        # would only return the first complete, well-formed record.
        good = (9, 20, 4, b"ok")
        cases = [
            (-1, 0, 0, b"a"), (2**64, 0, 0, b"a"),
            (0, -(2**63) - 1, 0, b"a"), (0, 2**63, 0, b"a"),
            (0, 0, -1, b"a"), (0, 0, 16, b"a"),
            (0, 0, 8, b""), (0, 0, 8, b"bad\0key"),
            (0, 0, 8, b"a/b"), (0, 0, 8, b"x" * 256),
        ]
        for row in cases:
            with self.subTest(row=row):
                self.compare(SOURCE, self.rows([good, row]) + """
(dirent64-widths rows, encode-dirents64 (rows, 0, 1, 24))
""", "(None, None)")

    def test_nonbytes_and_spans(self):
        self.compare(SOURCE, """
empty : List Int is Empty
rows0 : List (Int, Int, Int, List Int) is Empty
rows is rows0 append (1, 2, 8, empty append 97)
negative is rows append (1, 2, 8, empty append -1)
large is rows append (1, 2, 8, empty append 256)
(
  dirent64-widths rows0,
  encode-dirents64 (rows0, 0, 0, 0),
  dirent64-widths negative,
  dirent64-widths large,
  encode-dirents64 (rows, -1, 1, 24),
  encode-dirents64 (rows, 0, 2, 24),
  encode-dirents64 (rows, 1, 1, 0),
  encode-dirents64 (rows, 1, 0, 0),
  encode-dirents64 (rows, 0, 1, -24),
  encode-dirents64 (rows, 0, 1, 25),
  encode-dirents64 (rows, 0, 1, 18446744073709551640)
)
""", display((Some([]),) + (None,) * 10))

    def test_board_records(self):
        # The snapshot supplies types and names. Inodes and continuation
        # cookies here are fixed test values, independent of tree offsets.
        fields = board_fields()
        ids = {node: 301 + i for i, (node, _, _) in enumerate(fields["nodes"])}
        total = 0
        for owner, parent, _ in fields["nodes"]:
            items = [(ids[owner], 4, b"."), (ids.get(parent, ids[owner]), 4, b"..")]
            items.extend((1001 + i, 8, name) for i, (node, name, _) in enumerate(fields["properties"])
                         if node == owner)
            items.extend((ids[node], 4, name) for node, p, name in fields["nodes"] if p == owner)
            entries = [(inode, 2**40 - 17 * index, kind, name)
                       for index, (inode, kind, name) in enumerate(items)]
            encoded = [record(*entry) for entry in entries]
            widths = list(map(len, encoded))
            data = b"".join(encoded)
            total += len(entries)
            with self.subTest(owner=owner):
                self.compare(SOURCE, self.rows(entries) + f"""
(dirent64-widths rows, encode-dirents64 (rows, 0, {len(entries)}, {len(data)}))
""", display((Some(widths), Some(data))))
        self.assertEqual(total, 25)

    def test_cursor_to_encoder(self):
        # Compile these two reviewed pure modules in one hosted test.
        # Require identical language and library declarations.
        preamble = "use language (version is v0.1)\nuse library std (version is v0.1)\n"
        cursor = CURSOR.read_text(encoding="utf-8")
        self.assertTrue(cursor.startswith(preamble))
        self.assertTrue(SOURCE.read_text(encoding="utf-8").startswith(preamble))
        entries = [(101, 91, 4, b"port"), (3, 512, 8, b"clock"), (28, 17, 0, b"z")]
        first, second, last = (record(*row) for row in entries)
        adapter = """
encode-span is fn (items : List (Int, Int, Int, List Int), (first : Int, end : Int, count : Int)) -> Optional List Int
  encode-dirents64 (items, first, end, count)

encode-plan is fn (items : List (Int, Int, Int, List Int), plan : DirectoryPlan) -> Optional List Int
  absent : Optional List Int is None
  plan
    RecordSpan span then encode-span (items, span)
    otherwise absent

page is fn ((items : List (Int, Int, Int, List Int), start : Int, request : Int, space : Int)) -> Optional List Int
  absent : Optional List Int is None
  dirent64-widths items
    Some widths then encode-plan (items, plan-directory (widths, start, request, space))
    None then absent
"""
        program = cursor.removeprefix(preamble) + adapter + self.rows(entries)
        self.compare(SOURCE, program + """
(
  page (rows, 0, 55, 80),
  page (rows, 0, 56, 80),
  page (rows, 0, 80, 55),
  page (rows, 1, 56, 80),
  page (rows, 2, 24, 24),
  page (rows, 0, 23, 80),
  page (rows, 3, 80, 80)
)
""", display((Some(first), Some(first + second), Some(first), Some(second + last),
              Some(last), None, None)))

    def test_record_span(self):
        port = record(0x0123456789ABCDEF, 91, 4, b"port")
        clock = record(7, -2, 8, b"clock")
        self.assertEqual((len(port), len(clock)), (24, 32))
        self.compare(SOURCE, """
a : List Int is Entry (112, Entry (111, Entry (114, Entry (116, Empty))))
b : List Int is Entry (99, Entry (108, Entry (111, Entry (99, Entry (107, Empty)))))
none : List (Int, Int, Int, List Int) is Empty
one is none append (81985529216486895, 91, 4, a)
rows is one append (7, -2, 8, b)
(
  dirent64-widths rows,
  encode-dirents64 (rows, 0, 1, 24),
  encode-dirents64 (rows, 1, 2, 32),
  encode-dirents64 (rows, 0, 2, 56),
  encode-dirents64 (rows, 0, 2, 55)
)
""", display((Some([24, 32]), Some(port), Some(clock), Some(port + clock), None)))


if __name__ == "__main__":
    unittest.main()
