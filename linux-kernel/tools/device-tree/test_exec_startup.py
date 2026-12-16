"""TK-X64-EXEC-AUXILIARY-001. Fixed records for the bounded x86-64 ABI."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_descriptors import LIBRARIES, MODULES
from test_exec_path import IDENTITY, NAME, REQUEST
from test_exec_vectors import AUXILIARY, LIMITS, POLICY, slots
from test_namespace import BOOT, TREE


# TK-DEC-245 reservations and the retained static file. Keep these
# expectations separate from the provider table and the Topal functions.
ENTRY = 0x7FF800
ARGUMENTS = 0x7FFA20
ENVIRONMENT = 0x7FFB20
PLATFORM = 0x7FFF20
RANDOM = 0x7FFF30
FILENAME = 0x7FFF40
LIMIT = 0x800000
PAIRS = [
    (6, 4096), (9, 0x4A6580), (3, 0x400040), (4, 56), (5, 11),
    (31, FILENAME), (11, 0), (12, 0), (13, 0), (14, 0), (23, 0),
    (17, 100), (15, PLATFORM), (16, 0x178BFBFD), (26, 0),
    (7, 0), (8, 0), (25, RANDOM), (0, 0),
]


SAMPLE = bytes(range(15)) + b"\xff"
STARTUP = REQUEST + f"""
stage is vfs descriptors slots-prepare-exec
resolve is vfs descriptors slots-finish-replacement
after is vfs descriptors slots-result-image
confirm is vfs descriptors slots-confirm-startup
transition is vfs descriptors slots-startup-transition
start is linux exec-layout exec-startup
no-ref : Optional (Int, Int) is None
none-seen is vfs descriptors slots-report no-ref
sample : List Int is {display(SAMPLE)}
received is Some (31, 8, sample)
"""
SETUP = STARTUP + "table is vfs descriptors slots-empty 16\n"
REPLACE = """
proposed is stage ((process, table), offer request)
outcome is resolve ((process, table), (proposed, none-seen, Some (31, 7, 5, 2024544, 8)))
waiting is after outcome
accepted is transition waiting
inputs is (request, accepted)
"""
EMPTY_FIRST = "request is submit (target, (single, null))\n"
NONE = "NoStartupRecord"


def record(args, env, generation=8, random=SAMPLE):
    words = [len(args)]
    fields = []
    for address, entries in [(ARGUMENTS, args), (ENVIRONMENT, env)]:
        contents = b""
        for value in entries:
            words.append(address + len(contents))
            contents += value + b"\0"
        fields.append((address, contents))
        words.append(0)
    fields.extend([(PLATFORM, b"x86_64\0"), (RANDOM, random), (FILENAME, NAME.ljust(16, b"\0"))])
    return "StartupData " + display(((31, generation), words, PAIRS, fields))


class ExecStartup(PublishedComparison):
    def compare_startup(self, bindings, cases, extra=""):
        controls = [("aux-size ()", "304"), ("accepted", display(Some((IDENTITY, 8))))]
        calls, replies = zip(*(controls + cases), strict=True)
        body = SETUP + bindings + REPLACE + extra + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [BOOT, *MODULES, TREE],
                          "(" + ", ".join(replies) + ")", check_file=True)

    def test_record(self):
        self.compare_startup("""
arg is ((empty append 255) append 128, end)
item is (((empty append 75) append 61) append 1, end)
args is Some ((rows append arg) append blank, end)
env is Some (((rows append item) append blank) append item, end)
request is submit (target, (args, env))
""", [
            ("start (inputs, received)", record([b"\xff\x80", b""], [b"K=\1", b"", b"K=\1"])),
        ])

    def test_profile(self):
        offsets = tuple(address - ENTRY for address in
                        (ARGUMENTS, ENVIRONMENT, PLATFORM, RANDOM, FILENAME, LIMIT))
        self.compare_text("""
area is policy exec-auxiliary regions ()
pairs is policy exec-auxiliary auxiliary ()
platform is policy exec-auxiliary platform-name ()
size is policy exec-auxiliary auxiliary-size ()
(
  area base, (area arguments, area environment, area platform, area random, area filename, area limit),
  platform, size, pairs
)
""", POLICY, [AUXILIARY], display((ENTRY, offsets, b"x86_64\0", 304, PAIRS)), check_file=True)

    def test_empty(self):
        self.compare_startup(EMPTY_FIRST, [
            ("start (inputs, received)", record([b""], [])),
            ("start ((request, transition process), received)", NONE),
        ])

    def test_maximum(self):
        self.compare_startup(LIMITS + slots() + """
args is Some (slot7 append (repeat-byte (248, 1), end), end)
env is Some (slot15 append (repeat-byte (1008, 254), end), end)
request is submit (target, (args, env))
""", [
            ("start (inputs, received)",
             record([b""] * 7 + [b"\x01" * 248], [b""] * 15 + [b"\xfe" * 1008])),
        ])

    def test_random_observation(self):
        self.compare_startup(EMPTY_FIRST, [
            ("start (inputs, no-report)", NONE),
            ("start (inputs, Some (31, 7, sample))", NONE),
            ("start (inputs, Some (32, 8, sample))", NONE),
            ("start (inputs, Some (31, 8, short))", NONE),
            ("start (inputs, Some (31, 8, sample append 0))", NONE),
            ("start (inputs, Some (31, 8, short append (-1)))", NONE),
            ("start (inputs, Some (31, 8, short append 256))", NONE),
            ("start (inputs, Some (31, 8, short append 0))", record([b""], [], random=bytes(16))),
        ], """
no-report : Optional (Int, Int, List Int) is None
short is (sample select-index (0 .. 15)) fold empty { result, b } result append 0
""")

    def test_consumed_identity(self):
        cases = []
        for index in range(len(IDENTITY)):
            different = list(IDENTITY)
            different[index] += 10
            wrong = display(Some((tuple(different), 8)))
            cases.append((f"start ((request, {wrong}), received)", NONE))
        self.compare_startup(EMPTY_FIRST, cases + [
            ("start ((request, same), Some (31, 7, sample))", NONE),
            ("start ((failed, accepted), received)", NONE),
            ("start ((unknown, accepted), received)", NONE),
            ("start (inputs, received)", record([b""], [])),
        ], f"""
same is {display(Some((IDENTITY, 7)))}
failed is submit (target, (zero, null))
unknown is submit (target, (single, Some (one, missing)))
""")

    def test_lifetime(self):
        self.compare_startup(EMPTY_FIRST, [
            ("transition late", display(Some((IDENTITY, 8)))),
            ("transition failed", "None"), ("transition running", "None"),
            ("start ((request, transition running), received)", NONE),
            ("start ((request, next-transition), fresh)", NONE),
            ("start ((next-copy, next-transition), received)", NONE),
            ("start ((next-copy, next-transition), fresh)",
             record([b"x"], [b""], generation=9, random=bytes(reversed(SAMPLE)))),
        ], f"""
late is confirm (waiting, (31, 7, true))
failed is confirm (late, (31, 8, false))
running is confirm (late, (31, 8, true))
next-target is (59, visible running, absent, member chosen, binding)
arg is Some (rows append (empty append 120, end), end)
next-copy is submit (next-target, (arg, single))
filtered is vfs descriptors slots-state (vfs descriptors slots-result-plan outcome)
current is (running, filtered)
next-plan is stage (current, offer next-copy)
next-image is after (resolve (current, (next-plan, none-seen, Some (31, 8, 5, 2024544, 9))))
next-transition is transition next-image
next-sample : List Int is {display(bytes(reversed(SAMPLE)))}
fresh is Some (31, 9, next-sample)
""")


if __name__ == "__main__":
    unittest.main()
