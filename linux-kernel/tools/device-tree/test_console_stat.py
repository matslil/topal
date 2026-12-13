"""TK-X64-CONSOLE-STAT-001. Ordinary data, with no access to a terminal."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_boot_stat import LAYOUT, STAT
from test_descriptor_arguments import ADAPTER
from test_descriptor_handoff import INITIAL
from test_descriptors import TABLE, answers
from test_device_tree import Some, display
from test_namespace import BOOT, LIBRARIES, TREE
from test_open_flags import FLAGS
from test_stat_at import EMPTY, HIGH, QUERY
from test_stat_delivery import DELIVERY


# Native LP64. The containing filesystem and character device differ.
CONSOLE = LAYOUT.pack(0, 1, 1, 0o20600, 0, 0, 0x0440, 0, 4096, 0, 0, 0, 0, 0, 0, 0)
LOOKUP = INITIAL + """
decode is vfs descriptor-arguments decode-descriptor
origins is vfs descriptors slots-inherited-descriptions
check-owner is vfs descriptors slots-observe-description
choose is vfs descriptor-arguments descriptor-console
done is inherit ((original, limit), (statuses, receipts))
live is after done
initial-owners is origins (done, limit)
"""
REQUEST = LOOKUP + DELIVERY + """
prepare is vfs stat boot-prepare-console-stat
"""
MODULES = [ADAPTER, TABLE, STAT]


class ConsoleStat(PublishedComparison):
    def test_inheritance(self):
        lines = []
        values = ["initial-owners"]
        expected = [[(1, 0), (2, 1), (3, 1), (4, 32768)]]
        for fd in range(5):
            lines += [
                f"seen{fd} is ref (live, {fd})",
                f"o{fd} is check-owner ((live, limit), (decode {fd}, seen{fd}))",
                f"c{fd} is choose (initial-owners, o{fd})",
            ]
            values += [f"c{fd} missing", f"c{fd} console"]
            expected += [fd == 4, fd < 3]
        self.compare_application(LOOKUP + "\n".join(lines) + "\n" + answers(*values) + "\n",
                                 VFS_LIBRARY, [ADAPTER, TABLE], tuple(expected))

    def test_record(self):
        lines = []
        literal = self.bind_bytes(0, CONSOLE, lines)
        lines.append(f"accepted is Some {literal}")
        fields, expected = [], []
        for fd in range(3):
            lines += [
                f"o{fd} is check-owner ((live, limit), (decode {fd}, ref (live, {fd})))",
                f"p{fd} is prepare ((choose (initial-owners, o{fd}), true), Some 144)",
                f"r{fd} is publish (p{fd}, accepted)",
            ]
            fields += [f"r{fd} number", f"r{fd} bytes"]
            expected += [Some(0), Some(CONSOLE)]
        self.compare_application(REQUEST + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                                 VFS_LIBRARY, MODULES, tuple(expected))

    def test_paths(self):
        # The same descriptor can be the object, an invalid directory
        # base or irrelevant to this request. Preserve early name errors.
        child, directory = b"child\0", b"/bin\0"
        body = REQUEST + QUERY + f"""
selection is vfs namespace namespace-stat-selection
by-slot is vfs namespace namespace-begin-fstat
select-ref is vfs descriptors slots-base-reference
relative : List Int is {display(child)}
absolute : List Int is {display(directory)}
direct is options (at {HIGH | 1}, {EMPTY})
plain is options (at 1, 0)
a is by-slot (home, decode {HIGH | 1})
b is begin ((home, Some zero, 4096), direct)
c is begin ((home, null-path, 4096), direct)
d is begin ((home, Some relative, 4096), plain)
e is begin ((home, Some relative, 4096), options (at 9, 0))
f is begin ((home, Some absolute, 4096), plain)
g is begin ((home, Some zero, 4096), plain)
h is begin ((home, Some unreadable, 4096), direct)
"""
        lines, fields, expected = [], [], []
        for i, code in enumerate([0, 0, 0, -20, -9, None, None, None]):
            request = "abcdefgh"[i]
            lines += [
                f"s{i} is selection {request}",
                f"n{i} is s{i} descriptor",
                f"o{i} is check-owner ((live, limit), (n{i}, select-ref (live, n{i})))",
                f"p{i} is prepare ((choose (initial-owners, o{i}), s{i} direct), Some {144 if i < 3 else 0})",
                f"r{i} is publish (p{i}, offer p{i})",
            ]
            fields += [f"r{i} number", f"r{i} bytes"]
            expected += [Some(code) if code is not None else None, Some(CONSOLE) if code == 0 else None]
        fields += ["finish (g, none)", "finish (h, none)"]
        self.compare_text(body + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                          LIBRARIES, [BOOT, ADAPTER, TABLE, TREE, FLAGS, STAT], answers(
                              *map(display, expected), "StatCopyFailure EmptyPath",
                              "StatCopyFailure IncompletePath",
                          ))

    def test_alias(self):
        self.compare_application(REQUEST + """
plan is copy (live, (1, 4, true))
alias is table (commit (live, (plan, report (Some (2, 2)))))
drop is note (report no-ref, (1, ref (alias, 1), Some false))
closed is table (commit (alias, (release (alias, 1), drop)))
pair is ref (closed, 4)
observed is check-owner ((closed, limit), (decode 4, pair))
prepared is prepare ((choose (initial-owners, observed), true), Some 144)
result is publish (prepared, offer prepared)
last is note (report no-ref, (4, pair, Some true))
next is table (commit (closed, (replace-image (closed, true), last)))
missing is check-owner ((next, limit), (decode 4, no-ref))
stale is check-owner ((next, limit), (decode 4, pair))
error is prepare ((choose (initial-owners, missing), true), Some 0)
conflict is prepare ((choose (initial-owners, stale), true), Some 144)
rejected is publish (error, no-receipt)
unknown is publish (conflict, no-receipt)
(
  ref (closed, 1), pair, result number, result bytes,
  flag-of (closed, 4), status-of (closed, 4), ref (next, 4),
  rejected number, rejected bytes, unknown number, unknown bytes
)
""", VFS_LIBRARY, MODULES, (
            None, Some((2, 2)), Some(0), Some(CONSOLE), Some(True), Some(1), None,
            Some(-9), None, None, None,
        ))

    def test_reuse(self):
        # A duplicate replaces stdin, then a different read-only owner
        # gets the same descriptor. The old serial must no longer work.
        self.compare_application(REQUEST + """
acquire is report (Some (2, 2))
displace is note (acquire, (0, ref (live, 0), Some true))
moved is table (commit (live, (replace (live, (1, 0)), displace)))
pair is ref (moved, 0)
seen is check-owner ((moved, limit), (decode 0, pair))
ready is prepare ((choose (initial-owners, seen), true), Some 144)
result is publish (ready, offer ready)
drop is note (report no-ref, (0, pair, Some false))
closed is table (commit (moved, (release (moved, 0), drop)))
plan is allocate (closed, (false, 0))
reused is table (commit (closed, (plan, report (Some (5, 1)))))
other is check-owner ((reused, limit), (decode 0, ref (reused, 0)))
stale is check-owner ((reused, limit), (decode 0, pair))
wrong is prepare ((choose (initial-owners, other), true), Some 144)
old is prepare ((choose (initial-owners, stale), true), Some 144)
(
  pair, status-of (moved, 0), result number, result bytes,
  ref (reused, 0), status-of (reused, 0), offer wrong, offer old,
  ref (reused, 1), status-of (reused, 1)
)
""", VFS_LIBRARY, MODULES, (
            Some((2, 2)), Some(1), Some(0), Some(CONSOLE), Some((5, 1)), Some(0),
            None, None, Some((2, 1)), Some(1),
        ))

    def test_receipts(self):
        # A previous record can have the correct size yet describe
        # the wrong filesystem or the wrong special device.
        lines = []
        old_port = CONSOLE[:40] + (0x4400).to_bytes(8, "little") + CONSOLE[48:]
        root_device = b"\1" + CONSOLE[1:]
        port = self.bind_bytes(0, old_port, lines)
        filesystem = self.bind_bytes(1, root_device, lines)
        self.compare_application(REQUEST + "\n".join(lines) + f"""
selected is check-owner ((live, limit), (decode 2, ref (live, 2)))
choice is choose (initial-owners, selected)
short is prepare ((choice, true), Some 143)
ready is prepare ((choice, true), Some 144)
a is publish (short, no-receipt)
b is publish (ready, Some {port})
c is publish (ready, Some {filesystem})
d is publish (ready, offer ready)
(
  offer short, a number, a bytes, b number, b bytes,
  c number, c bytes, d number, d bytes
)
""", VFS_LIBRARY, MODULES, (
            None, Some(-14), None, None, None, None, None, Some(0), Some(CONSOLE),
        ))

    def test_inconsistent(self):
        # None of these observations confirms presence or absence.
        self.compare_text(REQUEST + """
bad is inherit ((original, limit), (statuses, streams))
wrong is inherit ((original, limit), (statuses append 1, receipts append (5, 1)))
prior is (live, limit)
input is (decode 0, Some (1, 1))
present is check-owner (prior, input)
failed is choose (origins (bad, limit), present)
extra is choose (origins (wrong, limit), present)
mismatch is choose (origins (done, 15), present)
stale is check-owner (prior, (decode 0, Some (1, 2)))
absent is check-owner (prior, (decode 0, no-ref))
unknown is check-owner (prior, (decode (-1), no-ref))
ended is check-owner ((table (retire live), limit), (decode 0, no-ref))
altered is check-owner ((live, 15), input)
changed is (missing is false, owner is Some (1, 1))
both is (missing is true, console is true)
(
  prepare ((failed, true), Some 0), prepare ((extra, true), Some 0),
  prepare ((mismatch, true), Some 0), prepare ((both, true), Some 0),
  prepare ((choose (initial-owners, stale), true), Some 0),
  prepare ((choose (initial-owners, absent), true), Some 0),
  prepare ((choose (initial-owners, unknown), true), Some 0),
  prepare ((choose (initial-owners, ended), true), Some 0),
  prepare ((choose (initial-owners, altered), true), Some 0),
  prepare ((choose (initial-owners, changed), true), Some 0)
)
""", VFS_LIBRARY, MODULES, answers(*(["NoStatRecord"] * 10)))


if __name__ == "__main__":
    unittest.main()
