"""TK-VFS-STAT-RESULT-001 and TK-X64-STAT-DELIVERY-001 on owned values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_boot_stat import STAT, record
from test_descriptors import answers
from test_device_tree import Some, display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import FILE, data
from test_namespace import LIBRARIES
from test_stat_at import (
    DIRECTORY_ALIASES, EMPTY, FILE_ALIASES, HERE, HIGH, TABLE_QUERY, table_modules,
)


FIELDS = (1, 5, 0o100755, 1, 0, 0, 4, 4096, 1)
MEMBER = record(*FIELDS)
DELIVERY = """
stage is vfs stat boot-prepare-stat
offer is vfs stat boot-stat-transfer
publish is vfs stat boot-finish-stat
no-error : Optional Int is None
no-receipt : Optional List Int is None
no-fields : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
"""
LOCAL = DELIVERY + f"""
member-fields is Some {display(FIELDS)}
local is (no-error, member-fields)
"""
OBSERVE = TABLE_QUERY + DELIVERY + """
descriptor is vfs descriptor-arguments decode-descriptor
by-slot is vfs namespace namespace-begin-fstat
error-of is vfs namespace namespace-stat-error
attributes is linux boot-namespace boot-stat
errors is vfs open-flags boot-open-errors
path-codes is (errors (codes bad-descriptor), codes bad-argument)
"""


class StatDelivery(PublishedComparison):
    def test_capacity(self):
        lines, fields, expected = ["unknown : Optional Int is None"], [], []
        for i, size in enumerate((None, -1, 0, 1, 143, 144, 145, (1 << 64) - 1, 1 << 64)):
            capacity = "unknown" if size is None else f"Some ({size})"
            lines += [
                f"p{i} is stage (local, {capacity})",
                f"copy{i} is offer p{i}",
                f"done{i} is publish (p{i}, copy{i})",
            ]
            fields += [f"copy{i}", f"done{i} number", f"done{i} bytes"]
            if size is None or size < 0 or size >= (1 << 64):
                expected += [None, None, None]
            elif size < 144:
                expected += [None, Some(-14), None]
            else:
                expected += [Some(MEMBER), Some(0), Some(MEMBER)]
        self.compare_application(LOCAL + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                                 VFS_LIBRARY, [STAT], tuple(expected))

    def test_receipts(self):
        # The independent LP64 record includes the final reserved word.
        lines = ["ready is stage (local, Some 144)"]
        fields, expected = [], []
        for i, receipt in enumerate((
            None, b"", MEMBER[:143], MEMBER + b"\0",
            record(1, 4, 0o40755, 2, 0, 0, 0, 4096, 0),
            MEMBER[:143] + b"\1", MEMBER,
        )):
            response = "no-receipt" if receipt is None else "Some " + self.bind_bytes(i, receipt, lines)
            lines.append(f"r{i} is publish (ready, {response})")
            fields += [f"r{i} number", f"r{i} bytes"]
            expected += [Some(0), Some(MEMBER)] if receipt == MEMBER else [None, None]
        self.compare_application(LOCAL + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                                 VFS_LIBRARY, [STAT], tuple(expected))

    def test_inconsistent(self):
        # Neither an unsupported error nor a receipt can manufacture success.
        bad = (*FIELDS[:6], 1 << 63, *FIELDS[7:])
        lines, fields, expected = [], [], []
        key = self.bind_bytes(0, MEMBER, lines)
        for i, (failure, attributes, code) in enumerate((
            ("no-error", "no-fields", None), ("Some 0", "no-fields", None),
            ("Some 1", "no-fields", None), ("Some (-1)", "no-fields", None),
            ("Some (-2)", "member-fields", None), ("no-error", f"Some {display(bad)}", None),
            ("Some (-9)", "no-fields", Some(-9)),
        )):
            lines += [
                f"p{i} is stage (({failure}, {attributes}), Some 144)",
                f"a{i} is publish (p{i}, no-receipt)",
                f"b{i} is publish (p{i}, Some {key})",
            ]
            fields += [f"offer p{i}", f"a{i} number", f"a{i} bytes", f"b{i} number", f"b{i} bytes"]
            expected += [None, code, None, None, None]
        self.compare_application(LOCAL + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                                 VFS_LIBRARY, [STAT], tuple(expected))

    def test_observation_errors(self):
        # No local record can reach a destination. The writable prefix
        # is deliberately zero so a misplaced destination check is visible.
        lines = ["other is cwd-start mounted"]
        fields, expected = [], []
        for i, (cwd, name, flags, limit, error) in enumerate((
            ("home", b"", 0, 4096, -14),
            ("home", b"\0", 0, 4096, -2),
            ("home", b"\0", 1, 4096, -22),
            ("home", b"foo\0", 0, 3, -36),
            ("home", b"missing\0", EMPTY, 4096, -2),
            ("home", b"bin/busybox/\0", 0, 4096, -20),
            ("other", b"/tmp/child\0", 0, 4096, None),
        )):
            key = self.bind_bytes(i, name, lines)
            lines += [
                f"q{i} is begin (({cwd}, Some {key}, {limit}), options (at {HERE}, {flags}))",
                f"found{i} is finish (q{i}, none)",
                f"p{i} is stage ((error-of (found{i}, path-codes), attributes (values found{i}, 4096)), Some 0)",
                f"r{i} is publish (p{i}, no-receipt)",
            ]
            fields += [f"offer p{i}", f"r{i} number", f"r{i} bytes"]
            expected += [None, None if error is None else Some(error), None]
        self.compare_application(OBSERVE + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                                 LIBRARIES, table_modules(), tuple(expected))

    def test_absent(self):
        # AT_FDCWD is meaningful to newfstatat alone. Its bit pattern
        # cannot provide a working directory to fstat.
        self.compare_application(OBSERVE + f"""
a is by-slot (home, descriptor {HIGH | HERE})
b is by-slot (home, descriptor {HIGH | 1})
c is by-slot (home, descriptor (-1))
observed is base-reply ((start, needed a), (no-ref, absent))
first-result is finish (a, (observed, no-file))
second-result is finish (b, (observed, no-file))
third-result is finish (c, none)
failure is error-of (first-result, path-codes)
denied is stage ((failure, attributes (values first-result, 4096)), Some 0)
done is publish (denied, no-receipt)
(
  needed a, needed b, needed c, failure, offer denied, done number, done bytes,
  error-of (second-result, path-codes), values second-result,
  error-of (third-result, path-codes), values third-result, name-of home
)
""", LIBRARIES, table_modules(), (
            Some(HERE), Some(1), None, Some(-9), None, Some(-9), None,
            None, None, None, None, Some(b"/"),
        ))

    def test_file(self):
        # A failed transfer must leave the next read at byte two even
        # when the retry observes the same description through an alias.
        self.compare_text(OBSERVE + FILE_ALIASES + f"""
request is by-slot (here, descriptor {HIGH | 1})
asked is needed request
pair is select-base (original, asked)
row is describe (owner first-read, pair)
key is object-id (owner first-read, pair)
confirmed is base-reply ((original, asked), (pair, key))
wrong is base-reply ((original, asked), (ref (original, 0), key))
found is finish (request, (confirmed, row))
stale is finish (request, (wrong, row))
bad is stage ((error-of (stale, path-codes), attributes (values stale, 4096)), Some 0)
args is (error-of (found, path-codes), attributes (values found, 4096))
short is stage (args, Some 143)
refused is publish (short, no-receipt)
current is stage (args, Some 144)
absolute : List Int is {display(b"/bin/busybox")}
named is begin ((here, Some (absolute append 0), 4096), options (at 999, 0))
selected is finish (named, none)
by-name is stage ((error-of (selected, path-codes), attributes (values selected, 4096)), Some 144)
done is publish (current, offer current)
other is publish (by-name, offer by-name)
after is read-file (owner first-read, (pair, 2, Some 2))
(
  reply first-read, asked, pair, bad, offer short, refused number, refused bytes,
  done number, done bytes, other number, other bytes, flag-of (original, 1),
  status-of (original, 0), status-of (original, 1), reply after, name-of here
)
""", LIBRARIES, table_modules(FILE), answers(
            data(0, b"ab", 2), "Some 1", "Some (1, 2)", "NoStatRecord",
            "None", "Some -14", "None", "Some 0", display(Some(MEMBER)),
            "Some 0", display(Some(MEMBER)), "Some false", "Some 32768", "Some 32768",
            data(2, b"cd", 4), display(Some(b"/")),
        ))

    def test_directory(self):
        directory = record(1, 4, 0o40755, 2, 0, 0, 0, 4096, 0)
        self.compare_text(OBSERVE + DIRECTORY_ALIASES + f"""
request is by-slot (home, descriptor 1)
relative is begin ((home, Some zero, 4096), options (at 1, {EMPTY}))
asked is needed request
pair is select-base (original, asked)
key is identity (see (dir-state page, (pair, rows)))
confirmed is base-reply ((original, asked), (pair, key))
found is finish (request, (confirmed, no-file))
empty-name is finish (relative, (confirmed, no-file))
current is stage ((error-of (found, path-codes), attributes (values found, 4096)), Some 144)
second is stage ((error-of (empty-name, path-codes), attributes (values empty-name, 4096)), Some 144)
done is publish (current, offer current)
also is publish (second, offer second)
after is read-dir (dir-state page, (ref (original, 0), (32, 32, true)))
(
  dir-reply page, asked, needed relative, pair, done number, done bytes,
  also number, also bytes, status-of (original, 1), dir-reply after, name-of home
)
""", LIBRARIES, table_modules(CURSOR, ENCODER), answers(
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
            "Some 1", "Some 1", "Some (1, 2)", "Some 0", display(Some(directory)),
            "Some 0", display(Some(directory)), "Some 98304",
            "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)", display(Some(b"/")),
        ))


if __name__ == "__main__":
    unittest.main()
