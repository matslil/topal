"""LK-X64-AUXV-002. Synthetic x86-64 startup fields and complete saved records."""

import unittest

from auxiliary_records import CALLER, GROUP, encoded
from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, TABLE
from test_elf_placement import INTERVALS, LOADS, PAIR


NATIVE = TABLE.with_name("elf64-auxiliary.t")
AUXILIARY = TABLE.parents[1] / "policy/exec-auxiliary.t"
LIBRARIES = LINUX_LIBRARY + POLICY
MODULES = [NATIVE, AUXILIARY]
# TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001 selects both paths in the caller.
FIELDS = """
fields is linux elf64-auxiliary auxiliary-file-fields
codec is policy exec-auxiliary encode-auxv
missing : Optional (Int, Int, Int, Int, Int, Int) is None
"""
START = (4096, 20481, 12352, 3, 28674, 20480)
MOVED = (4096, 20481, 12352, 3, 4098, -4096)
WORD = 2**64


BASE = FIELDS + f"""
vector is linux elf64-auxiliary native-auxiliary
encode is linux elf64-auxiliary native-auxv-bytes
program is Some {display(START)}
down is Some {display(MOVED)}
unreported : Optional Int is None
no-machine : Optional (Int, Int, Int, Optional Int, Boolean) is None
no-task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int) is None
no-payloads : Optional (Int, Int, Int) is None
cpu is Some (2147483649, 2, 4096, unreported, false)
ids is Some (101, 102, 103, 104, false, false, unreported)
locations is Some (24576, 24600, 24624)
report is (machine is cpu, task is ids, payloads is locations)
"""
CORE = [
    (51, 4096), (16, 0x80000001), (6, 4096), (17, 100),
    (3, 12352), (4, 56), (5, 3), (7, 20480), (8, 0), (9, 20481),
    (11, 101), (12, 102), (13, 103), (14, 104), (23, 0),
    (25, 24576), (26, 2), (31, 24600), (15, 24624),
]
END = [(0, 0)]
OPTIONAL = """
featureful is Some (2147483649, 2, 4096, Some 32768, true)
delegated is Some (101, 102, 103, 104, true, true, Some 0)
complete is report with (machine is featureful, task is delegated)
"""
FULL = [(33, 32768)] + CORE[:8] + [(8, 1)] + CORE[9:14] + [(23, 1)] + CORE[15:] + [
    (2, 0), (27, 33), (28, 64), (0, 0),
]


IMAGE = BASE + INTERVALS + """
layout is policy elf-loads place-program
associate is policy elf-loads image-startup
retain is linux elf64-auxiliary saved-image-auxv
unused : List (Int, Int) is Empty
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
no-offer : Optional (Int, Int, Int) is None
""" + PAIR + """
moved is (first, Some (5, 42, 28672), 4096, 4096, 65536, unused)
paired is layout ((both, main, peer), moved)
alone is layout ((one, main, no-input), direct)
no-keys : List (Int, Int, Int) is Empty
main-key is no-keys append (8, 41, 32768)
keys is main-key append (5, 42, 4096)
active is Some (31, 8, 42, 42, 8, 32768)
accepted is Some (31, 8)
receipt is (running is active, accepted is accepted, files is keys)
bound is associate (paired, receipt)
"""
BINDINGS = [NATIVE, LOADS, AUXILIARY]
BOOT = LOADS.parents[1] / "linux/boot-namespace.t"
PROC = IMAGE + OPTIONAL + CALLER + f"""
saved is retain (bound, ((31, 8), complete))
access is Some ({display(GROUP)}, (31, 8, 72, true))
granted is authorize (selected, (active, access, saved))
"""


class ElfAuxiliary(PublishedComparison):
    def compare_fields(self, cases):
        calls = ["fields missing"]
        expected = [None]
        for startup, result in cases:
            calls.append("fields (Some " + display(startup) + ")")
            expected.append(None if result is None else Some(result))
        self.compare_text(FIELDS + "(" + ", ".join(calls) + ")\n", LIBRARIES,
                          MODULES, display(tuple(expected)), check_file=True)

    def test_file_fields(self):
        self.compare_fields([
            (START, (4096, 12352, 56, 3, 20480, 20481)),
            (MOVED, (4096, 12352, 56, 3, WORD - 4096, 20481)),
            ((4096, 0, 0, 1, 0, 0), (4096, 0, 56, 1, 0, 0)),
            ((4096, 0, WORD - 56, 1, 0, 0), (4096, WORD - 56, 56, 1, 0, 0)),
            ((4096, 0, 32, 1170, 0, 0), (4096, 32, 56, 1170, 0, 0)),
        ])

    def test_extent(self):
        self.compare_fields([
            ((16384, 0, 0, 1, 0, 0), None),
            ((4096, WORD, 0, 1, 0, 0), None),
            ((4096, 0, -1, 1, 0, 0), None),
            ((4096, 0, WORD - 55, 1, 0, 0), None),
            ((4096, 0, 0, 0, 0, 0), None),
            ((4096, 0, 0, 1171, 0, 0), None),
        ])

    def test_displacement(self):
        self.compare_fields([
            ((4096, 0, 0, 1, 1, 1), None),
            ((4096, 0, 0, 1, 4095, 4096), None),
            ((4096, 0, 0, 1, WORD - 4096, -4096), None),
            ((4096, 0, 0, 1, WORD, 0), None),
            ((4096, 0, 0, 1, -1, -4096), None),
            ((4096, 0, 0, 1, 0, -WORD), None),
        ])

    def compare_pairs(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        body = BASE + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, MODULES, display(expected), check_file=True)

    def test_native(self):
        self.compare_pairs([
            ("vector (program, report)", Some(CORE + END)),
            ("vector (program, complete)", Some(FULL)),
            ("vector (missing, complete)", None),
        ], OPTIONAL)

    def test_conditions(self):
        self.compare_pairs([
            ("vector (program, report with (machine is mapped))", Some([(33, 32768)] + CORE + END)),
            ("vector (program, report with (machine is restart))", Some(CORE + [(27, 33), (28, 64)] + END)),
            ("vector (program, report with (task is zero))", Some(CORE + [(2, 0)] + END)),
            ("vector (down, report)", Some(CORE[:7] + [(7, WORD - 4096)] + CORE[8:] + END)),
        ], """
mapped is Some (2147483649, 2, 4096, Some 32768, false)
restart is Some (2147483649, 2, 4096, unreported, true)
zero is Some (101, 102, 103, 104, false, false, Some 0)
""")

    def test_independent_flags(self):
        # Distinguish the execution-policy decision from the argument flag.
        preserve = CORE[:8] + [(8, 1)] + CORE[9:] + END
        secure = CORE[:14] + [(23, 1)] + CORE[15:] + END
        self.compare_pairs([
            ("vector (program, report with (task is keep))", Some(preserve)),
            ("vector (program, report with (task is protected))", Some(secure)),
            ("vector (program, report with (task is high))", Some(CORE + [(2, 2147483647)] + END)),
        ], """
keep is Some (101, 102, 103, 104, false, true, unreported)
protected is Some (101, 102, 103, 104, true, false, unreported)
high is Some (101, 102, 103, 104, false, false, Some 2147483647)
""")

    def test_words(self):
        # The maximum native record has 24 pairs. Only this record
        # and a missing result cross the output boundary in this case.
        self.assertEqual(len(encoded(FULL)), 384)
        self.compare_pairs([
            ("encode (program, complete)", Some(encoded(FULL))),
            ("encode (missing, complete)", None),
        ], OPTIONAL)

    def test_negative_base(self):
        pairs = CORE[:7] + [(7, WORD - 4096)] + CORE[8:] + END
        self.assertEqual(len(encoded(pairs)), 320)
        self.compare_pairs([
            ("encode (down, report)", Some(encoded(pairs))),
            ("encode (program, report with (payloads is no-payloads))", None),
        ])

    def test_unreported(self):
        self.compare_pairs([
            ("vector (program, report with (machine is no-machine))", None),
            ("vector (program, report with (task is no-task))", None),
            ("vector (program, report with (payloads is no-payloads))", None),
            ("vector (Some (4096, 0, 0, 0, 0, 0), report)", None),
            ("vector (program, report)", Some(CORE + END)),
        ])

    def test_machine(self):
        self.compare_pairs([
            (f"vector (program, report with (machine is Some ({fields})))", None)
            for fields in [
                "-1, 2, 4096, unreported, false", "1, 4294967296, 4096, unreported, false",
                "1, 2, 0, unreported, false", f"1, 2, {WORD}, unreported, false",
                "1, 2, 4096, Some 1, false", f"1, 2, 4096, Some {WORD}, false",
            ]
        ])

    def test_task(self):
        self.compare_pairs([
            (f"vector (program, report with (task is Some ({fields})))", None)
            for fields in [
                "-1, 2, 3, 4, false, false, unreported", "1, 4294967296, 3, 4, true, true, unreported",
                "1, 2, -1, 4, false, false, unreported", "1, 2, 3, 4294967296, false, false, unreported",
                "1, 2, 3, 4, false, false, Some (-1)", "1, 2, 3, 4, false, false, Some 2147483648",
            ]
        ])

    def test_locations(self):
        end = (WORD - 16, WORD - 1, WORD - 7)
        pairs = CORE[:15] + [(25, end[0]), (26, 2), (31, end[1]), (15, end[2])] + END
        cases = []
        for bad in [(WORD - 15, 1, 2), (1, WORD, 2), (1, 2, WORD - 6), (0, -1, 1)]:
            cases.append((f"vector (program, report with (payloads is Some {display(bad)}))", None))
        # Isolate representability. These independent field extremes
        # do not establish non-overlap or an actual target address space.
        cases.append((f"vector (program, report with (payloads is Some {display(end)}))", Some(pairs)))
        self.compare_pairs(cases)

    def compare_images(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        body = IMAGE + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, BINDINGS, display(expected), check_file=True)

    def test_identity(self):
        self.compare_images([
            ("bound", Some((31, 8, *START))),
            ("associate (alone, receipt with (files is main-key))",
             Some((31, 8, 4096, 20481, 12352, 3, 20481, 0))),
            ("associate (alone, receipt)", None),
            ("associate (paired, receipt with (files is main-key))", None),
        ])

    def test_versions(self):
        changes = [
            [(8, 41, 32768), (5, 43, 4096)],
            [(8, 40, 32768), (5, 42, 4096)],
            [(8, 41, 32767), (5, 42, 4096)],
            [(8, 41, 32768), (5, 42, 4095)],
            [(8, 41, 32768), (6, 42, 4096)],
            [(5, 42, 4096), (8, 41, 32768)],
            [(8, 41, 32768), (5, 42, 4096), (9, 43, 4096)],
        ]
        cases = []
        for files in changes:
            value = "no-keys" + "".join(" append " + display(item) for item in files)
            cases.append((f"associate (paired, receipt with (files is {value}))", None))
        self.compare_images(cases + [("bound", Some((31, 8, *START)))])

    def test_successor(self):
        self.compare_images([
            ("associate (paired, receipt with (running is missing))", None),
            ("associate (paired, receipt with (accepted is absent))", None),
            ("associate (paired, receipt with (accepted is Some (31, 7)))", None),
            ("associate (paired, receipt with (accepted is Some (30, 8)))", None),
            ("associate (paired, receipt with (running is Some (31, 8, 42, 42, 5, 32768)))", None),
            ("associate (paired, receipt with (running is Some (31, 8, 42, 42, 8, 32769)))", None),
            ("associate (paired, receipt with (running is Some (31, 8, 42, 0, 8, 32768)))", None),
            ("associate (bad, receipt)", None),
        ], """
absent : Optional (Int, Int) is None
bad is layout ((both, main, no-input), moved)
""")

    def test_saved(self):
        self.compare_images([
            ("retain (bound, ((31, 8), complete))", Some((31, 8, encoded(FULL)))),
            ("retain (bound, ((31, 7), complete))", None),
            ("retain (bound, ((32, 8), complete))", None),
            ("retain (bound, ((31, 8), complete with (task is no-task)))", None),
            ("retain (unbound, ((31, 8), complete))", None),
        ], OPTIONAL + """
unbound is associate (paired, receipt with (files is main-key))
""")

    def test_proc_access(self):
        self.compare_text(PROC + f"""
changed is Some (31, 9, 42, 42, 8, 32768)
fresh is Some ({display(GROUP)}, (31, 9, 72, true))
denied is Some ({display(GROUP)}, (31, 8, 72, false))
other is Some ((7, 9, 42, 42, 6, false), (31, 8, 72, true))
lost is retain (bound, ((31, 7), complete))
(
  identify selected, backing granted,
  backing (authorize (selected, (changed, fresh, saved))),
  backing (authorize (selected, (active, denied, saved))),
  backing (authorize (selected, (active, other, saved))),
  backing (authorize (selected, (active, access, lost)))
)
""", LIBRARIES, [BOOT, *BINDINGS],
                          display((Some(GROUP), Some((5, 72, encoded(FULL))), None, None, None, None)),
                          check_file=True)

    def test_snapshot(self):
        # The candidate is larger than the fixed 304-byte profile.
        # Compare actual pieces with an independent little-endian record.
        expected = encoded(FULL)
        self.compare_text(PROC + """
snapshot is vfs immutable-file file-open-snapshot
acquired is vfs immutable-file file-acquired
state is vfs immutable-file file-state
prepare is vfs immutable-file file-prepare-snapshot
pieces is vfs immutable-file file-snapshot-transfer
opened is snapshot ((65535, 256), backing granted)
ref is acquired opened
request is (reference is ref, offset is unreported, count is 400)
initial is prepare (state opened, (request, Some 384))
changed is request with (reference is Some (5, 2))
unavailable is prepare (state opened, (changed, Some 384))
(ref, pieces initial, pieces unavailable)
""", LIBRARIES + VFS_LIBRARY, [BOOT, *BINDINGS, FILE],
                          display((Some((5, 1)), [(0, expected[:256]), (256, expected[256:])], [])),
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
