"""TK-LINUX-MOUNT-STAT-001 and TK-X64-MOUNT-STAT-001 on fixed owner replies."""

import struct
import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_boot_stat import STAT
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE, answers
from test_device_tree import Some, display
from test_device_tree_link import SETUP
from test_firmware_namespace import BOOT, FIRMWARE, IDENTITIES, LIBRARIES, MOUNT, TREE
from test_immutable_file import FILE as FILE_MODULE, data
from test_link_open import LINKED
from test_open_flags import FLAGS, NOFOLLOW
from test_open_path import FILE_OWNER, LIBRARIES as OPEN_LIBRARIES, POLICY
from test_stat_at import EMPTY
from test_stat_link import DIRECTORY, LINK, MODULES, PROPERTY, QUERY


# Use signed seconds to expose conversion errors in the native unsigned fields.
LAYOUT = struct.Struct("<QQQIII4xQqqq" + "qQ" * 3 + "24x")
TIMES = (-1, 999999999, 0x123456789, 0, 7, 42)
PROC = (0x12345678, 65001, 11, 12, 4096, 0)
SYSFS = (24, 101, 1000, 1001, 4096, 0)
FILE = (24, 104, 1000, 1001, 4096, 0)
BIND = """
proc-stat is linux boot-namespace boot-proc-stat
sysfs-stat is linux boot-namespace boot-sysfs-stat
"""
ENCODE = """
stage is vfs stat boot-prepare-mounted-stat
offer is vfs stat boot-stat-transfer
finish is vfs stat boot-finish-stat
no-error : Optional Int is None
no-copy : Optional List Int is None
no-data : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
"""


def attrs(owner, mode, count, size):
    device, inode, uid, gid, preferred, blocks = owner
    return device, inode, mode, count, uid, gid, size, preferred, blocks


def packed(fields, times):
    device, inode, mode, links, uid, gid, size, preferred, blocks = fields
    return LAYOUT.pack(device, inode, links, mode, uid, gid, 0, size, preferred, blocks, *times)


class MountedStat(PublishedComparison):
    def compare_data(self, source, modules, libraries, expected):
        self.compare_text(source, libraries, modules, display(tuple(expected)), check_file=True)

    def test_owners(self):
        lines = [BIND]
        calls, expected = [], []
        for i, (function, key, fields, mode, count, size) in enumerate((
            ("proc-stat", LINK, PROC, 0o120777, 1, 29),
            ("sysfs-stat", DIRECTORY, SYSFS, 0o40555, 3, 0),
            ("sysfs-stat", PROPERTY, FILE, 0o100444, 1, 1),
        )):
            if key == LINK:
                lines.append(f"component : List Int is {display(key[1])}")
                lines.append(f"target : List Int is {display(key[2])}")
                lines.append(f"item{i} is ({key[0]}, component, target)")
            else:
                lines.append(f"item{i} is {display(key)}")
            lines.append(f"fields{i} is {display(fields)}")
            calls.append(f"{function} (Some item{i}, Some (item{i}, true, fields{i}, times))")
            expected.append(Some((attrs(fields, mode, count, size), TIMES)))
        lines.append(f"times is {display(TIMES)}")
        self.compare_data("\n".join(lines) + "\n" + answers(*calls) + "\n",
                          [BOOT], LINUX_LIBRARY, expected)

    def test_times(self):
        fields = attrs(PROC, 0o120777, 1, 29)
        limits = (-(1 << 63), 1, (1 << 63) - 1, 999999999, 0, 0)
        self.assertEqual(LAYOUT.size, 144)
        source = ENCODE + f"""
header is {display(fields)}
a is stage ((no-error, Some (header, {display(TIMES)})), Some 144)
b is stage ((no-error, Some (header, {display(limits)})), Some 145)
(offer a, offer b)
"""
        self.compare_data(source, [STAT], VFS_LIBRARY,
                          [Some(packed(fields, times)) for times in (TIMES, limits)])

    def test_owner_rejections(self):
        # Supply only application values. A stale report, a denial or a
        # different mount identity cannot supply an offered record.
        lines = [BIND, f"""
component : List Int is {display(LINK[1])}
target : List Int is {display(LINK[2])}
item is (7, component, target)
other is (7, component, target append 0)
node is {display(PROPERTY)}
times is {display(TIMES)}
proc-fields is {display(PROC)}
file-fields is {display(FILE)}
no-link : Optional (Int, List Int, List Int) is None
no-file : Optional (Int, Boolean, Int, Int, Int) is None
no-owner : Optional ((Int, List Int, List Int), Boolean, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
"""]
        calls = [
            "proc-stat (Some item, no-owner)",
            "proc-stat (no-link, Some (item, true, proc-fields, times))",
            "proc-stat (Some item, Some (item, false, proc-fields, times))",
            "proc-stat (Some item, Some ((6, component, target), true, proc-fields, times))",
            "proc-stat (Some item, Some ((7, target, target), true, proc-fields, times))",
            "proc-stat (Some item, Some (other, true, proc-fields, times))",
            "proc-stat (Some other, Some (other, true, proc-fields, times))",
            "proc-stat (Some item, Some (item, true, (1, 0, 0, 0, 4096, 0), times))",
            "sysfs-stat (no-file, Some (node, true, file-fields, times))",
            "sysfs-stat (Some node, Some (node, false, file-fields, times))",
            "sysfs-stat (Some node, Some (node, true, (24, 103, 1, 2, 4096, 0), times))",
        ]
        for i, original in enumerate(PROPERTY):
            changed = list(PROPERTY)
            changed[i] = not original if isinstance(original, bool) else original + 1
            calls.append(f"sysfs-stat (Some node, Some ({display(tuple(changed))}, true, file-fields, times))")
        self.compare_data("\n".join(lines) + answers(*calls) + "\n",
                          [BOOT], LINUX_LIBRARY, [None] * len(calls))

    def test_invalid_fields(self):
        fields = attrs(PROC, 0o120777, 1, 29)
        cases = []
        for i, bad in [(0, 1 << 32), (1, 0), (1, 1 << 64), (2, 1 << 32), (3, 0),
                       (4, -1), (5, 1 << 32), (6, -1), (7, 0), (8, 1 << 63)]:
            cases.append((fields[:i] + (bad,) + fields[i + 1:], TIMES))
        for i in range(6):
            for bad in ((-1, 10**9) if i % 2 else (-(1 << 63) - 1, 1 << 63)):
                cases.append((fields, TIMES[:i] + (bad,) + TIMES[i + 1:]))
        lines, calls = [ENCODE], []
        for i, candidate in enumerate(cases):
            lines.append(f"p{i} is stage ((no-error, Some {display(candidate)}), Some 144)")
            lines.append(f"r{i} is finish (p{i}, no-copy)")
            calls.extend([f"offer p{i}", f"r{i} number"])
        self.compare_data("\n".join(lines) + "\n" + answers(*calls) + "\n",
                          [STAT], VFS_LIBRARY, [None] * len(calls))

    def test_delivery(self):
        fields = attrs(FILE, 0o100444, 1, 1)
        record = packed(fields, TIMES)
        lines = [ENCODE, f"attributes is Some {display((fields, TIMES))}"]
        original = self.bind_bytes("all", record, lines)
        altered = bytearray(record)
        altered[96] ^= 1
        other = self.bind_bytes("other", bytes(altered), lines)
        lines.append(f"""
missing : Optional Int is None
zero is stage ((no-error, attributes), Some 0)
too-short is stage ((no-error, attributes), Some 143)
exact is stage ((no-error, attributes), Some 144)
unknown is stage ((no-error, attributes), missing)
exhausted is stage ((Some (-40), no-data), missing)
conflict is stage ((Some (-40), attributes), Some 144)
unsupported is stage ((Some (-1), no-data), missing)
early is finish (zero, no-copy)
small is finish (too-short, no-copy)
good is finish (exact, Some {original})
different is finish (exact, Some {other})
lost is finish (exact, no-copy)
unverified is finish (unknown, no-copy)
error is finish (exhausted, no-copy)
extra is finish (exhausted, Some {original})
wrong is finish (conflict, no-copy)
refused is finish (unsupported, no-copy)
(
  early number, small number, offer too-short, good number, good bytes,
  different number, different bytes, lost number, unverified number,
  error number, error bytes, extra number, wrong number, refused number
)
""")
        self.compare_data("\n".join(lines), [STAT], VFS_LIBRARY, [
            Some(-14), Some(-14), None, Some(0), Some(record),
            None, None, None, None, Some(-40), None, None, None, None,
        ])

    def test_records(self):
        # Both selectors use the same path. Each owner must see its own
        # identity. The receipt contains independently assembled LP64 bytes.
        link_record = packed(attrs(PROC, 0o120777, 1, 29), TIMES)
        target_record = packed(attrs(SYSFS, 0o40555, 3, 0), TIMES)
        lines = [self.snapshot_source(), MOUNT, SETUP, QUERY, BIND, ENCODE]
        a = self.bind_bytes("link", link_record, lines)
        b = self.bind_bytes("target", target_record, lines)
        lines.append(f"""
query-a is begin ((home, Some terminated, 4096), lstat-name ())
query-b is begin ((home, Some terminated, 4096), stat-name ())
ready-a is prepare (query-a, local)
ready-b is prepare (query-b, local)
selected is observation (complete (ready-a, budget))
followed is observation (complete (ready-b, budget))
exhausted is observation (complete (ready-b, 0))
proc-reply is Some ((7, key, base-path), true, {display(PROC)}, {display(TIMES)})
sys-reply is Some ({display(DIRECTORY)}, true, {display(SYSFS)}, {display(TIMES)})
fields-a is proc-stat (link selected, proc-reply)
fields-b is sysfs-stat (values followed, sys-reply)
plan-a is stage ((failure (selected, path-errors), fields-a), Some 144)
plan-b is stage ((failure (followed, path-errors), fields-b), Some 144)
plan-c is stage ((failure (exhausted, path-errors), no-data), absent)
record-a is finish (plan-a, Some {a})
record-b is finish (plan-b, Some {b})
record-c is finish (plan-c, no-copy)
wrong is finish (plan-a, Some {b})
(
  record-a number, record-a bytes, record-b number, record-b bytes,
  record-c number, record-c bytes, wrong number,
  proc-stat (link followed, proc-reply), sysfs-stat (values selected, sys-reply)
)
""")
        self.compare_data("\n".join(lines), MODULES, LIBRARIES, [
            Some(0), Some(link_record), Some(0), Some(target_record),
            Some(-40), None, None, None, None,
        ])

    def test_path_and_description(self):
        # Open through the link, read to EOF, observe by both routes and
        # read again. Use the actual immutable owner for the direct query.
        record = packed(attrs(FILE, 0o100444, 1, 1), TIMES)
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, IDENTITIES, FILE_MODULE, TREE, FLAGS, STAT]
        source = self.snapshot_source() + MOUNT + SETUP + LINKED + FILE_OWNER + BIND + f"""
indexed is vfs firmware-identities indexed-member
describe is vfs immutable-file file-slot-metadata
object-of is vfs immutable-file file-object-slot
stat-at is vfs stat boot-linked-stat-at
stat-begin is vfs namespace namespace-begin-linked-stat
selection is vfs namespace namespace-linked-stat-selection
stat-prepare is vfs namespace namespace-prepare-linked-stat
complete is vfs namespace namespace-finish-linked-stat
observation is vfs namespace namespace-stat-observation
values is vfs namespace namespace-stat-values
stage is vfs stat boot-prepare-mounted-stat
offer is vfs stat boot-stat-transfer
stat-error is vfs namespace namespace-linked-stat-error
stat-codes is (path-errors, codes bad-argument, loop-code ())
suffix : List Int is {display(b"/zero")}
name is (path concat suffix) append 0
word is {NOFOLLOW}
q is request ((name, 4096), linked word)
slot is plan ((live, status (flags word)), slot-for q)
start-open is begin ((home, q), (opening slot, ordinary ()))
prepared is ready (start-open, (ignored, mounted))
target is target-of (resolve-link (prepared, budget))
permitted is access (target, offered? (inputs target))
member is indexed (index, metadata permitted)
opened is open-file ((selected-id permitted, maximum, 256), backing (permitted, member))
choice is result-of (permitted, errors-for-open)
done is finish ((live, slot, report (acquired opened)), (choice, codes))
after is state done
pair is ref (after, 1)
first is read-file (owner opened, (pair, 2, Some 1))
file is owner first
empty-name : Optional List Int is None
none : Optional (Int, Boolean, Int, Int, Int) is None
a is stat-begin ((home, empty-name, 4096), stat-at (at 1, {EMPTY}))
b is stat-begin ((home, Some name, 4096), stat-at (at 999, 0))
asked is selection a
id is object-of (file, pair)
confirmed is confirm ((after, asked descriptor), (pair, id))
direct is stat-prepare (a, (confirmed, describe (file, pair), mounted))
named is stat-prepare (b, (ignored, none, mounted))
obs-a is observation (complete (direct, budget))
obs-b is observation (complete (named, budget))
supplied is Some ({display(PROPERTY)}, true, {display(FILE)}, {display(TIMES)})
fields-a is sysfs-stat (values obs-a, supplied)
fields-b is sysfs-stat (values obs-b, supplied)
plan-a is stage ((stat-error (obs-a, stat-codes), fields-a), Some 144)
plan-b is stage ((stat-error (obs-b, stat-codes), fields-b), Some 144)
last is read-file (file, (ref (after, 1), 2, Some 0))
(
  number done, reply first, asked direct, id, offer plan-a, offer plan-b, reply last
)
"""
        self.compare_text(source, FIRMWARE_LIBRARY + OPEN_LIBRARIES, modules, answers(
            "Some 1", data(0, bytes(1), 1), "true", "Some 104",
            display(Some(record)), display(Some(record)), data(1, b"", 1),
        ), check_file=True)


if __name__ == "__main__":
    unittest.main()
