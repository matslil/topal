"""TOPAL-COMPILER-ARTIFACT-001. Check the hosted runner with inert text and mocks."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_compiled_policy import CACHE, TOPAL, TOPALC, HostedComparison


class HostedChecks(unittest.TestCase):
    def setUp(self):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = Path(self.enterContext(tempfile.TemporaryDirectory(dir=CACHE)))
        self.module = work / "fixed.t"
        self.module.write_text("use language (version is v0.1)\n", encoding="utf-8")
        self.events = []
        self.runner = HostedComparison()

    def result(self, command, **kwargs):
        output = self.reply(command)
        code = self.exit_code if self.events[-1] == "launch" else 0
        if self.events[-1] == "-O0":
            code = self.build_exit
        return subprocess.CompletedProcess(command, code, output, b"")

    def reply(self, command):
        if command[0] == TOPAL:
            self.events.append("interpret")
            return b"42\n"
        if command[0] != TOPALC:
            self.events.append("launch")
            return self.answer
        self.events.append(command[1])
        if self.missing:
            return b""
        output, application = command[-2:]
        sample = b"ordinary text fixture"
        output.write_bytes(sample)
        metadata = {
            "schema": "topal.native-artifact/1", "target_triple": "x86_64-unknown-linux-gnu",
            "optimization": int(command[1][-1]), "dependencies": [],
            "source_sha256": hashlib.sha256(application.read_bytes()).hexdigest(),
            "native_slices": [{"kind": "executable", "sha256": hashlib.sha256(sample).hexdigest()}],
        }
        Path(f"{output}.topal.json").write_text(json.dumps(metadata | self.changes), encoding="utf-8")
        return b""

    def compare(self, *, missing=False, changes=None, answer=b"42\n", exit_code=0, build_exit=0):
        self.missing, self.changes, self.answer = missing, changes or {}, answer
        self.build_exit = build_exit
        self.exit_code = exit_code
        self.events.clear()
        with patch("test_compiled_policy.subprocess.run", side_effect=self.result):
            self.runner.compare(self.module, "42", "42")

    def test_missing_record(self):
        with self.assertRaises(FileNotFoundError, msg=self.events) as failure:
            self.compare(missing=True)
        self.assertIn("hosted comparison stopped at -O0", failure.exception.__notes__)
        self.assertEqual(self.events, ["interpret", "-O0"])

    def test_wrong_record(self):
        for changes in (
            {"dependencies": [{"identity": "extra", "sha256": "0" * 64}]},
            {"native_slices": []},
            {"native_slices": [{"kind": "executable", "sha256": "0" * 64}]},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(AssertionError):
                    self.compare(changes=changes)
                self.assertEqual(self.events, ["interpret", "-O0"])

    def test_wrong_reply(self):
        with self.assertRaises(AssertionError):
            self.compare(answer=b"41\n")
        self.assertEqual(self.events, ["interpret", "-O0", "launch"])

    def test_application_exit(self):
        # A matching answer cannot make a failed application successful.
        with self.assertRaisesRegex(AssertionError, "1 != 0") as failure:
            self.compare(exit_code=1)
        self.assertIn("hosted comparison stopped at -O0", failure.exception.__notes__)
        self.assertEqual(self.events, ["interpret", "-O0", "launch"])

    def test_both_profiles(self):
        self.compare()
        self.assertEqual(self.events, ["interpret", "-O0", "launch", "-O2", "launch"])

    def test_progress(self):
        with patch("sys.stdout", new_callable=io.StringIO) as report:
            self.compare()
            self.assertEqual(report.getvalue(), "")
            self.runner.show_stages = True
            with self.assertRaises(AssertionError):
                self.compare(missing=True, build_exit=1)
            self.assertEqual(self.events, ["interpret", "-O0"])
            self.assertEqual(report.getvalue(), "[checked interpreter result] ")
        with patch("sys.stdout", new_callable=io.StringIO) as report:
            with self.assertRaises(FileNotFoundError):
                self.compare(missing=True)
            self.assertEqual(self.events, ["interpret", "-O0"])
            prefix = "[checked interpreter result] [checked -O0 build] "
            self.assertEqual(report.getvalue(), prefix)
        with patch("sys.stdout", new_callable=io.StringIO) as report:
            with self.assertRaises(AssertionError):
                self.compare(answer=b"unexpected")
            self.assertEqual(self.events, ["interpret", "-O0", "launch"])
            self.assertEqual(report.getvalue(), prefix + "[checked -O0 artifact] ")
        with patch("sys.stdout", new_callable=io.StringIO) as report:
            self.compare()
            self.assertEqual(report.getvalue(), prefix + "[checked -O0 artifact] "
                             "[checked -O0 result] [checked -O2 build] "
                             "[checked -O2 artifact] [checked -O2 result] ")


if __name__ == "__main__":
    unittest.main()
