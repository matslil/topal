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

from inspect_dtb import CACHE, KERNEL, MAX_FIXTURE, ResultReader, describe
from test_device_tree import CLOSE, END, blob, cells, node, prop


TOOL = Path(__file__).with_name("inspect_dtb.py")
BOARD = KERNEL / "labs/qemu/x86_64/device-tree/board.dts"
EMPTY_TREE = (
    "Some ((0, Empty, Entry ( (0, -1, Empty), Empty ), Empty), "
    "Entry ( (0, Some true, Some Empty, Some Empty), Empty ), (Some Empty, Empty))"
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
        (cpu, ranges, nodes, _), views, _ = ResultReader(EMPTY_TREE).read()
        tree = (cpu, ranges, nodes, [(0, "clocks", bytes(4))])
        invalid = ((0, "invalid-index"), [])
        report = describe((tree, views, (None, [(0, "clocks", invalid)])))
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
                    describe((tree, views, result))

    def test_reference_error_format(self):
        error = ResultReader('(8, "missing-provider")').reference_issue()
        self.assertEqual(error, (8, "missing-provider"))
        with self.assertRaises(ValueError):
            ResultReader('(0, "unexpected")').reference_issue()


class CommandTests(unittest.TestCase):
    def setUp(self):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="inspect-")
        self.addCleanup(work.cleanup)
        self.board = Path(work.name) / "board.dtb"

    def run_reader(self, code):
        result = subprocess.run(
            [sys.executable, "-B", TOOL, self.board], text=True, capture_output=True, timeout=70,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            self.assertEqual(result.stdout, "")
            return result.stderr
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def compile_board(self, source):
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or set DTC to its path")
        subprocess.run(
            [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-o", self.board, source],
            check=True, timeout=10,
        )
        return self.run_reader(0)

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
        self.assertIs(report["phandle_index_valid"], True)
        _, client, oscillator, hub = report["nodes"]
        self.assertEqual(oscillator["phandle"], 17)
        self.assertEqual(hub["phandle"], 42)
        self.assertEqual(client["reference_errors"], {})
        self.assertIs(hub["available"], False)
        fixed = {"phandle": 17, "provider": "/oscillator", "arguments": []}
        self.assertEqual(client["references"], {
            "clocks": [fixed, {"phandle": 42, "provider": "/controller", "arguments": [7]}, fixed],
            "resets": [{"phandle": 42, "provider": "/controller", "arguments": [3, 5]}],
            "power-domains": [{"phandle": 42, "provider": "/controller", "arguments": [0]}],
        })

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
