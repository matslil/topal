"""TK-DRIVER-CLOCK-REGISTRY-001. Compile the same fixed histories as the interpreter."""

from pathlib import Path
import subprocess
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()
