"""TK-VFS-OPEN-001. Fixed byte values, semantic intent and proposed slots."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_descriptors import DIRECTORIES, SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_firmware_namespace import FIRMWARE, IDENTITIES, MOUNT
from test_immutable_file import FILE, MAX, data
from test_namespace import BIN_ROWS, BOOT, PREPARE, TREE


POLICY = KERNEL / "kernel/policy/file-open-access.t"
POLICY_LIBRARY = "use library policy (version is v0.1)\n"
COPY = """
copy-name is vfs namespace namespace-copy
ready? is vfs namespace namespace-copied?
"""
DECIDE = """
decide is policy file-open-access file-open-decision
allows? is fn (facts : (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)) -> Boolean
  read is decide (false, false, false, false, true, false, false, false)
  (decide facts) = read

offered? is fn (input : Optional (Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean, Boolean)) -> Boolean
  input
    None then false
    Some facts then allows? facts
"""
REQUEST = SLOTS + COPY + """
plan is vfs descriptors slots-open-path
resolve is vfs namespace namespace-open
inputs is vfs namespace namespace-open-facts
access is vfs namespace namespace-access
selected-id is vfs namespace namespace-opening
metadata is vfs namespace namespace-file-metadata
backing is vfs namespace namespace-backing
listing is vfs namespace namespace-listing
base is empty-table 1
"""
OPEN = PREPARE + REQUEST
LIBRARIES = LINUX_LIBRARY + POLICY_LIBRARY + VFS_LIBRARY
BIN = "OpenDirectoryTarget " + display((1, (4, 3, [(5, False, b"busybox")])))
FILE_OWNER = f"""
open-file is vfs immutable-file file-open-slot
read-file is vfs immutable-file file-read-slot
owner is vfs immutable-file file-state
reply is vfs immutable-file file-reply
acquired is vfs immutable-file file-acquired
maximum : Int is {MAX}
"""
FILES = FILE_OWNER + f"""
bytes : List Int is {display(b"abcd")}
member is Some (5, bytes)
tree is make-tree (objects (4, false), 255)
"""


class OpenPath(PublishedComparison):
    def test_copy(self):
        self.compare_text(COPY + """
empty : List Int is Empty
zero is empty append 0
bad is empty append 256
first is empty append 255
second is first append 0
(
  copy-name (empty, 1), copy-name (zero, 1), copy-name (first, 1),
  copy-name (first, 2), copy-name (second, 2), copy-name (second, 1),
  copy-name (bad, 1), copy-name (first append -1, 2),
  copy-name (second concat bad, 3), copy-name (zero, 0), copy-name (zero, -1)
)
""", VFS_LIBRARY, [TREE], answers(
            "IncompletePath", "EmptyPath", "PathTooLong",
            "IncompletePath", "PathBytes " + display([255]), "PathTooLong",
            "InvalidPathInput", "InvalidPathInput", "PathBytes " + display([255]),
            "InvalidPathInput", "InvalidPathInput",
        ))

    def boundary(self, expression, expected):
        lines = ["p0 : List Int is Entry (47, Empty)"]
        lines.extend(f"p{i+1} is p{i} concat p{i}" for i in range(12))
        lines += ["short is p12 select-index (0 .. 4095)", expression]
        self.compare_text(COPY + "\n".join(lines) + "\n", VFS_LIBRARY, [TREE], expected)

    def test_last_byte(self):
        self.boundary("ready? (copy-name (short append 0, 4096))", "true")

    def test_one_beyond(self):
        self.boundary("copy-name (p12 append 0, 4096)", "PathTooLong")

    def test_unterminated_limit(self):
        self.boundary("copy-name (p12, 4096)", "PathTooLong")

    def test_missing_last_byte(self):
        self.boundary("copy-name (short, 4096)", "IncompletePath")

    def test_access_matrix(self):
        # The nominal decision remains in the policy module. Compare all
        # reachable offers with a known read and inspect the actual tags too.
        lines, observed, expected = [], [], []
        for i, (directory, required, write, decision, result) in enumerate((
            (False, False, False, "OpenDescription", "OpenFileTarget (1, (5, false, 2024544, 493, 1))"),
            (False, True, False, "NotDirectory", "RequireDirectory"),
            (False, False, True, "ReadOnlyView", "RejectReadOnly"),
            (False, True, True, "NotDirectory", "RequireDirectory"),
            (True, False, False, "OpenDescription", BIN),
            (True, True, False, "OpenDescription", BIN),
            (True, False, True, "DirectoryWrite", "RejectDirectoryWrite"),
            (True, True, True, "DirectoryWrite", "RejectDirectoryWrite"),
        )):
            path = "dir-path" if directory else "file-path"
            candidate = "absent" if write else "Some 0"
            facts = (write, directory, required, False, True, False, False, False)
            lines += [
                f"slot{i} is plan ((base, {candidate}), (ready? {path}, false))",
                f"t{i} is resolve ((initial, absent, {path}), "
                f"(opening slot{i}, {display(write)}, {display(required)}))",
                f"f{i} is inputs t{i}",
            ]
            observed.append(f"(f{i}, decide {display(facts)}, access (t{i}, offered? f{i}), "
                            f"access (t{i}, {display(decision != 'OpenDescription')}))")
            refused = "InconsistentOpen" if decision == "OpenDescription" else result
            expected.append(answers(display(Some(facts)), decision, result, refused))
        self.compare_text(OPEN + DECIDE + f"""
dir-name : List Int is {display(b"/bin")}
file-name : List Int is {display(b"/bin/busybox")}
dir-path is copy-name (dir-name append 0, 4096)
file-path is copy-name (file-name append 0, 4096)
""" + "\n".join(lines) + "\n" + answers(*observed) + "\n",
                          LIBRARIES, [BOOT, POLICY, TABLE, TREE], answers(*expected))

    def test_priority(self):
        # Even with a full table, a copy failure wins. A complete missing
        # name cannot reach the walker until a slot is actually available.
        self.compare_text(OPEN + f"""
missing : List Int is {display(b"missing")}
empty : List Int is Entry (0, Empty)
zero is copy-name (empty, 4096)
partial is copy-name (missing, 4096)
long is copy-name (missing, 7)
name is copy-name (missing append 0, 4096)
full is table (allocate (base, (true, 0)))
a is plan ((full, absent), (ready? zero, true))
b is plan ((full, absent), (ready? partial, true))
c is plan ((full, absent), (ready? long, true))
d is plan ((full, absent), (ready? name, true))
e is plan ((base, absent), (ready? name, true))
f is plan ((empty-table 0, absent), (ready? name, false))
ta is resolve ((initial, absent, zero), (opening a, true, true))
tb is resolve ((initial, absent, partial), (opening b, true, true))
tc is resolve ((initial, absent, long), (opening c, true, true))
td is resolve ((initial, Some 3, name), (opening d, true, true))
te is resolve ((initial, Some 3, name), (opening e, true, true))
tf is resolve ((initial, Some 3, name), (opening f, true, true))
invalid is resolve ((initial, Some 3, name), (Some 0, true, true))
(
  answer a, access (ta, true), answer b, access (tb, true),
  answer c, access (tc, true), answer d, access (td, true),
  answer e, access (te, true), answer f, access (tf, true),
  inputs ta, inputs td, inputs te, entry (table d, 0), access (invalid, true)
)
""", LINUX_LIBRARY + VFS_LIBRARY, [BOOT, TABLE, TREE], answers(
            "NoOpenRequest", "CopyFailure EmptyPath", "NoOpenRequest", "CopyFailure IncompletePath",
            "NoOpenRequest", "CopyFailure PathTooLong", "NoFreeSlot", "NoOpening",
            "CheckOnly 1", "WalkResult MissingName", "NoTable", "NoOpening",
            "None", "None", "None", display(Some((0, 1, 1, True))), "NoOpening",
        ))

    def test_walk(self):
        cases = [
            (None, b"bin", "InvalidBase"),
            (5, b".", "NotDirectory"),
            (3, b"bin/busybox/", "NotDirectory"),
            (4, b"missing/..", "MissingName"),
            (None, b"/tmp", "ExternalDirectory 6"),
            (None, b"/tmp//./child/../a", "ExternalPath " + display((6, b"child/../a"))),
        ]
        lines, observed, expected = [], [], []
        for i, (origin, path, result) in enumerate(cases):
            key = self.bind_bytes(i, path, lines)
            start = "absent" if origin is None else display(Some(origin))
            lines += [
                f"path{i} is copy-name ({key} append 0, 4096)",
                f"slot{i} is plan ((base, absent), (ready? path{i}, true))",
                f"t{i} is resolve ((mounted, {start}, path{i}), (opening slot{i}, true, true))",
                f"a{i} is access (t{i}, true)",
            ]
            observed += [f"a{i}", f"inputs t{i}", f"selected-id a{i}"]
            expected += ["WalkResult " + result, "None", "None"]
        self.compare_text(OPEN + "\n".join(lines) + "\n" + answers(*observed) + "\n",
                          LINUX_LIBRARY + VFS_LIBRARY, [BOOT, TABLE, TREE], answers(*expected))

    def test_file(self):
        # The path is relative to the retained cwd. The suffix after the
        # terminator has no say in either object selection or the read.
        self.compare_text(OPEN + DECIDE + FILES + f"""
start is vfs namespace cwd-root
change is vfs namespace cwd-change
current is vfs namespace cwd-state
at-cwd is vfs namespace cwd-open
bin-name : List Int is {display(b"/bin")}
cwd is current (change (start tree, bin-name))
file-name : List Int is {display(b"./busybox" + bytes([0]) + b"/bad")}
path is copy-name (file-name, 4096)
slot is plan ((base, Some 0), (ready? path, true))
target is at-cwd ((cwd, path), (opening slot, false, false))
result is access (target, offered? (inputs target))
selected is selected-id result
opened is open-file ((selected, maximum, 256), backing (result, member))
after is commit (base, (slot, report (acquired opened)))
live is table after
a is read-file (owner opened, (ref (live, 0), 2, Some 2))
b is read-file (owner a, (ref (live, 0), 2, Some 2))
(
  result, listing result, reply opened, answer after, entry (live, 0),
  reply a, reply b
)
""", LIBRARIES, [BOOT, POLICY, TABLE, FILE, TREE], answers(
            "OpenFileTarget (1, (5, false, 4, 493, 1))", "None", "FileReference (1, 1)",
            "Assigned (0, 1, 1)", display(Some((0, 1, 1, True))),
            data(0, b"ab", 2), data(2, b"cd", 4),
        ))

    def test_directory(self):
        # Absolute lookup ignores the missing base. Only the directory
        # owner receives a listing, including both dot entries.
        self.compare_text(OPEN + DECIDE + DIRECTORIES + f"""
entries is linux boot-namespace boot-dirents
sized is vfs dirent64 measure-listing64
name : List Int is {display(b"/bin/../bin/")}
path is copy-name (name append 0, 4096)
slot is plan ((base, Some 0), (ready? path, false))
target is resolve ((initial, absent, path), (opening slot, false, true))
result is access (target, offered? (inputs target))
rows is entries (listing result)
opened is open-dir (selected-id result, sized rows)
after is commit (base, (slot, report (dir-acquired opened)))
live is table after
a is read-dir (dir-state opened, (ref (live, 0), (48, 48, true)))
b is read-dir (dir-state a, (ref (live, 0), (32, 32, true)))
(
  result, rows, metadata result, backing (result, Some (4, name)), dir-reply opened,
  answer after, entry (live, 0), dir-reply a, dir-reply b
)
""", LIBRARIES, [BOOT, POLICY, TABLE, CURSOR, ENCODER, TREE], answers(
            BIN, display(Some(BIN_ROWS)), "None", "(None, None)", "DirectoryReference (1, 1)",
            "Assigned (0, 1, 1)", display(Some((0, 1, 1, False))),
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
            "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)",
        ))

    def test_failed_open(self):
        # Preserve the inherited slot and the next free pair across a
        # rejected write and an equally sized member of the wrong object.
        self.compare_text(OPEN + DECIDE + FILES + f"""
inherited is table (allocate (empty-table 2, (true, 0)))
relative : List Int is {display(b"busybox")}
path is copy-name (relative append 0, 4096)
p is plan ((inherited, absent), (ready? path, true))
write is resolve ((tree, Some 4, path), (opening p, true, false))
denied is access (write, true)
bad is open-file ((selected-id denied, maximum, 256), backing (denied, member))
a is commit (inherited, (p, report (acquired bad)))
q is plan ((table a, Some 0), (ready? path, true))
read is resolve ((tree, Some 4, path), (opening q, false, false))
allowed is access (read, offered? (inputs read))
other is backing (allowed, Some (8, bytes))
missing : Optional (Int, List Int) is None
wrong is open-file ((selected-id allowed, maximum, 256), other)
b is commit (table a, (q, report (acquired wrong)))
r is plan ((table b, Some 0), (ready? path, false))
retry is resolve ((tree, Some 4, path), (opening r, false, false))
result is access (retry, offered? (inputs retry))
opened is open-file ((selected-id result, maximum, 256), backing (result, member))
c is commit (table b, (r, report (acquired opened)))
(
  denied, selected-id denied, metadata denied, reply bad, answer a, ref (table a, 1),
  other, backing (allowed, missing), reply wrong, answer b, ref (table b, 1),
  answer c, entry (table c, 0), entry (table c, 1)
)
""", LIBRARIES, [BOOT, POLICY, TABLE, FILE, TREE], answers(
            "RejectReadOnly", "None", "None", "NoFileReference", "OwnerMismatch", "None",
            "(None, None)", "(None, None)", "InvalidBacking", "OwnerMismatch", "None",
            "Assigned (1, 2, 1)", display(Some((0, 1, 1, True))), display(Some((1, 2, 1, False))),
        ))

    def test_property(self):
        # The retained firmware index supplies both inode and data. A
        # rejected reservation cannot supply a member for the same facts.
        source = self.snapshot_source() + MOUNT + REQUEST + DECIDE + FILE_OWNER
        modules = [FIRMWARE, BOOT, POLICY, TABLE, IDENTITIES, FILE, TREE]
        self.compare_text(source + f"""
indexed is vfs firmware-identities indexed-member
suffix : List Int is {display(b"/zero")}
path is copy-name ((base-path concat suffix) append 0, 4096)
slot is plan ((base, Some 0), (ready? path, false))
target is resolve ((attached, absent, path), (opening slot, false, false))
result is access (target, offered? (inputs target))
row is metadata result
member is indexed (index, row)
opened is open-file ((selected-id result, maximum, 256), backing (result, member))
after is commit (base, (slot, report (acquired opened)))
selected is ref (table after, 0)
a is read-file (owner opened, (selected, 2, Some 1))
b is read-file (owner a, (selected, 2, Some 0))
(
  row, member, indexed (short, row), answer after, reply a, reply b
)
""", FIRMWARE_LIBRARY + LIBRARIES, modules, answers(
            display(Some((104, False, 1, 292, 1))), display(Some((104, bytes(1)))),
            "None", "Assigned (0, 1, 1)", data(0, bytes(1), 1), data(1, b"", 1),
        ))


if __name__ == "__main__":
    unittest.main()
