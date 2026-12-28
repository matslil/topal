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


# TK-DEC-799. Common and device configuration have different regions.
WORDS = [(0, 25165824), (4, 0), (12, 254), (20, 512)]
SURVEY = [
    (16, 1, 20, 1, False, 11), (17, 1, 21, 1, False, 42),
    (18, 1, 18, 2, False, 1), (19, 1, 22, 2, True, 0),
    (20, 1, 22, 2, False, 0), (21, 1, 24, 2, False, 256),
    (22, 1, 28, 2, False, 0), (23, 1, 30, 2, False, 1023),
    *((i, 4, offset, 4, False, value) for i, (offset, value) in enumerate(WORDS, 24)),
    (28, 1, 21, 1, False, 42), (29, 1, 20, 1, False, 11),
]
DISCOVER = """
select is transport virtio-config pci-setup
confirm is transport virtio-config pci-confirm
inspect is transport virtio-config queue-survey
next-field is transport virtio-config survey-operation
observations is transport virtio-config survey-result
changed? is transport virtio-config survey-changed?
proposed is select (controller, (7, 3, 3, 4164, 5, false))
accepted is confirm (proposed, (7, 3, 68, 1, 11))
s0 : List (Int, Int, Int, Int, Boolean, Int) is Empty
""" + prefixes(SURVEY, "s")


class VirtioNegotiation(PublishedComparison):
    show_stages = True

    def compare_exchange(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        setup = SETUP + prefixes(REPORTS) + extra
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, TRANSPORT, [CONFIG], display(expected), check_file=True)

    def test_survey(self):
        cases = []
        for i, (step, kind, delta, width, write, _) in enumerate(SURVEY):
            state = f"(inspect (accepted, s{i}))"
            cases.extend([(f"next-field {state}", Some((step, (kind, delta, width, write)))),
                          (f"observations {state}", None)])
        self.compare_exchange(cases + [
            ("next-field (inspect (accepted, s14))", None),
            ("observations (inspect (accepted, s14))", Some((42, 256, 1023, WORDS))),
            ("changed? (inspect (accepted, s14))", False),
            ("next-field (inspect (proposed, s0))", None),
            ("observations (inspect (accepted, extra))", None),
        ], DISCOVER + "extra is s14 append (30, 1, 20, 1, false, 11)\n")

    def test_survey_failures(self):
        cases = []
        for step, field, bad in [
                (16, 5, 15), (17, 5, 256), (18, 5, 2), (19, 4, False), (19, 5, 1),
                (20, 0, 19), (20, 4, True), (20, 5, 1), (21, 5, 2), (21, 5, 255),
                (21, 5, 65536), (22, 5, 1), (23, 5, 65536), (24, 5, -1), (25, 5, 2**32),
                (26, 2, 8), (27, 1, 1), (27, 3, 1), (28, 5, 43), (29, 5, 75)]:
            row = list(SURVEY[step - 16])
            row[field] = bad
            state = f"(inspect (accepted, s{step - 16} append {display(tuple(row))}))"
            cases.extend([(f"next-field {state}", None), (f"observations {state}", None),
                          (f"changed? {state}", step == 28)])
        self.compare_exchange(cases, DISCOVER)

    def test_survey_offsets(self):
        self.compare_exchange([
            ("next-field (inspect (short, s0))", None),
            ("observations (inspect (plain, minimal))", Some((42, 256, 1023, WORDS[:2]))),
            ("observations (inspect (accepted, minimal))", None),
            ("observations (inspect (full, complete))",
             Some((42, 256, 1023, WORDS[:2] + [(8, 4096)] + WORDS[2:]))),
            ("next-field (inspect (full, s11))", None),
        ], DISCOVER + """
short is confirm (select (Some (7, 3, 23), (7, 3, 3, 68, 1, false)), (7, 3, 68, 1, 11))
plain is confirm (select (Some (7, 3, 8), (7, 3, 3, 0, 1, false)), (7, 3, 0, 1, 11))
full is confirm (select (controller, (7, 3, 3, 70, 1, false)), (7, 3, 70, 1, 11))
minimal is s10 append (26, 1, 21, 1, false, 42) append (27, 1, 20, 1, false, 11)
limits is s10 append (26, 4, 8, 4, false, 4096) append (27, 4, 12, 4, false, 254)
complete is limits append (28, 4, 20, 4, false, 512) append (29, 1, 21, 1, false, 42) append (30, 1, 20, 1, false, 11)
""")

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
