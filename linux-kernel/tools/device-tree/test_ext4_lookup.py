"""TK-EXT4-LOOKUP-001. Fixed ordinary names and checksummed inode slots."""

import re
import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, changed, inode
from test_ext4_integrity import checksummed, sealed
from test_ext4_iteration import DATA_ONE, DATA_TWO, HEAD, MAP_ONE, MAP_TWO, TAIL, WALK


MEMBERS = marked({2, 11, 13})
ONE = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(11, b"bin", 2)
                  + record(13, b"shell", 1) + record(13, b"alt", 0, 960))
LOOKUP = """
lookup is filesystems ext4 lookup-root
found? is filesystems ext4 member-found?
slot is filesystems ext4 member-read
"""


def request(number, ticket):
    return display(Some((REGION, (ticket, 8192 + (number - 1) * 256, 256, 256))))


PRIMARY = """
primary is decode (current, Some (facts, 11, 1024, 1024, header))
ordinary? is filesystems ext4 ordinary-inode?
"""


TARGET = """
inspect-target is filesystems ext4 member-target
view is filesystems ext4 target-info
"""


def target(lookup="selected", data="object"):
    return f"view (inspect-target (({lookup}, 17, 256), Some (facts, 17, 11264, 256, {data})))"


class LookupComparison(DirectoryComparison):
    def first_page(self):
        return MAP_ONE + DATA_ONE

    def selected(self, cases, extra="", **options):
        self.listing(cases, "selected is lookup (complete, shell)\n" + extra, **options)

    def listing(self, cases, extra="", *, bits=MEMBERS, data=ONE, multiple=False, blocks=()):
        self.show_stages = True
        source = WALK + self.bind_block("first", HEAD if multiple else data)
        source += self.first_page()
        if multiple:
            source += self.bind_block("second", TAIL) + MAP_TWO + DATA_TWO
        source += "complete is " + ("read-two" if multiple else "read-one") + "\n"
        source += self.bind("bin", b"bin") + self.bind("shell", b"shell") + self.bind("alt", b"alt")
        source += self.bind("other", b"Bin") + self.bind("dot", b".") + LOOKUP
        fields = {"prefix": marked(USED.union(blocks))}
        if multiple:
            fields["root"] = inode(mapping=leaf((0, 1, 25), (1, 1, 29)), size=2048, sectors=4)
            fields["prefix"] = marked(USED.union(blocks, {29}))
        # The walk plans and validates its own blocks. A separate
        # first-block request would be unused in a listing comparison.
        self.root_entry(cases, bits=bits, extra=source + extra, compatible=0x1C, **fields)

    def bind_bytes(self, index, data, bindings):
        # HeaderComparison supplies pad9, a 1024-byte list of zeros.
        # Share long runs in both inode records and the fixed blocks.
        # Keep all offsets, checksummed bytes and original lengths.
        self.assertIs(type(data), bytes)
        parts = []
        cursor = 0
        for run in re.finditer(rb"\x00{8,}", data):
            if cursor < run.start():
                parts.append(super().bind_bytes(f"{index}r{cursor}", data[cursor:run.start()], bindings))
            count = run.end() - run.start()
            self.assertLessEqual(count, 1024)
            parts.append(f"(pad9 select-index (0 .. {count}))")
            cursor = run.end()
        if not parts:
            return super().bind_bytes(index, data, bindings)
        if cursor < len(data):
            parts.append(super().bind_bytes(f"{index}r{cursor}", data[cursor:], bindings))
        name = f"sample{index}"
        bindings.append(f"{name} : List Int is " + " concat ".join(parts))
        return name


class Ext4Lookup(LookupComparison):
    def test_reserved(self):
        protected = (17, 26, 19, 255, 173, 51)
        fields = dict(zip((84, 224, 576, 580, 620, 640), protected, strict=True))
        self.compare_headers([
            ("primary", checksummed(SEED, bounds=protected)),
            *[(f"ordinary? (primary, {n})", "false")
              for n in (0, 2, 11, 16, 26, 19, 255, 173, 51, 257)],
            *[(f"ordinary? (primary, {n})", "true") for n in (17, 18, 256)],
        ], PRIMARY, fields={"header": sealed(fields)})

    def test_revision(self):
        # The first ordinary number is fixed at 11 in the old revision.
        self.compare_headers([
            ("ordinary? (primary, 10)", "false"),
            ("ordinary? (primary, 11)", "true"),
            ("ordinary? (primary, 16)", "true"),
        ], PRIMARY, fields={"header": sealed({76: 0, 84: 17})})

    def test_coverage(self):
        # Replacing a protected number invalidates the original checksum.
        self.compare_headers([
            ("primary", "BadPrimaryChecksum"),
            ("ordinary? (primary, 13)", "false"),
        ], PRIMARY, fields={"header": sealed({640: 13}) | {640: 0}})

    def test_components(self):
        rows = [(11, 40, 4, b"bin"), (11, 64, 0, b"BIN"), (13, 1024, 8, b"\xffx")]
        setup = (self.bind_rows("rows", rows) + "\n" + self.bind_rows("again", rows + rows)
                 + "\nfind is filesystems ext4-directory component\n")
        calls = []
        for i, (name, answer) in enumerate((
            (b"bin", "Some (true, 11, 4)"), (b"BIN", "Some (true, 11, 0)"),
            (b"\xffx", "Some (true, 13, 8)"), (b"Bin", "Some (false, 0, 0)"),
            (b"bi", "Some (false, 0, 0)"), (b"", "None"), (b".", "None"),
            (b"..", "None"), (b"a/b", "None"), (b"a\0b", "None"),
        )):
            setup += self.bind(f"name{i}", name)
            calls.append((f"find (rows, name{i})", answer))
        self.compare_directory(calls + [
            ("find (again, name0)", "None"),
            ("find (rows, name0 append 256)", "None"),
            ("find (rows, name0 append (-1))", "None"),
        ], setup)

    def test_width(self):
        name = bytes(range(1, 46)) + b"z" * 210
        source = (self.bind_rows("rows", [(64, 1024, 10, name)]) + "\n"
                  + self.bind("name", name) + "find is filesystems ext4-directory component\n")
        self.compare_directory([
            ("find (rows, name)", "Some (true, 64, 10)"),
            ("find (rows, name append 1)", "None"),
        ], source)

    def test_names(self):
        self.selected([
            ("found? selected", "Some true"),
            ("found? (lookup (complete, other))", "Some false"),
            ("found? (lookup (complete, dot))", "None"),
            ("found? (lookup (mapped-one, shell))", "None"),
            ("slot (selected, (17, 256))", request(13, 17)),
            ("slot (lookup (complete, bin), (17, 256))", request(11, 17)),
        ])

    def test_history(self):
        # Use the same selection for every ticket, including the fresh
        # control. Keep the answer for each of the eight previous reads.
        self.selected([
            ("found? (lookup (read-one, bin))", "None"),
            ("refusals", display([True] * 8 + [False])),
            ("slot (selected, (19, 255))", "None"),
            ("slot (selected, (19, 256))", request(13, 19)),
        ], """
tickets is collect (11 iterate ({ n } n + 1) take-while ({ n } n <= 19))
refused? is fn (item : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  item
    None then true
    Some request then false
answers : List Boolean is Empty
refusals is tickets fold answers { results, n } results append (refused? (slot (selected, (n, 256))))
""", multiple=True)

    def test_free(self):
        self.selected([
            ("found? selected", "None"),
            ("slot (selected, (17, 256))", "None"),
            ("found? (lookup (complete, bin))", "Some true"),
            ("found? (lookup (complete, other))", "Some false"),
        ], bits=marked({2, 11}))

    def test_internal(self):
        # The target bit is set and the containing directory is valid.
        body = record(2, b".", 2) + record(2, b"..", 2) + record(8, b"shell", 1, 988)
        self.selected([
            ("found? selected", "None"),
            ("slot (selected, (17, 256))", "None"),
            ("found? (lookup (complete, other))", "Some false"),
        ], bits=marked({2, 8}), data=sealed_leaf(body))

    def test_target(self):
        # Both names refer to the same inode. The second lacks a hint.
        meta = (8, 0o100755, 2, 2**32 + 7, 0x80000, GENERATION)
        data = inode(13, mode=meta[1], size=meta[3])
        self.selected([
            (target(), display(Some((b"shell", 13, 8, meta)))),
            (target("alias"), display(Some((b"alt", 13, 0, meta)))),
        ], TARGET + self.bind("object", data) + "alias is lookup (complete, alt)\n")

    def test_hint(self):
        # The directory says "regular". The inode describes a directory.
        data = inode(13, generation=76)
        meta = (4, 0o40755, 2, 4096, 0x80000, 76)
        self.selected([
            (target(), display(Some((b"shell", 13, 8, meta)))),
            (target("absent"), "None"),
        ], TARGET + self.bind("object", data) + "absent is lookup (complete, other)\n")

    def test_receipt(self):
        # Every row carries valid data. Check each failure independently
        # and end with the exact request and receipt.
        self.selected([
            ("answers", display([False] * 5 + [True])),
        ], TARGET + self.bind("object", inode(13)) + """
present? is fn (value : Optional (List Int, Int, Int, (Int, Int, Int, Int, Int, Int))) -> Boolean
  value
    None then false
    Some result then true
rows : List (Int, Int, Int, Int, Int) is Empty
stale is rows append (17, 256, 16, 11264, 256)
reused is stale append (16, 256, 16, 11264, 256)
wrong is reused append (17, 256, 17, 10752, 256)
short is wrong append (17, 256, 17, 11264, 255)
small is short append (17, 255, 17, 11264, 256)
control is small append (17, 256, 17, 11264, 256)
empty : List Boolean is Empty
answers is control fold empty { results, (n, k, reply, offset, width) } results append (present? (view (inspect-target ((selected, n, k), Some (facts, reply, offset, width, object)))))
""")

    def test_checksum(self):
        data = inode(13)
        self.selected([
            (target(data="damaged"), "None"),
            (target(data="other-inode"), "None"),
            (target(), display(Some((b"shell", 13, 8, (4, 0o40755, 2, 4096, 0x80000, GENERATION))))),
        ], TARGET + self.bind("object", data) + self.bind("damaged", changed(data, 255))
            + self.bind("other-inode", inode(11)))


if __name__ == "__main__":
    unittest.main()
