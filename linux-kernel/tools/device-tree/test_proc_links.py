"""TK-VFS-LINK-REPLY-001 and TK-LINUX-PROC-TASK-LINK-001 on synthetic values."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_namespace import BOOT, LIBRARIES, TREE
from test_proc_directory import INVENTORY, LIMIT
from test_process_observations import POLICY, PROJECTION, SNAPSHOTS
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


CALLER = INVENTORY + SNAPSHOTS + f"""
caller is linux boot-namespace boot-proc-caller
answer is linux boot-namespace boot-proc-task-link
groups is no-groups append (1, 51) append (42, 52)
source is (7, 9, {LIMIT}, no-publication)
retained is make-proc (source, (static, 40, 41, groups))
first-task is caller (retained, (9, observe parked))
selected is caller (retained, (9, observe child))
no-image : Optional (Int, Int, Int, Int, Int, Int, Boolean) is None
self-key : List Int is {display(b"self")}
thread-key : List Int is {display(b"thread-self")}
exe-key : List Int is {display(b"self/exe")}
"""
EXAMPLE_IMAGE = f"executable is Some (7, 9, 42, 42, 5, {SIZE}, true)\n"
TASK = VIEW + CALLER + f"""
attach is linux boot-namespace boot-proc-attach
publish is linux boot-namespace boot-proc-binding
validate is vfs namespace namespace-candidate
candidate is attach (retained, (9, Some boot))
system is validate (candidate, 255)
mounted is bind (system, publish retained)
path : List Int is {display(b"/proc/self/exe")}
""" + BIND + LINKS + """
open-name is (mounted, absent, terminated)
permit is Some (7, exe-key, true)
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

    def compare_task(self, body, expected):
        self.compare_text(TASK + EXAMPLE_IMAGE + body, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [BOOT, PROJECTION, WORDS, TREE], display(expected), check_file=True)

    def test_executable(self):
        # The retained process, mount and executable come from separate
        # observations. A path argument never supplies the expected result.
        self.compare_task(f"""
begin-read is begin (open-name, (4096, size 4096, 40))
pending is handoff begin-read
reply is answer (selected, (pending, executable))
result is resume (begin-read, reply)
correct : List Int is {display(EXE)}
wrong : List Int is {display(b"/bin/Busybox")}
good is finish (result, (permit, Some correct, false))
wrong-copy is finish (result, (permit, Some wrong, false))
denied is finish (result, (Some (7, exe-key, false), Some correct, false))
fault is finish (result, (permit, no-copy, true))
(
  pending, payload (result, permit), number (good, codes), number (wrong-copy, codes),
  number (denied, codes), number (fault, codes), payload (result, Some (7, self-key, true))
)
""", (Some((7, b"self/exe", 40, 4096)), Some(EXE), Some(12), None, None, Some(-14), None))

    def test_identity(self):
        # The link is final. No expansion is spent reading its own text.
        self.compare_task("""
opts is (4096, size 32, 0)
by-pid is begin ((mounted, Some 7, self-key append 0), opts)
by-thread is begin ((mounted, Some 7, thread-key append 0), opts)
one is handoff by-pid
two is handoff by-thread
a is resume (by-pid, answer (first-task, (one, no-image)))
b is resume (by-pid, answer (selected, (one, no-image)))
c is resume (by-thread, answer (first-task, (two, no-image)))
d is resume (by-thread, answer (selected, (two, no-image)))
process-access is Some (7, self-key, true)
thread-access is Some (7, thread-key, true)
(
  payload (a, process-access), payload (b, process-access),
  payload (c, thread-access), payload (d, thread-access),
  payload (c, process-access), payload (a, thread-access)
)
""", (Some(b"1"), Some(b"42"), Some(b"1/task/1"), Some(b"42/task/42"), None, None))

    def test_budget(self):
        self.compare_task(f"""
decimal : List Int is {display(b"42/exe")}
thread-name : List Int is {display(b"thread-self/exe")}
spent is begin (open-name, (4096, size 4, 0))
exact is begin ((mounted, Some 7, thread-name append 0), (4096, size 4294967300, 1))
direct is begin ((mounted, Some 7, decimal append 0), (4096, size 4, 0))
unavailable is resume (spent, answer (selected, (handoff spent, no-image)))
conflicting is resume (spent, answer (selected, (handoff spent, executable)))
through is resume (exact, answer (selected, (handoff exact, executable)))
local is resume (direct, answer (selected, (handoff direct, executable)))
allow-thread is Some (7, thread-name, true)
allow-pid is Some (7, decimal, true)
prefix : List Int is {display(EXE[:4])}
done is finish (through, (allow-thread, Some prefix, false))
(
  number (finish (unavailable, untouched), codes),
  number (finish (conflicting, untouched), codes),
  payload (through, allow-thread), number (done, codes),
  payload (local, allow-pid), payload (local, allow-thread)
)
""", (Some(-40), None, Some(EXE[:4]), Some(4), Some(EXE[:4]), None))

    def compare_caller(self, body, expected):
        self.compare_text(CALLER + EXAMPLE_IMAGE + body, LINUX_LIBRARY + POLICY, [BOOT, PROJECTION],
                          display(expected), check_file=True)

    def test_caller(self):
        # The same inventory can outlive a change of active task.
        # Neither the allocation cursor nor a visible name chooses a caller.
        self.compare_caller("""
invalid is make-proc (source, (static, 40, 40, groups))
other is make-proc (source, (static, 40, 41, visible))
q is Some (7, self-key, 40, 12)
a is caller (retained, (8, observe child))
b is caller (retained, (9, observe stale))
c is caller (retained, (9, observe gone))
d is caller (other, (9, observe child))
e is caller (invalid, (9, observe child))
f is caller (retained, (9, Some (42, 42, 0)))
g is caller (retained, (9, Some (42, 1, 1)))
h is caller (retained, (9, Some (1, 1, 1)))
i is caller (retained, (9, Some (0, 0, 1)))
(
  answer (selected, (q, no-image)), answer (a, (q, no-image)),
  answer (b, (q, no-image)), answer (c, (q, no-image)),
  answer (d, (q, no-image)), answer (e, (q, no-image)),
  answer (f, (q, no-image)), answer (g, (q, no-image)),
  answer (h, (q, no-image)), answer (i, (q, no-image))
)
""", (Some(((7, b"self", 40, 12), 0, Some(b"42"), None)), *(None,) * 9))

    def test_claim(self):
        cases = [
            ("selected", "no-request", "executable"),
            ("selected", "Some (6, exe-key, 40, 12)", "executable"),
            ("selected", "Some (7, exe-key, -1, 12)", "executable"),
            ("selected", "Some (7, exe-key, 41, 12)", "executable"),
            ("selected", "Some (7, exe-key, 40, 0)", "executable"),
            ("selected", "Some (7, self-key, 40, 12)", "executable"),
            ("selected", "Some (7, other-key, 40, 12)", "executable"),
            ("selected", "Some (7, child-key, 40, 12)", "executable"),
            ("selected", "q", "no-image"),
            ("first-task", "q", "executable"),
        ]
        for claim in [
            (6, 9, 42, 42, 5, SIZE, True), (7, 8, 42, 42, 5, SIZE, True),
            (7, 9, 1, 42, 5, SIZE, True), (7, 9, 42, 1, 5, SIZE, True),
            (7, 9, 42, 42, 0, SIZE, True), (7, 9, 42, 42, 5, 0, True),
            (7, 9, 42, 42, 5, SIZE, False),
        ]:
            cases.append(("selected", "q", "Some " + display(claim)))
        calls = [f"answer ({who}, ({which}, {report}))" for who, which, report in cases]
        self.compare_caller(f"""
q is Some (7, exe-key, 40, 12)
other-key : List Int is {display(b"1/exe")}
child-key : List Int is {display(b"self/exe/child")}
no-request : Optional (Int, List Int, Int, Int) is None
(
  """ + ",\n  ".join(calls) + "\n)\n", (None,) * len(cases))

    def test_initial(self):
        # The same request reads a different file after an owner-confirmed
        # image change. A second pathname cannot be supplied by the caller.
        self.compare_task(f"""
solo is no-groups append (1, 51)
at-start is make-proc (source, (static, 40, 41, solo))
active is caller (at-start, (9, observe parent))
label : List Int is {display(b"app-" + bytes([255]))}
items is boot append (55, 3, label, false, false, 32, 365)
combined is attach (at-start, (9, Some items))
names is bind (validate (combined, 255), publish at-start)
lookup is begin ((names, Some 55, terminated), (4096, size 4096, 40))
pending is handoff lookup
original is Some (7, 9, 1, 1, 5, {SIZE}, true)
changed is Some (7, 9, 1, 1, 55, 32, true)
unknown is Some (7, 9, 1, 1, 57, 32, true)
a is resume (lookup, answer (active, (pending, original)))
b is resume (lookup, answer (active, (pending, changed)))
c is resume (lookup, answer (active, (pending, unknown)))
old-name : List Int is {display(EXE)}
latest : List Int is {display(b"/app-" + bytes([255]))}
ok is finish (b, (permit, Some latest, false))
bad is finish (b, (permit, Some old-name, false))
(
  payload (a, permit), payload (b, permit), payload (c, permit),
  number (ok, codes), number (bad, codes)
)
""", (Some(EXE), Some(b"/app-" + bytes([255])), None, Some(6), None))


if __name__ == "__main__":
    unittest.main()
