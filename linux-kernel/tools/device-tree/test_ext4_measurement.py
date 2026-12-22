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


class MeasurementChecks(measure.Measurement, PublishedComparison):
    def output(self, command, source=""):
        self.fail("unexpected tool invocation")

    def fixture(self, command):
        source = self.work / "records.t"
        result = self.work / "records.ll"
        self.assertEqual(command, [TOPALC, "-O0", "--target", TARGET, "--emit", "llvm-ir",
                                   "--library-root", self.app, "-o", result, source])
        text = b"; synthetic module\n" + FUNCTIONS + b"; end\n"
        result.write_bytes(text)
        metadata = {
            "schema": "topal.native-artifact/1", "target_triple": TARGET,
            "optimization": 0, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "dependencies": [],
            "native_slices": [{"kind": "llvm-ir", "sha256": hashlib.sha256(text).hexdigest()}],
        }
        (self.work / "records.ll.topal.json").write_text(json.dumps(metadata), encoding="utf-8")
        return b""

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
