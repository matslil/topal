"""TK-DRIVER-DEPENDENCY-001. Pure single-dependency policy checks."""

import itertools
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from inspect_dtb import CACHE, GRAPH, KERNEL, TOPAL, evaluate, graph_flags, inspect


POLICY = KERNEL / "kernel/firmware/provider-policy.t"
SOURCE = KERNEL / "labs/qemu/x86_64/device-tree/providers.dts"


class ProviderPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="provider-policy-")
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)

    def decision(self, data):
        path = self.work / "observation.txt"
        path.write_text(data, encoding="ascii")
        result = subprocess.run(
            [TOPAL, POLICY, path], capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout.strip()

    def test_decision_table(self):
        # The only legal observation without a target is "unchecked".
        absent = {"required": "MissingRequired", "optional": "SkipOptional"}
        without_target = {"invalid": "InvalidReference", "unresolved": "MissingProvider"}
        with_target = {
            "unchecked": "ObserveProvider", "disabled": "DisabledProvider",
            "waiting": "Defer", "ready": "AcquisitionCandidate",
            "failed": "ProviderFailed", "retiring": "ProviderRetiring",
            "cycle": "DependencyCycle", "expired": "WaitExpired",
        }
        references = ["absent", *without_target, "resolved"]
        candidates = set()
        for kind, reference, state in itertools.product(absent, references, with_target):
            with self.subTest(kind=kind, reference=reference, state=state):
                if reference == "resolved":
                    expected = with_target[state]
                elif state != "unchecked":
                    expected = "InconsistentEvidence"
                elif reference == "absent":
                    expected = absent[kind]
                else:
                    expected = without_target[reference]
                result = self.decision(f"{kind} {reference} {state}")
                self.assertEqual(result, expected)
                if result == "AcquisitionCandidate":
                    candidates.add((kind, reference, state))
        self.assertEqual(candidates, {
            ("required", "resolved", "ready"), ("optional", "resolved", "ready"),
        })

    def test_bad_adapter_input(self):
        for text in (
            "", "required", "required resolved", "required resolved ready extra",
            "maybe resolved ready", "optional unknown unchecked", "required resolved ok",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.decision(text), "InvalidInput")

    def test_modeled_wait_observations(self):
        # These are outstanding service waits, independent of the board.
        # Only a participant has a cycle observation. The upstream link
        # continues to wait until the supplier changes or its deadline expires.
        def decisions(waits):
            data = "\n".join(f"{source} {target}" for source, target in waits)
            flags = graph_flags(evaluate(GRAPH, data), waits)
            return [
                self.decision("required resolved " + ("cycle" if flags[edge][0] else "waiting"))
                for edge in waits
            ]

        self.assertEqual(decisions([(1, 2), (2, 3), (3, 2), (2, 4)]), [
            "Defer", "DependencyCycle", "DependencyCycle", "Defer",
        ])
        self.assertEqual(decisions([(1, 2), (2, 3), (2, 4)]), ["Defer"] * 3)

    def test_compiled_board_observations(self):
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or set DTC to its path")
        board = self.work / "providers.dtb"
        subprocess.run(
            [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-o", board, SOURCE],
            check=True, timeout=10,
        )
        report = inspect(board)
        self.assertIsNotNone(report)
        nodes = {node["path"]: node for node in report["nodes"]}
        clocks = nodes["/client"]["references"]["clocks"]
        states = []
        for clock in clocks:
            provider = nodes[clock["provider"]]
            self.assertIsNotNone(provider["available"])
            # This fixture has no registry. A locally available supplier
            # has no observed service readiness, even with a valid link.
            observation = "unchecked" if provider["available"] else "disabled"
            states.append(self.decision(f"required resolved {observation}"))
        self.assertEqual(states, ["ObserveProvider", "DisabledProvider", "ObserveProvider"])


if __name__ == "__main__":
    unittest.main()
