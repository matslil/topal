"""TOPAL-SYSTEMS-STATIC-PROCESS-CWD-001 with immutable Topal values."""

import unittest

from published_directory import PublishedComparison
from test_descriptor_arguments import ADAPTER
from test_device_tree import display
from test_namespace import BOOT, LIBRARIES, PREPARE, TREE
from test_open_flags import FLAGS
from test_working_directory import CWD, answers, path


CALLS = CWD + """
target is vfs namespace cwd-permission-target
finish-cwd is vfs namespace cwd-finish
updated is vfs namespace cwd-after
number is vfs namespace cwd-number
refusal is linux boot-namespace boot-cwd-denied
denied is refusal ()
unknown : Optional (Int, Boolean) is None
"""
PATH = PREPARE + CALLS + f"""
copy-name is vfs namespace namespace-copy
by-path is vfs namespace cwd-by-path
encoding is vfs descriptor-arguments descriptor-results
errors is vfs open-flags boot-open-errors
codes is encoding ()
path-errors is errors (codes bad-descriptor)
home is start mounted
bin : List Int is {display(b"bin")}
copied is copy-name (bin append 0, 4096)
request is by-path (home, (copied, path-errors))
entered is finish-cwd (request, (Some (4, true), denied))
position is updated entered
"""
PATH_MODULES = [BOOT, ADAPTER, TREE, FLAGS]


class CwdCalls(PublishedComparison):
    def test_permission(self):
        self.compare_text(PATH + f"""
busy : List Int is {display(b"busybox")}
reject is finish-cwd (request, (Some (4, false), denied))
absent-decision is finish-cwd (request, (unknown, denied))
other is finish-cwd (request, (Some (3, true), denied))
(
  target request, number reject, here (updated reject),
  number absent-decision, here (updated absent-decision),
  number other, here (updated other), number entered,
  here position, find (position, busy)
)
""", LIBRARIES, PATH_MODULES, answers(
            "Some 4", "Some -13", path(b"/"), "None", path(b"/"),
            "None", path(b"/"), "Some 0", path(b"/bin"), "LocalObject 5",
        ))

    def test_copy(self):
        lines, fields, expected = [], [], []
        for i, (prefix, limit, result) in enumerate((
            (b"/", 4096, "Some -14"), (b"/\0", 1, "Some -36"),
            (b"\0", 4096, "Some -2"), (b"x\0", 4096, "Some -2"),
            (b"busybox\0", 4096, "Some -20"), (b"busybox/\0", 4096, "Some -20"),
            (b"/tmp/x\0", 4096, "None"),
        )):
            lines += [
                f"p{i} : List Int is {display(prefix)}",
                f"r{i} is by-path (position, (copy-name (p{i}, {limit}), path-errors))",
                f"s{i} is finish-cwd (r{i}, (unknown, denied))",
            ]
            fields += [f"target r{i}", f"number s{i}", f"here (updated s{i})"]
            expected += ["None", result, path(b"/bin")]
        lines.append("extra is finish-cwd (r0, (Some (4, true), denied))")
        fields += ["number extra", "here (updated extra)"]
        self.compare_text(PATH + "\n".join(lines + [answers(*fields), ""]),
                          LIBRARIES, PATH_MODULES, answers(*expected, "None", path(b"/bin")))

    def test_relative(self):
        temporary = b"../tmp/\0x"
        parent = b"..\0"
        self.compare_text(PATH + f"""
tmp : List Int is {display(temporary)}
up : List Int is {display(parent)}
temporary is by-path (position, (copy-name (tmp, 4096), path-errors))
through is finish-cwd (temporary, (Some (6, true), denied))
back is by-path (updated through, (copy-name (up, 4096), path-errors))
returned is finish-cwd (back, (Some (3, true), denied))
(
  target temporary, number through, here (updated through),
  target back, number returned, here (updated returned)
)
""", LIBRARIES, PATH_MODULES, answers(
            "Some 6", "Some 0", path(b"/tmp"), "Some 3", "Some 0", path(b"/"),
        ))
