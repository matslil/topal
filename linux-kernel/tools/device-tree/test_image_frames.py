"""TK-LINUX-ELF-IMAGE-FRAMES-001. Compare inert slot and mapping observations."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import display
from test_elf_loads import LOADS, POLICY


FRAMES = LOADS.parents[1] / "memory/image-frames.t"
MAX = 2**64 - 1
FIRST = (31, 8, 11, 0, 11, 128)
SECOND = (31, 8, 11, 1, 13, 144)
DATA = b"abcd\0\0\0\xff"


class ImageFrames(PublishedComparison):
    show_stages = True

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


if __name__ == "__main__":
    unittest.main()
