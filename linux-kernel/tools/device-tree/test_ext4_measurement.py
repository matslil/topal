"""Verify the hosted text measurement on fixed data with no child processes."""

import contextlib
import hashlib
import io
import json
import unittest
from unittest.mock import patch

import ext4_queue_inputs as inputs
import measure_ext4_queue as measure
from published_directory import PublishedComparison, TARGET, TOPALC


FUNCTIONS = (b"define internal fastcc void @sample() {\n  ret void\n}\n"
             b"define internal void @topal.main() {\n  call fastcc void @sample()\n  ret void\n}\n")


class IndexAccessInputChecks(unittest.TestCase):
    def test_index_access_selection(self):
        from test_q35_mount_renewal import Q35MountRenewal

        case = measure.index_access_case()
        self.assertTrue(case.id().endswith(".test_index_access"))
        with patch.object(case, "measure") as build, patch.object(case, "output") as output:
            case.test_index_access()
        output.assert_not_called()
        with patch.object(PublishedComparison, "compare_text") as comparison:
            Q35MountRenewal().test_index_access()
        comparison.assert_called_once()
        body, libraries, modules, _ = comparison.call_args.args
        self.assertEqual(comparison.call_args.kwargs, {"check_file": True, "separate_libraries": True})
        build.assert_called_once_with(measure.PREAMBLE + libraries + body, modules)

    def test_missing_startup_stops_before_build(self):
        case = measure.index_access_case()
        with patch.object(case, "measure") as build, self.assertRaises(AssertionError):
            case.compare_mount("", [], tree=True, stop=73)
        build.assert_not_called()


class MountedWindowInputChecks(unittest.TestCase):
    def test_short_tail_selection(self):
        from test_ext4_mounted_read import Ext4MountedWindow
        from test_ext4_tree import TREE

        case = measure.mounted_window_case()
        self.assertTrue(case.id().endswith(".test_short_tail"))
        with patch.object(case, "measure") as build, patch.object(case, "output") as output:
            case.test_short_tail()
        output.assert_not_called()
        with patch.object(PublishedComparison, "compare_text") as comparison:
            Ext4MountedWindow().test_short_tail()
        comparison.assert_called_once()
        body, libraries, modules, _ = comparison.call_args.args
        self.assertTrue(comparison.call_args.kwargs["check_file"])
        self.assertEqual(modules, [measure.CRC, measure.EXT4, measure.DIRECTORY, measure.EXTENTS, TREE])
        build.assert_called_once_with(measure.PREAMBLE + libraries + body, modules)

    def test_extra_sources_stop_before_build(self):
        case = measure.mounted_window_case()
        case.with_slots = True
        with patch.object(case, "measure") as build, self.assertRaises(AssertionError):
            case.test_short_tail()
        build.assert_not_called()


class GroupMapInputChecks(unittest.TestCase):
    def test_group_map_selection(self):
        from test_ext4_groups import Ext4Groups, TREE

        case = measure.group_map_case()
        with patch.object(case, "measure") as build, patch.object(case, "output") as output:
            case.test_open_map()
        output.assert_not_called()
        build.assert_called_once()
        with patch.object(PublishedComparison, "compare_text") as comparison:
            Ext4Groups().test_open_map()
        comparison.assert_called_once()
        body, libraries, modules, _ = comparison.call_args.args
        self.assertTrue(comparison.call_args.kwargs["check_file"])
        self.assertEqual(modules, [measure.CRC, measure.EXT4, measure.DIRECTORY, measure.EXTENTS, TREE])
        build.assert_called_once_with(measure.PREAMBLE + libraries + body, modules)

    def test_missing_tree_rejected_before_build(self):
        from test_ext4 import CHECKSUMS, FILESYSTEMS

        case = measure.group_map_case()
        self.assertFalse(case.with_tree)
        modules = [measure.CRC, measure.EXT4, measure.DIRECTORY, measure.EXTENTS]
        with patch.object(case, "measure") as build, self.assertRaises(AssertionError):
            case.compare_text("", CHECKSUMS + FILESYSTEMS, modules, "", check_file=True)
        build.assert_not_called()


class SegmentInputChecks(unittest.TestCase):
    def test_expected_stdout(self):
        # The original seven-window oracle includes the final newline.
        # The input may change independently of this answer.
        size, digest, answer = inputs.segment_inputs()
        self.assertGreater(size, 0)
        self.assertEqual(len(digest), 64)
        self.assertEqual(answer, "e0c5343fef09a4792ac0c51199260df76271183c68be7db1afc246b55a662534")

    def test_incomplete_sources(self):
        from test_ext4_segment_reads import Ext4InspectedSegments

        with patch.object(Ext4InspectedSegments, "sources", []), \
                patch.object(inputs, "source_digest") as digest, \
                patch.object(inputs.SourceOnly, "new_workspace") as workspace, \
                patch.object(inputs.SourceOnly, "output") as output:
            with self.assertRaisesRegex(AssertionError, "unexpected segment modules"):
                inputs.segment_inputs()
            digest.assert_not_called()
            workspace.assert_not_called()
            output.assert_not_called()

    def test_optimized_segment_selection(self):
        case = measure.segment_case(optimized=True)
        with patch.object(case, "measure") as build, patch.object(case, "output") as output:
            case.test_from_name()
        build.assert_called_once()
        output.assert_not_called()
        caller, modules = build.call_args.args
        self.assertEqual(build.call_args.kwargs, {"optimized": True})
        size, expected, _ = inputs.segment_inputs()
        self.assertEqual(len(caller.encode()), size)
        self.assertEqual(inputs.source_digest(caller.encode(), modules), expected)


class MeasurementChecks(measure.Measurement, PublishedComparison):
    def output(self, command, source=""):
        self.fail("unexpected tool invocation")

    def fixture(self, command, *, level=0, text=b"; synthetic module\n" + FUNCTIONS + b"; end\n"):
        source = self.work / "records.t"
        result = self.work / "records.ll"
        self.assertEqual(command, [TOPALC, f"-O{level}", "--target", TARGET, "--emit", "llvm-ir",
                                   "--library-root", self.app, "-o", result, source])
        result.write_bytes(text)
        metadata = {
            "schema": "topal.native-artifact/1", "target_triple": TARGET,
            "optimization": level, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "provenance": ["topal.optimization-plan/1"],
            "dependencies": [],
            "native_slices": [{"kind": "llvm-ir", "sha256": hashlib.sha256(text).hexdigest()}],
        }
        if level == 2:
            metadata["provenance"].insert(0, "llvm.default-pipeline/22")
        (self.work / "records.ll.topal.json").write_text(json.dumps(metadata), encoding="utf-8")
        return b""

    def test_optimized_text(self):
        # A transformed module need not retain the private calls or main.
        text = b"; synthetic transformed output\n"
        report = io.StringIO()
        with patch.object(self, "output", side_effect=lambda command: self.fixture(
                command, level=2, text=text)) as output, contextlib.redirect_stdout(report):
            self.measure("true\n", [], optimized=True)
        output.assert_called_once()
        self.assertTrue(self.measured)
        self.assertIn(f"Verified -O2 LLVM bytes {len(text)}\n", report.getvalue())
        self.assertNotIn("fastcc", report.getvalue())

    def test_optimized_pipeline_required(self):
        def overridden(command):
            self.fixture(command, level=2)
            path = self.work / "records.ll.topal.json"
            metadata = json.loads(path.read_bytes())
            metadata["provenance"] = ["topal.optimization-plan/1"]
            path.write_text(json.dumps(metadata), encoding="utf-8")
            return b""

        report = io.StringIO()
        with patch.object(self, "output", side_effect=overridden) as output, \
                contextlib.redirect_stdout(report), self.assertRaisesRegex(
                    AssertionError, "llvm.default-pipeline"):
            self.measure("true\n", [], optimized=True)
        output.assert_called_once()
        self.assertEqual(self.stage, "manifest comparison")
        self.assertFalse(self.measured)
        self.assertEqual(report.getvalue(), "")

    def test_completed_child(self):
        report = io.StringIO()
        with patch.object(measure, "child_peak", side_effect=[0, 1234]), \
                patch.object(self, "output", side_effect=self.fixture) as output, \
                contextlib.redirect_stdout(report):
            self.measure("true\n", [])
        output.assert_called_once()
        self.assertTrue(self.measured)
        self.assertIn(hashlib.sha256(FUNCTIONS).hexdigest(), report.getvalue())
        self.assertIn("LLVM text build child max RSS (KiB) 1234\n", report.getvalue())

    def test_definition_bytes(self):
        private, main = FUNCTIONS.split(b"define internal void")
        first = private.replace(b"() {", b"() !dbg !123 {")
        text = first + b"define internal void" + main + b'!123 = distinct !DISubprogram(name: "sample")\n'
        report = io.StringIO()
        with patch.object(self, "output", side_effect=lambda command: self.fixture(command, text=text)), \
                contextlib.redirect_stdout(report):
            self.measure("true\n", [])
        self.assertIn(f"Private definition bytes {len(first)} name b'sample'\n", report.getvalue())

    def test_prior_usage_is_not_a_measurement(self):
        report = io.StringIO()
        with patch.object(measure, "child_peak", return_value=4567) as peak, \
                patch.object(self, "output", side_effect=self.fixture) as output, \
                contextlib.redirect_stdout(report):
            self.measure("true\n", [])
        output.assert_called_once()
        peak.assert_called_once()
        self.assertTrue(self.measured)
        self.assertNotIn("RSS", report.getvalue())

    def test_mismatch_withholds_all_counts(self):
        def mismatch(command):
            self.fixture(command)
            (self.work / "records.ll").write_bytes(FUNCTIONS)
            return b""

        report = io.StringIO()
        with patch.object(measure, "child_peak", side_effect=[0, 1234]), \
                patch.object(self, "output", side_effect=mismatch) as output, \
                contextlib.redirect_stdout(report), self.assertRaises(AssertionError):
            self.measure("true\n", [])
        output.assert_called_once()
        self.assertEqual(self.stage, "manifest comparison")
        self.assertFalse(self.measured)
        self.assertEqual(report.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
