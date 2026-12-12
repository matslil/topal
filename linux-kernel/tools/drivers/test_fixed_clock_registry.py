"""TK-DRIVER-CLOCK-REGISTRY-001. Check the complete Topal reply sequence."""

from itertools import permutations
from pathlib import Path
import subprocess
import tempfile
import unittest


KERNEL = Path(__file__).resolve().parents[2]
TOPAL = KERNEL.parent / "target/debug/topal"
SOURCE = KERNEL / "kernel/drivers/fixed-clock-registry.t"
CACHE = KERNEL / ".cache/x86_64"


def series(entries):
    return "".join(f"Entry ( {entry}, " for entry in entries) + "Empty" + " )" * len(entries)


def reply(text):
    tag, *fields = text.split()
    return f'("{tag}", {series(fields)})'


class ClockCases:
    """Fixed request and expected reply pairs shared by both execution modes."""

    def check(self, steps):
        self.check_many([(None, steps)])

    def test_registration_and_rate_widths(self):
        self.check([
            ("observe 0", "waiting"),
            ("publish 0 0", "ready 1 1"),
            ("publish 0 42 100", "already-published"),
            ("acquire 1 1 0", "acquired 1 1 1"),
            ("rate 1 1 1 0", "rate 0"),
            ("publish 7 18446744073709551615 4294967295", "ready 2 1"),
            ("acquire 2 1 0", "acquired 2 1 2"),
            ("rate 2 1 2 0", "rate 18446744073709551615 4294967295"),
            ("publish 8 4294967303 0", "ready 3 1"),
            ("acquire 3 1 6", "acquired 3 1 3"),
            ("rate 3 1 3 6", "rate 4294967303 0"),
        ])

    def test_draining_and_replacement(self):
        self.check([
            ("publish 20 1000 3", "ready 1 1"),
            ("acquire 1 1 9", "acquired 1 1 1"),
            ("retire 1 1", "closed"),
            ("observe 20", "retiring"),
            ("acquire 1 1 10", "retiring"),
            ("retire 1 1", "retiring"),
            ("publish 20 2000", "retiring"),
            ("rate 1 1 1 9", "rate 1000 3"),
            ("release 1 1 1 9", "released 1 1 1"),
            ("observe 20", "waiting"),
            ("acquire 1 1 10", "waiting"),
            ("rate 1 1 1 9", "not-held"),
            ("publish 20 2000", "ready 1 2"),
            ("acquire 1 1 9", "stale-generation"),
            ("retire 1 1", "stale-generation"),
            ("rate 1 1 1 9", "stale-generation"),
            ("release 1 1 1 9", "stale-generation"),
            ("acquire 1 2 9", "acquired 1 2 2"),
            ("rate 1 2 1 9", "not-held"),
            ("rate 1 2 2 9", "rate 2000"),
        ])

    def test_identity_and_independent_slots(self):
        self.check([
            ("publish 71 5000", "ready 1 1"),
            ("publish 2 6000", "ready 2 1"),
            ("acquire 1 1 31", "acquired 1 1 1"),
            ("acquire 2 1 31", "acquired 2 1 2"),
            ("rate 2 1 1 31", "not-held"),
            ("release 1 1 2 31", "not-held"),
            ("rate 1 1 1 32", "not-held"),
            ("release 1 1 1 32", "not-held"),
            ("rate 1 1 1 31", "rate 5000"),
            ("retire 1 1", "closed"),
            ("release 1 1 1 31", "released 1 1 1"),
            ("release 1 1 1 31", "not-held"),
            ("publish 71 7000", "ready 1 2"),
            ("observe 2", "ready 2 1"),
            ("rate 2 1 2 31", "rate 6000"),
            ("retire 1 2", "closed"),
            ("observe 71", "waiting"),
            ("publish 71 8000", "ready 1 3"),
            ("publish 22 9000", "ready 3 1"),
        ])

    def test_retirement_at_every_release_position(self):
        # Serial interleavings only. Two tickets belong to the same consumer.
        consumers = {1: 5, 2: 8, 3: 5}
        cases = []
        for order in permutations([0, *consumers]):
            steps = [("publish 42 37", "ready 1 1")]
            for ticket, owner in consumers.items():
                steps.append((f"acquire 1 1 {owner}", f"acquired 1 1 {ticket}"))
            outstanding = set(consumers)
            open_slot = True
            for action in order:
                if action == 0:
                    steps.append(("retire 1 1", "closed"))
                    open_slot = False
                else:
                    outstanding.remove(action)
                    owner = consumers[action]
                    steps.append((f"release 1 1 {action} {owner}", f"released 1 1 {action}"))
                expected = "ready 1 1" if open_slot else "retiring" if outstanding else "waiting"
                steps.append(("observe 42", expected))
            steps.append(("publish 42 74", "ready 1 2"))
            cases.append((order, steps))
        self.check_many(cases)

    def test_shutdown_without_holders(self):
        self.check_many([
            ("empty", [
                ("shutdown", "drained"), ("shutdown", "drained"),
                ("publish 1 77", "board-stopped"), ("observe 1", "board-stopped"),
                ("shutdown 1", "invalid-input"), ("shutdown", "drained"),
            ]),
            ("published", [
                ("publish 0 0", "ready 1 1"), ("shutdown 0", "invalid-input"),
                ("shutdown bad", "invalid-input"), ("observe 0", "ready 1 1"),
                ("shutdown", "drained"), ("acquire 1 1 0", "board-stopped"),
                ("retire 1 1", "board-stopped"), ("rate 1 1 1 0", "board-stopped"),
                ("release 1 1 1 0", "board-stopped"), ("shutdown", "drained"),
            ]),
        ])

    def test_shutdown_preserves_only_existing_holdings(self):
        self.check([
            ("publish 5 0 0", "ready 1 1"),
            ("publish 9 4294967303", "ready 2 1"),
            ("acquire 1 1 0", "acquired 1 1 1"),
            ("acquire 2 1 8", "acquired 2 1 2"),
            ("retire 2 1", "closed"),
            ("shutdown", "draining 2"),
            ("observe 5", "board-stopped"),
            ("publish 7 12", "board-stopped"),
            ("acquire 1 1 0", "board-stopped"),
            ("retire 1 1", "board-stopped"),
            ("shutdown extra", "invalid-input"),
            ("release 1 1 1 8", "not-held"),
            ("release 1 1 2 0", "not-held"),
            ("release 1 2 1 0", "stale-generation"),
            ("rate 3 1 2 8", "unknown-service"),
            ("rate 1 1 1 -1", "invalid-value"),
            ("shutdown", "draining 2"),
            ("rate 1 1 1 0", "rate 0 0"),
            ("release 1 1 1 0", "released 1 1 1"),
            ("release 1 1 1 0", "not-held"),
            ("publish 5 333", "board-stopped"),
            ("shutdown", "draining 1"),
            ("rate 2 1 2 8", "rate 4294967303"),
            ("release 2 1 2 8", "released 2 1 2"),
            ("rate 2 1 2 8", "board-stopped"),
            ("shutdown", "drained"),
        ])

    def test_shutdown_at_every_release_position(self):
        # Two requests on one service and a third on a different service.
        holdings = {1: (1, 5), 2: (1, 5), 3: (2, 9)}
        cases = []
        for order in permutations([0, *holdings]):
            steps = [("publish 42 17", "ready 1 1"), ("publish 43 23", "ready 2 1")]
            for ticket, (service, consumer) in holdings.items():
                steps.append((f"acquire {service} 1 {consumer}", f"acquired {service} 1 {ticket}"))
            remaining = set(holdings)
            stopping = False
            for action in order:
                if action == 0:
                    stopping = True
                else:
                    service, consumer = holdings[action]
                    remaining.remove(action)
                    steps.append((f"release {service} 1 {action} {consumer}",
                                  f"released {service} 1 {action}"))
                if stopping:
                    steps.append(("shutdown", f"draining {len(remaining)}" if remaining else "drained"))
            steps.append(("publish 42 74", "board-stopped"))
            cases.append((order, steps))
        self.check_many(cases)

    def test_invalid_values_and_unknown_slots(self):
        self.check([
            ("observe -1", "invalid-value"),
            ("publish -1 0", "invalid-value"),
            ("publish 0 -1", "invalid-value"),
            ("publish 1 18446744073709551616", "invalid-value"),
            ("publish 1 1 -1", "invalid-value"),
            ("publish 1 1 4294967296", "invalid-value"),
            ("observe 1", "waiting"),
            ("acquire 1 1 0", "unknown-service"),
            ("release 1 1 1 0", "unknown-service"),
            ("rate 1 1 1 0", "unknown-service"),
            ("retire 1 1", "unknown-service"),
            ("publish 1 7", "ready 1 1"),
            ("acquire 1 1 -1", "invalid-value"),
            ("acquire 1 1 0", "acquired 1 1 1"),
        ])

    def test_adapter_does_not_drop_invalid_fields(self):
        self.check([("  ", None), ("publish 11 123", "ready 1 1")] + [
            (record, "invalid-input") for record in (
                "unknown", "unknown 7", "publish 2", "acquire 1 1", "retire 1 1 1",
                "observe 2 7", "release 1 1 1", "rate 1 1 1 0 3",
                "publish 12 456 bad", "acquire 1 unexpected 1 3",
            )
        ] + [
            ("observe 12", "waiting"), ("acquire 1 1 3", "acquired 1 1 1"),
            ("rate 1 1 1 3", "rate 123"), ("", None),
        ])


class FixedClockRegistry(ClockCases, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="clock-registry-")
        cls.addClassCleanup(work.cleanup)
        cls.events = Path(work.name) / "records.txt"
        cls.maxDiff = None

    def check_many(self, cases):
        for order, steps in cases:
            with self.subTest(order=order):
                self.check_input(steps)

    def check_input(self, steps):
        self.events.write_text("\n".join(event for event, _ in steps), encoding="ascii")
        result = subprocess.run(
            [TOPAL, SOURCE, self.events], capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        expected = [reply(row) for _, row in steps if row is not None]
        self.assertEqual(result.stdout.strip(), series(expected))


if __name__ == "__main__":
    unittest.main()
