"""Compare Topal dependency, graph and acquisition decisions on hosted x86-64."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from test_device_tree import Some, display
from test_provider_graph import GRAPH, expected as graph_rows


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


class HostedComparison(unittest.TestCase):
    def output(self, command, source=""):
        result = subprocess.run(
            command, cwd=ROOT, input=source.encode(), capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def compare(self, module, expression, answer):
        source = module.read_text(encoding="utf-8") + f"\n{expression}\n"
        expected = (answer + "\n").encode()
        self.assertEqual(self.output([TOPAL], source), expected)
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE, prefix="hosted-policy-") as work:
            app = Path(work) / module.name
            app.write_text(source, encoding="utf-8")
            for level in ("-O0", "-O2"):
                with self.subTest(level=level):
                    output = Path(work) / f"{module.stem}{level}"
                    self.assertEqual(self.output([
                        TOPALC, level, "--target", "x86_64-unknown-linux-gnu", "-o", output, app,
                    ]), b"")
                    self.assertEqual(self.output([output]), expected)

    def check_row(self, inputs, decisions):
        # Append calls using only this file's fixed examples.
        calls = ",\n  ".join(f'solve "{text}"' for text in inputs)
        self.compare(self.module, f"(\n  {calls}\n)", "(" + ", ".join(decisions) + ")")


class CompiledPolicy(HostedComparison):
    """TK-DRIVER-DEPENDENCY-001."""

    module = POLICY

    def test_typed_and_text(self):
        self.compare(POLICY, """(
  dependency-decision (true, Resolved, Waiting),
  solve "required resolved waiting",
  solve "required resolved waiting extra"
)""", "(Defer, Defer, InvalidInput)")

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


class CompiledGraph(HostedComparison):
    """TK-DRIVER-GRAPH-001."""

    module = GRAPH

    def test_links(self):
        cycle = [(0, 1), (1, 2), (2, 1), (0, 3)]
        graphs = [
            [], cycle, cycle[:2] + cycle[3:], cycle[::-1] + [(0, 1)],
            [(4, 4), (5, 4), (7, 8)], [(4294967303, 5), (5, 4294967303)],
        ]
        inputs = [" ".join(f"{a} {b}" for a, b in links) for links in graphs]
        answers = [display(Some(graph_rows(links))) for links in graphs]
        self.check_row(inputs + ["0 1 2", "0 -1"], answers + ["None", "None"])

    def test_reachability_rows(self):
        # Exercise nested List display directly, before public classification.
        links = [(0, 1), (1, 2), (2, 1), (0, 3)]
        rows = [(0, [1, 3, 2]), (1, [2, 1]), (2, [1, 2])]
        expression = f"links : List (Int, Int) is {display(links)}\nclosure links"
        self.compare(GRAPH, expression, display(rows))


class CompiledLedger(HostedComparison):
    """TK-DRIVER-ACQUISITION-001 on independent ledger snapshots."""

    def test_planning_and_cleanup(self):
        source = """plan : List (Int, Int) is Entry ((13, 1), Empty)
done : List (Int, Int) is Empty
held : List (Int, Int, Int) is Entry ((13, 1, 8), Entry ((13, 1, 7), Empty))
none-held : List (Int, Int, Int) is Empty
(
  prepare (plan, Request (13, 1)),
  prepare (plan, Request (13, 2)),
  prepare (plan, Begin),
  transfer (plan, held),
  transfer (done, held),
  rollback held,
  rollback none-held
)"""
        plan = display([(13, 1)])
        repeated = display([(13, 1), (13, 1)])
        held = display([(13, 1, 8), (13, 1, 7)])
        expected = (
            f"Advanced Planning {repeated}",
            f"Refused (Planning {plan}, MixedGenerations)",
            f"Advanced Collecting ({plan}, Empty)",
            f"Refused (Collecting ({plan}, {held}), IncompletePlan)",
            f"Advanced Transferred {held}",
            f"Advanced Releasing {held}",
            "Advanced RolledBack",
        )
        ledger = KERNEL / "kernel/drivers/acquisitions.t"
        self.compare(ledger, source, "(" + ", ".join(expected) + ")")


if __name__ == "__main__":
    unittest.main()
