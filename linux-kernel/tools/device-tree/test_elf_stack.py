"""LK-X64-STACK-001. All addresses, strings and observations are invented."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_auxiliary import FIELDS, LIBRARIES, MODULES


VECTORS = FIELDS + """
words is linux elf64-auxiliary stack-vector-words
empty : List Int is Empty
blank is empty append 0
"""


class ElfStack(PublishedComparison):
    def compare_words(self, cases, setup=""):
        source = VECTORS + setup + "(\n" + ",\n".join(call for call, _ in cases) + ")\n"
        expected = tuple(reply for _, reply in cases)
        self.compare_text(source, LIBRARIES, MODULES, display(expected), check_file=True)

    def test_packed(self):
        self.compare_words([
            ("words ((64, 65), (blank, empty))", Some([1, 64, 0, 0])),
            ("words ((64, 66), (blank, blank))", Some([1, 64, 0, 65, 0])),
            ("words ((64, 73), (args, env))", Some([2, 64, 65, 0, 68, 72, 0])),
            ("words ((64, 73), (env, args))", Some([2, 64, 68, 0, 69, 70, 0])),
        ], f"""
args : List Int is {display(bytes([0, 255, 128, 0]))}
env : List Int is {display(b'K=A' + bytes(2))}
""")

    def test_termination(self):
        self.compare_words([
            ("words ((48, 49), (empty, blank))", None),
            ("words ((48, 50), (partial, blank))", None),
            ("words ((48, 50), (blank, partial))", None),
            ("words ((48, 51), (blank, invalid))", None),
            ("words ((48, 51), (negative, blank))", None),
            ("words ((48, 51), (valid, blank))", Some([1, 48, 0, 50, 0])),
        ], """
partial is empty append 1
invalid is (empty append 256) append 0
negative is (empty append (-1)) append 0
valid is partial append 0
""")

    def test_bounds(self):
        self.compare_words([
            ("words ((0, 1), (blank, empty))", None),
            ("words ((-1, 1), (blank, blank))", None),
            ("words ((1, 2), (blank, blank))", None),
            ("words ((1, 4), (blank, blank))", None),
            ("words ((high - 1, high), (blank, empty))", None),
            ("words ((high - 2, high - 1), (blank, empty))", Some([1, 2**64 - 2, 0, 0])),
        ], "high is 18446744073709551616\n")


if __name__ == "__main__":
    unittest.main()
