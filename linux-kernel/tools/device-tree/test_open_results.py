"""TK-VFS-OPEN-RESULT-001, TK-X64-OPEN-RESULT-001. Fixed inputs only."""

import unittest

from published_directory import FIRMWARE_LIBRARY, PublishedComparison
from test_descriptor_arguments import ADAPTER
from test_descriptors import DIRECTORIES, TABLE, answers
from test_device_tree import display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_firmware_namespace import FIRMWARE, IDENTITIES, MOUNT
from test_immutable_file import FILE, data
from test_namespace import BOOT, TREE
from test_open_flags import CLOEXEC, DECODE, DIRECTORY, FLAGS, NONBLOCK
from test_open_path import DECIDE, FILE_OWNER, FILES, LIBRARIES, OPEN, POLICY, REQUEST


COMPLETE = DECIDE + """
prepare is vfs namespace namespace-request
select-slot is vfs namespace namespace-slot-request
check is vfs namespace namespace-open-request
encoding is vfs descriptor-arguments descriptor-results
errors is vfs open-flags boot-open-errors
codes is encoding ()
path-errors is errors (codes bad-descriptor)
outcome is vfs namespace namespace-open-outcome
finish is vfs descriptors slots-open-return
state is vfs descriptors slots-return-state
number is vfs descriptors slots-return-value
nothing is report no-ref
start is empty-table 16
live is table (allocate (start, (true, 34816)))
"""
RESULTS = OPEN + DECODE + COMPLETE
MODULES = [BOOT, POLICY, ADAPTER, TABLE, TREE, FLAGS]


class OpenResults(PublishedComparison):
    def compare(self, body, *expected):
        self.compare_text(RESULTS + body, LIBRARIES, MODULES, answers(*expected))

    def failures(self, cases, setup="", current="live", tree="initial"):
        # The table must keep its inherited row and its next unused pair.
        lines, observed, expected = [], [], []
        for i, (word, path, origin, errno) in enumerate(cases):
            key = self.bind_bytes(i, path, lines)
            directory = "absent" if origin is None else f"Some {origin}"
            lines += [
                f"mode{i} is decode {word}",
                f"request{i} is prepare (({key}, 4096), intent mode{i})",
                f"slot{i} is plan (({current}, status mode{i}), select-slot request{i})",
                f"target{i} is check (({tree}, {directory}), (request{i}, opening slot{i}))",
                f"access{i} is access (target{i}, offered? (inputs target{i}))",
                f"result{i} is finish (({current}, slot{i}, nothing), (outcome (access{i}, path-errors), codes))",
                f"kept{i} is state result{i}",
            ]
            observed += [f"number result{i}", f"entry (kept{i}, 0)", f"status-of (kept{i}, 0)",
                         f"answer (allocate (kept{i}, (false, 0)))"]
            expected += ["None" if errno is None else f"Some {-errno}",
                         "Some (0, 1, 1, true)", "Some 34816",
                         "NoFreeSlot" if current == "full" else "Assigned (1, 2, 1)"]
        self.compare(setup + "\n".join(lines) + "\n" + answers(*observed) + "\n", *expected)

    def test_access(self):
        self.failures([
            (1, b"/bin/busybox\0", None, 30),
            (2, b"/bin\0", None, 21),
            (1 | DIRECTORY, b"/bin/busybox\0", None, 20),
            (DIRECTORY, b"busybox\0", 4, 20),
        ])

    def test_lookup(self):
        self.failures([
            (1, b"missing\0", 3, 2),
            (2, b"bin\0", None, 9),
            (0, b".\0", 5, 20),
            (1, b"/bin/busybox/\0", None, 20),
            (0, b"/missing/../bin\0", 5, 2),
        ])

    def test_component(self):
        # A terminated final component can fit the path but not NAME_MAX.
        self.failures([
            (1, b"x" * 255 + b"\0", 3, 2),
            (1, b"x" * 256 + b"\0", 3, 36),
        ])

    def test_full(self):
        setup = ["t1 is live"]
        for i in range(1, 16):
            setup.append(f"t{i+1} is table (allocate (t{i}, (false, 0)))")
        setup.append("full is t16")
        self.failures([
            (1, b"\0", None, 2),
            (2, b"partial", None, 14),
            (0, b"/missing\0", None, 24),
            (1, b"bin\0", None, 24),
        ], "\n".join(setup) + "\n", "full")

    def test_unavailable(self):
        self.failures([
            (3, b"\0", None, None),
            (0x40, b"partial", 3, None),
            (1, b"/tmp\0", None, None),
            (0, b"/tmp/child\0", None, None),
        ], tree="mounted")

    def test_receipt(self):
        # The exact provisional pair on a failed lookup is still unexpected.
        self.compare(f"""
name : List Int is {display(b"missing")}
flags is decode 0
request is prepare ((name append 0, 4096), intent flags)
slot is plan ((live, status flags), select-slot request)
target is check ((initial, Some 3), (request, opening slot))
failed is outcome (access (target, offered? (inputs target)), path-errors)
acquisition is report (Some (2, 1))
release-note is note (nothing, (0, ref (live, 0), Some true))
stale is table (mark (live, (0, false)))
a is finish ((live, slot, nothing), (failed, codes))
b is finish ((live, slot, acquisition), (failed, codes))
c is finish ((live, slot, release-note), (failed, codes))
d is finish ((stale, slot, nothing), (failed, codes))
e is finish ((live, slot, acquisition), (failed with (selected is Some 2), codes))
f is finish ((live, slot, nothing), (failed with (lookup-error is Some 1), codes))
(
  number a, number b, number c, number d, number e, number f,
  flag-of (state d, 0), ref (state e, 1), answer (allocate (state b, (true, 0)))
)
""", "Some -2", "None", "None", "None", "None", "None",
            "Some false", "None", "Assigned (1, 2, 1)")

    def test_stages(self):
        # Both failures encode ENOENT, but only one went through lookup.
        self.compare(f"""
empty : List Int is Entry (0, Empty)
name : List Int is {display(b"missing")}
bad : List Int is Entry (256, Empty)
flags is decode 0
short is prepare ((empty, 4096), intent flags)
invalid is prepare ((bad, 4096), intent flags)
whole is prepare ((name append 0, 4096), intent flags)
p is plan ((live, status flags), select-slot short)
q is plan ((live, status flags), select-slot whole)
ta is check ((initial, Some 3), (short, opening p))
tb is check ((initial, Some 3), (whole, opening q))
tc is check ((initial, Some 3), (invalid, opening p))
td is check ((initial, Some 3), (whole, absent))
a is outcome (access (ta, false), path-errors)
b is outcome (access (tb, false), path-errors)
c is outcome (access (tc, false), path-errors)
d is outcome (access (td, false), path-errors)
alias is copy (live, (0, 0, false))
retired is empty-table 0
r is plan ((retired, status flags), select-slot whole)
(
  number (finish ((live, p, nothing), (a, codes))),
  number (finish ((live, q, nothing), (b, codes))),
  number (finish ((live, p, nothing), (b, codes))),
  number (finish ((live, q, nothing), (a, codes))),
  number (finish ((live, p, nothing), (c, codes))),
  number (finish ((live, q, nothing), (d, codes))),
  number (finish ((retired, r, nothing), (d, codes))),
  number (finish ((live, alias, nothing), (b, codes)))
)
""", "Some -2", "Some -2", *(["None"] * 6))

    def test_file(self):
        # One open after a missing receipt must still take slot 1 and
        # the same description, with position zero and a separate slot flag.
        self.compare_text(RESULTS + FILES + f"""
name : List Int is {display(b"busybox")}
flags is decode {0xFFFFFFFF00000000 | CLOEXEC | NONBLOCK}
request is prepare ((name append 0, 4096), intent flags)
slot is plan ((live, status flags), select-slot request)
target is check ((tree, Some 4), (request, opening slot))
permitted is access (target, offered? (inputs target))
choice is outcome (permitted, path-errors)
opened is open-file ((selected-id permitted, maximum, 256), backing (permitted, member))
receipt is report (acquired opened)
missing is finish ((live, slot, nothing), (choice, codes))
wrong is finish ((live, slot, receipt), (choice with (selected is Some 1), codes))
disagreement is outcome (access (target, false), path-errors)
denied is finish ((live, slot, receipt), (disagreement, codes))
alias is copy (live, (0, 0, false))
other is finish ((live, alias, report (Some (1, 2))), (choice with (selected is Some 1), codes))
good is finish ((state missing, slot, receipt), (choice, codes))
after is state good
first is read-file (owner opened, (ref (after, 1), 2, Some 2))
(
  number missing, ref (state missing, 1), number wrong, number denied, number other,
  number good, entry (after, 0), entry (after, 1), status-of (after, 1), reply first
)
""", LIBRARIES, [BOOT, POLICY, ADAPTER, TABLE, FILE, TREE, FLAGS], answers(
            "None", "None", "None", "None", "None", "Some 1", "Some (0, 1, 1, true)",
            "Some (1, 2, 1, true)", "Some 34816", data(0, b"ab", 2),
        ))

    def test_directory(self):
        self.compare_text(RESULTS + DIRECTORIES + f"""
entries is linux boot-namespace boot-dirents
sized is vfs dirent64 measure-listing64
name : List Int is {display(b"/bin/")}
flags is decode {DIRECTORY}
request is prepare ((name append 0, 4096), intent flags)
slot is plan ((live, status flags), select-slot request)
target is check ((initial, absent), (request, opening slot))
result is access (target, offered? (inputs target))
rows is entries (listing result)
opened is open-dir (selected-id result, sized rows)
change is finish ((live, slot, report (dir-acquired opened)), (outcome (result, path-errors), codes))
after is state change
first is read-dir (dir-state opened, (ref (after, 1), (48, 48, true)))
(
  number change, entry (after, 1), status-of (after, 1), dir-reply first
)
""", LIBRARIES, [BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, TREE, FLAGS], answers(
            "Some 1", "Some (1, 2, 1, false)", "Some 98304",
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
        ))

    def test_limit(self):
        # The zero in byte 4097 lies beyond the permitted copy.
        lines = ["p0 : List Int is Entry (47, Empty)"]
        lines.extend(f"p{i+1} is p{i} concat p{i}" for i in range(12))
        self.compare("\n".join(lines) + """
flags is decode 0
request is prepare ((p12 append 0, 4096), intent flags)
slot is plan ((live, status flags), select-slot request)
target is check ((initial, absent), (request, opening slot))
result is access (target, offered? (inputs target))
after is finish ((live, slot, nothing), (outcome (result, path-errors), codes))
(number after, ref (state after, 1))
""", "Some -36", "None")

    def test_property(self):
        # A failed firmware reservation cannot confirm a slot. The same
        # lookup with its original index reads the one-byte property.
        source = self.snapshot_source() + MOUNT + REQUEST + COMPLETE + FILE_OWNER
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, IDENTITIES, FILE, TREE, FLAGS]
        self.compare_text(source + f"""
indexed is vfs firmware-identities indexed-member
suffix : List Int is {display(b"/zero")}
flags is vfs open-flags boot-open-flags 0
intent is vfs open-flags boot-open-intent
status is vfs open-flags boot-open-status
request is prepare (((base-path concat suffix) append 0, 4096), intent flags)
slot is plan ((live, status flags), select-slot request)
target is check ((attached, absent), (request, opening slot))
result is access (target, offered? (inputs target))
row is metadata result
choice is outcome (result, path-errors)
handle is (selected-id result, maximum, 256)
missing is open-file (handle, backing (result, indexed (short, row)))
declined is finish ((live, slot, report (acquired missing)), (choice, codes))
opened is open-file (handle, backing (result, indexed (index, row)))
good is finish ((state declined, slot, report (acquired opened)), (choice, codes))
after is state good
first is read-file (owner opened, (ref (after, 1), 2, Some 1))
(
  number declined, ref (state declined, 1), number good, status-of (after, 1), reply first
)
""", FIRMWARE_LIBRARY + LIBRARIES, modules, answers(
            "None", "None", "Some 1", "Some 32768", data(0, bytes(1), 1),
        ))


if __name__ == "__main__":
    unittest.main()
