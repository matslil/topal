"""TK-VFS-LINK-REPLY-001. Every path, identifier and receipt is synthetic."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_namespace import BOOT, LIBRARIES, TREE
from test_readlink import BIND, WORDS


SIZE = 2024544
EXE = b"/bin/busybox"
KEY = b"task"
VIEW = f"""
objects is linux boot-namespace boot-objects
make-tree is vfs namespace namespace-tree
bind is vfs namespace namespace-link-view
absent : Optional Int is None
no-link : Optional (Int, List Int, List Int, Int, List Int) is None
boot is objects ({SIZE}, true)
"""
LINKS = """
handoff is vfs namespace namespace-link-delegation
resume is vfs namespace namespace-resume-link
payload is vfs namespace namespace-link-payload
no-file : Optional (Int, Int, Int) is None
no-reply : Optional ((Int, List Int, Int, Int), Int, Optional List Int, Optional (Int, Int, Int)) is None
"""
LOCAL = VIEW + f"""
mounted is bind (make-tree (boot, 255), no-link)
path : List Int is {display(b"/tmp/task")}
key : List Int is {display(KEY)}
other : List Int is {display(b"name")}
stored : List Int is {display(b"abcdef")}
""" + BIND + LINKS + f"""
request is begin ((mounted, absent, terminated), (4096, size 4, 1))
claim is (6, key, 1, 4)
permit is Some (6, key, true)
data is Some stored
image is Some (5, {SIZE}, 13)
typed is Some (claim, 0, data, no-file)
"""


class ProcLinks(PublishedComparison):
    def compare_local(self, body, expected):
        self.compare_text(LOCAL + body, LIBRARIES, [BOOT, WORDS, TREE],
                          display(expected), check_file=True)

    def test_request(self):
        self.compare_local(f"""
relative is begin ((mounted, Some 6, key append 0), (4096, size 4294967300, 1))
early is begin ((mounted, absent, terminated), (4096, size 0, 1))
continued is resume (request, typed)
prefix : List Int is {display(b"abcd")}
(
  handoff request, handoff relative, handoff continued, handoff early,
  payload (request, permit), payload (continued, permit),
  number (finish (continued, (permit, Some prefix, false)), codes),
  number (finish (resume (early, no-reply), untouched), codes),
  number (finish (resume (early, typed), untouched), codes)
)
""", (Some((6, KEY, 1, 4)), Some((6, KEY, 1, 4)), None, None, None,
      Some(b"abcd"), Some(4), Some(-22), None))

    def test_reply(self):
        wrong = [
            "(7, key, 1, 4), 0, data, no-file",
            "(6, other, 1, 4), 0, data, no-file",
            "(6, key, 0, 4), 0, data, no-file",
            "(6, key, 1, 8), 0, data, no-file",
            "claim, -1, data, no-file",
            "claim, 2, data, no-file",
            "claim, 2, no-copy, image",
            "claim, 0, no-copy, no-file",
            "claim, 1, data, image",
            "claim, 0, Some empty, no-file",
            "claim, 0, Some (stored append 0), no-file",
            "claim, 0, Some (stored append 256), no-file",
        ]
        lines = ["empty : List Int is Empty"]
        for i, fields in enumerate(wrong):
            lines.append(f"item{i} is resume (request, Some ({fields}))")
        outputs = [f"payload (item{i}, permit)" for i in range(len(wrong))]
        outputs.extend([
            "number (finish (item5, untouched), codes)",
            "number (finish (item6, untouched), codes)",
        ])
        self.compare_local("\n".join(lines) + "\n(\n  " + ",\n  ".join(outputs) + "\n)\n",
                           (None,) * len(outputs))

    def test_file(self):
        cases = [
            "image",
            f"Some (5, {SIZE}, 12)",
            f"Some (5, {SIZE - 1}, 13)",
            "Some (4, 0, 13)",
            "Some (6, 0, 13)",
            f"Some (8, {SIZE}, 13)",
        ]
        lines, calls = [], []
        for i, file in enumerate(cases):
            lines.append(f"result{i} is resume (request, Some (claim, 1, no-copy, {file}))")
            calls.append(f"payload (result{i}, permit)")
        self.compare_local("\n".join(lines) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n",
                           (Some(EXE[:4]), *(None,) * (len(cases) - 1)))

    def test_exhaustion(self):
        self.compare_local("""
stopped is resume (request, Some (claim, 2, no-copy, no-file))
unknown is resume (request, Some (claim, 3, no-copy, no-file))
missing is resume (request, no-reply)
(
  number (finish (stopped, untouched), codes),
  number (finish (stopped, (permit, no-copy, false)), codes),
  number (finish (unknown, untouched), codes),
  handoff missing, number (finish (missing, untouched), codes)
)
""", (Some(-40), None, None, Some((6, KEY, 1, 4)), None))


if __name__ == "__main__":
    unittest.main()
