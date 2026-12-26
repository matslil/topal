"""TK-X64-ELF-STACK-WORDS-001. Numeric slots and fixed byte expectations."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_auxiliary import AUXILIARY, POLICY
from test_elf_stack import WORDS


LIMIT = 2**64
SLOTS = [2, 0x0102030405060708, LIMIT - 1, 0, 0x100000001, 0]
SOURCE = f"""
encode is policy exec-auxiliary stack-word-page
vector : List Int is {display(WORDS)}
slots : List Int is {display(SLOTS)}
empty : List Int is Empty
top is {LIMIT}
"""


def block(position, words):
    return Some((position, b"".join(struct.pack("<Q", word) for word in words)))


class StackWords(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = SOURCE + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [AUXILIARY], display(expected), check_file=True)

    def test_orders(self):
        self.compare_rows([
            ("encode ((65040, vector), 61440)", block(65040, WORDS)),
            ("encode ((4080, slots), 0)", block(4080, SLOTS[:2])),
            ("encode ((4080, slots), 4096)", block(4096, SLOTS[2:])),
            ("encode ((4080, slots), 8192)", block(8192, [])),
            ("encode ((4096, slots), 0)", block(0, [])),
            ("encode ((top - 48, slots), top - 4096)", block(LIMIT - 48, SLOTS)),
        ])

    def test_bounds(self):
        self.compare_rows([
            ("encode ((0, vector), 0)", None),
            ("encode ((-16, vector), 0)", None),
            ("encode ((8, vector), 0)", None),
            ("encode ((4096, empty), 4096)", None),
            ("encode ((top - 32, slots), top - 4096)", None),
            ("encode ((4096, vector), -4096)", None),
            ("encode ((4096, vector), 4095)", None),
            ("encode ((4096, vector), top)", None),
            ("encode ((4096, vector), 4096)", block(4096, WORDS)),
        ])

    def test_values(self):
        self.compare_rows([
            ("encode ((4080, invalid), 0)", block(4080, [1, 2])),
            ("encode ((4080, invalid), 4096)", None),
            ("encode ((16, negative), 0)", None),
            ("encode ((16, slots), 0)", block(16, SLOTS)),
        ], """
invalid is ((empty append 1) append 2) append top
negative is slots append (-1)
""")

    def test_full_page(self):
        setup = [
            "words1 is empty append 72623859790382856",
            f"bytes1 : List Int is {display(bytes(range(8, 0, -1)))}",
        ]
        for i in range(9):
            for name in ("words", "bytes"):
                old = f"{name}{2**i}"
                setup.append(f"{name}{2**(i+1)} is {old} concat {old}")
        setup.append("""
full? is fn (part : Optional (Int, List Int), expected : List Int) -> Boolean
  part
    None then false
    Some fields then fields = (4096, expected)
all is words512 append 19
first is encode ((4096, all), 4096)
""")
        self.compare_rows([
            ("full? (first, bytes512)", True),
            ("full? (first, bytes256)", False),
            ("encode ((4096, all), 8192)", block(8192, [19])),
        ], "\n".join(setup))


if __name__ == "__main__":
    unittest.main()
