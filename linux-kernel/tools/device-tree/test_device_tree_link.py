"""LK-DT-007. /proc and /sys are names in fixed in-memory tables only."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_firmware_namespace import BASE, BASE_ROWS, LIBRARIES, MODULES, MOUNT


ROOT = b"/proc/device-tree"
KEY = b"device-tree"
LINK = f"FinalLink (7, {display(KEY)}, {display(BASE)})"
SETUP = f"""
mount is linux boot-namespace boot-with-procfs
publish is linux boot-namespace boot-device-tree-link
options is linux boot-namespace boot-link-options
bind is vfs namespace namespace-link-view
walk is vfs namespace namespace-lookup-linked
found is vfs namespace namespace-link-result
prefix is mount (boot, 7)
system is validate (combine ((prefix, 18, 19), subtree), 255)
binding is publish (7, Some 101)
mounted is bind (system, binding)
follow is options true
select-link is options false
path : List Int is {display(ROOT)}
key : List Int is {display(KEY)}
slash : List Int is {display(b"/")}
"""


READ = """
prepare is vfs namespace namespace-readlink
payload is vfs namespace namespace-link-payload
confirmed is vfs namespace namespace-link-count
allow is Some (7, key, true)
allowance is fn ((follow-final : Boolean, remaining : Int)) -> Int
  remaining

budget is allowance select-link
"""


class DeviceTreeLink(PublishedComparison):
    def compare_link(self, bindings, cases):
        calls, answers = zip(*cases, strict=True)
        body = bindings + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        rendered = ", ".join("ResolvedName " + a for a in answers)
        self.compare_output(body, rendered if len(cases) == 1 else f"({rendered})")

    def compare_output(self, body, expected):
        source = self.snapshot_source() + MOUNT + SETUP + body
        self.compare_text(source, LIBRARIES, MODULES, expected, check_file=True)

    def test_follow(self):
        self.compare_link(f"""
nested : List Int is {display(b"//./port@2/../zero")}
parents : List Int is {display(b"/../../..")}
""", [
            ("walk (mounted, ((absent, path), follow))", "(LocalObject 101, 39)"),
            ("walk (mounted, ((Some 5, path), select-link))", f"({LINK}, 40)"),
            ("walk (mounted, ((Some 7, key), follow))", "(LocalObject 101, 39)"),
            ("walk (mounted, ((absent, path concat slash), select-link))", "(LocalObject 101, 39)"),
            ("walk (mounted, ((absent, path concat nested), select-link))", "(LocalObject 104, 39)"),
            ("walk (mounted, ((absent, path concat parents), follow))", "(LocalObject 18, 39)"),
        ])

    def compare_limit(self, query, expected):
        # Return through the target's four real parents after each expansion.
        back = b"/../../../.."
        self.assertLess(len((ROOT + back) * 40 + ROOT), 4096)
        self.compare_link(f"""
back : List Int is {display(back)}
unit is path concat back
two is unit concat unit
four is two concat two
eight is four concat four
sixteen is eight concat eight
thirty-two is sixteen concat sixteen
prior is ((thirty-two concat four) concat two) concat unit
forty is prior concat path
again is (forty concat back) concat path
""", [(query, expected)])

    def test_fortieth_link(self):
        self.compare_limit("walk (mounted, ((absent, forty), follow))", "(LocalObject 101, 0)")

    def test_forty_first_link(self):
        self.compare_limit("walk (mounted, ((absent, again), follow))", "(LinkLimit, 0)")

    def test_select_after_forty(self):
        self.compare_limit("walk (mounted, ((absent, again), select-link))", f"({LINK}, 0)")

    def test_bindings(self):
        self.compare_link(f"""
ordinary is bind (system, publish (7, absent))
missing is bind (attached, binding)
other is bind (system, publish (6, Some 101))
wrong is bind (system, publish (7, Some 102))
proc-path : List Int is {display(b"/proc")}
file-path : List Int is {display(b"/bin/busybox")}
as-file is bind (system, Some (7, proc-path, key, 5, file-path))
bad-key is bind (system, Some (7, proc-path, slash, 101, base-path))
relative is bind (system, Some (7, key, key, 101, base-path))
""", [
            ("walk (ordinary, ((absent, path), follow))", f"(ExternalPath (7, {display(KEY)}), 40)"),
            *((f"walk ({view}, ((absent, path), follow))", "(UnavailableTree, 40)")
              for view in ("missing", "other", "wrong", "as-file", "bad-key", "relative")),
        ])

    def test_raw_only(self):
        # A regular raw file can have metadata without any system subtree.
        self.compare_output(f"""
sysfs is linux boot-namespace boot-with-sysfs
attach is linux boot-namespace boot-with-fdt
raw-path : List Int is {display(b"/sys/firmware/fdt")}
parents is Some (sysfs (prefix, 18, 19))
only is validate (attach (parents, (18, 19, Some (11, 546))), 255)
no-link is bind (only, publish (7, absent))
unconfirmed is bind (only, binding)
(
  lookup (only, (absent, raw-path)),
  found (walk (no-link, ((absent, path), follow))),
  found (walk (no-link, ((absent, base-path), follow))),
  found (walk (unconfirmed, ((absent, path), follow)))
)
""", f"(LocalObject 11, ExternalPath (7, {display(KEY)}), MissingName, UnavailableTree)")

    def test_delegation(self):
        unknown = b"device-tree2/../device-tree"
        suffix = b"other//../device-tree"
        self.compare_link(f"""
unknown : List Int is {display(unknown)}
other : List Int is {display(b"/proc/" + suffix)}
end : List Int is {display(b"/../../../../tmp/item/..")}
""", [
            ("walk (mounted, ((Some 6, key), follow))", f"(ExternalPath (6, {display(KEY)}), 40)"),
            ("walk (mounted, ((Some 7, unknown), follow))", f"(ExternalPath (7, {display(unknown)}), 40)"),
            ("walk (mounted, ((absent, other), follow))", f"(ExternalPath (7, {display(suffix)}), 40)"),
            ("walk (mounted, ((absent, path concat end), follow))", f"(ExternalPath (6, {display(b'item/..')}), 39)"),
            ("walk (mounted, ((absent, base-path), follow))", "(LocalObject 101, 40)"),
        ])

    def test_contents(self):
        self.compare_output(f"""
flag : List Int is {display(b"/flag")}
zero : List Int is {display(b"/zero")}
dir is found (walk (mounted, ((absent, path), follow)))
link is found (walk (mounted, ((absent, path), select-link)))
first-file is found (walk (mounted, ((absent, path concat flag), follow)))
second-file is found (walk (mounted, ((absent, path concat zero), follow)))
(
  entries (children (system, dir)),
  facts (system, link),
  read-property (contents (index, facts (system, first-file)), (0, 1)),
  read-property (contents (index, facts (system, second-file)), (0, 1))
)
""", f"({display(Some(BASE_ROWS))}, None, FileBytes (0, Empty), FileBytes (1, {display(bytes(1))}))")

    def test_errors(self):
        self.compare_link(f"""
empty : List Int is Empty
file-suffix : List Int is {display(b"/flag/..")}
wrong : List Int is {display(b"/missing/../proc/device-tree")}
long : List Int is {display(b"z" * 16)}
twice is long concat long
four is twice concat twice
eight is four concat four
huge is eight concat eight
""", [
            ("walk (mounted, ((absent, key), follow))", "(InvalidBase, 40)"),
            ("walk (mounted, ((Some 5, key), follow))", "(NotDirectory, 40)"),
            ("walk (mounted, ((absent, empty), follow))", "(MissingName, 40)"),
            ("walk (mounted, ((absent, path append 0), follow))", "(InvalidNameBytes, 40)"),
            ("walk (mounted, ((absent, wrong), follow))", "(MissingName, 40)"),
            ("walk (mounted, ((absent, path concat file-suffix), follow))", "(NotDirectory, 39)"),
            ("walk (mounted, ((Some 7, huge), follow))", "(ComponentTooLong, 40)"),
            ("walk (mounted, ((absent, path), (true, -1)))", "(UnavailableTree, 0)"),
            ("walk (mounted, ((absent, path concat slash), (false, 0)))", "(LinkLimit, 0)"),
        ])

    def test_readlink(self):
        self.compare_output(READ + """
one is prepare ((mounted, (absent, path)), (1, budget))
four is prepare ((mounted, (Some 7, key)), (4, budget))
exact is prepare ((mounted, (absent, path)), (29, budget))
more is prepare ((mounted, (absent, path)), (4096, budget))
(
  payload (one, allow),
  payload (four, allow),
  payload (exact, allow),
  payload (more, allow),
  confirmed (one, (allow, Some slash)),
  confirmed (exact, (allow, Some base-path)),
  confirmed (more, (allow, Some (base-path append 0)))
)
""", display((Some(BASE[:1]), Some(BASE[:4]), Some(BASE), Some(BASE), Some(1), Some(29), None)))

    def test_receipts(self):
        self.compare_output(READ + f"""
none : Optional (Int, List Int, Boolean) is None
missing : Optional List Int is None
denied is Some (7, key, false)
wrong is Some (6, key, true)
other is Some (7, slash, true)
first : List Int is {display(BASE[:4])}
changed : List Int is {display(b"/sYs")}
request is prepare ((mounted, (absent, path)), (4, budget))
(
  payload (request, none),
  payload (request, denied),
  payload (request, wrong),
  payload (request, other),
  confirmed (request, (denied, Some first)),
  confirmed (request, (allow, missing)),
  confirmed (request, (allow, Some slash)),
  confirmed (request, (allow, Some changed)),
  confirmed (request, (allow, Some first))
)
""", display((None,) * 8 + (Some(4),)))

    def test_readlink_errors(self):
        self.compare_output(READ + f"""
bad is bind (attached, binding)
suffix : List Int is {display(b"/zero")}
unknown : List Int is {display(b"/missing")}
(
  prepare ((bad, (absent, path)), (0, budget)),
  prepare ((mounted, (absent, key)), (-1, budget)),
  prepare ((mounted, (absent, path concat slash)), (20, budget)),
  prepare ((mounted, (absent, path concat suffix)), (20, budget)),
  prepare ((mounted, (absent, path concat unknown)), (20, budget)),
  prepare ((mounted, (absent, path concat slash)), (20, 0)),
  payload (prepare ((bad, (absent, path)), (20, budget)), allow)
)
""", "(InvalidLinkCapacity, InvalidLinkCapacity, NotSymbolic, NotSymbolic, "
             "LinkReadLookup ResolvedName (MissingName, 39), LinkReadLookup ResolvedName (LinkLimit, 0), None)")


if __name__ == "__main__":
    unittest.main()
