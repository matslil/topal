"""TK-VIRTIO-CONFIG-001. Fixed observations of one reset block function."""

import unittest

from published_directory import PublishedComparison
from test_block_read import TRANSPORT
from test_device_tree import Some, display
from test_virtio_config import CONFIG


# Ordinal, displacement, field width, write, value. The offer includes
# unsupported bits in both words. Only the chosen subset may return.
REPORTS = [
    (1, 20, 1, False, 0), (2, 20, 1, True, 1), (3, 20, 1, False, 1),
    (4, 20, 1, True, 3), (5, 20, 1, False, 3),
    (6, 0, 4, True, 0), (7, 4, 4, False, 4164),
    (8, 0, 4, True, 1), (9, 4, 4, False, 5),
    (10, 8, 4, True, 0), (11, 12, 4, True, 68),
    (12, 8, 4, True, 1), (13, 12, 4, True, 1),
    (14, 20, 1, True, 11), (15, 20, 1, False, 11),
]
PAIR = Some(((7, 3, 3, 4164, 5, False), (7, 3, 68, 1, 11)))
SETUP = """
exchange is transport virtio-config feature-exchange
request is transport virtio-config feature-operation
result is transport virtio-config negotiated-features
controller is Some (7, 3, 4096)
r0 : List (Int, Int, Int, Boolean, Int) is Empty
"""


def prefixes(rows, name="r"):
    return "".join(f"{name}{i + 1} is {name}{i} append {display(row)}\n"
                   for i, row in enumerate(rows))


class VirtioNegotiation(PublishedComparison):
    show_stages = True

    def compare_exchange(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        setup = SETUP + prefixes(REPORTS) + extra
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, TRANSPORT, [CONFIG], display(expected), check_file=True)

    def test_prefixes(self):
        cases = []
        for step, delta, width, write, value in REPORTS:
            state = f"(exchange (controller, (false, r{step - 1})))"
            operation = Some((step, delta, width, Some(value) if write else None))
            cases.extend([(f"request {state}", operation), (f"result {state}", None)])
        self.compare_exchange(cases + [
            ("request (exchange (controller, (false, r15)))", None),
            ("result (exchange (controller, (false, r15)))", PAIR),
            ("result (exchange (controller, (false, extra)))", None),
        ], "extra is r15 append (16, 20, 1, false, 11)\n")

    def test_reports(self):
        cases = []
        for step, field, bad in [
                (1, 4, 15), (2, 3, False), (3, 4, 3), (4, 4, 2), (5, 4, 67),
                (6, 4, 1), (7, 4, -1), (7, 1, 12), (8, 0, 6), (9, 4, 2**32),
                (9, 4, 0), (9, 4, 3), (10, 1, 0), (11, 4, 4164), (12, 4, 0),
                (13, 4, 5), (14, 2, 4), (15, 3, True), (15, 4, 3), (15, 4, 139)]:
            row = list(REPORTS[step - 1])
            row[field] = bad
            sample = f"r{step - 1} append {display(tuple(row))}"
            state = f"(exchange (controller, (false, {sample})))"
            cases.extend([(f"request {state}", None), (f"result {state}", None)])
        self.compare_exchange(cases)

    def test_platform(self):
        platform = REPORTS.copy()
        platform[8] = (9, 4, 4, False, 7)
        platform[12] = (13, 12, 4, True, 3)
        self.compare_exchange([
            ("result (exchange (controller, (true, p15)))",
             Some(((7, 3, 3, 4164, 7, True), (7, 3, 68, 3, 11)))),
            ("result (exchange (controller, (false, p15)))", None),
            ("request (exchange (controller, (true, r9)))", None),
            ("request (exchange (missing, (false, r0)))", None),
            ("request (exchange (Some (7, 3, 7), (false, r0)))", None),
            ("result (exchange (Some (0, 3, 4096), (false, r15)))", None),
            ("result (exchange (Some (7, 0, 4096), (false, r15)))", None),
        ], "missing : Optional (Int, Int, Int) is None\np8 is r8\n" +
            "".join(f"p{step} is p{step - 1} append {display(row)}\n"
                    for step, row in enumerate(platform[8:], 9)))


if __name__ == "__main__":
    unittest.main()
