"""TK-EXT4-EXTERNAL-TREE-001. Synthetic extent maps in ordinary Topal."""

import re
import struct
import unittest

from published_directory import PublishedComparison
from test_crc32c import CHECKSUMS, CRC, crc32c
from test_device_tree import Some, display
from test_ext4 import EXTENTS, FILESYSTEMS


END = 2**32 - 1
SEED = 0xB9C1D2E3
TREE = EXTENTS.with_name("ext4-tree.t")
USED = [(10, 14), (26, 27)]


def prefix(depth, rows, capacity, *, magic=0xF30A, count=None):
    raw = bytearray(12 * (1 + capacity))
    struct.pack_into("<HHHHI", raw, 0, magic, len(rows) if count is None else count,
                     capacity, depth, 0)
    for i, row in enumerate(rows, 1):
        logical, *fields = row
        block = fields[-1]
        if depth:
            struct.pack_into("<IIHH", raw, i * 12, logical, block % 2**32,
                             block >> 32, 0)
        else:
            struct.pack_into("<IHHI", raw, i * 12, logical, fields[0],
                             block >> 32, block % 2**32)
    return bytes(raw)


def index(*rows, depth=1, **fields):
    return prefix(depth, rows, 4, **fields)


class Ext4Tree(PublishedComparison):
    show_stages = True

    def structural(self, method, cases):
        bindings = [f"check is filesystems ext4-extents {method}",
                    "empty : List (Int, Int) is Empty",
                    "held is empty append (10, 14) append (26, 27)"]
        seen, calls, answers = {}, [], []
        for arguments, raw, expected in cases:
            if isinstance(raw, bytes):
                if raw not in seen:
                    seen[raw] = self.bind_bytes(len(seen), raw, bindings)
                raw = seen[raw]
            calls.append(f"check ({display(arguments)}, ({raw}, held))")
            if method == "external-leaf":
                answers.append("InvalidLeaf" if expected is None else
                               "LeafRuns " + display(expected.value))
            else:
                answers.append(display(expected))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, FILESYSTEMS, [EXTENTS],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_root(self):
        # The first key can be nonzero. A bad later sibling invalidates
        # the entire index before the reader sees any child block.
        limits = (2, 128)
        pair = index((3, 32), (9, 20))
        top = 2**48 - 1
        self.structural("inode-index", [
            (limits, pair, Some(([(32, 0, 3, 9), (20, 0, 9, END)],
                                 USED + [(32, 33), (20, 21)]))),
            ((1, top + 1), index((END - 1, top), depth=5),
             Some(([(top, 4, END - 1, END)], USED + [(top, top + 1)]))),
            (limits, index((0, 2), (1, 127), depth=2),
             Some(([(2, 1, 0, 1), (127, 1, 1, END)], USED + [(2, 3), (127, 128)]))),
            *((limits, data, None) for data in (
                index(), pair[:-1], pair + b"x", index((0, 32), count=5),
                index((0, 32), magic=0), index((0, 1, 32), depth=0),
                index((0, 32), depth=6), index((3, 32), (3, 33)),
                index((9, 32), (3, 33)), index((0, 32), (END, 20)),
                index((0, 32), (5, 32)), index((0, 32), (8, 10)),
                index((0, 26)), index((0, 1)), index((0, 128)),
                pair[:4] + b"\x05" + pair[5:],
                "(sample0 select-index (0 .. 59)) append 256",
            )),
            ((0, 128), pair, None), ((2, 2**48 + 1), pair, None),
        ])

    def test_index(self):
        node = prefix(2, [(5, 21), (11, 24)], 3)
        args = (2, 128, 2, 5, 13)
        self.structural("external-index", [
            (args, node, Some(([(21, 1, 5, 11), (24, 1, 11, 13)],
                               USED + [(21, 22), (24, 25)]))),
            ((2, 128, 1, 5, 13), node, None),
            ((2, 128, 2, 4, 13), node, None),
            ((2, 128, 2, 5, 11), node, None),
            ((2, 128, 2, 5, END + 1), node, None),
            ((2, 128, 5, 5, 13), prefix(5, [(5, 21)], 1), None),
            *((args, data, None) for data in (
                node[:-1], node + bytes(12), prefix(2, [], 1),
                prefix(2, [(5, 22), (9, 22)], 2),
                prefix(2, [(5, 22), (9, 13)], 2), prefix(2, [(5, 25)], 1, count=2),
            )),
        ])

    def test_leaf(self):
        args = (2, 128, 5, 18)
        runs = [(5, 2, 31), (7, 0x8002, 28), (11, 7, 50)]
        node = prefix(0, runs, 4)
        self.structural("external-leaf", [
            (args, node, Some(([(5, 31, 33), (11, 50, 57)],
                               USED + [(31, 33), (28, 30), (50, 57)]))),
            (args, prefix(0, [], 1), Some(([], USED))),
            ((2, 128, 4, 18), node, None),
            ((2, 128, 5, 17), node, None),
            *((args, data, None) for data in (
                node[:-1], node + bytes(12), prefix(1, [(5, 21)], 1),
                prefix(0, [(5, 1, 26)], 1), prefix(0, [(5, 0x8002, 9)], 1),
                prefix(0, [(5, 0, 31)], 1), prefix(0, [(5, 2, 127)], 1),
                prefix(0, [(5, 2, 31), (6, 2, 35)], 2),
                prefix(0, [(5, 2, 31), (9, 0x8002, 32)], 2),
            )),
        ])

    def node(self, name, depth, rows, capacity=84, *, seed=SEED, change=None):
        data = bytearray(prefix(depth, rows, capacity))
        data.extend(struct.pack("<I", crc32c(data, seed)))
        data.extend(bytes(1024 - len(data)))
        if change is not None:
            data[change] ^= 1
        # Share the zero-filled slots, including the bytes covered by CRC.
        parts = []
        start = 0
        for match in re.finditer(b"\\0{12,}", data):
            if match.start() > start:
                parts.append(self.bind_bytes(f"{name}x{start}", bytes(data[start:match.start()]),
                                             self.bindings))
            size = match.end() - match.start()
            for i in range(size.bit_length()):
                if size & (1 << i):
                    parts.append(f"pad{i}")
            start = match.end()
        if start < len(data):
            parts.append(self.bind_bytes(f"{name}x{start}", bytes(data[start:]), self.bindings))
        self.bindings.append(f"{name} is " + " concat ".join(parts))

    def prepare(self, mapping):
        self.bindings = [
            "begin is filesystems ext4-tree tree-begin",
            "ask is filesystems ext4-tree tree-request",
            "accept is filesystems ext4-tree tree-advance",
            "runs is filesystems ext4-tree tree-runs",
            "used is filesystems ext4-tree tree-ranges",
            "empty : List (Int, Int) is Empty",
            "held is empty append (10, 14) append (26, 27)",
            "pad0 : List Int is Entry (0, Empty)",
            *[f"pad{i} is pad{i-1} concat pad{i-1}" for i in range(1, 11)],
        ]
        inode = self.bind_bytes("inode", mapping, self.bindings)
        self.bindings.append(f"initial is begin ((2, 128, 1024, {SEED}), ({inode}, held))")

    @staticmethod
    def status(state):
        return f"(ask {state}, runs {state}, used {state})"

    def walk(self, calls, expected):
        # Exercise the checksum module directly in both source modes.
        control = f"checksums crc32c crc32c ({SEED}, pad0)"
        # The inode-only reader must still withhold the physical address.
        direct = "filesystems ext4-extents initialized ((2, 128, 3), sampleinode)"
        body = "\n".join(self.bindings) + "\n(" + ",\n".join([control, direct, *calls]) + ")\n"
        self.compare_text(body, CHECKSUMS + FILESYSTEMS, [CRC, EXTENTS, TREE],
                          display((Some(crc32c(bytes(1), SEED)), None, *expected)), check_file=True)

    def test_walk(self):
        # Descend the first branch before returning to its sibling.
        self.prepare(index((3, 32), (21, 20), depth=2))
        self.node("branch", 1, [(3, 45), (11, 39)])
        self.node("first", 0, [(3, 2, 70), (5, 0x8002, 80), (7, 1, 93),
                               (8, 1, 86), (9, 2, 90)])
        self.node("second", 0, [(11, 1, 65)], 2)
        self.node("other", 1, [(21, 41)], 1)
        self.node("last", 0, [(21, 2, 100)])
        requests = [(32, 1024, 1, 3, 21), (45, 1024, 0, 3, 11),
                    (39, 1024, 0, 11, 21), (20, 1024, 1, 21, END),
                    (41, 1024, 0, 21, END)]
        prior = "initial"
        calls, expected = [], []
        for i, (request, node) in enumerate(zip(requests, ["branch", "first", "second",
                                                            "other", "last"], strict=True)):
            calls.append(self.status(prior))
            expected.append((Some(request), None, None))
            self.bindings.append(f"step{i} is accept ({prior}, Some ({display(request)}, {node}))")
            prior = f"step{i}"
        allocations = USED + [(32, 33), (20, 21), (45, 46), (39, 40), (70, 72),
                              (80, 82), (93, 94), (86, 87), (90, 92), (65, 66),
                              (41, 42), (100, 102)]
        runs = [(3, 70, 72), (7, 93, 94), (8, 86, 87), (9, 90, 92),
                (11, 65, 66), (21, 100, 102)]
        self.bindings.append(f"extra is accept (step4, Some ({display(requests[-1])}, last))")
        calls.extend([self.status("step4"), self.status("extra")])
        expected.extend([(None, Some(runs), Some(allocations)), (None, None, None)])
        self.walk(calls, expected)

    def outcomes(self, rows):
        calls, expected = [], []
        for i, (expression, answer) in enumerate(rows):
            self.bindings.append(f"observed{i} is {expression}")
            calls.append(self.status(f"observed{i}"))
            expected.append(answer)
        self.walk(calls, expected)

    def test_receipts(self):
        self.prepare(index((3, 32)))
        self.node("good", 0, [(3, 1, 70)], 2)
        self.node("slots", 0, [(3, 1, 70)], 2, change=35)
        self.node("tail", 0, [(3, 1, 70)], 2, change=36)
        self.node("padding", 0, [(3, 1, 70)], 2, change=40)
        self.node("wrong", 0, [(3, 1, 70)], 2, seed=SEED - 1)
        self.node("empty-node", 0, [], 2)
        self.bindings.extend([
            "absent : Optional ((Int, Int, Int, Int, Int), List Int) is None",
            "oversize is (good select-index (0 .. 4)) append 85",
            "huge is oversize concat (good select-index (5 .. 1024))",
        ])
        request = (32, 1024, 0, 3, END)
        valid = (None, Some([(3, 70, 71)]), Some(USED + [(32, 33), (70, 71)]))
        failed = (None, None, None)
        rows = [("accept (initial, absent)", failed)]
        for field in range(5):
            crossed = list(request)
            crossed[field] ^= 1
            rows.append((f"accept (initial, Some ({display(tuple(crossed))}, good))", failed))
        for data in ["slots", "tail", "wrong", "huge", "good select-index (0 .. 1023)",
                     "good append 0", "(good select-index (0 .. 1023)) append 256"]:
            rows.append((f"accept (initial, Some ({display(request)}, {data}))", failed))
        for data in ["padding", "good"]:
            rows.append((f"accept (initial, Some ({display(request)}, {data}))", valid))
        rows.append((f"accept (initial, Some ({display(request)}, empty-node))",
                     (None, Some([]), Some(USED + [(32, 33)]))))
        self.outcomes(rows)

    def test_siblings(self):
        self.prepare(index((0, 32), (9, 20)))
        first = display((32, 1024, 0, 0, 9))
        second = display((20, 1024, 0, 9, END))
        self.node("first", 0, [(0, 2, 70), (5, 0x8002, 80)], 2)
        self.node("last", 0, [(9, 2, 72)], 1)
        self.node("crossing", 0, [(0, 10, 70)], 1)
        self.node("sibling", 0, [(0, 2, 19)], 1)
        self.node("stale", 0, [(9, 2, 72)], 1, change=25)
        self.node("overlap", 0, [(9, 2, 71)], 1)
        self.node("unwritten", 0, [(9, 1, 81)], 1)
        self.node("parent", 0, [(9, 1, 32)], 1)
        self.node("key", 0, [(10, 1, 72)], 1)
        self.node("wrong-depth", 1, [(9, 40)], 1)
        self.bindings.extend([
            f"partial is accept (initial, Some ({first}, first))",
            f"lost is accept (partial, Some ({second}, stale))",
        ])
        failed = (None, None, None)
        self.outcomes([
            (f"accept (initial, Some ({second}, last))", failed),
            (f"accept (initial, Some ({first}, crossing))", failed),
            (f"accept (initial, Some ({first}, sibling))", failed),
            (f"accept (partial, Some ({first}, first))", failed),
            ("lost", failed),
            (f"accept (lost, Some ({second}, last))", failed),
            *((f"accept (partial, Some ({second}, {node}))", failed)
              for node in ["overlap", "unwritten", "parent", "key", "wrong-depth"]),
            (f"accept (partial, Some ({second}, last))",
             (None, Some([(0, 70, 72), (9, 72, 74)]),
              Some(USED + [(32, 33), (20, 21), (70, 72), (80, 82), (72, 74)]))),
        ])

    def test_descendants(self):
        self.prepare(index((2, 32), (10, 20), depth=2))
        first = display((32, 1024, 1, 2, 10))
        self.node("cycle", 1, [(2, 32)], 1)
        self.node("duplicate", 1, [(2, 20)], 1)
        self.node("later", 1, [(2, 33), (10, 34)], 2)
        self.node("valid", 1, [(2, 33)], 1)
        self.node("damaged", 1, [(2, 33)], 1, change=24)
        failed = (None, None, None)
        self.outcomes([
            *((f"begin ((2, 128, {width}, {seed}), (sampleinode, held))", failed)
              for width, seed in [(0, SEED), (3072, SEED), (131072, SEED),
                                  (1024, -1), (1024, 2**32)]),
            *((f"begin ((2, 128, 1024, {SEED}), (sampleinode, held append {display(span)}))",
               failed) for span in [(-1, 1), (5, 5), (124, 129), (32, 33)]),
            *((f"accept (initial, Some ({first}, {node}))", failed)
              for node in ["cycle", "duplicate", "later", "damaged"]),
            (f"accept (initial, Some ({first}, valid))",
             (Some((33, 1024, 0, 2, 10)), None, None)),
        ])


if __name__ == "__main__":
    unittest.main()
