"""LK-X64-ELF-001. Interpreter selection on invented metadata and names."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


SELECTION = KERNEL / "kernel/policy/elf-interpreter.t"
POLICY = "use library policy (version is v0.1)\n"
SELECT = """
select-name is policy elf-interpreter select-interpreter
path is policy elf-interpreter interpreter-name
rows : List (Int, Int, Int) is Empty
empty : List Int is Empty
"""


class ElfInterpreter(PublishedComparison):
    def compare_selection(self, body, expected):
        self.compare_text(SELECT + body, POLICY, [SELECTION], expected, check_file=True)

    def test_order(self):
        # TK-LINUX-ELF-INTERPRETER-001. Table order wins over file offset.
        self.compare_selection("""
other is rows append (1, 0, 7)
first is other append (3, 900, 12)
later is first append (3, 20, 2)
wrong is other append (3, 900, 1)
(
  select-name (other, 12), select-name (first, 12),
  select-name (later, 12), select-name (later, 11),
  select-name (wrong append (3, 20, 2), 12),
  select-name (first append (3, 20, 0), 12),
  select-name (rows append (3, 0, 2), 2)
)
""", "(NoInterpreter, InterpreterRange (900, 12), InterpreterRange (900, 12), "
             "BadInterpreterSize, BadInterpreterSize, InterpreterRange (900, 12), "
             "InterpreterRange (0, 2))")

    def test_names(self):
        self.compare_selection("""
single is empty append 0
two is single append 0
early is ((empty append 255) append 0) append 98
ok is early append 0
bad is (two append 256) append 0
(
  path (empty, 4), path (single, 4), path (two, 4),
  path (early, 4), path (ok, 4), path (ok, 3), path (bad, 4),
  path (((empty append 128) append 0), 2)
)
""", display((None, None, Some(b""), None, Some(b"\xff"), None, None, Some(b"\x80"))))


if __name__ == "__main__":
    unittest.main()
