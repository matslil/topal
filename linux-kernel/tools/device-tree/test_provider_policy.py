"""Dependency decisions, wait snapshots and fixed clock acquisition records."""

import itertools
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from clock_session import Registry, exercise, replies, selected_providers
from inspect_dtb import CACHE, GRAPH, KERNEL, TOPAL, ResultReader, evaluate, graph_flags, inspect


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
        return report

    def test_compiled_board_observations(self):
        report = self.compiled_board(SOURCE)
        nodes = {node["path"]: node for node in report["nodes"]}
        with self.assertRaisesRegex(ValueError, "unavailable node /controller"):
            selected_providers(report, "/client")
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
        report = self.compiled_board(SOURCE.with_name("fixed-clock.dts"))
        _, client, source = report["nodes"]
        self.assertEqual(len(client["references"]["clocks"]), 2)
        self.assertEqual(client["fixed_clock_requests"], [44, 44])
        self.assertEqual(source["fixed_clock"], {
            "frequency_hz": "4294967303", "accuracy_ppb": 25, "output_name": "reference",
        })
        candidates = ["AcquisitionCandidate"] * 2
        first_receipt, second_receipt = (1, 1, 1), (1, 1, 2)
        expected = {
            "dtb_sha256": report["dtb_sha256"], "consumer": "/client", "providers_drained": 1,
        }
        self.assertEqual(exercise(report, "/client"), {
            **expected, "decisions": candidates, "setup": "Transferred",
            "rates_hz": ["4294967303"] * 2,
            "receipts": [first_receipt, second_receipt],
            "released": [second_receipt, first_receipt],
        })
        self.assertEqual(exercise(report, "/client", 2), {
            **expected, "decisions": candidates + ["ProviderRetiring"], "setup": "RolledBack",
            "rates_hz": [], "receipts": [first_receipt], "released": [first_receipt],
        })
        self.assertEqual(exercise(report, "/client", 1), {
            **expected, "decisions": candidates + ["Defer"], "setup": "RolledBack",
            "rates_hz": [], "receipts": [], "released": [],
        })
        for position in (0, 3):
            with self.assertRaisesRegex(ValueError, "retirement position"):
                exercise(report, "/client", position)

    def test_shutdown_before_release(self):
        report = self.compiled_board(SOURCE.with_name("fixed-clock.dts"))
        for retirement, remaining in ((None, [2, 1, 0]), (2, [1, 0]), (1, [0])):
            with self.subTest(retire_before=retirement):
                result = exercise(report, "/client", retirement, shutdown_before_release=True)
                self.assertEqual(result["shutdown_remaining"], remaining)
                self.assertEqual(result["providers_drained"], 1)
                self.assertEqual(result["setup"], "RolledBack" if retirement else "Transferred")
                self.assertEqual(result["rates_hz"], [] if retirement else ["4294967303"] * 2)
                receipts = [(1, 1, 1), (1, 1, 2)][:remaining[0]]
                self.assertEqual(result["receipts"], receipts)
                self.assertEqual(result["released"], receipts[::-1])

    def test_clock_ancestry_session(self):
        report = self.compiled_board(SOURCE.with_name("clock-ancestry.dts"))
        nodes = {node["path"]: node for node in report["nodes"]}
        self.assertIs(nodes["/bus"]["available"], False)
        self.assertIs(nodes["/bus/spare"]["available"], True)
        for path in ("/bus/client", "/client"):
            with self.subTest(path=path), patch.object(Registry, "send") as send:
                self.assertIs(nodes[path]["available"], True)
                self.assertIsNone(nodes[path]["fixed_clock_requests"])
                with self.assertRaisesRegex(ValueError, "unavailable node /bus"):
                    exercise(report, path)
                send.assert_not_called()
        self.assertEqual(nodes["/sibling"]["fixed_clock_requests"], [8])
        self.assertEqual(exercise(report, "/sibling"), {
            "dtb_sha256": report["dtb_sha256"], "consumer": "/sibling",
            "decisions": ["AcquisitionCandidate"], "setup": "Transferred",
            "rates_hz": ["0"], "receipts": [(1, 1, 1)], "released": [(1, 1, 1)],
            "providers_drained": 1,
        })

    def test_defer_with_another_provider_held(self):
        # A second, separate supplier can drain before its first acquisition.
        # This small synthetic board tests the same adapter without compiling a tree.
        client = {
            "path": "/client", "id": 8, "available": True,
            "fixed_clock_requests": [16, 32],
            "references": {"clocks": [
                {"phandle": 20, "provider": "/a", "arguments": []},
                {"phandle": 22, "provider": "/b", "arguments": []},
            ]},
        }
        providers = [{
            "path": path, "id": owner, "available": True, "phandle": handle,
            "fixed_clock": {"frequency_hz": "1000", "accuracy_ppb": None, "output_name": None},
        } for path, owner, handle in [("/a", 16, 20), ("/b", 32, 22)]]
        report = {
            "nodes": [{"path": "/", "available": True}, client, *providers],
            "dtb_sha256": "synthetic", "phandle_index_valid": True,
        }
        result = exercise(report, "/client", 2)
        self.assertEqual(result["decisions"][-1], "Defer")
        self.assertEqual(result["setup"], "RolledBack")
        self.assertEqual(result["released"], [(1, 1, 1)])
        self.assertEqual(result["providers_drained"], 2)
        for invalid in (None, [], [16], [32, 16], [16, 16], [20, 22]):
            with self.subTest(plan=invalid), patch.object(Registry, "send") as send:
                client["fixed_clock_requests"] = invalid
                with self.assertRaisesRegex(ValueError, "fixed clock selection"):
                    exercise(report, "/client")
                send.assert_not_called()

    def test_provider_selection(self):
        link = {"provider": "/bus/clock", "phandle": 14, "arguments": []}
        root = {"path": "/", "id": 0, "available": True, "references": {"clocks": [link]},
                "fixed_clock_requests": [28]}
        bus = {"path": "/bus", "available": True}
        clock = {"path": "/bus/clock", "id": 28, "phandle": 14,
                 "available": True, "fixed_clock": {}}
        report = {"nodes": [root, bus, clock], "phandle_index_valid": True}
        self.assertEqual(selected_providers(report, "/"), (0, [clock]))
        for obj, key, value in [
            (report, "phandle_index_valid", False), (root, "available", False),
            (bus, "available", False), (bus, "available", None), (clock, "available", None),
            (clock, "phandle", 13), (link, "arguments", [0]), (link, "provider", "/missing"),
            (root["references"], "clocks", None),
        ]:
            with self.subTest(key=key, value=value):
                old = obj[key]
                obj[key] = value
                with self.assertRaises(ValueError):
                    selected_providers(report, "/")
                obj[key] = old
        del root["fixed_clock_requests"]
        with self.assertRaisesRegex(ValueError, "fixed clock selection"):
            selected_providers(report, "/")
        root["fixed_clock_requests"] = [28]
        del clock["fixed_clock"]
        with self.assertRaisesRegex(ValueError, "expected a fixed clock"):
            selected_providers(report, "/")

    def test_registry_reply_shape(self):
        valid = 'Entry ( ("ready", Entry ( 1, Entry ( 4, Empty ) )), Empty )'
        self.assertEqual(replies(ResultReader(valid)), [("ready", (1, 4))])
        draining = 'Entry ( ("draining", Entry ( 2, Empty )), Empty )'
        self.assertEqual(replies(ResultReader(draining)), [("draining", (2,))])
        for bad in (valid + "extra", valid[:-1], valid.replace("ready", "unknown"),
                    valid.replace("ready", "released"), valid.replace(" 4,", " -1,"),
                    draining.replace(" 2,", " 0,"), draining.replace("draining", "drained"),
                    draining.replace("draining", "board-stopped"), valid.replace("ready", "draining")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                replies(ResultReader(bad))

    def test_premature_shutdown_confirmation(self):
        # A valid status in the wrong position must stop the session. Supply
        # synthetic policy and ledger results without running either tool.
        report = {"dtb_sha256": "synthetic", "phandle_index_valid": True, "nodes": [
            {"path": "/", "id": 0, "available": True, "fixed_clock_requests": [8],
             "references": {"clocks": [{"provider": "/clock", "phandle": 2, "arguments": []}]}},
            {"path": "/clock", "id": 8, "available": True, "phandle": 2,
             "fixed_clock": {"frequency_hz": "1000", "accuracy_ppb": None}},
        ]}
        ready = [("ready", (1, 1))]
        granted = [ready, ready, [("acquired", (1, 1, 1))]]
        stopped, drained = ("board-stopped", ()), ("drained", ())
        decisions = ("AcquisitionCandidate", "Advanced Transferred Entry ( (1, 1, 1), Empty )")
        with patch("clock_session.evaluate", side_effect=map(ResultReader, decisions)), patch.object(
            Registry, "send", side_effect=[*granted, [drained, stopped]]
        ) as send:
            with self.assertRaisesRegex(ValueError, "expected .*draining.*received .*drained"):
                exercise(report, "/", shutdown_before_release=True)
            send.assert_called_with("shutdown", "observe 8")

        # With the same transfer, confirmation belongs after the release.
        responses = [
            *granted, [("draining", (1,)), stopped], [("rate", (1000,))],
            [("released", (1, 1, 1)), drained], [stopped, drained],
        ]
        with patch("clock_session.evaluate", side_effect=map(ResultReader, decisions)), patch.object(
            Registry, "send", side_effect=responses
        ):
            result = exercise(report, "/", shutdown_before_release=True)
            self.assertEqual(result["shutdown_remaining"], [1, 0])
            self.assertEqual(result["released"], [(1, 1, 1)])

    def test_inconsistent_replay_preserves_history(self):
        # Feed the adapter stored replies. The registry itself is exercised
        # separately on the compiled board and in its lifetime suite.
        registry = Registry()
        waiting = 'Entry ( ("waiting", Empty), Empty )'
        changed = 'Entry ( ("retiring", Empty), ' + waiting + ' )'
        with patch("clock_session.evaluate", return_value=ResultReader(waiting)):
            self.assertEqual(registry.send("observe 1"), [("waiting", ())])
        for result in (waiting, changed):
            with self.subTest(result=result), patch(
                "clock_session.evaluate", return_value=ResultReader(result)
            ):
                with self.assertRaisesRegex(ValueError, "inconsistent registry replay"):
                    registry.send("observe 2")
                self.assertEqual(registry.commands, ["observe 1"])
                self.assertEqual(registry.rows, [("waiting", ())])


if __name__ == "__main__":
    unittest.main()
