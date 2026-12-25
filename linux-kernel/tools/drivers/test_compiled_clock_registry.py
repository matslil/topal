"""TK-DRIVER-CLOCK-REGISTRY-001. Compile the same fixed histories as the interpreter."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_fixed_clock_registry import CACHE, ClockCases, KERNEL, SOURCE, reply, series


ROOT = KERNEL.parent
COMPILER = ROOT / "target/debug/topalc"


class CompiledClockRegistry(ClockCases, unittest.TestCase):
    def compare(self, expression, answer):
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE, prefix="hosted-clock-") as work:
            app = Path(work) / SOURCE.name
            app.write_text(SOURCE.read_text(encoding="utf-8") + f"\n{expression}\n", encoding="utf-8")
            for level in ("-O0", "-O2"):
                with self.subTest(level=level):
                    output = Path(work) / f"clock{level}"
                    self.expect([
                        COMPILER, level, "--target", "x86_64-unknown-linux-gnu", "-o", output, app,
                    ], b"")
                    self.expect([output], (answer + "\n").encode())

    def expect(self, command, expected):
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        self.assertEqual(result.stdout, expected)

    def check_many(self, cases):
        # Six histories in one program exhausted the 512 MiB command budget.
        # Use the same fixed records, with a fresh registry per solve call.
        batch_size = 2
        for start in range(0, len(cases), batch_size):
            batch = cases[start:start + batch_size]
            calls, answers = [], []
            for _, steps in batch:
                for record, _ in steps:
                    self.assertRegex(record, r"\A[a-z0-9 -]*\Z")
                data = "\n".join(record for record, _ in steps)
                calls.append(f'solve "{data}"')
                answers.append(series([reply(row) for _, row in steps if row is not None]))
            with self.subTest(orders=[order for order, _ in batch]):
                if len(calls) == 1:
                    self.compare(calls[0], answers[0])
                else:
                    self.compare("(" + ",\n".join(calls) + ")", "(" + ", ".join(answers) + ")")

    def test_typed_publication(self):
        self.compare(
            "apply (initial, Publish (20, 1000, Some 0))",
            "ResultState (State (Entry ( (20, 1, 1, 1000, Some 0, true), Empty ), "
            "Empty, 1), Ready (1, 1))",
        )

    def test_typed_shutdown(self):
        closed = (
            "Quiescing (Entry ( (20, 1, 2, 1000, Some 0, false), Empty ), "
            "Entry ( (1, 2, 7, 0), Empty ), 8)"
        )
        self.compare(
            """slots is no-slots append (20, 1, 2, 1000, Some 0, true)
holders is no-holders append (1, 2, 7, 0)
closing is apply (State (slots, holders, 8), Shutdown)
stopping is Quiescing (no-slots append (20, 1, 2, 1000, Some 0, false), holders, 8)
(closing, apply (stopping, Release (1, 2, 7, 9)), apply (stopping, Release (1, 2, 7, 0)))""",
            f"(ResultState ({closed}, Draining 1), ResultState ({closed}, NotHeld), "
            "ResultState (Detached, Released (1, 2, 7)))",
        )


class ClockFixtureChecks(unittest.TestCase):
    """Check record boundaries and independent histories without compiling."""

    def test_separate_histories(self):
        case = CompiledClockRegistry()
        with patch.object(case, "compare") as compare:
            case.check_many([
                ("closed", [("shutdown", "drained"), ("observe 1", "board-stopped")]),
                ("fresh", [("observe 1", "waiting")]),
            ])
            compare.assert_called_once_with(
                '(solve "shutdown\nobserve 1",\nsolve "observe 1")',
                '(Entry ( ("drained", Empty), Entry ( ("board-stopped", Empty), Empty ) ), '
                'Entry ( ("waiting", Empty), Empty ))',
            )

    def test_invalid_last_record_stops_batch(self):
        case = CompiledClockRegistry()
        for value in ('"', "\\", "\n", "\r", "\0", "é"):
            with self.subTest(value=value), patch.object(case, "compare") as compare:
                with self.assertRaises(AssertionError):
                    case.check_many([
                        ("first", [("observe 1", "waiting")]),
                        ("second", [("shutdown" + value, "invalid-input")]),
                    ])
                compare.assert_not_called()


if __name__ == "__main__":
    unittest.main()
