"""Measure hosted LLVM text for fixed ext4 reads without running a caller."""

import hashlib
import json
import re
import sys
import unittest

from ext4_queue_inputs import input_digest, segment_source
from published_directory import PREAMBLE, TARGET, TOPALC, VFS_LIBRARY
from test_ext4 import BLOCK, BOARD, CRC, DIRECTORY, EXT4, EXTENTS, VIRTIO
import test_ext4_queue_file as queue


def child_peak():
    # Same completed-child counter as scripts/test_resource_usage.py.
    # It cannot identify a tool or the peak of the entire command tree.
    if sys.platform != "linux":
        return None
    import resource
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss


class Measurement:
    """Use the same source builder, without claiming a passing read test."""

    measured = False
    stage = "source construction"

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        self.assertFalse(self.measured)
        self.assertEqual(modules, [BOARD, CRC, BLOCK, EXT4, DIRECTORY, EXTENTS, VIRTIO])
        self.assertEqual(self.vfs_modules, (queue.ADAPTER, queue.TABLE, queue.FILE,
                                            queue.TREE, queue.FLAGS))
        self.measure(PREAMBLE + libraries + VFS_LIBRARY + body, [*modules, *self.vfs_modules])

    def measure(self, caller, modules, *, optimized=False):
        self.assertEqual(list(self.app.iterdir()), [])
        dependencies = self.stage_modules(modules)
        source = self.work / "records.t"
        data = caller.encode()
        source.write_bytes(data)
        result = self.work / "records.ll"
        level = 2 if optimized else 0
        self.stage = "LLVM text build"
        prior_peak = child_peak()
        self.assertEqual(self.output([TOPALC, f"-O{level}", "--target", TARGET, "--emit", "llvm-ir",
                                      "--library-root", self.app, "-o", result, source]), b"")
        peak = child_peak() if prior_peak == 0 else None
        self.stage = "manifest comparison"
        metadata = json.loads((self.work / "records.ll.topal.json").read_bytes())
        self.assertEqual(metadata["schema"], "topal.native-artifact/1")
        self.assertEqual(metadata["dependencies"], dependencies)
        self.assertEqual(metadata["source_sha256"], hashlib.sha256(data).hexdigest())
        self.assertIs(type(metadata["optimization"]), int)
        self.assertEqual(metadata["optimization"], level)
        # TOPAL-COMP-OPT-CONTROL-001. A profile number alone cannot
        # distinguish a default pipeline from an explicit override.
        passes = ["llvm.default-pipeline/22"] if optimized else []
        self.assertEqual(metadata["provenance"], passes + ["topal.optimization-plan/1"])
        self.assertEqual(metadata["target_triple"], TARGET)
        with result.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        self.assertEqual(metadata["native_slices"], [{"kind": "llvm-ir", "sha256": digest}])
        self.assertGreater(result.stat().st_size, 0)
        inputs = input_digest(metadata["source_sha256"], dependencies)
        if optimized:
            # LLVM can inline or remove the functions identified by
            # the unoptimized emitter. Only report the complete size.
            print("Input SHA-256", inputs)
            print("Verified -O2 LLVM bytes", result.stat().st_size)
        else:
            self.stage = "instruction counts"
            self.count_instructions(result, inputs)
        if peak is not None and peak > 0:
            print("LLVM text build child max RSS (KiB)", peak)
        self.measured = True
        self.stage = "cleanup"

    def count_instructions(self, result, inputs):
        definitions = projections = projection_bytes = joins = inserts = 0
        # Compare functions across temporary workspaces without rewriting the
        # source paths in debug metadata or relaxing the whole-file check.
        functions = hashlib.sha256()
        names = {}
        sizes = []
        private = main = False
        main_bytes = main_calls = main_joins = main_inserts = 0
        integers = integer_bytes = 0
        locations = location_bytes = 0
        constants = set()
        with result.open("rb") as stream:
            for line in stream:
                if line.startswith(b"!") and b" = distinct !DISubprogram(" in line:
                    name = re.match(rb'!(\d+) = distinct !DISubprogram\(name: "([^"]+)"', line)
                    if name:
                        names[name[1]] = name[2]
                if line.startswith(b"!") and b" = !DILocation(" in line:
                    locations += 1
                    location_bytes += len(line)
                if line.startswith(b"@.topal.int."):
                    integers += 1
                    integer_bytes += len(line)
                    constants.add(line.split(b" = ", 1)[1])
                if line.startswith(b"define internal fastcc "):
                    self.assertFalse(private or main)
                    private = True
                    definitions += 1
                    location = re.search(rb" !dbg !(\d+) \{$", line)
                    private_bytes = 0
                if line.startswith(b"define internal void @topal.main()"):
                    self.assertFalse(private or main)
                    self.assertEqual(main_bytes, 0)
                    main = True
                if private or main:
                    functions.update(line)
                if private:
                    private_bytes += len(line)
                if main:
                    main_bytes += len(line)
                    main_calls += b"call fastcc " in line
                    main_joins += b" = phi " in line
                    main_inserts += b" = insertvalue " in line
                if line.startswith(b"}"):
                    if private and location:
                        sizes.append((private_bytes, location[1]))
                    private = main = False
                if b" = phi " in line:
                    joins += 1
                if b" = insertvalue " in line:
                    inserts += 1
                if b" = extractvalue " in line:
                    projections += 1
                    projection_bytes += len(line)
        self.assertFalse(private or main)
        self.assertGreater(definitions, 0)
        self.assertGreater(main_calls, 0)
        print("Input SHA-256", inputs)
        print("Private fastcc and main SHA-256", functions.hexdigest())
        print("LLVM bytes", result.stat().st_size, "internal fastcc definitions", definitions,
              "phi lines", joins, "insertvalue lines", inserts,
              "extractvalue lines", projections, "extractvalue bytes", projection_bytes)
        print("Main bytes", main_bytes, "fastcc calls", main_calls,
              "phi lines", main_joins, "insertvalue lines", main_inserts)
        print("Integer definitions", integers, "distinct", len(constants), "bytes", integer_bytes)
        print("Source locations", locations, "bytes", location_bytes)
        for size, key in sorted(sizes, reverse=True)[:10]:
            print("Private definition bytes", size, "name", repr(names.get(key, b"?")))


def segment_case(*, optimized=False):
    from test_ext4_segment_reads import Ext4InspectedSegments

    class SegmentText(Measurement, Ext4InspectedSegments):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertFalse(self.measured)
            caller, paths = segment_source(self, body, libraries, modules, check_file)
            self.measure(caller, paths, optimized=optimized)

    return SegmentText("test_from_name")


class TreeMeasurement(Measurement):
    def measure_tree(self, body, libraries, modules, check_file):
        from test_ext4 import CHECKSUMS, FILESYSTEMS
        from test_ext4_tree import TREE

        self.assertFalse(self.measured)
        self.assertTrue(check_file)
        self.assertEqual(libraries, CHECKSUMS + FILESYSTEMS)
        self.assertEqual(modules, [CRC, EXT4, DIRECTORY, EXTENTS])
        self.measure(PREAMBLE + libraries + body, [*modules, TREE])


def group_map_case():
    from test_ext4_groups import Ext4Groups

    class GroupMapText(TreeMeasurement, Ext4Groups):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertTrue(self.with_tree)
            self.measure_tree(body, libraries, modules, check_file)

    return GroupMapText("test_open_map")


def mounted_window_case():
    from test_ext4_mounted_read import Ext4MountedWindow

    class WindowText(TreeMeasurement, Ext4MountedWindow):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False):
            self.assertFalse(self.with_slots)
            self.measure_tree(body, libraries, modules, check_file)

    return WindowText("test_short_tail")


def index_access_case():
    from test_q35_mount_renewal import (
        CHECKSUMS, CONFIG, CRC32, DRIVERS, FILESYSTEMS, GPT, PCI, PROFILE, STARTUP,
        STARTUP_ROOT, STORAGE, TICKETS, TRANSPORT, TREE, Q35MountRenewal,
    )

    class IndexAccessText(Measurement, Q35MountRenewal):
        def compare_text(self, body, libraries, modules, answer, *, check_file=False, separate_libraries=False):
            self.assertFalse(self.measured)
            self.assertTrue(check_file and separate_libraries)
            self.assertEqual(libraries, PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + STARTUP + TRANSPORT)
            self.assertEqual(modules, [
                BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT, EXT4, DIRECTORY, EXTENTS,
                TREE, STARTUP_ROOT, VIRTIO, CONFIG, PCI,
            ])
            self.measure(PREAMBLE + libraries + body, modules)

    return IndexAccessText("test_index_access")


def child_case(arguments):
    cases = {
        (): "test_child_read",
        ("--publication",): "test_child_publication",
        ("--retry",): "test_child_retry",
    }
    method = cases.get(arguments)
    if method is None:
        sys.exit("Expected no arguments, --publication, --retry, --group-map, "
                 "--mounted-window, --index-access or --segments [--optimized].")

    class ReadText(Measurement, queue.Ext4QueuePath):
        pass

    return ReadText(method)


if __name__ == "__main__":
    arguments = tuple(sys.argv[1:])
    if arguments in (("--segments",), ("--segments", "--optimized")):
        case = segment_case(optimized="--optimized" in arguments)
    elif arguments == ("--group-map",):
        case = group_map_case()
    elif arguments == ("--mounted-window",):
        case = mounted_window_case()
    elif arguments == ("--index-access",):
        case = index_access_case()
    else:
        case = child_case(arguments)
    run = case.run(unittest.TestResult())
    if not (run.wasSuccessful() and run.testsRun == 1 and case.measured):
        sys.exit(f"Ext4 measurement stopped during {case.stage}")
