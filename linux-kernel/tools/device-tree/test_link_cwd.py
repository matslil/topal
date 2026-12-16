"""TK-VFS-CWD-LINK-001. Every pathname is a byte list in a fixed namespace."""

import unittest

from published_directory import FIRMWARE_LIBRARY, PublishedComparison
from test_cwd_calls import (
    ADAPTER, CALLS, CURSOR, DECIDE, DELIVERY, DIRECTORIES, ENCODER, FLAGS, OPEN_LIBRARIES,
    POLICY, SLOTS, TABLE, answers, path,
)
from test_device_tree import Some, display
from test_device_tree_link import KEY, ROOT, SETUP
from test_firmware_namespace import BASE, BOOT, FIRMWARE, IDENTITIES, LIBRARIES, MOUNT, TREE
from test_open_flags import DIRECTORY


MODULES = [FIRMWARE, BOOT, ADAPTER, IDENTITIES, TREE, FLAGS]
REQUEST = CALLS + """
copy-name is vfs namespace namespace-copy
by-link is vfs namespace cwd-lookup-linked
prepare is vfs namespace cwd-linked-plan
handoff is vfs namespace cwd-link-delegation
encoding is vfs descriptor-arguments descriptor-results
errors is vfs open-flags boot-open-errors
loop-error is vfs descriptor-arguments link-loop-error
limit is linux boot-namespace boot-link-budget
codes is encoding ()
path-errors is (errors (codes bad-descriptor), loop-error ())
budget is limit ()
home is start system
copied is copy-name (path append 0, 4096)
"""
ENTER = """
request is by-link ((home, copied), (mounted, budget))
plan is prepare (request, path-errors)
entered is finish-cwd (plan, (Some (101, true), denied))
position is updated entered
"""


class LinkCwd(PublishedComparison):
    def compare_cwd(self, body, *expected):
        source = self.snapshot_source() + MOUNT + SETUP + REQUEST + body
        self.compare_text(source, LIBRARIES, MODULES, answers(*expected), check_file=True)

    def test_physical(self):
        # The target's own parent and property must be visible from cwd.
        self.compare_cwd(ENTER + DELIVERY + f"""
parent : List Int is {display(b"..")}
property : List Int is {display(b"zero")}
name is here position
too-small is plan-name (name, size {len(BASE)})
exact is plan-name (name, size {len(BASE) + 1})
insufficient is offer (too-small, absent)
admitted is offer (exact, size {len(BASE) + 1})
(
  handoff request, target plan, number entered, name,
  find (position, parent), find (position, property),
  returned (insufficient, none), needed exact, transfer admitted,
  returned (admitted, transfer admitted), returned (admitted, Some (path append 0))
)
""", "None", "Some 101", "Some 0", path(BASE), "LocalObject 20", "LocalObject 104",
            "Some -34", f"Some {len(BASE) + 1}", path(BASE + b"\0"), f"Some {len(BASE) + 1}", "None")

    def test_permission(self):
        self.compare_cwd(ENTER + """
refused is finish-cwd (plan, (Some (101, false), denied))
owner is finish-cwd (plan, (Some (7, true), denied))
unconfirmed is finish-cwd (plan, (unknown, denied))
(
  number refused, here (updated refused), number owner, here (updated owner),
  number unconfirmed, here (updated unconfirmed), number entered, here position
)
""", "Some -13", path(b"/"), "None", path(b"/"), "None", path(b"/"), "Some 0", path(BASE))

    def test_relative(self):
        # Enter procfs first. Only the relative link consumes an expansion.
        self.compare_cwd(f"""
proc : List Int is {display(b"/proc")}
child : List Int is {display(b"./port@2//")}
parents : List Int is {display(b"../..")}
first is by-link ((home, copy-name (proc append 0, 4096)), (mounted, 0))
a is finish-cwd (prepare (first, path-errors), (Some (7, true), denied))
second is by-link ((updated a, copy-name (key append 0, 4096)), (mounted, 1))
b is finish-cwd (prepare (second, path-errors), (Some (101, true), denied))
third is by-link ((updated b, copy-name (child append 0, 4096)), (mounted, 0))
c is finish-cwd (prepare (third, path-errors), (Some (102, true), denied))
last is by-link ((updated c, copy-name (parents append 0, 4096)), (mounted, 0))
d is finish-cwd (prepare (last, path-errors), (Some (20, true), denied))
(
  number a, here (updated a), number b, here (updated b),
  number c, here (updated c), number d, here (updated d)
)
""", "Some 0", path(b"/proc"), "Some 0", path(BASE),
            "Some 0", path(BASE + b"/port@2"), "Some 0", path(b"/sys/firmware/devicetree"))

    def compare_stopped(self, setup, cases):
        lines, fields, expected = [], [], []
        for i, (name, view, limit, error, forwarded) in enumerate(cases):
            lines.extend([
                f"q{i} is by-link ((position, {name}), ({view}, {limit}))",
                f"p{i} is prepare (q{i}, path-errors)",
                f"s{i} is finish-cwd (p{i}, (unknown, denied))",
                f"x{i} is finish-cwd (p{i}, (Some (101, true), denied))",
            ])
            fields.extend([
                f"handoff q{i}", f"target p{i}", f"number s{i}", f"here (updated s{i})",
                f"number x{i}", f"here (updated x{i})",
            ])
            expected.extend([
                display(forwarded), "None", display(error), path(BASE), "None", path(BASE),
            ])
        self.compare_cwd(ENTER + setup + "\n".join(lines + [answers(*fields), ""]), *expected)

    def test_errors(self):
        self.compare_stopped(f"""
file : List Int is {display(b"/zero")}
missing : List Int is {display(b"/missing")}
leaf is copy-name ((path concat file) append 0, 4096)
wrong is copy-name ((path concat missing) append 0, 4096)
""", [
            ("leaf", "mounted", 1, Some(-20), None),
            ("wrong", "mounted", 1, Some(-2), None),
            ("copied", "mounted", 0, Some(-40), None),
            ("copied", "mounted", -1, None, None),
        ])

    def test_views(self):
        # The same target number cannot establish the surrounding namespace.
        self.compare_stopped("""
changed is mount (objects (1, true), 7)
other is bind (validate (combine ((changed, 18, 19), subtree), 255), binding)
limited is bind (validate (combine ((prefix, 18, 19), subtree), 254), binding)
invalid is bind (system, publish (7, Some 102))
""", [
            ("copied", "other", "budget", None, None),
            ("copied", "limited", "budget", None, None),
            ("copied", "invalid", "budget", None, None),
        ])

    def test_copy_priority(self):
        self.compare_stopped("""
invalid is bind (attached, binding)
empty : List Int is Empty
""", [
            ("copy-name (empty append 0, 4096)", "invalid", 0, Some(-2), None),
            ("copy-name (path, 4096)", "invalid", 0, Some(-14), None),
            ("copy-name (path, 1)", "invalid", 0, Some(-36), None),
        ])

    def test_delegation(self):
        suffix = b"item//../device-tree"
        self.compare_stopped(f"""
unpublished is bind (system, publish (7, absent))
tail : List Int is {display(b"/../../../../tmp/" + suffix)}
next is copy-name ((path concat tail) append 0, 4096)
""", [
            ("copied", "unpublished", "budget", None, Some((7, KEY, 40))),
            ("next", "mounted", "budget", None, Some((6, suffix, 39))),
            ("next", "mounted", 1, None, Some((6, suffix, 0))),
        ])

    def test_descriptor(self):
        # Resolve the link for open. Compare the acquired directory
        # against a listing obtained independently by its physical path.
        source = self.snapshot_source() + MOUNT + DECIDE + SLOTS + DIRECTORIES
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, IDENTITIES, TREE, FLAGS]
        self.compare_text(source + f"""
mount is linux boot-namespace boot-with-procfs
publish is linux boot-namespace boot-device-tree-link
bind is vfs namespace namespace-link-view
proc is mount (boot, 7)
system is validate (combine ((proc, 18, 19), subtree), 255)
mounted is bind (system, publish (7, Some 101))
path : List Int is {display(ROOT)}
intent is vfs open-flags boot-linked-intent
status is vfs open-flags boot-open-status
flags is vfs open-flags boot-open-flags
ordinary is vfs open-flags boot-open-base
request is vfs namespace namespace-linked-request
slot-for is vfs namespace namespace-linked-slot
propose is vfs descriptors slots-open-path
begin is vfs namespace namespace-begin-linked
ready is vfs namespace namespace-prepare-linked
finish is vfs namespace namespace-finish-linked
target-of is vfs namespace namespace-linked-target
access is vfs namespace namespace-access
inputs is vfs namespace namespace-open-facts
selected-id is vfs namespace namespace-opening
visible is vfs namespace namespace-listing
sized is vfs dirent64 measure-listing64
observed is vfs directory directory-cwd-observation
identity is linux boot-namespace boot-cwd-identity
allowance is linux boot-namespace boot-link-budget
home is start system
q is request ((path append 0, 4096), intent {DIRECTORY})
slot is propose ((live, status (flags {DIRECTORY})), slot-for q)
a is begin ((home, q), (opening slot, ordinary ()))
ignored is (descriptor is absent, object is absent)
prepared is ready (a, (ignored, mounted))
choice is target-of (finish (prepared, allowance ()))
allowed is access (choice, offered? (inputs choice))
opened is open-dir (selected-id allowed, sized (entries (visible allowed)))
installed is commit (live, (slot, report (dir-acquired opened)))
current is table installed
pair is ref (current, 4)
first is read-dir (dir-state opened, (pair, (48, 48, true)))
cursor is dir-state first
seen is check-fd ((current, limit), (decode-fd 4, pair))
canonical is lookup (system, (absent, base-path))
expected is sized (entries (children (system, canonical)))
checked is identity (observed (cursor, (pair, expected)))
bound is select-cwd ((4, initial-owners, seen), (no-ref, checked))
selected is by-fd (home, bound)
entered is finish-cwd (selected, (Some (101, true), denied))
second is read-dir (cursor, (pair, (24, 24, true)))
(
  answer installed, dir-reply first, checked, target selected, number entered,
  here (updated entered), dir-reply second
)
""", FIRMWARE_LIBRARY + OPEN_LIBRARIES, modules, answers(
            "Assigned (4, 5, 1)", "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
            "Some (5, 1, 101)", "Some 101", "Some 0", path(BASE),
            "DirectoryRead Advanced (RecordSpan (2, 3, 24), 3)",
        ), check_file=True)


if __name__ == "__main__":
    unittest.main()
