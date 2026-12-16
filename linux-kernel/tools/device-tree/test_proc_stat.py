"""TK-LINUX-PROC-ROOT-STAT-001. Counts, paths and owner reports are fixture data."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_boot_stat import STAT
from test_descriptors import answers
from test_device_tree import Some, display
from test_firmware_namespace import LIBRARIES, MOUNT
from test_mounted_stat import ENCODE, TIMES, attrs, packed
from test_namespace import BOOT
from test_proc_directory import INVENTORY, LIMIT
from test_proc_open import MODULES, MOUNTED, PUBLICATION, opening
from test_stat_at import EMPTY
from test_stat_link import MODULES as STAT_MODULES, QUERY


ROOT = (0x12345678, 1, 11, 12, 1024, 0)
METADATA = f"""
root-stat is linux boot-namespace boot-proc-root-stat
fields is {display(ROOT)}
times is {display(TIMES)}
reply is Some (7, 9, true, 12, fields, times)
"""


class ProcStat(PublishedComparison):
    def compare_inventory(self, body, expected):
        self.compare_text(INVENTORY + METADATA + body, LINUX_LIBRARY, [BOOT],
                          display(expected), check_file=True)

    def test_counts(self):
        # Both dots, one registered directory and twelve processes.
        # Only three groups are visible to this reader.
        def entry(n):
            return Some((attrs(ROOT, 0o40555, n, 0), TIMES))

        self.compare_inventory(f"""
only-dir is no-fixed append (31, 4, sys)
one is make-proc ((7, 9, {LIMIT}, no-publication), (only-dir, 40, 41, no-groups))
last is no-fixed append (32, 8, stat-key)
empty is make-proc ((7, 9, {LIMIT}, no-publication), (last, 40, 41, no-groups))
zero is Some (7, 9, true, 0, fields, times)
minimum is Some (7, 9, true, 3, fields, times)
maximum is Some (7, 9, true, 2147483647, fields, times)
(
  root-stat (proc-view, (9, Some 7, reply)),
  root-stat (proc-view, (9, Some 7, minimum)),
  root-stat (one, (9, Some 7, zero)),
  root-stat (empty, (9, Some 7, zero)),
  root-stat (empty, (9, Some 7, maximum))
)
""", (entry(15), entry(6), entry(3), entry(2), entry(2147483649)))

    def test_claim(self):
        cases = [
            "Some (6, 9, true, 12, fields, times)",
            "Some (7, 8, true, 12, fields, times)",
            "Some (7, 9, false, 12, fields, times)",
            "Some (7, 9, true, -1, fields, times)",
            "Some (7, 9, true, 2, fields, times)",
            "Some (7, 9, true, 2147483648, fields, times)",
        ]
        for inode, size, blocks in [(7, 1024, 0), (1, 4096, 0), (1, 1024, 1)]:
            other = (*ROOT[:1], inode, *ROOT[2:4], size, blocks)
            cases.append(f"Some (7, 9, true, 12, {display(other)}, times)")
        calls = [
            "root-stat (invalid, (9, Some 7, reply))",
            "root-stat (proc-view, (10, Some 7, reply))",
            "root-stat (proc-view, (9, Some 1, reply))",
            "root-stat (proc-view, (9, absent, reply))",
            "root-stat (proc-view, (9, Some 7, missing))",
        ]
        calls.extend(f"root-stat (proc-view, (9, Some 7, {case}))" for case in cases)
        self.compare_inventory("""
invalid is make-proc (mounted-proc, (registered, 40, 40, visible))
absent : Optional Int is None
missing : Optional (Int, Int, Boolean, Int, (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
(
  """ + ",\n  ".join(calls) + "\n)\n", (None,) * len(calls))

    def test_paths(self):
        # The mount, its published link and the unresolved suffix
        # have the same parent but different metadata owners.
        expected = packed(attrs(ROOT, 0o40555, 15, 0), TIMES)
        setup = f"path : List Int is {display(b'/proc')}\n"
        source = self.snapshot_source() + MOUNT + INVENTORY + PUBLICATION + setup + QUERY
        self.compare_text(source + METADATA + ENCODE + f"""
mount-of is vfs namespace namespace-stat-mount
child : List Int is {display(b"/proc/sys/")}
link-path : List Int is {display(b"/proc/device-tree")}
other : List Int is {display(b"/tmp")}
a is begin ((home, Some terminated, 4096), stat-name ())
b is begin ((home, Some terminated, 4096), lstat-name ())
c is begin ((home, Some (child append 0), 4096), stat-name ())
d is begin ((home, Some (link-path append 0), 4096), lstat-name ())
e is begin ((home, Some (base-path append 0), 4096), stat-name ())
f is begin ((home, Some (other append 0), 4096), stat-name ())
aa is prepare (a, local)
bb is prepare (b, local)
cc is prepare (c, local)
dd is prepare (d, local)
ee is prepare (e, local)
ff is prepare (f, local)
selected is observation (complete (aa, budget))
also is observation (complete (bb, budget))
found is mount-of selected
current is root-stat (proc-view, (9, found, reply))
result is stage ((failure (selected, path-errors), current), Some 144)
copied is finish (result, offer result)
(
  found, mount-of also, values selected, link selected, copied number, copied bytes,
  mount-of (observation (complete (cc, budget))),
  mount-of (observation (complete (dd, budget))),
  mount-of (observation (complete (ee, budget))),
  mount-of (observation (complete (ff, budget))),
  root-stat (proc-view, (9, mount-of (observation (complete (ff, budget))), reply))
)
""", LIBRARIES, STAT_MODULES, display((
            Some(7), Some(7), None, None, Some(0), Some(expected),
            None, None, None, Some(6), None,
        )), check_file=True)

    def test_descriptor(self):
        # The complete observed listing confirms owner 7. The live slot
        # and reference must still match for either direct observation.
        source = self.snapshot_source() + MOUNTED + opening(0) + METADATA
        expected = display(Some((attrs(ROOT, 0o40555, 15, 0), TIMES)))
        self.compare_text(source + f"""
observed is vfs directory directory-cwd-observation
by-number is vfs namespace namespace-begin-linked-fstat
at is vfs open-flags boot-openat-base
stat-at is vfs stat boot-linked-stat-at
by-name is vfs namespace namespace-begin-linked-stat
selection is vfs namespace namespace-linked-stat-selection
from-slot is vfs descriptors slots-base-response
prepare is vfs namespace namespace-prepare-linked-stat
metadata is vfs namespace namespace-finish-linked-stat
observation is vfs namespace namespace-stat-observation
mount-of is vfs namespace namespace-stat-mount
no-file : Optional (Int, Boolean, Int, Int, Int) is None
zero : List Int is Empty
page is read-dir (cursor, (pair, (48, 48, true)))
later is dir-state page
measured-rows is observed (later, (pair, measured))
identity is verify (approved, (9, measured-rows))
direct is by-number (home, decode-fd 4)
relative is by-name ((home, Some (zero append 0), 4096), stat-at (at 4, {EMPTY}))
asked is selection direct
second is selection relative
needed is asked descriptor
seen is check-fd ((current, limit), (needed, pair))
bound is select-cwd ((4, initial-owners, seen), (no-ref, identity))
checked-entry is from-slot ((current, needed), (pair, bound object))
wrong is from-slot ((current, needed), (ref (current, 0), bound object))
local is (checked-entry, no-file, mounted)
first is prepare (direct, local)
also is prepare (relative, local)
stale is prepare (direct, (wrong, no-file, mounted))
mixed is prepare (direct, (checked-entry, Some (7, true, 0, 365, 3), mounted))
selected is mount-of (observation (metadata (first, allowance ())))
other is mount-of (observation (metadata (also, allowance ())))
found is root-stat (proc-view, (9, selected, reply))
again is root-stat (proc-view, (9, other, reply))
following is read-dir (later, (pair, (24, 24, true)))
(
  needed, asked direct, second descriptor, second direct, pair, identity,
  selected, other, found, again,
  mount-of (observation (metadata (stale, allowance ()))),
  mount-of (observation (metadata (mixed, allowance ()))), dir-reply following
)
""", LIBRARIES, [*MODULES, STAT], answers(
            "Some 4", "true", "Some 4", "true", "Some (5, 1)", "Some (5, 1, 7)",
            "Some 7", "Some 7", expected, expected,
            "None", "None", "DirectoryRead Advanced (RecordSpan (2, 3, 24), 3)",
        ), check_file=True)


if __name__ == "__main__":
    unittest.main()
