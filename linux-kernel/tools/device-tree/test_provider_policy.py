"""Dependency decisions, wait snapshots and fixed clock acquisition records."""

import itertools
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from inspect_dtb import CACHE, GRAPH, KERNEL, TOPAL, evaluate, graph_flags, inspect


POLICY = KERNEL / "kernel/firmware/provider-policy.t"
LEDGER = KERNEL / "kernel/drivers/acquisitions.t"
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

    def compiled_board(self, source):
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or set DTC to its path")
        board = self.work / "providers.dtb"
        subprocess.run(
            [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-H", "epapr", "-o", board, source],
            check=True, timeout=10,
        )
        report = inspect(board)
        self.assertIsNotNone(report)
        return {node["path"]: node for node in report["nodes"]}

    def test_compiled_board_observations(self):
        nodes = self.compiled_board(SOURCE)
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

    def test_two_requests_for_one_clock(self):
        nodes = self.compiled_board(SOURCE.with_name("fixed-clock.dts"))
        requests = nodes["/client"]["references"]["clocks"]
        self.assertEqual(len(requests), 2)
        # A synthetic registry supplies these identities and observations.
        # They do not come from the firmware or establish a real session.
        registry = {"/clock-4294967303": (91, 4, "ready")}
        plan = []
        confirmations = []
        for ticket, request in enumerate(requests, 10):
            provider = nodes[request["provider"]]
            self.assertEqual(request["arguments"], [])
            self.assertIs(provider["available"], True)
            self.assertEqual(provider["fixed_clock"], {
                "frequency_hz": "4294967303", "accuracy_ppb": 25, "output_name": "reference",
            })
            service, generation, state = registry[request["provider"]]
            self.assertEqual(self.decision(f"required resolved {state}"), "AcquisitionCandidate")
            plan.append(f"request {service} {generation}")
            confirmations.append(f"acquired {service} {generation} {ticket}")

        def replay(events):
            return evaluate(LEDGER, "\n".join(plan + ["begin"] + events)).text

        self.assertEqual(replay(confirmations + ["succeeded"]),
                         "Advanced Transferred Entry ( (91, 4, 11), Entry ( (91, 4, 10), Empty ) )")
        # If the second provider observation changes, defer the attempt
        # and discharge only the resource already acquired.
        self.assertEqual(self.decision("required resolved waiting"), "Defer")
        incomplete = confirmations[:1] + ["failed"]
        self.assertEqual(replay(incomplete), "Advanced Releasing Entry ( (91, 4, 10), Empty )")
        self.assertEqual(replay(incomplete + ["released 91 4 10"]), "Advanced RolledBack")


if __name__ == "__main__":
    unittest.main()
