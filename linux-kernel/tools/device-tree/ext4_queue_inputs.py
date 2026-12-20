"""Identify the two measured child callers from source, without a build."""

import hashlib
import json
import sys

from published_directory import PREAMBLE, VFS_LIBRARY, module_identity
from test_ext4 import BLOCK, BOARD, CRC, DIRECTORY, EXT4, EXTENTS, VIRTIO
import test_ext4_queue_file as queue


def input_digest(source_sha256, dependencies):
    encoded = json.dumps([source_sha256, dependencies], sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def child_inputs():
    class Inputs(queue.Ext4QueuePath):
        digest = None

        def new_workspace(self):
            self.fail("source comparison needs no workspace")

        def output(self, command, source=""):
            self.fail("source comparison needs no tool output")

        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertIsNone(self.digest)
            self.assertTrue(check_file)
            self.assertEqual(self.vfs_libraries, VFS_LIBRARY)
            self.assertEqual(modules, [BOARD, CRC, BLOCK, EXT4, DIRECTORY, EXTENTS, VIRTIO])
            self.assertEqual(self.vfs_modules, (queue.ADAPTER, queue.TABLE, queue.FILE,
                                                queue.TREE, queue.FLAGS))
            source = (PREAMBLE + libraries + VFS_LIBRARY + body).encode()
            dependencies = [
                {"identity": module_identity(path),
                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                for path in [*modules, *self.vfs_modules]
            ]
            self.digest = input_digest(hashlib.sha256(source).hexdigest(), dependencies)

    # Call only the source builders. Do not enter the test runner or
    # its workspace setup. Both callers must reach the comparison above.
    publication = Inputs()
    publication.test_child_publication()
    retry = Inputs()
    retry.test_child_retry()
    if publication.digest is None or retry.digest is None:
        raise ValueError("incomplete child inputs")
    return publication.digest, retry.digest


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Expected no arguments.")
    publication, retry = child_inputs()
    print("Publication input SHA-256", publication)
    print("Retry input SHA-256", retry)
