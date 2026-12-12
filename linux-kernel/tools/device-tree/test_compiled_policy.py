"""TK-DRIVER-DEPENDENCY-001. Compare hosted Topal results with the decision table."""

from pathlib import Path
import subprocess
import tempfile
import unittest


KERNEL = Path(__file__).resolve().parents[2]
ROOT = KERNEL.parent
POLICY = KERNEL / "kernel/firmware/provider-policy.t"
CACHE = KERNEL / ".cache/x86_64"
TOPAL = ROOT / "target/debug/topal"
TOPALC = ROOT / "target/debug/topalc"
STATES = "unchecked disabled waiting ready failed retiring cycle expired".split()
RESOLVED = (
    "ObserveProvider", "DisabledProvider", "Defer", "AcquisitionCandidate",
    "ProviderFailed", "ProviderRetiring", "DependencyCycle", "WaitExpired",
)


class CompiledPolicy(unittest.TestCase):
    def output(self, command, source=""):
        result = subprocess.run(
            command, cwd=ROOT, input=source.encode(), capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def check_row(self, inputs, decisions):
        # The hosted compiler prints a final expression. Append calls using
        # only this file's fixed examples to the complete, unchanged policy.
        calls = ",\n  ".join(f'solve "{text}"' for text in inputs)
        source = POLICY.read_text(encoding="utf-8") + f"\n(\n  {calls}\n)\n"
        expected = ("(" + ", ".join(decisions) + ")\n").encode()
        self.assertEqual(self.output([TOPAL], source), expected)
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE, prefix="hosted-policy-") as work:
            app = Path(work) / "policy.t"
            app.write_text(source, encoding="utf-8")
            for level in ("-O0", "-O2"):
                with self.subTest(level=level):
                    output = Path(work) / f"policy{level}"
                    self.assertEqual(self.output([
                        TOPALC, level, "--target", "x86_64-unknown-linux-gnu", "-o", output, app,
                    ]), b"")
                    self.assertEqual(self.output([output]), expected)

    def test_decisions(self):
        for kind, absent in (("required", "MissingRequired"), ("optional", "SkipOptional")):
            inconsistent = ("InconsistentEvidence",) * 7
            for reference, expected in (
                ("absent", (absent, *inconsistent)),
                ("invalid", ("InvalidReference", *inconsistent)),
                ("unresolved", ("MissingProvider", *inconsistent)),
                ("resolved", RESOLVED),
            ):
                with self.subTest(kind=kind, reference=reference):
                    inputs = [f"{kind} {reference} {state}" for state in STATES]
                    self.check_row(inputs, expected)

    def test_fields(self):
        self.check_row((
            "", "required", "required resolved", "required resolved ready extra",
            "maybe resolved ready", "optional unknown unchecked", "required resolved ok",
            "  optional  resolved   ready  ",
        ), ("InvalidInput",) * 7 + ("AcquisitionCandidate",))


if __name__ == "__main__":
    unittest.main()
