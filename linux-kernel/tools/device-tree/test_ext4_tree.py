"""TK-EXT4-EXTERNAL-TREE-001. Synthetic extent maps in ordinary Topal."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_ext4 import EXTENTS, FILESYSTEMS


END = 2**32 - 1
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


if __name__ == "__main__":
    unittest.main()
