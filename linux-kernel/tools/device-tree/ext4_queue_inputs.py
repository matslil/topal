"""Identify fixed hosted ext4 inputs and expected answers without a build."""

import hashlib
import json
import sys

from published_directory import PREAMBLE, VFS_LIBRARY, module_identity
from test_ext4 import BLOCK, BOARD, CRC, DIRECTORY, EXT4, EXTENTS, VIRTIO
import test_ext4_queue_file as queue


def input_digest(source_sha256, dependencies):
    encoded = json.dumps([source_sha256, dependencies], sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def source_digest(source, modules):
    dependencies = [
        {"identity": module_identity(path),
         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in modules
    ]
    return input_digest(hashlib.sha256(source).hexdigest(), dependencies)


class SourceOnly:
    digest = None

    def new_workspace(self):
        self.fail("source comparison needs no workspace")

    def output(self, command, source=""):
        self.fail("source comparison needs no tool output")


def child_inputs():
    class Inputs(SourceOnly, queue.Ext4QueuePath):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertIsNone(self.digest)
            self.assertTrue(check_file)
            self.assertEqual(self.vfs_libraries, VFS_LIBRARY)
            self.assertEqual(modules, [BOARD, CRC, BLOCK, EXT4, DIRECTORY, EXTENTS, VIRTIO])
            self.assertEqual(self.vfs_modules, (queue.ADAPTER, queue.TABLE, queue.FILE,
                                                queue.TREE, queue.FLAGS))
            source = (PREAMBLE + libraries + VFS_LIBRARY + body).encode()
            self.digest = source_digest(source, [*modules, *self.vfs_modules])

    # Call only the source builders. Do not enter the test runner or
    # its workspace setup. Both callers must reach the comparison above.
    publication = Inputs()
    publication.test_child_publication()
    retry = Inputs()
    retry.test_child_retry()
    if publication.digest is None or retry.digest is None:
        raise ValueError("incomplete child inputs")
    return publication.digest, retry.digest


def segment_source(case, body, libraries, modules, check_file):
    # Both the source comparison and text measurement require the exact
    # file caller and ordered module set before reading dependencies.
    from published_directory import LINUX_LIBRARY
    from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE
    from test_elf_loads import LOADS
    from test_exec_lookup import LIBRARIES, LOOKUP, TREE
    from test_ext4 import CHECKSUMS, FILESYSTEMS

    case.assertTrue(check_file)
    case.assertEqual(modules, [CRC, EXT4, DIRECTORY, EXTENTS])
    case.assertEqual(case.sources, [TABLE, SELECTION, LOADS, LOOKUP, FILE, TREE],
                     "unexpected segment modules")
    case.assertEqual(libraries, CHECKSUMS + FILESYSTEMS)
    case.assertEqual(case.libraries, LINUX_LIBRARY + POLICY + LIBRARIES)
    return PREAMBLE + libraries + case.libraries + body, [*modules, *case.sources]


def segment_inputs():
    from test_ext4_segment_reads import Ext4InspectedSegments

    class Inputs(SourceOnly, Ext4InspectedSegments):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertIsNone(self.digest)
            caller, paths = segment_source(self, body, libraries, modules, check_file)
            source = caller.encode()
            expected = (answer + "\n").encode()
            self.digest = len(source), source_digest(source, paths), hashlib.sha256(expected).hexdigest()

    case = Inputs()
    case.test_from_name()
    if case.digest is None:
        raise ValueError("incomplete segment inputs")
    return case.digest


if __name__ == "__main__":
    if sys.argv[1:] == ["--segments"]:
        size, inputs, answer = segment_inputs()
        print("Caller bytes", size)
        print("Input SHA-256", inputs)
        print("Expected stdout SHA-256", answer)
    elif len(sys.argv) == 1:
        publication, retry = child_inputs()
        print("Publication input SHA-256", publication)
        print("Retry input SHA-256", retry)
    else:
        sys.exit("Expected no arguments or --segments.")
