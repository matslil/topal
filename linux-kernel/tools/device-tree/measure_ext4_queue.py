"""Measure hosted compiler output for a fixed child read or its retry."""

import hashlib
import json
import sys
import unittest

from published_directory import PREAMBLE, TARGET, TOPALC, VFS_LIBRARY
from test_ext4 import BLOCK, BOARD, CRC, DIRECTORY, EXT4, EXTENTS, VIRTIO
import test_ext4_queue_file as queue


class Measurement:
    """Use the same source builder, without claiming a passing read test."""

    measured = False
    stage = "source construction"

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        self.assertFalse(self.measured)
        self.assertEqual(modules, [BOARD, CRC, BLOCK, EXT4, DIRECTORY, EXTENTS, VIRTIO])
        self.assertEqual(self.vfs_modules, (queue.ADAPTER, queue.TABLE, queue.FILE,
                                            queue.TREE, queue.FLAGS))
        self.assertEqual(list(self.app.iterdir()), [])
        dependencies = self.stage_modules([*modules, *self.vfs_modules])
        source = self.work / "records.t"
        data = (PREAMBLE + libraries + VFS_LIBRARY + body).encode()
        source.write_bytes(data)
        result = self.work / "records.ll"
        self.stage = "LLVM emission"
        self.assertEqual(self.output([TOPALC, "-O0", "--target", TARGET, "--emit", "llvm-ir",
                                      "--library-root", self.app, "-o", result, source]), b"")
        self.stage = "manifest comparison"
        metadata = json.loads((self.work / "records.ll.topal.json").read_bytes())
        self.assertEqual(metadata["schema"], "topal.native-artifact/1")
        self.assertEqual(metadata["dependencies"], dependencies)
        self.assertEqual(metadata["source_sha256"], hashlib.sha256(data).hexdigest())
        self.assertIs(type(metadata["optimization"]), int)
        self.assertEqual(metadata["optimization"], 0)
        self.assertEqual(metadata["target_triple"], TARGET)
        with result.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        self.assertEqual(metadata["native_slices"], [{"kind": "llvm-ir", "sha256": digest}])
        self.stage = "instruction counts"
        definitions = projections = projection_bytes = joins = inserts = 0
        with result.open("rb") as stream:
            for line in stream:
                if line.startswith(b"define internal fastcc "):
                    definitions += 1
                if b" = phi " in line:
                    joins += 1
                if b" = insertvalue " in line:
                    inserts += 1
                if b" = extractvalue " in line:
                    projections += 1
                    projection_bytes += len(line)
        inputs = json.dumps([metadata["source_sha256"], dependencies], sort_keys=True).encode()
        print("Input SHA-256", hashlib.sha256(inputs).hexdigest())
        print("LLVM bytes", result.stat().st_size, "internal fastcc definitions", definitions,
              "phi lines", joins, "insertvalue lines", inserts,
              "extractvalue lines", projections, "extractvalue bytes", projection_bytes)
        self.measured = True
        self.stage = "cleanup"


if __name__ == "__main__":
    cases = {
        (): "test_child_read",
        ("--publication",): "test_child_publication",
        ("--retry",): "test_child_retry",
    }
    method = cases.get(tuple(sys.argv[1:]))
    if method is None:
        sys.exit("Expected no arguments, --publication or --retry.")

    class ReadText(Measurement, queue.Ext4QueuePath):
        pass

    case = ReadText(method)
    run = case.run(unittest.TestResult())
    if not (run.wasSuccessful() and run.testsRun == 1 and case.measured):
        sys.exit(f"Child read measurement stopped during {case.stage}")
