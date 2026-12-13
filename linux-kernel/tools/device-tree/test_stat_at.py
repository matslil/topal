"""TK-X64-STAT-AT-001 and TK-VFS-STAT-AT-001 on synthetic Topal values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_boot_stat import BIND, STAT, record
from test_descriptor_arguments import ADAPTER
from test_descriptors import SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import FILE, data
from test_namespace import BOOT, LIBRARIES, PREPARE, TREE
from test_open_flags import FLAGS
from test_open_path import FILES
from test_openat import DIRECTORY, HERE, HIGH


EMPTY = 0x1000
BASE = """
at is vfs open-flags boot-openat-base
options is vfs stat boot-stat-at
"""
QUERY = PREPARE + BASE + """
cwd-start is vfs namespace cwd-root
change is vfs namespace cwd-change
cwd is vfs namespace cwd-state
name-of is vfs namespace cwd-name
begin is vfs namespace namespace-begin-stat
needed is vfs namespace namespace-stat-slot
finish is vfs namespace namespace-finish-stat
values is vfs namespace namespace-stat-values
no-file : Optional (Int, Boolean, Int, Int, Int) is None
null-path : Optional List Int is None
unreadable : List Int is Empty
zero is unreadable append 0
none is ((descriptor is absent, object is absent), no-file)
home is cwd-start initial
"""
MODULES = [BOOT, TREE, FLAGS, STAT]
TABLE_QUERY = QUERY + SLOTS + """
encoding is vfs descriptor-arguments descriptor-results
native is encoding ()
codes is native with (limit is 2)
complete is vfs descriptors slots-return
state is vfs descriptors slots-return-state
select-base is vfs descriptors slots-base-reference
base-reply is vfs descriptors slots-base-response
start is empty-table (codes limit)
"""

FILE_ALIASES = FILES + """
share-file is vfs immutable-file file-copy-slot
describe is vfs immutable-file file-slot-metadata
object-id is vfs immutable-file file-object-slot
p is allocate (start, (false, 32768))
opened is open-file ((opening p, maximum, 256), (Some (5, false, 4, 493, 1), Some bytes))
one is state (complete ((start, p, report (acquired opened)), codes))
q is copy (one, (0, 0, false))
alias is share-file (owner opened, ref (one, 0))
original is state (complete ((one, q, report (acquired alias)), codes))
first-read is read-file (owner alias, (ref (original, 0), 2, Some 2))
here is cwd-start tree
"""
DIRECTORY_ALIASES = DIRECTORY + """
children is vfs namespace namespace-children
rows is sized (entries (children (initial, observe (initial, Some 4))))
p is allocate (start, (false, 98304))
opened is open-dir (opening p, rows)
one is state (complete ((start, p, report (dir-acquired opened)), codes))
q is copy (one, (0, 0, false))
alias is share-dir (dir-state opened, ref (one, 0))
original is state (complete ((one, q, report (dir-acquired alias)), codes))
page is read-dir (dir-state alias, (ref (original, 0), (48, 48, true)))
"""


def table_modules(*owners):
    return [BOOT, ADAPTER, TABLE, *owners, TREE, FLAGS, STAT]


class StatAt(PublishedComparison):
    def test_flags(self):
        # The nonnegative signed descriptor shortcut applies only to
        # empty requests. A negative int is still a valid register input.
        rows = [
            (HERE, 0, (None, False, True, True)),
            (HIGH | HERE, HIGH | 0x7900, (None, True, True, True)),
            (HIGH | 1, 0x900, (Some(1), False, True, True)),
            (0, EMPTY | 1, (Some(0), True, False, True)),
            (0x7FFFFFFF, EMPTY | 1, (Some(0x7FFFFFFF), True, False, True)),
            (0x80000000, EMPTY | 1, (Some(0x80000000), True, False, False)),
            (HERE, EMPTY | 1, (None, True, False, False)),
            (1, 1, (Some(1), False, False, False)),
            (1, -1, None), (1, 1 << 64, None), (-1, 0, None), (1 << 64, 0, None),
        ]
        for bit in (7, 9, 10, 15, 31):
            rows.append((HERE, 1 << bit, (None, False, False, False)))
        calls = [f"options (at ({fd}), ({word}))" for fd, word, _ in rows]
        expected = tuple(None if result is None else Some(result) for _, _, result in rows)
        self.compare_application(BASE + answers(*calls) + "\n", VFS_LIBRARY, [FLAGS, STAT], expected)

    def test_empty(self):
        self.compare_text(QUERY + BIND + f"""
bin : List Int is {display(b"/bin")}
here is cwd (change (home, bin))
observe-here is options (at {HIGH | HERE}, {HIGH | EMPTY})
without is options (at {HERE}, 0)
a is begin ((here, null-path, 4096), observe-here)
b is begin ((here, Some zero, 4096), observe-here)
c is begin ((here, Some unreadable, 4096), observe-here)
d is begin ((here, null-path, 4096), without)
e is begin ((here, Some zero, 4096), without)
f is begin ((home, Some zero, 4096), observe-here)
result is finish (a, none)
(
  needed a, needed b, needed c, needed d, needed e, needed f,
  result, finish (b, none), finish (c, none), finish (d, none),
  finish (e, none), finish (f, none), name-of here,
  encode (attributes (values result, 4096))
)
""", LIBRARIES, MODULES, answers(
            *(["None"] * 6), "StatValues (4, true, 0, 493, 2)", "StatValues (4, true, 0, 493, 2)",
            "StatCopyFailure IncompletePath", "StatCopyFailure IncompletePath",
            "StatCopyFailure EmptyPath", "StatValues (3, true, 0, 493, 3)",
            "Some " + display(b"/bin"), display(Some(record(1, 4, 0o40755, 2, 0, 0, 0, 4096, 0))),
        ))

    def test_priority(self):
        # A saved name acquisition error is consumed inside filename_lookup,
        # after flag validation. Limit 3 stands in for PATH_MAX.
        cases = [
            ("null-path", 1, "StatRejectedFlags"),
            ("Some unreadable", EMPTY | 1, "StatRejectedFlags"),
            ("Some zero", 1, "StatRejectedFlags"),
            ("Some long", 1, "StatRejectedFlags"),
            ("Some relative", EMPTY | 1, "StatRejectedFlags"),
            ("Some zero", EMPTY | 1, "StatRejectedFlags"),
            ("Some unreadable", EMPTY, "StatCopyFailure IncompletePath"),
            ("Some long", EMPTY, "StatCopyFailure PathTooLong"),
            ("Some relative", 0, "StatLookup MissingName"),
            ("Some bad", 0, "StatUnavailable"),
            ("Some zero", 1 << 64, "StatUnavailable"),
        ]
        lines, fields, expected = [], [], []
        for i, (prefix, flags, result) in enumerate(cases):
            lines += [
                f"q{i} is begin ((home, {prefix}, 3), options (at {HERE}, {flags}))",
                f"a{i} is finish (q{i}, none)",
            ]
            fields += [f"needed q{i}", f"a{i}", f"values a{i}"]
            expected += ["None", result, "None"]
        self.compare_text(QUERY + """
long is unreadable append 97 append 98 append 99 append 0
relative is unreadable append 120 append 0
bad is unreadable append 256
""" + "\n".join(lines) + "\n" + answers(*fields) + "\n", LIBRARIES, MODULES, answers(*expected))

    def test_absent(self):
        # The same flag combination reaches the direct owner for an empty
        # selection and fails before lookup for a negative or named base.
        self.compare_text(TABLE_QUERY + f"""
relative : List Int is {display(b"bin")}
absolute : List Int is {display(b"/bin/busybox")}
direct is options (at 0, {EMPTY | 1})
negative is options (at 4294967295, {EMPTY | 1})
a is begin ((home, Some zero, 4096), direct)
b is begin ((home, null-path, 4096), negative)
c is begin ((home, Some (relative append 0), 4096), direct)
d is begin ((home, Some (absolute append 0), 4096), options (at 999, 0))
e is begin ((home, Some (relative append 0), 4096), options (at 0, 0))
f is begin ((home, Some unreadable, 4096), direct)
reply is base-reply ((start, needed a), (no-ref, absent))
(
  needed a, needed b, needed c, needed d, needed e, needed f,
  finish (a, (reply, no-file)), finish (b, none), finish (c, none),
  finish (d, none), finish (e, (reply, no-file)), finish (f, none),
  finish (a, none), finish (a, (reply, Some (5, false, 4, 493, 1)))
)
""", LIBRARIES, table_modules(), answers(
            "Some 0", "None", "None", "None", "Some 0", "None",
            "StatLookup InvalidBase", "StatRejectedFlags", "StatRejectedFlags",
            "StatValues (5, false, 2024544, 493, 1)", "StatLookup InvalidBase",
            "StatRejectedFlags", "StatUnavailable", "StatUnavailable",
        ))

    def test_file(self):
        # A two-slot table is full. Both aliases retain the same owner.
        # Compare all 144 bytes from an empty name and an absolute name.
        expected = display(Some(record(1, 5, 0o100755, 1, 0, 0, 4, 4096, 1)))
        self.compare_text(TABLE_QUERY + BIND + FILE_ALIASES + f"""
flags is options (at {HIGH | 1}, {EMPTY | 1})
absolute : List Int is {display(b"/bin/busybox")}
relative : List Int is {display(b"child")}
a is begin ((here, null-path, 4096), flags)
b is begin ((here, Some zero, 4096), flags)
c is begin ((here, Some (absolute append 0), 4096), options (at 1, 0))
d is begin ((here, Some (relative append 0), 4096), options (at 1, {EMPTY}))
asked is needed a
pair is select-base (original, asked)
key is object-id (owner first-read, pair)
row is describe (owner first-read, pair)
confirmed is base-reply ((original, asked), (pair, key))
wrong is base-reply ((original, asked), (ref (original, 0), key))
direct is finish (a, (confirmed, row))
named is finish (c, none)
after is read-file (owner first-read, (pair, 2, Some 2))
(
  asked, needed b, needed c, needed d, pair, reply first-read, direct,
  finish (b, (confirmed, row)), finish (d, (confirmed, row)),
  encode (attributes (values direct, 4096)), encode (attributes (values named, 4096)),
  finish (a, (wrong, row)), finish (a, (confirmed, no-file)),
  finish (a, (confirmed, Some (5, false, 3, 493, 1))),
  finish (a, (confirmed, Some (5, false, 4, 292, 1))),
  describe (owner first-read, no-ref), reply after
)
""", LIBRARIES, table_modules(FILE), answers(
            "Some 1", "Some 1", "None", "Some 1", "Some (1, 2)", data(0, b"ab", 2),
            "StatValues (5, false, 4, 493, 1)", "StatValues (5, false, 4, 493, 1)",
            "StatLookup NotDirectory", expected, expected, *(["StatUnavailable"] * 4),
            "None", data(2, b"cd", 4),
        ))

    def test_directory(self):
        self.compare_text(TABLE_QUERY + DIRECTORY_ALIASES + f"""
relative : List Int is {display(b"busybox")}
flags is options (at 1, {EMPTY | 0x900})
a is begin ((home, Some zero, 4096), flags)
b is begin ((home, Some (relative append 0), 4096), flags)
asked is needed a
pair is select-base (original, asked)
key is identity (see (dir-state page, (pair, rows)))
confirmed is base-reply ((original, asked), (pair, key))
missing is base-reply ((original, asked), (pair, absent))
after is read-dir (dir-state page, (ref (original, 0), (32, 32, true)))
(
  asked, needed b, pair, key, dir-reply page,
  finish (a, (confirmed, no-file)), finish (b, (confirmed, no-file)),
  finish (a, (missing, no-file)), finish (b, (missing, no-file)),
  finish (b, (confirmed, Some (5, false, 4, 493, 1))),
  dir-reply after, name-of home
)
""", LIBRARIES, table_modules(CURSOR, ENCODER), answers(
            "Some 1", "Some 1", "Some (1, 2)", "Some 4",
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
            "StatValues (4, true, 0, 493, 2)", "StatValues (5, false, 2024544, 493, 1)",
            "StatUnavailable", "StatUnavailable", "StatUnavailable",
            "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)",
            "Some " + display(b"/"),
        ))

    def test_delegation(self):
        self.compare_text(QUERY + f"""
here is cwd-start mounted
base is options (at 999, 0)
external : List Int is {display(b"/tmp")}
path : List Int is {display(b"/tmp/child/../bin")}
a is begin ((here, Some (external append 0), 4096), base)
b is begin ((here, Some (path append 0), 4096), base)
c is begin ((here, Some zero, 0), options (at {HERE}, {EMPTY}))
d is begin ((here, null-path, 0), options (at {HERE}, {EMPTY}))
one is finish (a, none)
two is finish (b, none)
(
  needed a, needed b, one, two, values one, values two,
  finish (c, none), finish (d, none)
)
""", LIBRARIES, MODULES, answers(
            "None", "None", "StatLookup ExternalDirectory 6",
            f"StatLookup ExternalPath (6, {display(b'child/../bin')})", "None", "None",
            "StatUnavailable", "StatUnavailable",
        ))


if __name__ == "__main__":
    unittest.main()
