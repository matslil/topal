"""TOPAL-COMPILER-ARTIFACT-001. Check the hosted runner with inert text and mocks."""

import hashlib
import json
from pathlib import Path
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
        self.enterContext(patch.object(self.runner, "output", side_effect=self.reply))

    def reply(self, command, source=""):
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

    def compare(self, *, missing=False, changes=None, answer=b"42\n"):
        self.missing, self.changes, self.answer = missing, changes or {}, answer
        self.events.clear()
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

    def test_both_profiles(self):
        self.compare()
        self.assertEqual(self.events, ["interpret", "-O0", "launch", "-O2", "launch"])


if __name__ == "__main__":
    unittest.main()
