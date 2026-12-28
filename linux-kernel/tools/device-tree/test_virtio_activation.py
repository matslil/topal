"""TK-DEC-803. Ordered common-field reports for one invented block queue."""

import unittest

from published_directory import PublishedComparison
from test_block_read import TRANSPORT
from test_device_tree import Some, display
from test_virtio_config import CONFIG
from test_virtio_negotiation import prefixes


ACTIVATION = [
    (31, 20, 1, False, 11), (32, 21, 1, False, 42), (33, 22, 2, False, 0),
    (34, 24, 2, False, 256), (35, 28, 2, False, 0),
    (36, 28, 2, True, 1), (37, 28, 2, False, 1),
    (38, 22, 2, False, 0), (39, 24, 2, False, 256), (40, 21, 1, False, 42),
    (41, 20, 1, False, 11), (42, 20, 1, True, 15), (43, 20, 1, False, 15),
    (44, 22, 2, False, 0), (45, 24, 2, False, 256), (46, 28, 2, False, 1),
    (47, 21, 1, False, 42), (48, 20, 1, False, 15),
]
KEY = (7, 3, 42, 0, 256, 9)
REFERENCES = [(KEY, 1, 31, 0), (KEY, 2, 32, 0), (KEY, 3, 33, 0)]
BUFFERS = """
resources is (512, 1025, 9)
identity is (7, 3, 42, 0, 256, 9)
table is ((identity, 1, 4096, 16), 31)
available is ((identity, 2, 518, 2), 32)
returned is ((identity, 3, 2054, 4), 33)
"""
SETUP = BUFFERS + """
populate is transport virtio-config pci-population
activate is transport virtio-config queue-activation
request is transport virtio-config activation-operation
checked is transport virtio-config activation-confirmation
layout is transport virtio-config active-layout
empty : List (Int, Int) is Empty
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
inputs is (Some (7, 3, 4096), (7, 3, 3, 4164, 5, false), (7, 3, 68, 1, 11), sample)
selected is Some (7, 3, 0, 256, 0)
none-yet : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
partial is none-yet append table append available
receipts is partial append returned
population is populate (inputs, (selected, resources, receipts))
a0 : List (Int, Int, Int, Boolean, Int) is Empty
""" + prefixes(ACTIVATION, "a")
PREPARATION = """
prepare is transport virtio-config prepared-reference
needed is transport virtio-config queue-needed
installed is transport virtio-config queue-installation
initial is populate (inputs, (selected, resources, none-yet))
one is populate (inputs, (selected, resources, none-yet append table))
two is populate (inputs, (selected, resources, partial))
"""


class VirtioActivation(PublishedComparison):
    show_stages = True

    def compare_activation(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        body = SETUP + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, TRANSPORT, [CONFIG], display(expected), check_file=True)

    def test_preparation(self):
        cases = []
        for i, (state, name, size, alignment) in enumerate([
                ("initial", "table", 4096, 16), ("one", "available", 518, 2),
                ("two", "returned", 2054, 4)]):
            cases.extend([
                (f"prepare ({state}, ({name}, true, true))", Some(REFERENCES[i])),
                (f"prepare ({state}, ({name}, false, true))", None),
                (f"prepare ({state}, ({name}, true, false))", None),
                (f"needed {state}", Some((KEY, i + 1, size, alignment))),
                (f"installed {state}", []),
                (f"request (activate ({state}, a0))", None),
            ])
        self.compare_activation(cases + [
            ("prepare (population, (returned, true, true))", None),
            ("installed population", [9, 31, 32, 33]),
        ], PREPARATION)

    def test_preparation_mismatch(self):
        cases = []
        for i in range(len(KEY)):
            other = list(KEY)
            other[i] += 1
            part = ((tuple(other), 3, 2054, 4), 33)
            cases.append((f"prepare (two, ({display(part)}, true, true))", None))
        for role, size, alignment, label in [
                (2, 2054, 4, 33), (3, 2053, 4, 33), (3, 2055, 4, 33),
                (3, 2054, 2, 33), (3, 2054, 4, 0), (3, 2054, 4, -1),
                (3, 2054, 4, 31), (3, 2054, 4, 32)]:
            part = ((KEY, role, size, alignment), label)
            cases.append((f"prepare (two, ({display(part)}, true, true))", None))
        self.compare_activation(cases + [
            ("prepare (initial, (available, true, true))", None),
            ("prepare (one, (returned, true, true))", None),
            ("prepare (broken, (returned, true, true))", None),
        ], PREPARATION + "broken is populate (inputs, (selected, resources, partial append table))\n")

    def test_prefixes(self):
        cases = []
        for i, (step, delta, width, write, value) in enumerate(ACTIVATION):
            output = Some(value) if write else None
            state = f"(activate (population, a{i}))"
            cases.extend([(f"request {state}", Some((step, delta, width, output))),
                          (f"layout (checked {state})", None)])
        self.compare_activation(cases + [
            ("request (activate (population, a18))", None),
            ("layout (checked (activate (population, a18)))",
             Some(((7, 3, 25165824, 512, 1024), (42, 256, 512, 254, 1025)))),
        ])

    def test_reports(self):
        cases = []
        for step, field, bad in [
                (31, 0, 30), (31, 4, 15), (32, 4, 41), (33, 4, 1), (34, 4, 128),
                (35, 4, 1), (36, 1, 24), (36, 2, 1), (36, 3, False), (36, 4, 0),
                (37, 3, True), (37, 4, 0), (38, 4, 1), (39, 4, 0), (40, 4, 43),
                (41, 4, 75), (42, 4, 11), (43, 3, True), (43, 4, 11), (44, 4, 1),
                (45, 4, 512), (46, 4, 0), (47, 4, 43), (48, 4, 79)]:
            row = list(ACTIVATION[step - 31])
            row[field] = bad
            state = f"(activate (population, a{step - 31} append {display(tuple(row))}))"
            cases.extend([(f"request {state}", None), (f"layout (checked {state})", None)])
        self.compare_activation(cases)

    def test_publication(self):
        cases = []
        for parts in ["none-yet", "partial", "partial append table", "receipts append returned"]:
            state = f"(populate (inputs, (selected, resources, {parts})))"
            cases.extend([(f"request (activate ({state}, a0))", None),
                          (f"layout (checked (activate ({state}, a18)))", None)])
        for rows in ["a18 append (48, 20, 1, false, 15)", "a6 append (38, 22, 2, false, 0)",
                     "a7 append (37, 28, 2, false, 1) append (38, 22, 2, false, 0)"]:
            state = f"(activate (population, {rows}))"
            cases.extend([(f"request {state}", None), (f"layout (checked {state})", None)])
        self.compare_activation(cases)


if __name__ == "__main__":
    unittest.main()
