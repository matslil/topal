"""LK-PROC-AUXV-001. All process data, IDs and access reports are fixtures."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_exec_descriptors import LIBRARIES, MODULES
from test_exec_startup import EMPTY_FIRST, PAIRS, REPLACE, SETUP
from test_exec_vectors import AUXILIARY, POLICY
from test_namespace import BOOT, TREE


def encoded(pairs):
    return b"".join(struct.pack("<QQ", tag, value) for tag, value in pairs)


VECTOR = encoded(PAIRS)
RESTORED = SETUP + EMPTY_FIRST + REPLACE + """
save is linux exec-layout exec-auxv
startup is start (inputs, received)
saved is save startup
running is confirm (waiting, (31, 8, true))
"""


GROUP = (7, 9, 42, 42, 5, False)
THREAD = (*GROUP[:-1], True)
CALLER = f"""
inventory is linux boot-namespace boot-proc-root
caller is linux boot-namespace boot-proc-caller
select-file is linux boot-namespace boot-proc-auxv
identify is linux boot-namespace boot-proc-auxv-target
authorize is linux boot-namespace boot-proc-auxv-open
backing is linux boot-namespace boot-proc-auxv-file
outcome-for is linux boot-namespace boot-proc-auxv-outcome
unpublished : Optional (Int, Int) is None
stat-name : List Int is {display(b"stat")}
defaults : List (Int, Int, List Int) is Empty
groups : List (Int, Int) is Empty
view is inventory ((7, 9, 4194304, unpublished), (defaults append (8, 8, stat-name), 40, 41, groups append (42, 51)))
current-task is caller (view, (9, Some (42, 42, 1)))
self-name : List Int is {display(b"self/auxv")}
delegation is Some (7, Some self-name, 5, false, false, true, 40)
selected is select-file (current-task, delegation)
"""
ACCESS = f"""
image is Some (31, 8, 42, 42, 5, 2024544)
access is Some ({display(GROUP)}, (31, 8, 72, true))
missing-access : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Boolean)) is None
missing-record : Optional (Int, Int, List Int) is None
"""


class ProcAuxv(PublishedComparison):
    def test_encoding(self):
        # The value zero is ordinary data. References contribute just one word.
        self.compare_text("""
pairs is policy exec-auxiliary auxiliary ()
encode is policy exec-auxiliary encode-auxv
(encode pairs, policy exec-auxiliary auxiliary-size ())
""", POLICY, [AUXILIARY], display((Some(VECTOR), 304)), check_file=True)

    def test_boundaries(self):
        high = 2**64 - 1
        self.compare_text(f"""
encode is policy exec-auxiliary encode-auxv
empty : List (Int, Int) is Empty
finish is empty append (0, 0)
pair is empty append ({high}, 0) append (6, {high})
(
  encode empty, encode pair, encode (pair append (0, 1)),
  encode (finish append (6, 1)), encode (finish append (0, 0)),
  encode (empty append ((-1), 0) append (0, 0)),
  encode (empty append (1, (-1)) append (0, 0)),
  encode (empty append ({high + 1}, 0) append (0, 0)),
  encode (empty append (1, {high + 1}) append (0, 0)),
  encode (pair append (0, 0)), encode finish
)
""", POLICY, [AUXILIARY], display((*(None,) * 9, Some(encoded([(high, 0), (6, high), (0, 0)])),
                                    Some(bytes(16)))), check_file=True)

    def test_saved(self):
        self.compare_text(RESTORED + """
absent-report : Optional (Int, Int, List Int) is None
(save (start (inputs, absent-report)), saved, visible running)
""", LIBRARIES, [BOOT, *MODULES, TREE],
                          display((None, Some((31, 8, VECTOR)), Some((31, 8, 42, 42, 5, 2024544)))),
                          check_file=True)

    def test_names(self):
        bindings = []
        calls = []
        expected = []
        for index, (suffix, budget, target) in enumerate([
            (b"self/auxv", 1, GROUP), (b"42/auxv", 0, GROUP),
            (b"thread-self/auxv", 1, THREAD), (b"42/task/42/auxv", 0, THREAD),
            (b"self/task/42/auxv", 1, THREAD), (b"42/task/41/auxv", 1, None),
            (b"042/auxv", 40, None), (b"43/auxv", 40, None),
            (b"self/exe", 40, None), (b"self/auxv/x", 40, None),
        ]):
            bindings.append(f"suffix{index} : List Int is {display(suffix)}")
            request = f"Some (7, Some suffix{index}, 5, false, false, false, {budget})"
            calls.append(f"identify (select-file (current-task, {request}))")
            expected.append(Some(target) if target else None)
        body = CALLER + "\n".join(bindings) + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LINUX_LIBRARY, [BOOT], display(tuple(expected)), check_file=True)

    def test_open(self):
        self.compare_text(RESTORED + CALLER + ACCESS + """
granted is authorize (selected, (visible running, access, saved))
early is authorize (selected, (visible waiting, access, saved))
expired is authorize (selected, (visible process, access, saved))
result is outcome-for (granted, ((-40), (-20)))
(identify selected, backing granted, result selected, backing early, backing expired)
""", LIBRARIES, [BOOT, *MODULES, TREE],
                          display((Some(GROUP), Some((5, 72, VECTOR)), Some(5), None, None)),
                          check_file=True)

    def test_selection(self):
        self.compare_text(CALLER + """
no-child : Optional List Int is None
stale is caller (view, (8, Some (42, 42, 1)))
other is caller (view, (9, Some (43, 43, 1)))
short is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 0))
directory is select-file (current-task, Some (7, Some self-name, 5, false, true, true, 1))
codes is ((-40), (-20))
limit-result is outcome-for (short, codes)
directory-result is outcome-for (directory, codes)
(
  limit-result lookup-error, directory-result lookup-error,
  identify (select-file (stale, delegation)), identify (select-file (other, delegation)),
  identify (select-file (current-task, Some (8, Some self-name, 5, false, false, true, 40))),
  identify (select-file (current-task, Some (7, no-child, 5, false, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 0, false, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 5, true, false, true, 40))),
  identify (select-file (current-task, Some (7, Some self-name, 5, false, false, true, 41))),
  identify (select-file (current-task, Some (7, Some self-name, 5, false, false, true, (-1)))),
  identify selected, backing selected
)
""", LINUX_LIBRARY, [BOOT], display((Some(-40), Some(-20), *(None,) * 8, Some(GROUP), None)),
                          check_file=True)

    def test_access(self):
        # Vary each part of the approval while keeping the open unchanged.
        approval = (GROUP, (31, 8, 72, True))
        changes = [(8, 10, 43, 43, 6, True), (32, 9, 0, False)]
        cases = []
        for part, replacements in enumerate(changes):
            for index, value in enumerate(replacements):
                fields = list(approval)
                row = list(fields[part])
                row[index] = value
                fields[part] = tuple(row)
                cases.append(f"image, {display(Some(tuple(fields)))}, saved")
        cases.extend([
            "image, missing-access, saved", "image, access, missing-record",
            "image, access, Some (30, 8, sample)", "image, access, Some (31, 7, sample)",
            "Some (31, 8, 41, 42, 5, 2024544), access, saved",
            "Some (31, 8, 42, 41, 5, 2024544), access, saved",
            "Some (31, 8, 42, 42, 0, 2024544), access, saved",
            "Some (31, 8, 42, 42, 5, 0), access, saved",
        ])
        expressions = [f"backing (authorize (selected, ({args})))" for args in cases]
        expressions.append("backing (authorize (selected, (image, access, saved)))")
        body = CALLER + ACCESS + f"""
sample : List Int is {display(bytes(16))}
saved is Some (31, 8, sample)
""" + "(\n  " + ",\n  ".join(expressions) + "\n)\n"
        self.compare_text(body, LINUX_LIBRARY, [BOOT],
                          display((*(None,) * len(cases), Some((5, 72, bytes(16))))), check_file=True)


if __name__ == "__main__":
    unittest.main()
