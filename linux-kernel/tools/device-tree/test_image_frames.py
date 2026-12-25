"""TK-LINUX-ELF-IMAGE-FRAMES-001. Compare inert slot and mapping observations."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_loads import LOADS, POLICY


FRAMES = LOADS.parents[1] / "memory/image-frames.t"
MAX = 2**64 - 1
FIRST = (31, 8, 11, 0, 11, 128)
SECOND = (31, 8, 11, 1, 13, 144)
DATA = b"abcd\0\0\0\xff"


class ImageFrames(PublishedComparison):
    show_stages = True

    def test_binding_record(self):
        # TK-DEC-664. The independent wire layout is twelve unsigned
        # little-endian fields. Never allocate the represented page.
        setup = ["decode is policy elf-loads observe-binding"]
        calls, expected = [], []

        def case(width, data, result=None):
            name = self.bind_bytes(len(calls), data, setup)
            calls.append(f"decode ({width}, {name})")
            expected.append(result)
            return name

        def pack(key, last, rights):
            return struct.pack("<12Q", *key, last, *rights)

        key = SECOND + (73, 211)
        for flags in range(8):
            bits = tuple(bool(flags & mask) for mask in (4, 2, 1))
            target = (73, 211, 144, 152, *bits)
            result = None if bits[1] and bits[2] else Some((key, target))
            case(8, pack(key, 7, bits), result)

        high = 2**62
        big = (31, 8, 11, 2, 19, high, 73, 211)
        edge = (MAX, 8, MAX, 0, MAX, MAX - 15, 73, MAX)
        case(high, pack(big, high - 1, (1, 0, 1)),
             Some((big, (73, 211, high, 2 * high, True, False, True))))
        case(8, pack(edge, 7, (1, 1, 0)),
             Some((edge, (73, MAX, MAX - 15, MAX - 7, True, True, False))))

        normal = pack(key, 7, (1, 0, 1))
        for size in (0, 72):
            case(8, normal[:size])
        case(8, normal + b"\0")
        tail = case(8, normal[:-1])
        for bad in (-1, 256):
            calls.append(f"decode (8, {tail} append {bad})")
            expected.append(None)
        aligned = key[:5] + (0,) + key[6:]
        for width, last in [(16, 7), (4, 3), (24, 23), (2**63, 2**63 - 1)]:
            case(width, pack(aligned, last, (1, 0, 1)))
        for index, value in [(0, 0), (1, 0), (2, 0), (3, 0), (3, MAX), (4, 11),
                             (5, 145), (5, MAX - 7), (6, 0), (7, 0)]:
            changed = list(key)
            changed[index] = value
            case(8, pack(changed, 7, (1, 0, 1)))
        for rights in [(2, 0, 0), (1, 2, 0), (1, 0, 2), (1, MAX, 1)]:
            case(8, pack(key, 7, rights))
        body = "\n".join(setup) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], display(tuple(expected)), check_file=True)

    def test_binding_inventory(self):
        # TK-DEC-664. A bad second row must withhold the first too.
        setup = []
        left = self.bind_bytes("a", struct.pack("<12Q", *FIRST, 7, 1, 7, 1, 0, 1), setup)
        right = self.bind_bytes("b", struct.pack("<12Q", *SECOND, 7, 2, 7, 1, 1, 0), setup)
        first = self.bind_bytes("c", struct.pack("<8Q", *FIRST, 11, 16) + DATA, setup)
        second = self.bind_bytes("d", struct.pack("<8Q", *SECOND, 14, 16) + DATA, setup)
        data = self.bind_bytes("e", DATA, setup)
        body = "\n".join(setup) + f"""
rows : List (List Int, List Int, Int, Int, List Int, (Int, Int, Int, Int, Boolean, Boolean, Boolean)) is Empty
file is ({left}, {first}, 7, 1, {data}, (7, 1, 128, 136, true, false, true))
stack is (7, 2, 144, 152, true, true, false)
prefix is rows append file
review is fn (input : List (List Int, List Int, Int, Int, List Int, (Int, Int, Int, Int, Boolean, Boolean, Boolean))) -> (Nat, Nat, Nat, Nat)
  report is memory image-frames binding-inventory (8, input)
  result is memory image-frames checked-handoff ((31, 8, 11, 7, 8, 2), (report rows, report targets))
  pages is policy elf-loads private-slot-pages (8, result records)
  (entry-count (report rows), entry-count (report targets), entry-count (result records), entry-count pages)
(
  review (prefix append ({right}, {second}, 7, 2, {data}, stack)),
  review (prefix append ({right}, {second}, 7, 1, {data}, stack)),
  review (prefix append ({left}, {second}, 7, 2, {data}, stack)),
  review (prefix append ({right} select-index (0 .. 95), {second}, 7, 2, {data}, stack)),
  review (prefix append ({right}, {second}, 7, 2, {data}, (8, 2, 144, 152, true, true, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 1, 144, 152, true, true, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 2, 128, 152, true, true, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 2, 144, 160, true, true, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 2, 144, 152, false, true, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 2, 144, 152, true, false, false))),
  review (prefix append ({right}, {second}, 7, 2, {data}, (7, 2, 144, 152, true, true, true)))
)
"""
        expected = ((2, 2, 2, 2), (2, 2, 0, 0)) + ((0, 0, 0, 0),) * 9
        self.compare_text(body, "use library memory (version is v0.1)\n" + POLICY,
                          [FRAMES, LOADS], display(expected), check_file=True)

    def compare_rows(self, cases):
        bindings = [
            "check is memory image-frames checked-records",
            "rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int) is Empty",
            "deliver is fn (records : List List Int) -> (List List Int, Nat)",
            "  (records, entry-count (policy elf-loads private-slot-pages (8, records)))",
        ]
        samples = {}

        def sample(data):
            if data not in samples:
                samples[data] = self.bind_bytes(len(samples), data, bindings)
            return samples[data]

        calls, expected = [], []
        for owner, rows, answer in cases:
            expression = "rows"
            for key, record, provider, grant, data in rows:
                expression += (f" append ({display(key)}, {sample(record)}, "
                               f"{provider}, {grant}, {sample(data)})")
            calls.append(f"deliver (check ({display(owner)}, {expression}))")
            expected.append((answer, len(answer)))
        body = "\n".join(bindings) + "\n(" + ", ".join(calls) + ")\n"
        self.compare_text(body, "use library memory (version is v0.1)\n" + POLICY,
                          [FRAMES, LOADS], display(tuple(expected)), check_file=True)

    def test_bindings(self):
        # Ticket 14 is a second piece of the page first assigned at 13.
        owner = (31, 8, 11, MAX, 8, 2)
        a = struct.pack("<8Q", *FIRST, 11, 16) + DATA
        b = struct.pack("<8Q", *SECOND, 14, 16) + DATA
        left = (FIRST + (MAX, 1), a, MAX, 1, DATA)
        right = (SECOND + (MAX, MAX), b, MAX, MAX, DATA)
        self.compare_rows([
            (owner, [left, right], [a, b]),
            (owner, [left], []),
            (owner, [left, right, right], []),
            (owner, [right, left], []),
            (owner, [left, (SECOND + (MAX, 1), b, MAX, 1, DATA)], []),
            (owner, [left, (right[0], b, MAX, 2, DATA)], []),
            (owner, [left, (right[0], b, 7, MAX, DATA)], []),
            (owner, [left, (SECOND + (7, MAX), b, MAX, MAX, DATA)], []),
            (owner, [left, (right[0], b, MAX, MAX, DATA[:-1])], []),
            (owner, [left, (right[0], b[:-1], MAX, MAX, DATA)], []),
            ((31, 9, 11, MAX, 8, 2), [left, right], []),
            ((31, 8, 11, 7, 8, 2), [left, right], []),
        ])

    def test_readback(self):
        owner = (31, 8, 11, 7, 8, 1)
        header = struct.pack("<8Q", *FIRST, 11, 16)
        record = header + DATA

        def case(*, key=FIRST, provider=7, grant=3, observed=record, data=DATA):
            row = (key + (provider, grant), observed, provider, grant, data)
            return (31, 8, 11, provider, 8, 1), [row], []

        self.compare_rows([
            (owner, [(FIRST + (7, 3), record, 7, 3, DATA)], [record]),
            case(key=FIRST[:4] + (12, 128)),
            case(key=FIRST[:5] + (136,)),
            case(provider=0), case(provider=MAX + 1),
            case(grant=0), case(grant=MAX + 1),
            case(observed=struct.pack("<8Q", *FIRST, 11, 8) + DATA),
            case(observed=record[:-1], data=DATA[:-1]),
            case(data=DATA[:-1] + b"\0"),
            case(data=DATA + b"\0"),
            case(data=record),
        ])

    def test_targets(self):
        # A file page and a stack page have identical bytes. The target
        # provider reports the virtual ranges separately from the loader.
        bindings = []
        a = self.bind_bytes("a", struct.pack("<8Q", *FIRST, 11, 16) + DATA, bindings)
        b = self.bind_bytes("b", struct.pack("<8Q", *SECOND, 14, 16) + DATA, bindings)
        data = self.bind_bytes("d", DATA, bindings)
        body = "\n".join(bindings) + f"""
rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int) is Empty
file is rows append ((31, 8, 11, 0, 11, 128, 7, 1), {a}, 7, 1, {data})
pages is file append ((31, 8, 11, 1, 13, 144, 7, 2), {b}, 7, 2, {data})
stale is file append ((31, 8, 11, 1, 13, 144, 7, 2), {b}, 7, 3, {data})
none : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
left is (7, 1, 128, 136, true, false, true)
right is (7, 2, 144, 152, true, true, false)
first-row is none append left
both is first-row append right
review is fn (targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), current : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int)) -> (Nat, List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), Boolean)
  access : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  expected is access append (128, 136, true, false, true) append (144, 152, true, true, false)
  result is memory image-frames checked-handoff ((31, 8, 11, 7, 8, 2), (current, targets))
  backed is policy elf-loads image-backed? (((31, 8, 11, 1), 8, 1), (expected, result runs))
  (entry-count (result records), result runs, backed)
(
  review (both, pages),
  review (both, stale),
  review (first-row, pages),
  review (both append right, pages),
  review (none append right append left, pages),
  review (first-row append (8, 2, 144, 152, true, true, false), pages),
  review (first-row append (7, 1, 144, 152, true, true, false), pages),
  review (first-row append (7, 2, 136, 144, true, true, false), pages),
  review (first-row append (7, 2, 144, 160, true, true, false), pages),
  review (first-row append (7, 2, 144, 152, true, true, true), pages),
  review (first-row append (7, 2, 144, 152, true, false, false), pages)
)
"""
        left = (31, 8, 11, 0, 128, 136, True, False, True)
        right = (31, 8, 11, 1, 144, 152, True, True, False)
        read_only = (31, 8, 11, 1, 144, 152, True, False, False)
        answer = ((2, [left, right], True),) + ((0, [], False),) * 9 + (
            (2, [left, read_only], False),
        )
        self.compare_text(body, "use library memory (version is v0.1)\n" + POLICY,
                          [FRAMES, LOADS], display(answer), check_file=True)


if __name__ == "__main__":
    unittest.main()
