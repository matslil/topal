"""LK-DT-001/002. Check offline board reports and failure classification."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from inspect_dtb import (
    CACHE, KERNEL, MAX_FIXTURE, ResultReader, annotate_dependencies, describe, graph_flags,
)
from test_device_tree import (
    CLOSE, END, Some, blob, cells, display, expected_report, node, prop, shared_clock_fields,
)


TOOL = Path(__file__).with_name("inspect_dtb.py")
BOARD = KERNEL / "labs/qemu/x86_64/device-tree/board.dts"
EMPTY_TREE = (
    "Some ((0, Empty, Entry ( (0, -1, Empty), Empty ), Empty), "
    "Entry ( (0, Some true, Some Empty, Some Empty), Empty ), (Some Empty, Empty), Empty, Empty)"
)


class ReportTests(unittest.TestCase):
    def test_result_shape(self):
        report = describe(ResultReader(EMPTY_TREE).read())
        self.assertEqual(report["nodes"], [{
            "id": 0, "path": "/", "available": True, "compatible": [],
            "registers": [], "properties_hex": {}, "phandle": None, "references": {},
            "reference_errors": {},
        }])
        self.assertIsNone(ResultReader("None").read())
        malformed = EMPTY_TREE.replace("Some true, Some Empty, Some Empty", "None, None, None")
        node = describe(ResultReader(malformed).read())["nodes"][0]
        for field in ("available", "compatible", "registers"):
            self.assertIsNone(node[field])

    def test_incomplete_or_inconsistent_result(self):
        for text in (
            EMPTY_TREE[:-1], EMPTY_TREE + "extra", "None extra", "Some false",
            EMPTY_TREE.replace("Some true", "Some unknown"),
            EMPTY_TREE.replace("(0, Some true", "(1, Some true"),
            EMPTY_TREE.replace("0, -1", "0, 7"),
            EMPTY_TREE.replace("Entry ( (0, Some true, Some Empty, Some Empty), Empty )", "Empty"),
        ):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    describe(ResultReader(text).read())

    def test_long_octet_list(self):
        # List length must not become Python recursion depth.
        text = "Entry ( 255, " * MAX_FIXTURE + "Empty" + " )" * MAX_FIXTURE
        reader = ResultReader(text)
        self.assertEqual(reader.octets(), b"\xff" * MAX_FIXTURE)
        self.assertEqual(reader.pos, len(text))

    def test_reference_consistency(self):
        (cpu, ranges, nodes, _), views, _, _, _ = ResultReader(EMPTY_TREE).read()
        tree = (cpu, ranges, nodes, [(0, "clocks", bytes(4))])
        invalid = ((0, "invalid-index"), [])
        report = describe((tree, views, (None, [(0, "clocks", invalid)]), [], [(0, None)]))
        self.assertIsNone(report["nodes"][0]["fixed_clock_requests"])
        self.assertIs(report["phandle_index_valid"], False)
        self.assertEqual(report["nodes"][0]["references"], {"clocks": None})
        self.assertEqual(report["nodes"][0]["reference_errors"], {
            "clocks": {"reason": "invalid-index", "byte_offset": 0}
        })
        missing = ((0, "missing-provider"), [])
        for result in (
            ([(1, 0), (1, 0)], []), ([(1, 9)], []),
            ([], [(1, "clocks", missing)]), ([], [(0, "other", missing)]),
            ([], [(0, "clocks", missing), (0, "clocks", missing)]),
            (None, [(0, "clocks", (None, [(2, 0, [])]))]),
            ([(1, 0)], [(0, "clocks", (None, [(1, 8, [])]))]),
            ([], [(0, "clocks", invalid)]), (None, [(0, "clocks", missing)]),
            ([], [(0, "clocks", ((8, "missing-provider"), []))]),
            ([], [(0, "clocks", ((0, "missing-provider"), [(1, 0, [])]))]),
        ):
            with self.subTest(result=result):
                with self.assertRaises(ValueError):
                    describe((tree, views, result, [], [(0, None)]))

    def test_fixed_clock_consistency(self):
        tree, _, references, _, _ = ResultReader(EMPTY_TREE).read()
        views = [(0, True, ["fixed-clock"], [])]
        rate = (1, 0, "out")
        for rows in (
            [], [(1, None, rate)], [(0, None, rate)] * 2, [(0, None, None)],
            [(0, "invalid-accuracy", rate)], [(0, "mixed-identifiers", None)],
            [(0, None, (-1, 0, None))], [(0, None, (2**64, 0, None))],
            [(0, None, (0, -1, None))], [(0, None, (0, 2**32, None))],
            [(0, None, (0, None, ""))], [(0, None, (0, None, "a\0"))],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                describe((tree, views, references, rows, []))
        with self.assertRaises(ValueError):
            ResultReader('(0, Some "unknown", None)').fixed_clock()

    def test_clock_plan_consistency(self):
        data = expected_report(**shared_clock_fields())
        tree, views, links, clocks, plans = ResultReader(data).read()
        self.assertEqual(plans, [(8, [44, 44])])
        report = describe((tree, views, links, clocks, plans))
        self.assertEqual(report["nodes"][1]["fixed_clock_requests"], [44, 44])
        for invalid in ([], plans * 2):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "clock plan count"):
                describe((tree, views, links, clocks, invalid))
        with self.assertRaisesRegex(ValueError, "clock plan owner 0 does not match /client"):
            describe((tree, views, links, clocks, [(0, [44, 44])]))
        with self.assertRaisesRegex(ValueError, "missing clock references for /client"):
            describe((tree, views, (links[0], []), clocks, plans))
        for selected in (None, [], [44], [21, 21], [44, 8]):
            with self.subTest(selected=selected):
                with self.assertRaisesRegex(ValueError, "fixed clock selection for /client"):
                    describe((tree, views, links, clocks, [(8, selected)]))
        for owner in (0, 8, 44):
            for status in (False, None):
                other = [(node_id, status if node_id == owner else enabled, ids, spans)
                         for node_id, enabled, ids, spans in views]
                with self.subTest(owner=owner, status=status):
                    with self.assertRaisesRegex(ValueError, "fixed clock selection"):
                        describe((tree, other, links, clocks, plans))
                    rejected = describe((tree, other, links, clocks, [(8, None)]))
                    self.assertIsNone(rejected["nodes"][1]["fixed_clock_requests"])

    def test_clock_paths_are_unambiguous(self):
        data = expected_report(**shared_clock_fields())
        tree, views, links, clocks, plans = ResultReader(data).read()
        cpu, ranges, nodes, properties = tree
        for name in ("", "bus/leaf", "client"):
            altered = (cpu, ranges, [*nodes[:-1], (44, 0, name)], properties)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "node"):
                describe((altered, views, links, clocks, plans))

    def test_reference_error_format(self):
        error = ResultReader('(8, "missing-provider")').reference_issue()
        self.assertEqual(error, (8, "missing-provider"))
        with self.assertRaises(ValueError):
            ResultReader('(0, "unexpected")').reference_issue()

    def test_graph_correspondence(self):
        first = (0, 7, False, True)
        second = (7, 7, True, False)
        edges = [(0, 7), (7, 7), (0, 7)]
        valid = display(Some([first, second, first]))
        self.assertEqual(graph_flags(ResultReader(valid), edges), {
            (0, 7): (False, True), (7, 7): (True, False),
        })
        for text in (
            "None", valid + "extra", valid[:-1], display(Some([first, second])),
            display(Some([first, first, second])),
            display(Some([first, (7, 7, True, True), first])),
            display(Some([first, second, (0, 7, False, False)])),
        ):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    graph_flags(ResultReader(text), edges)
        report = describe(ResultReader(EMPTY_TREE).read())
        report["nodes"][0]["properties_hex"]["clocks"] = "00000001"
        with self.assertRaisesRegex(ValueError, "incomplete reference coverage"):
            annotate_dependencies(report)


class CommandTests(unittest.TestCase):
    def setUp(self):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="inspect-")
        self.addCleanup(work.cleanup)
        self.board = Path(work.name) / "board.dtb"

    def run_reader(self, code, *options):
        result = subprocess.run(
            [sys.executable, "-B", TOOL, *options, self.board], text=True, capture_output=True,
            timeout=130 if "--dependencies" in options else 70,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            self.assertEqual(result.stdout, "")
            return result.stderr
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def compile_board(self, source, *options):
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or set DTC to its path")
        subprocess.run(
            [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-o", self.board, source],
            check=True, timeout=10,
        )
        return self.run_reader(0, *options)

    def test_compiled_board(self):
        report = self.compile_board(BOARD)
        self.assertEqual(report["dtb_sha256"], hashlib.sha256(self.board.read_bytes()).hexdigest())
        self.assertEqual(report["boot_cpu_id"], 0)
        self.assertEqual(report["reservations"], [{"start": "0x100000000", "length": "0x2000"}])
        root, aliases, bus, console = report["nodes"]
        self.assertEqual(root["compatible"], ["topal,x86-test", "topal,lab"])
        self.assertEqual(aliases["compatible"], [])
        self.assertEqual(bus["path"], "/bus@1000")
        self.assertEqual(console["path"], "/bus@1000/serial@8")
        self.assertIs(console["available"], False)
        self.assertEqual(console["properties_hex"]["topal,data"], "00ff80")
        self.assertEqual(console["properties_hex"]["topal,flag"], "")
        self.assertEqual(console["registers"], [
            {"local": "0x8", "length": "0x8", "root": "0x1008"},
        ])

    def test_compiled_providers(self):
        report = self.compile_board(BOARD.with_name("providers.dts"))
        self.assertNotIn("dependency_graph", report)
        self.assertIs(report["phandle_index_valid"], True)
        _, client, oscillator, hub = report["nodes"]
        self.assertEqual(oscillator["phandle"], 17)
        self.assertEqual(oscillator["fixed_clock"], {
            "frequency_hz": "24000000", "accuracy_ppb": None, "output_name": None,
        })
        self.assertNotIn("fixed_clock", hub)
        self.assertEqual(hub["phandle"], 42)
        self.assertEqual(client["reference_errors"], {})
        self.assertIsNone(client["fixed_clock_requests"])
        self.assertIs(hub["available"], False)
        fixed = {"phandle": 17, "provider": "/oscillator", "arguments": []}
        self.assertEqual(client["references"], {
            "clocks": [fixed, {"phandle": 42, "provider": "/controller", "arguments": [7]}, fixed],
            "resets": [{"phandle": 42, "provider": "/controller", "arguments": [3, 5]}],
            "power-domains": [{"phandle": 42, "provider": "/controller", "arguments": [0]}],
        })

    def test_fixed_clock_bindings(self):
        # Both references resolve. Only the disabled supplier has a valid rate.
        names = b"clocks\0compatible\0phandle\0#clock-cells\0clock-frequency\0clock-accuracy\0clock-output-names\0status\0"

        def field(name, value):
            return prop(value, names.index(name + b"\0"))

        def clock(name, handle, count):
            return (node(name) + field(b"compatible", b"fixed-clock\0")
                    + field(b"phandle", cells(handle)) + field(b"#clock-cells", cells(count))
                    + field(b"clock-frequency", cells(0xffffffff, 0xffffffff)))

        body = (node() + field(b"clocks", cells(7, 42, 3))
                + clock(b"wide", 7, 0) + field(b"clock-accuracy", cells(0))
                + field(b"clock-output-names", b"clk0\0") + field(b"status", b"disabled\0")
                + CLOSE + clock(b"bad", 42, 1) + CLOSE + CLOSE + END)
        self.board.write_bytes(blob(body, names))
        root, wide, bad = self.run_reader(0, "--dependencies")["nodes"]
        self.assertEqual([(r["provider"], r["arguments"]) for r in root["references"]["clocks"]],
                         [("/wide", []), ("/bad", [3])])
        self.assertIs(wide["available"], False)
        self.assertIsNone(root["fixed_clock_requests"])
        self.assertEqual(wide["fixed_clock"], {
            "frequency_hz": "18446744073709551615", "accuracy_ppb": 0, "output_name": "clk0",
        })
        self.assertEqual(bad["fixed_clock_error"], "invalid-clock-cells")
        self.assertNotIn("fixed_clock", bad)

    def test_compiled_cycle(self):
        report = self.compile_board(BOARD.with_name("cycle.dts"), "--dependencies")
        self.assertEqual(report["dependency_graph"], {
            "scope": "resolved-firmware-references", "resolved_links": 5,
            "all_recognized_references_resolved": True,
        })
        self.assertEqual(report["dtb_sha256"], hashlib.sha256(self.board.read_bytes()).hexdigest())
        self.assertIs(report["nodes"][3]["available"], False)
        self.assertEqual([
            (consumer["path"], link["provider"], link["on_cycle"], link["leads_to_cycle"])
            for consumer in report["nodes"]
            for link in consumer["references"].get("clocks", [])
        ], [
            ("/client", "/first", False, True), ("/client", "/first", False, True),
            ("/first", "/second", True, False), ("/second", "/first", True, False),
            ("/second", "/oscillator", False, False),
        ])

    def test_compiled_acyclic_links(self):
        report = self.compile_board(BOARD.with_name("providers.dts"), "--dependencies")
        self.assertIs(report["dependency_graph"]["all_recognized_references_resolved"], True)
        references = report["nodes"][1]["references"]
        self.assertEqual([
            (name, entry["arguments"], entry["on_cycle"], entry["leads_to_cycle"])
            for name, entries in references.items() for entry in entries
        ], [
            ("clocks", [], False, False), ("clocks", [7], False, False),
            ("clocks", [], False, False), ("resets", [3, 5], False, False),
            ("power-domains", [0], False, False),
        ])

    def test_partial_graph(self):
        names = b"clocks\0resets\0phandle\0#reset-cells\0"
        body = (node() + prop(cells(123)) + prop(cells(42), 7) + node(b"hub")
                + prop(cells(42), 14) + prop(cells(0), 22) + CLOSE + CLOSE + END)
        self.board.write_bytes(blob(body, names))
        report = self.run_reader(0, "--dependencies")
        self.assertEqual(report["dependency_graph"], {
            "scope": "resolved-firmware-references", "resolved_links": 1,
            "all_recognized_references_resolved": False,
        })
        root = report["nodes"][0]
        self.assertIsNone(root["references"]["clocks"])
        self.assertEqual(root["reference_errors"]["clocks"]["reason"], "missing-provider")
        self.assertEqual(root["references"]["resets"], [{
            "phandle": 42, "provider": "/hub", "arguments": [],
            "on_cycle": False, "leads_to_cycle": False,
        }])

    def test_invalid_index_with_no_links(self):
        self.board.write_bytes(blob(node() + prop(cells(0)) + CLOSE + END, b"phandle\0"))
        report = self.run_reader(0, "--dependencies")
        self.assertIs(report["phandle_index_valid"], False)
        self.assertEqual(report["dependency_graph"]["resolved_links"], 0)
        self.assertIs(report["dependency_graph"]["all_recognized_references_resolved"], False)

    def test_unresolved_provider(self):
        body = node() + prop(cells(123)) + CLOSE + END
        self.board.write_bytes(blob(body, b"clocks\0"))
        report = self.run_reader(0)
        root = report["nodes"][0]
        self.assertIs(report["phandle_index_valid"], True)
        self.assertEqual(root["references"], {"clocks": None})
        self.assertEqual(root["reference_errors"], {
            "clocks": {"reason": "missing-provider", "byte_offset": 0}
        })

    def test_input_errors_are_distinct_from_decoder_rejection(self):
        self.assertIn("expected a local DTB", self.run_reader(2))
        self.board.write_bytes(bytes(MAX_FIXTURE + 1))
        self.assertIn("exceeds", self.run_reader(2))
        self.board.write_bytes(b"short")
        self.assertIn("Topal rejected", self.run_reader(1))


if __name__ == "__main__":
    unittest.main()
