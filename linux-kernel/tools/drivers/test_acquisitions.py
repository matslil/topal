"""TK-DRIVER-ACQUISITION-001. Exercise the Topal ledger on synthetic records."""

from pathlib import Path
import subprocess
import tempfile
import unittest


KERNEL = Path(__file__).resolve().parents[2]
TOPAL = KERNEL.parent / "target/debug/topal"
SOURCE = KERNEL / "kernel/drivers/acquisitions.t"
CACHE = KERNEL / ".cache/x86_64"


def series(rows):
    return "".join(f"Entry ( {row}, " for row in rows) + "Empty" + " )" * len(rows)


def lines(action, records):
    return [action + " " + " ".join(map(str, record)) for record in records]


class Acquisitions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="acquisitions-")
        cls.addClassCleanup(work.cleanup)
        cls.events = Path(work.name) / "attempt.txt"

    def check(self, records, state, reason=None):
        self.events.write_text("\n".join(records) + "\n", encoding="ascii")
        result = subprocess.run(
            [TOPAL, SOURCE, self.events], capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        expected = f"Advanced {state}" if reason is None else f"Refused ({state}, {reason})"
        self.assertEqual(result.stdout.strip(), expected, records)

    def test_partial_failures_and_transfer(self):
        # The same provider may grant more than one resource. Ticket
        # numbers are deliberately unrelated to acquisition order.
        receipts = [(8, 1, 23), (2, 4, 17), (8, 1, 9), (0, 0, 11)]
        plan = [r[:2] for r in receipts]
        start = lines("request", plan) + ["begin"]
        for count in range(len(receipts) + 1):
            attempt = start + lines("acquired", receipts[:count])
            held = receipts[:count][::-1]
            with self.subTest(count=count):
                pending = plan[count:]
                state = f"Collecting ({series(pending)}, {series(held)})"
                self.check(attempt, state)
                if pending:
                    self.check(attempt + ["succeeded"], state, "IncompletePlan")
                else:
                    self.check(attempt + ["succeeded"], "Transferred " + series(held))
            for released in range(count + 1):
                with self.subTest(count=count, released=released):
                    undo = attempt + ["failed"] + lines("released", held[:released])
                    remaining = held[released:]
                    self.check(undo, "Releasing " + series(remaining) if remaining else "RolledBack")

    def test_empty_plan(self):
        self.check([], "Planning Empty")
        self.check(["begin", "succeeded"], "Transferred Empty")
        self.check(["begin", "failed"], "RolledBack")
        self.check(["begin", "acquired 0 0 0"], "Collecting (Empty, Empty)", "NoRequest")

    def test_acquisition_evidence(self):
        self.check(["request 2 3", "request 9 4", "request 2 4", "begin"],
                   "Planning " + series([(2, 3), (9, 4)]), "MixedGenerations")
        events = ["request 2 3", "request 9 4", "begin", "acquired 2 3 6"]
        state = f"Collecting ({series([(9, 4)])}, {series([(2, 3, 6)])})"
        for record, reason in [
            ("acquired 9 3 1", "WrongSupplier"), ("acquired 2 4 1", "WrongSupplier"),
            ("acquired 9 4 6", "ReusedTicket"), ("acquired 9 4 -1", "InvalidIdentity"),
            ("acquired 9 -1 7", "InvalidIdentity"), ("acquired -1 4 7", "InvalidIdentity"),
            ("begin", "UnexpectedEvent"), ("request 9 4", "UnexpectedEvent"),
            ("released 2 3 6", "UnexpectedEvent"),
        ]:
            with self.subTest(record=record):
                # Later events must never conceal the first rejection.
                self.check(events + [record, "failed", "released 2 3 6"], state, reason)

    def test_rollback_evidence(self):
        events = ["request 4 2", "request 4 2", "begin",
                  "acquired 4 2 3", "acquired 4 2 7", "failed"]
        held = [(4, 2, 7), (4, 2, 3)]
        state = "Releasing " + series(held)
        for receipt in [(4, 2, 3), (4, 2, 5), (4, 1, 7), (9, 2, 7)]:
            with self.subTest(receipt=receipt):
                self.check(events + lines("released", [receipt]), state, "WrongRelease")
        for record in ["failed", "succeeded", "request 1 1", "acquired 1 1 1", "begin"]:
            with self.subTest(record=record):
                self.check(events + [record], state, "UnexpectedEvent")
        release = "released 4 2 7"
        self.check(events + [release, release], "Releasing " + series(held[1:]), "WrongRelease")

    def test_closed_attempts(self):
        setup = ["request 1 2", "begin", "acquired 1 2 0"]
        for ending, state in [
            (["failed", "released 1 2 0"], "RolledBack"),
            (["succeeded"], "Transferred " + series([(1, 2, 0)])),
        ]:
            for record in ["begin", "request 1 2", "acquired 1 2 0", "failed",
                           "succeeded", "released 1 2 0"]:
                with self.subTest(ending=ending, record=record):
                    self.check(setup + ending + [record], state, "UnexpectedEvent")

    def test_bad_request_or_input(self):
        for record in ["request -1 2", "request 1 -2"]:
            with self.subTest(record=record):
                self.check([record], "Planning Empty", "InvalidIdentity")
        for record in ["acquired 1 2 3", "succeeded", "failed", "released 1 2 3"]:
            with self.subTest(record=record):
                self.check([record], "Planning Empty", "UnexpectedEvent")
        for record in ["unknown", "request", "request 3", "request 1 z 2", "begin 0 0",
                       "acquired 1 2", "acquired 1 2 3 4", "released 1 2 none"]:
            with self.subTest(record=record):
                self.check([record], "Planning Empty", "MalformedInput")


if __name__ == "__main__":
    unittest.main()
