"""TK-BLOCK-TICKETS-001. Compare ticket decisions on invented lifetimes."""

import unittest

from published_directory import PublishedComparison
from test_block_read import DRIVERS, KERNEL
from test_device_tree import Some, display


TICKETS = KERNEL / "kernel/drivers/block-tickets.t"
RESERVE = """
reserve-tickets is drivers block-tickets reserve
no-request : Optional (Int, Int, Int) is None
"""


class BlockTickets(PublishedComparison):
    show_stages = True

    def compare_rows(self, setup, expected):
        names = [name for name, _, _ in expected]
        observations = [f"({name} remaining, {name} receipt)" for name in names]
        answers = [display((supply, receipt)) for _, supply, receipt in expected]
        text = RESERVE + setup + "\n(" + ",\n".join(observations) + ")\n"
        self.compare_text(text, DRIVERS, [TICKETS], "(" + ", ".join(answers) + ")", check_file=True)

    def test_supply(self):
        # Compare with explicit boundaries, including a split across
        # the unsigned 64-bit limit without enumerating the interval.
        high = 2 ** 64
        self.compare_rows(f"""
origin is (7, 3)
requested is (origin, Some (21, 25, 30))
assigned is reserve-tickets ((7, 3, 21, 30), requested)
replay is reserve-tickets (assigned remaining, requested)
kept is reserve-tickets (replay remaining, (origin, Some (25, 25, 30)))
last is reserve-tickets (kept remaining, (origin, Some (25, 30, 30)))
spent is reserve-tickets (last remaining, (origin, Some (30, 30, 30)))
wide is reserve-tickets ((7, 3, {high-1}, {high+1}), (origin, Some ({high-1}, {high}, {high+1})))
""", [
            ("assigned", (7, 3, 25, 30), Some((21, 25, 30))),
            ("replay", (7, 3, 25, 30), None),
            ("kept", (7, 3, 25, 30), Some((25, 25, 30))),
            ("last", (7, 3, 30, 30), Some((25, 30, 30))),
            ("spent", (7, 3, 30, 30), Some((30, 30, 30))),
            ("wide", (7, 3, high, high + 1), Some((high - 1, high, high + 1))),
        ])

    def test_refusals(self):
        supply = (7, 3, 21, 30)
        owner = (7, 3)
        request = (21, 25, 30)
        cases = [
            ("missing", supply, owner, None),
            ("crossed", supply, (8, 3), request),
            ("expired", supply, (7, 4), request),
            ("device", (0, 3, 21, 30), (0, 3), request),
            ("generation", (7, 0, 21, 30), (7, 0), request),
            ("zero-ticket", (7, 3, 0, 30), owner, (0, 25, 30)),
            ("backwards", (7, 3, 21, 20), owner, (21, 21, 20)),
            ("skipped", supply, owner, (22, 25, 30)),
            ("truncated", supply, owner, (21, 25, 29)),
            ("extended", supply, owner, (21, 25, 31)),
            ("before", supply, owner, (21, 20, 30)),
            ("after", supply, owner, (21, 31, 30)),
        ]
        setup = ""
        expected = []
        for name, original, source, bounds in cases:
            proposal = "no-request" if bounds is None else display(Some(bounds))
            setup += f"{name} is reserve-tickets ({display(original)}, ({display(source)}, {proposal}))\n"
            expected.append((name, original, None))
        self.compare_rows(setup, expected)


if __name__ == "__main__":
    unittest.main()
