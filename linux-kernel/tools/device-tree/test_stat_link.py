"""TK-VFS-STAT-LINK-001. All paths, mount rows and observations are synthetic."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_boot_stat import STAT
from test_descriptor_arguments import ADAPTER
from test_descriptors import SLOTS, TABLE, answers
from test_device_tree import Some, display
from test_device_tree_link import KEY, SETUP
from test_firmware_namespace import BASE, BOOT, FIRMWARE, IDENTITIES, LIBRARIES, MOUNT, TREE
from test_open_flags import FLAGS
from test_openat import HERE, HIGH
from test_stat_at import EMPTY


NOFOLLOW = 0x100
LINK = (7, KEY, BASE)
DIRECTORY = (101, True, 0, 365, 3)
PROPERTY = (104, False, 1, 292, 1)
MODULES = [FIRMWARE, BOOT, ADAPTER, IDENTITIES, TREE, FLAGS, STAT]
CHOICES = """
at is vfs open-flags boot-openat-base
stat-at is vfs stat boot-linked-stat-at
stat-name is vfs stat boot-stat-name
lstat-name is vfs stat boot-lstat-name
"""
QUERY = CHOICES + """
cwd-start is vfs namespace cwd-root
begin is vfs namespace namespace-begin-linked-stat
selection is vfs namespace namespace-linked-stat-selection
prepare is vfs namespace namespace-prepare-linked-stat
complete is vfs namespace namespace-finish-linked-stat
observation is vfs namespace namespace-stat-observation
values is vfs namespace namespace-stat-values
link is vfs namespace namespace-stat-link
failure is vfs namespace namespace-linked-stat-error
errors is vfs open-flags boot-open-errors
encoding is vfs descriptor-arguments descriptor-results
loop-error is vfs descriptor-arguments link-loop-error
limit is linux boot-namespace boot-link-budget
budget is limit ()
codes is encoding ()
path-errors is (errors (codes bad-descriptor), codes bad-argument, loop-error ())
home is cwd-start system
no-file : Optional (Int, Boolean, Int, Int, Int) is None
ignored is (descriptor is absent, object is absent)
local is (ignored, no-file, mounted)
terminated is path append 0
"""


class LinkStat(PublishedComparison):
    def compare_stat(self, body, expected, modules=MODULES):
        source = self.snapshot_source() + MOUNT + SETUP + QUERY + body
        self.compare_text(source, LIBRARIES, modules, answers(*expected), check_file=True)

    def test_selectors(self):
        calls = ["stat-name ()", "lstat-name ()"]
        expected = [Some((None, False, True, True, follow)) for follow in (True, False)]
        for fd, word, result in (
            (HIGH | HERE, HIGH, expected[0]),
            (HIGH | HERE, HIGH | NOFOLLOW, expected[1]),
            (HIGH | 3, 0x7900, Some((Some(3), True, True, True, False))),
            (3, EMPTY | 1, Some((Some(3), True, False, True, True))),
            (0xFFFFFFFF, EMPTY | NOFOLLOW | 1, Some((Some(0xFFFFFFFF), True, False, False, False))),
            (-1, 0, None), (HERE, -1, None), (0, 1 << 64, None),
        ):
            calls.append(f"stat-at (at ({fd}), ({word}))")
            expected.append(result)
        self.compare_text(CHOICES + answers(*calls) + "\n", VFS_LIBRARY, [FLAGS, STAT],
                          display(tuple(expected)), check_file=True)

    def test_names(self):
        self.compare_stat("""
a is begin ((home, Some terminated, 4096), stat-name ())
b is begin ((home, Some terminated, 4096), lstat-name ())
plan-a is prepare (a, local)
plan-b is prepare (b, local)
first is complete (plan-a, budget)
second is complete (plan-b, budget)
followed is observation first
selected is observation second
(
  first, second, values followed, link followed, values selected, link selected,
  failure (followed, path-errors), failure (selected, path-errors)
)
""", [f"ObservedStat (StatValues {display(DIRECTORY)}, 39)",
      f"ObservedStat (StatLookup FinalLink {display(LINK)}, 40)",
      display(Some(DIRECTORY)), "None", "None", display(Some(LINK)), "None", "None"])

    def compare_paths(self, setup, cases):
        lines, fields, expected = [], [], []
        for i, (prefix, options, reply, limit, result, remaining, error) in enumerate(cases):
            lines.extend([
                f"q{i} is begin ((home, {prefix}, 4096), {options})",
                f"s{i} is selection q{i}",
                f"p{i} is prepare (q{i}, {reply})",
                f"r{i} is complete (p{i}, {limit})",
                f"obs{i} is observation r{i}",
            ])
            fields.extend([f"s{i} descriptor", f"r{i}", f"failure (obs{i}, path-errors)"])
            expected.extend(["None", f"ObservedStat ({result}, {remaining})",
                             "None" if error is None else f"Some {-error}"])
        self.compare_stat(setup + "\n".join(lines) + "\n" + answers(*fields) + "\n", expected)

    def test_components(self):
        nofollow = f"stat-at (at {HIGH | 999}, {HIGH | NOFOLLOW})"
        self.compare_paths(f"""
suffix : List Int is {display(b"/zero")}
child is (path concat suffix) append 0
trailing is (path concat slash) append 0
""", [
            ("Some terminated", nofollow, "local", "budget", f"StatLookup FinalLink {display(LINK)}", 40, None),
            ("Some trailing", nofollow, "local", "budget", f"StatValues {display(DIRECTORY)}", 39, None),
            ("Some child", nofollow, "local", "budget", f"StatValues {display(PROPERTY)}", 39, None),
            ("Some (base-path append 0)", "lstat-name ()", "local", "budget",
             f"StatValues {display(DIRECTORY)}", 40, None),
        ])

    def test_limits(self):
        self.compare_paths("""
trailing is (path concat slash) append 0
mismatch is (ignored, no-file, bind (attached, publish (7, absent)))
""", [
            ("Some terminated", "stat-name ()", "local", "0", "StatLookup LinkLimit", 0, 40),
            ("Some terminated", "lstat-name ()", "local", "0", f"StatLookup FinalLink {display(LINK)}", 0, None),
            ("Some trailing", "lstat-name ()", "local", "0", "StatLookup LinkLimit", 0, 40),
            ("Some terminated", "stat-name ()", "mismatch", "1", "StatUnavailable", 1, None),
        ])

    def test_delegation(self):
        # A suffix belongs to the next owner. Do not normalize its dots,
        # reset the traversal budget or silently follow its final link.
        suffix = b"item//../device-tree"
        self.compare_stat(f"""
handoff is vfs namespace namespace-stat-delegation
unpublished is (ignored, no-file, bind (system, publish (7, absent)))
end : List Int is {display(b"/../../../../tmp/" + suffix)}
other is (path concat end) append 0
a is begin ((home, Some terminated, 4096), stat-name ())
b is begin ((home, Some other, 4096), lstat-name ())
first is prepare (a, unpublished)
second is prepare (b, local)
third is prepare (a, local)
missing is complete (first, 1)
external is complete (second, budget)
resolved is complete (third, budget)
exhausted is complete (second, 0)
seen is observation external
(
  handoff missing, observation missing, handoff external, seen,
  failure (seen, path-errors), link seen, values seen,
  handoff resolved, handoff exhausted
)
""", [display(Some((7, KEY, True, 1))), f"StatLookup ExternalPath (7, {display(KEY)})",
      display(Some((6, suffix, False, 39))), f"StatLookup ExternalPath (6, {display(suffix)})",
      "None", "None", "None", "None", "None"])

    def test_relative(self):
        # The external directory supplies object 7 after checking its slot.
        # Neither an unrelated serial nor a file claim can serve as that base.
        modules = [FIRMWARE, BOOT, ADAPTER, TABLE, IDENTITIES, TREE, FLAGS, STAT]
        self.compare_stat(SLOTS + f"""
confirm is vfs descriptors slots-base-response
live is table (allocate (empty-table 16, (false, 98304)))
relative is key append 0
a is begin ((home, Some relative, 4096), stat-at (at {HIGH}, {HIGH | NOFOLLOW}))
b is begin ((home, Some relative, 4096), stat-at (at 0, 0))
c is begin ((home, Some relative, 4096), stat-at (at 1, 0))
asked is selection a
missing is selection c
pair is ref (live, 0)
valid is confirm ((live, asked descriptor), (pair, Some 7))
wrong is confirm ((live, asked descriptor), (Some (1, 2), Some 7))
gone is confirm ((live, missing descriptor), (no-ref, absent))
base is (valid, no-file, mounted)
selected is prepare (a, base)
followed is prepare (b, base)
stale is prepare (a, (wrong, no-file, mounted))
file is prepare (a, (valid, Some (7, false, 1, 292, 1), mounted))
lost is prepare (c, (gone, no-file, mounted))
failed is observation (complete (lost, budget))
(
  asked descriptor, asked direct, missing descriptor, pair,
  complete (selected, budget), complete (followed, budget),
  observation (complete (stale, budget)), observation (complete (file, budget)),
  failure (failed, path-errors), ref (live, 0)
)
""", ["Some 0", "false", "Some 1", "Some (1, 1)",
      f"ObservedStat (StatLookup FinalLink {display(LINK)}, 40)",
      f"ObservedStat (StatValues {display(DIRECTORY)}, 39)",
      "StatUnavailable", "StatUnavailable", "Some -9", "Some (1, 1)"], modules)

    def test_empty(self):
        # Even unknown flags can take the direct nonnegative descriptor
        # shortcut. No pathname walk may consult this invalid mount.
        self.compare_stat(f"""
none : Optional List Int is None
unreadable : List Int is Empty
zero is unreadable append 0
bad is bind (attached, binding)
row is Some {display(PROPERTY)}
reply is (descriptor is Some 0, object is Some 104)
direct is (reply, row, bad)
flags is stat-at (at 0, {NOFOLLOW | EMPTY | 1})
a is begin ((home, none, 4096), flags)
b is begin ((home, Some zero, 4096), flags)
c is begin ((home, Some unreadable, 4096), flags)
d is begin ((home, Some terminated, 4096), flags)
e is begin ((home, Some zero, 4096), stat-at (at {HERE}, {EMPTY | NOFOLLOW}))
f is begin ((home, Some zero, 4096), stat-at (at 0, {EMPTY}))
asked is selection a
skipped is selection c
good is prepare (a, direct)
also is prepare (b, direct)
saved is prepare (c, direct)
named is prepare (d, direct)
current is prepare (e, (ignored, no-file, bad))
external is prepare (f, ((descriptor is Some 0, object is Some 7), no-file, bad))
mismatch is prepare (a, (reply, Some (104, false, 2, 292, 1), bad))
(
  asked descriptor, asked direct, skipped descriptor,
  complete (good, budget), complete (also, budget),
  failure (observation (complete (saved, budget)), path-errors),
  failure (observation (complete (named, budget)), path-errors),
  observation (complete (current, budget)), observation (complete (external, budget)),
  observation (complete (mismatch, budget))
)
""", ["Some 0", "true", "None", *[f"ObservedStat (StatValues {display(PROPERTY)}, 40)"] * 2,
      "Some -22", "Some -22", "StatValues (3, true, 0, 493, 6)",
      "StatLookup ExternalDirectory 7", "StatUnavailable"])


if __name__ == "__main__":
    unittest.main()
